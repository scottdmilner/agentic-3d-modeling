import bpy
import bmesh
import math
from mathutils import Vector, Quaternion

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    # Carapace material: rich dark reddish-brown, slightly glossy
    mat_carapace = bpy.data.materials.new(name="Mat_Carapace")
    nodes = mat_carapace.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.035, 0.015, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.65

    # Claw red material
    mat_claw_red = bpy.data.materials.new(name="Mat_Claw_Red")
    bsdf = mat_claw_red.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.62, 0.07, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.28

    # Claw white material (pincer tip)
    mat_claw_white = bpy.data.materials.new(name="Mat_Claw_White")
    bsdf = mat_claw_white.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.89, 0.83, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35

    # Walking leg material: orange-brown
    mat_leg = bpy.data.materials.new(name="Mat_Leg")
    bsdf = mat_leg.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.46, 0.12, 0.025, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.32

    # Eye stalk material: white
    mat_stalk = bpy.data.materials.new(name="Mat_EyeStalk")
    bsdf = mat_stalk.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.88, 0.85, 0.80, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4

    # Eye cornea material: glossy black
    mat_cornea = bpy.data.materials.new(name="Mat_EyeCornea")
    bsdf = mat_cornea.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.05
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.9

    return {
        'carapace': mat_carapace,
        'claw_red': mat_claw_red,
        'claw_white': mat_claw_white,
        'leg': mat_leg,
        'stalk': mat_stalk,
        'cornea': mat_cornea
    }

def create_carapace_mesh(mats):
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 40
    
    # Dorsal Center Top
    v_top_center = bm.verts.new((0, 0.05, 0.36))
    top_grid = []
    
    for r_idx in range(1, n_rings + 1):
        r_frac = r_idx / n_rings
        ring = []
        for s_idx in range(n_seg):
            angle = (s_idx / n_seg) * 2.0 * math.pi
            ca = math.cos(angle)
            sa = math.sin(angle)
            
            rx = 1.45
            ry = 1.05
            y_dir = sa
            x_dir = ca
            
            # Posterior taper
            w_fac = (1.0 + 0.28 * y_dir) if y_dir < 0 else (1.0 + 0.08 * sa)
            
            x = x_dir * rx * w_fac * r_frac
            y = y_dir * ry * r_frac + 0.05 * r_frac
            
            # Anterolateral teeth (5 sharp teeth on outer side rim)
            if r_idx == n_rings and y > -0.3 and abs(x) > 0.4:
                tooth_phase = math.atan2(y, abs(x))
                tooth = 0.08 * max(0, math.sin(tooth_phase * 11.0))
                x += math.copysign(ca * tooth, x)
                y += sa * tooth
                
            # Rostral front teeth
            if r_idx == n_rings and y > 0.8 and abs(x) < 0.35:
                y += 0.04 * math.cos(x * 25.0)
                
            # Regional dorsal humps (gastric, cardiac, branchial regions)
            z_base = 0.36 * (1.0 - (r_frac**1.7))
            gastric = 0.05 * math.exp(-((x)**2 + (y-0.2)**2)*2.5)
            cardiac = 0.04 * math.exp(-((x)**2 + (y+0.35)**2)*3.0)
            branchial = 0.04 * math.exp(-((abs(x)-0.7)**2 + (y+0.0)**2)*2.5)
            groove = -0.03 * math.exp(-((abs(x)-0.4)**2 + (y-0.1)**2)*4.0)
            
            z = z_base + gastric + cardiac + branchial + groove
            
            v = bm.verts.new((x, y, z))
            ring.append(v)
        top_grid.append(ring)
        
    for s_idx in range(n_seg):
        s_next = (s_idx + 1) % n_seg
        bm.faces.new((v_top_center, top_grid[0][s_idx], top_grid[0][s_next]))
        
    for r_idx in range(n_rings - 1):
        for s_idx in range(n_seg):
            s_next = (s_idx + 1) % n_seg
            v1, v2 = top_grid[r_idx][s_idx], top_grid[r_idx][s_next]
            v3, v4 = top_grid[r_idx + 1][s_next], top_grid[r_idx + 1][s_idx]
            bm.faces.new((v1, v2, v3, v4))
            
    # Ventral Sternum Bottom
    v_bot_center = bm.verts.new((0, 0, -0.20))
    bot_grid = []
    
    for r_idx in range(1, n_rings + 1):
        r_frac = r_idx / n_rings
        ring = []
        for s_idx in range(n_seg):
            angle = (s_idx / n_seg) * 2.0 * math.pi
            ca, sa = math.cos(angle), math.sin(angle)
            
            rx, ry = 1.40, 1.00
            y_dir, x_dir = sa, ca
            w_fac = (1.0 + 0.28 * y_dir) if y_dir < 0 else (1.0 + 0.08 * sa)
            
            x = x_dir * rx * w_fac * r_frac
            y = y_dir * ry * r_frac + 0.05 * r_frac
            
            if r_idx == n_rings and y > -0.3 and abs(x) > 0.4:
                tooth_phase = math.atan2(y, abs(x))
                tooth = 0.08 * max(0, math.sin(tooth_phase * 11.0))
                x += math.copysign(ca * tooth, x)
                y += sa * tooth
                
            z = -0.20 * (1.0 - (r_frac**1.4))
            if abs(x) < 0.4:
                z -= 0.03 * (1.0 - (abs(x)/0.4)**2) # abdominal apron flap
                
            v = bm.verts.new((x, y, z))
            ring.append(v)
        bot_grid.append(ring)
        
    for s_idx in range(n_seg):
        s_next = (s_idx + 1) % n_seg
        bm.faces.new((v_bot_center, bot_grid[0][s_next], bot_grid[0][s_idx]))
        
    for r_idx in range(n_rings - 1):
        for s_idx in range(n_seg):
            s_next = (s_idx + 1) % n_seg
            v1, v2 = bot_grid[r_idx][s_idx], bot_grid[r_idx][s_next]
            v3, v4 = bot_grid[r_idx + 1][s_next], bot_grid[r_idx + 1][s_idx]
            bm.faces.new((v1, v4, v3, v2))
            
    # Stitch top and bottom outer rims
    top_outer, bot_outer = top_grid[-1], bot_grid[-1]
    for s_idx in range(n_seg):
        s_next = (s_idx + 1) % n_seg
        v1, v2 = top_outer[s_idx], top_outer[s_next]
        v3, v4 = bot_outer[s_next], bot_outer[s_idx]
        bm.faces.new((v1, v2, v3, v4))
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Mesh_Carapace")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Carapace", mesh)
    obj.data.materials.append(mats['carapace'])
    return obj

def add_tube_segment(bm, p_a, p_b, r_a, r_b, n_seg=12, mat_idx=0):
    dir_v = (p_b - p_a).normalized()
    up = Vector((0, 0, 1))
    if abs(dir_v.dot(up)) > 0.9:
        up = Vector((0, 1, 0))
    norm = dir_v.cross(up).normalized()
    binorm = dir_v.cross(norm).normalized()
    
    v_a, v_b = [], []
    for i in range(n_seg):
        ang = i / n_seg * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        off_a = norm * (ca * r_a * 1.2) + binorm * (sa * r_a * 0.85)
        off_b = norm * (ca * r_b * 1.2) + binorm * (sa * r_b * 0.85)
        v_a.append(bm.verts.new(p_a + off_a))
        v_b.append(bm.verts.new(p_b + off_b))
        
    for i in range(n_seg):
        i_next = (i + 1) % n_seg
        f = bm.faces.new((v_a[i], v_a[i_next], v_b[i_next], v_b[i]))
        f.material_index = mat_idx

def create_claw_mesh(mats, is_right, is_dominant):
    side = 1.0 if is_right else -1.0
    scale = 1.35 if is_dominant else 0.95
    
    bm = bmesh.new()
    
    p_start = Vector((side * 0.55, 0.45, -0.10))
    p_elbow = Vector((side * 1.05, 0.75, 0.02)) * (1.1 if is_dominant else 0.9)
    p_wrist = Vector((side * 1.20, 1.15, 0.12)) * (1.1 if is_dominant else 0.9)
    p_palm = Vector((side * 1.00, 1.55, 0.15)) * (1.1 if is_dominant else 0.9)
    
    # Arm segments (Merus, Carpus)
    add_tube_segment(bm, p_start, p_elbow, 0.11 * scale, 0.13 * scale, mat_idx=0)
    add_tube_segment(bm, p_elbow, p_wrist, 0.13 * scale, 0.15 * scale, mat_idx=0)
    
    # Palm body
    palm_rx = 0.24 * scale
    palm_ry = 0.35 * scale
    palm_rz = 0.28 * scale
    
    n_p_rings = 8
    n_p_seg = 16
    palm_verts = []
    
    for r in range(n_p_rings + 1):
        r_frac = r / n_p_rings
        y_loc = (r_frac - 0.5) * 2.0 * palm_ry
        rad_fac = math.sin(r_frac * math.pi) ** 0.6
        if r_frac < 0.2:
            rad_fac = 0.4 + 0.6 * (r_frac / 0.2)
            
        ring = []
        for s in range(n_p_seg):
            ang = s / n_p_seg * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            x_loc = ca * palm_rx * rad_fac
            z_loc = sa * palm_rz * rad_fac
            
            pos = p_palm + Vector((x_loc, y_loc, z_loc))
            v = bm.verts.new(pos)
            ring.append(v)
        palm_verts.append(ring)
        
    for r in range(n_p_rings):
        for s in range(n_p_seg):
            s_next = (s + 1) % n_p_seg
            v1, v2 = palm_verts[r][s], palm_verts[r][s_next]
            v3, v4 = palm_verts[r+1][s_next], palm_verts[r+1][s]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 0
            
    # Fixed Finger (Lower Pincer)
    finger_base = p_palm + Vector((0, palm_ry * 0.8, -palm_rz * 0.3))
    finger_mid = finger_base + Vector((-side * 0.08, 0.35 * scale, -0.10 * scale))
    finger_tip = finger_base + Vector((-side * 0.15, 0.65 * scale, -0.18 * scale))
    
    add_tube_segment(bm, finger_base, finger_mid, 0.12 * scale, 0.07 * scale, mat_idx=0)
    add_tube_segment(bm, finger_mid, finger_tip, 0.07 * scale, 0.025 * scale, mat_idx=(1 if is_dominant else 0))
    
    # Movable Dactylus (Upper Pincer) - Open Pose!
    dactyl_hinge = p_palm + Vector((0, palm_ry * 0.7, palm_rz * 0.4))
    open_angle = 0.55 if is_dominant else 0.35
    
    dactyl_dir_1 = Vector((-side * 0.05, 0.35 * scale, 0.18 * scale))
    rot_q1 = Quaternion(Vector((1, 0, 0)), open_angle)
    dactyl_mid = dactyl_hinge + (rot_q1 @ dactyl_dir_1)
    
    dactyl_dir_2 = Vector((-side * 0.12, 0.62 * scale, -0.05 * scale))
    rot_q2 = Quaternion(Vector((1, 0, 0)), open_angle * 0.7)
    dactyl_tip = dactyl_hinge + (rot_q2 @ dactyl_dir_2)
    
    add_tube_segment(bm, dactyl_hinge, dactyl_mid, 0.11 * scale, 0.065 * scale, mat_idx=0)
    add_tube_segment(bm, dactyl_mid, dactyl_tip, 0.065 * scale, 0.02 * scale, mat_idx=(1 if is_dominant else 0))
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Mesh_Claw")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Claw_" + ("Right" if is_right else "Left"), mesh)
    obj.data.materials.append(mats['claw_red'])
    if is_dominant:
        obj.data.materials.append(mats['claw_white'])
    return obj

def create_walking_leg_mesh(mats, is_right, index):
    side = 1.0 if is_right else -1.0
    
    # Leg base attachment on sternum
    p0 = Vector((side * (0.65 + 0.04 * index), 0.30 - 0.28 * index, -0.12))
    
    # Leg posture angles (arch upward then drop to ground)
    reach_angles = [0.65, 0.18, -0.30, -0.85] # radians for 4 legs front-to-back
    ang = reach_angles[index]
    
    reach_dist = 1.05 + 0.08 * math.sin(index)
    
    p1 = p0 + Vector((side * reach_dist * math.cos(ang), reach_dist * math.sin(ang), 0.32))
    p2 = p1 + Vector((side * 0.45 * math.cos(ang), 0.45 * math.sin(ang), -0.40))
    p3 = p2 + Vector((side * 0.25 * math.cos(ang), 0.25 * math.sin(ang), -0.22)) # touches ground z=-0.42
    
    bm = bmesh.new()
    path = [p0, p0 * 0.5 + p1 * 0.5 + Vector((0, 0, 0.05)), p1, p1 * 0.5 + p2 * 0.5, p2, p3]
    
    n_pts = len(path)
    n_seg = 10
    rings = []
    
    for idx, pt in enumerate(path):
        t = idx / (n_pts - 1)
        if idx == 0:
            tangent = (path[1] - path[0]).normalized()
        elif idx == n_pts - 1:
            tangent = (path[-1] - path[-2]).normalized()
        else:
            tangent = (path[idx+1] - path[idx-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        r_val = 0.07 * (1.0 - 0.85 * (t**1.1))
        if idx == 0:
            r_val = 0.055
            
        ring_verts = []
        for s in range(n_seg):
            a = (s / n_seg) * 2.0 * math.pi
            ca, sa = math.cos(a) * 1.25, math.sin(a) * 0.75
            offset = normal * (ca * r_val) + binormal * (sa * r_val)
            ring_verts.append(bm.verts.new(pt + offset))
        rings.append(ring_verts)
        
    for i in range(n_pts - 1):
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            v1, v2 = rings[i][s], rings[i][s_next]
            v3, v4 = rings[i+1][s_next], rings[i+1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    tip_v = bm.verts.new(p3)
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((tip_v, rings[-1][s_next], rings[-1][s]))
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(f"Mesh_Leg_{index}")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(f"Leg_{'R' if is_right else 'L'}_{index}", mesh)
    obj.data.materials.append(mats['leg'])
    return obj

def create_eye_stalks_mesh(mats):
    bm = bmesh.new()
    
    for side in [-1.0, 1.0]:
        base_pos = Vector((side * 0.32, 0.84, 0.12))
        tip_pos = base_pos + Vector((side * 0.12, 0.22, 0.08))
        
        dir_v = (tip_pos - base_pos).normalized()
        up = Vector((0, 0, 1))
        norm = dir_v.cross(up).normalized()
        binorm = dir_v.cross(norm).normalized()
        
        r_stalk = 0.038
        n_seg = 12
        v_base, v_tip = [], []
        for i in range(n_seg):
            ang = i / n_seg * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            off = norm * (ca * r_stalk) + binorm * (sa * r_stalk)
            v_base.append(bm.verts.new(base_pos + off))
            v_tip.append(bm.verts.new(tip_pos + off))
            
        for i in range(n_seg):
            i_next = (i + 1) % n_seg
            f = bm.faces.new((v_base[i], v_base[i_next], v_tip[i_next], v_tip[i]))
            f.material_index = 0
            
        # Cornea bulb at tip
        cornea_center = tip_pos + dir_v * 0.04
        r_cornea = 0.055
        n_lat, n_lon = 8, 12
        cornea_grid = []
        for i in range(1, n_lat):
            phi = i / n_lat * math.pi
            ring = []
            for j in range(n_lon):
                theta = j / n_lon * 2.0 * math.pi
                x = cornea_center.x + r_cornea * math.sin(phi) * math.cos(theta)
                y = cornea_center.y + r_cornea * math.sin(phi) * math.sin(theta)
                z = cornea_center.z + r_cornea * math.cos(phi)
                ring.append(bm.verts.new((x, y, z)))
            cornea_grid.append(ring)
            
        top_v = bm.verts.new(cornea_center + Vector((0, 0, r_cornea)))
        bot_v = bm.verts.new(cornea_center + Vector((0, 0, -r_cornea)))
        
        for j in range(n_lon):
            j_next = (j + 1) % n_lon
            f1 = bm.faces.new((top_v, cornea_grid[0][j_next], cornea_grid[0][j]))
            f2 = bm.faces.new((bot_v, cornea_grid[-1][j], cornea_grid[-1][j_next]))
            f1.material_index = 1
            f2.material_index = 1
            
        for i in range(n_lat - 2):
            for j in range(n_lon):
                j_next = (j + 1) % n_lon
                v1, v2 = cornea_grid[i][j], cornea_grid[i][j_next]
                v3, v4 = cornea_grid[i+1][j_next], cornea_grid[i+1][j]
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = 1
                
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Mesh_EyeStalks")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("EyeStalks", mesh)
    obj.data.materials.append(mats['stalk'])
    obj.data.materials.append(mats['cornea'])
    return obj

def build_shore_crab():
    clear_scene()
    mats = create_materials()
    
    crab_parts = []
    
    # 1. Carapace
    carapace_obj = create_carapace_mesh(mats)
    bpy.context.collection.objects.link(carapace_obj)
    crab_parts.append(carapace_obj)
    
    # 2. Dominant Right Claw (Large red & white, open pincer)
    right_claw = create_claw_mesh(mats, is_right=True, is_dominant=True)
    bpy.context.collection.objects.link(right_claw)
    crab_parts.append(right_claw)
    
    # 3. Minor Left Claw
    left_claw = create_claw_mesh(mats, is_right=False, is_dominant=False)
    bpy.context.collection.objects.link(left_claw)
    crab_parts.append(left_claw)
    
    # 4. Walking Legs (4 pairs)
    for i in range(4):
        leg_r = create_walking_leg_mesh(mats, is_right=True, index=i)
        leg_l = create_walking_leg_mesh(mats, is_right=False, index=i)
        bpy.context.collection.objects.link(leg_r)
        bpy.context.collection.objects.link(leg_l)
        crab_parts.extend([leg_r, leg_l])
        
    # 5. Eye Stalks
    eyes_obj = create_eye_stalks_mesh(mats)
    bpy.context.collection.objects.link(eyes_obj)
    crab_parts.append(eyes_obj)
    
    # Join all parts into one final Crab object
    bpy.ops.object.select_all(action='DESELECT')
    for part in crab_parts:
        part.select_set(True)
        
    bpy.context.view_layer.objects.active = carapace_obj
    bpy.ops.object.join()
    
    final_crab = bpy.context.active_object
    final_crab.name = "Crab"
    
    # Add organic smoothness modifier
    subsurf = final_crab.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    bpy.ops.object.shade_smooth()
    
    return final_crab

build_shore_crab()
