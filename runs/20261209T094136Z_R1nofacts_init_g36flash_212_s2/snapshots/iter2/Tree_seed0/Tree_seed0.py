import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler, Quaternion, noise

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

# ---------------------------------------------------------
# Materials
# ---------------------------------------------------------
def create_material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

trunk_mat = create_material("TrunkBark", (0.22, 0.13, 0.08, 1.0), roughness=0.9)
leaf_mat = create_material("GreenLeaves", (0.14, 0.38, 0.11, 1.0), roughness=0.4)
leaf_dark_mat = create_material("DarkLeaves", (0.08, 0.25, 0.07, 1.0), roughness=0.5)
flower_mat = create_material("PinkFlowers", (0.92, 0.45, 0.62, 1.0), roughness=0.4)

# ---------------------------------------------------------
# Integrated Tree & Branch System Generation
# ---------------------------------------------------------
curve_data = bpy.data.curves.new('TreeBranchesCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 5

foliage_spawn_points = []

def add_branch_spline(p_start, p_end, r_start, r_end, num_pts=5, curve_factor=0.2):
    spline = curve_data.splines.new('POLY')
    spline.points.add(num_pts - 1)
    
    # Calculate curved offset for organic gnarled branching
    mid_offset = Vector((
        random.uniform(-1, 1),
        random.uniform(-1, 1),
        random.uniform(-0.3, 0.3)
    )).normalized() * curve_factor
    
    for i in range(num_pts):
        t = i / (num_pts - 1)
        p = (1 - t)**2 * p_start + 2 * (1 - t) * t * (p_start.lerp(p_end, 0.5) + mid_offset) + t**2 * p_end
        r = r_start * (1 - t) + r_end * t
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
        spline.points[i].radius = max(r, 0.015)

# Root flares at trunk base
num_roots = 8
for i in range(num_roots):
    ang = i * (2 * math.pi / num_roots) + random.uniform(-0.2, 0.2)
    r_dist = random.uniform(1.0, 1.4)
    p_root = Vector((math.cos(ang) * r_dist, math.sin(ang) * r_dist, -0.1))
    p_trunk = Vector((math.cos(ang) * 0.4, math.sin(ang) * 0.4, 0.6))
    add_branch_spline(p_root, p_trunk, 0.15, 0.65, num_pts=4, curve_factor=0.25)

# Central Trunk
p_base = Vector((0, 0, 0))
p_mid = Vector((0.04, -0.04, 0.6))
p_top = Vector((-0.03, 0.05, 1.2))

add_branch_spline(p_base, p_mid, 0.75, 0.62, num_pts=4, curve_factor=0.1)
add_branch_spline(p_mid, p_top, 0.62, 0.52, num_pts=4, curve_factor=0.12)

# Recursive Branch Structure (Connected to main trunk)
def generate_branches(start_pos, direction, length, radius, depth, max_depth):
    arch_dir = (direction + Vector((0, 0, -0.1 * (depth / max_depth)))).normalized()
    end_pos = start_pos + arch_dir * length
    end_radius = radius * random.uniform(0.65, 0.76)
    
    add_branch_spline(start_pos, end_pos, radius, end_radius, num_pts=4, curve_factor=0.12 * length)
    
    # Store foliage points strictly along active branch structure
    if depth >= 2:
        mid_p = start_pos.lerp(end_pos, 0.5)
        foliage_spawn_points.append((mid_p, arch_dir, random.uniform(0.75, 0.95), False))
        foliage_spawn_points.append((end_pos, arch_dir, random.uniform(0.95, 1.2), True))
    
    if depth < max_depth:
        num_splits = random.choice([2, 3]) if depth < max_depth - 1 else 2
        base_angle = random.uniform(0, 2 * math.pi)
        
        for c in range(num_splits):
            spread_angle = base_angle + c * (2 * math.pi / num_splits) + random.uniform(-0.35, 0.35)
            out_vec = Vector((math.cos(spread_angle), math.sin(spread_angle), random.uniform(-0.2, 0.35))).normalized()
            child_dir = (arch_dir * 0.45 + out_vec * 0.75).normalized()
            
            # Keep foliage canopy rounded and prevents dipping too low
            if end_pos.z + child_dir.z * length < 0.7:
                child_dir.z = abs(child_dir.z) + 0.15
                child_dir.normalize()
            
            child_len = length * random.uniform(0.72, 0.84)
            generate_branches(end_pos, child_dir, child_len, end_radius, depth + 1, max_depth)
    else:
        # Fine terminal sub-twigs that envelope leaf clusters directly into branch tips
        num_twigs = random.randint(2, 4)
        for _ in range(num_twigs):
            twig_ang = random.uniform(0, 2 * math.pi)
            twig_dir = (arch_dir * 0.35 + Vector((math.cos(twig_ang), math.sin(twig_ang), random.uniform(-0.3, 0.3))) * 0.75).normalized()
            twig_len = random.uniform(0.35, 0.6)
            twig_end = end_pos + twig_dir * twig_len
            add_branch_spline(end_pos, twig_end, end_radius, 0.02, num_pts=3, curve_factor=0.08)
            foliage_spawn_points.append((twig_end, twig_dir, random.uniform(0.85, 1.15), True))

# Major primary boughs spreading out broad canopy
num_boughs = 6
for i in range(num_boughs):
    ang = i * (2 * math.pi / num_boughs) + random.uniform(-0.2, 0.2)
    bough_dir = Vector((math.cos(ang), math.sin(ang), random.uniform(0.25, 0.55))).normalized()
    bough_len = random.uniform(1.8, 2.3)
    generate_branches(p_top, bough_dir, bough_len, 0.42, depth=1, max_depth=4)

# Convert branch curve network into continuous trunk mesh
trunk_obj = bpy.data.objects.new("Trunk", curve_data)
bpy.context.collection.objects.link(trunk_obj)
bpy.context.view_layer.objects.active = trunk_obj
trunk_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# Gnarled bark displacement
bm_trunk = bmesh.new()
bm_trunk.from_mesh(trunk_obj.data)

for v in bm_trunk.verts:
    factor = max(0.05, 1.0 - (v.co.z / 3.2))
    disp = noise.noise(v.co * 2.2) * 0.055 * factor
    ang = math.atan2(v.co.y, v.co.x)
    ridge = math.sin(ang * 12.0 + v.co.z * 3.5) * 0.02 * factor
    v.co += v.normal * (disp + ridge)

bm_trunk.to_mesh(trunk_obj.data)
bm_trunk.free()

for p in trunk_obj.data.polygons:
    p.use_smooth = True
trunk_obj.data.materials.append(trunk_mat)

# ---------------------------------------------------------
# Foliage & Flower Canopy Generation
# ---------------------------------------------------------
foliage_mesh = bpy.data.meshes.new("FoliageMesh")
foliage_obj = bpy.data.objects.new("Foliage", foliage_mesh)
bpy.context.collection.objects.link(foliage_obj)
foliage_obj.data.materials.append(leaf_mat)
foliage_obj.data.materials.append(leaf_dark_mat)

flower_mesh = bpy.data.meshes.new("FlowerMesh")
flower_obj = bpy.data.objects.new("Flowers", flower_mesh)
bpy.context.collection.objects.link(flower_obj)
flower_obj.data.materials.append(flower_mat)

bm_foliage = bmesh.new()
bm_flowers = bmesh.new()

leaf_verts_proto = [
    Vector((0.0, 0.0, 0.0)),
    Vector((-0.08, 0.10, 0.02)),
    Vector((0.08, 0.10, 0.02)),
    Vector((-0.12, 0.22, 0.03)),
    Vector((0.12, 0.22, 0.03)),
    Vector((0.0, 0.20, -0.02)),
    Vector((-0.07, 0.32, 0.02)),
    Vector((0.07, 0.32, 0.02)),
    Vector((0.0, 0.40, -0.025))
]
leaf_faces_proto = [
    [0, 1, 5], [0, 5, 2],
    [1, 3, 5], [2, 5, 4],
    [3, 6, 8, 5], [4, 5, 8, 7]
]

def add_leaf(bm, transform_matrix, mat_index=0):
    v_map = {}
    for i, v_co in enumerate(leaf_verts_proto):
        world_co = transform_matrix @ v_co
        v_map[i] = bm.verts.new(world_co)
    for face_indices in leaf_faces_proto:
        face_verts = [v_map[idx] for idx in face_indices]
        f = bm.faces.new(face_verts)
        f.material_index = mat_index
        f.smooth = True

def add_leaf_cluster(bm, center_pos, cluster_dir, scale=1.0):
    num_leaves = random.randint(12, 16)
    align_rot = cluster_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    
    for i in range(num_leaves):
        phi = i * (2 * math.pi / num_leaves) + random.uniform(-0.25, 0.25)
        theta = random.uniform(0.25, 1.05)
        
        leaf_rot = Euler((theta, 0.0, phi), 'ZXY').to_matrix().to_4x4()
        leaf_spin = Euler((0.0, 0.0, random.uniform(-0.5, 0.5)), 'XYZ').to_matrix().to_4x4()
        
        s = scale * random.uniform(0.75, 1.25)
        scale_mat = Matrix.Scale(s, 4)
        
        offset = Vector((math.cos(phi) * 0.14 * s, math.sin(phi) * 0.14 * s, random.uniform(-0.06, 0.08)))
        trans_mat = Matrix.Translation(center_pos + align_rot @ offset)
        
        mat = trans_mat @ align_rot @ leaf_rot @ leaf_spin @ scale_mat
        mat_idx = 0 if random.random() > 0.35 else 1
        add_leaf(bm, mat, mat_idx)

def add_flower(bm, center_pos, normal_dir, scale=1.0):
    align_rot = normal_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    trans_mat = Matrix.Translation(center_pos)
    scale_mat = Matrix.Scale(scale, 4)
    transform = trans_mat @ align_rot @ scale_mat
    
    center_v = bm.verts.new(transform @ Vector((0, 0, 0)))
    num_petals = 5
    
    for i in range(num_petals):
        a = i * (2 * math.pi / num_petals)
        a1 = a - 0.35
        a2 = a + 0.35
        r_in = 0.05
        r_out = 0.12
        
        v1 = bm.verts.new(transform @ Vector((math.cos(a1) * r_in, math.sin(a1) * r_in, 0.01)))
        v2 = bm.verts.new(transform @ Vector((math.cos(a) * r_out, math.sin(a) * r_out, 0.02)))
        v3 = bm.verts.new(transform @ Vector((math.cos(a2) * r_in, math.sin(a2) * r_in, 0.01)))
        
        f = bm.faces.new([center_v, v1, v2, v3])
        f.material_index = 0
        f.smooth = True

def add_flower_cluster(bm, center_pos, normal_dir):
    num_flowers = random.randint(4, 7)
    align_rot = normal_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    for _ in range(num_flowers):
        offset = Vector((random.uniform(-0.16, 0.16), random.uniform(-0.16, 0.16), random.uniform(0.02, 0.12)))
        f_pos = center_pos + align_rot @ offset
        f_dir = (normal_dir + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), 0.25))).normalized()
        add_flower(bm, f_pos, f_dir, scale=random.uniform(0.7, 1.15))

# Distribute foliage and flowers directly onto branch network nodes
for pos, direction, scale, enable_flowers in foliage_spawn_points:
    add_leaf_cluster(bm_foliage, pos, direction, scale=scale)
    
    if enable_flowers and pos.z > 1.4 and random.random() < 0.45:
        add_flower_cluster(bm_flowers, pos + Vector((0, 0, 0.05)), (direction + Vector((0, 0, 0.4))).normalized())

# Write BMesh data to objects
bm_foliage.to_mesh(foliage_mesh)
bm_foliage.free()

bm_flowers.to_mesh(flower_mesh)
bm_flowers.free()

# ---------------------------------------------------------
# Top-Down View Camera Setup
# ---------------------------------------------------------
cam_data = bpy.data.cameras.new(name='TopDownCamera')
cam_obj = bpy.data.objects.new('TopDownCamera', cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (0.0, 0.0, 12.0)
cam_obj.rotation_euler = (0.0, 0.0, 0.0)
bpy.context.scene.camera = cam_obj
