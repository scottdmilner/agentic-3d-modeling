import bpy
import bmesh
import math
from mathutils import Vector, Matrix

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
# 2. HELPER FUNCTIONS
# -----------------------------------------------------------------------------
def make_transform(loc=(0, 0, 0), scale=(1, 1, 1), rot_z=0.0):
    """Constructs a 4x4 transformation matrix."""
    mat = Matrix.Translation(Vector(loc))
    if rot_z != 0.0:
        mat = mat @ Matrix.Rotation(rot_z, 4, 'Z')
    s_mat = Matrix.Identity(4)
    s_mat[0][0] = scale[0]
    s_mat[1][1] = scale[1]
    s_mat[2][2] = scale[2]
    return mat @ s_mat

# -----------------------------------------------------------------------------
# 3. MATERIALS SETUP
# -----------------------------------------------------------------------------
def build_materials():
    mat_frame = bpy.data.materials.new(name="DarkSteel_Upright")
    mat_frame.use_nodes = True
    bsdf = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.04, 0.045, 0.05, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.90
        bsdf.inputs["Roughness"].default_value = 0.30

    mat_beam = bpy.data.materials.new(name="DarkSteel_Beam")
    mat_beam.use_nodes = True
    bsdf = mat_beam.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.055, 0.06, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.88
        bsdf.inputs["Roughness"].default_value = 0.28

    mat_galv = bpy.data.materials.new(name="Galvanized_Steel")
    mat_galv.use_nodes = True
    bsdf = mat_galv.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.58, 0.60, 0.62, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.92
        bsdf.inputs["Roughness"].default_value = 0.20

    mat_wood = bpy.data.materials.new(name="Wood_Pallet")
    mat_wood.use_nodes = True
    bsdf = mat_wood.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.45, 0.28, 0.12, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75

    mat_cardboard = bpy.data.materials.new(name="Cardboard_Box")
    mat_cardboard.use_nodes = True
    bsdf = mat_cardboard.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.42, 0.25, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.80

    return mat_frame, mat_beam, mat_galv, mat_wood, mat_cardboard

# -----------------------------------------------------------------------------
# 4. GEOMETRY GENERATORS
# -----------------------------------------------------------------------------

def build_upright_post_mesh(height=3.80, slot_pitch=0.06, slot_h=0.025):
    """Creates a perforated C-channel upright post with manifold quad topology."""
    mesh = bpy.data.meshes.new("UprightPost")
    bm = bmesh.new()

    profile_coords = [
        (-0.025, 0.000),  # 0: Front Left
        (-0.008, 0.000),  # 1: Front Slot Left
        ( 0.008, 0.000),  # 2: Front Slot Right
        ( 0.025, 0.000),  # 3: Front Right
        ( 0.025, 0.050),  # 4: Right Side Outer
        ( 0.012, 0.050),  # 5: Right Lip Outer
        ( 0.012, 0.046),  # 6: Right Lip Turn
        ( 0.021, 0.046),  # 7: Right Lip Inner
        (-0.021, 0.046),  # 8: Left Lip Inner
        (-0.012, 0.046),  # 9: Left Lip Turn
        (-0.012, 0.050),  # 10: Left Lip Outer
        (-0.025, 0.050),  # 11: Left Side Outer
        (-0.008, 0.012),  # 12: Slot Recess Left
        ( 0.008, 0.012),  # 13: Slot Recess Right
    ]

    solid_edges = [
        (0,1), (1,2), (2,3), (3,4), (4,5), (5,6),
        (6,7), (7,8), (8,9), (9,10), (10,11), (11,0)
    ]

    slot_edges = [
        (0,1), (1,12), (12,13), (13,2), (2,3), (3,4),
        (4,5), (5,6), (6,7), (7,8), (8,9), (9,10), (10,11), (11,0)
    ]

    n_units = int(height / slot_pitch)

    z_levels = [0.0]
    is_slot_level = [False]

    for i in range(n_units):
        z0 = i * slot_pitch
        z1 = z0 + (slot_pitch - slot_h)
        z2 = (i + 1) * slot_pitch

        if z1 > z0 + 1e-4:
            z_levels.append(z1)
            is_slot_level.append(False)

        z_levels.append(z2)
        is_slot_level.append(True)

    vert_layers = []
    for z in z_levels:
        layer = [bm.verts.new((x, y, z)) for x, y in profile_coords]
        vert_layers.append(layer)

    for idx in range(len(z_levels) - 1):
        v_low = vert_layers[idx]
        v_high = vert_layers[idx+1]
        was_slot = is_slot_level[idx+1]

        edges_to_use = slot_edges if was_slot else solid_edges
        for e1, e2 in edges_to_use:
            bm.faces.new([v_low[e1], v_low[e2], v_high[e2], v_high[e1]])

        if idx < len(z_levels) - 2:
            next_was_slot = is_slot_level[idx+2]
            if not was_slot and next_was_slot:
                bm.faces.new([v_high[1], v_high[2], v_high[13], v_high[12]])
            elif was_slot and not next_was_slot:
                bm.faces.new([v_high[1], v_high[12], v_high[13], v_high[2]])

    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_foot_plate():
    """Foot plate with anchor bolts."""
    bm = bmesh.new()

    # Base plate box
    mat_plate = make_transform(loc=(0, 0, 0.005), scale=(0.14, 0.14, 0.010))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat_plate)

    # 4 hex anchor bolts
    for bx in (-0.048, 0.048):
        for by in (-0.048, 0.048):
            t_washer = make_transform(loc=(bx, by, 0.011), scale=(1, 1, 1))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.015, radius2=0.015, depth=0.002, matrix=t_washer)
            
            t_bolt = make_transform(loc=(bx, by, 0.016), scale=(1, 1, 1))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.010, radius2=0.010, depth=0.008, matrix=t_bolt)

    mesh = bpy.data.meshes.new("FootPlate")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_truss_brace(p1, p2, width=0.035, depth=0.025, thick=0.003):
    """Creates a C-channel truss strut between p1 and p2."""
    bm = bmesh.new()
    v_dir = p2 - p1
    length = v_dir.length
    if length < 1e-4:
        bm.free()
        return None

    w2 = width / 2.0
    d2 = depth / 2.0

    p2d = [
        (-w2, -d2),                  # 0
        ( w2, -d2),                  # 1
        ( w2,  d2),                  # 2
        ( w2 - thick, d2),           # 3
        ( w2 - thick, -d2 + thick),  # 4
        (-w2 + thick, -d2 + thick),  # 5
        (-w2 + thick, d2),           # 6
        (-w2,  d2)                   # 7
    ]

    v_bot = [bm.verts.new((x, y, -length / 2.0)) for x, y in p2d]
    v_top = [bm.verts.new((x, y,  length / 2.0)) for x, y in p2d]

    for i in range(8):
        i_next = (i + 1) % 8
        bm.faces.new([v_bot[i], v_bot[i_next], v_top[i_next], v_top[i]])

    # Caps
    bm.faces.new([v_bot[0], v_bot[1], v_bot[4], v_bot[5]])
    bm.faces.new([v_bot[1], v_bot[2], v_bot[3], v_bot[4]])
    bm.faces.new([v_bot[7], v_bot[0], v_bot[5], v_bot[6]])

    bm.faces.new([v_top[0], v_top[5], v_top[4], v_top[1]])
    bm.faces.new([v_top[1], v_top[4], v_top[3], v_top[2]])
    bm.faces.new([v_top[7], v_top[6], v_top[5], v_top[0]])

    z_axis = Vector((0, 0, 1))
    target_axis = v_dir.normalized()
    rot_quat = z_axis.rotation_difference(target_axis)
    center = (p1 + p2) * 0.5
    trans = Matrix.Translation(center) @ rot_quat.to_matrix().to_4x4()

    bmesh.ops.transform(bm, matrix=trans, verts=bm.verts)

    mesh = bpy.data.meshes.new("TrussBrace")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_step_beam(length=2.70):
    """Horizontal step beam with connector end plates."""
    bm = bmesh.new()

    thick = 0.003
    p2d = [
        (0.000,  0.000),         # 0
        (0.045,  0.000),         # 1
        (0.045, -0.020),         # 2
        (0.025, -0.020),         # 3
        (0.025, -0.090),         # 4
        (0.000, -0.090),         # 5
        (0.000 + thick, -0.090 + thick), # 6
        (0.025 - thick, -0.090 + thick), # 7
        (0.025 - thick, -0.020 - thick), # 8
        (0.045 - thick, -0.020 - thick), # 9
        (0.045 - thick,  0.000 - thick), # 10
        (0.000 + thick,  0.000 - thick), # 11
    ]

    x_min = -length / 2.0
    x_max =  length / 2.0

    v_min = [bm.verts.new((x_min, py, pz)) for py, pz in p2d]
    v_max = [bm.verts.new((x_max, py, pz)) for py, pz in p2d]

    n_p = len(p2d)
    for i in range(n_p):
        i_next = (i + 1) % n_p
        bm.faces.new([v_min[i], v_min[i_next], v_max[i_next], v_max[i]])

    for i in range(6):
        i_outer1 = i
        i_outer2 = (i + 1) % 6
        i_inner1 = 11 - i
        i_inner2 = 11 - ((i + 1) % 6)
        
        bm.faces.new([v_min[i_outer1], v_min[i_inner1], v_min[i_inner2], v_min[i_outer2]])
        bm.faces.new([v_max[i_outer1], v_max[i_outer2], v_max[i_inner2], v_max[i_inner1]])

    # End Bracket Plates
    for x_pos, flip in [(x_min - 0.004, -1), (x_max + 0.004, 1)]:
        plate_mat = make_transform(loc=(x_pos, 0.022, -0.045), scale=(0.008, 0.070, 0.120))
        bmesh.ops.create_cube(bm, size=1.0, matrix=plate_mat)

        for hz in (-0.02, -0.05, -0.08):
            pin_mat = make_transform(loc=(x_pos + flip * 0.008, 0.050, hz), scale=(1, 1, 1))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.007, radius2=0.007, depth=0.016, matrix=pin_mat)

    mesh = bpy.data.meshes.new("StepBeam")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_wire_deck_section(width=0.88, depth=0.96):
    """Creates a wire mesh decking panel with support channels."""
    bm = bmesh.new()

    # 1. Support U-Channels
    num_supports = 3
    for s_idx in range(num_supports):
        sx = -width / 2.0 + (s_idx + 0.5) * (width / num_supports)
        chan_mat = make_transform(loc=(sx, 0, -0.010), scale=(0.040, depth, 0.020))
        bmesh.ops.create_cube(bm, size=1.0, matrix=chan_mat)

    # 2. Longitudinal Wires (Y direction with waterfall edge drops)
    num_long_wires = 12
    r_wire = 0.0025
    for i in range(num_long_wires):
        wx = -width / 2.0 + (i + 0.5) * (width / num_long_wires)

        pts = [
            Vector((wx,  depth / 2.0 + 0.015, -0.025)),
            Vector((wx,  depth / 2.0 + 0.015,  0.002)),
            Vector((wx, -depth / 2.0 - 0.015,  0.002)),
            Vector((wx, -depth / 2.0 - 0.015, -0.025)),
        ]

        for seg in range(len(pts) - 1):
            p1, p2 = pts[seg], pts[seg+1]
            v_vec = p2 - p1
            length = v_vec.length
            if length < 1e-4:
                continue

            center = (p1 + p2) * 0.5
            rot = Vector((0, 0, 1)).rotation_difference(v_vec).to_matrix().to_4x4()
            trans = Matrix.Translation(center) @ rot
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=r_wire, radius2=r_wire, depth=length, matrix=trans)

    # 3. Transverse Wires (X direction)
    num_trans_wires = 11
    for j in range(num_trans_wires):
        wy = -depth / 2.0 + (j + 0.5) * (depth / num_trans_wires)
        rot_x = Matrix.Rotation(math.radians(90), 4, 'Y')
        trans = Matrix.Translation(Vector((0, wy, 0.005))) @ rot_x
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=r_wire, radius2=r_wire, depth=width, matrix=trans)

    mesh = bpy.data.meshes.new("WireDeck")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_wooden_pallet():
    """Euro-style wooden pallet."""
    bm = bmesh.new()
    pw, pd = 1.20, 0.80
    board_thick = 0.022
    block_size = (0.10, 0.10, 0.09)

    # Bottom 3 deck boards
    for bx in (-0.52, 0.0, 0.52):
        mat = make_transform(loc=(bx, 0, board_thick/2.0), scale=(0.10, pd, board_thick))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 9 Blocks
    for bx in (-0.52, 0.0, 0.52):
        for by in (-0.32, 0.0, 0.32):
            mat = make_transform(loc=(bx, by, board_thick + block_size[2]/2.0), scale=block_size)
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # Middle stringers
    for by in (-0.32, 0.0, 0.32):
        mat = make_transform(loc=(0, by, board_thick + block_size[2] + board_thick/2.0), scale=(pw, 0.10, board_thick))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # Top 5 deck boards
    z_top = board_thick * 2 + block_size[2] + board_thick / 2.0
    for bx in (-0.54, -0.27, 0.0, 0.27, 0.54):
        mat = make_transform(loc=(bx, 0, z_top), scale=(0.14, pd, board_thick))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    mesh = bpy.data.meshes.new("WoodenPallet")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_cargo_boxes():
    """Stack of cardboard cargo boxes."""
    bm = bmesh.new()
    boxes = [
        ((-0.28, -0.18, 0.20), (0.52, 0.36, 0.40)),
        (( 0.28, -0.18, 0.20), (0.52, 0.36, 0.40)),
        ((-0.28,  0.18, 0.20), (0.52, 0.36, 0.40)),
        (( 0.28,  0.18, 0.20), (0.52, 0.36, 0.40)),
        ((-0.28, -0.18, 0.58), (0.50, 0.34, 0.36)),
        (( 0.28, -0.18, 0.58), (0.50, 0.34, 0.36)),
        (( 0.00,  0.18, 0.58), (0.98, 0.34, 0.36)),
    ]
    for loc, scale in boxes:
        mat = make_transform(loc=loc, scale=scale)
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    mesh = bpy.data.meshes.new("CargoBoxes")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

# -----------------------------------------------------------------------------
# 5. ASSEMBLY BUILDER
# -----------------------------------------------------------------------------
def assemble_warehouse_rack():
    clear_scene()
    mat_frame, mat_beam, mat_galv, mat_wood, mat_cardboard = build_materials()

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

    # 2. SIDE FRAME TRUSS BRACING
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
    pallet_mesh = create_wooden_pallet()
    boxes_mesh = create_cargo_boxes()

    for lvl_idx, b_z in enumerate(beam_levels_z):
        # Front Beam
        obj_bf = bpy.data.objects.new(f"Beam_Front_Lvl{lvl_idx+1}", step_beam_mesh)
        obj_bf.location = (0, half_d - 0.022, b_z)
        obj_bf.rotation_euler = (0, 0, 0)
        obj_bf.data.materials.append(mat_beam)
        bpy.context.collection.objects.link(obj_bf)

        # Rear Beam
        obj_br = bpy.data.objects.new(f"Beam_Rear_Lvl{lvl_idx+1}", step_beam_mesh)
        obj_br.location = (0, -half_d + 0.022, b_z)
        obj_br.rotation_euler = (0, 0, math.pi)
        obj_br.data.materials.append(mat_beam)
        bpy.context.collection.objects.link(obj_br)

        # Wire Deck Panels
        for deck_idx in range(3):
            dx = -half_w + (deck_idx + 0.5) * (bay_width / 3.0)
            obj_deck = bpy.data.objects.new(f"WireDeck_Lvl{lvl_idx+1}_Sec{deck_idx+1}", wire_deck_mesh)
            obj_deck.location = (dx, 0, b_z - 0.002)
            obj_deck.data.materials.append(mat_galv)
            bpy.context.collection.objects.link(obj_deck)

        # Add Stored Cargo on lower 3 shelf levels
        if lvl_idx in (0, 1, 2):
            for px in (-0.68, 0.68):
                obj_pal = bpy.data.objects.new(f"Pallet_Lvl{lvl_idx+1}_X{px:.2f}", pallet_mesh)
                obj_pal.location = (px, 0, b_z + 0.005)
                obj_pal.data.materials.append(mat_wood)
                bpy.context.collection.objects.link(obj_pal)

                obj_box = bpy.data.objects.new(f"Boxes_Lvl{lvl_idx+1}_X{px:.2f}", boxes_mesh)
                obj_box.location = (px, 0, b_z + 0.005 + 0.156)
                obj_box.data.materials.append(mat_cardboard)
                bpy.context.collection.objects.link(obj_box)

    bpy.ops.object.select_all(action='SELECT')

# Run assembly
assemble_warehouse_rack()