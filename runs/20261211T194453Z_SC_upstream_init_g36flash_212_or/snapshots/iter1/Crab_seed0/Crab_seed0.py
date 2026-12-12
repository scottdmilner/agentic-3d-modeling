import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # 1. Carapace Material (Dark reddish-brown, mottled texture, semi-glossy)
    mat_carapace = bpy.data.materials.new(name="Carapace_Mat")
    mat_carapace.use_nodes = True
    nodes = mat_carapace.node_tree.nodes
    links = mat_carapace.node_tree.links
    
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Roughness'].default_value = 0.3
        
        tex_noise = nodes.new(type='ShaderNodeTexNoise')
        tex_noise.inputs['Scale'].default_value = 14.0
        tex_noise.inputs['Detail'].default_value = 5.0
        
        ramp = nodes.new(type='ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.3
        ramp.color_ramp.elements[0].color = (0.15, 0.03, 0.01, 1.0) # Deep dark reddish brown
        ramp.color_ramp.elements[1].position = 0.75
        ramp.color_ramp.elements[1].color = (0.38, 0.08, 0.02, 1.0) # Rich reddish brown
        
        links.new(tex_noise.outputs['Factor'], ramp.inputs['Factor'])
        links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        
        bump = nodes.new(type='ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.2
        bump.inputs['Distance'].default_value = 0.015
        links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    # 2. Dominant Claw Material (Vivid red body with gradient to white pincer tips)
    mat_dom_claw = bpy.data.materials.new(name="DomClaw_Mat")
    mat_dom_claw.use_nodes = True
    nodes_c = mat_dom_claw.node_tree.nodes
    links_c = mat_dom_claw.node_tree.links
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Roughness'].default_value = 0.25
        
        tex_coord = nodes_c.new(type='ShaderNodeTexCoord')
        mapping = nodes_c.new(type='ShaderNodeMapping')
        mapping.inputs['Rotation'].default_value = (0, math.radians(90), 0)
        
        gradient = nodes_c.new(type='ShaderNodeTexGradient')
        gradient.gradient_type = 'LINEAR'
        
        ramp_c = nodes_c.new(type='ShaderNodeValToRGB')
        ramp_c.color_ramp.elements[0].position = 0.35
        ramp_c.color_ramp.elements[0].color = (0.75, 0.08, 0.03, 1.0) # Vivid Red
        ramp_c.color_ramp.elements[1].position = 0.70
        ramp_c.color_ramp.elements[1].color = (0.95, 0.92, 0.88, 1.0) # Cream White tip
        
        links_c.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
        links_c.new(mapping.outputs['Vector'], gradient.inputs['Vector'])
        links_c.new(gradient.outputs['Factor'], ramp_c.inputs['Factor'])
        links_c.new(ramp_c.outputs['Color'], bsdf_c.inputs['Base Color'])

    # 3. Minor Claw Material
    mat_sub_claw = bpy.data.materials.new(name="SubClaw_Mat")
    mat_sub_claw.use_nodes = True
    bsdf_sub = mat_sub_claw.node_tree.nodes.get("Principled BSDF")
    if bsdf_sub:
        bsdf_sub.inputs['Base Color'].default_value = (0.55, 0.10, 0.03, 1.0)
        bsdf_sub.inputs['Roughness'].default_value = 0.3

    # 4. Walking Leg Material (Orange-brown)
    mat_leg = bpy.data.materials.new(name="Leg_Mat")
    mat_leg.use_nodes = True
    nodes_l = mat_leg.node_tree.nodes
    links_l = mat_leg.node_tree.links
    bsdf_l = nodes_l.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Roughness'].default_value = 0.35
        tex_noise_l = nodes_l.new(type='ShaderNodeTexNoise')
        tex_noise_l.inputs['Scale'].default_value = 18.0
        
        ramp_l = nodes_l.new(type='ShaderNodeValToRGB')
        ramp_l.color_ramp.elements[0].position = 0.2
        ramp_l.color_ramp.elements[0].color = (0.45, 0.14, 0.02, 1.0)
        ramp_l.color_ramp.elements[1].position = 0.8
        ramp_l.color_ramp.elements[1].color = (0.80, 0.32, 0.04, 1.0)
        
        links_l.new(tex_noise_l.outputs['Factor'], ramp_l.inputs['Factor'])
        links_l.new(ramp_l.outputs['Color'], bsdf_l.inputs['Base Color'])

    # 5. Eye stalk / Cornea
    mat_stalk = bpy.data.materials.new(name="Stalk_Mat")
    mat_stalk.use_nodes = True
    bsdf_st = mat_stalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_st:
        bsdf_st.inputs['Base Color'].default_value = (0.90, 0.88, 0.82, 1.0)
        bsdf_st.inputs['Roughness'].default_value = 0.25

    mat_eye = bpy.data.materials.new(name="Eye_Mat")
    mat_eye.use_nodes = True
    bsdf_e = mat_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_e.inputs['Roughness'].default_value = 0.05

    return {
        'carapace': mat_carapace,
        'dom_claw': mat_dom_claw,
        'sub_claw': mat_sub_claw,
        'leg': mat_leg,
        'stalk': mat_stalk,
        'eye': mat_eye
    }

def create_carapace(materials):
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
    
    # Deform into shore crab shell shape
    for v in bm.verts:
        x, y, z = v.co
        
        # Flatten Z (low-profile carapace)
        if z < 0:
            z *= 0.35
        else:
            z *= 0.45
            # Dorsal grooves & center cardiac dome
            dist_c = math.sqrt(x*x + y*y)
            if dist_c < 0.6:
                z += (0.6 - dist_c) * 0.15
        
        # Fan / broad shape (widest at mid-front)
        width_mod = 1.45 * (1.0 - 0.15 * (y - 0.1)**2)
        x *= width_mod
        
        # Taper rear slightly
        if y < -0.2:
            x *= (1.0 + (y + 0.2) * 0.25)
            
        # Lateral teeth / serrated margin
        if y > -0.3 and abs(x) > 0.4:
            tooth = math.sin(math.atan2(y, abs(x)) * 14.0) * 0.035
            x += math.copysign(tooth, x)
            
        # Front orbit indentations for eyes
        if y > 0.65 and 0.15 < abs(x) < 0.4:
            y -= 0.06
            z -= 0.03
            
        # Front central rostrum
        if y > 0.68 and abs(x) < 0.15:
            y += 0.04
            
        v.co = Vector((x, y, z))

    bm.to_mesh(mesh)
    bm.free()
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    obj.data.materials.append(materials['carapace'])
    return obj

def create_eyestalks(carapace, materials):
    for side in [-1.0, 1.0]:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.035, radius2=0.045, depth=0.18)
        
        mesh = bpy.data.meshes.new("StalkMesh")
        bm.to_mesh(mesh)
        bm.free()
        
        stalk = bpy.data.objects.new("Eyestalk", mesh)
        bpy.context.collection.objects.link(stalk)
        stalk.parent = carapace
        stalk.data.materials.append(materials['stalk'])
        
        # Eye Cornea
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=12, v_segments=10, radius=0.05)
        mesh_e = bpy.data.meshes.new("EyeMesh")
        bm_e.to_mesh(mesh_e)
        bm_e.free()
        
        eye = bpy.data.objects.new("EyeCornea", mesh_e)
        bpy.context.collection.objects.link(eye)
        eye.parent = stalk
        eye.location = Vector((0, 0, 0.09))
        eye.data.materials.append(materials['eye'])
        
        for p in mesh.polygons: p.use_smooth = True
        for p in mesh_e.polygons: p.use_smooth = True
        
        stalk.location = Vector((side * 0.26, 0.72, 0.06))
        stalk.rotation_euler = Euler((math.radians(40), math.radians(-side * 20), math.radians(side * 15)), 'XYZ')

def create_claw(carapace, is_dominant, side, materials):
    # Scale: Dominant claw is significantly larger and longer
    sc = 1.35 if is_dominant else 0.85
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    # 1. Palm & Fixed Finger (Propodus)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.25)
    
    for v in bm.verts:
        x, y, z = v.co
        x *= 0.75 * sc
        y *= 1.3 * sc
        z *= 0.8 * sc
        
        # Fixed finger extension forward
        if y > 0 and z < 0.05 * sc:
            y_ext = y * 1.9
            taper = max(0.05, 1.0 - (y_ext / (0.85 * sc)))
            x *= taper
            z *= taper
            if y_ext > 0.2 * sc:
                x -= side * (y_ext - 0.2 * sc)**1.8 * 0.5
                z += (y_ext - 0.2 * sc)**1.8 * 0.2
            y = y_ext
            
        v.co = Vector((x, y, z))
        
    mesh_palm = bpy.data.meshes.new(f"Palm_{'Dom' if is_dominant else 'Sub'}")
    bm.to_mesh(mesh_palm)
    bm.free()
    
    palm_obj = bpy.data.objects.new(f"ClawPalm_{'R' if side > 0 else 'L'}", mesh_palm)
    bpy.context.collection.objects.link(palm_obj)
    palm_obj.parent = carapace
    palm_obj.data.materials.append(mat)
    
    # 2. Movable Upper Finger (Dactylus) - Open pincer position
    bm_dact = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dact, u_segments=20, v_segments=12, radius=0.18)
    
    for v in bm_dact.verts:
        x, y, z = v.co
        x *= 0.6 * sc
        y *= 1.6 * sc
        z *= 0.5 * sc
        
        if y > 0:
            taper = max(0.04, 1.0 - (y / (0.7 * sc)))
            x *= taper
            z *= taper
            z += math.sin((y / (0.7 * sc)) * math.pi) * 0.08 * sc
            if y > 0.2 * sc:
                x -= side * (y - 0.2 * sc)**1.8 * 0.5
                z -= (y - 0.2 * sc)**1.8 * 0.3
                
        v.co = Vector((x, y, z))
        
    mesh_dact = bpy.data.meshes.new("DactMesh")
    bm_dact.to_mesh(mesh_dact)
    bm_dact.free()
    
    dact_obj = bpy.data.objects.new("ClawDactyl", mesh_dact)
    bpy.context.collection.objects.link(dact_obj)
    dact_obj.parent = palm_obj
    dact_obj.data.materials.append(mat)
    
    dact_obj.location = Vector((0, 0.12 * sc, 0.14 * sc))
    dact_obj.rotation_euler = Euler((math.radians(-28 if is_dominant else -18), math.radians(side * 5), 0), 'XYZ')
    
    # 3. Arm segment (Merus & Carpus) connecting claw to body
    bm_arm = bmesh.new()
    bmesh.ops.create_cone(bm_arm, cap_ends=True, segments=16, radius1=0.12 * sc, radius2=0.18 * sc, depth=0.4 * sc)
    for v in bm_arm.verts:
        v.co.x *= 0.8
        
    mesh_arm = bpy.data.meshes.new("ArmMesh")
    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()
    
    arm_obj = bpy.data.objects.new("ClawArm", mesh_arm)
    bpy.context.collection.objects.link(arm_obj)
    arm_obj.parent = palm_obj
    arm_obj.data.materials.append(mat)
    arm_obj.location = Vector((-side * 0.12 * sc, -0.22 * sc, -0.05 * sc))
    arm_obj.rotation_euler = Euler((math.radians(65), math.radians(-side * 35), math.radians(side * 10)), 'XYZ')
    
    for obj in [palm_obj, dact_obj, arm_obj]:
        mod = obj.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in obj.data.polygons: p.use_smooth = True
        
    # Positioning on front of carapace
    pos_x = side * (0.85 + (0.35 if is_dominant else 0.1))
    pos_y = 0.55 + (0.15 if is_dominant else 0.05)
    pos_z = -0.1
    
    palm_obj.location = Vector((pos_x, pos_y, pos_z))
    palm_obj.rotation_euler = Euler((math.radians(15), math.radians(-side * 20), math.radians(-side * 35)), 'XYZ')

def create_walking_leg(carapace, leg_idx, side, materials):
    # 4 jointed walking legs per side with realistic outward arched posture
    y_offsets = [0.35, 0.1, -0.15, -0.4]
    z_rotations = [25, 5, -18, -42]
    size_scales = [0.95, 1.0, 0.95, 0.85]
    sc = size_scales[leg_idx]
    
    leg_root = bpy.data.objects.new(f"Leg_{leg_idx+1}_{'R' if side > 0 else 'L'}", None)
    bpy.context.collection.objects.link(leg_root)
    leg_root.parent = carapace
    leg_root.location = Vector((side * 0.7, y_offsets[leg_idx], -0.12))
    leg_root.rotation_euler = Euler((0, math.radians(side * 8), math.radians(side * z_rotations[leg_idx])), 'XYZ')
    
    # Segment 1: Merus (extends outward and slightly upward)
    bm1 = bmesh.new()
    bmesh.ops.create_cone(bm1, cap_ends=True, segments=12, radius1=0.065 * sc, radius2=0.05 * sc, depth=0.45 * sc)
    mesh1 = bpy.data.meshes.new("MerusMesh")
    bm1.to_mesh(mesh1)
    bm1.free()
    
    merus = bpy.data.objects.new("Merus", mesh1)
    bpy.context.collection.objects.link(merus)
    merus.parent = leg_root
    merus.location = Vector((side * 0.2 * sc, 0, 0.05 * sc))
    merus.rotation_euler = Euler((0, math.radians(side * 70), 0), 'XYZ')
    merus.data.materials.append(materials['leg'])
    
    # Segment 2: Carpus & Propodus (bends downward and outward)
    bm2 = bmesh.new()
    bmesh.ops.create_cone(bm2, cap_ends=True, segments=12, radius1=0.048 * sc, radius2=0.032 * sc, depth=0.48 * sc)
    mesh2 = bpy.data.meshes.new("PropodusMesh")
    bm2.to_mesh(mesh2)
    bm2.free()
    
    propodus = bpy.data.objects.new("Propodus", mesh2)
    bpy.context.collection.objects.link(propodus)
    propodus.parent = merus
    propodus.location = Vector((0, 0, 0.22 * sc))
    propodus.rotation_euler = Euler((0, math.radians(-side * 55), 0), 'XYZ')
    propodus.data.materials.append(materials['leg'])
    
    # Segment 3: Dactylus (curved sharp tip touching ground)
    bm3 = bmesh.new()
    bmesh.ops.create_cone(bm3, cap_ends=True, segments=12, radius1=0.03 * sc, radius2=0.005 * sc, depth=0.38 * sc)
    
    # Slight curve on dactylus tip
    for v in bm3.verts:
        if v.co.z > 0:
            v.co.x += (v.co.z / (0.38 * sc))**2 * 0.04 * side
            
    mesh3 = bpy.data.meshes.new("DactylMesh")
    bm3.to_mesh(mesh3)
    bm3.free()
    
    dactylus = bpy.data.objects.new("Dactylus", mesh3)
    bpy.context.collection.objects.link(dactylus)
    dactylus.parent = propodus
    dactylus.location = Vector((0, 0, 0.22 * sc))
    dactylus.rotation_euler = Euler((0, math.radians(-side * 35), 0), 'XYZ')
    dactylus.data.materials.append(materials['leg'])
    
    for seg in [merus, propodus, dactylus]:
        mod = seg.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in seg.data.polygons: p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    # 1. Carapace
    carapace = create_carapace(materials)
    
    # 2. Eyestalks
    create_eyestalks(carapace, materials)
    
    # 3. Unequal Claws (Right dominant, Left minor)
    create_claw(carapace, is_dominant=True, side=1.0, materials=materials)
    create_claw(carapace, is_dominant=False, side=-1.0, materials=materials)
    
    # 4. Walking Legs (4 on each side)
    for idx in range(4):
        create_walking_leg(carapace, leg_idx=idx, side=1.0, materials=materials)
        create_walking_leg(carapace, leg_idx=idx, side=-1.0, materials=materials)
        
    # Set carapace active
    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()