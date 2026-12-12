import bpy
import bmesh
import math
import random
from mathutils import Vector

def setup_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_circle_verts(center, normal, radius, num_verts):
    normal = normal.normalized()
    if abs(normal.z) < 0.99:
        u = normal.cross(Vector((0, 0, 1))).normalized()
    else:
        u = normal.cross(Vector((1, 0, 0))).normalized()
    v = normal.cross(u).normalized()
    
    verts = []
    for i in range(num_verts):
        angle = 2.0 * math.pi * i / num_verts
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        p = center + (u * cos_a + v * sin_a) * radius
        verts.append(p)
    return verts

def add_stem(bm, spine_pts, radii, num_sides=10):
    rings = []
    num_pts = len(spine_pts)
    for i in range(num_pts):
        pt = spine_pts[i]
        r = radii[i]
        if i == 0:
            tangent = (spine_pts[1] - spine_pts[0]).normalized()
        elif i == num_pts - 1:
            tangent = (spine_pts[-1] - spine_pts[-2]).normalized()
        else:
            tangent = (spine_pts[i+1] - spine_pts[i-1]).normalized()
            
        c_verts = create_circle_verts(pt, tangent, r, num_sides)
        bm_ring = [bm.verts.new(p) for p in c_verts]
        rings.append(bm_ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    bm.faces.new(rings[0])

def add_leaf(bm, origin, leaf_angle, leaf_len, max_width, rng):
    num_s = 16
    num_u = 5
    
    grid = []
    for i in range(num_s + 1):
        s = i / float(num_s)
        
        w = max_width * (math.sin(s * math.pi**0.8)) * (1.0 - s * 0.85)
        if s == 0:
            w = max_width * 0.4
            
        r_dist = leaf_len * (0.85 * s - 0.25 * s**2)
        z_off = leaf_len * (0.45 * s - 0.8 * s**2.2)
        
        twist = 0.2 * s
        cur_angle = leaf_angle + twist
        cur_cos = math.cos(cur_angle)
        cur_sin = math.sin(cur_angle)
        
        pos = origin + Vector((cur_cos * r_dist, cur_sin * r_dist, z_off))
        
        if i == 0:
            ds = 0.01
            r_next = leaf_len * (0.85 * (s+ds) - 0.25 * (s+ds)**2)
            z_next = leaf_len * (0.45 * (s+ds) - 0.8 * (s+ds)**2.2)
            pos_next = origin + Vector((cur_cos * r_next, cur_sin * r_next, z_next))
            tangent = (pos_next - pos).normalized()
        else:
            prev_pos = grid[i-1][num_u // 2].co
            tangent = (pos - prev_pos).normalized()
            
        up = Vector((0, 0, 1))
        side = tangent.cross(up).normalized()
        if side.length < 0.001:
            side = Vector((1, 0, 0))
        norm = side.cross(tangent).normalized()
        
        row = []
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]
        for u in u_vals:
            v_offset = -0.25 * w * (1.0 - u**2)
            pt = pos + side * (u * w * 0.5) + norm * v_offset
            row.append(bm.verts.new(pt))
        grid.append(row)
        
    for i in range(num_s):
        for j in range(num_u - 1):
            v0 = grid[i][j]
            v1 = grid[i][j+1]
            v2 = grid[i+1][j+1]
            v3 = grid[i+1][j]
            bm.faces.new([v0, v3, v2, v1])

def add_awn(bm, start_pos, direction, length):
    num_seg = 6
    radii = [0.0006 * (1.0 - (i / num_seg)**0.7) + 0.0001 for i in range(num_seg + 1)]
    
    pts = []
    cur_pos = Vector(start_pos)
    cur_dir = Vector(direction)
    
    step_len = length / num_seg
    for i in range(num_seg + 1):
        pts.append(Vector(cur_pos))
        cur_dir = (cur_dir + Vector((0, 0, 0.015))).normalized()
        cur_pos += cur_dir * step_len
        
    rings = []
    num_sides = 4
    for i in range(len(pts)):
        p = pts[i]
        r = radii[i]
        if i < len(pts) - 1:
            d = (pts[i+1] - pts[i]).normalized()
        else:
            d = (pts[i] - pts[i-1]).normalized()
            
        c_verts = create_circle_verts(p, d, r, num_sides)
        bm_ring = [bm.verts.new(v) for v in c_verts]
        rings.append(bm_ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(num_sides):
            jn = (j + 1) % num_sides
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            
    bm.faces.new(rings[-1])

def add_floret(bm, center, dir_out, dir_up, scale_w, scale_h, awn_len, rng):
    dir_out = dir_out.normalized()
    dir_up = dir_up.normalized()
    dir_side = dir_out.cross(dir_up).normalized()
    
    num_rings = 5
    num_seg = 6
    floret_grid = []
    
    for r in range(num_rings):
        tr = r / float(num_rings - 1)
        z_loc = (tr - 0.1) * scale_h
        rad = scale_w * math.sin(tr * math.pi)
        
        ring_verts = []
        for s in range(num_seg):
            ang = 2.0 * math.pi * s / num_seg
            c_val = math.cos(ang)
            s_val = math.sin(ang)
            
            offset = dir_side * (c_val * rad * 0.7) + dir_out * (s_val * rad)
            if s_val < 0:
                offset *= 0.8
                
            p = center + dir_up * z_loc + offset
            ring_verts.append(bm.verts.new(p))
        floret_grid.append(ring_verts)
        
    for r in range(num_rings - 1):
        for s in range(num_seg):
            s_next = (s + 1) % num_seg
            v0 = floret_grid[r][s]
            v1 = floret_grid[r][s_next]
            v2 = floret_grid[r+1][s_next]
            v3 = floret_grid[r+1][s]
            bm.faces.new([v0, v1, v2, v3])
            
    bm.faces.new(floret_grid[0])
    
    tip_center = center + dir_up * (scale_h * 0.9)
    awn_dir = (dir_up * 0.85 + dir_out * 0.25 + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 0.05))).normalized()
    add_awn(bm, tip_center, awn_dir, awn_len)

def add_wheat_ear(bm, start_pos, stem_tangent, length, rng):
    num_spikelets = 22
    up_dir = stem_tangent.normalized()
    if abs(up_dir.z) < 0.99:
        side_dir = up_dir.cross(Vector((0, 0, 1))).normalized()
    else:
        side_dir = up_dir.cross(Vector((1, 0, 0))).normalized()
    front_dir = side_dir.cross(up_dir).normalized()
    
    rachis_pts = []
    for i in range(num_spikelets + 1):
        t = i / float(num_spikelets)
        zig = 0.0018 * (1.0 if i % 2 == 0 else -1.0)
        p = start_pos + up_dir * (t * length) + side_dir * zig
        rachis_pts.append(p)
        
    add_stem(bm, rachis_pts, [0.0018 * (1.0 - 0.4 * (i/num_spikelets)) for i in range(num_spikelets + 1)], num_sides=6)
    
    for i in range(num_spikelets):
        t = i / float(num_spikelets)
        pos = rachis_pts[i]
        side_sign = 1.0 if i % 2 == 0 else -1.0
        
        sp_out = (side_dir * side_sign + front_dir * rng.uniform(-0.15, 0.15)).normalized()
        sp_up = (up_dir * 0.7 + sp_out * 0.3).normalized()
        
        size_fac = math.sin((t * 0.85 + 0.1) * math.pi)
        scale_w = 0.0035 * (0.7 + 0.4 * size_fac)
        scale_h = 0.012 * (0.7 + 0.4 * size_fac)
        awn_len = 0.07 + 0.03 * size_fac
        
        f1_out = (sp_out + side_dir * (0.2 * side_sign)).normalized()
        add_floret(bm, pos, f1_out, sp_up, scale_w, scale_h, awn_len, rng)
        
        f2_out = (sp_out - side_dir * (0.2 * side_sign)).normalized()
        add_floret(bm, pos, f2_out, sp_up, scale_w, scale_h, awn_len, rng)
        
        f3_out = sp_out
        f3_up = (up_dir * 0.85 + sp_out * 0.15).normalized()
        add_floret(bm, pos + up_dir * 0.002, f3_out, f3_up, scale_w * 0.8, scale_h * 0.9, awn_len * 0.9, rng)

def generate_stalk_assembly(bm, tilt_x, tilt_y, h_scale, rot_z, rng):
    height = 1.10 * h_scale
    num_pts = 45
    
    spine_pts = []
    cos_r = math.cos(rot_z)
    sin_r = math.sin(rot_z)
    
    for i in range(num_pts):
        t = i / float(num_pts - 1)
        lx = tilt_x * (t**1.2) + 0.02 * math.sin(t * math.pi * 1.1) + 0.04 * (t**3)
        ly = tilt_y * (t**1.2) + 0.015 * math.cos(t * math.pi)
        lz = height * (t - 0.03 * (t**2))
        
        x = lx * cos_r - ly * sin_r
        y = lx * sin_r + ly * cos_r
        z = lz
        spine_pts.append(Vector((x, y, z)))
        
    t_vals = [i / float(num_pts - 1) for i in range(num_pts)]
    node_ts = [0.12, 0.28, 0.48, 0.70]
    
    radii = []
    for t in t_vals:
        base_r = 0.0065 * (1.0 - 0.5 * t)
        swell = 0.0
        for nt in node_ts:
            d = (t - nt) / 0.015
            swell += 0.35 * math.exp(-d * d)
        radii.append(base_r * (1.0 + swell))
        
    add_stem(bm, spine_pts, radii, num_sides=10)
    
    for idx_n, nt in enumerate(node_ts):
        idx = int(nt * (num_pts - 1))
        origin = spine_pts[idx]
        leaf_angle = rot_z + idx_n * 2.2 + rng.uniform(-0.2, 0.2)
        leaf_len = (0.36 - idx_n * 0.04) * h_scale
        max_width = 0.013 * (1.0 - idx_n * 0.1)
        add_leaf(bm, origin, leaf_angle, leaf_len, max_width, rng)
        
    top_pos = spine_pts[-1]
    top_tangent = (spine_pts[-1] - spine_pts[-3]).normalized()
    ear_len = 0.14 * h_scale
    add_wheat_ear(bm, top_pos, top_tangent, ear_len, rng)

def main():
    setup_scene()
    
    mesh = bpy.data.meshes.new("WheatPlantMesh")
    obj = bpy.data.objects.new("WheatPlant", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bm = bmesh.new()
    rng = random.Random(101)
    
    stalk_configs = [
        (0.00, 0.00, 1.15, 0.00),
        (0.08, 0.04, 1.05, 1.25),
        (-0.06, 0.07, 0.98, 2.50),
        (-0.05, -0.06, 1.08, 4.15),
        (0.07, -0.05, 0.92, 5.30),
    ]
    
    for tilt_x, tilt_y, h_scale, rot_z in stalk_configs:
        generate_stalk_assembly(bm, tilt_x, tilt_y, h_scale, rot_z, rng)
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    for f in mesh.polygons:
        f.use_smooth = True
        
    mesh.update()
    obj.location = (0, 0, 0)

main()
