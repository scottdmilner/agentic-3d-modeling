import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

def set_node_input(node, name, value):
    """Safely set shader node input value if socket exists."""
    if name in node.inputs:
        node.inputs[name].default_value = value

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 80          # Longitudinal resolution
N_SEGS = 100          # Radial resolution (5 lobes * 20 segments)
LENGTH = 0.140        # Total length along Z axis (14.0 cm)
R_MAX = 0.048         # Maximum outer wing radius (4.8 cm)
R_MIN_RATIO = 0.36    # Deep valley ratio creating sharp 5-star cross section
TWIST = math.radians(14) # Spiral twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH (5-POINTED STAR WINGS)
# ---------------------------------------------------------
vertices = []
faces = []
weights = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem cavity
    z_raw = (u - 0.5) * LENGTH

    # Overall longitudinal envelope profile
    if u < 0.04:
        # Bottom tip convergence
        t = u / 0.04
        r_env = math.sin(t * math.pi / 2.0) * 0.35
        z_pos = z_raw
    elif u > 0.93:
        # Top cavity indent for stem insertion
        t = (u - 0.93) / 0.07
        r_env = (1.0 - t * 0.45) * 0.78
        z_pos = z_raw - 0.006 * math.sin(t * math.pi) - 0.003 * t
    else:
        # Plump barrel body profile
        t = (u - 0.04) / 0.89
        r_env = (math.sin(math.pi * (t ** 0.82))) ** 0.65
        z_pos = z_raw

    # Organic slight curve along axis
    x_off = 0.004 * math.sin(math.pi * u)
    y_off = 0.002 * (1.0 - math.cos(math.pi * u))

    # Twist along length
    twist_angle = (u - 0.5) * TWIST

    ring_idx_list = []
    for j in range(N_SEGS):
        theta_base = (j / N_SEGS) * 2.0 * math.pi
        theta = theta_base + twist_angle

        # 5-Lobe Star Profile Calculation
        lobe_angle = 2.0 * math.pi / 5.0
        phase = math.fmod(theta + math.pi / 5.0, lobe_angle)
        if phase < 0:
            phase += lobe_angle
        phase -= math.pi / 5.0

        x_norm = abs(phase) / (math.pi / 5.0)  # Normalized [0, 1] from ridge crest to valley

        # Thin, prominent star wing profile: sharp crest at x_norm=0, deep concave valley at x_norm=1
        wing_shape = (1.0 - x_norm ** 1.3) ** 2.8

        # Rib sharpness modulation near tips
        tip_softening = math.sin(math.pi * u) ** 0.3 if (0.01 < u < 0.99) else 0.2
        current_min_ratio = R_MIN_RATIO + (1.0 - R_MIN_RATIO) * (1.0 - tip_softening) * 0.25

        r_local = R_MAX * r_env * (current_min_ratio + (1.0 - current_min_ratio) * wing_shape)

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_pos

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring_idx_list.append(idx)

        # Weight for green ridge highlight (1.0 at wing crests, 0.0 in valleys)
        weight = (wing_shape ** 1.8) * (0.2 + 0.8 * math.sin(math.pi * u))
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

# Bottom tip cap fan
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.001)
bot_idx = len(vertices)
vertices.append(bot_center)
weights.append(0.0)
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[j_next], r0[j]))

# Top cavity center fan
top_center = (0.004, 0.002, 0.5 * LENGTH - 0.009)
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
# BUILD STEM GEOMETRY (SHORT TWISTED STEM, NO CALYX/LEAVES)
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 12
stem_length = 0.022
stem_base_z = 0.5 * LENGTH - 0.008
stem_r_base = 0.0035

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sz = stem_base_z + st * stem_length
    # Slight curve and taper
    sx = 0.004 + 0.005 * (st ** 1.4)
    sy = 0.002 + 0.003 * math.sin(st * math.pi * 0.8)
    sr = stem_r_base * (1.0 - 0.42 * st)

    ring_v = []
    for s_j in range(stem_segs):
        s_angle = (s_j / stem_segs) * 2.0 * math.pi + st * 0.5
        px = sx + sr * math.cos(s_angle)
        py = sy + sr * math.sin(s_angle)
        pz = sz
        idx = len(stem_verts)
        stem_verts.append((px, py, pz))
        ring_v.append(idx)
    stem_grid.append(ring_v)

# Stem quad faces
for s_i in range(stem_rings):
    for s_j in range(stem_segs):
        s_jn = (s_j + 1) % stem_segs
        stem_faces.append((
            stem_grid[s_i][s_j],
            stem_grid[s_i][s_jn],
            stem_grid[s_i + 1][s_jn],
            stem_grid[s_i + 1][s_j]
        ))

# Flat top cap of stem
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (0.009, 0.005, stem_base_z + stem_length)
top_stem_idx = len(stem_verts)
stem_verts.append(stem_top_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((top_stem_idx, top_stem_ring[s_j], top_stem_ring[s_jn]))

stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# Create color attribute on stem mesh to match body mesh domain when joining
stem_color_attr = stem_mesh.color_attributes.new(
    name="RidgeHighlight",
    type='FLOAT_COLOR',
    domain='POINT'
)
for i in range(len(stem_verts)):
    stem_color_attr.data[i].color = (0.0, 0.0, 0.0, 1.0)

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
ramp_f.color_ramp.elements[0].color = (0.86, 0.88, 0.42, 1.0)  # Pale cream yellow in grooves

elem_mid = ramp_f.color_ramp.elements.new(0.35)
elem_mid.color = (0.78, 0.84, 0.16, 1.0)  # Waxy carambola yellow

ramp_f.color_ramp.elements[-1].position = 0.78
ramp_f.color_ramp.elements[-1].color = (0.28, 0.62, 0.08, 1.0)  # Green ridge highlights

links_f.new(attr_f.outputs['Color'], ramp_f.inputs['Fac'])
links_f.new(ramp_f.outputs['Color'], bsdf_f.inputs['Base Color'])

# Material Surface Properties (Subsurface & Glossy Waxy Sheen)
set_node_input(bsdf_f, 'Subsurface Weight', 0.18)
set_node_input(bsdf_f, 'Subsurface Radius', (0.06, 0.06, 0.02))
set_node_input(bsdf_f, 'Roughness', 0.20)
set_node_input(bsdf_f, 'Coat Weight', 0.40)
set_node_input(bsdf_f, 'Coat Roughness', 0.12)

# Subtle surface texture noise
set_node_input(noise_f, 'Scale', 140.0)
set_node_input(noise_f, 'Detail', 3.0)
set_node_input(bump_f, 'Strength', 0.015)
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

set_node_input(bsdf_s, 'Base Color', (0.18, 0.12, 0.06, 1.0))  # Dark woody brown
set_node_input(bsdf_s, 'Roughness', 0.78)

set_node_input(noise_s, 'Scale', 180.0)
set_node_input(bump_s, 'Strength', 0.06)
links_s.new(noise_s.outputs['Fac'], bump_s.inputs['Height'])
links_s.new(bump_s.outputs['Normal'], bsdf_s.inputs['Normal'])

links_s.new(bsdf_s.outputs['BSDF'], output_s.inputs['Surface'])

# Assign Material Slots
fruit_obj.data.materials.append(mat_fruit)
stem_obj.data.materials.append(mat_stem)

# ---------------------------------------------------------
# SMOOTH SHADING, JOIN OBJECTS & ADD SUBDIVISION MODIFIER
# ---------------------------------------------------------
fruit_mesh.polygons.foreach_set('use_smooth', [True] * len(fruit_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

# Join Stem into Main Starfruit Object
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for smooth organic curvature
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position fruit centered in scene, slightly angled to show 5-star profile and stem
fruit_obj.rotation_euler = (math.radians(22), math.radians(-15), math.radians(30))
fruit_obj.location = (0.0, 0.0, 0.0)
