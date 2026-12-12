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
# Trunk & Branch Network Generation
# ---------------------------------------------------------
curve_data = bpy.data.curves.new('TreeBranchesCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 4

all_branch_nodes = []
foliage_targets = []

def add_branch_spline(curve_data, p_start, p_end, r_start, r_end, num_pts=4):
    spline = curve_data.splines.new('POLY')
    spline.points.add(num_pts - 1)
    for i in range(num_pts):
        t = i / (num_pts - 1)
        p = p_start.lerp(p_end, t)
        if 0 < i < num_pts - 1:
            wobble = Vector((
                random.uniform(-0.12, 0.12),
                random.uniform(-0.12, 0.12),
                random.uniform(-0.06, 0.06)
            ))
            p += wobble
        r = r_start * (1 - t) + r_end * t
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
        spline.points[i].radius = max(r, 0.03)

def generate_branch_recursive(curve_data, start_p, direction, length, radius, depth, max_depth):
    random_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
    bend_axis = direction.cross(random_dir).normalized()
    if bend_axis.length == 0:
        bend_axis = Vector((1, 0, 0))
    bend_angle = random.uniform(0.05, 0.20)
    end_dir = Quaternion(bend_axis, bend_angle) @ direction
    end_p = start_p + end_dir * length
    
    end_r = radius * random.uniform(0.68, 0.80)
    add_branch_spline(curve_data, start_p, end_p, radius, end_r)
    
    all_branch_nodes.append((end_p.copy(), end_dir.copy(), end_r))
    
    if depth >= 2:
        foliage_targets.append((end_p.copy(), end_dir.copy()))
        
    if depth < max_depth:
        num_children = random.choice([2, 3]) if depth < max_depth - 1 else 2
        base_angle = random.uniform(0, 2 * math.pi)
        
        for c in range(num_children):
            angle = base_angle + (c * 2 * math.pi / num_children) + random.uniform(-0.25, 0.25)
            out_v = Vector((math.cos(angle), math.sin(angle), random.uniform(0.15, 0.65))).normalized()
            child_dir = (end_dir * 0.4 + out_v * 0.85).normalized()
            
            if child_dir.z < 0.05:
                child_dir.z = random.uniform(0.15, 0.35)
                child_dir.normalize()
                
            child_len = length * random.uniform(0.72, 0.85)
            generate_branch_recursive(curve_data, end_p, child_dir, child_len, end_r, depth + 1, max_depth)

# Flare roots at the trunk base
for i in range(8):
    angle = i * (2 * math.pi / 8) + random.uniform(-0.15, 0.15)
    r_dist = random.uniform(1.1, 1.6)
    p_ground = Vector((math.cos(angle) * r_dist, math.sin(angle) * r_dist, 0.0))
    p_trunk = Vector((math.cos(angle) * 0.45, math.sin(angle) * 0.45, 1.0))
    add_branch_spline(curve_data, p_ground, p_trunk, 0.15, 0.65, num_pts=3)

# Main Trunk segments (extended vertically for higher canopy height ratio)
p_trunk_base = Vector((0.0, 0.0, 0.0))
p_trunk_mid1 = Vector((0.05, -0.05, 1.2))
p_trunk_mid2 = Vector((-0.03, 0.08, 2.4))
p_trunk_top  = Vector((0.05, 0.02, 3.5))

add_branch_spline(curve_data, p_trunk_base, p_trunk_mid1, 0.85, 0.72, num_pts=4)
add_branch_spline(curve_data, p_trunk_mid1, p_trunk_mid2, 0.72, 0.60, num_pts=4)
add_branch_spline(curve_data, p_trunk_mid2, p_trunk_top,  0.60, 0.50, num_pts=4)

all_branch_nodes.append((p_trunk_mid2.copy(), Vector((0, 0, 1)), 0.60))
all_branch_nodes.append((p_trunk_top.copy(), Vector((0, 0, 1)), 0.50))

# Major primary boughs
num_boughs = 6
for i in range(num_boughs):
    angle = i * (2 * math.pi / num_boughs) + random.uniform(-0.2, 0.2)
    bough_dir = Vector((math.cos(angle) * 0.8, math.sin(angle) * 0.8, random.uniform(0.5, 0.85))).normalized()
    bough_len = random.uniform(2.5, 3.2)
    start_pos = p_trunk_top if i % 2 == 0 else p_trunk_mid2
    generate_branch_recursive(curve_data, start_pos, bough_dir, bough_len, 0.45, depth=1, max_depth=4)

# Generate fine connecting twigs for broad canopy fill so no leaves float
num_fill_clusters = 320
for _ in range(num_fill_clusters):
    angle = random.uniform(0, 2 * math.pi)
    r_max = 3.2 + 0.4 * math.sin(3 * angle) + 0.3 * math.cos(5 * angle) + random.uniform(-0.3, 0.3)
    r = (random.uniform(0.15, 1.0) ** 0.5) * r_max
    
    z_min = 2.8 + 0.3 * math.sin(2 * angle)
    z_max = 6.8 + 0.5 * math.cos(3 * angle)
    z = random.uniform(z_min, z_max)
    
    target_pos = Vector((math.cos(angle) * r, math.sin(angle) * r, z))
    
    best_node = min(all_branch_nodes, key=lambda n: (n[0] - target_pos).length_squared)
    parent_pos = best_node[0]
    
    if (target_pos - parent_pos).length > 0.05:
        add_branch_spline(curve_data, parent_pos, target_pos, max(best_node[2] * 0.5, 0.04), 0.02, num_pts=3)
        twig_dir = (target_pos - parent_pos).normalized()
    else:
        twig_dir = best_node[1]
        
    foliage_targets.append((target_pos, twig_dir))

# Convert trunk & branch curve to mesh object
trunk_obj = bpy.data.objects.new("Trunk", curve_data)
bpy.context.collection.objects.link(trunk_obj)
bpy.context.view_layer.objects.active = trunk_obj
trunk_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# Sculpt gnarled bark displacement into trunk mesh
bm_trunk = bmesh.new()
bm_trunk.from_mesh(trunk_obj.data)

for v in bm_trunk.verts:
    disp = noise.noise(v.co * 2.0) * 0.07
    ang = math.atan2(v.co.y, v.co.x)
    ridge = math.sin(ang * 14.0 + v.co.z * 4.0) * 0.025
    v.co += v.normal * (disp + ridge)

bm_trunk.to_mesh(trunk_obj.data)
bm_trunk.free()

for p in trunk_obj.data.polygons:
    p.use_smooth = True
trunk_obj.data.materials.append(trunk_mat)

# ---------------------------------------------------------
# Leaves & Flowers Canopy Mesh Generation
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

# Leaf prototype extends slightly backwards (-0.03m) at base to intersect twig geometry directly
leaf_verts_proto = [
    Vector((0.0, 0.0, -0.03)),
    Vector((-0.07, 0.09, 0.015)),
    Vector((0.07, 0.09, 0.015)),
    Vector((-0.11, 0.20, 0.025)),
    Vector((0.11, 0.20, 0.025)),
    Vector((0.0, 0.18, -0.015)),
    Vector((-0.06, 0.30, 0.015)),
    Vector((0.06, 0.30, 0.015)),
    Vector((0.0, 0.38, -0.02))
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
    num_leaves = random.randint(8, 12)
    align_rot = cluster_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    
    for i in range(num_leaves):
        phi = i * (2 * math.pi / num_leaves) + random.uniform(-0.2, 0.2)
        theta = random.uniform(0.3, 1.1)
        
        leaf_rot = Euler((theta, 0.0, phi), 'ZXY').to_matrix().to_4x4()
        leaf_spin = Euler((0.0, 0.0, random.uniform(-0.4, 0.4)), 'XYZ').to_matrix().to_4x4()
        
        s = scale * random.uniform(0.8, 1.25)
        scale_mat = Matrix.Scale(s, 4)
        
        offset = Vector((math.cos(phi) * 0.04 * s, math.sin(phi) * 0.04 * s, random.uniform(-0.02, 0.04)))
        trans_mat = Matrix.Translation(center_pos + align_rot @ offset)
        
        mat = trans_mat @ align_rot @ leaf_rot @ leaf_spin @ scale_mat
        mat_idx = 0 if random.random() > 0.3 else 1
        add_leaf(bm, mat, mat_idx)

def add_flower(bm, center_pos, normal_dir, scale=1.0):
    align_rot = normal_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    trans_mat = Matrix.Translation(center_pos)
    scale_mat = Matrix.Scale(scale, 4)
    transform = trans_mat @ align_rot @ scale_mat
    
    center_v = bm.verts.new(transform @ Vector((0, 0, -0.02)))
    num_petals = 5
    
    for i in range(num_petals):
        a = i * (2 * math.pi / num_petals)
        a1 = a - 0.35
        a2 = a + 0.35
        r_in = 0.06
        r_out = 0.13
        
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
        offset = Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), random.uniform(-0.02, 0.05)))
        f_pos = center_pos + align_rot @ offset
        f_dir = (normal_dir + Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 0.3))).normalized()
        add_flower(bm, f_pos, f_dir, scale=random.uniform(0.7, 1.1))

# Populate foliage & flowers directly attached to branch and twig endpoints
for pos, direction in foliage_targets:
    add_leaf_cluster(bm_foliage, pos, direction, scale=random.uniform(0.85, 1.15))
    if pos.z > 3.0 and random.random() < 0.32:
        add_flower_cluster(bm_flowers, pos, direction)

# Write BMesh to objects
bm_foliage.to_mesh(foliage_mesh)
bm_foliage.free()

bm_flowers.to_mesh(flower_mesh)
bm_flowers.free()

# ---------------------------------------------------------
# Join Tree Assemblies into Single Connected Model
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
trunk_obj.select_set(True)
foliage_obj.select_set(True)
flower_obj.select_set(True)
bpy.context.view_layer.objects.active = trunk_obj
bpy.ops.object.join()
trunk_obj.name = "BroadleafTree"

# ---------------------------------------------------------
# Top-Down View Camera Setup
# ---------------------------------------------------------
cam_data = bpy.data.cameras.new(name='TopDownCamera')
cam_obj = bpy.data.objects.new('TopDownCamera', cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (0.0, 0.0, 15.0)
cam_obj.rotation_euler = (0.0, 0.0, 0.0)
bpy.context.scene.camera = cam_obj
