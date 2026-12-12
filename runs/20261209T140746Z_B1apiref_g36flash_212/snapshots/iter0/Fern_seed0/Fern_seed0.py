import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

random.seed(42)

bm = bmesh.new()

def generate_root_crown(bm):
    segments = 16
    rings = 10
    radius = 0.10
    height = 0.12
    
    crown_verts = []
    for r in range(rings + 1):
        v_factor = r / rings
        z = height * (1.0 - v_factor)
        r_curr = radius * math.sin(v_factor * math.pi * 0.5)
        
        ring_v = []
        for s in range(segments):
            angle = 2 * math.pi * s / segments
            bump = 1.0 + 0.07 * math.sin(s * 4) * math.cos(r * 2.5)
            x = r_curr * bump * math.cos(angle)
            y = r_curr * bump * math.sin(angle)
            
            v = bm.verts.new(Vector((x, y, z)))
            ring_v.append(v)
        crown_verts.append(ring_v)
        
    for r in range(rings):
        r1 = crown_verts[r]
        r2 = crown_verts[r+1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

def create_pinna_leaflet(bm, pos, side_dir, T, N, B, side_sign, pinna_len, max_pinna_ref):
    W_dir = side_dir.cross(N).normalized()
    
    num_lobes = int(7 + 5 * (pinna_len / max_pinna_ref))
    num_lobes = max(num_lobes, 5)
    
    prev_c = None
    prev_fwd = None
    prev_back = None
    
    max_w = pinna_len * 0.22
    
    for k in range(num_lobes + 1):
        s = k / num_lobes
        
        droop = -0.05 * pinna_len * (s ** 1.7)
        p_center = pos + side_dir * (pinna_len * s) + N * droop
        
        if s < 0.1:
            w_env = max_w * (s / 0.1) * 0.5
        else:
            w_env = max_w * (math.sin(math.pi * ((s - 0.1) / 0.9)) ** 0.65) * (1.0 - 0.22 * s)
            
        if k == num_lobes:
            w_env = 0.001
            
        scallop = 1.0 + 0.3 * math.sin(k * math.pi * 0.85)
        w = w_env * scallop
        
        cup_up = N * (w * 0.22)
        
        p_fwd = p_center + W_dir * (w * 0.52) + cup_up
        p_back = p_center - W_dir * (w * 0.48) + cup_up
        
        c_v = bm.verts.new(p_center)
        fwd_v = bm.verts.new(p_fwd)
        back_v = bm.verts.new(p_back)
        
        if prev_c is not None:
            bm.faces.new([prev_c, prev_fwd, fwd_v, c_v])
            bm.faces.new([prev_c, c_v, back_v, prev_back])
            
        prev_c = c_v
        prev_fwd = fwd_v
        prev_back = back_v

def generate_frond(bm, base_pos, azimuth, inclination, frond_len, max_pinna_len, num_pinnae, curvature, sway_amt):
    rot_z = Matrix.Rotation(azimuth, 4, 'Z')
    
    num_stem_seg = 36
    rachis_pts = []
    frames = []
    
    for i in range(num_stem_seg + 1):
        u = i / num_stem_seg
        
        y_loc = frond_len * (u * math.sin(inclination) + curvature * u**2)
        z_loc = frond_len * (u * math.cos(inclination) - curvature * 1.15 * u**2.1)
        x_loc = sway_amt * math.sin(u * math.pi * 1.4) * frond_len * 0.08
        
        pos_loc = Vector((x_loc, y_loc, z_loc))
        pos_world = base_pos + rot_z @ pos_loc
        rachis_pts.append(pos_world)
        
    for i in range(num_stem_seg + 1):
        if i < num_stem_seg:
            T = (rachis_pts[i+1] - rachis_pts[i]).normalized()
        else:
            T = (rachis_pts[i] - rachis_pts[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(T.dot(up)) > 0.94:
            up = Vector((0, 1, 0))
            
        B = T.cross(up).normalized()
        N = B.cross(T).normalized()
        
        frames.append((T, N, B))
        
    stem_verts_rings = []
    r_base = 0.0085 * (frond_len / 1.0)
    sides = 6
    
    for i in range(num_stem_seg + 1):
        u = i / num_stem_seg
        r = r_base * ((1.0 - 0.85 * u) ** 1.15)
        r = max(r, 0.001)
        
        pt = rachis_pts[i]
        T, N, B = frames[i]
        
        ring = []
        for s in range(sides):
            angle = 2 * math.pi * s / sides
            offset = (B * math.cos(angle) + N * math.sin(angle)) * r
            v = bm.verts.new(pt + offset)
            ring.append(v)
        stem_verts_rings.append(ring)
        
    for i in range(num_stem_seg):
        r1 = stem_verts_rings[i]
        r2 = stem_verts_rings[i+1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    bm.faces.new(stem_verts_rings[-1][::-1])
    
    u_start = 0.14
    
    for p in range(num_pinnae):
        t_p = p / max(num_pinnae - 1, 1)
        u = u_start + (1.0 - u_start) * t_p
        
        idx_float = u * num_stem_seg
        idx0 = int(idx_float)
        idx1 = min(idx0 + 1, num_stem_seg)
        blend = idx_float - idx0
        
        pos = rachis_pts[idx0].lerp(rachis_pts[idx1], blend)
        T0, N0, B0 = frames[idx0]
        T1, N1, B1 = frames[idx1]
        
        T = T0.lerp(T1, blend).normalized()
        N = N0.lerp(N1, blend).normalized()
        B = B0.lerp(B1, blend).normalized()
        
        len_factor = math.sin(math.pi * t_p) ** 0.62
        pinna_len = max_pinna_len * len_factor * (1.0 - 0.18 * t_p)
        if pinna_len < 0.006:
            continue
            
        fwd_angle = math.radians(57 + random.uniform(-3, 3))
        v_tilt = math.radians(13 + random.uniform(-3, 3))
        
        dir_right = (B * math.cos(fwd_angle) + T * math.sin(fwd_angle) + N * math.sin(v_tilt)).normalized()
        dir_left = (-B * math.cos(fwd_angle) + T * math.sin(fwd_angle) + N * math.sin(v_tilt)).normalized()
        
        create_pinna_leaflet(bm, pos, dir_right, T, N, B, 1.0, pinna_len, max_pinna_len)
        create_pinna_leaflet(bm, pos, dir_left, T, N, B, -1.0, pinna_len, max_pinna_len)

def generate_fiddlehead(bm, base_pos, azimuth, inclination, height):
    rot_z = Matrix.Rotation(azimuth, 4, 'Z')
    
    num_stem_pts = 14
    pts = []
    
    for i in range(num_stem_pts):
        u = i / (num_stem_pts - 1)
        z_loc = height * 0.62 * u
        y_loc = height * 0.12 * (u ** 1.4) * math.sin(inclination)
        pts.append(base_pos + rot_z @ Vector((0, y_loc, z_loc)))
        
    num_spiral_pts = 24
    r_start = height * 0.13
    
    for i in range(1, num_spiral_pts):
        t = i / (num_spiral_pts - 1)
        angle = t * 3.4 * math.pi
        r = r_start * math.exp(-0.75 * t)
        
        y_sp = -r * math.sin(angle)
        z_sp = -r * math.cos(angle)
        
        pt_loc = rot_z @ Vector((0, y_sp + height * 0.08, z_sp + height * 0.08))
        pts.append(pts[num_stem_pts - 1] + pt_loc - rot_z @ Vector((0, height * 0.08, height * 0.08)))
        
    r_base = 0.0075
    sides = 6
    rings = []
    total_pts = len(pts)
    
    for i in range(total_pts):
        u = i / (total_pts - 1)
        r = max(r_base * (1.0 - 0.65 * u), 0.002)
        pt = pts[i]
        
        if i < total_pts - 1:
            T = (pts[i+1] - pts[i]).normalized()
        else:
            T = (pts[i] - pts[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(T.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        B = T.cross(up).normalized()
        N = B.cross(T).normalized()
        
        ring = []
        for s in range(sides):
            ang = 2 * math.pi * s / sides
            off = (B * math.cos(ang) + N * math.sin(ang)) * r
            v = bm.verts.new(pt + off)
            ring.append(v)
        rings.append(ring)
        
    for i in range(total_pts - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    bm.faces.new(rings[-1][::-1])

generate_root_crown(bm)

tiers = [
    {
        'count': 9,
        'inclination_range': (math.radians(68), math.radians(76)),
        'len_range': (1.15, 1.30),
        'max_pinna_range': (0.19, 0.22),
        'num_pinnae': 30,
        'curvature_range': (0.42, 0.48),
        'base_z': 0.04,
        'r_offset': 0.04
    },
    {
        'count': 8,
        'inclination_range': (math.radians(48), math.radians(56)),
        'len_range': (1.05, 1.20),
        'max_pinna_range': (0.17, 0.20),
        'num_pinnae': 27,
        'curvature_range': (0.34, 0.40),
        'base_z': 0.06,
        'r_offset': 0.03
    },
    {
        'count': 7,
        'inclination_range': (math.radians(30), math.radians(38)),
        'len_range': (0.85, 1.00),
        'max_pinna_range': (0.14, 0.17),
        'num_pinnae': 24,
        'curvature_range': (0.24, 0.30),
        'base_z': 0.08,
        'r_offset': 0.02
    },
    {
        'count': 5,
        'inclination_range': (math.radians(16), math.radians(24)),
        'len_range': (0.60, 0.75),
        'max_pinna_range': (0.10, 0.13),
        'num_pinnae': 18,
        'curvature_range': (0.16, 0.22),
        'base_z': 0.09,
        'r_offset': 0.01
    }
]

for tier_idx, t in enumerate(tiers):
    count = t['count']
    angle_step = (2 * math.pi) / count
    phase_shift = tier_idx * 0.4
    
    for i in range(count):
        azimuth = i * angle_step + phase_shift + random.uniform(-0.1, 0.1)
        inclination = random.uniform(*t['inclination_range'])
        frond_len = random.uniform(*t['len_range'])
        max_pinna_len = random.uniform(*t['max_pinna_range'])
        curvature = random.uniform(*t['curvature_range'])
        sway = random.uniform(-0.4, 0.4)
        
        r_off = t['r_offset']
        base_pos = Vector((r_off * math.cos(azimuth), r_off * math.sin(azimuth), t['base_z']))
        
        generate_frond(bm, base_pos, azimuth, inclination, frond_len, max_pinna_len, t['num_pinnae'], curvature, sway)

num_fiddleheads = 4
for i in range(num_fiddleheads):
    azimuth = i * (2 * math.pi / num_fiddleheads) + random.uniform(-0.2, 0.2)
    inclination = math.radians(random.uniform(8, 16))
    height = random.uniform(0.30, 0.42)
    base_pos = Vector((0.015 * math.cos(azimuth), 0.015 * math.sin(azimuth), 0.10))
    generate_fiddlehead(bm, base_pos, azimuth, inclination, height)

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh = bpy.data.meshes.new("Fern_Mesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Fern_Plant", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bpy.ops.object.shade_smooth()
