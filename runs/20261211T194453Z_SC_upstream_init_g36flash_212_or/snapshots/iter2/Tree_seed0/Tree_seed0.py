import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Clear existing scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

# --- LIGHTING & ENVIRONMENT ---
sun_data = bpy.data.lights.new(name="SunLight", type='SUN')
sun_data.energy = 4.5
sun_data.color = (1.0, 0.96, 0.90)
sun_obj = bpy.data.objects.new(name="SunLight", object_data=sun_data)
bpy.context.collection.objects.link(sun_obj)
sun_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(35))

fill_data = bpy.data.lights.new(name="FillLight", type='SUN')
fill_data.energy = 2.0
fill_data.color = (0.75, 0.85, 1.0)
fill_obj = bpy.data.objects.new(name="FillLight", object_data=fill_data)
bpy.context.collection.objects.link(fill_obj)
fill_obj.rotation_euler = (math.radians(-50), math.radians(-30), math.radians(200))

# --- MATERIALS ---
def create_mat(name, color, roughness=0.5, emission=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Emission Color' in bsdf.inputs and emission > 0:
            bsdf.inputs['Emission Color'].default_value = color
            bsdf.inputs['Emission Strength'].default_value = emission
    return mat

bark_mat = create_mat("BarkMat", (0.24, 0.13, 0.07, 1.0), roughness=0.85)
leaf_mat1 = create_mat("LeafMat1", (0.15, 0.48, 0.10, 1.0), roughness=0.4)
leaf_mat2 = create_mat("LeafMat2", (0.28, 0.60, 0.14, 1.0), roughness=0.35)
flower_mat = create_mat("FlowerMat", (1.0, 0.3, 0.65, 1.0), roughness=0.3, emission=0.25)

# --- BRANCH & TRUNK GENERATION ---
curve_data = bpy.data.curves.new('TreeSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 6

foliage_nodes = []

def add_gnarled_spline(curve_data, pts, radii):
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for i, (p, r) in enumerate(zip(pts, radii)):
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
        spline.points[i].radius = r

# Short, thick trunk base with root flares
trunk_pts = [
    Vector((0, 0, 0)),
    Vector((0.05, -0.05, 0.5)),
    Vector((-0.08, 0.08, 1.1)),
    Vector((0, 0, 1.6))
]
trunk_radii = [0.85, 0.65, 0.52, 0.42]
add_gnarled_spline(curve_data, trunk_pts, trunk_radii)

# Major gnarled boughs branching outwards
num_boughs = 5
for i in range(num_boughs):
    angle = i * (2 * math.pi / num_boughs) + random.uniform(-0.25, 0.25)
    length = random.uniform(1.8, 2.4)
    dir_vec = Vector((math.cos(angle), math.sin(angle), random.uniform(0.1, 0.35))).normalized()
    
    # Generate 4-stage gnarled path
    p0 = trunk_pts[-1]
    p1 = p0 + dir_vec * (length * 0.35) + Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(-0.1, 0.15)))
    p2 = p1 + dir_vec * (length * 0.4) + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.1)))
    p3 = p2 + dir_vec * (length * 0.35) + Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0.0, 0.2)))
    
    bough_pts = [p0, p1, p2, p3]
    bough_radii = [0.4, 0.3, 0.2, 0.1]
    add_gnarled_spline(curve_data, bough_pts, bough_radii)
    
    foliage_nodes.append(p2)
    foliage_nodes.append(p3)
    
    # Sub-branches
    for sub_i in range(2):
        sub_dir = (dir_vec + Vector((random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), random.uniform(0.1, 0.4)))).normalized()
        sp0 = p2
        sp1 = sp0 + sub_dir * random.uniform(0.8, 1.3)
        add_gnarled_spline(curve_data, [sp0, sp1], [0.18, 0.06])
        foliage_nodes.append(sp1)

# Convert trunk/branches curve to mesh
trunk_obj = bpy.data.objects.new("TrunkMesh", curve_data)
bpy.context.collection.objects.link(trunk_obj)
bpy.context.view_layer.objects.active = trunk_obj
trunk_obj.select_set(True)
bpy.ops.object.convert(target='MESH')
trunk_obj.data.materials.append(bark_mat)
for p in trunk_obj.data.polygons:
    p.use_smooth = True

# --- FOLIAGE & FLOWER GENERATION ---
foliage_mesh = bpy.data.meshes.new("FoliageMesh")
foliage_obj = bpy.data.objects.new("TreeFoliage", foliage_mesh)
bpy.context.collection.objects.link(foliage_obj)
foliage_obj.data.materials.append(leaf_mat1)
foliage_obj.data.materials.append(leaf_mat2)
foliage_obj.data.materials.append(flower_mat)

bm = bmesh.new()

def build_broad_leaf(bm, pos, rot_euler, scale, mat_idx):
    rot_mat = rot_euler.to_matrix().to_4x4()
    trans_mat = Matrix.Translation(pos)
    scale_mat = Matrix.Scale(scale, 4)
    mat = trans_mat @ rot_mat @ scale_mat
    
    # Shaped folded broadleaf
    v0 = bm.verts.new(mat @ Vector((0, 0, 0)))
    v1 = bm.verts.new(mat @ Vector((-0.18, 0.2, 0.05)))
    v2 = bm.verts.new(mat @ Vector((0.18, 0.2, 0.05)))
    v3 = bm.verts.new(mat @ Vector((0, 0.48, 0.02)))
    
    f1 = bm.faces.new([v0, v1, v3])
    f2 = bm.faces.new([v0, v3, v2])
    f1.material_index = mat_idx
    f2.material_index = mat_idx
    f1.smooth = True
    f2.smooth = True

def build_flower_cluster(bm, pos, scale):
    # Distinct pink flower blossom with 5 distinct petals + central core
    num_petals = 5
    num_blossoms = random.randint(3, 5)
    for _ in range(num_blossoms):
        b_offset = Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(0.02, 0.12))) * scale
        b_center = pos + b_offset
        rot = Euler((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, 2 * math.pi))).to_matrix().to_4x4()
        
        center_v = bm.verts.new(b_center + Vector((0, 0, 0.02)))
        for i in range(num_petals):
            a1 = i * (2 * math.pi / num_petals) - 0.35
            a2 = i * (2 * math.pi / num_petals) + 0.35
            r = 0.16 * scale
            
            p1 = b_center + rot @ Vector((math.cos(a1) * r * 0.4, math.sin(a1) * r * 0.4, 0.01))
            p2 = b_center + rot @ Vector((math.cos((a1 + a2)/2) * r, math.sin((a1 + a2)/2) * r, 0.05))
            p3 = b_center + rot @ Vector((math.cos(a2) * r * 0.4, math.sin(a2) * r * 0.4, 0.01))
            
            v1, v2, v3 = bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(p3)
            f = bm.faces.new([center_v, v1, v2, v3])
            f.material_index = 2 # Vibrant pink flower material
            f.smooth = True

# Populate foliage clusters around nodes to form a broad, irregular volumetric crown
for node in foliage_nodes:
    num_leaves = random.randint(35, 50)
    for _ in range(num_leaves):
        offset = Vector((
            random.uniform(-0.7, 0.7),
            random.uniform(-0.7, 0.7),
            random.uniform(-0.3, 0.5)
        ))
        leaf_pos = node + offset
        rot = Euler((
            random.uniform(-0.5, 0.7),
            random.uniform(-0.6, 0.6),
            random.uniform(0, 2 * math.pi)
        ), 'XYZ')
        
        mat_idx = 0 if random.random() > 0.45 else 1
        build_broad_leaf(bm, leaf_pos, rot, scale=random.uniform(0.8, 1.2), mat_idx=mat_idx)
    
    # Scatter prominent pink flower clusters on top of node canopy
    num_flower_spots = random.randint(2, 4)
    for _ in range(num_flower_spots):
        flower_pos = node + Vector((
            random.uniform(-0.5, 0.5),
            random.uniform(-0.5, 0.5),
            random.uniform(0.2, 0.6)
        ))
        build_flower_cluster(bm, flower_pos, scale=random.uniform(1.0, 1.4))

bm.to_mesh(foliage_mesh)
bm.free()

# Combine trunk and foliage into one single mesh object
bpy.ops.object.select_all(action='DESELECT')
trunk_obj.select_set(True)
foliage_obj.select_set(True)
bpy.context.view_layer.objects.active = foliage_obj
bpy.ops.object.join()

foliage_obj.name = "BroadleafTree"