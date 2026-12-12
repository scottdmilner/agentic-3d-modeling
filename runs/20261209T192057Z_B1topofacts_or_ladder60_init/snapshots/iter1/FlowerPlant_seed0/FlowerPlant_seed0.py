import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects and materials in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

random.seed(42)

def create_material(name, color, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_leaf = create_material("Leaf_Mat", (0.06, 0.24, 0.05, 1.0), roughness=0.35)
mat_stem = create_material("Stem_Mat", (0.09, 0.30, 0.06, 1.0), roughness=0.4)
mat_petal = create_material("Petal_Mat", (0.96, 0.96, 0.93, 1.0), roughness=0.25)
mat_center = create_material("Center_Mat", (0.96, 0.72, 0.04, 1.0), roughness=0.45)
mat_calyx = create_material("Calyx_Mat", (0.12, 0.38, 0.08, 1.0), roughness=0.4)

mat_leaf_idx = 0
mat_stem_idx = 1
mat_petal_idx = 2
mat_center_idx = 3
mat_calyx_idx = 4

def get_transform_matrix(pos, forward, up=Vector((0, 0, 1))):
    fwd = forward.normalized()
    if abs(fwd.dot(up)) > 0.98:
        up = Vector((1, 0, 0)) if abs(fwd.x) < 0.8 else Vector((0, 1, 0))
    right = fwd.cross(up).normalized()
    true_up = right.cross(fwd).normalized()
    
    return Matrix((
        (right.x,   fwd.x,   true_up.x,   pos.x),
        (right.y,   fwd.y,   true_up.y,   pos.y),
        (right.z,   fwd.z,   true_up.z,   pos.z),
        (0.0,       0.0,     0.0,         1.0)
    ))

def bezier_cubic(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u**3)*p0 + 3*(u**2)*t*p1 + 3*u*(t**2)*p2 + (t**3)*p3

def bezier_cubic_tangent(p0, p1, p2, p3, t):
    u = 1.0 - t
    tan = 3*(u**2)*(p1 - p0) + 6*u*t*(p2 - p1) + 3*(t**2)*(p3 - p2)
    return tan.normalized() if tan.length > 1e-6 else Vector((0, 0, 1))

def cap_ring_quads(bm, ring, reverse=False, mat_idx=0):
    r = list(reversed(ring)) if reverse else list(ring)
    n = len(r)
    if n == 4:
        f = bm.faces.new(r)
        f.material_index = mat_idx
        f.smooth = True
    elif n == 6:
        f1 = bm.faces.new([r[0], r[1], r[2], r[5]])
        f2 = bm.faces.new([r[5], r[2], r[3], r[4]])
        for f in (f1, f2):
            f.material_index = mat_idx
            f.smooth = True
    elif n == 8:
        f1 = bm.faces.new([r[0], r[1], r[2], r[7]])
        f2 = bm.faces.new([r[7], r[2], r[5], r[6]])
        f3 = bm.faces.new([r[2], r[3], r[4], r[5]])
        for f in (f1, f2, f3):
            f.material_index = mat_idx
            f.smooth = True
    elif n % 2 == 0:
        half = n // 2
        for i in range(half - 1):
            i_next = i + 1
            j = n - 1 - i
            j_next = n - 1 - i_next
            f = bm.faces.new([r[i], r[i_next], r[j_next], r[j]])
            f.material_index = mat_idx
            f.smooth = True

def generate_tube_in_bm(bm, points, radii, mat_idx, circle_cuts=6):
    if len(points) < 2:
        return
    
    # Ensure even circle_cuts for clean quad capping
    if circle_cuts % 2 != 0:
        circle_cuts += 1
    
    tangents = []
    for i in range(len(points)):
        if i == 0:
            t = points[1] - points[0]
        elif i == len(points) - 1:
            t = points[-1] - points[-2]
        else:
            t = points[i+1] - points[i-1]
        tangents.append(t.normalized())
        
    normals = []
    bitangents = []
    
    t0 = tangents[0]
    up = Vector((0, 0, 1)) if abs(t0.z) < 0.98 else Vector((1, 0, 0))
    n0 = t0.cross(up).normalized()
    b0 = t0.cross(n0).normalized()
    normals.append(n0)
    bitangents.append(b0)
    
    for i in range(1, len(points)):
        prev_t = tangents[i-1]
        curr_t = tangents[i]
        q = prev_t.rotation_difference(curr_t)
        n = q @ normals[-1]
        n = (n - curr_t * curr_t.dot(n)).normalized()
        b = curr_t.cross(n).normalized()
        normals.append(n)
        bitangents.append(b)
        
    rings = []
    for i in range(len(points)):
        center = points[i]
        r = radii[i]
        n = normals[i]
        b = bitangents[i]
        ring_verts = []
        for j in range(circle_cuts):
            angle = 2.0 * math.pi * j / circle_cuts
            offset = (n * math.cos(angle) + b * math.sin(angle)) * r
            v = bm.verts.new(center + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(circle_cuts):
            j_next = (j + 1) % circle_cuts
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.material_index = mat_idx
            f.smooth = True
            
    cap_ring_quads(bm, rings[0], reverse=True, mat_idx=mat_idx)
    cap_ring_quads(bm, rings[-1], reverse=False, mat_idx=mat_idx)

def add_leaf_in_bm(bm, mat, length, width, petiole_len, mat_leaf_idx, mat_stem_idx):
    # Petiole stem
    p_pts = [Vector((0, petiole_len * t, 0)) for t in [0.0, 0.33, 0.66, 1.0]]
    p_radii = [width * 0.08, width * 0.07, width * 0.06, width * 0.05]
    p_pts_world = [(mat @ Vector((p.x, p.y, p.z, 1.0))).to_3d() for p in p_pts]
    generate_tube_in_bm(bm, p_pts_world, p_radii, mat_stem_idx, circle_cuts=6)
    
    # 3D Solid Leaf Mesh Generation
    nu = 8
    nv = 6
    grid_top = []
    grid_bot = []
    
    for i in range(nu + 1):
        u = i / nu
        row_top = []
        row_bot = []
        for j in range(nv + 1):
            v = -1.0 + 2.0 * j / nv
            
            w = (math.sin(u * math.pi) ** 0.55) * (1.0 - 0.45 * (u ** 2))
            x = v * (width * 0.5) * w
            y = petiole_len + u * length
            
            z_fold = -0.20 * width * (1.0 - (abs(v) ** 1.3))
            z_arch = -0.25 * length * (u ** 1.5)
            z_wave = 0.03 * width * math.sin(u * 12.0 + v * 3.0) * (v ** 2)
            z_center = z_fold + z_arch + z_wave
            
            thick = 0.003 * width * math.sin(u * math.pi + 0.1) * (1.0 - 0.8 * (abs(v) ** 2))
            
            pos_top = mat @ Vector((x, y, z_center + thick, 1.0))
            pos_bot = mat @ Vector((x, y, z_center - thick, 1.0))
            
            row_top.append(bm.verts.new(pos_top.to_3d()))
            row_bot.append(bm.verts.new(pos_bot.to_3d()))
            
        grid_top.append(row_top)
        grid_bot.append(row_bot)
        
    # Create top and bottom faces
    for i in range(nu):
        for j in range(nv):
            t1 = grid_top[i][j]
            t2 = grid_top[i][j+1]
            t3 = grid_top[i+1][j+1]
            t4 = grid_top[i+1][j]
            f_t = bm.faces.new([t1, t2, t3, t4])
            f_t.material_index = mat_leaf_idx
            f_t.smooth = True

            b1 = grid_bot[i][j]
            b2 = grid_bot[i+1][j]
            b3 = grid_bot[i+1][j+1]
            b4 = grid_bot[i][j+1]
            f_b = bm.faces.new([b1, b2, b3, b4])
            f_b.material_index = mat_leaf_idx
            f_b.smooth = True

    # Side border faces to close leaf volume cleanly
    for i in range(nu):
        # Left edge (j=0)
        f = bm.faces.new([grid_top[i][0], grid_bot[i][0], grid_bot[i+1][0], grid_top[i+1][0]])
        f.material_index = mat_leaf_idx
        f.smooth = True
        # Right edge (j=nv)
        f = bm.faces.new([grid_top[i][nv], grid_top[i+1][nv], grid_bot[i+1][nv], grid_bot[i][nv]])
        f.material_index = mat_leaf_idx
        f.smooth = True

    # Base faces (i=0)
    for j in range(nv):
        f = bm.faces.new([grid_top[0][j+1], grid_top[0][j], grid_bot[0][j], grid_bot[0][j+1]])
        f.material_index = mat_leaf_idx
        f.smooth = True

    # Leaf Tip faces (i=nu)
    for j in range(nv):
        f = bm.faces.new([grid_top[nu][j], grid_top[nu][j+1], grid_bot[nu][j+1], grid_bot[nu][j]])
        f.material_index = mat_leaf_idx
        f.smooth = True

def add_flower_in_bm(bm, mat, scale, mat_petal_idx, mat_center_idx, mat_calyx_idx):
    num_petals = 5
    petal_len = 0.032 * scale
    petal_wid = 0.018 * scale
    
    # Receptacle Center Dome (Clean Quads)
    dome_rings = 2
    dome_cuts = 8
    prev_ring = []
    for r_idx in range(dome_rings + 1):
        t = r_idx / dome_rings
        h = t * 0.004 * scale
        r = (1.0 - 0.5 * (t**2)) * 0.007 * scale
        ring_verts = []
        for c in range(dome_cuts):
            ang = 2.0 * math.pi * c / dome_cuts
            p_loc = Vector((r * math.cos(ang), r * math.sin(ang), h + 0.002 * scale, 1.0))
            ring_verts.append(bm.verts.new((mat @ p_loc).to_3d()))
            
        if r_idx > 0:
            for c in range(dome_cuts):
                c_next = (c + 1) % dome_cuts
                f = bm.faces.new([prev_ring[c], prev_ring[c_next], ring_verts[c_next], ring_verts[c]])
                f.material_index = mat_center_idx
                f.smooth = True
        else:
            cap_ring_quads(bm, ring_verts, reverse=True, mat_idx=mat_center_idx)
        prev_ring = ring_verts

    cap_ring_quads(bm, prev_ring, reverse=False, mat_idx=mat_center_idx)
    
    # Petals (3D Closed Quad Mesh)
    for p_i in range(num_petals):
        angle = p_i * 2.0 * math.pi / num_petals + (random.random() * 0.08 - 0.04)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        nu, nv = 4, 3
        p_grid_top = []
        p_grid_bot = []
        for i in range(nu + 1):
            u = i / nu
            row_t = []
            row_b = []
            for j in range(nv + 1):
                v = -1.0 + 2.0 * j / nv
                
                py = 0.005 * scale + u * petal_len
                pw = (math.sin(u * math.pi) ** 0.6) * (petal_wid * 0.5)
                px = v * pw
                pz = (0.006 * scale) * (u ** 1.2) - (0.002 * scale) * (v ** 2)
                
                thick = 0.001 * scale * (1.0 - u * 0.5)
                
                rx = px * cos_a - py * sin_a
                ry = px * sin_a + py * cos_a
                
                pos_t = mat @ Vector((rx, ry, pz + thick, 1.0))
                pos_b = mat @ Vector((rx, ry, pz - thick, 1.0))
                
                row_t.append(bm.verts.new(pos_t.to_3d()))
                row_b.append(bm.verts.new(pos_b.to_3d()))
            p_grid_top.append(row_t)
            p_grid_bot.append(row_b)
                
        for i in range(nu):
            for j in range(nv):
                v1 = p_grid_top[i][j]
                v2 = p_grid_top[i][j + 1]
                v3 = p_grid_top[i + 1][j + 1]
                v4 = p_grid_top[i + 1][j]
                f = bm.faces.new([v1, v2, v3, v4])
                f.material_index = mat_petal_idx
                f.smooth = True

                b1 = p_grid_bot[i][j]
                b2 = p_grid_bot[i + 1][j]
                b3 = p_grid_bot[i + 1][j + 1]
                b4 = p_grid_bot[i][j + 1]
                f_b = bm.faces.new([b1, b2, b3, b4])
                f_b.material_index = mat_petal_idx
                f_b.smooth = True

        for i in range(nu):
            f = bm.faces.new([p_grid_top[i][0], p_grid_bot[i][0], p_grid_bot[i+1][0], p_grid_top[i+1][0]])
            f.material_index = mat_petal_idx
            f.smooth = True
            f = bm.faces.new([p_grid_top[i][nv], p_grid_top[i+1][nv], p_grid_bot[i+1][nv], p_grid_bot[i][nv]])
            f.material_index = mat_petal_idx
            f.smooth = True

        for j in range(nv):
            f = bm.faces.new([p_grid_top[0][j+1], p_grid_top[0][j], p_grid_bot[0][j], p_grid_bot[0][j+1]])
            f.material_index = mat_petal_idx
            f.smooth = True
            f = bm.faces.new([p_grid_top[nu][j], p_grid_top[nu][j+1], p_grid_bot[nu][j+1], p_grid_bot[nu][j]])
            f.material_index = mat_petal_idx
            f.smooth = True

    # Calyx Ring & Sepals (All Quads)
    calyx_len = 0.015 * scale
    calyx_inner = []
    calyx_outer = []
    for k in range(10):
        ang = k * (2.0 * math.pi / 10)
        c_a, s_a = math.cos(ang), math.sin(ang)
        
        p_in = mat @ Vector((0.003 * scale * c_a, 0.003 * scale * s_a, -0.002 * scale, 1.0))
        calyx_inner.append(bm.verts.new(p_in.to_3d()))
        
        r_out = calyx_len if (k % 2 == 1) else (0.004 * scale)
        p_out = mat @ Vector((r_out * c_a, r_out * s_a, -0.004 * scale, 1.0))
        calyx_outer.append(bm.verts.new(p_out.to_3d()))

    for k in range(10):
        k_next = (k + 1) % 10
        f = bm.faces.new([calyx_inner[k], calyx_inner[k_next], calyx_outer[k_next], calyx_outer[k]])
        f.material_index = mat_calyx_idx
        f.smooth = True

    cap_ring_quads(bm, calyx_inner, reverse=True, mat_idx=mat_calyx_idx)

def add_bud_in_bm(bm, mat, scale, mat_bud_idx, mat_calyx_idx):
    bud_h = 0.018 * scale
    bud_r = 0.006 * scale
    
    rings = 3
    cuts = 6
    prev_ring = []
    for r_i in range(rings + 1):
        t = (r_i + 0.5) / (rings + 1)
        h = t * bud_h
        r = math.sin(t * math.pi) * bud_r
        ring_verts = []
        for c in range(cuts):
            ang = 2.0 * math.pi * c / cuts
            p_loc = Vector((r * math.cos(ang), r * math.sin(ang), h, 1.0))
            ring_verts.append(bm.verts.new((mat @ p_loc).to_3d()))
            
        if r_i > 0:
            for c in range(cuts):
                c_next = (c + 1) % cuts
                f = bm.faces.new([prev_ring[c], prev_ring[c_next], ring_verts[c_next], ring_verts[c]])
                f.material_index = mat_calyx_idx if r_i <= 1 else mat_bud_idx
                f.smooth = True
        else:
            cap_ring_quads(bm, ring_verts, reverse=True, mat_idx=mat_calyx_idx)
        prev_ring = ring_verts

    cap_ring_quads(bm, prev_ring, reverse=False, mat_idx=mat_bud_idx)

bm = bmesh.new()

# 1. BASAL LEAF ROSETTE
inner_leaves = 7
for i in range(inner_leaves):
    az = i * (2.0 * math.pi / inner_leaves) + random.uniform(-0.1, 0.1)
    r_dist = 0.025
    pos = Vector((r_dist * math.cos(az), r_dist * math.sin(az), 0.03))
    
    tilt = math.radians(random.uniform(30, 42))
    fwd = Vector((math.cos(az) * math.cos(tilt), math.sin(az) * math.cos(tilt), math.sin(tilt)))
    mat_loc = get_transform_matrix(pos, fwd)
    
    add_leaf_in_bm(bm, mat_loc, length=0.38, width=0.18, petiole_len=0.08, 
                   mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)

outer_leaves = 10
for i in range(outer_leaves):
    az = i * (2.0 * math.pi / outer_leaves) + math.pi / outer_leaves + random.uniform(-0.12, 0.12)
    r_dist = 0.04
    pos = Vector((r_dist * math.cos(az), r_dist * math.sin(az), 0.02))
    
    tilt = math.radians(random.uniform(14, 24))
    fwd = Vector((math.cos(az) * math.cos(tilt), math.sin(az) * math.cos(tilt), math.sin(tilt)))
    mat_loc = get_transform_matrix(pos, fwd)
    
    add_leaf_in_bm(bm, mat_loc, length=0.46, width=0.22, petiole_len=0.11, 
                   mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)


# 2. MAIN STEMS & BRANCHES
stem_configs = [
    {
        'P0': Vector((0.01, 0.01, 0.02)),
        'P1': Vector((0.03, 0.02, 0.35)),
        'P2': Vector((-0.02, 0.04, 0.70)),
        'P3': Vector((0.01, 0.02, 1.08)),
        'num_leaves': 8, 'branches': 3
    },
    {
        'P0': Vector((0.03, 0.02, 0.02)),
        'P1': Vector((0.15, 0.12, 0.30)),
        'P2': Vector((0.26, 0.20, 0.65)),
        'P3': Vector((0.30, 0.22, 0.96)),
        'num_leaves': 7, 'branches': 2
    },
    {
        'P0': Vector((-0.02, 0.03, 0.02)),
        'P1': Vector((-0.14, 0.15, 0.32)),
        'P2': Vector((-0.24, 0.22, 0.68)),
        'P3': Vector((-0.27, 0.25, 0.98)),
        'num_leaves': 7, 'branches': 2
    },
    {
        'P0': Vector((-0.03, -0.02, 0.02)),
        'P1': Vector((-0.16, -0.12, 0.28)),
        'P2': Vector((-0.25, -0.18, 0.60)),
        'P3': Vector((-0.29, -0.20, 0.92)),
        'num_leaves': 6, 'branches': 2
    },
    {
        'P0': Vector((0.02, -0.03, 0.02)),
        'P1': Vector((0.14, -0.15, 0.30)),
        'P2': Vector((0.23, -0.22, 0.62)),
        'P3': Vector((0.27, -0.25, 0.94)),
        'num_leaves': 6, 'branches': 2
    }
]

for s_cfg in stem_configs:
    p0, p1, p2, p3 = s_cfg['P0'], s_cfg['P1'], s_cfg['P2'], s_cfg['P3']
    
    num_samples = 18
    pts = [bezier_cubic(p0, p1, p2, p3, i / (num_samples - 1)) for i in range(num_samples)]
    radii = [0.012 * (1.0 - 0.65 * (i / (num_samples - 1))) for i in range(num_samples)]
    generate_tube_in_bm(bm, pts, radii, mat_stem_idx, circle_cuts=6)
    
    # Stem Leaves
    num_l = s_cfg['num_leaves']
    for l_i in range(num_l):
        t = 0.15 + 0.45 * (l_i / max(1, num_l - 1))
        pos = bezier_cubic(p0, p1, p2, p3, t)
        tan = bezier_cubic_tangent(p0, p1, p2, p3, t)
        
        az = l_i * 2.4 + random.uniform(-0.2, 0.2)
        out_vec = Vector((math.cos(az), math.sin(az), 0.4)).normalized()
        
        leaf_fwd = (tan * 0.4 + out_vec * 0.6).normalized()
        mat_loc = get_transform_matrix(pos, leaf_fwd)
        
        scale_fac = 1.0 - 0.5 * t
        add_leaf_in_bm(bm, mat_loc, length=0.32 * scale_fac, width=0.15 * scale_fac, 
                       petiole_len=0.06 * scale_fac, mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)
        
    # Floral Branches
    t_branch = 0.58
    p_branch_start = bezier_cubic(p0, p1, p2, p3, t_branch)
    tan_branch_start = bezier_cubic_tangent(p0, p1, p2, p3, t_branch)
    
    num_br = s_cfg['branches']
    for br_i in range(num_br):
        br_angle = (br_i - (num_br - 1) / 2.0) * 0.45 + random.uniform(-0.1, 0.1)
        rot_m = Matrix.Rotation(br_angle, 3, Vector((0, 0, 1)))
        
        br_dir = (rot_m @ tan_branch_start + Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.2))).normalized()
        
        bp0 = p_branch_start
        bp1 = bp0 + br_dir * 0.12
        bp2 = bp1 + br_dir * 0.12 + Vector((random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03), 0.05))
        bp3 = bp2 + br_dir * 0.10
        
        num_b_pts = 14
        b_pts = [bezier_cubic(bp0, bp1, bp2, bp3, i / (num_b_pts - 1)) for i in range(num_b_pts)]
        b_radii = [0.004 * (1.0 - 0.5 * (i / (num_b_pts - 1))) for i in range(num_b_pts)]
        generate_tube_in_bm(bm, b_pts, b_radii, mat_stem_idx, circle_cuts=6)
        
        # Flowers and Buds along Floral Spike
        num_fl = 10
        for fl_i in range(num_fl):
            st = 0.12 + 0.83 * (fl_i / max(1, num_fl - 1))
            fl_pos = bezier_cubic(bp0, bp1, bp2, bp3, st)
            fl_tan = bezier_cubic_tangent(bp0, bp1, bp2, bp3, st)
            
            fl_az = fl_i * 2.2 + random.uniform(-0.2, 0.2)
            pedicel_dir = (Vector((math.cos(fl_az), math.sin(fl_az), 0.3)).normalized() + fl_tan * 0.3).normalized()
            
            pedicel_len = random.uniform(0.024, 0.034)
            pedicel_end = fl_pos + pedicel_dir * pedicel_len
            
            # Pedicel Tube
            generate_tube_in_bm(bm, [fl_pos, pedicel_end], [0.0014, 0.0010], mat_stem_idx, circle_cuts=4)
            
            fl_mat = get_transform_matrix(pedicel_end, pedicel_dir)
            scale = 0.85 + 0.3 * (1.0 - st)
            
            if st < 0.72:
                add_flower_in_bm(bm, fl_mat, scale=scale, mat_petal_idx=mat_petal_idx, 
                                  mat_center_idx=mat_center_idx, mat_calyx_idx=mat_calyx_idx)
            else:
                add_bud_in_bm(bm, fl_mat, scale=scale, mat_bud_idx=mat_petal_idx, mat_calyx_idx=mat_calyx_idx)

# Clean up doubles if any
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00001)

# Create Final Mesh and Object
mesh_data = bpy.data.meshes.new("Herbaceous_Plant_Mesh")
bm.to_mesh(mesh_data)
bm.free()

plant_obj = bpy.data.objects.new("Herbaceous_Flowering_Plant", mesh_data)
bpy.context.collection.objects.link(plant_obj)

for poly in plant_obj.data.polygons:
    poly.use_smooth = True

for m in [mat_leaf, mat_stem, mat_petal, mat_center, mat_calyx]:
    plant_obj.data.materials.append(m)

mod_sub = plant_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2

plant_obj.location = (0, 0, 0)
plant_obj.select_set(True)
bpy.context.view_layer.objects.active = plant_obj
