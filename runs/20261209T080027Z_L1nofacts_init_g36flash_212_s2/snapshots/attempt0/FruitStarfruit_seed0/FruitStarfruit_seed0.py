import bpy
import math
import random
from mathutils import Vector

# Clear existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 72         # Longitudinal resolution
N_SEGS = 80          # Radial resolution (5 lobes * 16 segments)
LENGTH = 0.135       # Total length along Z axis (13.5 cm)
R_MAX = 0.045        # Maximum outer radius (4.5 cm)
R_MIN_RATIO = 0.46   # Depth of inner valleys relative to outer peaks
TWIST = math.radians(12) # Subtle organic spiral twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []
weights = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem cavity
    z_raw = (u - 0.5) * LENGTH

    # Radius profile envelope along height
    if u < 0.05:
        # Bottom rounded tip transition
        t = u / 0.05
        r_env = math.sin(t * math.pi / 2.0) * 0.22
        z_pos = z_raw
    elif u > 0.92:
        # Top stem cavity transition (taper + dip inward)
        t = (u - 0.92) / 0.08
        r_env = (1.0 - t * 0.65) * 0.72
        z_pos = z_raw - 0.007 * math.sin(t * math.pi) - 0.004 * t
    else:
        # Main body plump envelope (max width near upper-middle u=0.45)
        t = (u - 0.05) / 0.87
        r_env = math.sin(math.pi * (t ** 0.78))
        z_pos = z_raw

    # Organic subtle axis bend (natural curvature)
    x_off = 0.005 * math.sin(math.pi * u)
    y_off = 0.003 * (1.0 - math.cos(math.pi * u))

    # Twist along length
    twist_angle = (u - 0.5) * TWIST

    ring_idx_list = []
    for j in range(N_SEGS):
        theta_base = (j / N_SEGS) * 2.0 * math.pi
        # Slightly concentrate mesh density around ridge peaks
        theta_mod = theta_base + 0.04 * math.sin(5.0 * theta_base)
        theta = theta_mod + twist_angle

        # 5-Lobe Star Profile Calculation
        lobe_angle = 2.0 * math.pi / 5.0
        phase = math.fmod(theta + math.pi / 5.0, lobe_angle)
        if phase < 0:
            phase += lobe_angle
        phase -= math.pi / 5.0

        x_norm = phase / (math.pi / 5.0)  # Normalized [-1, 1] across lobe width

        # Finely tuned exponent for authentic starfruit lobe shape (sharp crests, wide valleys)
        shape_factor = (1.0 - abs(x_norm) ** 1.45) ** 1.25

        # Rib sharpness modulation along Z
        end_softening = math.sin(math.pi * (u ** 0.8)) ** 0.3 if (0.01 < u < 0.99) else 0.1
        current_min_ratio = R_MIN_RATIO + (1.0 - R_MIN_RATIO) * (1.0 - end_softening) * 0.28

        r_local = R_MAX * r_env * (current_min_ratio + (1.0 - current_min_ratio) * shape_factor)

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_pos

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring_idx_list.append(idx)

        # Weight for green ridge highlight (1.0 at crests, 0.0 in valleys)
        weight = (shape_factor ** 2.2) * (0.25 + 0.75 * math.sin(math.pi * u))
        weights.append(weight)

    grid_indices.append(ring_idx_list)

# Generate Quad Faces between rings
for i in range(N_RINGS):
    r1 = grid_indices[i]
    r2 = grid_indices[i + 1]
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        v1 = r1[j]
        v2 = r1[j_next]
        v3 = r2[j_next]
        v4 = r2[j]
        faces.append((v1, v2, v3, v4))

# Bottom tip cap face fan
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.002)
bot_idx = len(vertices)
vertices.append(bot_center)
weights.append(0.0)
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[j_next], r0[j]))

# Top cavity center face fan
top_center = (0.005, 0.003, 0.5 * LENGTH - 0.011)
top_idx = len(vertices)
vertices.append(top_center)
weights.append(0.0)
r_top = grid_indices[N_RINGS]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((top_idx, r_top[j], r_top[j_next]))

# Create Body Mesh Object
fruit_mesh = bpy.data.meshes.new("Starfruit_Body_Mesh")
fruit_mesh.from_pydata(vertices, [], faces)
fruit_mesh.update()

fruit_obj = bpy.data.objects.new("Starfruit", fruit_mesh)
bpy.context.collection.objects.link(fruit_obj)

# Store Ridge Highlight Weight in Color Attribute
color_attr = fruit_mesh.color_attributes.new(
    name="RidgeHighlight",
    type='FLOAT_COLOR',
    domain='POINT'
)
for i, w in enumerate(weights):
    color_attr.data[i].color = (w, w, w, 1.0)

# ---------------------------------------------------------
# BUILD STEM AND CALYX (SEPAL) GEOMETRY
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 10
stem_length = 0.020
stem_base_z = 0.5 * LENGTH - 0.010
stem_r_base = 0.0035
stem_r_top = 0.0020

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sz = stem_base_z + st * stem_length
    sx = 0.005 + 0.004 * (st ** 1.3)
    sy = 0.003 + 0.002 * math.sin(st * math.pi)
    sr = stem_r_base * (1.0 - 0.38 * st)

    ring_v = []
    for s_j in range(stem_segs):
        s_angle = (s_j / stem_segs) * 2.0 * math.pi + st * 0.4
        px = sx + sr * math.cos(s_angle)
        py = sy + sr * math.sin(s_angle)
        pz = sz
        idx = len(stem_verts)
        stem_verts.append((px, py, pz))
        ring_v.append(idx)
    stem_grid.append(ring_v)

# Stem ring faces
for s_i in range(stem_rings):
    for s_j in range(stem_segs):
        s_jn = (s_j + 1) % stem_segs
        stem_faces.append((
            stem_grid[s_i][s_j],
            stem_grid[s_i][s_jn],
            stem_grid[s_i + 1][s_jn],
            stem_grid[s_i + 1][s_j]
        ))

# Top cap of stem
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (0.009, 0.005, stem_base_z + stem_length)
top_stem_idx = len(stem_verts)
stem_verts.append(stem_top_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((top_stem_idx, top_stem_ring[s_j], top_stem_ring[s_jn]))

# Add 5 small Sepal Leaves radiating around stem base
sepal_count = 5
sepal_radius = 0.008
for sep_i in range(sepal_count):
    sep_angle = sep_i * (2.0 * math.pi / 5.0) + 0.3
    tx = 0.005 + sepal_radius * math.cos(sep_angle)
    ty = 0.003 + sepal_radius * math.sin(sep_angle)
    tz = stem_base_z + 0.0025
    tip_idx = len(stem_verts)
    stem_verts.append((tx, ty, tz))

    b1_idx = stem_grid[0][int((sep_i / 5.0) * stem_segs) % stem_segs]
    b2_idx = stem_grid[0][(int((sep_i / 5.0) * stem_segs) + 2) % stem_segs]
    stem_faces.append((b1_idx, b2_idx, tip_idx))

stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# ---------------------------------------------------------
# PROCEDURAL MATERIALS SETUP
# ---------------------------------------------------------
# 1. Starfruit Skin Material
mat_fruit = bpy.data.materials.new(name="Starfruit_Skin")
mat_fruit.use_nodes = True
nodes_f = mat_fruit.node_tree.nodes
links_f = mat_fruit.node_tree.links
nodes_f.clear()

output_f = nodes_f.new(type='ShaderNodeOutputMaterial')
bsdf_f = nodes_f.new(type='ShaderNodeBsdfPrincipled')
attr_f = nodes_f.new(type='ShaderNodeAttribute')
ramp_f = nodes_f.new(type='ShaderNodeValToRGB')
noise_f = nodes_f.new(type='ShaderNodeTexNoise')
bump_f = nodes_f.new(type='ShaderNodeBump')

attr_f.attribute_name = "RidgeHighlight"

# Color Ramp: Valley Cream Yellow -> Body Fresh Yellow -> Ridge Leaf Green
ramp_f.color_ramp.elements[0].position = 0.0
ramp_f.color_ramp.elements[0].color = (0.86, 0.88, 0.42, 1.0)  # Pale cream yellow

elem_mid = ramp_f.color_ramp.elements.new(0.40)
elem_mid.color = (0.78, 0.84, 0.16, 1.0)  # Waxy carambola yellow

ramp_f.color_ramp.elements[-1].position = 0.80
ramp_f.color_ramp.elements[-1].color = (0.28, 0.62, 0.08, 1.0)  # Green ridge highlight

links_f.new(attr_f.outputs['Color'], ramp_f.inputs['Fac'])
links_f.new(ramp_f.outputs['Color'], bsdf_f.inputs['Base Color'])

# Material Surface Properties (Subsurface & Glossy Waxy Sheen)
if 'Subsurface Weight' in bsdf_f.inputs:
    bsdf_f.inputs['Subsurface Weight'].default_value = 0.18
    bsdf_f.inputs['Subsurface Radius'].default_value = (0.06, 0.06, 0.02)
    bsdf_f.inputs['Subsurface Color'].default_value = (0.82, 0.85, 0.25, 1.0)

bsdf_f.inputs['Roughness'].default_value = 0.20
if 'Coat Weight' in bsdf_f.inputs:
    bsdf_f.inputs['Coat Weight'].default_value = 0.40
    bsdf_f.inputs['Coat Roughness'].default_value = 0.12

# Subtle surface texture noise
noise_f.inputs['Scale'].default_value = 140.0
noise_f.inputs['Detail'].default_value = 3.0
bump_f.inputs['Strength'].default_value = 0.015
links_f.new(noise_f.outputs['Fac'], bump_f.inputs['Height'])
links_f.new(bump_f.outputs['Normal'], bsdf_f.inputs['Normal'])

links_f.new(bsdf_f.outputs['BSDF'], output_f.inputs['Surface'])

# 2. Stem Material
mat_stem = bpy.data.materials.new(name="Starfruit_Stem")
mat_stem.use_nodes = True
nodes_s = mat_stem.node_tree.nodes
links_s = mat_stem.node_tree.links
nodes_s.clear()

output_s = nodes_s.new(type='ShaderNodeOutputMaterial')
bsdf_s = nodes_s.new(type='ShaderNodeBsdfPrincipled')
noise_s = nodes_s.new(type='ShaderNodeTexNoise')
bump_s = nodes_s.new(type='ShaderNodeBump')

bsdf_s.inputs['Base Color'].default_value = (0.18, 0.12, 0.06, 1.0)  # Dark woody brown
bsdf_s.inputs['Roughness'].default_value = 0.78

noise_s.inputs['Scale'].default_value = 180.0
bump_s.inputs['Strength'].default_value = 0.06
links_s.new(noise_s.outputs['Fac'], bump_s.inputs['Height'])
links_s.new(bump_s.outputs['Normal'], bsdf_s.inputs['Normal'])

links_s.new(bsdf_s.outputs['BSDF'], output_s.inputs['Surface'])

# Assign Material Slots
fruit_obj.data.materials.append(mat_fruit)
stem_obj.data.materials.append(mat_stem)

# ---------------------------------------------------------
# SMOOTH SHADING, JOIN OBJECTS & ADD SUBDIVISION MODIFIER
# ---------------------------------------------------------
for poly in fruit_mesh.polygons:
    poly.use_smooth = True
for poly in stem_mesh.polygons:
    poly.use_smooth = True

# Join Stem into Main Starfruit Object
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for silky smooth organic geometry
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Subtle aesthetic tilt for presentation
fruit_obj.rotation_euler = (math.radians(18), math.radians(-12), math.radians(25))
fruit_obj.location = (0.0, 0.0, 0.0)