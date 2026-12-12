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

foliage_nodes = []

def add_branch_spline(curve_data, p_start, p_end, r_start, r_end, num_pts=4):
    spline = curve_data.splines.new('POLY')
    spline.points.add(num_pts - 1)
    for i in range(num_pts):
        t = i / (num_pts - 1)
        p = p_start.lerp(p_end, t)
        if 0 < i < num_pts - 1:
            wobble = Vector((
                random.uniform(-0.10, 0.10),
                random.uniform(-0.10, 0.10),
                random.uniform(-0.05, 0.05)
            ))
            p += wobble
        r = r_start * (1 - t) + r_end * t
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
        spline.points[i].radius = max(r, 0.005)

def generate_branch_recursive(curve_data, start_p, direction, length, radius, depth, max_depth):
    # Curve downwards/outwards slightly if reaching top limit to prevent sticking out
    if start_p.z > 3.0:
        direction.z *= 0.2
        direction.normalize()

    random_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
    bend_axis = direction.cross(random_dir).normalized()
    if bend_axis.length == 0:
        bend_axis = Vector((1, 0, 0))
    bend_angle = random.uniform(0.08, 0.22)
    end_dir = Quaternion(bend_axis, bend_angle) @ direction
    end_p = start_p + end_dir * length
    
    # Strong tapering so branch tips end small and fine
    end_r = radius * random.uniform(0.48, 0.62)
    add_branch_spline(curve_data, start_p, end_p, radius, end_r)
    
    # Track node for canopy foliage covering
    foliage_nodes.append((end_p.copy(), end_dir.copy(), depth))
        
    if depth < max_depth:
        num_children = random.choice([2, 3]) if depth < max_depth - 1 else 2
        base_angle = random.uniform(0, 2 * math.pi)
        
        for c in range(num_children):
            angle = base_angle + (c * 2 * math.pi / num_children) + random.uniform(-0.3, 0.3)
            out_v = Vector((math.cos(angle), math.sin(angle), random.uniform(-0.2, 0.35))).normalized()
            child_dir = (end_dir * 0.35 + out_v * 0.95).normalized()
            
            if child_dir.z < -0.3:
                child_dir.z = random.uniform(-0.1, 0.2)
                child_dir.normalize()
                
            child_len = length * random.uniform(0.68, 0.82)
            generate_branch_recursive(curve_data, end_p, child_dir, child_len, end_r, depth + 1, max_depth)

# Flare roots at the trunk base (low height)
for i in range(8):
    angle = i * (2 * math.pi / 8) + random.uniform(-0.15, 0.15)
    r_dist = random.uniform(1.0, 1.4)
    p_ground = Vector((math.cos(angle) * r_dist, math.sin(angle) * r_dist, 0.0))
    p_trunk = Vector((math.cos(angle) * 0.38, math.sin(angle) * 0.38, 0.9))
    add_branch_spline(curve_data, p_ground, p_trunk, 0.15, 0.60, num_pts=3)

# Elevate main trunk split point to Z=2.0 for a clear, exposed lower trunk
p_trunk_base = Vector((0.0, 0.0, 0.0))
p_trunk_mid = Vector((0.04, -0.04, 1.0))
p_trunk_top = Vector((0.08, 0.04, 2.0))

add_branch_spline(curve_data, p_trunk_base, p_trunk_mid, 0.82, 0.68, num_pts=4)
add_branch_spline(curve_data, p_trunk_mid, p_trunk_top, 0.68, 0.48, num_pts=4)

# Major primary boughs branching from elevated trunk top
num_boughs = 6
for i in range(num_boughs):
    angle = i * (2 * math.pi / num_boughs) + random.uniform(-0.2, 0.2)
    bough_dir = Vector((math.cos(angle) * 1.3, math.sin(angle) * 1.3, random.uniform(0.2, 0.6))).normalized()
    bough_len = random.uniform(1.8, 2.2)
    generate_branch_recursive(curve_data, p_trunk_top, bough_dir, bough_len, 0.38, depth=1, max_depth=4)

# Convert trunk curve to mesh object
trunk_obj = bpy.data.objects.new("Trunk", curve_data)
bpy.context.collection.objects.link(trunk_obj)
bpy.context.view_layer.objects.active = trunk_obj
trunk_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# Sculpt gnarled bark displacement into trunk mesh
bm_trunk = bmesh.new()
bm_trunk.from_mesh(trunk_obj.data)

for v in bm_trunk.verts:
    disp = noise.noise(v.co * 2.0) * 0.06
    ang = math.atan2(v.co.y, v.co.x)
    ridge = math.sin(ang * 14.0 + v.co.z * 4.0) * 0.02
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

leaf_verts_proto = [
    Vector((0.0, 0.0, 0.0)),
    Vector((-0.08, 0.10, 0.015)),
    Vector((0.08, 0.10, 0.015)),
    Vector((-0.12, 0.22, 0.025)),
    Vector((0.12, 0.22, 0.025)),
    Vector((0.0, 0.20, -0.015)),
    Vector((-0.07, 0.32, 0.015)),
    Vector((0.07, 0.32, 0.015)),
    Vector((0.0, 0.40, -0.02))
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
    num_leaves = random.randint(10, 14)
    align_rot = cluster_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    
    for i in range(num_leaves):
        phi = i * (2 * math.pi / num_leaves) + random.uniform(-0.25, 0.25)
        theta = random.uniform(0.2, 1.2)
        
        leaf_rot = Euler((theta, 0.0, phi), 'ZXY').to_matrix().to_4x4()
        leaf_spin = Euler((0.0, 0.0, random.uniform(-0.5, 0.5)), 'XYZ').to_matrix().to_4x4()
        
        s = scale * random.uniform(0.8, 1.3)
        scale_mat = Matrix.Scale(s, 4)
        
        offset = Vector((math.cos(phi) * 0.15 * s, math.sin(phi) * 0.15 * s, random.uniform(-0.04, 0.08)))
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
    num_flowers = random.randint(5, 8)
    align_rot = normal_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    for _ in range(num_flowers):
        offset = Vector((random.uniform(-0.18, 0.18), random.uniform(-0.18, 0.18), random.uniform(0.02, 0.12)))
        f_pos = center_pos + align_rot @ offset
        f_dir = (normal_dir + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), 0.3))).normalized()
        add_flower(bm, f_pos, f_dir, scale=random.uniform(0.8, 1.2))

# 1. Cap all branch ends and nodes thoroughly with foliage
for pos, direction, depth in foliage_nodes:
    s = 1.1 if depth >= 3 else 0.95
    add_leaf_cluster(bm_foliage, pos, direction, scale=s)
    # Add capping cluster slightly past the branch tip to obscure bare wood
    add_leaf_cluster(bm_foliage, pos + direction * 0.15, Vector((0, 0, 1)), scale=s * 0.9)
    
    if pos.z > 2.2 and random.random() < 0.45:
        add_flower_cluster(bm_flowers, pos + Vector((0, 0, 0.1)), Vector((0, 0, 1)))

# 2. Fill out dense, continuous broad canopy top (keeping Z >= 1.9 so lower trunk stays clean)
canopy_center = Vector((0.0, 0.0, 2.7))
num_fill_clusters = 750

for _ in range(num_fill_clusters):
    angle = random.uniform(0, 2 * math.pi)
    r_max = 3.6 + 0.5 * math.sin(3 * angle) + 0.35 * math.cos(5 * angle) + random.uniform(-0.3, 0.3)
    r = (random.uniform(0.1, 1.0) ** 0.5) * r_max
    
    z_min = 1.9 + 0.2 * math.sin(2 * angle)
    z_max = 3.5 + 0.3 * math.cos(3 * angle)
    z = random.uniform(z_min, z_max)
    
    pos = Vector((math.cos(angle) * r, math.sin(angle) * r, z))
    out_dir = (pos - canopy_center).normalized()
    out_dir.z = max(out_dir.z, 0.2)
    
    add_leaf_cluster(bm_foliage, pos, out_dir, scale=random.uniform(0.85, 1.25))
    
    if z > 2.3 and random.random() < 0.38:
        add_flower_cluster(bm_flowers, pos + Vector((0, 0, 0.08)), (out_dir + Vector((0, 0, 0.5))).normalized())

# Write BMesh to objects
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
