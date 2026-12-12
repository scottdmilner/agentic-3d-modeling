import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    for cam in bpy.data.cameras:
        bpy.data.cameras.remove(cam)
    for light in bpy.data.lights:
        bpy.data.lights.remove(light)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_frenet_frame(pos_list):
    n = len(pos_list)
    tangents = []
    normals = []
    binormals = []
    
    for i in range(n):
        if i == 0:
            t = (pos_list[1] - pos_list[0]).normalized()
        elif i == n - 1:
            t = (pos_list[n-1] - pos_list[n-2]).normalized()
        else:
            t = (pos_list[i+1] - pos_list[i-1]).normalized()
        tangents.append(t)
        
    up = Vector((0, 0, 1))
    if abs(tangents[0].dot(up)) > 0.85:
        up = Vector((1, 0, 0))
        
    n0 = tangents[0].cross(up).cross(tangents[0]).normalized()
    normals.append(n0)
    binormals.append(tangents[0].cross(n0).normalized())
    
    for i in range(1, n):
        t_prev = tangents[i-1]
        t_curr = tangents[i]
        v = t_prev.cross(t_curr)
        if v.length > 1e-6:
            angle = math.atan2(v.length, t_prev.dot(t_curr))
            axis = v.normalized()
            n_curr = normals[i-1].copy()
            n_curr.rotate(Matrix.Rotation(angle, 3, axis))
            n_curr = (n_curr - t_curr * t_curr.dot(n_curr)).normalized()
        else:
            n_curr = normals[i-1].copy()
        normals.append(n_curr)
        binormals.append(t_curr.cross(n_curr).normalized())
        
    return tangents, normals, binormals

def add_tube(bm, points, radii, segments=5, cap_top=True, cap_bottom=True):
    if len(points) < 2:
        return []
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(points)
        
    tangents, normals, binormals = get_frenet_frame(points)
    
    rings = []
    for i, p in enumerate(points):
        r = max(radii[i], 0.0001)
        n = normals[i]
        b = binormals[i]
        ring_verts = []
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            offset = (n * math.cos(angle) + b * math.sin(angle)) * r
            v = bm.verts.new(p + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    if cap_bottom and len(rings[0]) >= 3:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) >= 3:
        bm.faces.new(rings[-1])
        
    return rings

def add_reed_leaf(bm, start_pos, stem_dir, out_dir, length=0.8, base_width=0.03, segments=12):
    up_vec = stem_dir.normalized()
    out_vec = (out_dir - up_vec * out_dir.dot(out_vec)).normalized()
    side_vec = up_vec.cross(out_vec).normalized()
    
    points = []
    widths = []
    
    for i in range(segments + 1):
        t = i / segments
        forward_dist = length * (t * 0.65 + 0.35 * (t**1.4))
        arch_height = length * (0.3 * math.sin(t * math.pi * 0.75) - 0.28 * (t**2))
        pos = start_pos + out_vec * forward_dist + up_vec * arch_height
        points.append(pos)
        
        if t < 0.12:
            w = base_width * (0.6 + 0.4 * (t / 0.12))
        else:
            w = base_width * (1.0 - ((t - 0.12) / 0.88)**1.1)
        widths.append(max(w, 0.001))
        
    rows = []
    for i in range(segments + 1):
        p = points[i]
        w = widths[i]
        if i < segments:
            tang = (points[i+1] - p).normalized()
        else:
            tang = (p - points[i-1]).normalized()
            
        local_side = tang.cross(up_vec).normalized()
        if local_side.length < 0.1:
            local_side = side_vec
            
        local_up = local_side.cross(tang).normalized()
        
        v_left = bm.verts.new(p - local_side * (w * 0.5))
        v_mid = bm.verts.new(p - local_up * (w * 0.12))
        v_right = bm.verts.new(p + local_side * (w * 0.5))
        rows.append((v_left, v_mid, v_right))
        
    for i in range(segments):
        r1 = rows[i]
        r2 = rows[i+1]
        bm.faces.new([r1[0], r1[1], r2[1], r2[0]])
        bm.faces.new([r1[1], r1[2], r2[2], r2[1]])

def add_spikelet(bm, pos, direction, scale=1.0, rng=None):
    if rng is None:
        rng = random.Random()
        
    dir_n = direction.normalized()
    up = Vector((0, 0, 1))
    if abs(dir_n.dot(up)) > 0.85:
        up = Vector((1, 0, 0))
    side = dir_n.cross(up).normalized()
    up_orth = side.cross(dir_n).normalized()
    
    glume_len = 0.075 * scale
    glume_rad = 0.009 * scale
    
    glume_pts = [
        pos,
        pos + dir_n * (glume_len * 0.3),
        pos + dir_n * (glume_len * 0.7),
        pos + dir_n * glume_len
    ]
    glume_radii = [0.0015 * scale, glume_rad, glume_rad * 0.65, 0.0005 * scale]
    
    add_tube(bm, glume_pts, glume_radii, segments=4, cap_top=True, cap_bottom=True)
    
    hair_count = rng.randint(4, 6)
    hair_base = pos + dir_n * (glume_len * 0.25)
    
    for h in range(hair_count):
        angle = (2.0 * math.pi * h / hair_count) + rng.uniform(-0.2, 0.2)
        spread = rng.uniform(0.2, 0.45)
        hair_len = rng.uniform(0.06, 0.10) * scale
        
        hair_dir = (dir_n * (1.0 - spread) + (side * math.cos(angle) + up_orth * math.sin(angle)) * spread).normalized()
        h_p0 = hair_base
        h_p1 = hair_base + hair_dir * (hair_len * 0.5) + Vector((rng.uniform(-0.008, 0.008), rng.uniform(-0.008, 0.008), rng.uniform(0.005, 0.015))) * scale
        h_p2 = hair_base + hair_dir * hair_len + Vector((rng.uniform(-0.015, 0.015), rng.uniform(-0.015, 0.015), rng.uniform(0.005, 0.02))) * scale
        
        add_tube(bm, [h_p0, h_p1, h_p2], [0.001 * scale, 0.0006 * scale, 0.0002 * scale], segments=3, cap_top=True, cap_bottom=True)

def generate_reed_inflorescence():
    reset_scene()
    rng = random.Random(42)
    
    bm = bmesh.new()
    
    # 1. Main Stem (Rachis)
    stem_steps = 45
    stem_pts = []
    stem_radii = []
    
    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * 2.7
        x = 0.07 * math.sin(t * math.pi * 1.1) + 0.03 * (t**2)
        y = 0.03 * math.cos(t * math.pi * 0.8) - 0.03
        pos = Vector((x, y, z))
        stem_pts.append(pos)
        
        r = 0.020 * (1.0 - 0.85 * t)
        
        for node_z in [0.35, 0.70]:
            dist = abs(z - node_z)
            if dist < 0.05:
                r *= (1.0 + 0.3 * math.cos(dist / 0.05 * (math.pi / 2)))
                
        stem_radii.append(r)
        
    add_tube(bm, stem_pts, stem_radii, segments=8, cap_top=True, cap_bottom=True)
    
    # 2. Leaves at stem nodes
    idx1 = int(0.35 / 2.7 * stem_steps)
    dir1 = (stem_pts[idx1+1] - stem_pts[idx1-1]).normalized()
    add_reed_leaf(bm, stem_pts[idx1], dir1, Vector((0.85, 0.3, 0.2)), length=0.85, base_width=0.032, segments=12)
    
    idx2 = int(0.70 / 2.7 * stem_steps)
    dir2 = (stem_pts[idx2+1] - stem_pts[idx2-1]).normalized()
    add_reed_leaf(bm, stem_pts[idx2], dir2, Vector((-0.75, -0.45, 0.2)), length=0.75, base_width=0.028, segments=12)
    
    # 3. Panicle / Plume Branches
    start_idx = int(0.85 / 2.7 * stem_steps)
    end_idx = int(2.65 / 2.7 * stem_steps)
    
    num_tiers = 22
    for tier in range(num_tiers):
        t_tier = tier / (num_tiers - 1)
        stem_i = int(start_idx + t_tier * (end_idx - start_idx))
        p_base = stem_pts[stem_i]
        
        if stem_i > 0 and stem_i < len(stem_pts) - 1:
            stem_tangent = (stem_pts[stem_i+1] - stem_pts[stem_i-1]).normalized()
        else:
            stem_tangent = Vector((0, 0, 1))
            
        up_ref = Vector((0, 0, 1))
        side_ref = stem_tangent.cross(up_ref).normalized()
        if side_ref.length < 0.1:
            side_ref = Vector((1, 0, 0))
        orth_ref = stem_tangent.cross(side_ref).normalized()
        
        envelope = 0.36 * math.pow(1.0 - t_tier, 0.75) * math.pow(t_tier + 0.15, 0.45) * 1.5
        
        num_branches = max(2, int(5 - 2.5 * t_tier + rng.uniform(-0.5, 0.5)))
        
        base_azimuth = rng.uniform(0, 2 * math.pi)
        for b in range(num_branches):
            azimuth = base_azimuth + (2 * math.pi * b / num_branches) + rng.uniform(-0.25, 0.25)
            
            tilt_angle = math.radians(rng.uniform(22, 45) * (1.0 - 0.4 * t_tier))
            out_dir = (side_ref * math.cos(azimuth) + orth_ref * math.sin(azimuth)).normalized()
            branch_dir = (stem_tangent * math.cos(tilt_angle) + out_dir * math.sin(tilt_angle)).normalized()
            
            branch_len = max(envelope * rng.uniform(0.82, 1.18), 0.04)
            
            b_steps = 6
            p_branch = []
            r_branch = []
            
            curr_pos = p_base.copy()
            curr_dir = branch_dir.copy()
            
            for s in range(b_steps + 1):
                ts = s / b_steps
                p_branch.append(curr_pos.copy())
                
                r_b = max(0.0055 * (1.0 - 0.8 * ts) * (1.0 - 0.4 * t_tier), 0.0008)
                r_branch.append(r_b)
                
                step_len = (branch_len / b_steps)
                droop = Vector((0, 0, -0.15 * (ts**1.5)))
                curr_dir = (curr_dir + droop * step_len).normalized()
                curr_pos += curr_dir * step_len
                
            add_tube(bm, p_branch, r_branch, segments=4, cap_top=True, cap_bottom=True)
            
            num_sec = max(2, int(6 * (branch_len / 0.35) + rng.uniform(-0.5, 0.5)))
            for sec in range(num_sec):
                sec_t = 0.25 + 0.70 * (sec / max(1, num_sec - 1))
                sec_idx = int(sec_t * b_steps)
                sec_base = p_branch[min(sec_idx, len(p_branch)-1)]
                
                sec_angle = rng.uniform(0, 2 * math.pi)
                sec_tilt = math.radians(rng.uniform(20, 38))
                
                sec_out = (side_ref * math.cos(sec_angle) + orth_ref * math.sin(sec_angle)).normalized()
                sec_dir = (curr_dir * math.cos(sec_tilt) + sec_out * math.sin(sec_tilt)).normalized()
                
                sec_len = rng.uniform(0.04, 0.11) * (1.0 - 0.3 * sec_t)
                sec_p1 = sec_base + sec_dir * sec_len
                
                add_tube(bm, [sec_base, sec_p1], [0.0018, 0.0008], segments=3, cap_top=True, cap_bottom=True)
                
                add_spikelet(bm, sec_p1, sec_dir, scale=rng.uniform(0.85, 1.15), rng=rng)
                if rng.random() > 0.4:
                    mid_p = sec_base + sec_dir * (sec_len * 0.5)
                    add_spikelet(bm, mid_p, sec_dir + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.2))), scale=rng.uniform(0.75, 1.0), rng=rng)
                    
            tip_pos = p_branch[-1]
            add_spikelet(bm, tip_pos, curr_dir, scale=1.1, rng=rng)
            add_spikelet(bm, tip_pos, curr_dir + Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.1)), scale=0.9, rng=rng)

    mesh = bpy.data.meshes.new("ReedPlumeMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    mesh.update()
    
    obj = bpy.data.objects.new("ReedPlume", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    
    mat = bpy.data.materials.new(name="MutedGreenPlume")
    if mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.32, 0.42, 0.24, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.65
    obj.data.materials.append(mat)
    
    cam_data = bpy.data.cameras.new(name="ElevatedCamera")
    cam_obj = bpy.data.objects.new("ElevatedCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    cam_obj.location = Vector((2.8, -2.8, 2.2))
    target = Vector((0.0, 0.0, 1.5))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj
    
    light_data = bpy.data.lights.new(name="SunLight", type='SUN')
    light_data.energy = 3.0
    light_obj = bpy.data.objects.new("SunLight", light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = Vector((3.0, -2.0, 4.0))
    light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
    
    return obj

generate_reed_inflorescence()