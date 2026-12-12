import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
    return mat

def create_materials():
    return {
        'dark_steel': create_material("DarkSteel", (0.07, 0.08, 0.10, 1.0), metallic=0.85, roughness=0.35),
        'beam_orange': create_material("BeamOrange", (0.85, 0.22, 0.02, 1.0), metallic=0.75, roughness=0.35),
        'zinc': create_material("GalvanizedZinc", (0.55, 0.58, 0.60, 1.0), metallic=0.90, roughness=0.20),
        'yellow': create_material("SafetyYellow", (0.92, 0.60, 0.03, 1.0), metallic=0.10, roughness=0.40),
        'wood': create_material("PalletWood", (0.42, 0.28, 0.15, 1.0), metallic=0.0, roughness=0.75),
        'cardboard': create_material("Cardboard", (0.50, 0.38, 0.24, 1.0), metallic=0.0, roughness=0.85)
    }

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
        [verts[0], verts[3], verts[2], verts[1]],
        [verts[4], verts[5], verts[6], verts[7]],
        [verts[0], verts[1], verts[5], verts[4]],
        [verts[1], verts[2], verts[6], verts[5]],
        [verts[2], verts[3], verts[7], verts[6]],
        [verts[3], verts[0], verts[4], verts[7]]
    ]
    for f in faces:
        bm.faces.new(f)

def create_cylinder_bmesh(bm, center, radius, height, segments=8):
    cx, cy, cz = center
    if segments != 4:
        segments = 8
        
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
    
    if segments == 4:
        bm.faces.new([bot_verts[3], bot_verts[2], bot_verts[1], bot_verts[0]])
        bm.faces.new([top_verts[0], top_verts[1], top_verts[2], top_verts[3]])
    else:
        c_bot = bm.verts.new((cx, cy, cz))
        c_top = bm.verts.new((cx, cy, cz + height))
        
        # Quad grid cap for top (100% quads, continuous loops)
        bm.faces.new([top_verts[0], top_verts[1], c_top, top_verts[7]])
        bm.faces.new([top_verts[1], top_verts[2], top_verts[3], c_top])
        bm.faces.new([c_top, top_verts[3], top_verts[4], top_verts[5]])
        bm.faces.new([top_verts[7], c_top, top_verts[5], top_verts[6]])
        
        # Quad grid cap for bottom (100% quads, continuous loops)
        bm.faces.new([bot_verts[7], c_bot, bot_verts[1], bot_verts[0]])
        bm.faces.new([c_bot, bot_verts[3], bot_verts[2], bot_verts[1]])
        bm.faces.new([bot_verts[5], bot_verts[4], bot_verts[3], c_bot])
        bm.faces.new([bot_verts[6], bot_verts[5], c_bot, bot_verts[7]])

def create_upright_column_mesh(height):
    """Generates a roll-formed C-channel upright mesh with slot perforations on a clean grid."""
    w = 0.085
    depth = 0.070
    lip = 0.016
    d_half = depth / 2.0

    bm = bmesh.new()

    profile_pts = [
        (-w/2 + lip,  d_half),    # P0
        (-w/2,        d_half),    # P1
        (-w/2,       -d_half),    # P2
        (-0.028,     -d_half),    # P3
        (-0.016,     -d_half),    # P4
        ( 0.0,       -d_half),    # P5
        ( 0.016,     -d_half),    # P6
        ( 0.028,     -d_half),    # P7
        ( w/2,       -d_half),    # P8
        ( w/2,        d_half),    # P9
        ( w/2 - lip,  d_half),    # P10
    ]

    edges_spec = [
        (0, 1, 'always'),
        (1, 2, 'always'),
        (2, 3, 'always'),
        (3, 4, 'slot_only'),
        (4, 5, 'always'),
        (5, 6, 'always'),
        (6, 7, 'slot_only'),
        (7, 8, 'always'),
        (8, 9, 'always'),
        (9, 10, 'always'),
    ]

    solid_h = 0.024
    slot_h = 0.026

    z = 0.0
    z_coords = [0.0]
    interval_is_solid = []

    while z < height:
        z_next_solid = min(z + solid_h, height)
        if z_next_solid > z:
            z_coords.append(z_next_solid)
            interval_is_solid.append(True)
            z = z_next_solid
        if z >= height:
            break
        z_next_slot = min(z + slot_h, height)
        if z_next_slot > z:
            z_coords.append(z_next_slot)
            interval_is_solid.append(False)
            z = z_next_slot

    vert_grid = []
    for z_val in z_coords:
        row = [bm.verts.new((pt[0], pt[1], z_val)) for pt in profile_pts]
        vert_grid.append(row)

    for j in range(len(interval_is_solid)):
        is_solid = interval_is_solid[j]
        for i1, i2, etype in edges_spec:
            if etype == 'slot_only' and not is_solid:
                continue
            v0 = vert_grid[j][i1]
            v1 = vert_grid[j][i2]
            v2 = vert_grid[j+1][i2]
            v3 = vert_grid[j+1][i1]
            bm.faces.new([v0, v1, v2, v3])

    unused = [v for v in bm.verts if len(v.link_faces) == 0]
    bmesh.ops.delete(bm, geom=unused, context='VERTS')

    bm.normal_update()

    mesh = bpy.data.meshes.new("PerforatedColumnMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_base_plate_mesh(mat_dark):
    bm = bmesh.new()
    create_box_bmesh(bm, (0, 0, 0.004), (0.15, 0.15, 0.008))
    
    offsets = [(-0.055, -0.055), (0.055, -0.055), (-0.055, 0.055), (0.055, 0.055)]
    for xo, yo in offsets:
        create_cylinder_bmesh(bm, (xo, yo, 0.008), 0.008, 0.012, segments=8)
        create_cylinder_bmesh(bm, (xo, yo, 0.020), 0.005, 0.015, segments=8)
        create_cylinder_bmesh(bm, (xo, yo, 0.008), 0.011, 0.004, segments=8)
        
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
        
    bm.faces.new([v_start[0], v_start[1], v_start[6], v_start[7]])
    bm.faces.new([v_start[1], v_start[2], v_start[5], v_start[6]])
    bm.faces.new([v_start[2], v_start[3], v_start[4], v_start[5]])
    bm.faces.new([v_start[3], v_start[0], v_start[7], v_start[4]])
    
    bm.faces.new([v_end[7], v_end[6], v_end[1], v_end[0]])
    bm.faces.new([v_end[6], v_end[5], v_end[2], v_end[1]])
    bm.faces.new([v_end[5], v_end[4], v_end[3], v_end[2]])
    bm.faces.new([v_end[4], v_end[7], v_end[0], v_end[3]])
    
    create_cylinder_bmesh(bm, (0.015, 0, d/2), 0.005, 0.004, segments=8)
    create_cylinder_bmesh(bm, (length - 0.015, 0, d/2), 0.005, 0.004, segments=8)
    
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

def create_step_beam(length, mat_orange, mat_yellow):
    bm = bmesh.new()
    
    bh = 0.095
    bw = 0.045
    sh = 0.020
    sw = 0.020
    
    y_outer = -bw / 2.0
    y_inner_base = bw / 2.0
    y_inner_step = bw / 2.0 - sw
    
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
        
    bm.faces.new([v_start[0], v_start[1], v_start[2], v_start[5]])
    bm.faces.new([v_start[5], v_start[2], v_start[3], v_start[4]])
    
    bm.faces.new([v_end[5], v_end[2], v_end[1], v_end[0]])
    bm.faces.new([v_end[4], v_end[3], v_end[2], v_end[5]])
    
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
    
    num_supports = 3
    supp_x_positions = [width * (i + 0.5) / num_supports for i in range(num_supports)]
    sw, sh = 0.035, 0.022
    for sx in supp_x_positions:
        create_box_bmesh(bm, (sx, 0, -sh/2.0), (sw, depth - 0.02, sh))
    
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
            create_cylinder_bmesh(bm, (xo, yo, 0.01), 0.008, 0.015, segments=8)
    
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
    
    col_mesh = create_upright_column_mesh(rack_height)
    base_plate_master = create_base_plate_mesh(mats['dark_steel'])
    
    for fx in frame_x_positions:
        # Front Column
        col_f = bpy.data.objects.new("UprightColumn", col_mesh)
        col_f.location = (fx, y_front, 0)
        col_f.rotation_euler = (0, 0, 0)
        col_f.data.materials.append(mats['dark_steel'])
        sol_f = col_f.modifiers.new(name="Solidify", type='SOLIDIFY')
        sol_f.thickness = 0.0035
        sol_f.offset = -1.0
        bpy.context.collection.objects.link(col_f)
        
        bp_f = base_plate_master.copy()
        bp_f.location = (fx, y_front, 0)
        bpy.context.collection.objects.link(bp_f)
        
        # Rear Column
        col_b = bpy.data.objects.new("UprightColumn", col_mesh)
        col_b.location = (fx, y_back, 0)
        col_b.rotation_euler = (0, 0, math.pi)
        col_b.data.materials.append(mats['dark_steel'])
        sol_b = col_b.modifiers.new(name="Solidify", type='SOLIDIFY')
        sol_b.thickness = 0.0035
        sol_b.offset = -1.0
        bpy.context.collection.objects.link(col_b)
        
        bp_b = base_plate_master.copy()
        bp_b.location = (fx, y_back, 0)
        bpy.context.collection.objects.link(bp_b)
        
        # Frame Bracing Struts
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
            
    bpy.data.objects.remove(base_plate_master, do_unlink=True)
    
    beam_len = bay_width
    for bay_idx in range(num_bays):
        x_start = frame_x_positions[bay_idx]
        x_end = frame_x_positions[bay_idx + 1]
        
        for lvl_z in shelf_levels:
            f_beam = create_step_beam(beam_len, mats['beam_orange'], mats['yellow'])
            f_beam.location = (x_start, y_front, lvl_z)
            
            r_beam = create_step_beam(beam_len, mats['beam_orange'], mats['yellow'])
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