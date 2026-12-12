import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, noise

# Clear existing scene objects and data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images, bpy.data.curves]:
    for item in collection:
        collection.remove(item)

# Seed for reproducible organic branching structure
random.seed(101)

def custom_noise_3d(p, octaves=3, roughness=0.5, lacunarity=2.0):
    val = 0.0
    amp = 1.0
    freq = 1.0
    for _ in range(octaves):
        val += noise.noise(p * freq) * amp
        amp *= roughness
        freq *= lacunarity
    return val

# Build branching skeleton using curve splines
all_branches = []

def generate_branch_points(start_pos, dir_vec, length, start_r, end_r, depth, max_depth):
    num_pts = 6
    pts = []
    radii = []
    curr_pos = start_pos.copy()
    dir_vec = dir_vec.normalized()
    
    for i in range(num_pts):
        t = i / (num_pts - 1)
        r = start_r + (end_r - start_r) * t
        
        # Outward horizontal radial push
        horiz = Vector((curr_pos.x, curr_pos.y, 0))
        if horiz.length > 0.001:
            horiz.normalize()
        else:
            horiz = Vector((1, 0, 0))
            
        growth_dir = (dir_vec * 0.58 + horiz * 0.32 + Vector((0, 0, 0.20))).normalized()
        jitter = Vector((
            random.uniform(-0.06, 0.06),
            random.uniform(-0.06, 0.06),
            random.uniform(-0.02, 0.05)
        ))
        
        step_dir = (growth_dir + jitter).normalized()
        if i > 0:
            curr_pos = curr_pos + step_dir * (length / (num_pts - 1))
            
        pts.append(curr_pos.copy())
        radii.append(r)
        
    all_branches.append((pts, radii))
    
    if depth < max_depth:
        num_splits = random.choice([2, 3]) if depth > 1 else random.choice([3, 4])
        base_angle = random.uniform(0, 2 * math.pi)
        
        for k in range(num_splits):
            angle = base_angle + k * (2 * math.pi / num_splits) + random.uniform(-0.3, 0.3)
            out_dir = Vector((math.cos(angle), math.sin(angle), random.uniform(0.35, 0.85))).normalized()
            child_dir = (dir_vec * 0.35 + out_dir * 0.65).normalized()
            
            split_idx = random.choice([num_pts - 2, num_pts - 1])
            split_pos = pts[split_idx]
            split_r = radii[split_idx] * 0.85
            
            generate_branch_points(
                split_pos, child_dir,
                length * random.uniform(0.72, 0.86),
                split_r, split_r * 0.58,
                depth + 1, max_depth
            )

# Create base trunk and primary main branches
root_pos = Vector((0, 0, 0))
trunk_top = Vector((0, 0, 0.22))
all_branches.append(([root_pos, Vector((0, 0, 0.10)), trunk_top], [0.16, 0.15, 0.14]))

num_primaries = 7
for i in range(num_primaries):
    angle = i * (2 * math.pi / num_primaries) + random.uniform(-0.15, 0.15)
    tilt = random.uniform(0.5, 0.8)
    p_dir = Vector((math.cos(angle) * tilt, math.sin(angle) * tilt, random.uniform(0.4, 0.7))).normalized()
    generate_branch_points(
        trunk_top, p_dir,
        length=0.48, start_r=0.12, end_r=0.08,
        depth=1, max_depth=4
    )

# Create Curve Data Block
curve_data = bpy.data.curves.new('CoralCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 5

for pts, radii in all_branches:
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for i, (pt, r) in enumerate(zip(pts, radii)):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[i].radius = r

coral_obj = bpy.data.objects.new('Coral', curve_data)
bpy.context.collection.objects.link(coral_obj)
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

# Convert Curve to Base Mesh
bpy.ops.object.convert(target='MESH')

# Apply Voxel Remesh to seamlessly merge overlapping branch geometry
remesh_mod = coral_obj.modifiers.new(name="Remesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.016
remesh_mod.adaptivity = 0.0

subsurf_mod = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 1

depsgraph = bpy.context.evaluated_depsgraph_get()
obj_eval = coral_obj.evaluated_get(depsgraph)
mesh_eval = obj_eval.to_mesh()
new_mesh = mesh_eval.copy()

coral_obj.modifiers.clear()
coral_obj.data = new_mesh
obj_eval.to_mesh_clear()

# Enable Smooth Shading
for p in coral_obj.data.polygons:
    p.use_smooth = True

# Granular Surface Noise Displacement using BMesh
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.normal_update()

for v in bm.verts:
    p = v.co
    n = v.normal
    
    n_large = custom_noise_3d(p * 2.8, octaves=2)
    n_med   = custom_noise_3d(p * 8.5, octaves=2)
    n_fine  = custom_noise_3d(p * 36.0, octaves=2)
    
    fade = min(1.0, max(0.0, (p.z - 0.02) / 0.15))
    disp = (n_large * 0.024 + n_med * 0.011 + n_fine * 0.004) * fade
    v.co += n * disp

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# Construct Corallite Polyp Prototype Mesh
def create_polyp_mesh():
    bm_p = bmesh.new()
    seg = 6
    r_outer = 0.016
    r_inner = 0.008
    h = 0.009
    
    base = [bm_p.verts.new(Vector((r_outer*math.cos(2*math.pi*i/seg), r_outer*math.sin(2*math.pi*i/seg), 0))) for i in range(seg)]
    rim = [bm_p.verts.new(Vector((r_outer*1.15*math.cos(2*math.pi*i/seg), r_outer*1.15*math.sin(2*math.pi*i/seg), h))) for i in range(seg)]
    pit = [bm_p.verts.new(Vector((r_inner*math.cos(2*math.pi*i/seg), r_inner*math.sin(2*math.pi*i/seg), h*0.35))) for i in range(seg)]
    center = bm_p.verts.new(Vector((0, 0, 0)))
    
    for i in range(seg):
        ni = (i + 1) % seg
        bm_p.faces.new([base[i], base[ni], rim[ni], rim[i]])
        bm_p.faces.new([rim[i], rim[ni], pit[ni], pit[i]])
        bm_p.faces.new([pit[i], pit[ni], center])
        
    bm_p.normal_update()
    m = bpy.data.meshes.new("PolypProto")
    bm_p.to_mesh(m)
    bm_p.free()
    return m

polyp_mesh = create_polyp_mesh()

# Scatter Polyp Bumps onto Coral Surface
bm_coral = bmesh.new()
bm_coral.from_mesh(coral_obj.data)
bm_coral.faces.ensure_lookup_table()

bm_polyp = bmesh.new()
bm_polyp.from_mesh(polyp_mesh)

candidate_faces = [f for f in bm_coral.faces if f.center.z > 0.06]
random.shuffle(candidate_faces)
selected_faces = candidate_faces[:min(500, len(candidate_faces) // 3)]

for f in selected_faces:
    center = f.center
    normal = f.normal.normalized()
    
    rot = Vector((0, 0, 1)).rotation_difference(normal).to_matrix().to_4x4()
    spin = Matrix.Rotation(random.uniform(0, 2*math.pi), 4, normal)
    scale = Matrix.Scale(random.uniform(0.7, 1.25), 4)
    trans = Matrix.Translation(center) @ spin @ rot @ scale
    
    temp_v = [bm_coral.verts.new(trans @ v.co) for v in bm_polyp.verts]
    bm_polyp.faces.ensure_lookup_table()
    for pf in bm_polyp.faces:
        bm_coral.faces.new([temp_v[v.index] for v in pf.verts])

bm_coral.to_mesh(coral_obj.data)
bm_coral.free()
bm_polyp.free()
bpy.data.meshes.remove(polyp_mesh)
coral_obj.data.update()

for p in coral_obj.data.polygons:
    p.use_smooth = True

# Generate Procedural Vertex Color Gradient (Sandy Beige -> Warm Pink-Salmon -> Bright Coral Tips)
mesh = coral_obj.data
color_layer = mesh.color_attributes.new(name="CoralColor", type='FLOAT_COLOR', domain='POINT')

z_coords = [v.co.z for v in mesh.vertices]
min_z, max_z = min(z_coords), max(z_coords)
z_range = max(0.001, max_z - min_z)

for i, v in enumerate(mesh.vertices):
    p = v.co
    norm_z = (p.z - min_z) / z_range
    rad_dist = math.sqrt(p.x**2 + p.y**2)
    
    c_noise = custom_noise_3d(p * 5.0, octaves=2) * 0.12
    blend = min(1.0, max(0.0, norm_z * 0.65 + (rad_dist / 0.75) * 0.35 + c_noise))
    
    if blend < 0.30:
        # Sandy beige base
        t = blend / 0.30
        r = 0.85 + t * 0.05
        g = 0.73 - t * 0.13
        b = 0.58 - t * 0.13
    elif blend < 0.72:
        # Warm pink-salmon mid-branches
        t = (blend - 0.30) / 0.42
        r = 0.90 + t * 0.04
        g = 0.60 - t * 0.10
        b = 0.45 + t * 0.03
    else:
        # Bright coral-pink tips
        t = (blend - 0.72) / 0.28
        r = 0.94 + t * 0.03
        g = 0.50 + t * 0.08
        b = 0.48 + t * 0.04
        
    color_layer.data[i].color = (r, g, b, 1.0)

# Procedural Material setup
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new('ShaderNodeOutputMaterial')
node_out.location = (400, 0)

node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
node_bsdf.location = (0, 0)

node_attr = nodes.new('ShaderNodeAttribute')
node_attr.attribute_name = "CoralColor"
node_attr.location = (-300, 100)

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.25
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.25

if 'Subsurface Color' in node_bsdf.inputs:
    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Subsurface Color'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.68

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

coral_obj.data.materials.append(mat)

# Align Object Base to Origin Z=0
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj

bbox = [coral_obj.matrix_world @ Vector(corner) for corner in coral_obj.bound_box]
min_z = min(c.z for c in bbox)
coral_obj.location.z -= min_z
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
