import bpy
import bmesh
import math
from mathutils import Vector, Euler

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

    # 2. Dominant Claw Material (Red body transitioning to white pincer tip)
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

    # 4. Walking Leg Material (Orange-brown)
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
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # Flatten Z (low profile shore crab shell)
        if z < 0:
            z *= 0.32
            r_center = math.sqrt(x*x + y*y)
            if r_center < 0.65:
                z -= (0.65 - r_center) * 0.15 # Underbody sternum depression
        else:
            z *= 0.42
            # Cardiac / gastric regions (dorsal relief domes and cervical groove)
            d_cardiac = math.sqrt(x*x + (y + 0.15)**2)
            if d_cardiac < 0.5:
                z += (0.5 - d_cardiac) * 0.14
            # Dorsal groove ring around cardiac area
            if 0.15 < abs(x) < 0.38 and -0.4 < y < 0.1:
                z -= 0.035
        
        # Shore crab wide fan contour (widest across mid-body)
        width_mod = 1.48 * (1.0 - 0.22 * (y - 0.1)**2)
        x *= width_mod
        y *= 1.05
        
        # Carina / Sharp lateral margin rim around outer edge
        edge_dist = abs(z)
        if edge_dist < 0.16:
            rim_fac = 1.0 + 0.09 * math.cos(edge_dist / 0.16 * math.pi * 0.5)
            x *= rim_fac
            y *= rim_fac
            
        # Anterolateral teeth / serrated margin along front sides
        if y > -0.05 and abs(x) > 0.4:
            angle = math.atan2(y + 0.1, abs(x) - 0.2)
            tooth_wave = math.sin(angle * 11.0)
            if tooth_wave > 0 and abs(z) < 0.2:
                spine_strength = (abs(x) - 0.4) * 0.14 * tooth_wave
                x += math.copysign(spine_strength, x)
                y += spine_strength * 0.4
                
        # Front orbital sockets for eye stalks (notches at front rim)
        if y > 0.60 and 0.16 < abs(x) < 0.38:
            indent = (1.0 - abs(abs(x) - 0.27) / 0.11)
            if indent > 0:
                y -= indent * 0.11
                z -= indent * 0.06
                
        # Central rostrum tip between eye sockets
        if y > 0.65 and abs(x) <= 0.16:
            rostrum_ext = 0.06 * (1.0 - (x / 0.16)**2)
            if abs(x) < 0.04:
                rostrum_ext -= 0.025
            y += rostrum_ext
            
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

def create_eyestalk(is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    # 1. Stalk Cylinder
    bm_s = bmesh.new()
    bmesh.ops.create_cone(
        bm_s,
        cap_ends=True,
        segments=16,
        radius1=0.036,
        radius2=0.042,
        depth=0.18
    )
    for v in bm_s.verts:
        v.co.z += 0.09
        
    mesh_s = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm_s.to_mesh(mesh_s)
    bm_s.free()
    
    stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh_s)
    bpy.context.collection.objects.link(stalk_obj)
    stalk_obj.parent = parent_obj
    stalk_obj.data.materials.append(materials['eyestalk'])
    
    # 2. Black Cornea Bulb at tip of stalk
    bm_e = bmesh.new()
    bmesh.ops.create_uvsphere(bm_e, u_segments=16, v_segments=12, radius=0.052)
    for v in bm_e.verts:
        v.co.z *= 0.82
        
    mesh_e = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
    bm_e.to_mesh(mesh_e)
    bm_e.free()
    
    eye_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_e)
    bpy.context.collection.objects.link(eye_obj)
    eye_obj.parent = stalk_obj
    eye_obj.location = Vector((0, 0, 0.18))
    eye_obj.data.materials.append(materials['cornea'])
    
    for o in [stalk_obj, eye_obj]:
        mod = o.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in o.data.polygons:
            p.use_smooth = True
            
    # Position inside the orbital socket notch
    stalk_obj.location = Vector((side * 0.27, 0.62, 0.02))
    stalk_obj.rotation_euler = Euler((math.radians(62), math.radians(-side * 15), math.radians(-side * 10)), 'XYZ')

def create_claw(is_dominant, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.55 if is_dominant else 0.92
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    claw_anchor = bpy.data.objects.new(f"Claw_Anchor_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(claw_anchor)
    claw_anchor.parent = parent_obj
    
    # 1. Merus (Upper Arm Segment)
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=16, radius1=0.10*scale, radius2=0.14*scale, depth=0.45*scale)
    for v in bm_m.verts:
        v.co.z += 0.225 * scale
        z_norm = v.co.z / (0.45 * scale)
        v.co.x += math.sin(z_norm * math.pi) * 0.05 * scale
        v.co.y += math.sin(z_norm * math.pi) * 0.04 * scale
        
    mesh_m = bpy.data.meshes.new(f"MerusMesh_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    merus_obj = bpy.data.objects.new(f"Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(merus_obj)
    merus_obj.parent = claw_anchor
    merus_obj.data.materials.append(mat)
    
    # 2. Carpus (Wrist Joint)
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=12, radius=0.16*scale)
    for v in bm_c.verts:
        v.co.x *= 1.2
        v.co.y *= 0.9
        v.co.z *= 0.9
        if v.co.x * side < -0.05 and v.co.y > 0:
            v.co.x -= side * 0.08 * scale
            
    mesh_c = bpy.data.meshes.new(f"CarpusMesh_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    carpus_obj = bpy.data.objects.new(f"Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(carpus_obj)
    carpus_obj.parent = merus_obj
    carpus_obj.location = Vector((0.05 * side * scale, 0.04 * scale, 0.45 * scale))
    carpus_obj.data.materials.append(mat)

    # 3. Propodus (Palm Body & Lower Fixed Finger)
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=0.22*scale)
    for v in bm_p.verts:
        x, y, z = v.co
        x *= 0.85
        z *= 0.95
        y *= 1.1
        
        # Extend lower fixed finger forward with teeth
        if y > 0.1 and z < 0.05:
            ext = (y - 0.1) / (0.15 * scale)
            y_new = y + ext * 0.48 * scale
            taper = max(0.08, 1.0 - ext * 0.75)
            x *= taper
            z = z * taper - ext * 0.05 * scale
            if 0.2 < ext < 0.85 and z > -0.04 * scale:
                z += math.sin(ext * math.pi * 8) * 0.015 * scale # Teeth along cutting edge
            if ext > 0.5:
                x -= side * (ext - 0.5)**2 * 0.22 * scale
                z += (ext - 0.5)**2 * 0.12 * scale
            y = y_new
        v.co = Vector((x, y, z))
        
    mesh_p = bpy.data.meshes.new(f"PropodusMesh_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    propodus_obj = bpy.data.objects.new(f"Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(propodus_obj)
    propodus_obj.parent = carpus_obj
    propodus_obj.location = Vector((side * 0.08 * scale, 0.15 * scale, 0.05 * scale))
    propodus_obj.data.materials.append(mat)
    
    # 4. Dactylus (Movable Upper Finger - Open Pincer Tip)
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=12, radius=0.14*scale)
    for v in bm_d.verts:
        x, y, z = v.co
        x *= 0.65
        z *= 0.7
        y *= 1.2
        
        if y > 0:
            ext = y / (0.15 * scale)
            y_new = y + ext * 0.45 * scale
            taper = max(0.08, 1.0 - ext * 0.75)
            x *= taper
            z *= taper
            arch = math.sin(ext * math.pi) * 0.08 * scale - (ext**1.8) * 0.13 * scale
            z += arch
            if 0.2 < ext < 0.85:
                z -= math.sin(ext * math.pi * 8) * 0.012 * scale # Inner teeth
            if ext > 0.5:
                x -= side * (ext - 0.5)**2 * 0.22 * scale
            y = y_new
        v.co = Vector((x, y, z))
        
    mesh_d = bpy.data.meshes.new(f"DactylusMesh_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    dactylus_obj = bpy.data.objects.new(f"Dactylus_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(dactylus_obj)
    dactylus_obj.parent = propodus_obj
    dactylus_obj.data.materials.append(mat)
    
    # Open pincer angle position
    dactylus_obj.location = Vector((0, 0.12 * scale, 0.10 * scale))
    dactylus_obj.rotation_euler = Euler((math.radians(-28 if is_dominant else -20), math.radians(side * 5), 0), 'XYZ')
    
    # Modifiers & Smooth shading
    for o in [merus_obj, carpus_obj, propodus_obj, dactylus_obj]:
        mod = o.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = 2
        mod.render_levels = 2
        for p in o.data.polygons:
            p.use_smooth = True
            
    # Position & orient entire cheliped
    if is_dominant:
        claw_anchor.location = Vector((side * 0.55, 0.45, -0.08))
        claw_anchor.rotation_euler = Euler((math.radians(-15), math.radians(side * 35), math.radians(side * -20)), 'XYZ')
    else:
        claw_anchor.location = Vector((side * 0.48, 0.48, -0.10))
        claw_anchor.rotation_euler = Euler((math.radians(-10), math.radians(side * 25), math.radians(side * -40)), 'XYZ')

def create_walking_leg(leg_idx, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    leg_scales = [0.95, 1.10, 1.05, 0.85]
    scale = leg_scales[leg_idx]
    
    z_rotations = [28, 6, -18, -45]
    y_anchor = [0.28, 0.05, -0.18, -0.40]
    
    leg_anchor = bpy.data.objects.new(f"Leg_Anchor_{leg_idx}_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(leg_anchor)
    leg_anchor.parent = parent_obj
    leg_anchor.location = Vector((side * 0.60, y_anchor[leg_idx], -0.12))
    leg_anchor.rotation_euler = Euler((0, math.radians(side * 5), math.radians(side * z_rotations[leg_idx])), 'XYZ')
    
    mat = materials['leg']
    
    # 1. Merus (Upper leg segment extending outwards)
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=12, radius1=0.055*scale, radius2=0.045*scale, depth=0.48*scale)
    for v in bm_m.verts:
        v.co.z += 0.24 * scale
        v.co.y *= 0.65 # Flatten horizontally
        z_norm = v.co.z / (0.48 * scale)
        v.co.x += math.sin(z_norm * math.pi) * 0.04 * scale
        
    mesh_m = bpy.data.meshes.new(f"LegMerusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    merus = bpy.data.objects.new(f"LegMerus_{leg_idx}_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(merus)
    merus.parent = leg_anchor
    merus.data.materials.append(mat)
    merus.rotation_euler = Euler((math.radians(5), math.radians(-side * 75), 0), 'XYZ')
    
    # 2. Carpus (Knee Joint)
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=12, v_segments=10, radius=0.05*scale)
    for v in bm_c.verts:
        v.co.y *= 0.7
    mesh_c = bpy.data.meshes.new(f"LegCarpusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    carpus = bpy.data.objects.new(f"LegCarpus_{leg_idx}_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(carpus)
    carpus.parent = merus
    carpus.location = Vector((0, 0, 0.48 * scale))
    carpus.data.materials.append(mat)
    
    # 3. Propodus (Lower leg segment extending downwards)
    bm_p = bmesh.new()
    bmesh.ops.create_cone(bm_p, cap_ends=True, segments=12, radius1=0.042*scale, radius2=0.028*scale, depth=0.42*scale)
    for v in bm_p.verts:
        v.co.z += 0.21 * scale
        v.co.y *= 0.6
    mesh_p = bpy.data.meshes.new(f"LegPropodusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    propodus = bpy.data.objects.new(f"LegPropodus_{leg_idx}_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(propodus)
    propodus.parent = carpus
    propodus.data.materials.append(mat)
    propodus.rotation_euler = Euler((0, math.radians(side * 55), 0), 'XYZ')
    
    # 4. Dactylus (Pointed claw tip curving to ground)
    bm_d = bmesh.new()
    bmesh.ops.create_cone(bm_d, cap_ends=True, segments=12, radius1=0.026*scale, radius2=0.005*scale, depth=0.35*scale)
    for v in bm_d.verts:
        v.co.z += 0.175 * scale
        v.co.y *= 0.6
        z_norm = v.co.z / (0.35 * scale)
        v.co.x -= (z_norm ** 2) * 0.06 * scale # Tip curve
        
    mesh_d = bpy.data.meshes.new(f"LegDactylusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    dactylus = bpy.data.objects.new(f"LegDactylus_{leg_idx}_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(dactylus)
    dactylus.parent = propodus
    dactylus.location = Vector((0, 0, 0.42 * scale))
    dactylus.data.materials.append(mat)
    dactylus.rotation_euler = Euler((0, math.radians(side * 35), 0), 'XYZ')
    
    for o in [merus, carpus, propodus, dactylus]:
        mod = o.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in o.data.polygons:
            p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    # Main Body Carapace
    carapace = create_carapace(materials)
    
    # Orbital Eyestalks
    create_eyestalk(is_right=True, materials=materials, parent_obj=carapace)
    create_eyestalk(is_right=False, materials=materials, parent_obj=carapace)
    
    # Chelipeds: Dominant Right Claw (Elongated red/white pincer) & Minor Left Claw
    create_claw(is_dominant=True, is_right=True, materials=materials, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, materials=materials, parent_obj=carapace)
    
    # 4 Pairs of Articulated Walking Legs
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, materials=materials, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, materials=materials, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()