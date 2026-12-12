import math
import random
import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix, Quaternion

# ---------------------------------------------------------
# Clear Scene
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

random.seed(42)

# ---------------------------------------------------------
# Branch Path Generator
# ---------------------------------------------------------
all_branches = []

def smooth_path(pts, iterations=2):
    if len(pts) <= 2:
        return pts
    smoothed = [Vector(p) for p in pts]
    for _ in range(iterations):
        new_pts = [smoothed[0]]
        for j in range(1, len(smoothed) - 1):
            avg = 0.25 * smoothed[j - 1] + 0.5 * smoothed[j] + 0.25 * smoothed[j + 1]
            new_pts.append(avg)
        new_pts.append(smoothed[-1])
        smoothed = new_pts
    return smoothed

def generate_branch(start_pos, start_dir, start_radius, length, level, max_level):
    step_size = 0.016
    n_steps = max(4, int(length / step_size))

    curr_pos = Vector(start_pos)
    curr_dir = Vector(start_dir).normalized()

    pts = [curr_pos.copy()]
    radii = [start_radius]

    tip_radius = max(0.0035, start_radius * 0.20)

    for step in range(1, n_steps + 1):
        t = step / float(n_steps)

        # Organic noise jitter
        jitter = Vector((
            random.uniform(-0.07, 0.07),
            random.uniform(-0.07, 0.07),
            random.uniform(-0.03, 0.06)
        ))

        # Gentle upward curve as branches radiate outwards
        upward_bias = Vector((0, 0, 0.03 * t))

        curr_dir = (curr_dir + jitter + upward_bias).normalized()
        curr_pos = curr_pos + curr_dir * step_size

        r_current = start_radius * ((1.0 - t) ** 0.65) + tip_radius * t

        pts.append(curr_pos.copy())
        radii.append(r_current)

        # Spawn sub-branches
        if level < max_level and 3 < step < (n_steps - 2):
            branch_chance = 0.22 if level == 0 else 0.15
            if random.random() < branch_chance:
                side_angle = math.radians(random.uniform(28, 48))
                rot_axis = Vector((
                    random.uniform(-1, 1),
                    random.uniform(-1, 1),
                    random.uniform(-0.4, 0.4)
                )).normalized()
                if rot_axis.length == 0:
                    rot_axis = Vector((0, 0, 1))

                side_dir = Quaternion(rot_axis, side_angle) @ curr_dir
                side_dir.z = max(side_dir.z, -0.05)

                sub_len = length * random.uniform(0.48, 0.72)
                sub_r = r_current * 0.78
                generate_branch(curr_pos, side_dir, sub_r, sub_len, level + 1, max_level)

    pts_smoothed = smooth_path(pts, iterations=2)
    all_branches.append({'pts': pts_smoothed, 'radii': radii})

# Generate radiating primary branch network
num_primary = 24
for i in range(num_primary):
    azimuth = (2 * math.pi * i / num_primary) + random.uniform(-0.12, 0.12)
    elevation = math.radians(random.uniform(10, 32))

    dir_vec = Vector((
        math.cos(elevation) * math.cos(azimuth),
        math.cos(elevation) * math.sin(azimuth),
        math.sin(elevation)
    )).normalized()

    start_p = Vector((0, 0, 0.02)) + Vector((math.cos(azimuth), math.sin(azimuth), 0)) * 0.025
    main_len = random.uniform(0.35, 0.48)
    main_r = random.uniform(0.022, 0.027)

    generate_branch(start_p, dir_vec, main_r, main_len, level=0, max_level=2)

# ---------------------------------------------------------
# Build Main Branch Mesh from Curves
# ---------------------------------------------------------
curve_data = bpy.data.curves.new(name="TwigCoralCurve", type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 4
curve_data.use_fill_caps = True

for branch in all_branches:
    pts = branch['pts']
    radii = branch['radii']
    if len(pts) < 2:
        continue

    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)

    for i, (pt, r) in enumerate(zip(pts, radii)):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[i].radius = r

branches_obj = bpy.data.objects.new("CoralBranches", curve_data)
bpy.context.collection.objects.link(branches_obj)

bpy.context.view_layer.objects.active = branches_obj
branches_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# ---------------------------------------------------------
# Dense Encrusted Base Mound
# ---------------------------------------------------------
bm_base = bmesh.new()
bmesh.ops.create_icosphere(bm_base, subdivisions=3, radius=0.08)

for v in bm_base.verts:
    v.co.x *= 1.3
    v.co.y *= 1.3
    v.co.z *= 0.5
    v.co.z += 0.02
    disp = mathutils.noise.fractal(v.co * 12.0, 2.0, 2.0, 0.5) * 0.012
    v.co += v.normal * disp

base_mesh = bpy.data.meshes.new("CoralBaseMesh")
bm_base.to_mesh(base_mesh)
bm_base.free()

base_obj = bpy.data.objects.new("CoralBase", base_mesh)
bpy.context.collection.objects.link(base_obj)

# ---------------------------------------------------------
# Polyp Nodules / Corallites Placement
# ---------------------------------------------------------
n_sides = 6
r_base = 0.0018
r_rim = 0.0030
r_inner = 0.0011
h_rim = 0.0035
h_inner = 0.0015

polyp_template_verts = []
polyp_template_faces = []

# Base ring (0..5)
for i in range(n_sides):
    ang = 2 * math.pi * i / n_sides
    polyp_template_verts.append(Vector((r_base * math.cos(ang), r_base * math.sin(ang), 0.0)))

# Outer rim ring (6..11)
for i in range(n_sides):
    ang = 2 * math.pi * i / n_sides
    polyp_template_verts.append(Vector((r_rim * math.cos(ang), r_rim * math.sin(ang), h_rim)))

# Inner cup bottom ring (12..17)
for i in range(n_sides):
    ang = 2 * math.pi * i / n_sides
    polyp_template_verts.append(Vector((r_inner * math.cos(ang), r_inner * math.sin(ang), h_inner)))

for i in range(n_sides):
    i_next = (i + 1) % n_sides
    # Outer wall quad
    polyp_template_faces.append([i, i_next, n_sides + i_next, n_sides + i])
    # Inner cup wall quad
    polyp_template_faces.append([n_sides + i, n_sides + i_next, 2 * n_sides + i_next, 2 * n_sides + i])

# Cup bottom face
polyp_template_faces.append([2 * n_sides + i for i in range(n_sides - 1, -1, -1)])

all_polyp_verts = []
all_polyp_faces = []
vert_offset = 0

for branch in all_branches:
    pts = branch['pts']
    radii = branch['radii']
    n_pts = len(pts)

    if n_pts < 3:
        continue

    for i in range(1, n_pts - 1):
        P = pts[i]
        r = radii[i]

        T = (pts[i + 1] - pts[i - 1]).normalized()

        if abs(T.z) < 0.9:
            U = T.cross(Vector((0, 0, 1))).normalized()
        else:
            U = T.cross(Vector((1, 0, 0))).normalized()
        V = T.cross(U).normalized()

        n_polyps = max(3, int(2 * math.pi * r / 0.0085))
        angle_step = (2 * math.pi) / n_polyps
        angle_offset = random.uniform(0, 2 * math.pi)

        for k in range(n_polyps):
            angle = k * angle_step + angle_offset + random.uniform(-0.1, 0.1)
            N = (math.cos(angle) * U + math.sin(angle) * V).normalized()

            p_pos = P + N * (r * 0.86)
            p_dir = (N + T * 0.28).normalized()

            rot_q = p_dir.to_track_quat('Z', 'Y')
            scale_fac = (r / 0.015) ** 0.5 * random.uniform(0.8, 1.15)
            scale_fac = max(0.45, min(1.25, scale_fac))

            M = Matrix.Translation(p_pos) @ rot_q.to_matrix().to_4x4() @ Matrix.Scale(scale_fac, 4)

            for tv in polyp_template_verts:
                all_polyp_verts.append(M @ tv)

            for tf in polyp_template_faces:
                all_polyp_faces.append([idx + vert_offset for idx in tf])

            vert_offset += len(polyp_template_verts)

polyp_mesh = bpy.data.meshes.new("CoralPolypsMesh")
polyp_mesh.from_pydata(all_polyp_verts, [], all_polyp_faces)
polyp_mesh.update()

polyp_obj = bpy.data.objects.new("CoralPolyps", polyp_mesh)
bpy.context.collection.objects.link(polyp_obj)

# ---------------------------------------------------------
# Join All Parts into Single Coral Object
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
branches_obj.select_set(True)
base_obj.select_set(True)
polyp_obj.select_set(True)
bpy.context.view_layer.objects.active = branches_obj

bpy.ops.object.join()
coral_obj = branches_obj
coral_obj.name = "TwigCoralColony"

# Set smooth shading
if hasattr(coral_obj.data, "shade_smooth"):
    coral_obj.data.shade_smooth()
else:
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True

# Add subtle encrusted displacement modifier for fine surface roughness
disp_mod = coral_obj.modifiers.new(name="EncrustedRoughness", type='DISPLACE')
tex = bpy.data.textures.new(name="CoralCloudNoise", type='CLOUDS')
tex.noise_scale = 0.01
tex.noise_depth = 3
disp_mod.texture = tex
disp_mod.strength = 0.0012

# ---------------------------------------------------------
# Organic Color Gradient Material (Dusty Pink-Beige to Reddish-Brown)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="TwigCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

ramp = nodes.new(type='ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (0.26, 0.07, 0.05, 1.0)  # Dark reddish-brown base

ramp.color_ramp.elements.new(0.35)
ramp.color_ramp.elements[1].color = (0.60, 0.30, 0.24, 1.0)  # Warm terracotta mid

ramp.color_ramp.elements[1].position = 0.72
ramp.color_ramp.elements[2].color = (0.85, 0.59, 0.52, 1.0)  # Dusty pink-beige outer twigs

tex_coord = nodes.new(type='ShaderNodeTexCoord')
mapping = nodes.new(type='ShaderNodeMapping')
mapping.inputs['Scale'].default_value = (2.2, 2.2, 3.8)

vec_len = nodes.new(type='ShaderNodeVectorMath')
vec_len.operation = 'LENGTH'

noise = nodes.new(type='ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 16.0
noise.inputs['Detail'].default_value = 3.0

noise_math = nodes.new(type='ShaderNodeMath')
noise_math.operation = 'MULTIPLY'
noise_math.inputs[1].default_value = 0.12

add_math = nodes.new(type='ShaderNodeMath')
add_math.operation = 'ADD'

links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
links.new(mapping.outputs['Vector'], vec_len.inputs[0])

links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
links.new(noise.outputs['Fac'], noise_math.inputs[0])

links.new(vec_len.outputs['Value'], add_math.inputs[0])
links.new(noise_math.outputs['Value'], add_math.inputs[1])

links.new(add_math.outputs['Value'], ramp.inputs['Fac'])
links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])

bsdf.inputs['Roughness'].default_value = 0.78
if 'Subsurface Weight' in bsdf.inputs:
    bsdf.inputs['Subsurface Weight'].default_value = 0.12

coral_obj.data.materials.append(mat)
coral_obj.location = (0, 0, 0)
