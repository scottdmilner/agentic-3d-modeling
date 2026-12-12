import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # 1. Carapace Material (Dark reddish-brown, mottled, glossy)
    mat_carapace = bpy.data.materials.new(name="Carapace_Material")
    mat_carapace.use_nodes = True
    nodes = mat_carapace.node_tree.nodes
    links = mat_carapace.node_tree.links
    
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Roughness'].default_value = 0.25
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.6
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.6

        tex_noise = nodes.new(type='ShaderNodeTexNoise')
        tex_noise.inputs['Scale'].default_value = 16.0
        tex_noise.inputs['Detail'].default_value = 4.0
        
        ramp = nodes.new(type='ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (0.12, 0.02, 0.01, 1.0)
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (0.32, 0.06, 0.02, 1.0)
        
        links.new(tex_noise.outputs['Factor'], ramp.inputs['Factor'])
        links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        
        bump = nodes.new(type='ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.15
        bump.inputs['Distance'].default_value = 0.02
        links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    # 2. Dominant Claw Material
    mat_dom_claw = bpy.data.materials.new(name="DominantClaw_Material")
    mat_dom_claw.use_nodes = True
    nodes_c = mat_dom_claw.node_tree.nodes
    links_c = mat_dom_claw.node_tree.links
    bsdf_c = nodes_c.get("Principled BSDF")
    
    if bsdf_c:
        bsdf_c.inputs['Roughness'].default_value = 0.22
        
        tex_coord = nodes_c.new(type='ShaderNodeTexCoord')
        mapping = nodes_c.new(type='ShaderNodeMapping')
        gradient = nodes_c.new(type='ShaderNodeTexGradient')
        gradient.gradient_type = 'LINEAR'
        
        ramp_c = nodes_c.new(type='ShaderNodeValToRGB')
        ramp_c.color_ramp.elements[0].position = 0.35
        ramp_c.color_ramp.elements[0].color = (0.75, 0.08, 0.03, 1.0)
        ramp_c.color_ramp.elements[1].position = 0.75
        ramp_c.color_ramp.elements[1].color = (0.92, 0.90, 0.85, 1.0)
        
        links_c.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
        links_c.new(mapping.outputs['Vector'], gradient.inputs['Vector'])
        links_c.new(gradient.outputs['Factor'], ramp_c.inputs['Factor'])
        links_c.new(ramp_c.outputs['Color'], bsdf_c.inputs['Base Color'])

    # 3. Minor Claw Material
    mat_sub_claw = bpy.data.materials.new(name="MinorClaw_Material")
    mat_sub_claw.use_nodes = True
    bsdf_sub = mat_sub_claw.node_tree.nodes.get("Principled BSDF")
    if bsdf_sub:
        bsdf_sub.inputs['Base Color'].default_value = (0.55, 0.10, 0.04, 1.0)
        bsdf_sub.inputs['Roughness'].default_value = 0.28

    # 4. Walking Leg Material
    mat_leg = bpy.data.materials.new(name="Leg_Material")
    mat_leg.use_nodes = True
    nodes_l = mat_leg.node_tree.nodes
    links_l = mat_leg.node_tree.links
    bsdf_l = nodes_l.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Roughness'].default_value = 0.35
        
        tex_noise_l = nodes_l.new(type='ShaderNodeTexNoise')
        tex_noise_l.inputs['Scale'].default_value = 20.0
        
        ramp_l = nodes_l.new(type='ShaderNodeValToRGB')
        ramp_l.color_ramp.elements[0].position = 0.2
        ramp_l.color_ramp.elements[0].color = (0.42, 0.14, 0.03, 1.0)
        ramp_l.color_ramp.elements[1].position = 0.8
        ramp_l.color_ramp.elements[1].color = (0.78, 0.28, 0.05, 1.0)
        
        links_l.new(tex_noise_l.outputs['Factor'], ramp_l.inputs['Factor'])
        links_l.new(ramp_l.outputs['Color'], bsdf_l.inputs['Base Color'])

    # 5. Eyestalk & Cornea Materials
    mat_eyestalk = bpy.data.materials.new(name="Eyestalk_Material")
    mat_eyestalk.use_nodes = True
    bsdf_es = mat_eyestalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_es:
        bsdf_es.inputs['Base Color'].default_value = (0.90, 0.88, 0.82, 1.0)
        bsdf_es.inputs['Roughness'].default_value = 0.3

    mat_cornea = bpy.data.materials.new(name="Cornea_Material")
    mat_cornea.use_nodes = True
    bsdf_co = mat_cornea.node_tree.nodes.get("Principled BSDF")
    if bsdf_co:
        bsdf_co.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_co.inputs['Roughness'].default_value = 0.05

    return {
        'carapace': mat_carapace,
        'dom_claw': mat_dom_claw,
        'sub_claw': mat_sub_claw,
        'leg': mat_leg,
        'eyestalk': mat_eyestalk,
        'cornea': mat_cornea
    }

def create_carapace(materials):
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=44, v_segments=22, radius=1.0)
    
    # Deform sphere into shore crab carapace
    for v in bm.verts:
        x, y, z = v.co
        
        # Flattened back margin
        if y < -0.65:
            y = -0.65 - (y + 0.65) * 0.2
            
        # Anterolateral teeth on sides
        if -0.2 < y < 0.65 and abs(x) > 0.32:
            t_param = (y - (-0.2)) / (0.65 - (-0.2))
            tooth_val = math.sin(t_param * 5.0 * math.pi)
            if tooth_val > 0:
                tooth_offset = (tooth_val ** 0.65) * 0.075
                x += math.copysign(tooth_offset, x)
                y += tooth_offset * 0.25

        # Eye sockets / orbital notches
        if y > 0.60 and 0.18 < abs(x) < 0.42:
            indent = max(0.0, 1.0 - ((abs(x) - 0.30) / 0.12) ** 2)
            y -= indent * 0.14
            z -= indent * 0.05

        # Rostrum (front central tip)
        if y > 0.65 and abs(x) < 0.18:
            y += 0.08 * max(0.0, 1.0 - (abs(x) / 0.18) ** 2)

        # Wide fan shape
        width_fac = 1.45 * max(0.0, 1.0 - 0.12 * (y - 0.1) ** 2)
        x *= width_fac

        # Height & dorsal surface regions
        if z < 0:
            z *= 0.35
            d_center = math.sqrt(x * x + y * y)
            if d_center < 0.55:
                z -= (0.55 - d_center) * 0.12
        else:
            z *= 0.48
            d_gastric = math.sqrt((x * 0.8)**2 + (y - 0.25)**2)
            if d_gastric < 0.45:
                z += (0.45 - d_gastric) * 0.12
            d_cardiac = math.sqrt((x * 0.9)**2 + (y + 0.3)**2)
            if d_cardiac < 0.35:
                z += (0.35 - d_cardiac) * 0.10
            if abs(y - 0.0) < 0.14 and abs(x) < 0.55:
                z -= (0.14 - abs(y)) * 0.12

        v.co = Vector((x, y, z))

    bm.to_mesh(mesh)
    bm.free()
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    obj.data.materials.append(materials['carapace'])
    return obj

def create_eyestalks(materials, parent_obj):
    for is_right in [True, False]:
        side = 1.0 if is_right else -1.0
        socket_pos = Vector((side * 0.28, 0.62, 0.04))
        
        bm_stalk = bmesh.new()
        bmesh.ops.create_cone(
            bm_stalk,
            cap_ends=True,
            segments=12,
            radius1=0.036,
            radius2=0.042,
            depth=0.20
        )
        for v in bm_stalk.verts:
            v.co.z += 0.10
            
        mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
        bm_stalk.to_mesh(mesh_stalk)
        bm_stalk.free()
        
        stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh_stalk)
        bpy.context.collection.objects.link(stalk_obj)
        stalk_obj.parent = parent_obj
        stalk_obj.location = socket_pos
        stalk_obj.rotation_euler = Euler((math.radians(48), math.radians(-side * 18), math.radians(side * 12)), 'XYZ')
        stalk_obj.data.materials.append(materials['eyestalk'])
        for p in mesh_stalk.polygons: p.use_smooth = True
        
        bm_cornea = bmesh.new()
        bmesh.ops.create_uvsphere(bm_cornea, u_segments=16, v_segments=12, radius=0.052)
        for v in bm_cornea.verts:
            v.co.z *= 0.80
            v.co.y += 0.02
            
        mesh_cornea = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
        bm_cornea.to_mesh(mesh_cornea)
        bm_cornea.free()
        
        cornea_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_cornea)
        bpy.context.collection.objects.link(cornea_obj)
        cornea_obj.parent = stalk_obj
        cornea_obj.location = Vector((0, 0, 0.20))
        cornea_obj.data.materials.append(materials['cornea'])
        for p in mesh_cornea.polygons: p.use_smooth = True

def add_tooth_nodules(bm, finger_type, scale):
    num_teeth = 5
    for i in range(num_teeth):
        t = (i + 1) / (num_teeth + 1)
        if finger_type == 'fixed':
            pos = Vector((0.0, 0.22 + t * 0.42, 0.02 + math.sin(t * math.pi) * 0.025)) * scale
            r = (0.022 - 0.003 * i) * scale
        else:
            pos = Vector((0.0, 0.16 + t * 0.42, -0.02 - math.sin(t * math.pi) * 0.025)) * scale
            r = (0.020 - 0.003 * i) * scale
        bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=r, matrix=Matrix.Translation(pos))

def create_claw(is_dominant, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.35 if is_dominant else 0.82
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    base_pos = Vector((side * 0.52, 0.48, -0.08))
    
    # 1. Merus
    l_merus = 0.40 * scale
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=12, radius1=0.09 * scale, radius2=0.08 * scale, depth=l_merus)
    for v in bm_m.verts:
        v.co = Vector((v.co.z + l_merus/2.0, v.co.x * 1.2, v.co.y * 0.8))
    bmesh.ops.create_uvsphere(bm_m, u_segments=12, v_segments=10, radius=0.09 * scale, matrix=Matrix.Translation((l_merus, 0, 0)))
    
    mesh_m = bpy.data.meshes.new(f"Claw_Merus_Mesh_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    
    obj_merus = bpy.data.objects.new(f"Claw_Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(obj_merus)
    obj_merus.parent = parent_obj
    obj_merus.location = base_pos
    obj_merus.rotation_euler = Euler((math.radians(10), math.radians(-side * 18), math.radians(side * 45)), 'XYZ')
    obj_merus.data.materials.append(mat)
    for p in mesh_m.polygons: p.use_smooth = True
    
    # 2. Carpus
    l_carpus = 0.32 * scale
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=12, radius=0.14 * scale)
    for v in bm_c.verts:
        x, y, z = v.co
        v.co = Vector((x * 1.3, y * 0.9, z * 0.85))
        if y < -0.05 and x > 0:
            v.co.y -= 0.04 * scale
            
    mesh_c = bpy.data.meshes.new(f"Claw_Carpus_Mesh_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    
    obj_carpus = bpy.data.objects.new(f"Claw_Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(obj_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((l_merus, 0, 0))
    obj_carpus.rotation_euler = Euler((math.radians(-15), math.radians(side * 35), math.radians(side * 20)), 'XYZ')
    obj_carpus.data.materials.append(mat)
    for p in mesh_c.polygons: p.use_smooth = True
    
    # 3. Propodus
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=0.22 * scale)
    for v in bm_p.verts:
        x, y, z = v.co
        x *= 0.70
        y *= 1.35
        z *= 0.95
        
        if y > 0 and z < 0.02 * scale:
            ext = y * 1.80
            taper = max(0.05, 1.0 - (y / (0.30 * scale)))
            x *= taper
            z *= taper
            if ext > 0.25 * scale:
                diff = max(0.0, ext - 0.25 * scale)
                x -= side * (diff ** 1.8) * 0.40
                z += (diff ** 1.8) * 0.30
            y = ext
        v.co = Vector((x, y, z))
        
    add_tooth_nodules(bm_p, 'fixed', scale)
    
    mesh_p = bpy.data.meshes.new(f"Claw_Propodus_Mesh_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    
    obj_prop = bpy.data.objects.new(f"Claw_Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(obj_prop)
    obj_prop.parent = obj_carpus
    obj_prop.location = Vector((l_carpus, 0, 0))
    obj_prop.rotation_euler = Euler((math.radians(10), math.radians(-side * 15), math.radians(-side * 35)), 'XYZ')
    obj_prop.data.materials.append(mat)
    
    mod_p = obj_prop.modifiers.new("Subsurf", 'SUBSURF')
    mod_p.levels = 1
    mod_p.render_levels = 2
    for p in mesh_p.polygons: p.use_smooth = True
    
    # 4. Dactylus
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=12, radius=0.15 * scale)
    for v in bm_d.verts:
        x, y, z = v.co
        x *= 0.55
        y *= 1.60
        z *= 0.55
        if y > 0:
            taper = max(0.05, 1.0 - (y / (0.24 * scale)))
            x *= taper
            z *= taper
            arch = math.sin((y / (0.24 * scale)) * math.pi) * 0.08 * scale
            z += arch
            if y > 0.20 * scale:
                diff = max(0.0, y - 0.20 * scale)
                x -= side * (diff ** 1.8) * 0.45
                z -= (diff ** 1.8) * 0.35
        v.co = Vector((x, y, z))
        
    add_tooth_nodules(bm_d, 'dactyl', scale)
    
    mesh_d = bpy.data.meshes.new(f"Claw_Dactyl_Mesh_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    
    obj_dact = bpy.data.objects.new(f"Claw_Dactyl_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(obj_dact)
    obj_dact.parent = obj_prop
    obj_dact.location = Vector((0, 0.12 * scale, 0.12 * scale))
    open_angle = -28.0 if is_dominant else -20.0
    obj_dact.rotation_euler = Euler((math.radians(open_angle), math.radians(side * 4), 0), 'XYZ')
    obj_dact.data.materials.append(mat)
    
    mod_d = obj_dact.modifiers.new("Subsurf", 'SUBSURF')
    mod_d.levels = 1
    mod_d.render_levels = 2
    for p in mesh_d.polygons: p.use_smooth = True

def create_walking_leg(leg_idx, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    y_offsets = [0.22, 0.02, -0.18, -0.38]
    x_offsets = [0.58, 0.64, 0.60, 0.50]
    base_pos = Vector((side * x_offsets[leg_idx], y_offsets[leg_idx], -0.10))
    
    yaws = [32, 10, -15, -42]
    yaw = side * yaws[leg_idx]
    leg_scale = [0.95, 1.0, 0.92, 0.82][leg_idx]
    
    # 1. Merus
    l1 = 0.45 * leg_scale
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=12, radius1=0.055 * leg_scale, radius2=0.045 * leg_scale, depth=l1)
    for v in bm_m.verts:
        v.co = Vector((v.co.z + l1/2.0, v.co.x, v.co.y * 0.70))
    bmesh.ops.create_uvsphere(bm_m, u_segments=10, v_segments=8, radius=0.050 * leg_scale, matrix=Matrix.Translation((l1, 0, 0)))
    
    mesh_m = bpy.data.meshes.new(f"Leg_{leg_idx}_Merus_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    
    obj_merus = bpy.data.objects.new(f"Leg_{leg_idx+1}_Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(obj_merus)
    obj_merus.parent = parent_obj
    obj_merus.location = base_pos
    obj_merus.rotation_euler = Euler((math.radians(-side * 8), math.radians(-side * 28), math.radians(yaw)), 'XYZ')
    obj_merus.data.materials.append(materials['leg'])
    for p in mesh_m.polygons: p.use_smooth = True
    
    # 2. Carpus
    l2 = 0.22 * leg_scale
    bm_c = bmesh.new()
    bmesh.ops.create_cone(bm_c, cap_ends=True, segments=12, radius1=0.048 * leg_scale, radius2=0.040 * leg_scale, depth=l2)
    for v in bm_c.verts:
        v.co = Vector((v.co.z + l2/2.0, v.co.x, v.co.y * 0.75))
    bmesh.ops.create_uvsphere(bm_c, u_segments=10, v_segments=8, radius=0.045 * leg_scale, matrix=Matrix.Translation((l2, 0, 0)))
    
    mesh_c = bpy.data.meshes.new(f"Leg_{leg_idx}_Carpus_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    
    obj_carpus = bpy.data.objects.new(f"Leg_{leg_idx+1}_Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(obj_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((l1, 0, 0))
    obj_carpus.rotation_euler = Euler((0, math.radians(side * 52), math.radians(-side * 8)), 'XYZ')
    obj_carpus.data.materials.append(materials['leg'])
    for p in mesh_c.polygons: p.use_smooth = True
    
    # 3. Propodus
    l3 = 0.40 * leg_scale
    bm_p = bmesh.new()
    bmesh.ops.create_cone(bm_p, cap_ends=True, segments=12, radius1=0.040 * leg_scale, radius2=0.028 * leg_scale, depth=l3)
    for v in bm_p.verts:
        v.co = Vector((v.co.z + l3/2.0, v.co.x, v.co.y * 0.75))
    bmesh.ops.create_uvsphere(bm_p, u_segments=10, v_segments=8, radius=0.032 * leg_scale, matrix=Matrix.Translation((l3, 0, 0)))
    
    mesh_p = bpy.data.meshes.new(f"Leg_{leg_idx}_Propodus_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    
    obj_prop = bpy.data.objects.new(f"Leg_{leg_idx+1}_Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(obj_prop)
    obj_prop.parent = obj_carpus
    obj_prop.location = Vector((l2, 0, 0))
    obj_prop.rotation_euler = Euler((0, math.radians(side * 28), math.radians(side * 5)), 'XYZ')
    obj_prop.data.materials.append(materials['leg'])
    for p in mesh_p.polygons: p.use_smooth = True
    
    # 4. Dactyl
    l4 = 0.32 * leg_scale
    bm_d = bmesh.new()
    bmesh.ops.create_cone(bm_d, cap_ends=True, segments=10, radius1=0.028 * leg_scale, radius2=0.005 * leg_scale, depth=l4)
    for v in bm_d.verts:
        z_norm = max(0.0, min(1.0, (v.co.z + l4/2.0) / l4))
        curve = (z_norm ** 1.8) * 0.06 * leg_scale
        v.co = Vector((v.co.z + l4/2.0, v.co.x - curve, v.co.y * 0.70))
        
    mesh_d = bpy.data.meshes.new(f"Leg_{leg_idx}_Dactyl_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    
    obj_dact = bpy.data.objects.new(f"Leg_{leg_idx+1}_Dactyl_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(obj_dact)
    obj_dact.parent = obj_prop
    obj_dact.location = Vector((l3, 0, 0))
    obj_dact.rotation_euler = Euler((0, math.radians(side * 25), math.radians(-side * 12)), 'XYZ')
    obj_dact.data.materials.append(materials['leg'])
    for p in mesh_d.polygons: p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    carapace = create_carapace(materials)
    create_eyestalks(materials, parent_obj=carapace)
    
    create_claw(is_dominant=True, is_right=True, materials=materials, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, materials=materials, parent_obj=carapace)
    
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, materials=materials, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, materials=materials, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()
