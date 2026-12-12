import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ------------------------------------------------------------------------------
# Geometry Helper Functions
# ------------------------------------------------------------------------------

def add_transformed_box(bm, size, transform_matrix):
    """Adds an axis-aligned box transformed by transform_matrix."""
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    local_verts = [
        Vector((-dx, -dy, -dz)), Vector((dx, -dy, -dz)),
        Vector((dx, dy, -dz)), Vector((-dx, dy, -dz)),
        Vector((-dx, -dy, dz)), Vector((dx, -dy, dz)),
        Vector((dx, dy, dz)), Vector((-dx, dy, dz))
    ]
    verts = [bm.verts.new(transform_matrix @ v) for v in local_verts]
    
    bm.faces.new((verts[3], verts[2], verts[1], verts[0]))  # -Z
    bm.faces.new((verts[4], verts[5], verts[6], verts[7]))  # +Z
    bm.faces.new((verts[0], verts[1], verts[5], verts[4]))  # -Y
    bm.faces.new((verts[2], verts[3], verts[7], verts[6]))  # +Y
    bm.faces.new((verts[0], verts[4], verts[7], verts[3]))  # -X
    bm.faces.new((verts[1], verts[2], verts[6], verts[5]))  # +X

def add_transformed_cylinder(bm, radius, height, transform_matrix, sides=8):
    """Adds a cylinder centered along local Z axis."""
    half_h = height / 2.0
    bot_verts = []
    top_verts = []
    for i in range(sides):
        angle = 2 * math.pi * i / sides
        x = math.cos(angle) * radius
        y = math.sin(angle) * radius
        bot_verts.append(bm.verts.new(transform_matrix @ Vector((x, y, -half_h))))
        top_verts.append(bm.verts.new(transform_matrix @ Vector((x, y, half_h))))
    
    for i in range(sides):
        i_next = (i + 1) % sides
        bm.faces.new((bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]))
        
    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

def add_strut_cylinder(bm, p1, p2, radius, sides=8):
    """Adds a cylinder connecting point p1 and point p2."""
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    center = (p1 + p2) * 0.5
    rot = vec.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot
    add_transformed_cylinder(bm, radius, length, mat, sides=sides)

def add_c_strut(bm, p1, p2, width=0.035, depth=0.025, thick=0.003):
    """Adds a structural C-channel strut connecting p1 and p2."""
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    center = (p1 + p2) * 0.5
    rot = vec.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot
    
    w2 = width / 2.0
    d = depth
    t = thick
    half_l = length / 2.0
    
    profile_2d = [
        (w2, 0), (-w2, 0), (-w2, d), (-w2 + t, d),
        (-w2 + t, t), (w2 - t, t), (w2 - t, d), (w2, d)
    ]
    
    v_bot = [bm.verts.new(mat @ Vector((px, py, -half_l))) for px, py in profile_2d]
    v_top = [bm.verts.new(mat @ Vector((px, py, half_l))) for px, py in profile_2d]
    
    n = len(profile_2d)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new((v_bot[i], v_bot[i_next], v_top[i_next], v_top[i]))
        
    bm.faces.new(reversed(v_bot))
    bm.faces.new(v_top)

# ------------------------------------------------------------------------------
# Complex Component Generators
# ------------------------------------------------------------------------------

def add_upright_column(bm, transform_matrix, height=3.8, pitch=0.05):
    """Generates a roll-formed vertical upright post with real slotted perforations."""
    num_pitches = int(round(height / pitch))
    
    outer_2d = [
        (-0.020, -0.070), (-0.040, -0.070), (-0.040, 0.000),
        (-0.027, 0.000), (-0.013, 0.000), (0.013, 0.000),
        (0.027, 0.000), (0.040, 0.000), (0.040, -0.070), (0.020, -0.070)
    ]
    inner_2d = [
        (-0.020, -0.067), (-0.037, -0.067), (-0.037, -0.003),
        (-0.027, -0.003), (-0.013, -0.003), (0.013, -0.003),
        (0.027, -0.003), (0.037, -0.003), (0.037, -0.067), (0.020, -0.067)
    ]
    
    for p in range(num_pitches):
        z_base = p * pitch
        z0 = z_base
        z1 = z_base + 0.008
        z2 = z_base + 0.042
        z3 = z_base + pitch
        
        slices_v = []
        for z in [z0, z1, z2, z3]:
            o_verts = [bm.verts.new(transform_matrix @ Vector((x, y, z))) for x, y in outer_2d]
            i_verts = [bm.verts.new(transform_matrix @ Vector((x, y, z))) for x, y in inner_2d]
            slices_v.append((o_verts, i_verts))
            
        for s in range(3):
            o_bot, i_bot = slices_v[s]
            o_top, i_top = slices_v[s+1]
            is_slot_layer = (s == 1)
            
            # Outer back/side faces
            bm.faces.new((o_bot[0], o_bot[1], o_top[1], o_top[0]))
            bm.faces.new((o_bot[1], o_bot[2], o_top[2], o_top[1]))
            bm.faces.new((o_bot[7], o_bot[8], o_top[8], o_top[7]))
            bm.faces.new((o_bot[8], o_bot[9], o_top[9], o_top[8]))
            
            # Inner back/side faces
            bm.faces.new((i_bot[1], i_bot[0], i_top[0], i_top[1]))
            bm.faces.new((i_bot[2], i_bot[1], i_top[1], i_top[2]))
            bm.faces.new((i_bot[8], i_bot[7], i_top[7], i_top[8]))
            bm.faces.new((i_bot[9], i_bot[8], i_top[8], i_top[9]))
            
            # End lip caps
            bm.faces.new((o_bot[0], i_bot[0], i_top[0], o_top[0]))
            bm.faces.new((i_bot[9], o_bot[9], o_top[9], i_top[9]))
            
            # Front face segments: solid vs perforated slots
            front_segs = [(2,3), (3,4), (4,5), (5,6), (6,7)]
            for seg_idx, (idx1, idx2) in enumerate(front_segs):
                is_slot = (seg_idx in (1, 3))
                if is_slot_layer and is_slot:
                    # Slot inner sidewalls
                    bm.faces.new((o_bot[idx1], i_bot[idx1], i_top[idx1], o_top[idx1]))
                    bm.faces.new((i_bot[idx2], o_bot[idx2], o_top[idx2], i_top[idx2]))
                else:
                    # Solid front face & matching inner face
                    bm.faces.new((o_bot[idx1], o_bot[idx2], o_top[idx2], o_top[idx1]))
                    bm.faces.new((i_bot[idx2], i_bot[idx1], i_top[idx1], i_top[idx2]))
                    
        # Caps at top and bottom of each slot opening
        for s_idx in [1, 2]:
            o_layer, i_layer = slices_v[s_idx]
            for slot_pair in [(3, 4), (5, 6)]:
                idx1, idx2 = slot_pair
                if s_idx == 1:
                    bm.faces.new((o_layer[idx1], o_layer[idx2], i_layer[idx2], i_layer[idx1]))
                else:
                    bm.faces.new((o_layer[idx1], i_layer[idx1], i_layer[idx2], o_layer[idx2]))

def add_upright_frame(bm, x_pos, frame_depth=1.0, frame_height=3.8):
    """Builds a complete side upright frame assembly."""
    y_front = frame_depth / 2.0
    y_rear = -frame_depth / 2.0
    
    # Front Column
    mat_front = Matrix.Translation(Vector((x_pos, y_front, 0)))
    add_upright_column(bm, mat_front, height=frame_height)
    
    # Rear Column (Rotated 180 degrees to face outward)
    mat_rear = Matrix.Translation(Vector((x_pos, y_rear, 0))) @ Matrix.Rotation(math.pi, 4, 'Z')
    add_upright_column(bm, mat_rear, height=frame_height)
    
    # Heavy Footplates & Anchor Bolts
    for y_col in [y_front, y_rear]:
        mat_plate = Matrix.Translation(Vector((x_pos, y_col - 0.025, 0.005)))
        add_transformed_box(bm, (0.14, 0.14, 0.010), mat_plate)
        
        # Bolts
        for bx in [-0.05, 0.05]:
            for by in [-0.05, 0.05]:
                p_bolt = Vector((x_pos + bx, y_col - 0.025 + by, 0.010))
                mat_bolt = Matrix.Translation(p_bolt + Vector((0, 0, 0.010)))
                add_transformed_cylinder(bm, 0.008, 0.020, mat_bolt, sides=6)
                mat_washer = Matrix.Translation(p_bolt + Vector((0, 0, 0.003)))
                add_transformed_cylinder(bm, 0.012, 0.006, mat_washer, sides=8)

    # Diagonal and Horizontal Bracing
    y_bracing_front = y_front - 0.07
    y_bracing_rear = y_rear + 0.07
    z_nodes = [0.15, 0.75, 1.35, 1.95, 2.55, 3.15, 3.75]
    
    # Top and bottom horizontal struts
    add_c_strut(bm, Vector((x_pos, y_bracing_rear, z_nodes[0])), Vector((x_pos, y_bracing_front, z_nodes[0])))
    add_c_strut(bm, Vector((x_pos, y_bracing_rear, z_nodes[-1])), Vector((x_pos, y_bracing_front, z_nodes[-1])))
    
    # Diagonal zig-zag struts
    for i in range(len(z_nodes) - 1):
        z1 = z_nodes[i]
        z2 = z_nodes[i+1]
        if i % 2 == 0:
            p_start = Vector((x_pos, y_bracing_rear, z1))
            p_end = Vector((x_pos, y_bracing_front, z2))
        else:
            p_start = Vector((x_pos, y_bracing_front, z1))
            p_end = Vector((x_pos, y_bracing_rear, z2))
        add_c_strut(bm, p_start, p_end)
        
        # Connection bolts
        add_strut_cylinder(bm, p_start - Vector((0.015, 0, 0)), p_start + Vector((0.015, 0, 0)), 0.006, sides=6)
        add_strut_cylinder(bm, p_end - Vector((0.015, 0, 0)), p_end + Vector((0.015, 0, 0)), 0.006, sides=6)

def add_step_beam(bm, x_start, x_end, y_pos, z_pos, is_front_beam=True):
    """Builds a horizontal step beam with heavy-duty end connector brackets."""
    y_dir = -1.0 if is_front_beam else 1.0
    
    # 2D Profile in local Y, Z
    beam_h = 0.100
    prof = [
        (0.0, 0.0),
        (0.0, beam_h),
        (y_dir * 0.025, beam_h),
        (y_dir * 0.025, beam_h - 0.020),
        (y_dir * 0.050, beam_h - 0.020),
        (y_dir * 0.050, 0.0)
    ]
    
    v_start = [bm.verts.new(Vector((x_start, y_pos + py, z_pos + pz))) for py, pz in prof]
    v_end = [bm.verts.new(Vector((x_end, y_pos + py, z_pos + pz))) for py, pz in prof]
    
    n = len(prof)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new((v_start[i], v_end[i], v_end[i_next], v_start[i_next]))
        
    bm.faces.new(reversed(v_start))
    bm.faces.new(v_end)
    
    # End Connector Brackets
    for x_c, sign_x in [(x_start, -1), (x_end, 1)]:
        bw = 0.035
        bh = 0.180
        bd = 0.075
        
        bx_center = x_c - 0.005 if sign_x < 0 else x_c + 0.005
        mat_bracket = Matrix.Translation(Vector((bx_center, y_pos - y_dir * 0.010, z_pos + 0.040)))
        add_transformed_box(bm, (bw, bd, bh), mat_bracket)
        
        # Rivets / Connector hooks
        for pz_off in [-0.04, 0.01, 0.06, 0.11]:
            p_pin1 = Vector((x_c, y_pos, z_pos + pz_off))
            p_pin2 = Vector((x_c, y_pos - y_dir * 0.025, z_pos + pz_off))
            add_strut_cylinder(bm, p_pin1, p_pin2, 0.007, sides=6)
            
        # Safety locking clip pin
        mat_safety = Matrix.Translation(Vector((bx_center, y_pos + y_dir * 0.025, z_pos + 0.010)))
        add_transformed_cylinder(bm, 0.005, 0.040, mat_safety @ Matrix.Rotation(math.pi/2, 4, 'X'), sides=6)

def add_wire_mesh_deck(bm, x_start, x_end, frame_depth=1.0, z_pos=0.0):
    """Builds industrial wire mesh decking panels with waterfall edges and support channels."""
    span_x = x_end - x_start
    num_panels = 2
    panel_w = (span_x - 0.04) / num_panels
    
    y_front = frame_depth / 2.0 - 0.020
    y_rear = -frame_depth / 2.0 + 0.020
    
    for p_idx in range(num_panels):
        px_min = x_start + 0.020 + p_idx * panel_w
        px_max = px_min + panel_w - 0.010
        
        # Underneath U-Channel Support Struts
        channel_xs = [px_min + 0.08, (px_min + px_max) / 2.0, px_max - 0.08]
        for cx in channel_xs:
            mat_ch = Matrix.Translation(Vector((cx, 0.0, z_pos + 0.085)))
            add_transformed_box(bm, (0.040, y_front - y_rear, 0.025), mat_ch)
            # Flared ends resting on step flanges
            mat_f1 = Matrix.Translation(Vector((cx, y_front + 0.015, z_pos + 0.095)))
            add_transformed_box(bm, (0.055, 0.030, 0.006), mat_f1)
            mat_f2 = Matrix.Translation(Vector((cx, y_rear - 0.015, z_pos + 0.095)))
            add_transformed_box(bm, (0.055, 0.030, 0.006), mat_f2)
            
        # Longitudinal Wire Mesh Ribs (with Waterfall Overhang Bends)
        num_ribs = max(2, int(round((px_max - px_min) / 0.055)))
        wire_r = 0.0025
        z_wire = z_pos + 0.100
        
        for i in range(num_ribs + 1):
            wx = px_min + i * ((px_max - px_min) / max(1, num_ribs))
            p1 = Vector((wx, y_rear, z_wire))
            p2 = Vector((wx, y_front, z_wire))
            add_strut_cylinder(bm, p1, p2, wire_r, sides=6)
            
            # Front waterfall bend
            p_front_drop = Vector((wx, y_front + 0.035, z_wire - 0.045))
            add_strut_cylinder(bm, p2, p_front_drop, wire_r, sides=6)
            
            # Rear waterfall bend
            p_rear_drop = Vector((wx, y_rear - 0.035, z_wire - 0.045))
            add_strut_cylinder(bm, p1, p_rear_drop, wire_r, sides=6)
            
        # Transverse Cross Wires
        num_cross = 9
        z_cross = z_wire + wire_r * 2.0
        for j in range(num_cross):
            wy = y_rear + j * ((y_front - y_rear) / (num_cross - 1))
            add_strut_cylinder(bm, Vector((px_min, wy, z_cross)), Vector((px_max, wy, z_cross)), wire_r, sides=6)


# ------------------------------------------------------------------------------
# Assembly Construction
# ------------------------------------------------------------------------------

bm_main = bmesh.new()

FRAME_HEIGHT = 3.8
FRAME_DEPTH = 1.0
BAY_WIDTH = 2.45

# Create a 2-bay storage rack with 3 Upright Side Frames
x_frames = [-BAY_WIDTH, 0.0, BAY_WIDTH]

# 1. Build Upright Side Frames
for x_pos in x_frames:
    add_upright_frame(bm_main, x_pos, frame_depth=FRAME_DEPTH, frame_height=FRAME_HEIGHT)

# 2. Build Beams and Wire Decking Shelves (4 levels)
shelf_levels = [0.40, 1.30, 2.20, 3.10]

for z_lvl in shelf_levels:
    for bay_idx in range(len(x_frames) - 1):
        x_start = x_frames[bay_idx] + 0.040
        x_end = x_frames[bay_idx + 1] - 0.040
        
        # Front Beam
        add_step_beam(bm_main, x_start, x_end, y_pos=FRAME_DEPTH/2.0, z_pos=z_lvl, is_front_beam=True)
        # Rear Beam
        add_step_beam(bm_main, x_start, x_end, y_pos=-FRAME_DEPTH/2.0, z_pos=z_lvl, is_front_beam=False)
        # Wire Mesh Decking Panel
        add_wire_mesh_deck(bm_main, x_start, x_end, frame_depth=FRAME_DEPTH, z_pos=z_lvl)

# ------------------------------------------------------------------------------
# Final Mesh Object Generation
# ------------------------------------------------------------------------------

mesh_data = bpy.data.meshes.new("IndustrialWarehouseStorageRack")
bm_main.to_mesh(mesh_data)
bm_main.free()

rack_object = bpy.data.objects.new("IndustrialWarehouseStorageRack", mesh_data)
bpy.context.collection.objects.link(rack_object)

rack_object.location = (0, 0, 0)