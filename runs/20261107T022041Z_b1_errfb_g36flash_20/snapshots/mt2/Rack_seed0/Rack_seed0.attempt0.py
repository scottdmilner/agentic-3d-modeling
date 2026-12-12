import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default scene objects."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_material(name, color, metallic=0.8, roughness=0.3):
    """Create a basic PBR material without textures."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def create_upright_post_mesh(height, pitch=0.075):
    """Generate a high-detail roll-formed perforated C-channel upright post."""
    bm = bmesh.new()
    
    # 2D front panel grid (with 2 vertical slots)
    x_coords = [-0.045, -0.026, -0.014, -0.005, 0.005, 0.014, 0.026, 0.045]
    z_coords = [0.0, 0.016, 0.059, pitch]
    
    # 1. Build front face grid for 1 segment
    v_front = {}
    for zi, z in enumerate(z_coords):
        for xi, x in enumerate(x_coords):
            v_front[(xi, zi)] = bm.verts.new((x, 0.0, z))
            
    # Bottom strip quads
    for xi in range(7):
        bm.faces.new([v_front[(xi, 0)], v_front[(xi+1, 0)], v_front[(xi+1, 1)], v_front[(xi, 1)]])
    # Top strip quads
    for xi in range(7):
        bm.faces.new([v_front[(xi, 2)], v_front[(xi+1, 2)], v_front[(xi+1, 3)], v_front[(xi, 3)]])
    # Middle strip (leave slots at xi=1 and xi=5 open)
    for xi in [0, 2, 3, 4, 6]:
        bm.faces.new([v_front[(xi, 1)], v_front[(xi+1, 1)], v_front[(xi+1, 2)], v_front[(xi, 2)]])

    # 2. Side walls & return lips profile
    # Left profile (extruding from x = -0.045)
    left_profile_xy = [
        (-0.045, -0.065),
        (-0.025, -0.065),
        (-0.025, -0.050)
    ]
    # Right profile (extruding from x = +0.045)
    right_profile_xy = [
        (0.045, -0.065),
        (0.025, -0.065),
        (0.025, -0.050)
    ]

    # Create side wall vertices at z=0 and z=pitch
    v_left_bot = [v_front[(0, 0)]] + [bm.verts.new((x, y, 0.0)) for x, y in left_profile_xy]
    v_left_top = [v_front[(0, 3)]] + [bm.verts.new((x, y, pitch)) for x, y in left_profile_xy]
    
    v_right_bot = [v_front[(7, 0)]] + [bm.verts.new((x, y, 0.0)) for x, y in right_profile_xy]
    v_right_top = [v_front[(7, 3)]] + [bm.verts.new((x, y, pitch)) for x, y in right_profile_xy]

    for i in range(len(left_profile_xy)):
        bm.faces.new([v_left_bot[i], v_left_bot[i+1], v_left_top[i+1], v_left_top[i]])
        bm.faces.new([v_right_bot[i], v_right_bot[i+1], v_right_top[i+1], v_right_top[i]])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    # Finalize unit segment mesh
    mesh_segment = bpy.data.meshes.new("upright_segment")
    bm.to_mesh(mesh_segment)
    bm.free()

    # Create Object and apply Array Modifier for height
    obj = bpy.data.objects.new("Upright_Post", mesh_segment)
    count = max(1, math.floor(height / pitch))
    
    mod = obj.modifiers.new(name="Array", type='ARRAY')
    mod.count = count
    mod.relative_offset_displace[0] = 0.0
    mod.relative_offset_displace[2] = 1.0
    mod.use_merge_vertices = True
    mod.merge_threshold = 0.0005

    return obj

def build_base_plate(mat_steel, mat_yellow):
    """Create a heavy steel footplate with anchor bolts."""
    bm = bmesh.new()
    
    # Main plate box
    w, d, h = 0.15, 0.15, 0.012
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Scale(1.0, 4, (w, d, h)))
    
    mesh = bpy.data.meshes.new("base_plate")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Base_Plate", mesh)
    obj.data.materials.append(mat_steel)

    # Corner mounting bolts
    bolt_bm = bmesh.new()
    bmesh.ops.create_cone(bolt_bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.012, radius2=0.012, depth=0.02)
    bolt_mesh = bpy.data.meshes.new("anchor_bolt")
    bolt_bm.to_mesh(bolt_mesh)
    bolt_bm.free()

    for bx in [-0.055, 0.055]:
        for by in [-0.055, 0.055]:
            b_obj = bpy.data.objects.new("Anchor_Bolt", bolt_mesh)
            b_obj.location = (bx, by, h / 2 + 0.008)
            b_obj.data.materials.append(mat_yellow)
            b_obj.parent = obj
            bpy.context.collection.objects.link(b_obj)

    return obj

def build_side_bracing(rack_depth, height, mat_steel):
    """Build diagonal and horizontal truss bracing between front and rear uprights."""
    brace_obj = bpy.data.objects.new("Side_Bracing_Truss", None)

    # Parameters
    y_min = -rack_depth / 2 + 0.05
    y_max = rack_depth / 2 - 0.05
    z_min = 0.15
    z_max = height - 0.15
    
    num_bays = 7
    dz = (z_max - z_min) / num_bays

    # Helper function for channel strut
    def make_strut(p1, p2, width=0.035, thickness=0.004):
        v = Vector(p2) - Vector(p1)
        length = v.length
        
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Scale(1.0, 4, (width, thickness, length)))
        mesh = bpy.data.meshes.new("strut")
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new("Strut", mesh)
        obj.data.materials.append(mat_steel)
        
        # Position and align
        obj.location = (p1 + p2) / 2
        dir_vec = v.normalized()
        rot_quat = Vector((0, 0, 1)).rotation_difference(dir_vec)
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = rot_quat
        return obj

    # Top & Bottom horizontal braces
    b_bot = make_strut(Vector((0, y_min, z_min)), Vector((0, y_max, z_min)))
    b_top = make_strut(Vector((0, y_min, z_max)), Vector((0, y_max, z_max)))
    b_bot.parent = brace_obj
    b_top.parent = brace_obj
    bpy.context.collection.objects.link(b_bot)
    bpy.context.collection.objects.link(b_top)

    # Diagonal Z-bracing
    curr_y = y_min
    next_y = y_max
    for i in range(num_bays):
        z1 = z_min + i * dz
        z2 = z_min + (i + 1) * dz
        p1 = Vector((0, curr_y, z1))
        p2 = Vector((0, next_y, z2))
        diag = make_strut(p1, p2)
        diag.parent = brace_obj
        bpy.context.collection.objects.link(diag)
        curr_y, next_y = next_y, curr_y

    return brace_obj

def build_horizontal_beam(span_width, mat_orange, mat_steel, mat_yellow):
    """Build heavy-duty step beam with slotted end connector brackets."""
    beam_group = bpy.data.objects.new("Load_Beam_Assembly", None)

    # Main Step-Beam Profile Extrusion
    length = span_width - 0.09  # fit inside upright inner faces
    bm = bmesh.new()
    
    # Step beam cross section profile coordinates (Y, Z)
    profile = [
        (0.022, 0.050),
        (-0.022, 0.050),
        (-0.022, -0.050),
        (0.005, -0.050),
        (0.005, 0.030),   # step cutout
        (0.022, 0.030)
    ]
    
    verts_2d = [bm.verts.new((0.0, y, z)) for y, z in profile]
    face_2d = bm.faces.new(verts_2d)
    
    # Extrude along X
    res = bmesh.ops.extrude_face_region(bm, faces=[face_2d])
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMeshVert)]
    bmesh.ops.translate(bm, vec=(length, 0, 0), verts=extruded_verts)
    bmesh.ops.translate(bm, vec=(-length / 2, 0, 0), verts=bm.verts)

    beam_mesh = bpy.data.meshes.new("step_beam_mesh")
    bm.to_mesh(beam_mesh)
    bm.free()

    beam_obj = bpy.data.objects.new("Step_Beam", beam_mesh)
    beam_obj.data.materials.append(mat_orange)
    beam_obj.parent = beam_group
    bpy.context.collection.objects.link(beam_obj)

    # End Bracket Connectors (Welded to ends of beam)
    def build_end_bracket(x_pos, sign):
        bm_b = bmesh.new()
        # Angle bracket wrap-around
        bmesh.ops.create_cube(bm_b, size=1.0, matrix=Matrix.Scale(1.0, 4, (0.010, 0.095, 0.220)))
        b_mesh = bpy.data.meshes.new("end_bracket")
        bm_b.to_mesh(b_mesh)
        bm_b.free()

        bracket = bpy.data.objects.new("End_Bracket", b_mesh)
        bracket.location = (x_pos, sign * 0.005, 0.03)
        bracket.data.materials.append(mat_orange)
        bracket.parent = beam_group
        bpy.context.collection.objects.link(bracket)

        # Locking pins / drop hooks on bracket back
        for z_off in [-0.075, 0.0, 0.075]:
            hook_bm = bmesh.new()
            bmesh.ops.create_cube(hook_bm, size=1.0, matrix=Matrix.Scale(1.0, 4, (0.015, 0.02, 0.025)))
            hook_mesh = bpy.data.meshes.new("hook_pin")
            hook_bm.to_mesh(hook_mesh)
            hook_bm.free()
            
            hook = bpy.data.objects.new("Hook_Pin", hook_mesh)
            hook.location = (x_pos, sign * 0.045, z_off + 0.03)
            hook.data.materials.append(mat_steel)
            hook.parent = bracket
            bpy.context.collection.objects.link(hook)

        # Safety clip pin (industrial safety yellow)
        clip_bm = bmesh.new()
        bmesh.ops.create_cylinder(clip_bm, cap_ends=True, radius=0.006, depth=0.04, segments=8)
        clip_mesh = bpy.data.meshes.new("safety_pin")
        clip_bm.to_mesh(clip_mesh)
        clip_bm.free()
        
        clip = bpy.data.objects.new("Safety_Pin", clip_mesh)
        clip.location = (x_pos - sign * 0.01, sign * 0.02, -0.04)
        clip.rotation_euler = (0, math.radians(90), 0)
        clip.data.materials.append(mat_yellow)
        clip.parent = bracket
        bpy.context.collection.objects.link(clip)

    build_end_bracket(-length / 2 - 0.005, -1)
    build_end_bracket(length / 2 + 0.005, 1)

    return beam_group

def build_wire_deck(width, depth, mat_galvanized):
    """Build drop-in industrial wire mesh decking panel with support channels."""
    deck_obj = bpy.data.objects.new("Wire_Deck_Panel", None)

    # 1. Under-support hat channels (front-to-back)
    num_supports = 3
    sp_x = (width - 0.12) / (num_supports - 1)
    
    support_bm = bmesh.new()
    bmesh.ops.create_cube(support_bm, size=1.0, matrix=Matrix.Scale(1.0, 4, (0.035, depth - 0.02, 0.025)))
    supp_mesh = bpy.data.meshes.new("support_channel")
    support_bm.to_mesh(supp_mesh)
    support_bm.free()

    for i in range(num_supports):
        sx = -width / 2 + 0.06 + i * sp_x
        s_obj = bpy.data.objects.new("Support_Channel", supp_mesh)
        s_obj.location = (sx, 0, -0.0125)
        s_obj.data.materials.append(mat_galvanized)
        s_obj.parent = deck_obj
        bpy.context.collection.objects.link(s_obj)

    # 2. Wire Mesh Grid
    # Longitudinal wires (X direction)
    num_wires_y = 7
    dy = (depth - 0.06) / (num_wires_y - 1)
    
    wire_x_bm = bmesh.new()
    bmesh.ops.create_cylinder(wire_x_bm, cap_ends=True, radius=0.003, depth=width, segments=6)
    wire_x_mesh = bpy.data.meshes.new("wire_long")
    wire_x_bm.to_mesh(wire_x_mesh)
    wire_x_bm.free()

    for j in range(num_wires_y):
        wy = -depth / 2 + 0.03 + j * dy
        w_obj = bpy.data.objects.new("Wire_Longitudinal", wire_x_mesh)
        w_obj.location = (0, wy, 0.003)
        w_obj.rotation_euler = (0, math.radians(90), 0)
        w_obj.data.materials.append(mat_galvanized)
        w_obj.parent = deck_obj
        bpy.context.collection.objects.link(w_obj)

    # Transverse wires with waterfall waterfall edges over beams (Y direction)
    num_wires_x = int(width / 0.05)
    dx = width / max(1, (num_wires_x - 1))

    # Single wire mesh curve/cylinder template
    wire_y_bm = bmesh.new()
    bmesh.ops.create_cylinder(wire_y_bm, cap_ends=True, radius=0.003, depth=depth + 0.04, segments=6)
    wire_y_mesh = bpy.data.meshes.new("wire_trans")
    wire_y_bm.to_mesh(wire_y_mesh)
    wire_y_bm.free()

    for i in range(num_wires_x):
        wx = -width / 2 + 0.015 + i * dx
        w_obj = bpy.data.objects.new("Wire_Transverse", wire_y_mesh)
        w_obj.location = (wx, 0, 0.008)
        w_obj.rotation_euler = (math.radians(90), 0, 0)
        w_obj.data.materials.append(mat_galvanized)
        w_obj.parent = deck_obj
        bpy.context.collection.objects.link(w_obj)

    return deck_obj

def build_column_protector(mat_yellow):
    """Build heavy safety steel guard column protector at base."""
    bm = bmesh.new()
    
    # Curved outer shield guard box
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Scale(1.0, 4, (0.16, 0.16, 0.35)))
    mesh = bpy.data.meshes.new("post_guard")
    bm.to_mesh(mesh)
    bm.free()
    
    guard = bpy.data.objects.new("Column_Protector", mesh)
    guard.data.materials.append(mat_yellow)
    
    # Bevel modifier for rounded heavy-duty impact edges
    bev = guard.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.03
    bev.segments = 4
    
    return guard

def construct_warehouse_rack():
    """Assemble the complete tall industrial storage rack."""
    clear_scene()

    # Materials
    mat_dark_steel = create_material("DarkSteelFrame", (0.07, 0.08, 0.09, 1.0), metallic=0.85, roughness=0.35)
    mat_beam_orange = create_material("SafetyOrangeBeam", (0.85, 0.22, 0.02, 1.0), metallic=0.6, roughness=0.35)
    mat_galvanized = create_material("GalvanizedWireDeck", (0.65, 0.68, 0.70, 1.0), metallic=0.9, roughness=0.2)
    mat_safety_yellow = create_material("SafetyYellowAccent", (0.95, 0.65, 0.03, 1.0), metallic=0.3, roughness=0.4)

    # Master Parent Assembly
    rack_root = bpy.data.objects.new("Warehouse_Storage_Rack", None)
    bpy.context.collection.objects.link(rack_root)

    # Dimensions
    rack_height = 4.20     # meters
    rack_width = 2.70      # meters front span
    rack_depth = 1.10      # meters frame depth
    shelf_levels = [0.40, 1.50, 2.60, 3.70] # 4 beam height levels

    # -------------------------------------------------------------
    # 1. Vertical Upright Posts (4 Corner Columns)
    # -------------------------------------------------------------
    post_template = create_upright_post_mesh(height=rack_height, pitch=0.075)
    post_template.data.materials.append(mat_dark_steel)

    corner_positions = [
        (-rack_width / 2,  rack_depth / 2, 0.0),
        (-rack_width / 2, -rack_depth / 2, math.radians(180)),
        ( rack_width / 2,  rack_depth / 2, 0.0),
        ( rack_width / 2, -rack_depth / 2, math.radians(180)),
    ]

    for x, y, rot_z in corner_positions:
        post_inst = post_template.copy()
        post_inst.location = (x, y, 0)
        post_inst.rotation_euler = (0, 0, rot_z)
        post_inst.parent = rack_root
        bpy.context.collection.objects.link(post_inst)

        # Base Plate under each column
        bp = build_base_plate(mat_dark_steel, mat_safety_yellow)
        bp.location = (x, y, 0.006)
        bp.parent = rack_root
        bpy.context.collection.objects.link(bp)

    # -------------------------------------------------------------
    # 2. Side Frame Bracing (Left & Right Truss Sets)
    # -------------------------------------------------------------
    left_bracing = build_side_bracing(rack_depth, rack_height, mat_dark_steel)
    left_bracing.location = (-rack_width / 2, 0, 0)
    left_bracing.parent = rack_root
    bpy.context.collection.objects.link(left_bracing)

    right_bracing = build_side_bracing(rack_depth, rack_height, mat_dark_steel)
    right_bracing.location = (rack_width / 2, 0, 0)
    right_bracing.parent = rack_root
    bpy.context.collection.objects.link(right_bracing)

    # -------------------------------------------------------------
    # 3. Horizontal Load Beams & Wire Decking (At Multiple Levels)
    # -------------------------------------------------------------
    num_decks_per_level = 3
    deck_w = (rack_width - 0.10) / num_decks_per_level

    for z_lvl in shelf_levels:
        # Front Beam
        beam_f = build_horizontal_beam(rack_width, mat_beam_orange, mat_dark_steel, mat_safety_yellow)
        beam_f.location = (0, rack_depth / 2, z_lvl)
        beam_f.parent = rack_root
        bpy.context.collection.objects.link(beam_f)

        # Rear Beam
        beam_r = build_horizontal_beam(rack_width, mat_beam_orange, mat_dark_steel, mat_safety_yellow)
        beam_r.location = (0, -rack_depth / 2, z_lvl)
        beam_r.rotation_euler = (0, 0, math.radians(180))
        beam_r.parent = rack_root
        bpy.context.collection.objects.link(beam_r)

        # Wire Decks spanning between front & rear beams
        for d_idx in range(num_decks_per_level):
            dx = -rack_width / 2 + 0.05 + deck_w * (d_idx + 0.5)
            deck = build_wire_deck(deck_w - 0.02, rack_depth - 0.04, mat_galvanized)
            deck.location = (dx, 0, z_lvl + 0.035)
            deck.parent = rack_root
            bpy.context.collection.objects.link(deck)

    # -------------------------------------------------------------
    # 4. Safety Guard Accessories (Front Floor Guards)
    # -------------------------------------------------------------
    guard_left = build_column_protector(mat_safety_yellow)
    guard_left.location = (-rack_width / 2, rack_depth / 2 + 0.04, 0.175)
    guard_left.parent = rack_root
    bpy.context.collection.objects.link(guard_left)

    guard_right = build_column_protector(mat_safety_yellow)
    guard_right.location = (rack_width / 2, rack_depth / 2 + 0.04, 0.175)
    guard_right.parent = rack_root
    bpy.context.collection.objects.link(guard_right)

    # Deselect all template objects
    bpy.ops.object.select_all(action='DESELECT')

construct_warehouse_rack()