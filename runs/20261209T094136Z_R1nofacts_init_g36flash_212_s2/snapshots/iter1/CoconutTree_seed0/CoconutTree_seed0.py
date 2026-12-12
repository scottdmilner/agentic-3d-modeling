import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler
import random

def clear_scene():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def get_trunk_point(t, total_height):
    h = t * total_height
    x = 1.25 * (t ** 1.3) + 0.25 * math.sin(t * math.pi * 1.4)
    y = 0.35 * math.sin(t * math.pi)
    z = h
    return Vector((x, y, z))

def get_trunk_radius(t):
    if t < 0.08:
        tb = t / 0.08
        return 0.52 * (1.0 - 0.24 * tb)
    elif t < 0.9:
        tm = (t - 0.08) / 0.82
        return 0.395 * (1.0 - 0.44 * tm)
    else:
        tt = (t - 0.9) / 0.1
        return 0.221 * (1.0 + 0.28 * tt)

def create_trunk_mesh(total_height=9.5, num_rings=72, num_sides=18):
    bm = bmesh.new()
    prev_ring_top_verts = None
    
    for i in range(num_rings):
        t0 = i / num_rings
        t1 = (i + 0.83) / num_rings
        
        p0 = get_trunk_point(t0, total_height)
        p1 = get_trunk_point(t1, total_height)
        
        eps = 0.005
        tang0 = (get_trunk_point(min(1.0, t0 + eps), total_height) - get_trunk_point(max(0.0, t0 - eps), total_height)).normalized()
        tang1 = (get_trunk_point(min(1.0, t1 + eps), total_height) - get_trunk_point(max(0.0, t1 - eps), total_height)).normalized()
        
        rot0 = Vector((0, 0, 1)).rotation_difference(tang0)
        rot1 = Vector((0, 0, 1)).rotation_difference(tang1)
        
        r0 = get_trunk_radius(t0) * 0.94
        r1 = get_trunk_radius(t1) * 1.06
        
        ring_bot = []
        ring_top = []
        ring_seed = i * 17
        
        for j in range(num_sides):
            angle = 2 * math.pi * j / num_sides
            noise0 = 1.0 + 0.025 * math.sin(angle * 4 + ring_seed)
            noise1 = 1.0 + 0.025 * math.sin(angle * 4 + ring_seed + 1)
            
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            v0_local = Vector((cos_a * r0 * noise0, sin_a * r0 * noise0, 0))
            v1_local = Vector((cos_a * r1 * noise1, sin_a * r1 * noise1, 0))
            
            v0_world = p0 + rot0 @ v0_local
            v1_world = p1 + rot1 @ v1_local
            
            ring_bot.append(bm.verts.new(v0_world))
            ring_top.append(bm.verts.new(v1_world))
            
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm.faces.new([ring_bot[j], ring_bot[j_next], ring_top[j_next], ring_top[j]])
            
        if prev_ring_top_verts:
            for j in range(num_sides):
                j_next = (j + 1) % num_sides
                bm.faces.new([prev_ring_top_verts[j], prev_ring_top_verts[j_next], ring_bot[j_next], ring_bot[j]])
        else:
            bm.faces.new(ring_bot[::-1])
            
        prev_ring_top_verts = ring_top
        
    if prev_ring_top_verts:
        bm.faces.new(prev_ring_top_verts)
        
    bm.normal_update()
    return bm

def create_coconut_bmesh(radius=0.15, length_scale=1.3):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=radius)
    for v in bm.verts:
        v.co.z *= length_scale
        norm_z = v.co.z / (radius * length_scale)
        if norm_z < 0:
            taper = 1.0 + norm_z * 0.35
            v.co.x *= taper
            v.co.y *= taper
        angle = math.atan2(v.co.y, v.co.x)
        lobe = 1.0 + 0.05 * math.cos(3 * angle)
        v.co.x *= lobe
        v.co.y *= lobe
    bm.normal_update()
    return bm

def create_frond_mesh(
    length=4.5,
    arch_height=0.8,
    droop_end=1.5,
    num_leaflet_pairs=52,
    max_leaflet_length=0.75,
    frond_seed=0
):
    bm = bmesh.new()
    random.seed(frond_seed)
    
    num_rachis_steps = 28
    rachis_verts_rings = []
    
    for i in range(num_rachis_steps + 1):
        s = i / num_rachis_steps
        y = s * length
        z = arch_height * math.sin(s * math.pi * 0.75) - droop_end * (s ** 2.2)
        x = 0.06 * math.sin(s * math.pi * 1.2)
        p = Vector((x, y, z))
        
        rad_x = 0.045 * (1.0 - 0.85 * s)
        rad_z = 0.055 * (1.0 - 0.85 * s)
        
        if i < num_rachis_steps:
            s_next = (i + 1) / num_rachis_steps
            y_n = s_next * length
            z_n = arch_height * math.sin(s_next * math.pi * 0.75) - droop_end * (s_next ** 2.2)
            x_n = 0.06 * math.sin(s_next * math.pi * 1.2)
            tangent = (Vector((x_n, y_n, z_n)) - p).normalized()
        else:
            tangent = (p - rachis_verts_rings[-1]['center']).normalized()
            
        up_ref = Vector((0, 0, 1))
        if abs(tangent.z) > 0.999:
            right = Vector((1, 0, 0))
        else:
            right = tangent.cross(up_ref).normalized()
        up = right.cross(tangent).normalized()
        
        v_top = bm.verts.new(p + up * rad_z)
        v_right = bm.verts.new(p + right * rad_x)
        v_bot = bm.verts.new(p - up * rad_z * 0.7)
        v_left = bm.verts.new(p - right * rad_x)
        
        ring = [v_top, v_right, v_bot, v_left]
        rachis_verts_rings.append({'center': p, 'tangent': tangent, 'right': right, 'up': up, 'ring': ring})

    for i in range(num_rachis_steps):
        r1 = rachis_verts_rings[i]['ring']
        r2 = rachis_verts_rings[i+1]['ring']
        for j in range(4):
            j_next = (j + 1) % 4
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    bm.faces.new(rachis_verts_rings[0]['ring'][::-1])
    bm.faces.new(rachis_verts_rings[-1]['ring'])
    
    start_s = 0.14
    end_s = 0.97
    
    for k in range(num_leaflet_pairs):
        t_k = k / (num_leaflet_pairs - 1)
        s = start_s + t_k * (end_s - start_s)
        
        idx_f = s * num_rachis_steps
        idx = min(int(idx_f), num_rachis_steps - 1)
        frac = idx_f - idx
        
        r_curr = rachis_verts_rings[idx]
        r_next = rachis_verts_rings[idx + 1]
        
        p_stem = r_curr['center'].lerp(r_next['center'], frac)
        tangent = r_curr['tangent'].lerp(r_next['tangent'], frac).normalized()
        right = r_curr['right'].lerp(r_next['right'], frac).normalized()
        up = r_curr['up'].lerp(r_next['up'], frac).normalized()
        
        env = math.sin(math.pi * ((s - start_s) / (end_s - start_s)) ** 0.85)
        leaflet_len = max_leaflet_length * env * (0.85 + 0.3 * random.random())
        leaflet_width = 0.04 * env + 0.008
        
        fwd_angle = math.radians(45 + 15 * s)
        v_angle = math.radians(22)
        
        for side in [-1, 1]:
            dir_out = right * side
            dir_fwd = tangent
            dir_up = up
            
            leaf_dir = (dir_fwd * math.cos(fwd_angle) + 
                        dir_out * (math.sin(fwd_angle) * math.cos(v_angle)) + 
                        dir_up * (math.sin(fwd_angle) * math.sin(v_angle))).normalized()
                        
            droop_vec = Vector((0, 0, -0.4))
            attach_pt = p_stem + dir_out * (0.02 * (1.0 - 0.8 * s))
            
            mid_pt = attach_pt + leaf_dir * (leaflet_len * 0.5) + droop_vec * (0.08 * leaflet_len)
            tip_pt = attach_pt + leaf_dir * leaflet_len + droop_vec * (0.28 * leaflet_len)
            
            leaf_normal = leaf_dir.cross(dir_fwd).normalized()
            if leaf_normal.length < 0.001:
                leaf_normal = up
            crease_vec = leaf_normal * (leaflet_width * side * 0.5)
            
            v0_c = bm.verts.new(attach_pt)
            v0_l = bm.verts.new(attach_pt + dir_fwd * (leaflet_width * 0.4) + crease_vec * 0.3)
            v0_r = bm.verts.new(attach_pt - dir_fwd * (leaflet_width * 0.4) - crease_vec * 0.3)
            
            v1_c = bm.verts.new(mid_pt)
            v1_l = bm.verts.new(mid_pt + dir_fwd * (leaflet_width * 0.5) + crease_vec)
            v1_r = bm.verts.new(mid_pt - dir_fwd * (leaflet_width * 0.5) - crease_vec)
            
            v2_c = bm.verts.new(tip_pt)
            
            bm.faces.new([v0_c, v1_c, v1_l, v0_l])
            bm.faces.new([v1_c, v2_c, v1_l])
            bm.faces.new([v0_c, v0_r, v1_r, v1_c])
            bm.faces.new([v1_c, v1_r, v2_c])

    bm.normal_update()
    return bm

def build_coconut_palm():
    clear_scene()
    random.seed(42)
    
    trunk_height = 9.5
    trunk_bm = create_trunk_mesh(total_height=trunk_height, num_rings=72, num_sides=18)
    trunk_mesh = bpy.data.meshes.new("Trunk_Mesh")
    trunk_bm.to_mesh(trunk_mesh)
    trunk_bm.free()
    trunk_obj = bpy.data.objects.new("Palm_Trunk", trunk_mesh)
    bpy.context.collection.objects.link(trunk_obj)
    
    p_top = get_trunk_point(1.0, trunk_height)
    p_prev = get_trunk_point(0.96, trunk_height)
    t_top = (p_top - p_prev).normalized()
    rot_top = Vector((0, 0, 1)).rotation_difference(t_top).to_matrix().to_4x4()
    
    sheath_bm = bmesh.new()
    num_boots = 12
    for b in range(num_boots):
        angle = (2 * math.pi * b / num_boots) + random.uniform(-0.1, 0.1)
        boot_height = 0.75 + random.uniform(-0.1, 0.15)
        boot_width = 0.22 + random.uniform(-0.02, 0.04)
        
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        rad = get_trunk_radius(0.98) * 0.96
        
        b_base = Vector((cos_a * rad, sin_a * rad, -0.25))
        flare_dir = Vector((cos_a, sin_a, 0.75)).normalized()
        b_tip = b_base + flare_dir * boot_height
        
        cross_v = flare_dir.cross(Vector((0,0,1))).normalized() * (boot_width * 0.5)
        
        v0 = sheath_bm.verts.new(p_top + rot_top @ (b_base - cross_v))
        v1 = sheath_bm.verts.new(p_top + rot_top @ (b_base + cross_v))
        v2 = sheath_bm.verts.new(p_top + rot_top @ (b_tip + cross_v * 0.2))
        v3 = sheath_bm.verts.new(p_top + rot_top @ (b_tip - cross_v * 0.2))
        
        sheath_bm.faces.new([v0, v1, v2, v3])
        
    sheath_bm.normal_update()
    sheath_mesh = bpy.data.meshes.new("Crown_Base_Mesh")
    sheath_bm.to_mesh(sheath_mesh)
    sheath_bm.free()
    sheath_obj = bpy.data.objects.new("Crown_Base", sheath_mesh)
    bpy.context.collection.objects.link(sheath_obj)

    coconuts_bm = bmesh.new()
    num_coconuts = 9
    for c in range(num_coconuts):
        c_angle = (2 * math.pi * c / num_coconuts) + random.uniform(-0.2, 0.2)
        c_dist = 0.24 + random.uniform(0.0, 0.08)
        c_z = -0.12 - random.uniform(0.0, 0.18)
        
        c_pos = p_top + rot_top @ Vector((math.cos(c_angle)*c_dist, math.sin(c_angle)*c_dist, c_z))
        
        nut_bm = create_coconut_bmesh(radius=0.15, length_scale=1.28)
        rot_nut = Euler((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(0, 6.28))).to_matrix().to_4x4()
        trans_nut = Matrix.Translation(c_pos)
        nut_bm.transform(trans_nut @ rot_nut)
        
        v_offset = len(coconuts_bm.verts)
        for v in nut_bm.verts:
            coconuts_bm.verts.new(v.co)
        coconuts_bm.verts.ensure_lookup_table()
        
        for face in nut_bm.faces:
            coconuts_bm.faces.new([coconuts_bm.verts[v.index + v_offset] for v in face.verts])
            
        nut_bm.free()

    coconuts_bm.normal_update()
    coconuts_mesh = bpy.data.meshes.new("Coconuts_Mesh")
    coconuts_bm.to_mesh(coconuts_mesh)
    coconuts_bm.free()
    coconuts_obj = bpy.data.objects.new("Coconuts", coconuts_mesh)
    bpy.context.collection.objects.link(coconuts_obj)

    frond_tiers = [
        (5, 35, 55, 3.9, 4.4, 1.15, 1.4, 0.6, 0.9),
        (7, 5, 25, 4.9, 5.5, 0.85, 1.15, 1.4, 1.8),
        (6, -45, -15, 4.5, 5.1, 0.45, 0.75, 2.2, 2.8),
    ]
    
    frond_objs = []
    frond_idx = 0
    
    for tier_id, (count, p_min, p_max, l_min, l_max, a_min, a_max, d_min, d_max) in enumerate(frond_tiers):
        angle_step = 2 * math.pi / count
        angle_offset = (tier_id * 0.45) + random.uniform(0, 0.3)
        
        for f in range(count):
            azimuth = angle_offset + f * angle_step + random.uniform(-0.12, 0.12)
            pitch = math.radians(random.uniform(p_min, p_max))
            roll = math.radians(random.uniform(-8, 8))
            
            f_length = random.uniform(l_min, l_max)
            f_arch = random.uniform(a_min, a_max)
            f_droop = random.uniform(d_min, d_max)
            
            f_bm = create_frond_mesh(
                length=f_length,
                arch_height=f_arch,
                droop_end=f_droop,
                num_leaflet_pairs=52,
                max_leaflet_length=0.74,
                frond_seed=frond_idx * 29 + 13
            )
            
            f_mesh = bpy.data.meshes.new(f"Frond_Mesh_{frond_idx}")
            f_bm.to_mesh(f_mesh)
            f_bm.free()
            
            f_obj = bpy.data.objects.new(f"Palm_Frond_{frond_idx}", f_mesh)
            bpy.context.collection.objects.link(f_obj)
            
            f_obj.location = p_top
            
            rot_pitch = Euler((pitch, 0, 0), 'XYZ').to_matrix()
            rot_azimuth = Euler((0, 0, azimuth), 'XYZ').to_matrix()
            rot_roll = Euler((0, roll, 0), 'XYZ').to_matrix()
            
            combined_rot = rot_top.to_3x3() @ rot_azimuth @ rot_pitch @ rot_roll
            f_obj.rotation_euler = combined_rot.to_euler()
            
            frond_objs.append(f_obj)
            frond_idx += 1

    all_objects = [trunk_obj, sheath_obj, coconuts_obj] + frond_objs
    
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objects:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = trunk_obj
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Coconut_Palm_Tree"
    
    bpy.ops.object.shade_smooth()

build_coconut_palm()