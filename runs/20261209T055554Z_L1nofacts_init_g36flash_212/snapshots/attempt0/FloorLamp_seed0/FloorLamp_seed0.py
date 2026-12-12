import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)

def create_materials():
    mats = {}
    
    # Silver Metallic (Pole, Base, Hardware)
    mat_silver = bpy.data.materials.new(name="SilverMetallic")
    mat_silver.use_nodes = True
    bsdf = mat_silver.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.78, 0.80, 0.83, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.18
    mats['silver'] = mat_silver

    # Fabric Off-White (Shade)
    mat_fabric = bpy.data.materials.new(name="FabricOffWhite")
    mat_fabric.use_nodes = True
    bsdf = mat_fabric.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.90, 0.84, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.75
    mats['fabric'] = mat_fabric

    # Dark Wood (Tray/Shelf)
    mat_wood = bpy.data.materials.new(name="DarkWood")
    mat_wood.use_nodes = True
    bsdf = mat_wood.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.16, 0.09, 0.05, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.35
    mats['wood'] = mat_wood

    # Brass Accent (Hardware details)
    mat_brass = bpy.data.materials.new(name="BrassAccent")
    mat_brass.use_nodes = True
    bsdf = mat_brass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.65, 0.25, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.90
        bsdf.inputs['Roughness'].default_value = 0.25
    mats['brass'] = mat_brass

    # Bulb (Emissive Gloss)
    mat_bulb = bpy.data.materials.new(name="BulbMat")
    mat_bulb.use_nodes = True
    bsdf = mat_bulb.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.98, 0.95, 0.88, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.10
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (1.0, 0.95, 0.85, 1.0)
        if 'Emission Strength' in bsdf.inputs:
            bsdf.inputs['Emission Strength'].default_value = 0.5
    mats['bulb'] = mat_bulb

    # Black Rubber (Base Feet & Power Cord)
    mat_rubber = bpy.data.materials.new(name="BlackRubber")
    mat_rubber.use_nodes = True
    bsdf = mat_rubber.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.05, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.80
    mats['rubber'] = mat_rubber

    return mats

def create_cylinder_mesh(name, r, h, z_center, mat, segments=32):
    bm = bmesh.new()
    z_min = z_center - h / 2.0
    z_max = z_center + h / 2.0
    
    top_verts = [bm.verts.new((r * math.cos(2*math.pi*i/segments), r * math.sin(2*math.pi*i/segments), z_max)) for i in range(segments)]
    bot_verts = [bm.verts.new((r * math.cos(2*math.pi*i/segments), r * math.sin(2*math.pi*i/segments), z_min)) for i in range(segments)]
    
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]))
        
    bm.faces.new(top_verts)
    bm.faces.new(bot_verts[::-1])
    
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return obj

def create_cone_mesh(name, r_bot, r_top, h, z_bot, mat, segments=32):
    bm = bmesh.new()
    z_top = z_bot + h
    
    bot_verts = [bm.verts.new((r_bot * math.cos(2*math.pi*i/segments), r_bot * math.sin(2*math.pi*i/segments), z_bot)) for i in range(segments)]
    top_verts = [bm.verts.new((r_top * math.cos(2*math.pi*i/segments), r_top * math.sin(2*math.pi*i/segments), z_top)) for i in range(segments)]
    
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]))
        
    if r_top > 0.0001:
        bm.faces.new(top_verts)
    if r_bot > 0.0001:
        bm.faces.new(bot_verts[::-1])
        
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return obj

def create_sphere_mesh(name, r, center, mat, segments=24, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co += center
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return obj

def create_torus_mesh(name, r_major, r_minor, z_center, mat, seg_major=36, seg_minor=16):
    bm = bmesh.new()
    for i in range(seg_major):
        a_maj = 2 * math.pi * i / seg_major
        cos_maj = math.cos(a_maj)
        sin_maj = math.sin(a_maj)
        
        for j in range(seg_minor):
            a_min = 2 * math.pi * j / seg_minor
            x = (r_major + r_minor * math.cos(a_min)) * cos_maj
            y = (r_major + r_minor * math.cos(a_min)) * sin_maj
            z = z_center + r_minor * math.sin(a_min)
            bm.verts.new((x, y, z))
            
    bm.verts.ensure_lookup_table()
    for i in range(seg_major):
        i_next = (i + 1) % seg_major
        for j in range(seg_minor):
            j_next = (j + 1) % seg_minor
            v1 = bm.verts[i * seg_minor + j]
            v2 = bm.verts[i * seg_minor + j_next]
            v3 = bm.verts[i_next * seg_minor + j_next]
            v4 = bm.verts[i_next * seg_minor + j]
            bm.faces.new((v1, v2, v3, v4))
            
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return obj

def create_tube_along_path(name, points, radius, mat, num_sides=12):
    bm = bmesh.new()
    rings = []
    num_pts = len(points)
    
    for i, pt in enumerate(points):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == num_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i+1] - points[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring_verts = []
        for j in range(num_sides):
            angle = 2 * math.pi * j / num_sides
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * radius
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
        
    for i in range(num_pts - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    if mat:
        obj.data.materials.append(mat)
    return obj

def create_tray(mats):
    bm = bmesh.new()
    segments = 48
    z0 = 0.73
    h_bottom = 0.007
    h_lip = 0.022
    r_hole = 0.0115
    r_inner = 0.148
    r_outer = 0.160

    z1 = z0 + h_bottom
    z2 = z0 + h_lip

    ring_profiles = [
        (r_hole, z0),
        (r_hole, z1),
        (r_inner, z1),
        (r_inner, z2),
        (r_outer, z2),
        (r_outer, z0),
    ]

    rings = []
    for r, z in ring_profiles:
        ring_verts = []
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(len(ring_profiles)):
        r_curr = rings[i]
        r_next = rings[(i + 1) % len(ring_profiles)]
        for j in range(segments):
            j_next = (j + 1) % segments
            v1 = r_curr[j]
            v2 = r_curr[j_next]
            v3 = r_next[j_next]
            v4 = r_next[j]
            bm.faces.new((v1, v2, v3, v4))

    mesh = bpy.data.meshes.new("Tray_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Lamp_Tray", mesh)
    obj.data.materials.append(mats['wood'])
    return obj

def create_shade(mats):
    bm = bmesh.new()
    segments = 64
    z_bot = 1.42
    z_top = 1.73
    r_bot_out = 0.21
    r_top_out = 0.13
    thick = 0.003

    r_bot_in = r_bot_out - thick
    r_top_in = r_top_out - thick

    profiles = [
        (r_bot_out, z_bot),
        (r_top_out, z_top),
        (r_top_in, z_top),
        (r_bot_in, z_bot),
    ]

    rings = []
    for r, z in profiles:
        ring_verts = []
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(len(profiles)):
        r_curr = rings[i]
        r_next = rings[(i + 1) % len(profiles)]
        for j in range(segments):
            j_next = (j + 1) % segments
            v1 = r_curr[j]
            v2 = r_curr[j_next]
            v3 = r_next[j_next]
            v4 = r_next[j]
            bm.faces.new((v1, v2, v3, v4))

    mesh = bpy.data.meshes.new("Shade_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Lamp_Shade", mesh)
    obj.data.materials.append(mats['fabric'])
    return obj

def build_floor_lamp():
    clear_scene()
    mats = create_materials()
    objects = []

    # 1. Base Assembly
    base_disc = create_cylinder_mesh("Base_Disc", r=0.175, h=0.014, z_center=0.007, mat=mats['silver'], segments=48)
    base_collar = create_cylinder_mesh("Base_Collar", r=0.024, h=0.016, z_center=0.022, mat=mats['silver'], segments=32)
    objects.extend([base_disc, base_collar])

    # Rubber feet
    for k in range(3):
        ang = 2 * math.pi * k / 3
        rx = 0.14 * math.cos(ang)
        ry = 0.14 * math.sin(ang)
        foot = create_cylinder_mesh(f"Foot_{k}", r=0.012, h=0.003, z_center=-0.0015, mat=mats['rubber'], segments=16)
        foot.location += Vector((rx, ry, 0))
        objects.append(foot)

    # 2. Main Metallic Pole
    pole = create_cylinder_mesh("Lamp_Pole", r=0.010, h=1.490, z_center=0.775, mat=mats['silver'], segments=32)
    objects.append(pole)

    # 3. Decorative Accent Rings
    ring_base = create_torus_mesh("Ring_Base", r_major=0.012, r_minor=0.003, z_center=0.030, mat=mats['brass'])
    ring_low_shelf = create_torus_mesh("Ring_Low_Shelf", r_major=0.011, r_minor=0.0025, z_center=0.705, mat=mats['brass'])
    ring_top_shelf = create_torus_mesh("Ring_Top_Shelf", r_major=0.011, r_minor=0.0025, z_center=0.765, mat=mats['brass'])
    ring_socket = create_torus_mesh("Ring_Socket", r_major=0.011, r_minor=0.0025, z_center=1.515, mat=mats['brass'])
    objects.extend([ring_base, ring_low_shelf, ring_top_shelf, ring_socket])

    # 4. Tray / Shelf Support Flange & Tray
    support_cone = create_cone_mesh("Shelf_Support", r_bot=0.0135, r_top=0.055, h=0.025, z_bot=0.705, mat=mats['silver'], segments=36)
    tray = create_tray(mats)
    objects.extend([support_cone, tray])

    # 5. Socket Hardware & Switch
    socket_body = create_cylinder_mesh("Socket_Body", r=0.017, h=0.055, z_center=1.5425, mat=mats['silver'], segments=24)
    socket_top = create_cylinder_mesh("Socket_Top", r=0.015, h=0.015, z_center=1.5775, mat=mats['brass'], segments=24)
    objects.extend([socket_body, socket_top])

    # Switch Key
    switch_shaft = create_tube_along_path("Switch_Shaft", [Vector((0.015, 0, 1.54)), Vector((0.038, 0, 1.54))], radius=0.002, mat=mats['brass'])
    switch_knob = create_tube_along_path("Switch_Knob", [Vector((0.038, -0.007, 1.54)), Vector((0.038, 0.007, 1.54))], radius=0.004, mat=mats['brass'])
    objects.extend([switch_shaft, switch_knob])

    # 6. Light Bulb
    bulb_base = create_cylinder_mesh("Bulb_Base", r=0.012, h=0.015, z_center=1.5925, mat=mats['silver'], segments=20)
    bulb_glass = create_sphere_mesh("Bulb_Glass", r=0.032, center=Vector((0, 0, 1.635)), mat=mats['bulb'], segments=24, rings=16)
    objects.extend([bulb_base, bulb_glass])

    # 7. Harp & Shade Mount Assembly
    harp_base = create_cylinder_mesh("Harp_Base", r=0.018, h=0.008, z_center=1.520, mat=mats['brass'], segments=24)
    harp_pts_pos = [
        Vector((0.014, 0, 1.52)),
        Vector((0.038, 0, 1.54)),
        Vector((0.058, 0, 1.59)),
        Vector((0.062, 0, 1.64)),
        Vector((0.048, 0, 1.68)),
        Vector((0.012, 0, 1.71))
    ]
    harp_pts_neg = [Vector((-p.x, p.y, p.z)) for p in harp_pts_pos]
    harp_wire1 = create_tube_along_path("Harp_Wire_R", harp_pts_pos, radius=0.0025, mat=mats['brass'])
    harp_wire2 = create_tube_along_path("Harp_Wire_L", harp_pts_neg, radius=0.0025, mat=mats['brass'])
    harp_top_hub = create_cylinder_mesh("Harp_Top_Hub", r=0.012, h=0.010, z_center=1.710, mat=mats['brass'], segments=20)
    finial_base = create_cone_mesh("Finial_Base", r_bot=0.010, r_top=0.006, h=0.020, z_bot=1.730, mat=mats['brass'], segments=16)
    finial_top = create_sphere_mesh("Finial_Top", r=0.007, center=Vector((0, 0, 1.755)), mat=mats['brass'], segments=16, rings=12)
    objects.extend([harp_base, harp_wire1, harp_wire2, harp_top_hub, finial_base, finial_top])

    # 8. Tapered Fabric Shade & Rims
    shade = create_shade(mats)
    trim_top = create_torus_mesh("Shade_Trim_Top", r_major=0.1285, r_minor=0.0025, z_center=1.73, mat=mats['fabric'])
    trim_bot = create_torus_mesh("Shade_Trim_Bot", r_major=0.2085, r_minor=0.0025, z_center=1.42, mat=mats['fabric'])
    objects.extend([shade, trim_top, trim_bot])

    # Internal Spider Support Spokes
    for k in range(3):
        ang = 2 * math.pi * k / 3
        p1 = Vector((0.012 * math.cos(ang), 0.012 * math.sin(ang), 1.71))
        p2 = Vector((0.127 * math.cos(ang), 0.127 * math.sin(ang), 1.725))
        spoke = create_tube_along_path(f"Spider_Spoke_{k}", [p1, p2], radius=0.002, mat=mats['brass'])
        objects.append(spoke)

    # 9. Power Cable & Strain Relief Plug
    strain_relief = create_tube_along_path("Strain_Relief", [Vector((0, -0.165, 0.008)), Vector((0, -0.180, 0.008))], radius=0.005, mat=mats['rubber'])
    cord_pts = [
        Vector((0.0, -0.180, 0.008)),
        Vector((0.0, -0.195, 0.005)),
        Vector((0.0, -0.220, 0.002)),
        Vector((0.0, -0.260, 0.002)),
        Vector((0.04, -0.330, 0.002)),
        Vector((0.07, -0.420, 0.002))
    ]
    power_cord = create_tube_along_path("Power_Cord", cord_pts, radius=0.003, mat=mats['rubber'])
    objects.extend([strain_relief, power_cord])

    # 10. Assembly and Scene Linking
    collection = bpy.context.collection
    for obj in objects:
        collection.objects.link(obj)

    # Apply smooth shading across all components
    for obj in objects:
        for p in obj.data.polygons:
            p.use_smooth = True

    # Join components into a single clean model
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    
    lamp_obj = bpy.context.active_object
    lamp_obj.name = "Floor_Lamp"

build_floor_lamp()