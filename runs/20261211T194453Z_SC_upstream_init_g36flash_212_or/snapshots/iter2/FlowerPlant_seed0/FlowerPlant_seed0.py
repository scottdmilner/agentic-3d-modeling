import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

random.seed(42)

def create_material(name, color, roughness=0.35):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_leaf = create_material("Leaf_Mat", (0.02, 0.12, 0.025, 1.0), roughness=0.3)
mat_stem = create_material("Stem_Mat", (0.03, 0.15, 0.03, 1.0), roughness=0.4)
mat_petal = create_material("Petal_Mat", (0.98, 0.98, 0.95, 1.0), roughness=0.2)
mat_center = create_material("Center_Mat", (0.95, 0.65, 0.05, 1.0), roughness=0.4)
mat_calyx = create_material("Calyx_Mat", (0.03, 0.16, 0.03, 1.0), roughness=0.4)

mat_leaf_idx = 0
mat_stem_idx = 1
mat_petal_idx = 2
mat_center_idx = 3
mat_calyx_idx = 4

def get_transform_matrix(pos, forward, up=Vector((0, 0, 1))):
    fwd = forward.normalized()
    if abs(fwd.dot(up)) > 0.95:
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

def generate_tube_in_bm(bm, points, radii, mat_idx, circle_cuts=6):
    if len(points) < 2:
        return
    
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
    up = Vector((0, 0, 1)) if abs(t0.z) < 0.95 else Vector((1, 0, 0))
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
            
    f_bot = bm.faces.new(list(reversed(rings[0])))
    f_bot.material_index = mat_idx
    f_bot.smooth = True
    
    f_top = bm.faces.new(rings[-1])
    f_top.material_index = mat_idx
    f_top.smooth = True

def add_leaf_in_bm(bm, transform_mat, length, width, petiole_len, mat_leaf_idx, mat_stem_idx):
    p_pts = [Vector((0, petiole_len * t, 0)) for t in [0.0, 0.33, 0.66, 1.0]]
    p_radii = [width * 0.08, width * 0.07, width * 0.06, width * 0.05]
    p_pts_world = [(transform_mat @ Vector((p.x, p.y, p.z, 1.0))).to_3d() for p in p_pts]
    generate_tube_in_bm(bm, p_pts_world, p_radii, mat_stem_idx, circle_cuts=6)
    
    nu, nv = 9, 5
    grid_top, grid_bot = [], []
    
    for i in range(nu + 1):
        u = i / nu
        row_top, row_bot = [], []
        for j in range(nv + 1):
            v = -1.0 + 2.0 * j / nv
            
            w = math.sin(u * math.pi)**0.65 * (1.0 - 0.35 * u)
            x = v * (width * 0.5) * w
            y = petiole_len + u * length
            
            z_fold = -0.16 * width * (1.0 - (abs(v) ** 1.3)) * (1.0 - 0.4 * u)
            z_arch = -0.30 * length * (u ** 1.7)
            z_wave = 0.02 * width * math.sin(u * 10.0 + v * 3.0) * (v ** 2)
            z_center = z_fold + z_arch + z_wave
            
            thick = 0.0035 * width * math.sin(u * math.pi + 0.05) * (1.0 - 0.7 * (abs(v) ** 2))
            
            pos_top = transform_mat @ Vector((x, y, z_center + thick, 1.0))
            pos_bot = transform_mat @ Vector((x, y, z_center - thick, 1.0))
            
            row_top.append(bm.verts.new(pos_top.to_3d()))
            row_bot.append(bm.verts.new(pos_bot.to_3d()))
            
        grid_top.append(row_top)
        grid_bot.append(row_bot)
        
    for i in range(nu):
        for j in range(nv):
            t1, t2, t3, t4 = grid_top[i][j], grid_top[i][j+1], grid_top[i+1][j+1], grid_top[i+1][j]
            f_t = bm.faces.new([t1, t2, t3, t4])
            f_t.material_index = mat_leaf_idx
            f_t.smooth = True

            b1, b2, b3, b4 = grid_bot[i][j], grid_bot[i+1][j], grid_bot[i+1][j+1], grid_bot[i][j+1]
            f_b = bm.faces.new([b1, b2, b3, b4])
            f_b.material_index = mat_leaf_idx
            f_b.smooth = True

    for i in range(nu):
        f1 = bm.faces.new([grid_top[i][0], grid_bot[i][0], grid_bot[i+1][0], grid_top[i+1][0]])
        f1.material_index = mat_leaf_idx
        f1.smooth = True
        f2 = bm.faces.new([grid_top[i][nv], grid_top[i+1][nv], grid_bot[i+1][nv], grid_bot[i][nv]])
        f2.material_index = mat_leaf_idx
        f2.smooth = True

    for j in range(nv):
        f = bm.faces.new([grid_top[nu][j], grid_top[nu][j+1], grid_bot[nu][j+1], grid_bot[nu][j]])
        f.material_index = mat_leaf_idx
        f.smooth = True

def add_flower_in_bm(bm, transform_mat, scale, mat_petal_idx, mat_center_idx, mat_calyx_idx):
    num_petals = 5
    petal_len = 0.035 * scale
    petal_wid = 0.020 * scale
    
    # Receptacle center dome
    dome_rings, dome_cuts = 3, 8
    prev_ring = []
    for r_idx in range(dome_rings + 1):
        h = (r_idx / dome_rings) * 0.006 * scale
        r = (1.0 - (r_idx / dome_rings)**2)**0.5 * 0.008 * scale
        ring_verts = []
        for c in range(dome_cuts):
            ang = 2.0 * math.pi * c / dome_cuts
            p_loc = Vector((r * math.cos(ang), r * math.sin(ang), h + 0.002 * scale, 1.0))
            ring_verts.append(bm.verts.new((transform_mat @ p_loc).to_3d()))
        if r_idx > 0:
            for c in range(dome_cuts):
                c_next = (c + 1) % dome_cuts
                f = bm.faces.new([prev_ring[c], prev_ring[c_next], ring_verts[c_next], ring_verts[c]])
                f.material_index = mat_center_idx
                f.smooth = True
        prev_ring = ring_verts
    f_top = bm.faces.new(prev_ring)
    f_top.material_index = mat_center_idx
    f_top.smooth = True
    
    # Petals
    for p_i in range(num_petals):
        angle = p_i * 2.0 * math.pi / num_petals + random.uniform(-0.05, 0.05)
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        
        nu, nv = 4, 3
        p_grid_top, p_grid_bot = [], []
        for i in range(nu + 1):
            u = i / nu
            row_t, row_b = [], []
            for j in range(nv + 1):
                v = -1.0 + 2.0 * j / nv
                py = 0.006 * scale + u * petal_len
                pw = (math.sin(u * math.pi) ** 0.55) * (petal_wid * 0.5)
                px = v * pw
                pz = (0.008 * scale) * (u ** 1.1) - (0.002 * scale) * (v ** 2)
                thick = 0.001 * scale * (1.0 - u * 0.5)
                
                rx = px * cos_a - py * sin_a
                ry = px * sin_a + py * cos_a
                
                pos_t = transform_mat @ Vector((rx, ry, pz + thick, 1.0))
                pos_b = transform_mat @ Vector((rx, ry, pz - thick, 1.0))
                
                row_t.append(bm.verts.new(pos_t.to_3d()))
                row_b.append(bm.verts.new(pos_b.to_3d()))
            p_grid_top.append(row_t)
            p_grid_bot.append(row_b)
                
        for i in range(nu):
            for j in range(nv):
                f = bm.faces.new([p_grid_top[i][j], p_grid_top[i][j + 1], p_grid_top[i + 1][j + 1], p_grid_top[i + 1][j]])
                f.material_index = mat_petal_idx
                f.smooth = True
                f_b = bm.faces.new([p_grid_bot[i][j], p_grid_bot[i + 1][j], p_grid_bot[i + 1][j + 1], p_grid_bot[i][j + 1]])
                f_b.material_index = mat_petal_idx
                f_b.smooth = True

    # Calyx Sepals
    calyx_len = 0.016 * scale
    for s_i in range(num_petals):
        angle = (s_i + 0.5) * 2.0 * math.pi / num_petals
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        
        p0 = (transform_mat @ Vector((0, 0, -0.002 * scale, 1.0))).to_3d()
        p1 = (transform_mat @ Vector((-0.003 * scale * sin_a, 0.003 * scale * cos_a, -0.003 * scale, 1.0))).to_3d()
        p2 = (transform_mat @ Vector((calyx_len * cos_a, calyx_len * sin_a, -0.006 * scale, 1.0))).to_3d()
        p3 = (transform_mat @ Vector((0.003 * scale * sin_a, -0.003 * scale * cos_a, -0.003 * scale, 1.0))).to_3d()
        
        f = bm.faces.new([bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(p3)])
        f.material_index = mat_calyx_idx
        f.smooth = True

def add_bud_in_bm(bm, transform_mat, scale, mat_bud_idx, mat_calyx_idx):
    bud_h = 0.020 * scale
    bud_r = 0.007 * scale
    rings, cuts = 4, 6
    prev_ring = []
    for r_i in range(rings + 1):
        t = r_i / rings
        h = t * bud_h
        r = math.sin(t * math.pi) * bud_r
        ring_verts = []
        for c in range(cuts):
            ang = 2.0 * math.pi * c / cuts
            p_loc = Vector((r * math.cos(ang), r * math.sin(ang), h, 1.0))
            ring_verts.append(bm.verts.new((transform_mat @ p_loc).to_3d()))
            
        if r_i > 0:
            for c in range(cuts):
                c_next = (c + 1) % cuts
                f = bm.faces.new([prev_ring[c], prev_ring[c_next], ring_verts[c_next], ring_verts[c]])
                f.material_index = mat_calyx_idx if r_i <= 2 else mat_bud_idx
                f.smooth = True
        prev_ring = ring_verts
    f_top = bm.faces.new(prev_ring)
    f_top.material_index = mat_bud_idx
    f_top.smooth = True

bm = bmesh.new()

# 1. BASAL LEAF ROSETTE
inner_leaves = 8
for i in range(inner_leaves):
    az = i * (2.0 * math.pi / inner_leaves) + random.uniform(-0.1, 0.1)
    r_dist = 0.03
    pos = Vector((r_dist * math.cos(az), r_dist * math.sin(az), 0.02))
    
    tilt = math.radians(random.uniform(20, 32))
    fwd = Vector((math.cos(az) * math.cos(tilt), math.sin(az) * math.cos(tilt), math.sin(tilt)))
    mat_loc = get_transform_matrix(pos, fwd)
    
    add_leaf_in_bm(bm, mat_loc, length=0.42, width=0.19, petiole_len=0.08, 
                   mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)

outer_leaves = 12
for i in range(outer_leaves):
    az = i * (2.0 * math.pi / outer_leaves) + math.pi / outer_leaves + random.uniform(-0.1, 0.1)
    r_dist = 0.045
    pos = Vector((r_dist * math.cos(az), r_dist * math.sin(az), 0.01))
    
    tilt = math.radians(random.uniform(5, 16))
    fwd = Vector((math.cos(az) * math.cos(tilt), math.sin(az) * math.cos(tilt), math.sin(tilt)))
    mat_loc = get_transform_matrix(pos, fwd)
    
    add_leaf_in_bm(bm, mat_loc, length=0.52, width=0.23, petiole_len=0.12, 
                   mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)

# 2. MAIN UPRIGHT STEMS & BRANCHES
stem_configs = [
    {
        'P0': Vector((0.0, 0.0, 0.02)),
        'P1': Vector((0.02, 0.01, 0.38)),
        'P2': Vector((-0.02, 0.03, 0.75)),
        'P3': Vector((0.01, 0.01, 1.15)),
        'num_leaves': 6
    },
    {
        'P0': Vector((0.03, 0.02, 0.02)),
        'P1': Vector((0.14, 0.10, 0.35)),
        'P2': Vector((0.24, 0.18, 0.70)),
        'P3': Vector((0.28, 0.20, 1.05)),
        'num_leaves': 5
    },
    {
        'P0': Vector((-0.03, 0.02, 0.02)),
        'P1': Vector((-0.14, 0.12, 0.35)),
        'P2': Vector((-0.22, 0.20, 0.72)),
        'P3': Vector((-0.25, 0.22, 1.08)),
        'num_leaves': 5
    },
    {
        'P0': Vector((-0.02, -0.03, 0.02)),
        'P1': Vector((-0.13, -0.11, 0.32)),
        'P2': Vector((-0.21, -0.17, 0.65)),
        'P3': Vector((-0.24, -0.19, 1.00)),
        'num_leaves': 4
    },
    {
        'P0': Vector((0.02, -0.03, 0.02)),
        'P1': Vector((0.12, -0.13, 0.33)),
        'P2': Vector((0.20, -0.19, 0.67)),
        'P3': Vector((0.23, -0.21, 1.02)),
        'num_leaves': 4
    }
]

for s_cfg in stem_configs:
    p0, p1, p2, p3 = s_cfg['P0'], s_cfg['P1'], s_cfg['P2'], s_cfg['P3']
    
    num_samples = 20
    pts = [bezier_cubic(p0, p1, p2, p3, i / (num_samples - 1)) for i in range(num_samples)]
    radii = [0.013 * (1.0 - 0.65 * (i / (num_samples - 1))) for i in range(num_samples)]
    generate_tube_in_bm(bm, pts, radii, mat_stem_idx, circle_cuts=6)
    
    # Cauline (stem) leaves - alternating spiral, drooping downwards
    num_l = s_cfg['num_leaves']
    golden_angle = 2.39996
    for l_i in range(num_l):
        t = 0.12 + 0.45 * (l_i / max(1, num_l))
        pos = bezier_cubic(p0, p1, p2, p3, t)
        tan = bezier_cubic_tangent(p0, p1, p2, p3, t)
        
        az = l_i * golden_angle + random.uniform(-0.15, 0.15)
        # Angle downward as leaves ascend
        droop = math.radians(random.uniform(10, 35))
        leaf_dir = Vector((math.cos(az) * math.cos(droop), math.sin(az) * math.cos(droop), -math.sin(droop))).normalized()
        
        leaf_fwd = (tan * 0.2 + leaf_dir * 0.8).normalized()
        mat_loc = get_transform_matrix(pos, leaf_fwd)
        
        scale_fac = 0.95 - 0.45 * t
        add_leaf_in_bm(bm, mat_loc, length=0.34 * scale_fac, width=0.16 * scale_fac, 
                       petiole_len=0.06 * scale_fac, mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)
        
    # Floral Spike Raceme (Top half of stem)
    num_fl = 14
    for fl_i in range(num_fl):
        st = 0.52 + 0.46 * (fl_i / max(1, num_fl - 1))
        fl_pos = bezier_cubic(p0, p1, p2, p3, st)
        fl_tan = bezier_cubic_tangent(p0, p1, p2, p3, st)
        
        fl_az = fl_i * golden_angle + random.uniform(-0.1, 0.1)
        pedicel_dir = (Vector((math.cos(fl_az), math.sin(fl_az), 0.35)).normalized() + fl_tan * 0.25).normalized()
        
        pedicel_len = random.uniform(0.025, 0.036) * (1.0 - 0.3 * (st - 0.5))
        pedicel_end = fl_pos + pedicel_dir * pedicel_len
        
        generate_tube_in_bm(bm, [fl_pos, pedicel_end], [0.0016, 0.0010], mat_stem_idx, circle_cuts=4)
        
        fl_mat = get_transform_matrix(pedicel_end, pedicel_dir)
        scale = (0.90 + 0.25 * (1.0 - st))
        
        if st < 0.88:
            add_flower_in_bm(bm, fl_mat, scale=scale, mat_petal_idx=mat_petal_idx, 
                              mat_center_idx=mat_center_idx, mat_calyx_idx=mat_calyx_idx)
        else:
            add_bud_in_bm(bm, fl_mat, scale=scale, mat_bud_idx=mat_petal_idx, mat_calyx_idx=mat_calyx_idx)

# Finalize object and mesh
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