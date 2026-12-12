import bpy
import math

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def set_node_input(node, name, value):
    """Safely set shader node input value if socket exists."""
    if name in node.inputs:
        node.inputs[name].default_value = value

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 72          # Longitudinal resolution
N_SEGS = 100         # Radial resolution (5 lobes * 20 segments)
LENGTH = 0.140        # Total length along Z axis (14 cm)
R_OUTER_MAX = 0.048   # Maximum outer ridge crest radius (4.8 cm)
R_INNER_MAX = 0.021   # Inner valley radius (2.1 cm) -> deep star star shape

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []
weights = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem cavity
    z_base = (u - 0.5) * LENGTH

    # Radius profile envelope along height (plump center, smooth tapers)
    env = math.sin(math.pi * u) ** 0.55 if 0.0 < u < 1.0 else 0.0

    # Top stem cavity transition
    if u > 0.93:
        cavity_t = (u - 0.93) / 0.07
        z_pos = z_base - 0.007 * (cavity_t ** 2)
    else:
        z_pos = z_base

    # Subtle organic axis curvature
    x_off = 0.003 * math.sin(math.pi * u)
    y_off = 0.002 * (1.0 - math.cos(math.pi * u))

    ring_idx_list = []
    for j in range(N_SEGS):
        theta = (j / N_SEGS) * 2.0 * math.pi

        # 5-Lobe Star Profile Calculation
        lobe_angle = 2.0 * math.pi / 5.0
        phase = math.fmod(theta + math.pi / 5.0, lobe_angle)
        if phase < 0:
            phase += lobe_angle
        phase = (phase - math.pi / 5.0) / (math.pi / 5.0)  # [-1, 1], 0 at crest

        # Sharp ridge crests, deep smooth valleys
        crest_factor = (math.cos(phase * math.pi / 2.0)) ** 3.0

        r_outer = R_OUTER_MAX * env
        r_inner = R_INNER_MAX * env
        r_local = r_inner + (r_outer - r_inner) * crest_factor

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_pos

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring_idx_list.append(idx)

        # Weight for green ridge highlight (1.0 at crests, 0.0 in valleys)
        weight = (crest_factor ** 2.2) * (0.2 + 0.8 * env)
        weights.append(weight)

    grid_indices.append(ring_idx_list)

# Quad Faces for Body
for i in range(N_RINGS):
    r1 = grid_indices[i]
    r2 = grid_indices[i + 1]
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        faces.append((r1[j], r1[j_next], r2[j_next], r2[j]))

# Bottom Tip Cap
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.002)
bot_idx = len(vertices)
vertices.append(bot_center)
weights.append(0.0)
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[j_next], r0[j]))

# Top Cavity Center Cap
top_center = (0.003, 0.002, 0.5 * LENGTH - 0.007)
top_idx = len(vertices)
vertices.append(top_center)
weights.append(0.0)
r_top = grid_indices[N_RINGS]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((top_idx, r_top[j], r_top[j_next]))

# Create Body Mesh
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
# BUILD STEM GEOMETRY
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 12
stem_rings = 10
stem_length = 0.022
stem_base_z = 0.5 * LENGTH - 0.006
stem_radius = 0.0028

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sz = stem_base_z + st * stem_length
    sx = 0.003 + 0.004 * (st ** 1.4)
    sy = 0.002 + 0.002 * math.sin(st * math.pi)
    sr = stem_radius * (1.0 - 0.3 * st)

    ring_v = []
    for s_j in range(stem_segs):
        s_angle = (s_j / stem_segs) * 2.0 * math.pi
        px = sx + sr * math.cos(s_angle)
        py = sy + sr * math.sin(s_angle)
        pz = sz
        idx = len(stem_verts)
        stem_verts.append((px, py, pz))
        ring_v.append(idx)
    stem_grid.append(ring_v)

for s_i in range(stem_rings):
    for s_j in range(stem_segs):
        s_jn = (s_j + 1) % stem_segs
        stem_faces.append((
            stem_grid[s_i][s_j],
            stem_grid[s_i][s_jn],
            stem_grid[s_i + 1][s_jn],
            stem_grid[s_i + 1][s_j]
        ))

# Top Cap of Stem
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (0.007, 0.002, stem_base_z + stem_length)
top_stem_idx = len(stem_verts)
stem_verts.append(stem_top_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((top_stem_idx, top_stem_ring[s_j], top_stem_ring[s_jn]))

stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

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
# 1. Body Material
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

# Balanced Linear RGB Color Ramp: Groove Cream -> Main Yellow -> Ridge Green
ramp_f.color_ramp.elements[0].position = 0.0
ramp_f.color_ramp.elements[0].color = (0.42, 0.40, 0.08, 1.0)  # Cream yellow groove

elem_mid = ramp_f.color_ramp.elements.new(0.35)
elem_mid.color = (0.48, 0.38, 0.02, 1.0)  # Waxy carambola golden yellow

ramp_f.color_ramp.elements[-1].position = 0.75
ramp_f.color_ramp.elements[-1].color = (0.12, 0.32, 0.03, 1.0)  # Leaf green ridge edge

links_f.new(attr_f.outputs['Color'], ramp_f.inputs['Fac'])
links_f.new(ramp_f.outputs['Color'], bsdf_f.inputs['Base Color'])

# Surface Properties
set_node_input(bsdf_f, 'Roughness', 0.28)
set_node_input(bsdf_f, 'Coat Weight', 0.30)
set_node_input(bsdf_f, 'Coat Roughness', 0.15)
set_node_input(bsdf_f, 'Subsurface Weight', 0.10)

# Subtle bump noise
set_node_input(noise_f, 'Scale', 120.0)
set_node_input(bump_f, 'Strength', 0.012)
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

set_node_input(bsdf_s, 'Base Color', (0.10, 0.06, 0.02, 1.0))  # Woody brown
set_node_input(bsdf_s, 'Roughness', 0.75)

links_s.new(bsdf_s.outputs['BSDF'], output_s.inputs['Surface'])

# Assign Material Slots
fruit_obj.data.materials.append(mat_fruit)
stem_obj.data.materials.append(mat_stem)

# ---------------------------------------------------------
# SMOOTH SHADING, JOIN OBJECTS & ADD SUBDIVISION MODIFIER
# ---------------------------------------------------------
fruit_mesh.polygons.foreach_set('use_smooth', [True] * len(fruit_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

fruit_obj.rotation_euler = (math.radians(22), math.radians(-15), math.radians(18))
fruit_obj.location = (0.0, 0.0, 0.0)