import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Clear default scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Seed for reproducible organic branching structure
random.seed(101)

branches = []

# Central Base / Stem
trunk = []
n_trunk = 6
for i in range(n_trunk):
    t = i / (n_trunk - 1)
    z = t * 0.65
    r = 0.68 * (1.0 - 0.22 * t)
    trunk.append((Vector((0, 0, z)), r))
branches.append(trunk)

trunk_top = trunk[-1][0]

# Level 1 Main Trunks (spreading outward and upward)
num_l1 = 7
for i in range(num_l1):
    angle = (i / num_l1) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
    pitch = random.uniform(math.radians(35), math.radians(52))

    dir_v = Vector((
        math.cos(angle) * math.sin(pitch),
        math.sin(angle) * math.sin(pitch),
        math.cos(pitch)
    )).normalized()

    l1_pts = []
    l1_len = random.uniform(1.3, 1.7)
    steps = 7
    curr_pos = trunk_top.copy()
    curr_dir = dir_v.copy()

    for s in range(steps):
        t = s / (steps - 1)
        curr_dir = (curr_dir + Vector((0, 0, 0.18 * t))).normalized()
        step_len = (l1_len / steps) * random.uniform(0.9, 1.1)
        jitter = Vector((
            random.uniform(-1, 1),
            random.uniform(-1, 1),
            random.uniform(-0.5, 0.5)
        )) * 0.03
        curr_pos = curr_pos + curr_dir * step_len + jitter
        r = 0.48 * (1.0 - 0.35 * t)
        l1_pts.append((curr_pos.copy(), r))

    branches.append(l1_pts)

    # Level 2 Sub-branches
    l1_top = l1_pts[-1][0]
    l1_dir = (l1_pts[-1][0] - l1_pts[-3][0]).normalized()

    num_l2 = random.randint(2, 4)
    for j in range(num_l2):
        spread = random.uniform(math.radians(22), math.radians(42))
        rot_a = (Quaternion(l1_dir, (j / num_l2) * 2.0 * math.pi + random.uniform(-0.3, 0.3)) * Vector((1, 0, 0))).normalized()
        l2_dir = (Quaternion(rot_a, spread) * l1_dir).normalized()
        l2_dir.z = max(l2_dir.z, 0.25)
        l2_dir.normalize()

        l2_pts = []
        l2_len = random.uniform(0.9, 1.4)
        steps2 = 6
        c_pos = l1_top.copy()
        c_dir = l2_dir.copy()

        for s2 in range(steps2):
            t2 = s2 / (steps2 - 1)
            c_dir = (c_dir + Vector((0, 0, 0.22 * t2))).normalized()
            step_len2 = (l2_len / steps2) * random.uniform(0.9, 1.1)
            c_pos = c_pos + c_dir * step_len2
            r2 = 0.34 * (1.0 - 0.38 * t2)
            l2_pts.append((c_pos.copy(), r2))

        branches.append(l2_pts)

        # Level 3 Finger-like Tips
        if random.random() < 0.85:
            l2_top = l2_pts[-1][0]
            l2_end_dir = (l2_pts[-1][0] - l2_pts[-2][0]).normalized()
            num_l3 = random.randint(2, 3)

            for k in range(num_l3):
                t_spread = random.uniform(math.radians(16), math.radians(32))
                t_rot_a = (Quaternion(l2_end_dir, (k / num_l3) * 2.0 * math.pi + random.uniform(-0.2, 0.2)) * Vector((1, 0, 0))).normalized()
                l3_dir = (Quaternion(t_rot_a, t_spread) * l2_end_dir).normalized()
                l3_dir.z = max(l3_dir.z, 0.35)
                l3_dir.normalize()

                l3_pts = []
                l3_len = random.uniform(0.6, 1.0)
                steps3 = 5
                c_pos3 = l2_top.copy()

                for s3 in range(steps3):
                    t3 = s3 / (steps3 - 1)
                    c_pos3 = c_pos3 + l3_dir * (l3_len / steps3)
                    r3 = 0.24 * math.cos(t3 * math.pi * 0.48)
                    l3_pts.append((c_pos3.copy(), max(r3, 0.09)))

                branches.append(l3_pts)

# Construct 3D curve skeleton with tapered radii
curve_data = bpy.data.curves.new('CoralSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 6
curve_data.use_fill_caps = True

for br in branches:
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(br) - 1)
    for idx, (pos, rad) in enumerate(br):
        pt = spline.points[idx]
        pt.co = (pos.x, pos.y, pos.z, 1.0)
        pt.radius = rad

coral_obj = bpy.data.objects.new('CoralBranchMesh', curve_data)
bpy.context.collection.objects.link(coral_obj)

bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj

# Convert curve structure to solid mesh
bpy.ops.object.convert(target='MESH')

# Voxel remesh to seamlessly fuse branch intersections
coral_obj.data.remesh_voxel_size = 0.038
coral_obj.data.remesh_mode = 'VOXEL'
bpy.ops.object.voxel_remesh()

# Add fine organic displacement surface texture
disp_mod = coral_obj.modifiers.new(name='CoralRoughness', type='DISPLACE')
tex = bpy.data.textures.new('VoronoiGranular', type='VORONOI')
tex.noise_scale = 0.08
tex.intensity = 0.9
tex.distance_metric = 'ACTUAL'
disp_mod.texture = tex
disp_mod.strength = 0.03
disp_mod.mid_level = 0.5
bpy.ops.object.modifier_apply(modifier=disp_mod.name)

# Generate dense polyp bump geometry over branch surfaces
bm_coral = bmesh.new()
bm_coral.from_mesh(coral_obj.data)
bm_coral.faces.ensure_lookup_table()

eligible_faces = [
    f for f in bm_coral.faces 
    if f.calc_center_median().z > 0.12 and f.normal.z > -0.65
]

sample_count = min(3600, len(eligible_faces))
sampled_faces = random.sample(eligible_faces, sample_count)

polyp_mesh = bpy.data.meshes.new('Polyps')
bm_polyps = bmesh.new()

# Cup-shaped polyp corallite template
template_v = []
for a in range(6):
    ang = a * math.pi / 3.0
    template_v.append(Vector((0.038 * math.cos(ang), 0.038 * math.sin(ang), 0.0)))
for a in range(6):
    ang = a * math.pi / 3.0
    template_v.append(Vector((0.032 * math.cos(ang), 0.032 * math.sin(ang), 0.025)))
template_v.append(Vector((0.0, 0.0, 0.008)))

template_f = []
for i in range(6):
    inext = (i + 1) % 6
    template_f.append((i, inext, inext + 6, i + 6))
    template_f.append((i + 6, inext + 6, 12))

for face in sampled_faces:
    center = face.calc_center_median()
    norm = face.normal.normalized()

    rot_q = Vector((0, 0, 1)).rotation_difference(norm)
    sc = random.uniform(0.75, 1.25)
    spin_q = Quaternion(norm, random.uniform(0, 2.0 * math.pi))
    final_rot = spin_q @ rot_q

    mat_trans = (
        Matrix.Translation(center)
        * final_rot.to_matrix().to_4x4()
        * Matrix.Scale(sc, 4)
    )

    v_added = []
    for tv in template_v:
        v_added.append(bm_polyps.verts.new(mat_trans @ tv))

    for tf in template_f:
        try:
            bm_polyps.faces.new([v_added[vi] for vi in tf])
        except ValueError:
            pass

bm_polyps.to_mesh(polyp_mesh)
bm_polyps.free()
bm_coral.free()

polyp_obj = bpy.data.objects.new('PolypBumps', polyp_mesh)
bpy.context.collection.objects.link(polyp_obj)

# Join polyp bumps into main coral mesh
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
polyp_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj
bpy.ops.object.join()

bpy.ops.object.shade_smooth()

# Create material with warm pink-salmon to sandy beige depth variation
mat = bpy.data.materials.new(name='CoralMaterial')
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

out_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

geom = nodes.new(type='ShaderNodeNewGeometry')
sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
map_range = nodes.new(type='ShaderNodeMapRange')
c_ramp = nodes.new(type='ShaderNodeValToRGB')

links.new(geom.outputs['Position'], sep_xyz.inputs['Vector'])
links.new(sep_xyz.outputs['Z'], map_range.inputs['Value'])

map_range.inputs['From Min'].default_value = 0.0
map_range.inputs['From Max'].default_value = 3.5
map_range.inputs['To Min'].default_value = 0.0
map_range.inputs['To Max'].default_value = 1.0

links.new(map_range.outputs['Result'], c_ramp.inputs['Fac'])

# Set color gradient (Deep salmon base -> Warm pink mid -> Sandy beige tips)
c_ramp.color_ramp.elements[0].position = 0.0
c_ramp.color_ramp.elements[0].color = (0.82, 0.44, 0.39, 1.0)

mid_elem = c_ramp.color_ramp.elements.new(0.48)
mid_elem.color = (0.92, 0.58, 0.51, 1.0)

c_ramp.color_ramp.elements[1].position = 1.0
c_ramp.color_ramp.elements[1].color = (0.91, 0.82, 0.70, 1.0)

links.new(c_ramp.outputs['Color'], bsdf.inputs['Base Color'])

if 'Roughness' in bsdf.inputs:
    bsdf.inputs['Roughness'].default_value = 0.7
if 'Subsurface Weight' in bsdf.inputs:
    bsdf.inputs['Subsurface Weight'].default_value = 0.25
elif 'Subsurface' in bsdf.inputs:
    bsdf.inputs['Subsurface'].default_value = 0.25

coral_obj.data.materials.append(mat)
coral_obj.location = (0, 0, 0)