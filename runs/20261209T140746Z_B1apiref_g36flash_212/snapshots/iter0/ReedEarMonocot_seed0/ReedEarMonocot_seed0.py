import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def get_stem_pos(t):
    # t ranges from 0.0 (stem base) to 1.0 (top tip of seed head)
    # Height Z ranges from -1.4 to +1.4
    z = -1.4 + t * 2.8
    # Gentle organic arching posture
    x = 0.22 * math.sin(t * math.pi * 0.85) + 0.04 * math.sin(t * math.pi * 2.0)
    y = 0.12 * (1.0 - math.cos(t * math.pi * 0.75))
    return Vector((x, y, z))

def get_stem_tangent(t, delta=0.001):
    p1 = get_stem_pos(max(0.0, t - delta))
    p2 = get_stem_pos(min(1.0, t + delta))
    return (p2 - p1).normalized()

def build_stem(bm, num_segments=70, num_sides=12):
    verts_rings = []
    for i in range(num_segments + 1):
        t = i / num_segments
        pos = get_stem_pos(t)
        tangent = get_stem_tangent(t)
        
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.98:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        # Stem radius tapers towards top
        radius = 0.022 * (1.0 - 0.45 * t)
        
        ring_verts = []
        for s in range(num_sides):
            angle = s * 2.0 * math.pi / num_sides
            offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * radius
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
        verts_rings.append(ring_verts)
        
    for i in range(num_segments):
        r1 = verts_rings[i]
        r2 = verts_rings[i + 1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    bm.faces.new(list(reversed(verts_rings[0])))
    bm.faces.new(verts_rings[-1])

def build_leaf_sheaths(bm):
    sheath_configs = [
        (0.06, 0.45, -0.4),
        (0.16, 0.55, 0.5),
        (0.26, 0.65, -0.3),
    ]
    for t0, l_leaf, side_angle in sheath_configs:
        num_seg = 12
        width_base = 0.032
        
        leaf_verts = []
        for i in range(num_seg + 1):
            lt = i / num_seg
            t_curr = t0 + lt * 0.14
            pos_stem = get_stem_pos(t_curr)
            tangent = get_stem_tangent(t_curr)
            
            up = Vector((0, 0, 1))
            if abs(tangent.dot(up)) > 0.98:
                up = Vector((1, 0, 0))
            normal = tangent.cross(up).normalized()
            binormal = tangent.cross(normal).normalized()
            
            leaf_dir = (math.cos(side_angle) * normal + math.sin(side_angle) * binormal).normalized()
            outward_offset = (0.005 + 0.038 * (lt ** 1.6)) * leaf_dir
            pos = pos_stem + outward_offset + Vector((0, 0, lt * l_leaf * 0.4))
            
            w = width_base * (1.0 - (lt ** 0.85))
            side_dir = leaf_dir.cross(tangent).normalized()
            
            v_left = bm.verts.new(pos - side_dir * (w * 0.5))
            v_right = bm.verts.new(pos + side_dir * (w * 0.5))
            leaf_verts.append((v_left, v_right))
            
        for i in range(num_seg):
            v_l1, v_r1 = leaf_verts[i]
            v_l2, v_r2 = leaf_verts[i + 1]
            bm.faces.new([v_l1, v_r1, v_r2, v_l2])

def create_floret_verts_and_faces(scale_len, scale_width, awn_len):
    verts = []
    faces = []
    
    # 1. Main Lemma scale body
    nu, nv = 5, 6
    grid_indices = []
    for iv in range(nv):
        row = []
        v_frac = iv / (nv - 1)
        z = v_frac * scale_len
        w_factor = math.sin(v_frac * math.pi) ** 0.5 if iv > 0 else 0.1
        y_bulge = 0.016 * math.sin(v_frac * math.pi)
        
        for iu in range(nu):
            u_frac = -1.0 + 2.0 * iu / (nu - 1)
            x = u_frac * (scale_width * 0.5) * (0.3 + 0.7 * w_factor)
            y = y_bulge * (1.0 - 0.6 * (u_frac ** 2))
            if iu == 2:
                y += 0.0035 * math.sin(v_frac * math.pi)
                
            idx = len(verts)
            verts.append(Vector((x, y, z)))
            row.append(idx)
        grid_indices.append(row)
        
    for iv in range(nv - 1):
        for iu in range(nu - 1):
            v0 = grid_indices[iv][iu]
            v1 = grid_indices[iv][iu + 1]
            v2 = grid_indices[iv + 1][iu + 1]
            v3 = grid_indices[iv + 1][iu]
            faces.append([v0, v1, v2, v3])
            
    tip_pos = verts[grid_indices[nv - 1][2]]
    
    # 2. Fine Awn needle bristle
    awn_segments = 4
    awn_radius_base = 0.0016
    prev_ring = []
    
    for a in range(3):
        ang = a * 2.0 * math.pi / 3.0
        ox = math.cos(ang) * awn_radius_base
        oy = math.sin(ang) * awn_radius_base
        idx = len(verts)
        verts.append(tip_pos + Vector((ox, oy, 0.0)))
        prev_ring.append(idx)
        
    for seg in range(1, awn_segments + 1):
        af = seg / awn_segments
        z_awn = tip_pos.z + af * awn_len
        y_awn = tip_pos.y + 0.014 * (af ** 1.4)
        x_awn = tip_pos.x + 0.003 * math.sin(af * math.pi)
        
        r_awn = awn_radius_base * (1.0 - 0.85 * af)
        curr_ring = []
        for a in range(3):
            ang = a * 2.0 * math.pi / 3.0
            ox = math.cos(ang) * r_awn
            oy = math.sin(ang) * r_awn
            idx = len(verts)
            verts.append(Vector((x_awn + ox, y_awn + oy, z_awn)))
            curr_ring.append(idx)
            
        for a in range(3):
            a_next = (a + 1) % 3
            faces.append([prev_ring[a], prev_ring[a_next], curr_ring[a_next], curr_ring[a]])
        prev_ring = curr_ring
        
    idx_top = len(verts)
    verts.append(Vector((tip_pos.x + 0.003, tip_pos.y + 0.014, tip_pos.z + awn_len)))
    for a in range(3):
        a_next = (a + 1) % 3
        faces.append([prev_ring[a], prev_ring[a_next], idx_top])
        
    # 3. Outer Glume scales (2 side scales wrapping base)
    for side in [-1, 1]:
        g_nu, g_nv = 3, 4
        g_len = scale_len * 0.45
        g_width = scale_width * 0.42
        g_grid = []
        for iv in range(g_nv):
            row = []
            vf = iv / (g_nv - 1)
            gz = vf * g_len
            w_fac = math.sin(vf * math.pi) ** 0.5 if iv > 0 else 0.1
            gy_bulge = 0.008 * math.sin(vf * math.pi)
            for iu in range(g_nu):
                uf = -1.0 + 2.0 * iu / (g_nu - 1)
                gx = uf * (g_width * 0.5) * (0.3 + 0.7 * w_fac) + side * 0.007
                gy = gy_bulge * (1.0 - 0.5 * (uf ** 2)) - 0.003
                
                rot_ang = side * 0.35
                rx = gx * math.cos(rot_ang) - gy * math.sin(rot_ang)
                ry = gx * math.sin(rot_ang) + gy * math.cos(rot_ang)
                idx = len(verts)
                verts.append(Vector((rx, ry, gz)))
                row.append(idx)
            g_grid.append(row)
            
        for iv in range(g_nv - 1):
            for iu in range(g_nu - 1):
                faces.append([g_grid[iv][iu], g_grid[iv][iu + 1], g_grid[iv + 1][iu + 1], g_grid[iv + 1][iu]])
                
    return verts, faces

def add_floret_to_bmesh(bm, pos, T, R, scale_len, scale_width, awn_len, tilt_angle, rand_seed):
    random.seed(rand_seed)
    
    S = T.cross(R).normalized()
    R_norm = S.cross(T).normalized()
    
    m_base = Matrix((
        (S.x, R_norm.x, T.x),
        (S.y, R_norm.y, T.y),
        (S.z, R_norm.z, T.z)
    ))
    
    rand_pitch = (random.random() - 0.5) * 0.12
    rand_roll = (random.random() - 0.5) * 0.10
    rand_yaw = (random.random() - 0.5) * 0.18
    
    m_tilt = Euler((tilt_angle + rand_pitch, rand_roll, rand_yaw), 'XYZ').to_matrix()
    m_rot = m_base @ m_tilt
    
    f_verts, f_faces = create_floret_verts_and_faces(scale_len, scale_width, awn_len)
    
    bm_verts = []
    for v in f_verts:
        v_world = pos + (m_rot @ v)
        bm_verts.append(bm.verts.new(v_world))
        
    for f in f_faces:
        try:
            bm.faces.new([bm_verts[idx] for idx in f])
        except ValueError:
            pass

def build_reed_ear_spike(bm):
    t_start = 0.33
    t_end = 0.95
    num_florets = 270
    golden_angle = 2.399963229
    
    for n in range(num_florets):
        f_frac = n / (num_florets - 1)
        t_stem = t_start + f_frac * (t_end - t_start)
        
        pos = get_stem_pos(t_stem)
        T = get_stem_tangent(t_stem)
        r_stem = 0.022 * (1.0 - 0.45 * t_stem)
        
        azimuth = n * golden_angle
        
        up = Vector((0, 0, 1))
        if abs(T.dot(up)) > 0.98:
            up = Vector((1, 0, 0))
        ref_x = T.cross(up).normalized()
        ref_y = T.cross(ref_x).normalized()
        
        R = (math.cos(azimuth) * ref_x + math.sin(azimuth) * ref_y).normalized()
        attach_pos = pos + R * (r_stem * 0.75)
        
        envelope = math.sin(f_frac * math.pi) ** 0.55
        
        scale_len = 0.125 * (0.35 + 0.65 * envelope)
        scale_width = 0.046 * (0.35 + 0.65 * envelope)
        awn_len = 0.115 * (0.25 + 0.75 * envelope)
        
        tilt_angle = math.radians(12.0 + 28.0 * math.sin(f_frac * math.pi))
        
        add_floret_to_bmesh(
            bm=bm,
            pos=attach_pos,
            T=T,
            R=R,
            scale_len=scale_len,
            scale_width=scale_width,
            awn_len=awn_len,
            tilt_angle=tilt_angle,
            rand_seed=n * 19 + 7
        )

def main():
    clear_scene()
    
    bm = bmesh.new()
    
    build_stem(bm)
    build_leaf_sheaths(bm)
    build_reed_ear_spike(bm)
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("ReedEarMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new("ReedEar", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

main()
