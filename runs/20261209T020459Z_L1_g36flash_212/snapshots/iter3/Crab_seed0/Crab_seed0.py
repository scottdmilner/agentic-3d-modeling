import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def create_carapace():
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        width_scale = 1.45
        z_scale = 0.45 if z >= 0 else 0.30
        
        # Expand width in front-middle (shore crab shape)
        w_factor = 1.0 + 0.35 * math.exp(-((y - 0.1)**2) / 0.3)
        x *= w_factor * width_scale
        
        # Posterior margin narrowing
        if y < -0.4:
            taper = 1.0 - 0.4 * ((abs(y) - 0.4) / 0.6)**1.5
            x *= max(0.5, taper)
            
        # Anterolateral teeth (serrated marginal spines along edges)
        if -0.1 < y < 0.68 and abs(x) > 0.4:
            tooth_phase = (y + 0.1) / 0.78 * math.pi * 5.0
            tooth_wave = math.sin(tooth_phase)
            if tooth_wave > 0:
                tooth_mag = (tooth_wave ** 0.5) * 0.065 * (abs(x) / 1.2)
                x += math.copysign(tooth_mag, x)
                y += tooth_mag * 0.35
                
        # Frontal orbital sockets & central rostrum tip
        if y > 0.55:
            ax = abs(x)
            if 0.20 < ax < 0.50:
                orbit_depth = math.exp(-((ax - 0.35)**2)/0.01) * math.exp(-((y - 0.75)**2)/0.02)
                y -= orbit_depth * 0.16
                z_scale *= (1.0 - orbit_depth * 0.35)
            elif ax <= 0.20:
                rostrum_bump = math.cos(ax / 0.20 * math.pi * 0.5) * 0.08
                y += rostrum_bump * math.exp(-((y - 0.7)**2)/0.05)
                
        # Dorsal anatomical grooves & region domes
        if z >= 0:
            dist_h_long = min(abs(x - 0.28), abs(x + 0.28))
            h_groove = math.exp(-(dist_h_long**2)/0.008) * math.exp(-((y - 0.0)**2)/0.2)
            trans_groove = math.exp(-((y - 0.1)**2)/0.005) * math.exp(-(x**2)/0.12)
            groove_depth = max(h_groove, trans_groove) * 0.08
            
            gastric_dome = math.exp(-(x**2)/0.15) * math.exp(-((y - 0.35)**2)/0.08) * 0.08
            cardiac_dome = math.exp(-(x**2)/0.10) * math.exp(-((y + 0.25)**2)/0.08) * 0.06
            branchial = math.exp(-((abs(x) - 0.75)**2)/0.1) * math.exp(-((y - 0.0)**2)/0.15) * 0.07
            
            z = z * z_scale + gastric_dome + cardiac_dome + branchial - groove_depth
            
            # Fine granular surface texture
            granule = (math.sin(x * 35.0) * math.cos(y * 35.0) + math.sin(x * 15.0 + y * 20.0)) * 0.006
            z += granule
        else:
            z *= z_scale
            if abs(x) < 0.6 and y < 0.4:
                flap_center = math.exp(-(x**2)/0.08) * (0.05 + 0.03 * math.cos(y * 12.0))
                z -= flap_center
                
        v.co = Vector((x, y, z))
        
    bm.to_mesh(mesh)
    bm.free()
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def create_eyestalk(is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    
    stalk_mesh = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", stalk_mesh)
    bpy.context.collection.objects.link(stalk_obj)
    stalk_obj.parent = parent_obj
    
    bm = bmesh.new()
    
    res = 16
    length = 0.20
    r_base = 0.048
    
    rings = 10
    prev_ring = []
    for r_idx in range(rings):
        t = r_idx / (rings - 1)
        z_pos = -0.05 + t * (length + 0.05)
        curr_r = r_base * (1.0 - t * 0.2) + (0.006 * math.sin(t * math.pi))
        
        ring = []
        for i in range(res):
            ang = 2 * math.pi * i / res
            x_co = curr_r * math.cos(ang)
            y_co = curr_r * math.sin(ang)
            v = bm.verts.new(Vector((x_co, y_co, z_pos)))
            ring.append(v)
            
        if prev_ring:
            for i in range(res):
                i_next = (i + 1) % res
                bm.faces.new([prev_ring[i], ring[i], ring[i_next], prev_ring[i_next]])
        prev_ring = ring

    cornea_center = Vector((0, 0, length + 0.015))
    cornea_r = 0.056
    
    res_sphere = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=cornea_r)
    for v in res_sphere['verts']:
        v.co += cornea_center
        v.co.z = cornea_center.z + (v.co.z - cornea_center.z) * 0.85
        
    bm.to_mesh(stalk_mesh)
    bm.free()
    
    for poly in stalk_mesh.polygons:
        poly.use_smooth = True
        
    mod = stalk_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 1
    
    stalk_obj.location = Vector((side * 0.30, 0.65, 0.02))
    stalk_obj.rotation_euler = Euler((math.radians(65), math.radians(-side * 15), math.radians(side * 18)), 'XYZ')
    
    return stalk_obj

def add_tube_segment(bm, p_start, p_end, r_start, r_end, flare_start=1.1, flare_end=1.1, flatten_z=0.85, segments=16):
    dir_vec = (p_end - p_start)
    length = dir_vec.length
    if length < 1e-5:
        return
    axis = dir_vec.normalized()
    
    up = Vector((0, 0, 1))
    if abs(axis.dot(up)) > 0.9:
        up = Vector((0, 1, 0))
    right = axis.cross(up).normalized()
    up = right.cross(axis).normalized()
    
    num_rings = 10
    prev_ring = []
    for r_i in range(num_rings):
        t = r_i / (num_rings - 1)
        pos = p_start.lerp(p_end, t)
        
        base_r = r_start * (1.0 - t) + r_end * t
        flare = 1.0
        if t < 0.15:
            flare = 1.0 + (flare_start - 1.0) * ((0.15 - t) / 0.15)**2
        elif t > 0.85:
            flare = 1.0 + (flare_end - 1.0) * ((t - 0.85) / 0.15)**2
            
        curr_r = base_r * flare
        
        ring_verts = []
        for s_i in range(segments):
            ang = 2 * math.pi * s_i / segments
            offset = (right * (math.cos(ang) * curr_r) + up * (math.sin(ang) * curr_r * flatten_z))
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        if prev_ring:
            for s_i in range(segments):
                s_next = (s_i + 1) % segments
                bm.faces.new([prev_ring[s_i], ring_verts[s_i], ring_verts[s_next], prev_ring[s_next]])
        else:
            bm.faces.new(ring_verts[::-1])
        prev_ring = ring_verts
        
    if prev_ring:
        bm.faces.new(prev_ring)

def add_joint_bulb(bm, pos, radius):
    res_bulb = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=radius)
    for v in res_bulb['verts']:
        v.co.z *= 0.82
        v.co += pos

def create_walking_leg_articulated(leg_idx, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    
    leg_scales = [0.95, 1.05, 0.98, 0.85]
    scale = leg_scales[leg_idx]
    
    l_coxa = 0.15 * scale
    l_merus = 0.55 * scale
    l_carpus = 0.28 * scale
    l_propodus = 0.48 * scale
    l_dactylus = 0.42 * scale
    
    r_merus = 0.07 * scale
    r_carpus = 0.06 * scale
    r_propodus = 0.05 * scale
    r_dactylus = 0.04 * scale
    
    y_positions = [0.35, 0.10, -0.15, -0.40]
    base_loc = Vector((side * 0.60, y_positions[leg_idx], -0.12))
    
    z_angles = [25, 0, -25, -55]
    z_rot = z_angles[leg_idx]
    
    mesh = bpy.data.meshes.new(f"LegMesh_{leg_idx}_{'R' if is_right else 'L'}")
    leg_obj = bpy.data.objects.new(f"Leg_{leg_idx+1}_{'R' if is_right else 'L'}", mesh)
    bpy.context.collection.objects.link(leg_obj)
    leg_obj.parent = parent_obj
    
    bm = bmesh.new()
    
    p0 = Vector((0, 0, 0))
    p1 = Vector((side * l_coxa, 0, 0))
    
    merus_angle_up = math.radians(25)
    p2 = p1 + Vector((side * l_merus * math.cos(merus_angle_up), 
                      0, 
                      l_merus * math.sin(merus_angle_up)))
                      
    carpus_angle_down = math.radians(-30)
    p3 = p2 + Vector((side * l_carpus * math.cos(carpus_angle_down), 
                      0, 
                      l_carpus * math.sin(carpus_angle_down)))
                      
    prop_angle_down = math.radians(-65)
    p4 = p3 + Vector((side * l_propodus * math.cos(prop_angle_down), 
                      0, 
                      l_propodus * math.sin(prop_angle_down)))
                      
    dact_angle_down = math.radians(-80)
    p5 = p4 + Vector((side * l_dactylus * math.cos(dact_angle_down) - side * 0.08, 
                      0, 
                      l_dactylus * math.sin(dact_angle_down)))

    add_tube_segment(bm, p0, p1, r_merus * 1.1, r_merus, flare_start=1.3, flare_end=1.2)
    add_joint_bulb(bm, p1, r_merus * 1.15)
    
    add_tube_segment(bm, p1, p2, r_merus, r_carpus * 1.2, flare_start=1.2, flare_end=1.3)
    add_joint_bulb(bm, p2, r_carpus * 1.3)
    
    add_tube_segment(bm, p2, p3, r_carpus * 1.1, r_propodus * 1.2, flare_start=1.25, flare_end=1.2)
    add_joint_bulb(bm, p3, r_propodus * 1.25)
    
    add_tube_segment(bm, p3, p4, r_propodus * 1.1, r_dactylus * 1.1, flare_start=1.2, flare_end=1.1)
    add_joint_bulb(bm, p4, r_dactylus * 1.15)
    
    add_tube_segment(bm, p4, p5, r_dactylus * 1.0, 0.005, flare_start=1.1, flare_end=1.0, flatten_z=0.9)
    
    for i in range(3):
        t_sp = 0.3 + i * 0.25
        sp_pos = p1.lerp(p2, t_sp) + Vector((0, 0, r_merus * 0.5))
        add_joint_bulb(bm, sp_pos, 0.025 * scale)

    bm.to_mesh(mesh)
    bm.free()
    
    mod = leg_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 1
    for p in mesh.polygons:
        p.use_smooth = True
        
    leg_obj.location = base_loc
    leg_obj.rotation_euler = Euler((math.radians((leg_idx - 1.5) * 6), 
                                    math.radians(side * 5), 
                                    math.radians(side * z_rot)), 'XYZ')
    
    return leg_obj

def create_claw(is_dominant, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.45 if is_dominant else 0.95
    
    # 1. Arm Object (Merus + Carpus connecting directly into carapace shell)
    arm_mesh = bpy.data.meshes.new(f"ClawArmMesh_{'R' if is_right else 'L'}")
    arm_obj = bpy.data.objects.new(f"Claw_Arm_{'R' if is_right else 'L'}", arm_mesh)
    bpy.context.collection.objects.link(arm_obj)
    arm_obj.parent = parent_obj
    
    p_body = Vector((side * 0.46, 0.40, -0.08))
    p_elbow = Vector((side * (0.75 + (0.15 if is_dominant else 0.0)), 
                      0.58 + (0.08 if is_dominant else 0.0), 
                      -0.02 + (0.04 if is_dominant else 0.0)))
    p_wrist = Vector((side * (0.68 + (0.12 if is_dominant else 0.0)), 
                      0.80 + (0.15 if is_dominant else 0.0), 
                      0.04 + (0.04 if is_dominant else 0.0)))
    
    bm_arm = bmesh.new()
    
    r_merus_start = 0.12 * scale
    r_merus_end = 0.10 * scale
    add_tube_segment(bm_arm, p_body, p_elbow, r_merus_start, r_merus_end, flare_start=1.2, flare_end=1.25)
    add_joint_bulb(bm_arm, p_elbow, r_merus_end * 1.25)
    
    r_carpus_start = 0.10 * scale
    r_carpus_end = 0.13 * scale
    add_tube_segment(bm_arm, p_elbow, p_wrist, r_carpus_start, r_carpus_end, flare_start=1.2, flare_end=1.3)
    add_joint_bulb(bm_arm, p_wrist, r_carpus_end * 1.15)
    
    bm_arm.to_mesh(arm_mesh)
    bm_arm.free()
    
    for p in arm_mesh.polygons:
        p.use_smooth = True
    mod_arm = arm_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_arm.levels = 1
    
    # 2. Palm & Fixed Finger Object (Propodus + Pollex)
    palm_mesh = bpy.data.meshes.new(f"PalmMesh_{'R' if is_right else 'L'}")
    palm_obj = bpy.data.objects.new(f"Claw_Palm_{'R' if is_right else 'L'}", palm_mesh)
    bpy.context.collection.objects.link(palm_obj)
    palm_obj.parent = parent_obj
    
    bm_palm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_palm, u_segments=32, v_segments=20, radius=0.24 * scale)
    
    for v in bm_palm.verts:
        x, y, z = v.co
        x *= 0.72
        y *= 1.35
        z *= 0.85
        
        # Lower fixed finger (pollex) extending forward & curving inward
        if y > 0 and z < 0.05 * scale:
            y_ext = y * 2.1
            taper = max(0.04, 1.0 - (y_ext / (0.95 * scale)))
            x *= taper
            z *= taper
            if y_ext > 0.25 * scale:
                curve_factor = ((y_ext - 0.25 * scale) / scale)**2
                x -= side * curve_factor * 0.45 * scale
                z -= curve_factor * 0.20 * scale
            y = y_ext
            
        if y < 0.2 * scale and abs(x) > 0.12 * scale:
            bump = math.sin(x * 35.0) * math.cos(z * 35.0) * 0.008 * scale
            x += math.copysign(bump, x)
            
        v.co = Vector((x, y, z))
        
    # Teeth on fixed finger blade (embedded icospheres aligned with finger curvature)
    num_teeth = 6 if is_dominant else 4
    for t_i in range(num_teeth):
        t_factor = 0.30 + (t_i / max(1, num_teeth - 1)) * 0.55
        y_t = 0.95 * scale * t_factor
        tooth_size = (0.028 if (t_i % 2 == 0) else 0.020) * scale
        
        x_c = 0.0
        z_c = 0.0
        if y_t > 0.25 * scale:
            curve_factor = ((y_t - 0.25 * scale) / scale)**2
            x_c -= side * curve_factor * 0.45 * scale
            z_c -= curve_factor * 0.20 * scale
            
        tooth_pos = Vector((x_c, y_t, z_c))
        
        res_tooth = bmesh.ops.create_icosphere(bm_palm, subdivisions=1, radius=tooth_size)
        for tv in res_tooth['verts']:
            tv.co += tooth_pos

    bm_palm.to_mesh(palm_mesh)
    bm_palm.free()
    
    for p in palm_mesh.polygons:
        p.use_smooth = True
    mod_palm = palm_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_palm.levels = 2
    
    # Position palm at wrist
    palm_obj.location = p_wrist
    rot_z = -side * (35 if is_dominant else 25)
    rot_x = 10
    rot_y = -side * 12
    palm_obj.rotation_euler = Euler((math.radians(rot_x), math.radians(rot_y), math.radians(rot_z)), 'XYZ')

    # 3. Movable Upper Finger Object (Dactylus)
    dact_mesh = bpy.data.meshes.new(f"DactMesh_{'R' if is_right else 'L'}")
    dact_obj = bpy.data.objects.new(f"Claw_Dactyl_{'R' if is_right else 'L'}", dact_mesh)
    bpy.context.collection.objects.link(dact_obj)
    dact_obj.parent = palm_obj
    
    bm_dact = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dact, u_segments=24, v_segments=16, radius=0.18 * scale)
    
    for v in bm_dact.verts:
        x, y, z = v.co
        x *= 0.55
        y *= 1.70
        z *= 0.52
        
        if y > 0:
            taper = max(0.04, 1.0 - (y / (0.85 * scale)))
            x *= taper
            z *= taper
            arch = math.sin((y / (0.85 * scale)) * math.pi) * 0.10 * scale
            z += arch
            if y > 0.20 * scale:
                curve_factor = ((y - 0.20 * scale) / scale)**2
                x -= side * curve_factor * 0.48 * scale
                z -= curve_factor * 0.35 * scale
                
        v.co = Vector((x, y, z))
        
    for t_i in range(num_teeth):
        t_factor = 0.25 + (t_i / max(1, num_teeth - 1)) * 0.55
        y_t = 0.85 * scale * t_factor
        tooth_size = (0.025 if (t_i % 2 == 1) else 0.018) * scale
        
        x_c = 0.0
        z_c = math.sin((y_t / (0.85 * scale)) * math.pi) * 0.10 * scale
        if y_t > 0.20 * scale:
            curve_factor = ((y_t - 0.20 * scale) / scale)**2
            x_c -= side * curve_factor * 0.48 * scale
            z_c -= curve_factor * 0.35 * scale
            
        tooth_pos = Vector((x_c, y_t, z_c))
        
        res_dt = bmesh.ops.create_icosphere(bm_dact, subdivisions=1, radius=tooth_size)
        for tv in res_dt['verts']:
            tv.co += tooth_pos

    bm_dact.to_mesh(dact_mesh)
    bm_dact.free()
    
    for p in dact_mesh.polygons:
        p.use_smooth = True
    mod_dact = dact_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_dact.levels = 2
    
    dact_obj.location = Vector((0, 0.12 * scale, 0.15 * scale))
    dact_obj.rotation_euler = Euler((math.radians(-22 if is_dominant else -15), math.radians(side * 4), 0), 'XYZ')

    return palm_obj

def main():
    clear_scene()
    
    carapace = create_carapace()
    
    create_eyestalk(is_right=True, parent_obj=carapace)
    create_eyestalk(is_right=False, parent_obj=carapace)
    
    create_claw(is_dominant=True, is_right=True, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, parent_obj=carapace)
    
    for idx in range(4):
        create_walking_leg_articulated(leg_idx=idx, is_right=True, parent_obj=carapace)
        create_walking_leg_articulated(leg_idx=idx, is_right=False, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()
