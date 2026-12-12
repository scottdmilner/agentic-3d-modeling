import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    mats = {}
    
    # Dark steel for upright frame columns and struts
    mat_dark = bpy.data.materials.new("DarkSteel")
    mat_dark.use_nodes = True
    bsdf = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.07, 0.08, 0.10, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.35
    mats['dark_steel'] = mat_dark

    # Industrial orange for horizontal load beams
    mat_orange = bpy.data.materials.new("BeamOrange")
    mat_orange.use_nodes = True
    bsdf = mat_orange.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.22, 0.02, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.75
        bsdf.inputs["Roughness"].default_value = 0.35
    mats['beam_orange'] = mat_orange

    # Galvanized zinc/steel for wire mesh decking
    mat_zinc = bpy.data.materials.new("GalvanizedZinc")
    mat_zinc.use_nodes = True
    bsdf = mat_zinc.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.58, 0.60, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.90
        bsdf.inputs["Roughness"].default_value = 0.20
    mats['zinc'] = mat_zinc

    # Safety yellow for frame protectors and safety lock pins
    mat_yellow = bpy.data.materials.new("SafetyYellow")
    mat_yellow.use_nodes = True
    bsdf = mat_yellow.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.60, 0.03, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.10
        bsdf.inputs["Roughness"].default_value = 0.40
    mats['yellow'] = mat_yellow

    # Wood for storage pallets
    mat_wood = bpy.data.materials.new("PalletWood")
    mat_wood.use_nodes = True
    bsdf = mat_wood.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.42, 0.28, 0.15, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.75
    mats['wood'] = mat_wood

    # Cardboard for cargo boxes
    mat_card = bpy.data.materials.new("Cardboard")
    mat_card.use_nodes = True
    bsdf = mat_card.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.50, 0.38, 0.24, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.85
    mats['cardboard'] = mat_card

    return mats

def create_box_bmesh(bm, center, size):
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        bm.verts.new((cx - sx, cy - sy, cz - sz)),
        bm.verts.new((cx + sx, cy - sy, cz - sz)),
        bm.verts.new((cx + sx, cy + sy, cz - sz)),
        bm.verts.new((cx - sx, cy + sy, cz - sz)),
        bm.verts.new((cx - sx, cy - sy, cz + sz)),
        bm.verts.new((cx + sx, cy - sy, cz + sz)),
        bm.verts.new((cx + sx, cy + sy, cz + sz)),
        bm.verts.new((cx - sx, cy + sy, cz + sz))
    ]
    faces = [
        [verts[0], verts[1], verts[2], verts[3]],
        [verts[4], verts[7], verts[6], verts[5]],
        [verts[0], verts[4], verts[5], verts[1]],
        [verts[1], verts[5], verts[6], verts[2]],
        [verts[2], verts[6], verts[7], verts[3]],
        [verts[3], verts[7], verts[4], verts[0]]
    ]
    for f in faces:
        bm.faces.new(f)

def create_cylinder_bmesh(bm, center, radius, height, segments=10):
    cx, cy, cz = center
    bot_verts = []
    top_verts = []
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        bot_verts.append(bm.verts.new((x, y, cz)))
        top_verts.append(bm.verts.new((x, y, cz + height)))
    
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])
    
    bm.faces.new(bot_verts)
    bm.faces.new(list(reversed(top_verts)))

def build_upright_column(height, mat_dark):
    """Creates a roll-formed C-channel upright column with vertical slot perforations."""
    w = 0.085
    depth = 0.070
    lip = 0.016
    t = 0.0035

    bm = bmesh.new()

    pts = [
        (-w/2 + lip, depth/2),
        (-w/2, depth/2),
        (-w/2, -depth/2),
        (w/2, -depth/2),
        (w/2, depth/2),
        (w/2 - lip, depth/2)
    ]

    inner_pts = [
        (-w/2 + lip, depth/2 - t),
        (-w/2 + t, depth/2 - t),
        (-w/2 + t, -depth/2 + t),
        (w/2 - t, -depth/2 + t),
        (w/2 - t, depth/2 - t),
        (w/2 - lip, depth/2 - t)
    ]

    ring_verts_bottom = []
    for p in pts:
        ring_verts_bottom.append(bm.verts.new((p[0], p[1], 0.0)))
    for p in reversed(inner_pts):
        ring_verts_bottom.append(bm.verts.new((p[0], p[1], 0.0)))

    ring_verts_top = []
    for v in ring_verts_bottom:
        ring_verts_top.append(bm.verts.new((v.co.x, v.co.y, height)))

    num_v = len(ring_verts_bottom)
    for i in range(num_v):
        i_next = (i + 1) % num_v
        v1 = ring_verts_bottom[i]
        v2 = ring_verts_bottom[i_next]
        v3 = ring_verts_top[i_next]
        v4 = ring_verts_top[i]
        bm.faces.new([v1, v2, v3, v4])

    bm.faces.new(ring_verts_bottom)
    bm.faces.new(ring_verts_top)
    bm.normal_update()

    mesh = bpy.data.meshes.new("ColumnBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    col_obj = bpy.data.objects.new("UprightColumn", mesh)
    bpy.context.collection.objects.link(col_obj)

    # Boolean slot cutters for perforations
    bm_cut = bmesh.new()
    slot_w = 0.012
    slot_h = 0.026
    slot_depth = 0.05
    z = 0.08
    spacing = 0.05

    while z < height - 0.06:
        for x_off in [-0.022, 0.022]:
            create_box_bmesh(bm_cut, (x_off, -depth/2, z), (slot_w, slot_depth, slot_h))
        z += spacing

    cut_mesh = bpy.data.meshes.new("SlotCutterMesh")
    bm_cut.to_mesh(cut_mesh)
    bm_cut.free()
    cut_obj = bpy.data.objects.new("SlotCutter", cut_mesh)
    bpy.context.collection.objects.link(cut_obj)

    bool_mod = col_obj.modifiers.new(name="SlotBool", type='BOOLEAN')
    bool_mod.operand_type = 'OBJECT'
    bool_mod.object = cut_obj
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'FAST'

    bpy.context.view_layer.objects.active = col_obj
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)

    bpy.data.objects.remove(cut_obj, do_unlink=True)
    bpy.data.meshes.remove(cut_mesh)

    col_obj.data.materials.append(mat_dark)
    return col_obj

def create_base_plate_mesh(mat_dark):
    bm = bmesh.new()
    create_box_bmesh(bm, (0, 0, 0.004), (0.15, 0.15, 0.008))
    
    offsets = [(-0.055, -0.055), (0.055, -0.055), (-0.055, 0.055), (0.055, 0.055)]
    for xo, yo in offsets:
        create_cylinder_bmesh(bm, (xo, yo, 0.008), 0.008, 0.012, segments=6)
        create_cylinder_bmesh(bm, (xo, yo, 0.020), 0.005, 0.015, segments=8)
        create_cylinder_bmesh(bm, (xo, yo, 0.008), 0.011, 0.004, segments=6)
        
    mesh = bpy.data.meshes.new("BasePlateMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("BasePlate", mesh)
    obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(obj)
    return obj

def create_strut_mesh(p1, p2, mat_dark):
    vec = p2 - p1
    length = vec.length
    if length < 0.001:
        return None
    
    bm = bmesh.new()
    w = 0.035
    d = 0.022
    t = 0.0025
    
    pts = [
        (-d/2, w/2),
        (d/2, w/2),
        (d/2, -w/2),
        (-d/2, -w/2),
        (-d/2, -w/2 + t),
        (d/2 - t, -w/2 + t),
        (d/2 - t, w/2 - t),
        (-d/2, w/2 - t)
    ]
    
    v_start = [bm.verts.new((0, p[0], p[1])) for p in pts]
    v_end = [bm.verts.new((length, p[0], p[1])) for p in pts]
    
    num_p = len(pts)
    for i in range(num_p):
        i_nxt = (i + 1) % num_p
        bm.faces.new([v_start[i], v_start[i_nxt], v_end[i_nxt], v_end[i]])
        
    bm.faces.new(v_start)
    bm.faces.new(list(reversed(v_end)))
    
    create_cylinder_bmesh(bm, (0.015, 0, d/2), 0.005, 0.004, segments=6)
    create_cylinder_bmesh(bm, (length - 0.015, 0, d/2), 0.005, 0.004, segments=6)
    
    mesh = bpy.data.meshes.new("StrutMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Strut", mesh)
    obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(obj)
    
    obj.location = p1
    dir_vec = vec.normalized()
    rot_quat = Vector((1, 0, 0)).rotation_difference(dir_vec)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    
    return obj

def create_step_beam(length, is_front_beam, mat_orange, mat_dark, mat_yellow):
    bm = bmesh.new()
    
    bh = 0.095
    bw = 0.045
    sh = 0.020
    sw = 0.020
    
    inner_dir = 1.0 if is_front_beam else -1.0
    
    y_outer = -inner_dir * (bw / 2.0)
    y_inner_base = inner_dir * (bw / 2.0)
    y_inner_step = inner_dir * (bw / 2.0 - sw)
    
    z_top = bh / 2.0
    z_step = bh / 2.0 - sh
    z_bot = -bh / 2.0
    
    outer_pts = [
        (y_outer, z_bot),
        (y_inner_base, z_bot),
        (y_inner_base, z_step),
        (y_inner_step, z_step),
        (y_inner_step, z_top),
        (y_outer, z_top)
    ]
    
    v_start = [bm.verts.new((0, p[0], p[1])) for p in outer_pts]
    v_end = [bm.verts.new((length, p[0], p[1])) for p in outer_pts]
    
    n_p = len(outer_pts)
    for i in range(n_p):
        i_nxt = (i + 1) % n_p
        bm.faces.new([v_start[i], v_start[i_nxt], v_end[i_nxt], v_end[i]])
        
    bm.faces.new(v_start)
    bm.faces.new(list(reversed(v_end)))
    
    # End Connector Brackets
    bracket_h = 0.18
    bracket_w = 0.055
    bracket_t = 0.006
    
    for x_pos in [0.0, length]:
        sign = -1.0 if x_pos == 0.0 else 1.0
        bx_center = x_pos + (sign * bracket_t / 2.0)
        create_box_bmesh(bm, (bx_center, 0, -0.02), (bracket_t, bracket_w, bracket_h))
        
        for hz in [-0.06, 0.0, 0.06]:
            hk_x = x_pos - sign * 0.012
            create_box_bmesh(bm, (hk_x, 0, hz - 0.005), (0.018, 0.015, 0.012))
    
    mesh = bpy.data.meshes.new("StepBeamMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    beam_obj = bpy.data.objects.new("StepBeam", mesh)
    beam_obj.data.materials.append(mat_orange)
    
    # Safety pins on end brackets
    bm_pin = bmesh.new()
    for x_pos in [0.005, length - 0.005]:
        create_cylinder_bmesh(bm_pin, (x_pos, 0, 0.05), 0.004, 0.035, segments=8)
        create_cylinder_bmesh(bm_pin, (x_pos, 0, 0.085), 0.007, 0.008, segments=8)
    
    pin_mesh = bpy.data.meshes.new("SafetyPinMesh")
    bm_pin.to_mesh(pin_mesh)
    bm_pin.free()
    pin_obj = bpy.data.objects.new("SafetyPins", pin_mesh)
    pin_obj.data.materials.append(mat_yellow)
    pin_obj.parent = beam_obj
    
    bpy.context.collection.objects.link(beam_obj)
    bpy.context.collection.objects.link(pin_obj)
    
    return beam_obj

def create_wire_deck(width, depth, mat_zinc):
    bm = bmesh.new()
    
    # Under-deck support channels
    num_supports = 3
    supp_x_positions = [width * (i + 0.5) / num_supports for i in range(num_supports)]
    sw, sh = 0.035, 0.022
    for sx in supp_x_positions:
        create_box_bmesh(bm, (sx, 0, -sh/2.0), (sw, depth - 0.02, sh))
    
    # Transverse wires with waterfall edges
    wire_r = 0.0025
    num_trans_wires = int(width / 0.045)
    
    for i in range(num_trans_wires + 1):
        wx = 0.015 + i * 0.045
        if wx > width - 0.015:
            break
        y_start = -depth / 2.0 + 0.025
        y_end = depth / 2.0 - 0.025
        create_box_bmesh(bm, (wx, 0, wire_r), (wire_r * 2, y_end - y_start, wire_r * 2))
        create_box_bmesh(bm, (wx, y_start, -0.015), (wire_r * 2, wire_r * 2, 0.035))
        create_box_bmesh(bm, (wx, y_end, -0.015), (wire_r * 2, wire_r * 2, 0.035))
        
    # Longitudinal wires
    num_long_wires = int(depth / 0.075)
    for j in range(num_long_wires):
        wy = -depth / 2.0 + 0.05 + j * 0.075
        if wy > depth / 2.0 - 0.04:
            break
        create_box_bmesh(bm, (width / 2.0, wy, -wire_r), (width - 0.02, wire_r * 2, wire_r * 2))
        
    mesh = bpy.data.meshes.new("WireDeckMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    deck_obj = bpy.data.objects.new("WireDeck", mesh)
    deck_obj.data.materials.append(mat_zinc)
    bpy.context.collection.objects.link(deck_obj)
    return deck_obj

def create_column_protector(mat_yellow):
    bm = bmesh.new()
    w, d, h = 0.14, 0.15, 0.38
    create_box_bmesh(bm, (0, -0.02, h / 2.0), (w, d, h))
    create_box_bmesh(bm, (0, -0.02, h + 0.01), (w + 0.02, d + 0.02, 0.02))
    create_box_bmesh(bm, (0, -0.02, 0.005), (w + 0.06, d + 0.06, 0.01))
    
    for xo in [-0.08, 0.08]:
        for yo in [-0.07, 0.05]:
            create_cylinder_bmesh(bm, (xo, yo, 0.01), 0.008, 0.015, segments=6)
    
    mesh = bpy.data.meshes.new("ColumnProtectorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    guard_obj = bpy.data.objects.new("ColumnProtector", mesh)
    guard_obj.data.materials.append(mat_yellow)
    bpy.context.collection.objects.link(guard_obj)
    return guard_obj

def create_pallet_load(mat_wood, mat_card):
    bm = bmesh.new()
    pw, pd, ph = 0.85, 1.05, 0.14
    
    for x in [-0.36, 0.0, 0.36]:
        create_box_bmesh(bm, (x, 0, 0.01), (0.12, pd, 0.02))
        
    for x in [-0.36, 0.0, 0.36]:
        for y in [-0.44, 0.0, 0.44]:
            create_box_bmesh(bm, (x, y, 0.06), (0.10, 0.12, 0.08))
            
    for y in [-0.42, -0.21, 0.0, 0.21, 0.42]:
        create_box_bmesh(bm, (0, y, 0.11), (pw, 0.12, 0.02))
        
    mesh_pallet = bpy.data.meshes.new("PalletMesh")
    bm.to_mesh(mesh_pallet)
    bm.free()
    pallet_obj = bpy.data.objects.new("WoodenPallet", mesh_pallet)
    pallet_obj.data.materials.append(mat_wood)
    bpy.context.collection.objects.link(pallet_obj)
    
    bm_box = bmesh.new()
    box_h = 0.38
    for layer in range(2):
        lz = ph + (layer + 0.5) * box_h
        for bx in [-0.20, 0.20]:
            for by in [-0.25, 0.25]:
                create_box_bmesh(bm_box, (bx, by, lz), (0.38, 0.46, box_h - 0.01))
                
    mesh_box = bpy.data.meshes.new("CargoBoxesMesh")
    bm_box.to_mesh(mesh_box)
    bm_box.free()
    box_obj = bpy.data.objects.new("CargoBoxes", mesh_box)
    box_obj.data.materials.append(mat_card)
    box_obj.parent = pallet_obj
    bpy.context.collection.objects.link(box_obj)
    
    return pallet_obj

def generate_warehouse_rack():
    clear_scene()
    mats = create_materials()
    
    num_bays = 2
    bay_width = 2.45
    frame_depth = 1.05
    rack_height = 4.0
    shelf_levels = [0.45, 1.35, 2.25, 3.15]
    
    total_width = num_bays * bay_width
    frame_x_positions = [-total_width / 2.0 + i * bay_width for i in range(num_bays + 1)]
    
    y_front = -frame_depth / 2.0
    y_back = frame_depth / 2.0
    
    master_col = build_upright_column(rack_height, mats['dark_steel'])
    base_plate_master = create_base_plate_mesh(mats['dark_steel'])
    
    for fx in frame_x_positions:
        # Front Column
        col_f = master_col.copy()
        col_f.location = (fx, y_front, 0)
        col_f.rotation_euler = (0, 0, 0)
        bpy.context.collection.objects.link(col_f)
        
        bp_f = base_plate_master.copy()
        bp_f.location = (fx, y_front, 0)
        bpy.context.collection.objects.link(bp_f)
        
        # Rear Column
        col_b = master_col.copy()
        col_b.location = (fx, y_back, 0)
        col_b.rotation_euler = (0, 0, math.pi)
        bpy.context.collection.objects.link(col_b)
        
        bp_b = base_plate_master.copy()
        bp_b.location = (fx, y_back, 0)
        bpy.context.collection.objects.link(bp_b)
        
        # Bracing Struts
        p_bot_f = Vector((fx, y_front + 0.035, 0.12))
        p_bot_b = Vector((fx, y_back - 0.035, 0.12))
        create_strut_mesh(p_bot_f, p_bot_b, mats['dark_steel'])
        
        p_top_f = Vector((fx, y_front + 0.035, rack_height - 0.12))
        p_top_b = Vector((fx, y_back - 0.035, rack_height - 0.12))
        create_strut_mesh(p_top_f, p_top_b, mats['dark_steel'])
        
        num_diags = 7
        diag_h = (rack_height - 0.24) / num_diags
        for d_idx in range(num_diags):
            z_start = 0.12 + d_idx * diag_h
            z_end = z_start + diag_h
            if d_idx % 2 == 0:
                pt_a = Vector((fx, y_front + 0.035, z_start))
                pt_b = Vector((fx, y_back - 0.035, z_end))
            else:
                pt_a = Vector((fx, y_back - 0.035, z_start))
                pt_b = Vector((fx, y_front + 0.035, z_end))
            create_strut_mesh(pt_a, pt_b, mats['dark_steel'])
            
        if fx == frame_x_positions[0] or fx == frame_x_positions[-1]:
            prot = create_column_protector(mats['yellow'])
            prot.location = (fx, y_front - 0.04, 0)
            
    bpy.data.objects.remove(master_col, do_unlink=True)
    bpy.data.objects.remove(base_plate_master, do_unlink=True)
    
    beam_len = bay_width
    for bay_idx in range(num_bays):
        x_start = frame_x_positions[bay_idx]
        x_end = frame_x_positions[bay_idx + 1]
        
        for lvl_z in shelf_levels:
            f_beam = create_step_beam(beam_len, True, mats['beam_orange'], mats['dark_steel'], mats['yellow'])
            f_beam.location = (x_start, y_front, lvl_z)
            
            r_beam = create_step_beam(beam_len, False, mats['beam_orange'], mats['dark_steel'], mats['yellow'])
            r_beam.location = (x_end, y_back, lvl_z)
            r_beam.rotation_euler = (0, 0, math.pi)
            
            num_decks = 3
            deck_w = (beam_len - 0.06) / num_decks
            deck_d = frame_depth
            
            for d_i in range(num_decks):
                deck_x = x_start + 0.03 + d_i * deck_w
                deck_obj = create_wire_deck(deck_w, deck_d, mats['zinc'])
                deck_obj.location = (deck_x, 0, lvl_z + 0.045)
                
            if lvl_z in shelf_levels[:2]:
                for p_i in range(2):
                    pal_x = x_start + 0.65 + p_i * 1.15
                    pallet = create_pallet_load(mats['wood'], mats['cardboard'])
                    pallet.location = (pal_x, 0, lvl_z + 0.05)

generate_warehouse_rack()