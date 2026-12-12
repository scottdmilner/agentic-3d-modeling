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
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.25

        tex_noise = nodes.new(type='ShaderNodeTexNoise')
        tex_noise.inputs['Scale'].default_value = 14.0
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
        if 'Roughness' in bsdf_c.inputs:
            bsdf_c.inputs['Roughness'].default_value = 0.22
        
        tex_coord = nodes_c.new(type='ShaderNodeTexCoord')
        mapping = nodes_c.new(type='ShaderNodeMapping')
        gradient = nodes_c.new(type='ShaderNodeTexGradient')
        gradient.gradient_type = 'LINEAR'
        
        ramp_c = nodes_c.new(type='ShaderNodeValToRGB')
        ramp_c.color_ramp.elements[0].position = 0.35
        ramp_c.color_ramp.elements[0].color = (0.78, 0.08, 0.03, 1.0)
        ramp_c.color_ramp.elements[1].position = 0.82
        ramp_c.color_ramp.elements[1].color = (0.95, 0.93, 0.88, 1.0)
        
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
        if 'Roughness' in bsdf_sub.inputs:
            bsdf_sub.inputs['Roughness'].default_value = 0.28

    # 4. Walking Leg Material (Orange-brown)
    mat_leg = bpy.data.materials.new(name="Leg_Material")
    mat_leg.use_nodes = True
    nodes_l = mat_leg.node_tree.nodes
    links_l = mat_leg.node_tree.links
    bsdf_l = nodes_l.get("Principled BSDF")
    if bsdf_l:
        if 'Roughness' in bsdf_l.inputs:
            bsdf_l.inputs['Roughness'].default_value = 0.35
        
        tex_noise_l = nodes_l.new(type='ShaderNodeTexNoise')
        tex_noise_l.inputs['Scale'].default_value = 18.0
        
        ramp_l = nodes_l.new(type='ShaderNodeValToRGB')
        ramp_l.color_ramp.elements[0].position = 0.2
        ramp_l.color_ramp.elements[0].color = (0.45, 0.15, 0.03, 1.0)
        ramp_l.color_ramp.elements[1].position = 0.8
        ramp_l.color_ramp.elements[1].color = (0.80, 0.30, 0.06, 1.0)
        
        links_l.new(tex_noise_l.outputs['Factor'], ramp_l.inputs['Factor'])
        links_l.new(ramp_l.outputs['Color'], bsdf_l.inputs['Base Color'])

    # 5. Eyestalk & Cornea Materials
    mat_eyestalk = bpy.data.materials.new(name="Eyestalk_Material")
    mat_eyestalk.use_nodes = True
    bsdf_es = mat_eyestalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_es:
        bsdf_es.inputs['Base Color'].default_value = (0.92, 0.90, 0.85, 1.0)
        if 'Roughness' in bsdf_es.inputs:
            bsdf_es.inputs['Roughness'].default_value = 0.25

    mat_cornea = bpy.data.materials.new(name="Cornea_Material")
    mat_cornea.use_nodes = True
    bsdf_co = mat_cornea.node_tree.nodes.get("Principled BSDF")
    if bsdf_co:
        bsdf_co.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        if 'Roughness' in bsdf_co.inputs:
            bsdf_co.inputs['Roughness'].default_value = 0.05

    return {
        'carapace': mat_carapace,
        'dom_claw': mat_dom_claw,
        'sub_claw': mat_sub_claw,
        'leg': mat_leg,
        'eyestalk': mat_eyestalk,
        'cornea': mat_cornea
    }

def create_tube(bm, points, radii, num_verts=10, close_caps=True):
    """Creates a tube mesh along a list of 3D points in a bmesh."""
    if len(points) < 2:
        return []
    rings = []
    for i, pt in enumerate(points):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == len(points) - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i+1] - points[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        r = radii[i]
        ring_verts = []
        for j in range(num_verts):
            angle = 2.0 * math.pi * j / num_verts
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * r
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(num_verts):
            jn = (j + 1) % num_verts
            bm.faces.new([r1[j], r2[j], r2[jn], r1[jn]])
            
    if close_caps:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        
    return rings

def create_carapace(materials):
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # Wide, flattened shore crab shell shape
        x_fac = 1.48 * (1.0 - 0.16 * (y - 0.1)**2)
        x *= x_fac
        
        if z >= 0:
            z *= 0.38
            # Cardiac & gastric regional elevations
            d2 = x*x + (y - 0.1)**2
            if d2 < 0.65:
                z += (0.65 - d2) * 0.14
        else:
            z *= 0.30
            # Sternum cavity underneath
            if x*x + y*y < 0.55:
                z *= 0.65
                
        # Lateral serrated margin (teeth along carapace sides)
        if y > -0.25 and abs(x) > 0.48:
            angle = math.atan2(y, abs(x))
            serration = math.sin(angle * 13.0) * 0.045
            if serration > 0:
                x += math.copysign(serration, x)
                
        # Orbital notches (recesses for eye stalks)
        if y > 0.60 and 0.12 < abs(x) < 0.32:
            y -= 0.06
            z -= 0.05
            
        # Rostrum (front center tip)
        if y > 0.65 and abs(x) < 0.12:
            y += 0.04
            z += 0.02
            
        v.co = Vector((x, y, z))

    bm.to_mesh(mesh)
    bm.free()
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if 'carapace' in materials:
        obj.data.materials.append(materials['carapace'])
    return obj

def create_eyestalk(is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    stalk_root = bpy.data.objects.new(f"EyestalkRoot_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(stalk_root)
    stalk_root.parent = parent_obj
    
    # Position elevated protruding out of the front orbital notches
    stalk_root.location = Vector((side * 0.20, 0.62, 0.20))
    stalk_root.rotation_euler = Euler((math.radians(35), math.radians(-side * 15), math.radians(side * 10)), 'XYZ')
    
    # 1. Stalk Cylinder Mesh
    bm_stalk = bmesh.new()
    p_stalk = [
        Vector((0, 0, 0)),
        Vector((0, 0.08, 0.12)),
        Vector((0, 0.14, 0.22))
    ]
    r_stalk = [0.035, 0.030, 0.028]
    create_tube(bm_stalk, p_stalk, r_stalk, num_verts=12, close_caps=True)
    
    mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm_stalk.to_mesh(mesh_stalk)
    bm_stalk.free()
    
    stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh_stalk)
    bpy.context.collection.objects.link(stalk_obj)
    stalk_obj.parent = stalk_root
    if 'eyestalk' in materials:
        stalk_obj.data.materials.append(materials['eyestalk'])
        
    # 2. Cornea Bulb Mesh
    bm_eye = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye, u_segments=16, v_segments=12, radius=0.052)
    mesh_eye = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
    bm_eye.to_mesh(mesh_eye)
    bm_eye.free()
    
    eye_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_eye)
    bpy.context.collection.objects.link(eye_obj)
    eye_obj.parent = stalk_root
    eye_obj.location = Vector((0, 0.14, 0.22))
    if 'cornea' in materials:
        eye_obj.data.materials.append(materials['cornea'])
        
    for p in mesh_stalk.polygons: p.use_smooth = True
    for p in mesh_eye.polygons: p.use_smooth = True

def create_walking_leg(leg_idx, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    
    y_offsets = [0.36, 0.12, -0.12, -0.36]
    z_rotations = [28, 8, -16, -38]
    leg_scales = [0.95, 1.05, 1.0, 0.85]
    scale = leg_scales[leg_idx]
    
    leg_root = bpy.data.objects.new(f"LegRoot_{leg_idx}_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(leg_root)
    leg_root.parent = parent_obj
    
    leg_root.location = Vector((side * 0.65, y_offsets[leg_idx], -0.05))
    leg_root.rotation_euler = Euler((0, 0, math.radians(side * z_rotations[leg_idx])), 'XYZ')
    
    bm = bmesh.new()
    
    # 3 distinct jointed leg segments: Merus (up/out), Propodus (down/out), Dactylus (down/tip)
    p0 = Vector((0, 0, 0))                                           # Coxa attachment
    p1 = Vector((side * 0.45 * scale, 0, 0.22 * scale))             # Knee joint (high point)
    p2 = Vector((side * 0.82 * scale, 0, -0.15 * scale))            # Ankle joint
    p3 = Vector((side * 1.08 * scale, -0.04 * scale, -0.45 * scale)) # Sharp tip
    
    def add_segment_tube(pts_list, rads_list, num_verts=10):
        create_tube(bm, pts_list, rads_list, num_verts=num_verts, close_caps=True)
        
    # Segment 1: Merus
    pts_s1 = [p0.lerp(p1, t/4.0) for t in range(5)]
    rads_s1 = [(0.075 * (1.0 - t/4.0) + 0.060 * (t/4.0)) * scale for t in range(5)]
    add_segment_tube(pts_s1, rads_s1)
    
    # Knee joint knuckle capsule
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.072 * scale, matrix=Matrix.Translation(p1))
    
    # Segment 2: Propodus
    pts_s2 = [p1.lerp(p2, t/4.0) for t in range(5)]
    rads_s2 = [(0.060 * (1.0 - t/4.0) + 0.042 * (t/4.0)) * scale for t in range(5)]
    add_segment_tube(pts_s2, rads_s2)
    
    # Ankle joint knuckle capsule
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.050 * scale, matrix=Matrix.Translation(p2))
    
    # Segment 3: Dactylus (curved sharp tip)
    pts_s3 = []
    rads_s3 = []
    for t_idx in range(6):
        t = t_idx / 5.0
        pt = p2.lerp(p3, t)
        pt.z -= math.sin(t * math.pi) * 0.04 * scale
        r = (0.042 * (1.0 - t) + 0.008 * t) * scale
        pts_s3.append(pt)
        rads_s3.append(r)
    add_segment_tube(pts_s3, rads_s3)
    
    mesh = bpy.data.meshes.new(f"LegMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm.to_mesh(mesh)
    bm.free()
    
    leg_obj = bpy.data.objects.new(f"Leg_{leg_idx+1}_{'R' if is_right else 'L'}", mesh)
    bpy.context.collection.objects.link(leg_obj)
    leg_obj.parent = leg_root
    if 'leg' in materials:
        leg_obj.data.materials.append(materials['leg'])
        
    subsurf = leg_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    for p in mesh.polygons: p.use_smooth = True

def create_claw(is_dominant, is_right, materials, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.35 if is_dominant else 0.85
    mat = materials['dom_claw'] if is_dominant else materials['sub_claw']
    
    claw_root = bpy.data.objects.new(f"ClawRoot_{'R' if is_right else 'L'}", None)
    bpy.context.collection.objects.link(claw_root)
    claw_root.parent = parent_obj
    
    pos_x = side * 0.55
    pos_y = 0.45
    pos_z = -0.05
    claw_root.location = Vector((pos_x, pos_y, pos_z))
    
    # 1. Arm Segments (Merus and Carpus joints)
    bm_arm = bmesh.new()
    
    p_merus_start = Vector((0, 0, 0))
    p_merus_end = Vector((side * 0.28 * scale, 0.18 * scale, 0.08 * scale))
    
    pts_m = [p_merus_start, p_merus_start.lerp(p_merus_end, 0.5), p_merus_end]
    rads_m = [0.08 * scale, 0.10 * scale, 0.09 * scale]
    create_tube(bm_arm, pts_m, rads_m, num_verts=12, close_caps=True)
    
    # Elbow joint bulb
    bmesh.ops.create_uvsphere(bm_arm, u_segments=14, v_segments=10, radius=0.105 * scale, matrix=Matrix.Translation(p_merus_end))
    
    p_carpus_end = Vector((side * 0.40 * scale, 0.42 * scale, 0.05 * scale))
    pts_c = [p_merus_end, p_merus_end.lerp(p_carpus_end, 0.5), p_carpus_end]
    rads_c = [0.09 * scale, 0.11 * scale, 0.10 * scale]
    create_tube(bm_arm, pts_c, rads_c, num_verts=12, close_caps=True)
    
    # Wrist joint bulb
    bmesh.ops.create_uvsphere(bm_arm, u_segments=14, v_segments=10, radius=0.11 * scale, matrix=Matrix.Translation(p_carpus_end))
    
    mesh_arm = bpy.data.meshes.new(f"ArmMesh_{'R' if is_right else 'L'}")
    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()
    
    arm_obj = bpy.data.objects.new(f"ClawArm_{'R' if is_right else 'L'}", mesh_arm)
    bpy.context.collection.objects.link(arm_obj)
    arm_obj.parent = claw_root
    if mat:
        arm_obj.data.materials.append(mat)

    # 2. Propodus (Palm + Lower Fixed Finger)
    bm_palm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_palm, u_segments=24, v_segments=16, radius=0.24 * scale)
    for v in bm_palm.verts:
        x, y, z = v.co
        x *= 0.75
        y *= 1.40
        z *= 0.90
        if y < 0:
            x *= 1.1
        v.co = Vector((x, y, z))
        
    p_fixed = []
    r_fixed = []
    steps_f = 8
    for i in range(steps_f):
        t = i / (steps_f - 1)
        fy = 0.28 * scale + t * 0.48 * scale
        fx = -side * (t ** 1.5) * 0.07 * scale
        fz = -0.05 * scale + (t ** 1.8) * 0.08 * scale
        r = (0.09 * scale) * (1.0 - 0.82 * t)
        p_fixed.append(Vector((fx, fy, fz)))
        r_fixed.append(max(r, 0.012 * scale))
    create_tube(bm_palm, p_fixed, r_fixed, num_verts=10, close_caps=True)
    
    # Internal teeth on lower finger
    for i in range(1, steps_f - 1):
        tooth_pos = p_fixed[i] + Vector((0, 0, r_fixed[i] * 0.8))
        bmesh.ops.create_uvsphere(bm_palm, u_segments=8, v_segments=6, radius=0.018 * scale, matrix=Matrix.Translation(tooth_pos))
    
    mesh_palm = bpy.data.meshes.new(f"PalmMesh_{'R' if is_right else 'L'}")
    bm_palm.to_mesh(mesh_palm)
    bm_palm.free()
    
    palm_obj = bpy.data.objects.new(f"ClawPalm_{'R' if is_right else 'L'}", mesh_palm)
    bpy.context.collection.objects.link(palm_obj)
    palm_obj.parent = claw_root
    palm_obj.location = p_carpus_end
    palm_obj.rotation_euler = Euler((math.radians(10), math.radians(-side * 10), math.radians(-side * 20)), 'XYZ')
    if mat:
        palm_obj.data.materials.append(mat)
        
    # 3. Dactylus (Movable Upper Finger) - Open Pincer Position
    bm_dact = bmesh.new()
    p_dact = []
    r_dact = []
    steps_d = 8
    for i in range(steps_d):
        t = i / (steps_d - 1)
        dy = t * 0.46 * scale
        dx = -side * (t ** 1.5) * 0.07 * scale
        dz = (t ** 0.7) * 0.08 * scale - (t ** 1.8) * 0.14 * scale
        r = (0.085 * scale) * (1.0 - 0.82 * t)
        p_dact.append(Vector((dx, dy, dz)))
        r_dact.append(max(r, 0.012 * scale))
    create_tube(bm_dact, p_dact, r_dact, num_verts=10, close_caps=True)
    
    # Internal teeth on upper finger
    for i in range(1, steps_d - 1):
        tooth_pos = p_dact[i] - Vector((0, 0, r_dact[i] * 0.8))
        bmesh.ops.create_uvsphere(bm_dact, u_segments=8, v_segments=6, radius=0.016 * scale, matrix=Matrix.Translation(tooth_pos))
        
    mesh_dact = bpy.data.meshes.new(f"DactMesh_{'R' if is_right else 'L'}")
    bm_dact.to_mesh(mesh_dact)
    bm_dact.free()
    
    dact_obj = bpy.data.objects.new(f"ClawDactyl_{'R' if is_right else 'L'}", mesh_dact)
    bpy.context.collection.objects.link(dact_obj)
    dact_obj.parent = palm_obj
    dact_obj.location = Vector((0, 0.20 * scale, 0.11 * scale))
    dact_obj.rotation_euler = Euler((math.radians(-25 if is_dominant else -18), math.radians(side * 5), 0), 'XYZ')
    if mat:
        dact_obj.data.materials.append(mat)
        
    for o, m in [(arm_obj, mesh_arm), (palm_obj, mesh_palm), (dact_obj, mesh_dact)]:
        mod = o.modifiers.new(name="Subsurf", type='SUBSURF')
        mod.levels = 1
        mod.render_levels = 2
        for p in m.polygons: p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    # 1. Main Carapace Body
    carapace = create_carapace(materials)
    
    # 2. Distinct Eye Stalks (Protruding & visible)
    create_eyestalk(is_right=True, materials=materials, parent_obj=carapace)
    create_eyestalk(is_right=False, materials=materials, parent_obj=carapace)
    
    # 3. Jointed Chelipeds / Claws with Arm Segments (Dominant Right Claw)
    create_claw(is_dominant=True, is_right=True, materials=materials, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, materials=materials, parent_obj=carapace)
    
    # 4. Multi-segment Jointed Walking Legs (4 pairs)
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, materials=materials, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, materials=materials, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()
