import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ==========================================
# 1. SCENE CLEANUP & INITIALIZATION
# ==========================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Clean orphan data blocks
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ==========================================
# 2. MATERIAL CREATION
# ==========================================
def create_material(name, color, metallic=0.5, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_upright = create_material("DarkSteel_Upright", (0.15, 0.17, 0.20, 1.0), metallic=0.85, roughness=0.35)
mat_beam = create_material("SafetyOrange_Beam", (0.85, 0.25, 0.05, 1.0), metallic=0.2, roughness=0.4)
mat_wire = create_material("GalvanizedWire", (0.65, 0.68, 0.72, 1.0), metallic=0.9, roughness=0.25)
mat_guard = create_material("SafetyYellow_Guard", (0.90, 0.65, 0.05, 1.0), metallic=0.1, roughness=0.3)
mat_hardware = create_material("ZincHardware", (0.75, 0.78, 0.80, 1.0), metallic=0.95, roughness=0.2)

# ==========================================
# 3. GEOMETRY GENERATORS
# ==========================================

def create_upright_post_mesh(name, height=4.2):
    """Generates a perforated C-channel upright post."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    seg_h = 0.075
    num_segs = int(height / seg_h)
    
    # 2D cross-section profile coordinates
    prof = [
        (-0.040,  0.030), # 0: Front outer left
        (-0.030,  0.030), # 1: Front hole1 left
        (-0.010,  0.030), # 2: Front hole1 right
        ( 0.000,  0.030), # 3: Front center
        ( 0.010,  0.030), # 4: Front hole2 left
        ( 0.030,  0.030), # 5: Front hole2 right
        ( 0.040,  0.030), # 6: Front outer right
        ( 0.040, -0.030), # 7: Side right back
        ( 0.022, -0.030), # 8: Lip right inner
        (-0.040, -0.030), # 9: Side left back
        (-0.022, -0.030), # 10: Lip left inner
    ]
    
    rings = []
    for s in range(num_segs):
        z0 = s * seg_h
        z1 = z0 + 0.015
        z2 = z0 + 0.060
        
        for z_val in (z0, z1, z2):
            ring = [bm.verts.new((pt[0], pt[1], z_val)) for pt in prof]
            rings.append((ring, z_val))
            
    z_top = num_segs * seg_h
    ring_top = [bm.verts.new((pt[0], pt[1], z_top)) for pt in prof]
    rings.append((ring_top, z_top))
    
    # Perimeter edge mapping
    perimeter = [(0,1), (1,2), (2,3), (3,4), (4,5), (5,6), (6,7), (7,8), (0,9), (9,10)]
    
    for r in range(len(rings) - 1):
        r1_verts = rings[r][0]
        r2_verts = rings[r+1][0]
        step_type = r % 3
        
        for seg_idx, (v_a, v_b) in enumerate(perimeter):
            # Skip faces at hole locations in middle section of segment
            if step_type == 1 and seg_idx in (1, 4):
                continue
            
            v1 = r1_verts[v_a]
            v2 = r1_verts[v_b]
            v3 = r2_verts[v_b]
            v4 = r2_verts[v_a]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_upright)
    
    # Solidify to give metal sheet thickness
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0035
    mod_sol.offset = -1.0
    
    return obj

def add_box_strut(bm, p1, p2, width=0.032, depth=0.024):
    """Helper to append a tubular/channel strut between two points."""
    v_dir = (p2 - p1).normalized()
    z_axis = Vector((0, 0, 1))
    x_axis = Vector((1, 0, 0))
    
    y_local = v_dir.cross(x_axis).normalized()
    if y_local.length == 0:
        y_local = Vector((0, 1, 0))
    x_local = y_local.cross(v_dir).normalized()
    
    hw = width / 2.0
    hd = depth / 2.0
    
    offsets = [
        -x_local * hw - y_local * hd,
         x_local * hw - y_local * hd,
         x_local * hw + y_local * hd,
        -x_local * hw + y_local * hd,
    ]
    
    v_start = [bm.verts.new(p1 + off) for off in offsets]
    v_end = [bm.verts.new(p2 + off) for off in offsets]
    
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((v_start[i], v_start[ni], v_end[ni], v_end[i]))

def build_upright_frame(name, x_pos, depth=1.0, height=4.2):
    """Builds a complete side frame (2 upright posts + footplates + diagonal/horizontal bracing)."""
    frame_obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(frame_obj)
    
    y_front = depth / 2.0
    y_back = -depth / 2.0
    
    # Posts
    post1 = create_upright_post_mesh(f"{name}_PostFront", height)
    post1.location = (x_pos, y_front, 0)
    post1.parent = frame_obj
    bpy.context.collection.objects.link(post1)
    
    post2 = create_upright_post_mesh(f"{name}_PostBack", height)
    post2.location = (x_pos, y_back, 0)
    post2.rotation_euler = (0, 0, math.pi)
    post2.parent = frame_obj
    bpy.context.collection.objects.link(post2)
    
    # Footplates & Bracing Mesh
    mesh = bpy.data.meshes.new(f"{name}_Bracing_Mesh")
    bm = bmesh.new()
    
    # Footplates
    for y_p in (y_front, y_back):
        b_min = Vector((x_pos - 0.065, y_p - 0.06, 0.0))
        b_max = Vector((x_pos + 0.065, y_p + 0.06, 0.008))
        
        # Plate box
        v0 = bm.verts.new((b_min.x, b_min.y, b_min.z))
        v1 = bm.verts.new((b_max.x, b_min.y, b_min.z))
        v2 = bm.verts.new((b_max.x, b_max.y, b_min.z))
        v3 = bm.verts.new((b_min.x, b_max.y, b_min.z))
        v4 = bm.verts.new((b_min.x, b_min.y, b_max.z))
        v5 = bm.verts.new((b_max.x, b_min.y, b_max.z))
        v6 = bm.verts.new((b_max.x, b_max.y, b_max.z))
        v7 = bm.verts.new((b_min.x, b_max.y, b_max.z))
        
        bm.faces.new((v0, v3, v2, v1))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v3, v0, v4, v7))
        
    # Diagonal & Horizontal Bracing Pattern
    y_inner_front = y_front - 0.03
    y_inner_back = y_back + 0.03
    
    bracing_z_points = [0.12, 0.65, 1.25, 1.85, 2.45, 3.05, 3.65, 4.15]
    
    # Bottom Horizontal Brace
    add_box_strut(bm, Vector((x_pos, y_inner_back, bracing_z_points[0])), Vector((x_pos, y_inner_front, bracing_z_points[0])))
    
    # Zig-Zag Diagonals
    for i in range(len(bracing_z_points) - 1):
        z_start = bracing_z_points[i]
        z_end = bracing_z_points[i+1]
        
        if i % 2 == 0:
            p_a = Vector((x_pos, y_inner_back, z_start))
            p_b = Vector((x_pos, y_inner_front, z_end))
        else:
            p_a = Vector((x_pos, y_inner_front, z_start))
            p_b = Vector((x_pos, y_inner_back, z_end))
            
        add_box_strut(bm, p_a, p_b)
        
    # Top Horizontal Brace
    add_box_strut(bm, Vector((x_pos, y_inner_back, bracing_z_points[-1])), Vector((x_pos, y_inner_front, bracing_z_points[-1])))
    
    bm.to_mesh(mesh)
    bm.free()
    
    bracing_obj = bpy.data.objects.new(f"{name}_Bracing", mesh)
    bracing_obj.data.materials.append(mat_upright)
    bracing_obj.parent = frame_obj
    bpy.context.collection.objects.link(bracing_obj)
    
    return frame_obj

def build_horizontal_beam(name, span_width=2.6, y_pos=0.5, z_pos=1.0):
    """Creates a horizontal step beam with end brackets and locking pins."""
    beam_obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(beam_obj)
    
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    
    half_w = span_width / 2.0 - 0.04
    
    # Step beam cross section profile (Y, Z)
    # Step faces inward toward rack center
    y_sign = -1.0 if y_pos > 0 else 1.0
    
    profile = [
        (0.000 * y_sign, -0.055),
        (0.045 * y_sign, -0.055),
        (0.045 * y_sign,  0.055),
        (0.020 * y_sign,  0.055),
        (0.020 * y_sign,  0.025),
        (0.000 * y_sign,  0.025),
    ]
    
    # Create beam extrusions
    v_left = [bm.verts.new((-half_w, y_pos + pt[0], z_pos + pt[1])) for pt in profile]
    v_right = [bm.verts.new((half_w, y_pos + pt[0], z_pos + pt[1])) for pt in profile]
    
    for i in range(len(profile)):
        ni = (i + 1) % len(profile)
        bm.faces.new((v_left[i], v_left[ni], v_right[ni], v_right[i]))
        
    bm.faces.new(reversed(v_left))
    bm.faces.new(v_right)
    
    # End Connector Brackets
    for x_side in (-half_w, half_w):
        x_min = x_side - 0.008 if x_side > 0 else x_side - 0.002
        x_max = x_side + 0.002 if x_side > 0 else x_side + 0.008
        
        b_min = Vector((x_min, y_pos - 0.04, z_pos - 0.08))
        b_max = Vector((x_max, y_pos + 0.04, z_pos + 0.08))
        
        v0 = bm.verts.new((b_min.x, b_min.y, b_min.z))
        v1 = bm.verts.new((b_max.x, b_min.y, b_min.z))
        v2 = bm.verts.new((b_max.x, b_max.y, b_min.z))
        v3 = bm.verts.new((b_min.x, b_max.y, b_min.z))
        v4 = bm.verts.new((b_min.x, b_min.y, b_max.z))
        v5 = bm.verts.new((b_max.x, b_min.y, b_max.z))
        v6 = bm.verts.new((b_max.x, b_max.y, b_max.z))
        v7 = bm.verts.new((b_min.x, b_max.y, b_max.z))
        
        bm.faces.new((v0, v3, v2, v1))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v3, v0, v4, v7))
        
    bm.to_mesh(mesh)
    bm.free()
    
    main_obj = bpy.data.objects.new(f"{name}_Main", mesh)
    main_obj.data.materials.append(mat_beam)
    main_obj.parent = beam_obj
    bpy.context.collection.objects.link(main_obj)
    
    # Safety Pin Details
    pin_mesh = bpy.data.meshes.new(f"{name}_Pins")
    bm_pin = bmesh.new()
    for x_side in (-half_w - 0.003, half_w + 0.003):
        p_center = Vector((x_side, y_pos + (0.045 * y_sign), z_pos - 0.03))
        bmesh.ops.create_cone(
            bm_pin,
            cap_ends=True,
            radius1=0.006,
            radius2=0.006,
            depth=0.03,
            matrix=Matrix.Translation(p_center) @ Matrix.Rotation(math.pi/2, 4, 'X')
        )
    bm_pin.to_mesh(pin_mesh)
    bm_pin.free()
    
    pin_obj = bpy.data.objects.new(f"{name}_Pins", pin_mesh)
    pin_obj.data.materials.append(mat_guard)
    pin_obj.parent = beam_obj
    bpy.context.collection.objects.link(pin_obj)
    
    return beam_obj

def build_wire_decking(name, z_pos, width=2.5, depth=1.0):
    """Creates industrial wire mesh decking with under-support channels and waterfall edges."""
    deck_obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(deck_obj)
    
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    
    half_w = width / 2.0 - 0.05
    half_d = depth / 2.0 - 0.02
    
    # 1. Under-Support U-Channels (4 spanning front-to-back)
    num_supports = 4
    x_coords = [-half_w + i * (2 * half_w / (num_supports - 1)) for i in range(num_supports)]
    
    for xc in x_coords:
        add_box_strut(
            bm,
            Vector((xc, -half_d + 0.02, z_pos + 0.01)),
            Vector((xc,  half_d - 0.02, z_pos + 0.01)),
            width=0.04,
            depth=0.025
        )
        
    # 2. Longitudinal Wires (Left-to-Right)
    num_long_wires = 12
    for i in range(num_long_wires):
        yc = -half_d + 0.04 + i * ((2 * half_d - 0.08) / (num_long_wires - 1))
        add_box_strut(
            bm,
            Vector((-half_w, yc, z_pos + 0.026)),
            Vector(( half_w, yc, z_pos + 0.026)),
            width=0.005,
            depth=0.005
        )
        
    # 3. Transverse Waterfall Wires (Front-to-Back over beams)
    num_trans_wires = 32
    for i in range(num_trans_wires):
        xc = -half_w + i * ((2 * half_w) / (num_trans_wires - 1))
        wire_z = z_pos + 0.031
        
        # Path with waterfall bends at front and back
        p_front_down = Vector((xc,  half_d + 0.025, z_pos - 0.015))
        p_front_top  = Vector((xc,  half_d + 0.015, wire_z))
        p_back_top   = Vector((xc, -half_d - 0.015, wire_z))
        p_back_down  = Vector((xc, -half_d - 0.025, z_pos - 0.015))
        
        add_box_strut(bm, p_back_down, p_back_top, width=0.005, depth=0.005)
        add_box_strut(bm, p_back_top, p_front_top, width=0.005, depth=0.005)
        add_box_strut(bm, p_front_top, p_front_down, width=0.005, depth=0.005)
        
    bm.to_mesh(mesh)
    bm.free()
    
    main_obj = bpy.data.objects.new(f"{name}_Main", mesh)
    main_obj.data.materials.append(mat_wire)
    main_obj.parent = deck_obj
    bpy.context.collection.objects.link(main_obj)
    
    return deck_obj

def build_column_protector(name, x_pos, y_pos):
    """Creates a heavy-duty floor guard at the base of front upright posts."""
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    
    h = 0.40
    w = 0.14
    d = 0.14
    
    # Outer V/U guard shell
    profile = [
        (-w/2,  d/2),
        (-w/2, -d/2),
        ( w/2, -d/2),
        ( w/2,  d/2),
        ( w/2 - 0.015,  d/2),
        ( w/2 - 0.015, -d/2 + 0.015),
        (-w/2 + 0.015, -d/2 + 0.015),
        (-w/2 + 0.015,  d/2),
    ]
    
    v_bottom = [bm.verts.new((pt[0] + x_pos, pt[1] + y_pos + 0.02, 0.0)) for pt in profile]
    v_top    = [bm.verts.new((pt[0] + x_pos, pt[1] + y_pos + 0.02, h)) for pt in profile]
    
    for i in range(len(profile)):
        ni = (i + 1) % len(profile)
        bm.faces.new((v_bottom[i], v_bottom[ni], v_top[ni], v_top[i]))
        
    bm.faces.new(reversed(v_bottom))
    bm.faces.new(v_top)
    
    # Foot plate tabs with anchor bolts
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        radius1=0.012,
        radius2=0.012,
        depth=0.03,
        matrix=Matrix.Translation((x_pos - 0.09, y_pos - 0.04, 0.015))
    )
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        radius1=0.012,
        radius2=0.012,
        depth=0.03,
        matrix=Matrix.Translation((x_pos + 0.09, y_pos - 0.04, 0.015))
    )
    
    bm.to_mesh(mesh)
    bm.free()
    
    guard_obj = bpy.data.objects.new(name, mesh)
    guard_obj.data.materials.append(mat_guard)
    bpy.context.collection.objects.link(guard_obj)
    
    return guard_obj

# ==========================================
# 4. ASSEMBLY
# ==========================================
def assemble_warehouse_rack():
    rack_master = bpy.data.objects.new("Warehouse_Storage_Rack", None)
    bpy.context.collection.objects.link(rack_master)
    
    frame_spacing = 2.7
    rack_depth = 1.05
    rack_height = 4.2
    
    # 1. Left & Right Upright Frames
    left_frame = build_upright_frame("Left_Frame", x_pos=-frame_spacing/2, depth=rack_depth, height=rack_height)
    right_frame = build_upright_frame("Right_Frame", x_pos=frame_spacing/2, depth=rack_depth, height=rack_height)
    
    left_frame.parent = rack_master
    right_frame.parent = rack_master
    
    # 2. Horizontal Beam Levels & Wire Decking
    beam_levels_z = [0.25, 1.45, 2.65, 3.85]
    
    for idx, z in enumerate(beam_levels_z):
        # Front Beam
        fb = build_horizontal_beam(f"Level_{idx+1}_FrontBeam", span_width=frame_spacing, y_pos=rack_depth/2, z_pos=z)
        fb.parent = rack_master
        
        # Back Beam
        bb = build_horizontal_beam(f"Level_{idx+1}_BackBeam", span_width=frame_spacing, y_pos=-rack_depth/2, z_pos=z)
        bb.parent = rack_master
        
        # Wire Decking Mesh
        deck = build_wire_decking(f"Level_{idx+1}_WireDecking", z_pos=z, width=frame_spacing, depth=rack_depth)
        deck.parent = rack_master
        
    # 3. Base Column Protectors
    guard_left = build_column_protector("Guard_FrontLeft", x_pos=-frame_spacing/2, y_pos=rack_depth/2)
    guard_right = build_column_protector("Guard_FrontRight", x_pos=frame_spacing/2, y_pos=rack_depth/2)
    
    guard_left.parent = rack_master
    guard_right.parent = rack_master
    
    # 4. Collapse all sub-objects into single neat main mesh object
    bpy.ops.object.select_all(action='DESELECT')
    
    def get_all_children(obj):
        children = []
        for child in obj.children:
            children.append(child)
            children.extend(get_all_children(child))
        return children

    all_objs = get_all_children(rack_master)
    mesh_objs = [o for o in all_objs if o.type == 'MESH']
    
    for o in mesh_objs:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.duplicate()
    
    dup_objs = bpy.context.selected_objects
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Warehouse_Storage_Rack"
    final_obj.parent = None
    
    # Clean up temporary construction empty nodes
    for o in all_objs + [rack_master]:
        bpy.data.objects.remove(o, do_unlink=True)
        
    # Ensure origin is at floor center (0,0,0)
    final_obj.location = (0, 0, 0)
    
    return final_obj

# Execute Assembly
final_rack = assemble_warehouse_rack()
final_rack.select_set(True)
bpy.context.view_layer.objects.active = final_rack