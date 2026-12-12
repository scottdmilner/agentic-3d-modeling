import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for repeatable procedural generation
random.seed(42)

# Clear existing objects and meshes
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# Material Creation Helper
# ---------------------------------------------------------
def create_material(name, color, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_stem = create_material("StemGreen", (0.20, 0.42, 0.10, 1.0), roughness=0.35)
mat_pappus = create_material("PappusWhite", (0.96, 0.96, 0.93, 1.0), roughness=0.85)
mat_seed = create_material("SeedBrown", (0.32, 0.24, 0.15, 1.0), roughness=0.70)
mat_leaf = create_material("LeafGreen", (0.16, 0.35, 0.08, 1.0), roughness=0.45)

# BMesh Containers
bm_stem = bmesh.new()
bm_pappus = bmesh.new()
bm_seed = bmesh.new()
bm_leaf = bmesh.new()

# ---------------------------------------------------------
# 1. Main Stem & Receptacle (Calyx)
# ---------------------------------------------------------
def stem_point(t):
    """Parametric path for a slender, gently curving stem."""
    h = 2.6
    z = t * h
    x = 0.14 * math.sin(math.pi * t) + 0.04 * math.sin(2.0 * math.pi * t)
    y = -0.09 * (1.0 - math.cos(math.pi * t))
    return Vector((x, y, z))

def stem_tangent(t):
    dt = 0.001
    p1 = stem_point(max(0.0, t - dt))
    p2 = stem_point(min(1.0, t + dt))
    return (p2 - p1).normalized()

num_stem_cuts = 48
num_stem_sides = 16
stem_r_base = 0.038
stem_r_top = 0.022

prev_ring = []
for i in range(num_stem_cuts + 1):
    t = i / num_stem_cuts
    pos = stem_point(t)
    tangent = stem_tangent(t)
    
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()
    
    radius = stem_r_base * (1.0 - t) + stem_r_top * t
    
    ring = []
    for s in range(num_stem_sides):
        angle = 2.0 * math.pi * s / num_stem_sides
        offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * radius
        v = bm_stem.verts.new(pos + offset)
        ring.append(v)
        
    if prev_ring:
        for s in range(num_stem_sides):
            s_next = (s + 1) % num_stem_sides
            bm_stem.faces.new([prev_ring[s], ring[s], ring[s_next], prev_ring[s_next]])
            
    prev_ring = ring

# Flared Receptacle at top of stem
top_pos = stem_point(1.0)
top_tangent = stem_tangent(1.0)

up = Vector((0, 0, 1))
if abs(top_tangent.dot(up)) > 0.95:
    up = Vector((1, 0, 0))
rec_norm = top_tangent.cross(up).normalized()
rec_binorm = top_tangent.cross(rec_norm).normalized()

rec_heights = [0.0, 0.03, 0.07, 0.09]
rec_radii = [stem_r_top, 0.045, 0.08, 0.06]

prev_rec_ring = prev_ring
for rh, rr in zip(rec_heights[1:], rec_radii[1:]):
    center = top_pos + top_tangent * rh
    ring = []
    for s in range(num_stem_sides):
        angle = 2.0 * math.pi * s / num_stem_sides
        offset = (rec_norm * math.cos(angle) + rec_binorm * math.sin(angle)) * rr
        v = bm_stem.verts.new(center + offset)
        ring.append(v)
    for s in range(num_stem_sides):
        s_next = (s + 1) % num_stem_sides
        bm_stem.faces.new([prev_rec_ring[s], ring[s], ring[s_next], prev_rec_ring[s_next]])
    prev_rec_ring = ring

top_center_v = bm_stem.verts.new(top_pos + top_tangent * 0.10)
for s in range(num_stem_sides):
    s_next = (s + 1) % num_stem_sides
    bm_stem.faces.new([prev_rec_ring[s], prev_rec_ring[s_next], top_center_v])

# Downward-curving Sepals/Bracts around Receptacle Base
num_bracts = 20
for b in range(num_bracts):
    b_ang = 2.0 * math.pi * b / num_bracts + random.uniform(-0.08, 0.08)
    b_dir = (rec_norm * math.cos(b_ang) + rec_binorm * math.sin(b_ang)).normalized()
    
    b_base = top_pos + top_tangent * 0.04 + b_dir * 0.075
    p0 = b_base
    p1 = b_base + b_dir * 0.04 - top_tangent * 0.03
    p2 = b_base + b_dir * 0.06 - top_tangent * 0.11
    
    b_width = 0.014
    b_perp = b_dir.cross(top_tangent).normalized()
    
    v0_l = bm_stem.verts.new(p0 - b_perp * b_width)
    v0_r = bm_stem.verts.new(p0 + b_perp * b_width)
    v1_l = bm_stem.verts.new(p1 - b_perp * (b_width * 0.65))
    v1_r = bm_stem.verts.new(p1 + b_perp * (b_width * 0.65))
    v2_tip = bm_stem.verts.new(p2)
    
    bm_stem.faces.new([v0_l, v0_r, v1_r, v1_l])
    bm_stem.faces.new([v1_l, v1_r, v2_tip])

# ---------------------------------------------------------
# 2. Dandelion Seed Generator (Achene + Beak + Pappus)
# ---------------------------------------------------------
def add_dandelion_seed(bm_s, bm_p, transform_matrix, seed_scale=1.0):
    ach_len = 0.10 * seed_scale
    ach_r1 = 0.003 * seed_scale
    ach_r2 = 0.009 * seed_scale
    ach_r3 = 0.004 * seed_scale
    
    z_levels = [0.0, ach_len * 0.5, ach_len]
    radii = [ach_r1, ach_r2, ach_r3]
    sides = 6
    
    rings = []
    for z, r in zip(z_levels, radii):
        ring = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            local_p = Vector((r * math.cos(ang), r * math.sin(ang), z))
            ring.append(bm_s.verts.new(transform_matrix @ local_p))
        rings.append(ring)
        
    for r_idx in range(len(rings) - 1):
        for i in range(sides):
            i_next = (i + 1) % sides
            bm_s.faces.new([rings[r_idx][i], rings[r_idx+1][i], rings[r_idx+1][i_next], rings[r_idx][i_next]])
            
    bot_v = bm_s.verts.new(transform_matrix @ Vector((0, 0, -0.01 * seed_scale)))
    for i in range(sides):
        i_next = (i + 1) % sides
        bm_s.faces.new([bot_v, rings[0][i_next], rings[0][i]])
        
    # Beak (thin central stalk)
    beak_len = 0.40 * seed_scale
    beak_z_top = ach_len + beak_len
    beak_r = 0.002 * seed_scale
    
    beak_top_ring = []
    for i in range(sides):
        ang = 2.0 * math.pi * i / sides
        local_p = Vector((beak_r * math.cos(ang), beak_r * math.sin(ang), beak_z_top))
        beak_top_ring.append(bm_s.verts.new(transform_matrix @ local_p))
        
    for i in range(sides):
        i_next = (i + 1) % sides
        bm_s.faces.new([rings[-1][i], beak_top_ring[i], beak_top_ring[i_next], rings[-1][i_next]])
        
    # Wispy Pappus Filaments
    pappus_origin = Vector((0, 0, beak_z_top))
    num_filaments = 18
    pappus_r = 0.135 * seed_scale
    pappus_h = 0.045 * seed_scale
    
    for i in range(num_filaments):
        ang = 2.0 * math.pi * i / num_filaments + random.uniform(-0.06, 0.06)
        flare = random.uniform(0.68, 0.82)
        
        dir_xy = Vector((math.cos(ang), math.sin(ang), 0))
        fil_end_local = pappus_origin + Vector((
            dir_xy.x * pappus_r * flare,
            dir_xy.y * pappus_r * flare,
            pappus_h + random.uniform(-0.01, 0.015) * seed_scale
        ))
        
        p0 = pappus_origin
        p1 = fil_end_local
        fil_vec = p1 - p0
        fil_dir = fil_vec.normalized()
        
        perp = fil_dir.cross(Vector((0, 0, 1)))
        if perp.length < 0.001:
            perp = Vector((1, 0, 0))
        perp = perp.normalized() * (0.0014 * seed_scale)
        
        v0_l = bm_p.verts.new(transform_matrix @ (p0 - perp))
        v0_r = bm_p.verts.new(transform_matrix @ (p0 + perp))
        v1_tip = bm_p.verts.new(transform_matrix @ p1)
        bm_p.faces.new([v0_l, v0_r, v1_tip])
        
        # Fine side barbs along filament
        for barb_t in [0.45, 0.75]:
            p_mid = p0 + fil_vec * barb_t
            side_sign = 1.0 if (i % 2 == 0) else -1.0
            barb_dir = (fil_dir + perp.normalized() * (0.6 * side_sign) + Vector((0, 0, 0.2))).normalized()
            barb_end = p_mid + barb_dir * (0.024 * seed_scale * (1.1 - barb_t))
            
            bv0 = bm_p.verts.new(transform_matrix @ p_mid)
            bv1 = bm_p.verts.new(transform_matrix @ (p_mid + perp * 0.5))
            bv2 = bm_p.verts.new(transform_matrix @ barb_end)
            bm_p.faces.new([bv0, bv1, bv2])

# ---------------------------------------------------------
# 3. Main Spherical Puffball Head
# ---------------------------------------------------------
head_center = top_pos + top_tangent * 0.11
num_head_seeds = 165

for i in range(num_head_seeds):
    z_factor = 1.0 - (i / (num_head_seeds - 1)) * 1.72
    r_factor = math.sqrt(max(0.0, 1.0 - z_factor * z_factor))
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    phi = i * golden_angle
    
    radial_dir = Vector((r_factor * math.cos(phi), r_factor * math.sin(phi), z_factor)).normalized()
    seed_base_pos = head_center + radial_dir * 0.065
    
    z_axis = radial_dir
    up_v = Vector((0, 0, 1))
    if abs(z_axis.dot(up_v)) > 0.95:
        up_v = Vector((1, 0, 0))
    x_axis = z_axis.cross(up_v).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot_mat = Matrix([
        [x_axis.x, y_axis.x, z_axis.x, 0],
        [x_axis.y, y_axis.y, z_axis.y, 0],
        [x_axis.z, y_axis.z, z_axis.z, 0],
        [0,        0,        0,        1]
    ])
    
    trans_mat = Matrix.Translation(seed_base_pos) @ rot_mat
    s_scale = random.uniform(0.92, 1.06)
    add_dandelion_seed(bm_seed, bm_pappus, trans_mat, seed_scale=s_scale)

# ---------------------------------------------------------
# 4. Fallen Puffball Cluster at Base
# ---------------------------------------------------------
cluster_center = Vector((0.36, 0.22, 0.065))
num_cluster_seeds = 36

for i in range(num_cluster_seeds):
    z_factor = random.uniform(-0.2, 0.95)
    r_factor = math.sqrt(max(0.0, 1.0 - z_factor * z_factor))
    phi = random.uniform(0, 2.0 * math.pi)
    
    radial_dir = Vector((r_factor * math.cos(phi), r_factor * math.sin(phi), z_factor)).normalized()
    seed_base = cluster_center + radial_dir * 0.045
    
    z_axis = radial_dir
    up_v = Vector((0, 0, 1))
    if abs(z_axis.dot(up_v)) > 0.95:
        up_v = Vector((1, 0, 0))
    x_axis = z_axis.cross(up_v).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot_mat = Matrix([
        [x_axis.x, y_axis.x, z_axis.x, 0],
        [x_axis.y, y_axis.y, z_axis.y, 0],
        [x_axis.z, y_axis.z, z_axis.z, 0],
        [0,        0,        0,        1]
    ])
    
    trans_mat = Matrix.Translation(seed_base) @ rot_mat
    s_scale = random.uniform(0.85, 0.98)
    add_dandelion_seed(bm_seed, bm_pappus, trans_mat, seed_scale=s_scale)

# Loose seeds scattered around the fallen cluster
num_loose_seeds = 14
for i in range(num_loose_seeds):
    ground_pos = Vector((
        0.36 + random.uniform(-0.35, 0.35),
        0.22 + random.uniform(-0.35, 0.35),
        random.uniform(0.01, 0.035)
    ))
    rot_euler = Euler((
        random.uniform(1.2, 1.8),
        random.uniform(-0.6, 0.6),
        random.uniform(0, 2.0 * math.pi)
    ))
    trans_mat = Matrix.Translation(ground_pos) @ rot_euler.to_matrix().to_4x4()
    s_scale = random.uniform(0.82, 0.98)
    add_dandelion_seed(bm_seed, bm_pappus, trans_mat, seed_scale=s_scale)

# ---------------------------------------------------------
# 5. Base Dandelion Leaves (Rosette)
# ---------------------------------------------------------
num_leaves = 7
for l in range(num_leaves):
    leaf_angle = (2.0 * math.pi * l / num_leaves) + random.uniform(-0.15, 0.15)
    leaf_length = random.uniform(0.9, 1.2)
    leaf_samples = 28
    
    prev_l_v, prev_r_v, prev_c_v = None, None, None
    
    for s_i in range(leaf_samples + 1):
        t = s_i / leaf_samples
        dist = t * leaf_length
        z = 0.02 + 0.05 * math.sin(math.pi * t) - 0.035 * (t**2)
        
        base_w = 0.015 + 0.06 * (math.sin(math.pi * t)**0.65)
        tooth = max(0.0, math.sin(t * 4.5 * math.pi)) * 0.042 * (1.0 - abs(t - 0.5))
        w = base_w + tooth
        
        center_p = Vector((dist * math.cos(leaf_angle), dist * math.sin(leaf_angle), z))
        perp_angle = leaf_angle + math.pi / 2.0
        perp_dir = Vector((math.cos(perp_angle), math.sin(perp_angle), 0))
        
        p_left = center_p - perp_dir * w + Vector((0, 0, 0.008 * (1.0 - t)))
        p_right = center_p + perp_dir * w + Vector((0, 0, 0.008 * (1.0 - t)))
        
        v_left = bm_leaf.verts.new(p_left)
        v_right = bm_leaf.verts.new(p_right)
        v_center = bm_leaf.verts.new(center_p)
        
        if prev_l_v is not None:
            bm_leaf.faces.new([prev_l_v, v_left, v_center, prev_c_v])
            bm_leaf.faces.new([prev_c_v, v_center, v_right, prev_r_v])
            
        prev_l_v, prev_r_v, prev_c_v = v_left, v_right, v_center

# ---------------------------------------------------------
# 6. Object Assembly & Material Assignment
# ---------------------------------------------------------
def create_object_from_bmesh(bm, name, material):
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj

obj_stem = create_object_from_bmesh(bm_stem, "Dandelion_Stem", mat_stem)
obj_leaf = create_object_from_bmesh(bm_leaf, "Dandelion_Leaves", mat_leaf)
obj_seed = create_object_from_bmesh(bm_seed, "Dandelion_Seeds", mat_seed)
obj_pappus = create_object_from_bmesh(bm_pappus, "Dandelion_Pappus", mat_pappus)

# Set smooth shading across components
for obj in [obj_stem, obj_leaf, obj_seed, obj_pappus]:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for poly in obj.data.polygons:
        poly.use_smooth = True

# Join into single final object
bpy.ops.object.select_all(action='DESELECT')
for obj in [obj_stem, obj_leaf, obj_seed, obj_pappus]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = obj_stem
bpy.ops.object.join()

dandelion_obj = bpy.context.view_layer.objects.active
dandelion_obj.name = "Dandelion_Seed_Head"