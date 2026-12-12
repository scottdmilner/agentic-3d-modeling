import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def reset_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    mat_wood = bpy.data.materials.new(name="DarkWood")
    nodes_w = mat_wood.node_tree.nodes
    bsdf_w = nodes_w.get("Principled BSDF")
    if bsdf_w:
        bsdf_w.inputs["Base Color"].default_value = (0.09, 0.045, 0.022, 1.0)
        bsdf_w.inputs["Roughness"].default_value = 0.35

    mat_ceramic = bpy.data.materials.new(name="Ceramic")
    nodes_c = mat_ceramic.node_tree.nodes
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs["Base Color"].default_value = (0.92, 0.90, 0.86, 1.0)
        bsdf_c.inputs["Roughness"].default_value = 0.15

    return mat_wood, mat_ceramic

def add_sculpted_rail(bm, pos_y, body_half_x=0.17, cap_len=0.025):
    total_half_x = body_half_x + cap_len
    
    rail_profile_2d = [
        (-0.007, -0.013),
        ( 0.007, -0.013),
        ( 0.011, -0.011),
        ( 0.011, -0.006),
        ( 0.010,  0.000),
        ( 0.011,  0.006),
        ( 0.011,  0.011),
        ( 0.007,  0.013),
        (-0.007,  0.013),
        (-0.011,  0.011),
        (-0.011,  0.006),
        (-0.010,  0.000),
        (-0.011, -0.006),
        (-0.011, -0.011),
    ]

    x_coords = []
    for i in range(8):
        t = i / 8.0
        x_coords.append(-total_half_x + t * cap_len)
    for i in range(25):
        t = i / 24.0
        x_coords.append(-body_half_x + t * (2.0 * body_half_x))
    for i in range(1, 9):
        t = i / 8.0
        x_coords.append(body_half_x + t * cap_len)

    slices_verts = []
    for x in x_coords:
        if abs(x) >= total_half_x - 1e-6:
            v = bm.verts.new((x, pos_y, 0.013))
            slices_verts.append([v])
        else:
            if abs(x) <= body_half_x:
                scale = 1.0
            else:
                t = (abs(x) - body_half_x) / cap_len
                scale = math.sqrt(max(0.001, 1.0 - t * t))

            ring = []
            for yr, zr in rail_profile_2d:
                vx = x
                vy = pos_y + yr * scale
                vz = 0.013 + zr * scale
                ring.append(bm.verts.new((vx, vy, vz)))
            slices_verts.append(ring)

    for idx in range(len(slices_verts) - 1):
        s1 = slices_verts[idx]
        s2 = slices_verts[idx + 1]
        
        if len(s1) == 1 and len(s2) > 1:
            tip = s1[0]
            n = len(s2)
            for i in range(n):
                bm.faces.new([tip, s2[i], s2[(i + 1) % n]])
        elif len(s1) > 1 and len(s2) == 1:
            tip = s2[0]
            n = len(s1)
            for i in range(n):
                bm.faces.new([s1[i], s1[(i + 1) % n], tip])
        elif len(s1) == len(s2):
            n = len(s1)
            for i in range(n):
                next_i = (i + 1) % n
                bm.faces.new([s1[i], s2[i], s2[next_i], s1[next_i]])

def add_turned_crossbar(bm, center_x, center_z=0.013, segments=24):
    profile = [
        (-0.092, 0.0),
        (-0.091, 0.0035),
        (-0.089, 0.0065),
        (-0.087, 0.0075),
        (-0.084, 0.0055),
        (-0.082, 0.0070),
        ( 0.082, 0.0070),
        ( 0.084, 0.0055),
        ( 0.087, 0.0075),
        ( 0.089, 0.0065),
        ( 0.091, 0.0035),
        ( 0.092, 0.0),
    ]

    rings_verts = []
    for y, r in profile:
        if r == 0.0:
            v = bm.verts.new((center_x, y, center_z))
            rings_verts.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                vx = center_x + r * math.cos(angle)
                vy = y
                vz = center_z + r * math.sin(angle)
                ring.append(bm.verts.new((vx, vy, vz)))
            rings_verts.append(ring)

    for idx in range(len(rings_verts) - 1):
        r1 = rings_verts[idx]
        r2 = rings_verts[idx + 1]

        if len(r1) == 1 and len(r2) > 1:
            tip = r1[0]
            n = len(r2)
            for i in range(n):
                bm.faces.new([tip, r2[i], r2[(i + 1) % n]])
        elif len(r1) > 1 and len(r2) == 1:
            tip = r2[0]
            n = len(r1)
            for i in range(n):
                bm.faces.new([r1[i], r1[(i + 1) % n], tip])
        elif len(r1) == len(r2):
            n = len(r1)
            for i in range(n):
                next_i = (i + 1) % n
                bm.faces.new([r1[i], r2[i], r2[next_i], r1[next_i]])

def add_turned_peg(bm, center_x, center_y, segments=20):
    profile = [
        (0.024, 0.0060),
        (0.026, 0.0075),
        (0.028, 0.0078),
        (0.030, 0.0058),
        (0.034, 0.0062),
        (0.142, 0.0052),
        (0.146, 0.0058),
        (0.148, 0.0050),
        (0.151, 0.0030),
        (0.152, 0.0000),
    ]

    rings_verts = []
    for z, r in profile:
        if r == 0.0:
            v = bm.verts.new((center_x, center_y, z))
            rings_verts.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                vx = center_x + r * math.cos(angle)
                vy = center_y + r * math.sin(angle)
                ring.append(bm.verts.new((vx, vy, z)))
            rings_verts.append(ring)

    for idx in range(len(rings_verts) - 1):
        r1 = rings_verts[idx]
        r2 = rings_verts[idx + 1]

        if len(r1) == 1 and len(r2) > 1:
            tip = r1[0]
            n = len(r2)
            for i in range(n):
                bm.faces.new([tip, r2[i], r2[(i + 1) % n]])
        elif len(r1) > 1 and len(r2) == 1:
            tip = r2[0]
            n = len(r1)
            for i in range(n):
                bm.faces.new([r1[i], r1[(i + 1) % n], tip])
        elif len(r1) == len(r2):
            n = len(r1)
            for i in range(n):
                next_i = (i + 1) % n
                bm.faces.new([r1[i], r1[next_i], r2[next_i], r2[i]])

def add_foot_pad(bm, center_x, center_y, segments=16):
    profile = [
        (-0.005, 0.0000),
        (-0.0045, 0.0060),
        (-0.004, 0.0080),
        ( 0.000, 0.0080),
    ]

    rings_verts = []
    for z, r in profile:
        if r == 0.0:
            v = bm.verts.new((center_x, center_y, z))
            rings_verts.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                vx = center_x + r * math.cos(angle)
                vy = center_y + r * math.sin(angle)
                ring.append(bm.verts.new((vx, vy, z)))
            rings_verts.append(ring)

    top_ring = rings_verts[-1]
    bm.faces.new(top_ring[::-1])

    for idx in range(len(rings_verts) - 1):
        r1 = rings_verts[idx]
        r2 = rings_verts[idx + 1]

        if len(r1) == 1 and len(r2) > 1:
            tip = r1[0]
            n = len(r2)
            for i in range(n):
                bm.faces.new([tip, r2[i], r2[(i + 1) % n]])
        elif len(r1) > 1 and len(r2) == 1:
            tip = r2[0]
            n = len(r1)
            for i in range(n):
                bm.faces.new([r1[i], r1[(i + 1) % n], tip])
        elif len(r1) == len(r2):
            n = len(r1)
            for i in range(n):
                next_i = (i + 1) % n
                bm.faces.new([r1[i], r1[next_i], r2[next_i], r2[i]])

def generate_plate_mesh(bm, center_pos, radius=0.11, depth=0.022, tilt_angle_deg=-6.0, segments=36):
    p_outer = [
        (0.000, 0.000),
        (0.40 * radius, 0.001),
        (0.65 * radius, 0.006),
        (0.90 * radius, 0.016),
        (1.00 * radius, depth),
    ]
    p_inner = [
        (1.00 * radius, depth - 0.003),
        (0.92 * radius, depth - 0.007),
        (0.67 * radius, 0.008 - 0.003),
        (0.42 * radius, 0.003 - 0.002),
        (0.000, 0.002),
    ]
    full_profile = p_outer + p_inner

    rad_tilt = math.radians(tilt_angle_deg)
    rot_matrix = Matrix.Rotation(rad_tilt, 4, 'Y')

    rings = []
    for r, z_loc in full_profile:
        if r == 0.0:
            pt = rot_matrix @ Vector((0, 0, z_loc)) + center_pos
            v = bm.verts.new(pt)
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                lx = r * math.cos(angle)
                ly = r * math.sin(angle)
                lz = z_loc
                pt = rot_matrix @ Vector((lx, ly, lz)) + center_pos
                ring.append(bm.verts.new(pt))
            rings.append(ring)

    for idx in range(len(rings) - 1):
        r1 = rings[idx]
        r2 = rings[idx + 1]

        if len(r1) == 1 and len(r2) > 1:
            tip = r1[0]
            n = len(r2)
            for i in range(n):
                bm.faces.new([tip, r2[i], r2[(i + 1) % n]])
        elif len(r1) > 1 and len(r2) == 1:
            tip = r2[0]
            n = len(r1)
            for i in range(n):
                bm.faces.new([r1[i], r1[(i + 1) % n], tip])
        elif len(r1) == len(r2):
            n = len(r1)
            for i in range(n):
                next_i = (i + 1) % n
                bm.faces.new([r1[i], r1[next_i], r2[next_i], r2[i]])

def build_scene():
    reset_scene()
    mat_wood, mat_ceramic = create_materials()

    # --- 1. Build Plate Rack ---
    mesh_rack = bpy.data.meshes.new("PlateRack_Mesh")
    obj_rack = bpy.data.objects.new("WoodenPlateRack", mesh_rack)
    bpy.context.collection.objects.link(obj_rack)

    bm_rack = bmesh.new()

    # Left & Right side rails
    add_sculpted_rail(bm_rack, pos_y=-0.07)
    add_sculpted_rail(bm_rack, pos_y=+0.07)

    # Crossbars connecting rails
    for x_cb in [-0.15, 0.0, 0.15]:
        add_turned_crossbar(bm_rack, center_x=x_cb)

    # Vertical dowel pegs (8 pairs = 16 pegs)
    peg_x_coords = [-0.1575 + i * (0.315 / 7.0) for i in range(8)]
    for px in peg_x_coords:
        add_turned_peg(bm_rack, center_x=px, center_y=-0.07)
        add_turned_peg(bm_rack, center_x=px, center_y=+0.07)

    # Base feet pads
    for fx in [-0.15, 0.15]:
        for fy in [-0.07, 0.07]:
            add_foot_pad(bm_rack, center_x=fx, center_y=fy)

    bmesh.ops.recalc_face_normals(bm_rack, faces=bm_rack.faces[:])
    bm_rack.to_mesh(mesh_rack)
    bm_rack.free()

    obj_rack.data.materials.append(mat_wood)

    # --- 2. Build Display Plates ---
    mesh_plates = bpy.data.meshes.new("Plates_Mesh")
    obj_plates = bpy.data.objects.new("CeramicPlates", mesh_plates)
    bpy.context.collection.objects.link(obj_plates)

    bm_plates = bmesh.new()

    # Plate 1: Large dinner plate in slot 2
    generate_plate_mesh(bm_plates, center_pos=Vector((-0.090, 0.0, 0.082)), radius=0.115, depth=0.024, tilt_angle_deg=-6.0)

    # Plate 2: Medium plate in slot 4
    generate_plate_mesh(bm_plates, center_pos=Vector((0.000, 0.0, 0.072)), radius=0.095, depth=0.020, tilt_angle_deg=-6.0)

    # Plate 3: Small dessert plate in slot 6
    generate_plate_mesh(bm_plates, center_pos=Vector((0.090, 0.0, 0.062)), radius=0.080, depth=0.017, tilt_angle_deg=-6.0)

    bmesh.ops.recalc_face_normals(bm_plates, faces=bm_plates.faces[:])
    bm_plates.to_mesh(mesh_plates)
    bm_plates.free()

    obj_plates.data.materials.append(mat_ceramic)

    # --- 3. Finalize Shading and Selection ---
    for obj in [obj_rack, obj_plates]:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.shade_smooth()

    # Active target
    bpy.context.view_layer.objects.active = obj_rack
    obj_rack.select_set(True)

build_scene()
