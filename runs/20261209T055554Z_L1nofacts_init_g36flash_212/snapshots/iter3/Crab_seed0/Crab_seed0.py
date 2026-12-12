import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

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
        bsdf_c.inputs['Roughness'].default_value = 0.20
        
        tex_coord = nodes_c.new(type='ShaderNodeTexCoord')
        mapping = nodes_c.new(type='ShaderNodeMapping')
        gradient = nodes_c.new(type='ShaderNodeTexGradient')
        gradient.gradient_type = 'LINEAR'
        
        ramp_c = nodes_c.new(type='ShaderNodeValToRGB')
        ramp_c.color_ramp.elements[0].position = 0.35
        ramp_c.color_ramp.elements[0].color = (0.75, 0.08, 0.03, 1.0)
        ramp_c.color_ramp.elements[1].position = 0.78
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
        bsdf_sub.inputs['Base Color'].default_value = (0.58, 0.10, 0.04, 1.0)
        bsdf_sub.inputs['Roughness'].default_value = 0.25

    # 4. Walking Leg Material (Orange-brown)
    mat_leg = bpy.data.materials.new(name="Leg_Material")
    mat_leg.use_nodes = True
    nodes_l = mat_leg.node_tree.nodes
    links_l = mat_leg.node_tree.links
    bsdf_l = nodes_l.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Roughness'].default_value = 0.30
        
        tex_noise_l = nodes_l.new(type='ShaderNodeTexNoise')
        tex_noise_l.inputs['Scale'].default_value = 20.0
        
        ramp_l = nodes_l.new(type='ShaderNodeValToRGB')
        ramp_l.color_ramp.elements[0].position = 0.2
        ramp_l.color_ramp.elements[0].color = (0.45, 0.15, 0.03, 1.0)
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
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # Upper vs Lower shell shaping
        if z < 0:
            # Underside / Ventral apron plate
            z *= 0.20
            if abs(x) < 0.40 and y < 0.25:
                z += 0.04 * (1.0 - abs(x) / 0.40)
        else:
            # Dorsal shell relief
            z *= 0.32
            # Gastric & Cardiac region domes
            r_cardiac = math.sqrt((x * 0.7)**2 + (y + 0.1)**2)
            if r_cardiac < 0.5:
                z += (0.5 - r_cardiac) * 0.15
            # Branchial side domes
            r_branch = math.sqrt((abs(x) - 0.5)**2 + (y + 0.1)**2)
            if r_branch < 0.4:
                z += (0.4 - r_branch) * 0.10
            # Cervical grooves
            if 0.15 < abs(x) < 0.45 and -0.25 < y < 0.1:
                z -= 0.03
        
        # Wide fan contour of shore crab carapace
        x *= 1.25 * (1.0 - 0.18 * y**2)
        y *= 0.85
        
        # Anterolateral teeth (serrated marginal spines on front-side shell edge)
        if 0.0 < y < 0.60 and abs(x) > 0.40:
            t_param = (y - 0.0) / 0.60
            tooth_wave = math.sin(t_param * 4.0 * math.pi)
            if tooth_wave > 0 and abs(z) < 0.15:
                tooth_ext = tooth_wave * 0.07 * (abs(x) - 0.35)
                x += math.copysign(tooth_ext, x)
                y += tooth_ext * 0.20
        
        # Orbital notches for eyes (front edge)
        if y > 0.65 and 0.12 < abs(x) < 0.32:
            notch = 1.0 - abs(abs(x) - 0.22) / 0.10
            if notch > 0:
                y -= notch * 0.10
                z -= notch * 0.04
                
        # Central rostrum tip between eye sockets
        if y > 0.68 and abs(x) <= 0.12:
            rost = 0.06 * (1.0 - (x / 0.12)**2)
            y += rost
            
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
    
    base_pos = Vector((side * 0.22, 0.68, 0.04))
    
    stalk_anchor = bpy.data.objects.new(f"Eyestalk_Anchor_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(stalk_anchor)
    stalk_anchor.parent = parent_obj
    stalk_anchor.location = base_pos
    stalk_anchor.rotation_euler = Euler((math.radians(70), math.radians(-side * 15), math.radians(-side * 10)), 'XYZ')

    # 1. Cylindrical Stalk
    bm_s = bmesh.new()
    stalk_len = 0.14
    bmesh.ops.create_cone(
        bm_s,
        cap_ends=True,
        segments=16,
        radius1=0.030,
        radius2=0.025,
        depth=stalk_len
    )
    for v in bm_s.verts:
        v.co.z += stalk_len * 0.5
        
    mesh_s = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm_s.to_mesh(mesh_s)
    bm_s.free()
    
    stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh_s)
    bpy.context.collection.objects.link(stalk_obj)
    stalk_obj.parent = stalk_anchor
    stalk_obj.data.materials.append(materials['eyestalk'])
    
    # 2. Spherical Cornea Tip
    bm_e = bmesh.new()
    bmesh.ops.create_uvsphere(bm_e, u_segments=16, v_segments=12, radius=0.038)
    mesh_e = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
    bm_e.to_mesh(mesh_e)
    bm_e.free()
    
    eye_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_e)
    bpy.context.collection.objects.link(eye_obj)
    eye_obj.parent = stalk_obj
    eye_obj.location = Vector((0, 0, stalk_len))
    eye_obj.data.materials.append(materials['cornea'])
    
    for o in [stalk_obj, eye_obj]:
        mod = o.modifiers.new(name="Subsurf", type='SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in o.data.polygons:
            p.use_smooth = True

def create_claw(is_dominant, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.35 if is_dominant else 0.85
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    claw_anchor = bpy.data.objects.new(f"Claw_Anchor_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(claw_anchor)
    claw_anchor.parent = parent_obj
    claw_anchor.location = Vector((side * 0.45, 0.52, -0.10))
    claw_anchor.rotation_euler = Euler((math.radians(10), math.radians(side * -25), math.radians(side * -15)), 'XYZ')
    
    # 1. Merus (Upper Arm Segment)
    merus_len = 0.30 * scale
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=14, radius1=0.08*scale, radius2=0.09*scale, depth=merus_len)
    for v in bm_m.verts:
        old_z = v.co.z + merus_len * 0.5
        old_x = v.co.x * 0.85
        old_y = v.co.y * 0.85
        v.co = Vector((old_x, old_z, old_y))
        
    mesh_m = bpy.data.meshes.new(f"MerusMesh_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    merus_obj = bpy.data.objects.new(f"Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(merus_obj)
    merus_obj.parent = claw_anchor
    merus_obj.data.materials.append(mat)
    
    # 2. Carpus (Wrist Joint)
    carpus_rad = 0.11 * scale
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=12, radius=carpus_rad)
    for v in bm_c.verts:
        v.co.y *= 1.15
        v.co.x *= 0.90
        
    mesh_c = bpy.data.meshes.new(f"CarpusMesh_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    carpus_obj = bpy.data.objects.new(f"Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(carpus_obj)
    carpus_obj.parent = merus_obj
    carpus_obj.location = Vector((0, merus_len, 0))
    carpus_obj.rotation_euler = Euler((0, 0, math.radians(side * -20)), 'XYZ')
    carpus_obj.data.materials.append(mat)

    # 3. Propodus (Palm Body & Lower Fixed Finger)
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=0.17*scale)
    for v in bm_p.verts:
        x, y, z = v.co
        x *= 0.80
        z *= 1.10
        
        if y > 0:
            ext = y / (0.17 * scale)
            ext_c = max(0.0, ext)
            y_new = y + ext * 0.40 * scale
            taper = max(0.10, 1.0 - ext * 0.72)
            x *= taper
            z_taper = max(0.08, 1.0 - ext * 0.68)
            z = (z - 0.02 * scale) * z_taper + (ext_c ** 1.3) * 0.02 * scale
            x -= side * (ext_c ** 1.5) * 0.06 * scale
            
            if ext > 0.25 and z > -0.02 * scale:
                z += math.sin(ext * math.pi * 8.0) * 0.012 * scale
            y = y_new
        else:
            y *= 0.8
            
        v.co = Vector((x, y, z))
        
    mesh_p = bpy.data.meshes.new(f"PropodusMesh_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    propodus_obj = bpy.data.objects.new(f"Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(propodus_obj)
    propodus_obj.parent = carpus_obj
    propodus_obj.location = Vector((0, carpus_rad * 0.8, 0))
    propodus_obj.data.materials.append(mat)
    
    # 4. Dactylus (Movable Upper Finger - Open Pincer Tip)
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=12, radius=0.09*scale)
    for v in bm_d.verts:
        x, y, z = v.co
        x *= 0.75
        z *= 0.75
        
        if y > 0:
            ext = y / (0.09 * scale)
            ext_c = max(0.0, ext)
            y_new = y + ext * 0.38 * scale
            taper = max(0.08, 1.0 - ext * 0.75)
            x *= taper
            z *= taper
            z -= (ext_c ** 1.3) * 0.08 * scale
            x -= side * (ext_c ** 1.5) * 0.05 * scale
            if ext > 0.2:
                z -= math.sin(ext * math.pi * 8.0) * 0.010 * scale
            y = y_new
        v.co = Vector((x, y, z))
        
    mesh_d = bpy.data.meshes.new(f"DactylusMesh_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    dactylus_obj = bpy.data.objects.new(f"Dactylus_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(dactylus_obj)
    dactylus_obj.parent = propodus_obj
    dactylus_obj.location = Vector((0, 0.10 * scale, 0.09 * scale))
    dactylus_obj.rotation_euler = Euler((math.radians(-28 if is_dominant else -20), 0, 0), 'XYZ')
    dactylus_obj.data.materials.append(mat)
    
    for o in [merus_obj, carpus_obj, propodus_obj, dactylus_obj]:
        mod = o.modifiers.new(name="Subsurf", type='SUBSURF')
        mod.levels = 2
        mod.render_levels = 2
        for p in o.data.polygons:
            p.use_smooth = True

def create_walking_leg(leg_idx, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    y_positions = [0.32, 0.08, -0.16, -0.40]
    x_positions = [0.72, 0.82, 0.80, 0.70]
    z_positions = [-0.10, -0.10, -0.10, -0.08]
    
    y_angles = [30, 10, -15, -35]
    
    scale_factors = [1.0, 1.1, 1.05, 0.90]
    s = scale_factors[leg_idx]
    
    anchor_loc = Vector((side * x_positions[leg_idx], y_positions[leg_idx], z_positions[leg_idx]))
    
    leg_anchor = bpy.data.objects.new(f"Leg_Anchor_{leg_idx}_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(leg_anchor)
    leg_anchor.parent = parent_obj
    leg_anchor.location = anchor_loc
    
    z_rot = math.radians(y_angles[leg_idx]) if is_right else math.radians(180 - y_angles[leg_idx])
    x_tilt = math.radians(-18)
    y_tilt = math.radians(-22 * side)
    
    leg_anchor.rotation_euler = Euler((x_tilt, y_tilt, z_rot), 'XYZ')
    
    mat = materials['leg']
    
    l_merus = 0.42 * s
    l_propodus = 0.38 * s
    l_dactylus = 0.30 * s
    
    # 1. Merus
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, segments=12, radius1=0.055*s, radius2=0.040*s, depth=l_merus)
    for v in bm_m.verts:
        old_z = v.co.z + l_merus * 0.5
        old_x = v.co.x
        old_y = v.co.y * 0.65
        v.co = Vector((old_z, old_y, old_x))
        
    mesh_m = bpy.data.meshes.new(f"LegMerusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    merus = bpy.data.objects.new(f"LegMerus_{leg_idx}_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(merus)
    merus.parent = leg_anchor
    merus.data.materials.append(mat)
    
    # 2. Carpus
    bm_c = bmesh.new()
    r_carpus = 0.048 * s
    bmesh.ops.create_uvsphere(bm_c, u_segments=12, v_segments=10, radius=r_carpus)
    mesh_c = bpy.data.meshes.new(f"LegCarpusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    carpus = bpy.data.objects.new(f"LegCarpus_{leg_idx}_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(carpus)
    carpus.parent = merus
    carpus.location = Vector((l_merus, 0, 0))
    carpus.rotation_euler = Euler((0, math.radians(65), 0), 'XYZ')
    carpus.data.materials.append(mat)
    
    # 3. Propodus
    bm_p = bmesh.new()
    bmesh.ops.create_cone(bm_p, cap_ends=True, segments=12, radius1=0.038*s, radius2=0.024*s, depth=l_propodus)
    for v in bm_p.verts:
        old_z = v.co.z + l_propodus * 0.5
        old_x = v.co.x
        old_y = v.co.y * 0.65
        v.co = Vector((old_z, old_y, old_x))
        
    mesh_p = bpy.data.meshes.new(f"LegPropodusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    propodus = bpy.data.objects.new(f"LegPropodus_{leg_idx}_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(propodus)
    propodus.parent = carpus
    propodus.data.materials.append(mat)
    
    # 4. Dactylus
    bm_d = bmesh.new()
    bmesh.ops.create_cone(bm_d, cap_ends=True, segments=12, radius1=0.022*s, radius2=0.005*s, depth=l_dactylus)
    for v in bm_d.verts:
        old_z = v.co.z + l_dactylus * 0.5
        old_x = v.co.x
        old_y = v.co.y * 0.60
        factor = max(0.0, min(1.0, old_z / max(1e-5, l_dactylus)))
        z_curve = -0.06 * (factor ** 1.8) * s
        v.co = Vector((old_z, old_y, old_x + z_curve))
        
    mesh_d = bpy.data.meshes.new(f"LegDactylusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    dactylus = bpy.data.objects.new(f"LegDactylus_{leg_idx}_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(dactylus)
    dactylus.parent = propodus
    dactylus.location = Vector((l_propodus, 0, 0))
    dactylus.rotation_euler = Euler((0, math.radians(20), 0), 'XYZ')
    dactylus.data.materials.append(mat)
    
    for o in [merus, carpus, propodus, dactylus]:
        mod = o.modifiers.new(name="Subsurf", type='SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in o.data.polygons:
            p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    carapace = create_carapace(materials)
    
    create_eyestalk(is_right=True, materials=materials, parent_obj=carapace)
    create_eyestalk(is_right=False, materials=materials, parent_obj=carapace)
    
    create_claw(is_dominant=True, is_right=True, materials=materials, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, materials=materials, parent_obj=carapace)
    
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, materials=materials, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, materials=materials, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()
