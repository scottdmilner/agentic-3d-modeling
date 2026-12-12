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
# Branch Network Generation
# ---------------------------------------------------------
curve_data = bpy.data.curves.new('TreeBranchesCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 4

branch_nodes = []  # Collects (pos, dir, radius, depth, factor) for foliage placement

def add_branch_spline(curve_data, p_start, p_end, r_start, r_end, num_pts=5, depth=0):
    spline = curve_data.splines.new('POLY')
    spline.points.add(num_pts - 1)
    
    main_dir = (p_end - p_start).normalized() if (p_end - p_start).length > 0 else Vector((0, 0, 1))
    total_len = (p_end - p_start).length
    
    for i in range(num_pts):
        t = i / (num_pts - 1)
        p = p_start.lerp(p_end, t)
        
        # Add natural gnarled curvature wobble
        if 0 < i < num_pts - 1:
            wobble_scale = 0.12 * total_len
            wobble = Vector((
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-0.4, 0.4)
            )) * wobble_scale
            p += wobble
            
        r = r_start * (1 - t) + r_end * t
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
        spline.points[i].radius = max(r, 0.015)
        
        branch_nodes.append((p.copy(), main_dir.copy(), max(r, 0.015), depth, t))

def generate_tree_structure():
    # Flare roots at the base of the trunk
    for i in range(8):
        angle = i * (2 * math.pi / 8) + random.uniform(-0.15, 0.15)
        r_dist = random.uniform(0.7, 1.1)
        p_ground = Vector((math.cos(angle) * r_dist, math.sin(angle) * r_dist, 0.0))
        p_trunk = Vector((math.cos(angle) * 0.28, math.sin(angle) * 0.28, 0.5))
        add_branch_spline(curve_data, p_ground, p_trunk, 0.08, 0.38, num_pts=4, depth=0)

    # Short, thick central trunk
    p0 = Vector((0.0, 0.0, 0.0))
    p1 = Vector((0.04, -0.04, 0.45))
    p2 = Vector((0.0, 0.03, 0.95))
    add_branch_spline(curve_data, p0, p1, 0.48, 0.40, num_pts=4, depth=0)
    add_branch_spline(curve_data, p1, p2, 0.40, 0.32, num_pts=4, depth=0)

    # Recursive branch structure moving outward into the canopy
    def build_branch(start_p, direction, length, radius, depth, max_depth):
        perp = direction.cross(Vector((0, 0, 1)))
        if perp.length < 0.001:
            perp = Vector((1, 0, 0))
        perp.normalize()
        
        rot = Quaternion(perp, random.uniform(-0.25, 0.25))
        end_dir = (rot @ direction).normalized()
        end_p = start_p + end_dir * length
        end_r = radius * random.uniform(0.60, 0.75)
        
        add_branch_spline(curve_data, start_p, end_p, radius, end_r, num_pts=4, depth=depth)
        
        if depth < max_depth:
            num_children = random.choice([2, 3])
            base_angle = random.uniform(0, 2 * math.pi)
            
            for c in range(num_children):
                angle = base_angle + (c * 2 * math.pi / num_children) + random.uniform(-0.35, 0.35)
                spread_v = Vector((math.cos(angle), math.sin(angle), random.uniform(-0.1, 0.35))).normalized()
                child_dir = (end_dir * 0.35 + spread_v * 0.85).normalized()
                
                if child_dir.z < -0.15:
                    child_dir.z = random.uniform(0.02, 0.2)
                    child_dir.normalize()
                    
                child_len = length * random.uniform(0.68, 0.82)
                build_branch(end_p, child_dir, child_len, end_r, depth + 1, max_depth)

    # Major boughs extending horizontally and diagonally outward
    num_boughs = 6
    for i in range(num_boughs):
        angle = i * (2 * math.pi / num_boughs) + random.uniform(-0.2, 0.2)
        bough_dir = Vector((math.cos(angle) * 1.4, math.sin(angle) * 1.4, random.uniform(0.2, 0.55))).normalized()
        bough_len = random.uniform(1.6, 2.1)
        build_branch(p2, bough_dir, bough_len, 0.28, depth=1, max_depth=4)

generate_tree_structure()

# Convert trunk curve to mesh object
trunk_obj = bpy.data.objects.new("Trunk", curve_data)
bpy.context.collection.objects.link(trunk_obj)
bpy.context.view_layer.objects.active = trunk_obj
trunk_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# Sculpt organic bark displacement into trunk mesh
bm_trunk = bmesh.new()
bm_trunk.from_mesh(trunk_obj.data)
for v in bm_trunk.verts:
    disp = noise.noise(v.co * 3.5) * 0.035
    ang = math.atan2(v.co.y, v.co.x)
    ridge = math.sin(ang * 12.0 + v.co.z * 5.0) * 0.018
    v.co += v.normal * (disp + ridge)
bm_trunk.to_mesh(trunk_obj.data)
bm_trunk.free()

for p in trunk_obj.data.polygons:
    p.use_smooth = True
trunk_obj.data.materials.append(trunk_mat)

# ---------------------------------------------------------
# Foliage & Flower Canopy Mesh Generation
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

# Broadleaf prototype geometry
leaf_verts_proto = [
    Vector((0.0, 0.0, 0.0)),
    Vector((-0.08, 0.10, 0.02)),
    Vector((0.08, 0.10, 0.02)),
    Vector((-0.12, 0.22, 0.03)),
    Vector((0.12, 0.22, 0.03)),
    Vector((0.0, 0.20, -0.02)),
    Vector((-0.07, 0.32, 0.02)),
    Vector((0.07, 0.32, 0.02)),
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

def add_leaf_cluster(bm, center_pos, cluster_dir, scale=1.0, count=10):
    align_rot = cluster_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    
    for i in range(count):
        phi = i * (2 * math.pi / count) + random.uniform(-0.3, 0.3)
        theta = random.uniform(0.2, 1.2)
        
        leaf_rot = Euler((theta, 0.0, phi), 'ZXY').to_matrix().to_4x4()
        leaf_spin = Euler((0.0, 0.0, random.uniform(-0.5, 0.5)), 'XYZ').to_matrix().to_4x4()
        
        s = scale * random.uniform(0.75, 1.25)
        scale_mat = Matrix.Scale(s, 4)
        
        offset = Vector((math.cos(phi) * 0.14 * s, math.sin(phi) * 0.14 * s, random.uniform(-0.04, 0.08)))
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
        r_in = 0.04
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
        f_dir = (normal_dir + Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), 0.3))).normalized()
        add_flower(bm, f_pos, f_dir, scale=random.uniform(0.75, 1.25))

# Populate foliage directly along and around branch node paths
for pos, b_dir, radius, depth, t in branch_nodes:
    if depth == 0:
        continue  # Skip trunk base
        
    if depth >= 2:
        # Outer branches get dense leaf coverage fully enclosing twig ends
        num_clusters = random.randint(1, 3)
        for _ in range(num_clusters):
            angle = random.uniform(0, 2 * math.pi)
            disp_dist = random.uniform(0.1, 0.35) + radius
            cluster_pos = pos + Vector((math.cos(angle) * disp_dist, math.sin(angle) * disp_dist, random.uniform(-0.1, 0.2)))
            
            c_dir = (cluster_pos - pos).normalized()
            c_dir.z = max(c_dir.z, 0.15)
            
            leaf_cnt = random.randint(8, 14)
            s = random.uniform(0.85, 1.25) if depth >= 3 else random.uniform(0.7, 1.0)
            add_leaf_cluster(bm_foliage, cluster_pos, c_dir, scale=s, count=leaf_cnt)
            
            # Pink flowers blooming on upper outer canopy clusters
            if cluster_pos.z > 1.2 and random.random() < 0.28:
                flower_pos = cluster_pos + Vector((0, 0, 0.1))
                add_flower_cluster(bm_flowers, flower_pos, Vector((0, 0, 1)))

    elif depth == 1:
        # Primary boughs get occasional foliage patches so boughs organically bridge to outer canopy
        if t > 0.4 and random.random() < 0.45:
            angle = random.uniform(0, 2 * math.pi)
            cluster_pos = pos + Vector((math.cos(angle) * 0.35, math.sin(angle) * 0.35, random.uniform(0.0, 0.25)))
            c_dir = Vector((math.cos(angle), math.sin(angle), 0.4)).normalized()
            add_leaf_cluster(bm_foliage, cluster_pos, c_dir, scale=0.85, count=8)

# Write BMesh to objects
bm_foliage.to_mesh(foliage_mesh)
bm_foliage.free()

bm_flowers.to_mesh(flower_mesh)
bm_flowers.free()

# ---------------------------------------------------------
# Top-Down Perspective Camera Setup
# ---------------------------------------------------------
cam_data = bpy.data.cameras.new(name='TopDownCamera')
cam_obj = bpy.data.objects.new('TopDownCamera', cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (0.0, 0.0, 11.0)
cam_obj.rotation_euler = (0.0, 0.0, 0.0)
bpy.context.scene.camera = cam_obj
