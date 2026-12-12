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
        bsdf.inputs['Roughness'].default_value = 0.22
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.65
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.65

        tex_noise = nodes.new(type='ShaderNodeTexNoise')
        tex_noise.inputs['Scale'].default_value = 18.0
        tex_noise.inputs['Detail'].default_value = 4.0
        
        ramp = nodes.new(type='ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (0.12, 0.02, 0.01, 1.0)
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (0.35, 0.07, 0.02, 1.0)
        
        links.new(tex_noise.outputs['Factor'], ramp.inputs['Factor'])
        links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        
        bump = nodes.new(type='ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.12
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
        bsdf_c.inputs['Roughness'].default_value = 0.20
        
        tex_coord = nodes_c.new(type='ShaderNodeTexCoord')
        mapping = nodes_c.new(type='ShaderNodeMapping')
        gradient = nodes_c.new(type='ShaderNodeTexGradient')
        gradient.gradient_type = 'LINEAR'
        
        ramp_c = nodes_c.new(type='ShaderNodeValToRGB')
        ramp_c.color_ramp.elements[0].position = 0.30
        ramp_c.color_ramp.elements[0].color = (0.78, 0.09, 0.03, 1.0)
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
        bsdf_sub.inputs['Roughness'].default_value = 0.25

    # 4. Walking Leg Material
    mat_leg = bpy.data.materials.new(name="Leg_Material")
    mat_leg.use_nodes = True
    nodes_l = mat_leg.node_tree.nodes
    links_l = mat_leg.node_tree.links
    bsdf_l = nodes_l.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Roughness'].default_value = 0.30
        
        tex_noise_l = nodes_l.new(type='ShaderNodeTexNoise')
        tex_noise_l.inputs['Scale'].default_value = 22.0
        
        ramp_l = nodes_l.new(type='ShaderNodeValToRGB')
        ramp_l.color_ramp.elements[0].position = 0.2
        ramp_l.color_ramp.elements[0].color = (0.45, 0.15, 0.03, 1.0)
        ramp_l.color_ramp.elements[1].position = 0.8
        ramp_l.color_ramp.elements[1].color = (0.82, 0.32, 0.06, 1.0)
        
        links_l.new(tex_noise_l.outputs['Factor'], ramp_l.inputs['Factor'])
        links_l.new(ramp_l.outputs['Color'], bsdf_l.inputs['Base Color'])

    # 5. Eyestalk & Cornea Materials
    mat_eyestalk = bpy.data.materials.new(name="Eyestalk_Material")
    mat_eyestalk.use_nodes = True
    bsdf_es = mat_eyestalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_es:
        bsdf_es.inputs['Base Color'].default_value = (0.88, 0.85, 0.78, 1.0)
        bsdf_es.inputs['Roughness'].default_value = 0.35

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
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # Scale base proportions (wide shore crab carapace)
        x *= 0.88
        y *= 0.62
        z *= 0.22
        
        # Posterior margin (straightened back edge)
        if y < -0.42:
            y = -0.42 + (y + 0.42) * 0.22
            
        # Anterolateral teeth on lateral margins
        if -0.1 < y < 0.48 and abs(x) > 0.42:
            t_param = (y - (-0.1)) / 0.58
            tooth_wave = math.sin(t_param * 4.0 * math.pi)
            if tooth_wave > 0:
                tooth_offset = (tooth_wave ** 0.5) * 0.075
                x += math.copysign(tooth_offset, x)
                
        # Frontal rostrum & orbital sockets
        if y > 0.42:
            abs_x = abs(x)
            # Central rostrum
            if abs_x < 0.14:
                rostrum_bump = 0.065 * math.cos(abs_x / 0.14 * math.pi * 0.5)
                y += rostrum_bump
            # Eye orbits
            elif 0.14 <= abs_x <= 0.36:
                orbit_indent = 0.08 * math.sin((abs_x - 0.14) / 0.22 * math.pi)
                y -= orbit_indent
                z -= orbit_indent * 0.35
            # Outer orbital teeth
            elif 0.36 < abs_x < 0.48:
                y += 0.035

        # Dorsal regions & grooves
        if z > 0:
            d_center = math.sqrt((x * 0.85)**2 + (y - 0.05)**2)
            if d_center < 0.48:
                z += (0.48 - d_center) * 0.14
            # Cervical groove indent
            if abs(y - 0.08) < 0.07 and abs(x) < 0.55:
                z -= (0.07 - abs(y - 0.08)) * 0.14
        else:
            # Ventral sternum pocket
            z *= 0.55
            if abs(x) < 0.32 and abs(y) < 0.38:
                z -= 0.025
                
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

def create_maxillipeds(materials, parent_obj):
    # 3rd Maxillipeds (Mouthparts covering buccal cavity)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.055
        v.co.y *= 0.080
        v.co.z *= 0.015
        if v.co.y > 0:
            v.co.x *= 0.75
            
    mesh = bpy.data.meshes.new("MaxillipedMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    for is_right in [True, False]:
        side = 1.0 if is_right else -1.0
        obj = bpy.data.objects.new(f"Maxilliped_{'R' if is_right else 'L'}", mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent_obj
        obj.location = Vector((side * 0.06, 0.42, -0.08))
        obj.rotation_euler = Euler((math.radians(35), math.radians(-side * 8), math.radians(side * 6)), 'XYZ')
        obj.data.materials.append(materials['carapace'])
        for p in mesh.polygons:
            p.use_smooth = True

def create_eyestalks(materials, parent_obj):
    for is_right in [True, False]:
        side = 1.0 if is_right else -1.0
        socket_pos = Vector((side * 0.25, 0.46, 0.01))
        
        # Slender stalk
        bm_stalk = bmesh.new()
        bmesh.ops.create_cone(
            bm_stalk,
            cap_ends=True,
            segments=12,
            radius1=0.022,
            radius2=0.026,
            depth=0.12
        )
        for v in bm_stalk.verts:
            v.co.z += 0.06
            
        mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
        bm_stalk.to_mesh(mesh_stalk)
        bm_stalk.free()
        
        stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh_stalk)
        bpy.context.collection.objects.link(stalk_obj)
        stalk_obj.parent = parent_obj
        stalk_obj.location = socket_pos
        stalk_obj.rotation_euler = Euler((math.radians(35), math.radians(-side * 22), math.radians(side * 15)), 'XYZ')
        stalk_obj.data.materials.append(materials['eyestalk'])
        for p in mesh_stalk.polygons:
            p.use_smooth = True
        
        # Cornea sphere at tip
        bm_cornea = bmesh.new()
        bmesh.ops.create_uvsphere(bm_cornea, u_segments=16, v_segments=12, radius=0.032)
        mesh_cornea = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
        bm_cornea.to_mesh(mesh_cornea)
        bm_cornea.free()
        
        cornea_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_cornea)
        bpy.context.collection.objects.link(cornea_obj)
        cornea_obj.parent = stalk_obj
        cornea_obj.location = Vector((0, 0, 0.12))
        cornea_obj.data.materials.append(materials['cornea'])
        for p in mesh_cornea.polygons:
            p.use_smooth = True

def create_claw(is_dominant, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.30 if is_dominant else 0.82
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    base_pos = Vector((side * 0.38, 0.42, -0.09))
    
    # 1. Merus
    l_merus = 0.36 * scale
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=12, radius1=0.08 * scale, radius2=0.07 * scale, depth=l_merus)
    for v in bm_m.verts:
        v.co = Vector((v.co.z + l_merus/2.0, v.co.x * 1.1, v.co.y * 0.85))
    
    mesh_m = bpy.data.meshes.new(f"Claw_Merus_Mesh_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    
    obj_merus = bpy.data.objects.new(f"Claw_Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(obj_merus)
    obj_merus.parent = parent_obj
    obj_merus.location = base_pos
    obj_merus.rotation_euler = Euler((math.radians(12), math.radians(-side * 15), math.radians(side * 48)), 'XYZ')
    obj_merus.data.materials.append(mat)
    for p in mesh_m.polygons:
        p.use_smooth = True
    
    # 2. Carpus
    l_carpus = 0.28 * scale
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=12, radius=0.12 * scale)
    for v in bm_c.verts:
        x, y, z = v.co
        v.co = Vector((x * 1.25, y * 0.85, z * 0.85))
            
    mesh_c = bpy.data.meshes.new(f"Claw_Carpus_Mesh_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    
    obj_carpus = bpy.data.objects.new(f"Claw_Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(obj_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((l_merus, 0, 0))
    obj_carpus.rotation_euler = Euler((math.radians(-10), math.radians(side * 32), math.radians(side * 18)), 'XYZ')
    obj_carpus.data.materials.append(mat)
    for p in mesh_c.polygons:
        p.use_smooth = True
    
    # 3. Propodus (Palm + Fixed Finger fully welded as a single manifold mesh)
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=0.20 * scale)
    for v in bm_p.verts:
        x, y, z = v.co
        x *= 0.80
        y *= 1.25
        z *= 0.95
        
        # Deform lower region into fixed finger tip
        if y > 0 and z < 0.04 * scale:
            progress = y / (0.20 * scale)
            ext_y = y * (1.0 + 1.8 * progress)
            ext_x = x * max(0.12, 1.0 - progress * 0.65) - side * (progress ** 1.8) * 0.06 * scale
            ext_z = z * max(0.12, 1.0 - progress * 0.65) + (progress ** 1.8) * 0.03 * scale
            
            # Integrated tooth ridges (no floating mesh particles)
            if 0.4 < progress < 1.6 and z > -0.04 * scale:
                tooth = max(0.0, math.sin(progress * math.pi * 7.0)) * 0.014 * scale
                ext_z += tooth
                
            x, y, z = ext_x, ext_y, ext_z
        elif y > 0:
            taper = max(0.2, 1.0 - y / (0.30 * scale))
            x *= taper
            z *= taper
            
        v.co = Vector((x, y, z))
        
    mesh_p = bpy.data.meshes.new(f"Claw_Propodus_Mesh_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    
    obj_prop = bpy.data.objects.new(f"Claw_Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(obj_prop)
    obj_prop.parent = obj_carpus
    obj_prop.location = Vector((l_carpus, 0, 0))
    obj_prop.rotation_euler = Euler((math.radians(8), math.radians(-side * 12), math.radians(-side * 32)), 'XYZ')
    obj_prop.data.materials.append(mat)
    
    mod_p = obj_prop.modifiers.new("Subsurf", 'SUBSURF')
    mod_p.levels = 1
    mod_p.render_levels = 2
    for p in mesh_p.polygons:
        p.use_smooth = True
    
    # 4. Dactylus (Movable upper finger, fully welded single mesh)
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=14, radius=0.13 * scale)
    for v in bm_d.verts:
        x, y, z = v.co
        x *= 0.60
        y *= 1.35
        z *= 0.60
        if y > 0:
            progress = y / (0.13 * scale)
            ext_y = y * (1.0 + 1.9 * progress)
            ext_x = x * max(0.1, 1.0 - progress * 0.70) - side * (progress ** 1.8) * 0.055 * scale
            ext_z = z * max(0.1, 1.0 - progress * 0.70) - (progress ** 1.8) * 0.05 * scale
            
            # Integrated tooth bumps
            if 0.3 < progress < 1.5 and z < 0.02 * scale:
                tooth = max(0.0, math.sin(progress * math.pi * 7.0)) * 0.012 * scale
                ext_z -= tooth
                
            x, y, z = ext_x, ext_y, ext_z
            
        v.co = Vector((x, y, z))
        
    mesh_d = bpy.data.meshes.new(f"Claw_Dactyl_Mesh_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    
    obj_dact = bpy.data.objects.new(f"Claw_Dactyl_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(obj_dact)
    obj_dact.parent = obj_prop
    obj_dact.location = Vector((0, 0.10 * scale, 0.10 * scale))
    open_angle = -24.0 if is_dominant else -18.0
    obj_dact.rotation_euler = Euler((math.radians(open_angle), math.radians(side * 3), 0), 'XYZ')
    obj_dact.data.materials.append(mat)
    
    mod_d = obj_dact.modifiers.new("Subsurf", 'SUBSURF')
    mod_d.levels = 1
    mod_d.render_levels = 2
    for p in mesh_d.polygons:
        p.use_smooth = True

def create_walking_leg(leg_idx, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    # Attachment points along lateral underside margin
    y_positions = [0.28, 0.06, -0.14, -0.34]
    x_positions = [0.52, 0.58, 0.56, 0.48]
    base_pos = Vector((side * x_positions[leg_idx], y_positions[leg_idx], -0.11))
    
    # Orientations spreading legs out, up, and arching down to ground
    yaws = [36, 10, -16, -42]
    yaw = side * yaws[leg_idx]
    leg_scale = [0.98, 1.02, 0.95, 0.84][leg_idx]
    
    # 1. Merus (Extends outward & slightly upward)
    l1 = 0.46 * leg_scale
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=12, radius1=0.062 * leg_scale, radius2=0.048 * leg_scale, depth=l1)
    for v in bm_m.verts:
        v.co = Vector((v.co.z + l1/2.0, v.co.x, v.co.y * 0.70))
        
    mesh_m = bpy.data.meshes.new(f"Leg_{leg_idx}_Merus_Mesh_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    
    obj_merus = bpy.data.objects.new(f"Leg_{leg_idx+1}_Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(obj_merus)
    obj_merus.parent = parent_obj
    obj_merus.location = base_pos
    obj_merus.rotation_euler = Euler((math.radians(-side * 5), math.radians(-side * 18), math.radians(yaw)), 'XYZ')
    obj_merus.data.materials.append(materials['leg'])
    for p in mesh_m.polygons:
        p.use_smooth = True
    
    # 2. Carpus (Joint angling down)
    l2 = 0.26 * leg_scale
    bm_c = bmesh.new()
    bmesh.ops.create_cone(bm_c, cap_ends=True, segments=12, radius1=0.048 * leg_scale, radius2=0.040 * leg_scale, depth=l2)
    for v in bm_c.verts:
        v.co = Vector((v.co.z + l2/2.0, v.co.x, v.co.y * 0.75))
        
    mesh_c = bpy.data.meshes.new(f"Leg_{leg_idx}_Carpus_Mesh_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    
    obj_carpus = bpy.data.objects.new(f"Leg_{leg_idx+1}_Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(obj_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((l1, 0, 0))
    obj_carpus.rotation_euler = Euler((0, math.radians(side * 42), math.radians(-side * 6)), 'XYZ')
    obj_carpus.data.materials.append(materials['leg'])
    for p in mesh_c.polygons:
        p.use_smooth = True
    
    # 3. Propodus (Angles further down)
    l3 = 0.38 * leg_scale
    bm_p = bmesh.new()
    bmesh.ops.create_cone(bm_p, cap_ends=True, segments=12, radius1=0.040 * leg_scale, radius2=0.028 * leg_scale, depth=l3)
    for v in bm_p.verts:
        v.co = Vector((v.co.z + l3/2.0, v.co.x, v.co.y * 0.75))
        
    mesh_p = bpy.data.meshes.new(f"Leg_{leg_idx}_Propodus_Mesh_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    
    obj_prop = bpy.data.objects.new(f"Leg_{leg_idx+1}_Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(obj_prop)
    obj_prop.parent = obj_carpus
    obj_prop.location = Vector((l2, 0, 0))
    obj_prop.rotation_euler = Euler((0, math.radians(side * 28), math.radians(side * 4)), 'XYZ')
    obj_prop.data.materials.append(materials['leg'])
    for p in mesh_p.polygons:
        p.use_smooth = True
    
    # 4. Dactylus (Pointed curved leg tip contacting ground)
    l4 = 0.34 * leg_scale
    bm_d = bmesh.new()
    bmesh.ops.create_cone(bm_d, cap_ends=True, segments=10, radius1=0.028 * leg_scale, radius2=0.005 * leg_scale, depth=l4)
    for v in bm_d.verts:
        z_norm = max(0.0, min(1.0, (v.co.z + l4/2.0) / l4))
        curve = (z_norm ** 1.6) * 0.05 * leg_scale
        v.co = Vector((v.co.z + l4/2.0, v.co.x - curve, v.co.y * 0.70))
        
    mesh_d = bpy.data.meshes.new(f"Leg_{leg_idx}_Dactyl_Mesh_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    
    obj_dact = bpy.data.objects.new(f"Leg_{leg_idx+1}_Dactyl_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(obj_dact)
    obj_dact.parent = obj_prop
    obj_dact.location = Vector((l3, 0, 0))
    obj_dact.rotation_euler = Euler((0, math.radians(side * 22), math.radians(-side * 8)), 'XYZ')
    obj_dact.data.materials.append(materials['leg'])
    for p in mesh_d.polygons:
        p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    # Create main central carapace
    carapace = create_carapace(materials)
    
    # Add anterior structures (eyestalks & mouthparts)
    create_eyestalks(materials, parent_obj=carapace)
    create_maxillipeds(materials, parent_obj=carapace)
    
    # Add chelipeds (Dominant claw on Right, Minor claw on Left)
    create_claw(is_dominant=True, is_right=True, materials=materials, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, materials=materials, parent_obj=carapace)
    
    # Add 4 pairs of symmetrical walking legs (8 total)
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, materials=materials, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, materials=materials, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()