import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

def set_node_input(node, name, value):
    """Safely set shader node input value if socket exists."""
    if name in node.inputs:
        node.inputs[name].default_value = value

def fill_loop_with_quad_grid(vertices, weights, faces, loop_indices, center_pos, flip_faces=False):
    """
    Fills a closed loop of 4*K boundary vertex indices with a clean K x K quad grid.
    Eliminates triangle fans and high-valence poles completely.
    """
    N = len(loop_indices)
    assert N % 4 == 0, "Loop size must be divisible by 4 for quad grid capping."
    K = N // 4

    grid_verts = {}

    # Map the 4*K boundary loop vertices sequentially onto the perimeter of a K x K grid
    idx_counter = 0
    for c in range(K):
        grid_verts[(0, c)] = loop_indices[idx_counter]
        idx_counter += 1
    for r in range(K):
        grid_verts[(r, K)] = loop_indices[idx_counter]
        idx_counter += 1
    for c in range(K, 0, -1):
        grid_verts[(K, c)] = loop_indices[idx_counter]
        idx_counter += 1
    for r in range(K, 0, -1):
        grid_verts[(r, 0)] = loop_indices[idx_counter]
        idx_counter += 1

    # Generate internal grid vertices using transfinite bilinear interpolation
    for r in range(1, K):
        u = r / K
        for c in range(1, K):
            v = c / K

            P_0v = vertices[grid_verts[(0, c)]]
            P_1v = vertices[grid_verts[(K, c)]]
            P_u0 = vertices[grid_verts[(r, 0)]]
            P_u1 = vertices[grid_verts[(r, K)]]

            P_00 = vertices[grid_verts[(0, 0)]]
            P_10 = vertices[grid_verts[(K, 0)]]
            P_01 = vertices[grid_verts[(0, K)]]
            P_11 = vertices[grid_verts[(K, K)]]

            # Coons patch transfinite bilinear position
            bx = (1 - u) * P_0v[0] + u * P_1v[0] + (1 - v) * P_u0[0] + v * P_u1[0] - (
                (1 - u) * (1 - v) * P_00[0] + u * (1 - v) * P_10[0] + (1 - u) * v * P_01[0] + u * v * P_11[0]
            )
            by = (1 - u) * P_0v[1] + u * P_1v[1] + (1 - v) * P_u0[1] + v * P_u1[1] - (
                (1 - u) * (1 - v) * P_00[1] + u * (1 - v) * P_10[1] + (1 - u) * v * P_01[1] + u * v * P_11[1]
            )
            bz = (1 - u) * P_0v[2] + u * P_1v[2] + (1 - v) * P_u0[2] + v * P_u1[2] - (
                (1 - u) * (1 - v) * P_00[2] + u * (1 - v) * P_10[2] + (1 - u) * v * P_01[2] + u * v * P_11[2]
            )

            # Smooth dome bulging towards target cap center
            w_center = math.sin(u * math.pi) * math.sin(v * math.pi)
            px = bx * (1.0 - w_center) + center_pos[0] * w_center
            py = by * (1.0 - w_center) + center_pos[1] * w_center
            pz = bz * (1.0 - w_center) + center_pos[2] * w_center

            v_idx = len(vertices)
            vertices.append((px, py, pz))
            if weights is not None:
                weights.append(0.0)
            grid_verts[(r, c)] = v_idx

    # Create quad faces for all grid cells
    for r in range(K):
        for c in range(K):
            v0 = grid_verts[(r, c)]
            v1 = grid_verts[(r + 1, c)]
            v2 = grid_verts[(r + 1, c + 1)]
            v3 = grid_verts[(r, c + 1)]

            if flip_faces:
                faces.append((v0, v3, v2, v1))
            else:
                faces.append((v0, v1, v2, v3))

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 72         # Longitudinal resolution
N_SEGS = 80          # Radial resolution (5 lobes * 16 segments)
LENGTH = 0.135       # Total length along Z axis (13.5 cm)
R_MAX = 0.045        # Maximum outer radius (4.5 cm)
R_MIN_RATIO = 0.46   # Depth of inner valleys relative to outer peaks
TWIST = math.radians(12) # Subtle spiral twist along length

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
        # Top stem cavity transition
        t = (u - 0.92) / 0.08
        r_env = (1.0 - t * 0.65) * 0.72
        z_pos = z_raw - 0.007 * math.sin(t * math.pi) - 0.004 * t
    else:
        # Main body plump envelope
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
        theta_mod = theta_base + 0.04 * math.sin(5.0 * theta_base)
        theta = theta_mod + twist_angle

        # 5-Lobe Star Profile Calculation
        lobe_angle = 2.0 * math.pi / 5.0
        phase = math.fmod(theta + math.pi / 5.0, lobe_angle)
        if phase < 0:
            phase += lobe_angle
        phase -= math.pi / 5.0

        x_norm = phase / (math.pi / 5.0)  # Normalized [-1, 1] across lobe width

        # Lobe shape profile: sharp crests, wide valleys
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

# Quad Cap for Bottom Tip Loop
fill_loop_with_quad_grid(
    vertices=vertices,
    weights=weights,
    faces=faces,
    loop_indices=grid_indices[0],
    center_pos=(0.0, 0.0, -0.5 * LENGTH - 0.003),
    flip_faces=True
)

# Quad Cap for Top Stem Cavity Loop
fill_loop_with_quad_grid(
    vertices=vertices,
    weights=weights,
    faces=faces,
    loop_indices=grid_indices[N_RINGS],
    center_pos=(0.005, 0.003, 0.5 * LENGTH - 0.011),
    flip_faces=False
)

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
# BUILD STEM GEOMETRY
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 10
stem_length = 0.020
stem_base_z = 0.5 * LENGTH - 0.010
stem_r_base = 0.0035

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

# Stem body quad faces
for s_i in range(stem_rings):
    for s_j in range(stem_segs):
        s_jn = (s_j + 1) % stem_segs
        stem_faces.append((
            stem_grid[s_i][s_j],
            stem_grid[s_i][s_jn],
            stem_grid[s_i + 1][s_jn],
            stem_grid[s_i + 1][s_j]
        ))

# Quad Cap for Stem Top Loop (No triangle fan)
fill_loop_with_quad_grid(
    vertices=stem_verts,
    weights=None,
    faces=stem_faces,
    loop_indices=stem_grid[stem_rings],
    center_pos=(0.009, 0.005, stem_base_z + stem_length + 0.0005),
    flip_faces=False
)

# 5 Sepal Leaves built entirely with Quads
sepal_count = 5
for sep_i in range(sepal_count):
    sep_angle = sep_i * (2.0 * math.pi / 5.0) + 0.3
    idx1 = int((sep_i / 5.0) * stem_segs) % stem_segs
    idx2 = (idx1 + 1) % stem_segs

    v_b1 = stem_grid[0][idx1]
    v_b2 = stem_grid[0][idx2]

    # Mid point extrusion
    r_mid = 0.0065
    m1_x = stem_verts[v_b1][0] + r_mid * math.cos(sep_angle - 0.12)
    m1_y = stem_verts[v_b1][1] + r_mid * math.sin(sep_angle - 0.12)
    m1_z = stem_base_z - 0.001

    m2_x = stem_verts[v_b2][0] + r_mid * math.cos(sep_angle + 0.12)
    m2_y = stem_verts[v_b2][1] + r_mid * math.sin(sep_angle + 0.12)
    m2_z = stem_base_z - 0.001

    # Tip point extrusion
    r_tip = 0.0095
    t1_x = stem_verts[v_b1][0] + r_tip * math.cos(sep_angle - 0.04)
    t1_y = stem_verts[v_b1][1] + r_tip * math.sin(sep_angle - 0.04)
    t1_z = stem_base_z - 0.0025

    t2_x = stem_verts[v_b2][0] + r_tip * math.cos(sep_angle + 0.04)
    t2_y = stem_verts[v_b2][1] + r_tip * math.sin(sep_angle + 0.04)
    t2_z = stem_base_z - 0.0025

    idx_m1 = len(stem_verts); stem_verts.append((m1_x, m1_y, m1_z))
    idx_m2 = len(stem_verts); stem_verts.append((m2_x, m2_y, m2_z))
    idx_t1 = len(stem_verts); stem_verts.append((t1_x, t1_y, t1_z))
    idx_t2 = len(stem_verts); stem_verts.append((t2_x, t2_y, t2_z))

    # Base to Mid Quad
    stem_faces.append((v_b1, v_b2, idx_m2, idx_m1))
    # Mid to Tip Quad
    stem_faces.append((idx_m1, idx_m2, idx_t2, idx_t1))

stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# Create color attribute on stem mesh to match body mesh when joining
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
ramp_f.color_ramp.elements[0].color = (0.86, 0.88, 0.42, 1.0)  # Pale cream yellow

elem_mid = ramp_f.color_ramp.elements.new(0.40)
elem_mid.color = (0.78, 0.84, 0.16, 1.0)  # Waxy carambola yellow

ramp_f.color_ramp.elements[-1].position = 0.80
ramp_f.color_ramp.elements[-1].color = (0.28, 0.62, 0.08, 1.0)  # Green ridge highlight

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

# Add Subdivision Surface Modifier for silky smooth organic geometry
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position fruit centered in scene
fruit_obj.rotation_euler = (math.radians(18), math.radians(-12), math.radians(25))
fruit_obj.location = (0.0, 0.0, 0.0)
