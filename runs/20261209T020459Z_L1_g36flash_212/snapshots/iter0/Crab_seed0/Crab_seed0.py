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
        ramp.color_ramp.elements[0].color = (0.12, 0.02, 0.01, 1.0) # Deep dark brown
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (0.32, 0.06, 0.02, 1.0) # Rich reddish brown
        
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
        ramp_c.color_ramp.elements[0].color = (0.75, 0.08, 0.03, 1.0) # Vivid Red
        ramp_c.color_ramp.elements[1].position = 0.75
        ramp_c.color_ramp.elements[1].color = (0.92, 0.90, 0.85, 1.0) # Creamy White tip
        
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
        ramp_l.color_ramp.elements[0].color = (0.42, 0.14, 0.03, 1.0) # Darker orange-brown
        ramp_l.color_ramp.elements[1].position = 0.8
        ramp_l.color_ramp.elements[1].color = (0.78, 0.28, 0.05, 1.0) # Bright orange-brown
        
        links_l.new(tex_noise_l.outputs['Factor'], ramp_l.inputs['Factor'])
        links_l.new(ramp_l.outputs['Color'], bsdf_l.inputs['Base Color'])

    # 5. Eyestalk & Cornea Materials
    mat_eyestalk = bpy.data.materials.new(name="Eyestalk_Material")
    mat_eyestalk.use_nodes = True
    bsdf_es = mat_eyestalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_es:
        bsdf_es.inputs['Base Color'].default_value = (0.90, 0.88, 0.82, 1.0) # White / pale cream
        bsdf_es.inputs['Roughness'].default_value = 0.3

    mat_cornea = bpy.data.materials.new(name="Cornea_Material")
    mat_cornea.use_nodes = True
    bsdf_co = mat_cornea.node_tree.nodes.get("Principled BSDF")
    if bsdf_co:
        bsdf_co.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0) # Black glossy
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
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=20, radius=1.0)
    
    # Shape into shore crab carapace
    for v in bm.verts:
        x, y, z = v.co
        
        # Low profile Z flattening
        if z < 0:
            z *= 0.40
            if abs(x) < 0.6 and y < 0.2:
                z *= 0.85 # Sternum indentation underneath
        else:
            z *= 0.52
            # Cardiac dome & dorsal grooves
            d_center = math.sqrt(x*x + y*y)
            if d_center < 0.65:
                z += (0.65 - d_center) * 0.18
        
        # Shore crab wide fan shape (widest near front-mid)
        width_fac = 1.48 * (1.0 - 0.16 * (y - 0.1)**2)
        x *= width_fac
        
        # Lateral teeth / serrated margin along front-sides
        if y > -0.1 and abs(x) > 0.35:
            angle = math.atan2(y, abs(x))
            teeth = math.sin(angle * 13.0) * 0.045
            if y > 0.15:
                x += math.copysign(teeth, x)
                y += teeth * 0.4
        
        # Front orbital sockets for eye stalks
        if y > 0.68 and 0.12 < abs(x) < 0.36:
            y -= 0.07
            z -= 0.04
            
        # Front central rostrum tip
        if y > 0.72 and abs(x) < 0.12:
            y += 0.05
            
        v.co = Vector((x, y, z))

    bm.to_mesh(mesh)
    bm.free()
    
    # Subsurf & Smooth
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    obj.data.materials.append(materials['carapace'])
    return obj

def create_eyestalk(is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    # Stalk cylinder
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.03,
        radius2=0.04,
        depth=0.16
    )
    
    mesh = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm.to_mesh(mesh)
    bm.free()
    
    stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh)
    bpy.context.collection.objects.link(stalk_obj)
    stalk_obj.parent = parent_obj
    stalk_obj.data.materials.append(materials['eyestalk'])
    
    # Black Cornea Cap at tip
    bm_eye = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye, u_segments=16, v_segments=12, radius=0.045)
    for v in bm_eye.verts:
        v.co.z *= 0.75
        v.co.y += 0.08
    
    mesh_eye = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
    bm_eye.to_mesh(mesh_eye)
    bm_eye.free()
    
    eye_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_eye)
    bpy.context.collection.objects.link(eye_obj)
    eye_obj.parent = stalk_obj
    eye_obj.data.materials.append(materials['cornea'])
    
    # Smooth shading
    for p in mesh.polygons: p.use_smooth = True
    for p in mesh_eye.polygons: p.use_smooth = True
    
    # Position in orbital socket
    stalk_obj.location = Vector((side * 0.22, 0.70, 0.06))
    stalk_obj.rotation_euler = Euler((math.radians(35), math.radians(-side * 18), math.radians(side * 12)), 'XYZ')

def create_claw(is_dominant, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.45 if is_dominant else 0.95
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    # 1. Main Palm & Fixed Finger
    bm_palm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_palm, u_segments=24, v_segments=16, radius=0.32)
    
    for v in bm_palm.verts:
        x, y, z = v.co
        x *= 0.7 * scale
        y *= 1.25 * scale
        z *= 0.85 * scale
        
        # Extend lower jaw / fixed finger forward
        if y > 0 and z < 0.04 * scale:
            y_ext = y * 1.85
            taper = max(0.04, 1.0 - (y_ext / (0.85 * scale)))
            x *= taper
            z *= taper
            if y_ext > 0.28 * scale:
                x -= side * (y_ext - 0.28 * scale)**2 * 0.42
                z += (y_ext - 0.28 * scale)**2 * 0.25
            y = y_ext
            
        v.co = Vector((x, y, z))
        
    mesh_palm = bpy.data.meshes.new(f"PalmMesh_{'R' if is_right else 'L'}")
    bm_palm.to_mesh(mesh_palm)
    bm_palm.free()
    
    palm_obj = bpy.data.objects.new(f"Claw_Palm_{'R' if is_right else 'L'}", mesh_palm)
    bpy.context.collection.objects.link(palm_obj)
    palm_obj.parent = parent_obj
    palm_obj.data.materials.append(mat)
    
    mod1 = palm_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod1.levels = 2
    mod1.render_levels = 2
    for p in mesh_palm.polygons: p.use_smooth = True
    
    # 2. Movable Upper Finger (Dactylus) - Open pincer tip!
    bm_dact = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dact, u_segments=20, v_segments=12, radius=0.22)
    
    for v in bm_dact.verts:
        x, y, z = v.co
        x *= 0.5 * scale
        y *= 1.55 * scale
        z *= 0.5 * scale
        
        if y > 0:
            taper = max(0.04, 1.0 - (y / (0.75 * scale)))
            x *= taper
            z *= taper
            arch = math.sin((y / (0.75 * scale)) * math.pi) * 0.11 * scale
            z += arch
            if y > 0.25 * scale:
                x -= side * (y - 0.25 * scale)**2 * 0.45
                z -= (y - 0.25 * scale)**2 * 0.35
                
        v.co = Vector((x, y, z))
        
    mesh_dact = bpy.data.meshes.new(f"DactMesh_{'R' if is_right else 'L'}")
    bm_dact.to_mesh(mesh_dact)
    bm_dact.free()
    
    dact_obj = bpy.data.objects.new(f"Claw_Dactyl_{'R' if is_right else 'L'}", mesh_dact)
    bpy.context.collection.objects.link(dact_obj)
    dact_obj.parent = palm_obj
    dact_obj.data.materials.append(mat)
    
    mod2 = dact_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod2.levels = 2
    mod2.render_levels = 2
    for p in mesh_dact.polygons: p.use_smooth = True
    
    # Open pincer position
    dact_obj.location = Vector((0, 0.10 * scale, 0.16 * scale))
    dact_obj.rotation_euler = Euler((math.radians(-24 if is_dominant else -16), math.radians(side * 4), 0), 'XYZ')
    
    # 3. Arm Joint (Carpus & Merus)
    bm_arm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_arm, u_segments=16, v_segments=12, radius=0.20 * scale)
    for v in bm_arm.verts:
        v.co.x *= 0.8
        v.co.y *= 1.15
        v.co.z *= 0.8
        v.co.y -= 0.32 * scale
        v.co.z -= 0.05 * scale
        
    mesh_arm = bpy.data.meshes.new(f"ArmMesh_{'R' if is_right else 'L'}")
    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()
    
    arm_obj = bpy.data.objects.new(f"Claw_Arm_{'R' if is_right else 'L'}", mesh_arm)
    bpy.context.collection.objects.link(arm_obj)
    arm_obj.parent = palm_obj
    arm_obj.data.materials.append(mat)
    
    mod3 = arm_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod3.levels = 2
    mod3.render_levels = 2
    for p in mesh_arm.polygons: p.use_smooth = True
    
    # Position claw relative to body
    pos_x = side * (0.82 + (0.32 if is_dominant else 0.10))
    pos_y = 0.52 + (0.12 if is_dominant else 0.0)
    pos_z = -0.06
    
    palm_obj.location = Vector((pos_x, pos_y, pos_z))
    palm_obj.rotation_euler = Euler((math.radians(12), math.radians(-side * 14), math.radians(-side * 28)), 'XYZ')

def create_walking_leg(leg_idx, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    angles_z = [18, -8, -32, -58]
    scales = [0.95, 1.0, 0.95, 0.82]
    length_fac = scales[leg_idx]
    
    bm = bmesh.new()
    radius = 0.062 * length_fac
    
    p0 = Vector((0, 0, 0))
    p1 = Vector((side * 0.42 * length_fac, 0, 0.16 * length_fac))
    p2 = Vector((side * 0.82 * length_fac, 0, -0.16 * length_fac))
    p3 = Vector((side * 1.12 * length_fac, 0, -0.42 * length_fac))
    
    num_pts = 18
    path_verts = []
    for i in range(num_pts):
        t = i / (num_pts - 1)
        if t < 0.4:
            pt = p0.lerp(p1, t / 0.4)
        elif t < 0.7:
            pt = p1.lerp(p2, (t - 0.4) / 0.3)
        else:
            pt = p2.lerp(p3, (t - 0.7) / 0.3)
        path_verts.append(pt)
        
    prev_ring = []
    for i, center in enumerate(path_verts):
        if i < len(path_verts) - 1:
            tangent = (path_verts[i+1] - center).normalized()
        else:
            tangent = (center - path_verts[i-1]).normalized()
            
        t_factor = i / (len(path_verts) - 1)
        current_r = radius * (1.0 - 0.72 * (t_factor ** 0.85))
        if t_factor > 0.88:
            current_r = max(0.005, radius * 0.08)
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for j in range(8):
            angle = (2 * math.pi * j) / 8
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * current_r
            offset.z *= 0.75
            v = bm.verts.new(center + offset)
            ring.append(v)
            
        if prev_ring:
            for j in range(8):
                j_next = (j + 1) % 8
                bm.faces.new([prev_ring[j], ring[j], ring[j_next], prev_ring[j_next]])
        prev_ring = ring

    bm.faces.new(prev_ring)
    
    mesh = bpy.data.meshes.new(f"LegMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm.to_mesh(mesh)
    bm.free()
    
    leg_obj = bpy.data.objects.new(f"Leg_{leg_idx+1}_{'R' if is_right else 'L'}", mesh)
    bpy.context.collection.objects.link(leg_obj)
    leg_obj.parent = parent_obj
    leg_obj.data.materials.append(materials['leg'])
    
    mod = leg_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 1
    mod.render_levels = 2
    for p in mesh.polygons: p.use_smooth = True
    
    y_offsets = [0.24, 0.0, -0.24, -0.48]
    leg_obj.location = Vector((side * 0.65, y_offsets[leg_idx], -0.14))
    leg_obj.rotation_euler = Euler((0, math.radians(side * 4), math.radians(side * angles_z[leg_idx])), 'XYZ')

def main():
    clear_scene()
    materials = create_materials()
    
    # Main Body
    carapace = create_carapace(materials)
    
    # Eyestalks
    create_eyestalk(is_right=True, materials=materials, parent_obj=carapace)
    create_eyestalk(is_right=False, materials=materials, parent_obj=carapace)
    
    # Claws: Dominant Right Claw (Elongated, prominent, red & white) & Minor Left Claw
    create_claw(is_dominant=True, is_right=True, materials=materials, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, materials=materials, parent_obj=carapace)
    
    # 4 Pairs of Walking Legs (Orange-brown)
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, materials=materials, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, materials=materials, parent_obj=carapace)

    # Select carapace as active
    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()