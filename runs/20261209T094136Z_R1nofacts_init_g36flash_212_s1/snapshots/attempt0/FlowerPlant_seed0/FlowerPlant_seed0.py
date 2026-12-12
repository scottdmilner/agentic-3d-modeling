import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing mesh objects and materials in scene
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

mat_leaf = create_material("Leaf_Mat", (0.05, 0.22, 0.04, 1.0), roughness=0.35)
mat_stem = create_material("Stem_Mat", (0.08, 0.28, 0.05, 1.0), roughness=0.4)
mat_petal = create_material("Petal_Mat", (0.95, 0.95, 0.92, 1.0), roughness=0.3)
mat_center = create_material("Center_Mat", (0.95, 0.70, 0.03, 1.0), roughness=0.5)
mat_calyx = create_material("Calyx_Mat", (0.12, 0.35, 0.07, 1.0), roughness=0.4)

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
            f.use_smooth = True
            
    f_bot = bm.faces.new(list(reversed(rings[0])))
    f_bot.material_index = mat_idx
    f_bot.use_smooth = True
    
    f_top = bm.faces.new(rings[-1])
    f_top.material_index = mat_idx
    f_top.use_smooth = True

def add_leaf_in_bm(bm, mat, length, width, petiole_len, mat_leaf_idx, mat_stem_idx):
    p_pts = [Vector((0, petiole_len * t, 0)) for t in [0.0, 0.33, 0.66, 1.0]]
    p_radii = [width * 0.08, width * 0.07, width * 0.06, width * 0.05]
    p_pts_world = [(mat @ Vector((p.x, p.y, p.z, 1.0))).to_3d() for p in p_pts]
    generate_tube_in_bm(bm, p_pts_world, p_radii, mat_stem_idx, circle_cuts=6)
    
    nu = 8
    nv = 6
    vert_grid = []
    
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1):
            v = -1.0 + 2.0 * j / nv
            
            w = (math.sin(u * math.pi) ** 0.55) * (1.0 - 0.45 * (u ** 2))
            x = v * (width * 0.5) * w
            y = petiole_len + u * length
            
            z_fold = -0.22 * width * (1.0 - (abs(v) ** 1.3))
            z_arch = -0.28 * length * (u ** 1.6)
            z_wave = 0.03 * width * math.sin(u * 12.0 + v * 3.0) * (v ** 2)
            z = z_fold + z_arch + z_wave
            
            pos_local = Vector((x, y, z, 1.0))
            pos_world = (mat @ pos_local).to_3d()
            vert_grid.append(bm.verts.new(pos_world))
            
    for i in range(nu):
        for j in range(nv):
            v1 = vert_grid[i * (nv + 1) + j]
            v2 = vert_grid[i * (nv + 1) + j + 1]
            v3 = vert_grid[(i + 1) * (nv + 1) + j + 1]
            v4 = vert_grid[(i + 1) * (nv + 1) + j]
            
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_leaf_idx
            f.use_smooth = True

def add_flower_in_bm(bm, mat, scale, mat_petal_idx, mat_center_idx, mat_calyx_idx):
    num_petals = 5
    petal_len = 0.028 * scale
    petal_wid = 0.016 * scale
    
    dome_rings = 3
    dome_cuts = 8
    prev_ring = []
    for r_idx in range(dome_rings + 1):
        h = (r_idx / dome_rings) * 0.005 * scale
        r = (1.0 - (r_idx / dome_rings)**2)**0.5 * 0.007 * scale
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
                f.use_smooth = True
        prev_ring = ring_verts
    f_top = bm.faces.new(prev_ring)
    f_top.material_index = mat_center_idx
    f_top.use_smooth = True
    
    for p_i in range(num_petals):
        angle = p_i * 2.0 * math.pi / num_petals + (random.random() * 0.08 - 0.04)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        nu, nv = 3, 3
        p_grid = []
        for i in range(nu + 1):
            u = i / nu
            for j in range(nv + 1):
                v = -1.0 + 2.0 * j / nv
                
                py = 0.005 * scale + u * petal_len
                pw = (math.sin(u * math.pi) ** 0.6) * (petal_wid * 0.5)
                px = v * pw
                pz = (0.006 * scale) * (u ** 1.2) - (0.0025 * scale) * (v ** 2)
                
                rx = px * cos_a - py * sin_a
                ry = px * sin_a + py * cos_a
                rz = pz
                
                pos_world = (mat @ Vector((rx, ry, rz, 1.0))).to_3d()
                p_grid.append(bm.verts.new(pos_world))
                
        for i in range(nu):
            for j in range(nv):
                v1 = p_grid[i * (nv + 1) + j]
                v2 = p_grid[i * (nv + 1) + j + 1]
                v3 = p_grid[(i + 1) * (nv + 1) + j + 1]
                v4 = p_grid[(i + 1) * (nv + 1) + j]
                f = bm.faces.new([v1, v2, v3, v4])
                f.material_index = mat_petal_idx
                f.use_smooth = True

    calyx_len = 0.014 * scale
    for s_i in range(num_petals):
        angle = (s_i + 0.5) * 2.0 * math.pi / num_petals
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        p0 = (mat @ Vector((0, 0, 0, 1.0))).to_3d()
        p1 = (mat @ Vector((-0.003 * scale * sin_a, 0.003 * scale * cos_a, -0.002 * scale, 1.0))).to_3d()
        p2 = (mat @ Vector((calyx_len * cos_a, calyx_len * sin_a, -0.004 * scale, 1.0))).to_3d()
        p3 = (mat @ Vector((0.003 * scale * sin_a, -0.003 * scale * cos_a, -0.002 * scale, 1.0))).to_3d()
        
        f = bm.faces.new([bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(p3)])
        f.material_index = mat_calyx_idx
        f.use_smooth = True

def add_bud_in_bm(bm, mat, scale, mat_bud_idx, mat_calyx_idx):
    bud_h = 0.018 * scale
    bud_r = 0.006 * scale
    
    rings = 4
    cuts = 6
    prev_ring = []
    for r_i in range(rings + 1):
        t = r_i / rings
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
                f.material_index = mat_calyx_idx if r_i <= 2 else mat_bud_idx
                f.use_smooth = True
        prev_ring = ring_verts

bm = bmesh.new()

# 1. BASAL LEAF ROSETTE
inner_leaves = 6
for i in range(inner_leaves):
    az = i * (2.0 * math.pi / inner_leaves) + random.uniform(-0.1, 0.1)
    r_dist = 0.02
    pos = Vector((r_dist * math.cos(az), r_dist * math.sin(az), 0.03))
    
    tilt = math.radians(random.uniform(28, 38))
    fwd = Vector((math.cos(az) * math.cos(tilt), math.sin(az) * math.cos(tilt), math.sin(tilt)))
    mat_loc = get_transform_matrix(pos, fwd)
    
    add_leaf_in_bm(bm, mat_loc, length=0.36, width=0.17, petiole_len=0.08, 
                   mat_leaf_idx=mat_leaf_idx, mat_stem_idx=mat_stem_idx)

outer_leaves = 9
for i in range(outer_leaves):
    az = i * (2.0 * math.pi / outer_leaves) + math.pi / outer_leaves + random.uniform(-0.12, 0.12)
    r_dist = 0.035
    pos = Vector((r_dist * math.cos(az), r_dist * math.sin(az), 0.02))
    
    tilt = math.radians(random.uniform(12, 22))
    fwd = Vector((math.cos(az) * math.cos(tilt), math.sin(az) * math.cos(tilt), math.sin(tilt)))
    mat_loc = get_transform_matrix(pos, fwd)
    
    add_leaf_in_bm(bm, mat_loc, length=0.44, width=0.21, petiole_len=0.11, 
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
    radii = [0.011 * (1.0 - 0.65 * (i / (num_samples - 1))) for i in range(num_samples)]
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
    t_branch = 0.60
    p_branch_start = bezier_cubic(p0, p1, p2, p3, t_branch)
    tan_branch_start = bezier_cubic_tangent(p0, p1, p2, p3, t_branch)
    
    num_br = s_cfg['branches']
    for br_i in range(num_br):
        br_angle = (br_i - (num_br - 1) / 2.0) * 0.4 + random.uniform(-0.1, 0.1)
        rot_m = Matrix.Rotation(br_angle, 3, Vector((0, 0, 1)))
        
        br_dir = (rot_m @ tan_branch_start + Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.2))).normalized()
        
        bp0 = p_branch_start
        bp1 = bp0 + br_dir * 0.12
        bp2 = bp1 + br_dir * 0.12 + Vector((random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03), 0.05))
        bp3 = bp2 + br_dir * 0.10
        
        num_b_pts = 14
        b_pts = [bezier_cubic(bp0, bp1, bp2, bp3, i / (num_b_pts - 1)) for i in range(num_b_pts)]
        b_radii = [0.0035 * (1.0 - 0.5 * (i / (num_b_pts - 1))) for i in range(num_b_pts)]
        generate_tube_in_bm(bm, b_pts, b_radii, mat_stem_idx, circle_cuts=5)
        
        # Flowers and Buds along Floral Spike
        num_fl = 11
        for fl_i in range(num_fl):
            st = 0.12 + 0.83 * (fl_i / max(1, num_fl - 1))
            fl_pos = bezier_cubic(bp0, bp1, bp2, bp3, st)
            fl_tan = bezier_cubic_tangent(bp0, bp1, bp2, bp3, st)
            
            fl_az = fl_i * 2.2 + random.uniform(-0.2, 0.2)
            pedicel_dir = (Vector((math.cos(fl_az), math.sin(fl_az), 0.3)).normalized() + fl_tan * 0.3).normalized()
            
            pedicel_len = random.uniform(0.022, 0.032)
            pedicel_end = fl_pos + pedicel_dir * pedicel_len
            
            # Pedicel Tube
            generate_tube_in_bm(bm, [fl_pos, pedicel_end], [0.0012, 0.0009], mat_stem_idx, circle_cuts=4)
            
            fl_mat = get_transform_matrix(pedicel_end, pedicel_dir)
            scale = 0.85 + 0.3 * (1.0 - st)
            
            if st < 0.72:
                add_flower_in_bm(bm, fl_mat, scale=scale, mat_petal_idx=mat_petal_idx, 
                                  mat_center_idx=mat_center_idx, mat_calyx_idx=mat_calyx_idx)
            else:
                add_bud_in_bm(bm, fl_mat, scale=scale, mat_bud_idx=mat_petal_idx, mat_calyx_idx=mat_calyx_idx)

# Create Final Object
mesh_data = bpy.data.meshes.new("Herbaceous_Plant_Mesh")
bm.to_mesh(mesh_data)
bm.free()

plant_obj = bpy.data.objects.new("Herbaceous_Flowering_Plant", mesh_data)
bpy.context.collection.objects.link(plant_obj)

for m in [mat_leaf, mat_stem, mat_petal, mat_center, mat_calyx]:
    plant_obj.data.materials.append(m)

mod_solid = plant_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0025

mod_sub = plant_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2

plant_obj.location = (0, 0, 0)
plant_obj.select_set(True)
bpy.context.view_layer.objects.active = plant_obj
