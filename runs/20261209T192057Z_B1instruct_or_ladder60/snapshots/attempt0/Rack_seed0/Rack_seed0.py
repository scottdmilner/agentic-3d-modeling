import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# -----------------------------------------------------------------------------
# 1. SCENE CLEANUP
# -----------------------------------------------------------------------------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in collection:
            collection.remove(item)

# -----------------------------------------------------------------------------
# 2. MATERIALS SETUP
# -----------------------------------------------------------------------------
def build_materials():
    # Material 1: Dark Steel Uprights & Frame
    mat_frame = bpy.data.materials.new(name="DarkSteel_Upright")
    mat_frame.use_nodes = True
    nodes = mat_frame.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.035, 0.038, 0.042, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.88
        bsdf.inputs["Roughness"].default_value = 0.32

    # Material 2: Horizontal Beams (Dark Gunmetal Industrial Steel)
    mat_beam = bpy.data.materials.new(name="DarkSteel_Beam")
    mat_beam.use_nodes = True
    nodes = mat_beam.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.045, 0.050, 0.055, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.28

    # Material 3: Galvanized Wire Decking & Hardware
    mat_galv = bpy.data.materials.new(name="Galvanized_Steel")
    mat_galv.use_nodes = True
    nodes = mat_galv.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.52, 0.55, 0.58, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.92
        bsdf.inputs["Roughness"].default_value = 0.22

    return mat_frame, mat_beam, mat_galv

# -----------------------------------------------------------------------------
# 3. GEOMETRY GENERATORS
# -----------------------------------------------------------------------------

def build_upright_post_mesh(height=3.8, slot_pitch=0.06, solid_h=0.02):
    """Creates a perforated C-channel upright post with clean quad perforations."""
    mesh = bpy.data.meshes.new("UprightPostMesh")
    bm = bmesh.new()

    N = int(height / slot_pitch)

    p_outer = [
        (-0.020, -0.030),
        (-0.040, -0.030),
        (-0.040,  0.030),
        (-0.012,  0.030),
        ( 0.012,  0.030),
        ( 0.040,  0.030),
        ( 0.040, -0.030),
        ( 0.020, -0.030)
    ]

    p_inner = [
        (-0.020, -0.026),
        (-0.036, -0.026),
        (-0.036,  0.026),
        (-0.012,  0.026),
        ( 0.012,  0.026),
        ( 0.036,  0.026),
        ( 0.036, -0.026),
        ( 0.020, -0.026)
    ]

    profile_2d = p_outer + p_inner

    levels_z = []
    for m in range(N):
        levels_z.append((m * slot_pitch, 'solid_start'))
        levels_z.append((m * slot_pitch + solid_h, 'slot_start'))
    levels_z.append((N * slot_pitch, 'top'))

    v_grid = []
    for z, l_type in levels_z:
        layer = [bm.verts.new((x, y, z)) for x, y in profile_2d]
        v_grid.append(layer)

    num_levels = len(levels_z)
    for i in range(num_levels - 1):
        z_curr, type_curr = levels_z[i]
        v_low = v_grid[i]
        v_high = v_grid[i+1]
        is_solid = (type_curr == 'solid_start')

        # Outer faces
        for j in range(7):
            if not is_solid and j == 3:
                continue
            bm.faces.new([v_low[j], v_low[j+1], v_high[j+1], v_high[j]])

        # Inner faces
        for j in range(8, 15):
            if not is_solid and j == 11:
                continue
            bm.faces.new([v_low[j], v_low[j+1], v_high[j+1], v_high[j]])

        # Lip ends
        bm.faces.new([v_low[0], v_low[8], v_high[8], v_high[0]])
        bm.faces.new([v_low[7], v_high[7], v_high[15], v_low[15]])

        # Slot geometry
        if not is_solid:
            bm.faces.new([v_low[3], v_high[3], v_high[11], v_low[11]])
            bm.faces.new([v_low[4], v_low[12], v_high[12], v_high[4]])
            bm.faces.new([v_low[3], v_low[11], v_low[12], v_low[4]])
            bm.faces.new([v_high[3], v_high[4], v_high[12], v_high[11]])

    # Base & Top caps
    v0 = v_grid[0]
    for j in range(7):
        bm.faces.new([v0[j], v0[j+1], v0[j+9], v0[j+8]])

    vt = v_grid[-1]
    for j in range(7):
        bm.faces.new([vt[j], vt[j+8], vt[j+9], vt[j+1]])

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_foot_plate():
    """Foot plate with anchor bolts."""
    bm = bmesh.new()
    
    # Base plate box (130mm x 130mm x 8mm)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.13, 0.13, 0.008), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 0.004), verts=bm.verts)

    # Add 4 hex anchor bolts
    for bx in (-0.045, 0.045):
        for by in (-0.045, 0.045):
            hex_bm = bmesh.new()
            bmesh.ops.create_cone(hex_bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.01, radius2=0.01, depth=0.008)
            bmesh.ops.translate(hex_bm, vec=(bx, by, 0.012), verts=hex_bm.verts)
            
            wash_bm = bmesh.new()
            bmesh.ops.create_cone(wash_bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.016, radius2=0.016, depth=0.002)
            bmesh.ops.translate(wash_bm, vec=(bx, by, 0.009), verts=wash_bm.verts)
            
            for v in hex_bm.verts:
                bm.verts.new(v.co)
            for v in wash_bm.verts:
                bm.verts.new(v.co)
            
            hex_bm.free()
            wash_bm.free()

    mesh = bpy.data.meshes.new("FootPlate")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_truss_brace(p1, p2, width=0.03, depth=0.02):
    """Creates a C-channel truss strut between p1 and p2."""
    bm = bmesh.new()
    v_dir = p2 - p1
    length = v_dir.length
    if length < 1e-5:
        bm.free()
        return None

    z_axis = v_dir.normalized()
    up = Vector((1, 0, 0)) if abs(z_axis.x) < 0.9 else Vector((0, 1, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    rot_matrix = Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z)
    ))

    w2, d2, t = width / 2.0, depth / 2.0, 0.0025
    outer_p = [(-w2, -d2), (-w2, d2), (w2, d2), (w2, -d2)]
    inner_p = [(-w2+t, -d2), (-w2+t, d2-t), (w2-t, d2-t), (w2-t, -d2)]

    v_start_out = [bm.verts.new(p1 + rot_matrix @ Vector((px, py, 0))) for px, py in outer_p]
    v_start_in  = [bm.verts.new(p1 + rot_matrix @ Vector((px, py, 0))) for px, py in inner_p]
    v_end_out   = [bm.verts.new(p2 + rot_matrix @ Vector((px, py, 0))) for px, py in outer_p]
    v_end_in    = [bm.verts.new(p2 + rot_matrix @ Vector((px, py, 0))) for px, py in inner_p]

    for i in range(3):
        bm.faces.new([v_start_out[i], v_start_out[i+1], v_end_out[i+1], v_end_out[i]])
        bm.faces.new([v_start_in[i], v_end_in[i], v_end_in[i+1], v_start_in[i+1]])

    bm.faces.new([v_start_out[0], v_end_out[0], v_end_in[0], v_start_in[0]])
    bm.faces.new([v_start_out[3], v_start_in[3], v_end_in[3], v_end_out[3]])

    for i in range(3):
        bm.faces.new([v_start_out[i], v_start_in[i], v_start_in[i+1], v_start_out[i+1]])
        bm.faces.new([v_end_out[i], v_end_out[i+1], v_end_in[i+1], v_end_in[i]])

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BraceStrut")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_step_beam(length=2.64):
    """Horizontal step beam with connector end brackets."""
    bm = bmesh.new()

    t = 0.003
    prof_outer = [
        (0.000, 0.000),
        (0.040, 0.000),
        (0.040, -0.022),
        (0.055, -0.022),
        (0.055, -0.095),
        (0.015, -0.095),
    ]

    prof_inner = [
        (0.000, -t),
        (0.040 - t, -t),
        (0.040 - t, -0.022 - t),
        (0.055 - t, -0.022 - t),
        (0.055 - t, -0.095 + t),
        (0.015, -0.095 + t),
    ]

    x_min = -length / 2.0
    x_max = length / 2.0

    verts_start_out = [bm.verts.new((x_min, py, pz)) for py, pz in prof_outer]
    verts_start_in  = [bm.verts.new((x_min, py, pz)) for py, pz in prof_inner]
    verts_end_out   = [bm.verts.new((x_max, py, pz)) for py, pz in prof_outer]
    verts_end_in    = [bm.verts.new((x_max, py, pz)) for py, pz in prof_inner]

    num_p = len(prof_outer)
    for i in range(num_p - 1):
        bm.faces.new([verts_start_out[i], verts_end_out[i], verts_end_out[i+1], verts_start_out[i+1]])
        bm.faces.new([verts_start_in[i], verts_start_in[i+1], verts_end_in[i+1], verts_end_in[i]])

    for i in range(num_p - 1):
        bm.faces.new([verts_start_out[i], verts_start_in[i], verts_start_in[i+1], verts_start_out[i+1]])
        bm.faces.new([verts_end_out[i], verts_end_out[i+1], verts_end_in[i+1], verts_end_in[i]])

    # End Bracket Plates
    for x_pos, flip in [(x_min - 0.004, -1), (x_max + 0.004, 1)]:
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.008, 0.075, 0.130), verts=bm.verts[-8:])
        bmesh.ops.translate(bm, vec=(x_pos, 0.030, -0.050), verts=bm.verts[-8:])

        for hook_z in (-0.02, -0.06, -0.10):
            bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.015, 0.012, 0.020), verts=bm.verts[-8:])
            bmesh.ops.translate(bm, vec=(x_pos + flip * 0.010, 0.060, hook_z), verts=bm.verts[-8:])

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("StepBeam")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_wire_deck_section(width=0.86, depth=0.96):
    """Creates a wire mesh decking panel with support channels."""
    bm = bmesh.new()

    # 1. Support U-Channels
    num_supports = 3
    for s_idx in range(num_supports):
        sx = -width / 2.0 + (s_idx + 0.5) * (width / num_supports)
        chan_bm = bmesh.new()
        bmesh.ops.create_cube(chan_bm, size=1.0)
        bmesh.ops.scale(chan_bm, vec=(0.040, depth, 0.020), verts=chan_bm.verts)
        bmesh.ops.translate(chan_bm, vec=(sx, 0, -0.010), verts=chan_bm.verts)

        for v in chan_bm.verts:
            bm.verts.new(v.co)
        chan_bm.free()

    # 2. Longitudinal Wires (Y direction with front/back waterfall drops)
    num_long_wires = 12
    r_wire = 0.0025
    for i in range(num_long_wires):
        wx = -width / 2.0 + (i + 0.5) * (width / num_long_wires)
        
        p_front_drop = Vector((wx,  depth / 2.0 + 0.015, -0.030))
        p_front_top  = Vector((wx,  depth / 2.0 + 0.015,  0.002))
        p_rear_top   = Vector((wx, -depth / 2.0 - 0.015,  0.002))
        p_rear_drop  = Vector((wx, -depth / 2.0 - 0.015, -0.030))

        wire_pts = [p_front_drop, p_front_top, p_rear_top, p_rear_drop]
        for seg in range(len(wire_pts) - 1):
            w_bm = bmesh.new()
            p1, p2 = wire_pts[seg], wire_pts[seg+1]
            vec = p2 - p1
            length = vec.length
            if length < 1e-4:
                continue
            
            bmesh.ops.create_cone(w_bm, cap_ends=True, cap_tris=False, segments=6, radius1=r_wire, radius2=r_wire, depth=length)
            
            rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix().to_4x4()
            center = (p1 + p2) * 0.5
            trans = Matrix.Translation(center) @ rot
            bmesh.ops.transform(w_bm, matrix=trans, verts=w_bm.verts)

            for v in w_bm.verts:
                bm.verts.new(v.co)
            w_bm.free()

    # 3. Transverse Wires (X direction)
    num_trans_wires = 10
    for j in range(num_trans_wires):
        wy = -depth / 2.0 + (j + 0.5) * (depth / num_trans_wires)
        w_bm = bmesh.new()
        bmesh.ops.create_cone(w_bm, cap_ends=True, cap_tris=False, segments=6, radius1=r_wire, radius2=r_wire, depth=width)
        
        rot = Matrix.Rotation(math.radians(90), 4, 'Y')
        trans = Matrix.Translation(Vector((0, wy, 0.005))) @ rot
        bmesh.ops.transform(w_bm, matrix=trans, verts=w_bm.verts)

        for v in w_bm.verts:
            bm.verts.new(v.co)
        w_bm.free()

    mesh = bpy.data.meshes.new("WireDeck")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


# -----------------------------------------------------------------------------
# 4. ASSEMBLY BUILDER
# -----------------------------------------------------------------------------
def assemble_warehouse_rack():
    clear_scene()
    mat_frame, mat_beam, mat_galv = build_materials()

    total_height = 3.80
    bay_width    = 2.70
    rack_depth   = 1.00
    
    half_w = bay_width / 2.0
    half_d = rack_depth / 2.0

    # 1. UPRIGHT POSTS (4 Corner Posts)
    post_mesh = build_upright_post_mesh(height=total_height)
    foot_mesh = create_foot_plate()

    posts_info = [
        ("Upright_FL", -half_w,  half_d, 0),
        ("Upright_RL", -half_w, -half_d, math.pi),
        ("Upright_FR",  half_w,  half_d, 0),
        ("Upright_RR",  half_w, -half_d, math.pi),
    ]

    for name, px, py, rz in posts_info:
        obj_post = bpy.data.objects.new(name, post_mesh)
        obj_post.location = (px, py, 0)
        obj_post.rotation_euler = (0, 0, rz)
        obj_post.data.materials.append(mat_frame)
        bpy.context.collection.objects.link(obj_post)

        obj_foot = bpy.data.objects.new(f"Foot_{name}", foot_mesh)
        obj_foot.location = (px, py, 0)
        obj_foot.data.materials.append(mat_frame)
        bpy.context.collection.objects.link(obj_foot)

    # 2. SIDE FRAME BRACING (TRUSSES)
    z_nodes = [0.15, 0.75, 1.35, 1.95, 2.55, 3.15, 3.70]

    for side_x in (-half_w, half_w):
        # Horizontal Braces
        for z_h in (z_nodes[0], z_nodes[-1]):
            p1 = Vector((side_x,  half_d - 0.04, z_h))
            p2 = Vector((side_x, -half_d + 0.04, z_h))
            b_mesh = create_truss_brace(p1, p2)
            if b_mesh:
                obj = bpy.data.objects.new("Brace_H", b_mesh)
                obj.data.materials.append(mat_frame)
                bpy.context.collection.objects.link(obj)

        # Diagonal Braces
        for i in range(len(z_nodes) - 1):
            z1, z2 = z_nodes[i], z_nodes[i+1]
            y1 = (half_d - 0.04) if (i % 2 == 0) else (-half_d + 0.04)
            y2 = (-half_d + 0.04) if (i % 2 == 0) else (half_d - 0.04)
            p1 = Vector((side_x, y1, z1))
            p2 = Vector((side_x, y2, z2))
            b_mesh = create_truss_brace(p1, p2)
            if b_mesh:
                obj = bpy.data.objects.new("Brace_D", b_mesh)
                obj.data.materials.append(mat_frame)
                bpy.context.collection.objects.link(obj)

    # 3. HORIZONTAL BEAMS & SHELVING LEVELS
    beam_levels_z = [0.45, 1.25, 2.05, 2.85, 3.65]
    step_beam_mesh = create_step_beam(length=bay_width)
    wire_deck_mesh = create_wire_deck_section(width=bay_width / 3.0 - 0.02, depth=rack_depth - 0.04)

    for lvl_idx, b_z in enumerate(beam_levels_z):
        # Front Beam
        obj_bf = bpy.data.objects.new(f"Beam_Front_Lvl{lvl_idx+1}", step_beam_mesh)
        obj_bf.location = (0, half_d - 0.035, b_z)
        obj_bf.rotation_euler = (0, 0, 0)
        obj_bf.data.materials.append(mat_beam)
        bpy.context.collection.objects.link(obj_bf)

        # Rear Beam
        obj_br = bpy.data.objects.new(f"Beam_Rear_Lvl{lvl_idx+1}", step_beam_mesh)
        obj_br.location = (0, -half_d + 0.035, b_z)
        obj_br.rotation_euler = (0, 0, math.pi)
        obj_br.data.materials.append(mat_beam)
        bpy.context.collection.objects.link(obj_br)

        # Wire Deck Panels
        for deck_idx in range(3):
            dx = -half_w + (deck_idx + 0.5) * (bay_width / 3.0)
            obj_deck = bpy.data.objects.new(f"WireDeck_Lvl{lvl_idx+1}_Sec{deck_idx+1}", wire_deck_mesh)
            obj_deck.location = (dx, 0, b_z - 0.005)
            obj_deck.data.materials.append(mat_galv)
            bpy.context.collection.objects.link(obj_deck)

    bpy.ops.object.select_all(action='SELECT')

# Execute assembly
assemble_warehouse_rack()