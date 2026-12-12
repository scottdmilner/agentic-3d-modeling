import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Clear existing scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(101)

# Set up bright lighting for top-down visibility
light_data = bpy.data.lights.new(name="SunLight", type='SUN')
light_data.energy = 3.5
light_data.color = (1.0, 0.98, 0.92)
light_obj = bpy.data.objects.new(name="SunLight", object_data=light_data)
bpy.context.collection.objects.link(light_obj)
light_obj.rotation_euler = (math.radians(35), math.radians(20), math.radians(45))

# Materials
def create_mat(name, color, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

bark_mat = create_mat("BarkMat", (0.28, 0.16, 0.09, 1.0), roughness=0.85)
leaf_mat1 = create_mat("LeafMat1", (0.16, 0.48, 0.10, 1.0), roughness=0.4)
leaf_mat2 = create_mat("LeafMat2", (0.26, 0.58, 0.14, 1.0), roughness=0.4)
flower_mat = create_mat("FlowerMat", (0.95, 0.35, 0.60, 1.0), roughness=0.3)

# Curve skeleton for trunk & branches
curve_data = bpy.data.curves.new('TreeSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 5

foliage_anchors = []

def add_branch_spline(curve_data, p_start, p_end, r_start, r_end, num_pts=5):
    spline = curve_data.splines.new('POLY')
    spline.points.add(num_pts - 1)
    for i in range(num_pts):
        t = i / (num_pts - 1)
        p = p_start.lerp(p_end, t)
        if 0 < i < num_pts - 1:
            p += Vector((
                random.uniform(-0.12, 0.12),
                random.uniform(-0.12, 0.12),
                random.uniform(-0.05, 0.05)
            ))
        r = r_start * (1 - t) + r_end * t
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
        spline.points[i].radius = max(r, 0.03)

def grow_branch(curve_data, start_p, direction, length, radius, depth):
    end_p = start_p + direction * length
    if depth > 1:
        end_p.z -= random.uniform(0.1, 0.25) # Spread boughs horizontally
    
    add_branch_spline(curve_data, start_p, end_p, radius, radius * 0.65)
    foliage_anchors.append((end_p.copy(), direction.copy()))
    
    if depth < 3:
        num_children = random.choice([2, 3])
        for c in range(num_children):
            angle_offset = (c - (num_children-1)/2.0) * 0.85 + random.uniform(-0.2, 0.2)
            rot = Euler((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), angle_offset), 'XYZ')
            child_dir = (rot.to_matrix() @ direction).normalized()
            grow_branch(curve_data, end_p, child_dir, length * random.uniform(0.7, 0.85), radius * 0.65, depth + 1)

# Short thick trunk
trunk_base = Vector((0, 0, 0))
trunk_top = Vector((0, 0, 1.0))
add_branch_spline(curve_data, trunk_base, trunk_top, 0.65, 0.45, num_pts=5)

# Spreading boughs
num_boughs = 6
for i in range(num_boughs):
    angle = i * (2 * math.pi / num_boughs) + random.uniform(-0.2, 0.2)
    bough_dir = Vector((math.cos(angle), math.sin(angle), random.uniform(0.15, 0.4))).normalized()
    grow_branch(curve_data, trunk_top, bough_dir, random.uniform(1.8, 2.3), 0.35, depth=1)

# Convert branch curve to mesh
trunk_obj = bpy.data.objects.new("TrunkMesh", curve_data)
bpy.context.collection.objects.link(trunk_obj)
bpy.context.view_layer.objects.active = trunk_obj
trunk_obj.select_set(True)
bpy.ops.object.convert(target='MESH')
trunk_obj.data.materials.append(bark_mat)
for p in trunk_obj.data.polygons:
    p.use_smooth = True

# Foliage Mesh Generation
foliage_mesh = bpy.data.meshes.new("FoliageMesh")
foliage_obj = bpy.data.objects.new("BroadleafTree", foliage_mesh)
bpy.context.collection.objects.link(foliage_obj)
foliage_obj.data.materials.append(leaf_mat1)
foliage_obj.data.materials.append(leaf_mat2)
foliage_obj.data.materials.append(flower_mat)

bm_foliage = bmesh.new()

def add_leaf_shape(bm, transform, mat_idx):
    v0 = bm.verts.new(transform @ Vector((0, 0, 0)))
    v1 = bm.verts.new(transform @ Vector((-0.12, 0.18, 0.04)))
    v2 = bm.verts.new(transform @ Vector((0.12, 0.18, 0.04)))
    v3 = bm.verts.new(transform @ Vector((0, 0.42, 0.02)))
    f1 = bm.faces.new([v0, v1, v3])
    f2 = bm.faces.new([v0, v3, v2])
    f1.material_index = mat_idx
    f2.material_index = mat_idx
    f1.smooth = True
    f2.smooth = True

def add_leaf_cluster(bm, pos, scale=1.0):
    num_leaves = random.randint(12, 18)
    for i in range(num_leaves):
        rot = Euler((
            random.uniform(-0.4, 0.6),
            random.uniform(-0.5, 0.5),
            random.uniform(0, 2 * math.pi)
        ), 'XYZ').to_matrix().to_4x4()
        sc = scale * random.uniform(0.8, 1.3)
        scale_mat = Matrix.Scale(sc, 4)
        offset = Vector((
            random.uniform(-0.25, 0.25) * sc,
            random.uniform(-0.25, 0.25) * sc,
            random.uniform(-0.08, 0.15) * sc
        ))
        trans_mat = Matrix.Translation(pos + offset)
        mat_idx = 0 if random.random() > 0.4 else 1
        add_leaf_shape(bm, trans_mat @ rot @ scale_mat, mat_idx)

def add_flower_cluster(bm, pos, scale=1.0):
    num_petals = 5
    num_flowers = random.randint(3, 6)
    for f in range(num_flowers):
        f_offset = Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(0.02, 0.1)))
        f_center = pos + f_offset
        f_rot = Euler((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, 2 * math.pi))).to_matrix().to_4x4()
        center_v = bm.verts.new(f_center)
        
        for i in range(num_petals):
            a1 = i * (2 * math.pi / num_petals) - 0.3
            a2 = i * (2 * math.pi / num_petals) + 0.3
            r = 0.12 * scale
            p1 = f_center + f_rot @ Vector((math.cos(a1) * r * 0.4, math.sin(a1) * r * 0.4, 0.02))
            p2 = f_center + f_rot @ Vector((math.cos((a1+a2)/2) * r, math.sin((a1+a2)/2) * r, 0.04))
            p3 = f_center + f_rot @ Vector((math.cos(a2) * r * 0.4, math.sin(a2) * r * 0.4, 0.02))
            
            v1, v2, v3 = bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(p3)
            face = bm.faces.new([center_v, v1, v2, v3])
            face.material_index = 2 # Flower pink material
            face.smooth = True

# Leaves on branch endpoints
for pos, direction in foliage_anchors:
    for _ in range(6):
        c_pos = pos + Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(0.0, 0.4)))
        add_leaf_cluster(bm_foliage, c_pos, scale=1.1)

# Dense canopy fill over the entire top volume to hide bare top branches
num_canopy_fill = 750
for _ in range(num_canopy_fill):
    angle = random.uniform(0, 2 * math.pi)
    r_max = 2.8 + 0.4 * math.sin(3 * angle) + random.uniform(-0.3, 0.3)
    r = (random.uniform(0.05, 1.0) ** 0.5) * r_max
    z = random.uniform(1.2, 2.3) - (r / r_max) * 0.4
    
    pos = Vector((math.cos(angle) * r, math.sin(angle) * r, z))
    add_leaf_cluster(bm_foliage, pos, scale=random.uniform(0.9, 1.3))
    
    # Scattered pink flowers near upper canopy surface
    if z > 1.35 and random.random() < 0.28:
        add_flower_cluster(bm_foliage, pos + Vector((0, 0, 0.08)), scale=random.uniform(0.8, 1.2))

bm_foliage.to_mesh(foliage_mesh)
bm_foliage.free()

# Combine trunk and foliage into a single mesh object
bpy.ops.object.select_all(action='DESELECT')
trunk_obj.select_set(True)
foliage_obj.select_set(True)
bpy.context.view_layer.objects.active = foliage_obj
bpy.ops.object.join()