import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 100         # Longitudinal resolution along Z axis
N_SEGS = 120          # Radial resolution (5 lobes * 24 segments)
LENGTH = 0.140        # Total length along Z axis (14.0 cm)
R_MAX = 0.052         # Maximum outer wing radius (5.2 cm)
R_MIN = 0.018         # Deep inner valley radius (1.8 cm)
TWIST = math.radians(12) # Subtle spiral twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH (5 LONGITUDINAL STAR WINGS)
# ---------------------------------------------------------
vertices = []
faces = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem base
    z_pos = (u - 0.5) * LENGTH

    # Longitudinal envelope profile S(u)
    if u < 0.02:
        s_env = (u / 0.02) * 0.07
    elif u > 0.98:
        s_env = ((1.0 - u) / 0.02) * 0.07
    else:
        # Plump, organic barrel shape along Z
        s_env = math.sin(math.pi * (u ** 0.85)) ** 0.42

    # Wing prominence transition near tips
    if u < 0.06:
        w_factor = u / 0.06
    elif u > 0.94:
        w_factor = (1.0 - u) / 0.06
    else:
        w_factor = 1.0

    r_outer = R_MAX * max(s_env, 0.06)
    r_inner_base = R_MIN * max(s_env, 0.06)
    # Taper inner valley smoothly to outer radius at extreme tips
    r_inner = r_inner_base + (r_outer - r_inner_base) * (1.0 - w_factor) * 0.5

    # Gentle organic curvature along axis
    x_off = 0.003 * math.sin(math.pi * u)
    y_off = 0.0015 * (1.0 - math.cos(math.pi * u))

    # Longitudinal twist
    twist_angle = (u - 0.5) * TWIST

    ring_idx = []
    for j in range(N_SEGS):
        theta_base = (j / N_SEGS) * 2.0 * math.pi
        theta = theta_base + twist_angle

        # 5-Lobe Star Cross-Section Profile
        lobe_angle = 2.0 * math.pi / 5.0
        phase = math.fmod(theta + math.pi / 5.0, lobe_angle)
        if phase < 0:
            phase += lobe_angle
        # Normalized phase [0, 1] from ridge crest (0) to valley bottom (1)
        phase_norm = abs(phase - math.pi / 5.0) / (math.pi / 5.0)

        # Thin, prominent fin wing shape with deep concave valleys
        wing_shape = 1.0 - (math.sin(phase_norm * math.pi / 2.0) ** 0.45)

        r_local = r_inner + (r_outer - r_inner) * wing_shape

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_pos

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring_idx.append(idx)

    grid_indices.append(ring_idx)

# Quad faces between rings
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

# Bottom apex fan cap
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.0015)
bot_idx = len(vertices)
vertices.append(bot_center)
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[j_next], r0[j]))

# Top apex fan cap
top_center = (0.0, 0.003, 0.5 * LENGTH + 0.0005)
top_idx = len(vertices)
vertices.append(top_center)
r_top = grid_indices[N_RINGS]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((top_idx, r_top[j], r_top[j_next]))

# Create Fruit Body Mesh
fruit_mesh = bpy.data.meshes.new("Starfruit_Body_Mesh")
fruit_mesh.from_pydata(vertices, [], faces)
fruit_mesh.update()

fruit_obj = bpy.data.objects.new("Starfruit", fruit_mesh)
bpy.context.collection.objects.link(fruit_obj)

# ---------------------------------------------------------
# BUILD STEM GEOMETRY (SHORT TWISTED CYLINDRICAL STEM)
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 14
stem_length = 0.024
stem_base_x = 0.0
stem_base_y = 0.003
stem_base_z = 0.5 * LENGTH

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sz = stem_base_z + st * stem_length
    # Slight curve and realistic taper
    sx = stem_base_x + 0.005 * (st ** 1.3)
    sy = stem_base_y + 0.003 * math.sin(st * math.pi * 0.7)
    sr = 0.0032 * (1.0 - 0.3 * st)

    ring_v = []
    for s_j in range(stem_segs):
        s_angle = (s_j / stem_segs) * 2.0 * math.pi + st * 0.3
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

# Stem top end cap
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (
    stem_base_x + 0.005,
    stem_base_y + 0.003 * math.sin(math.pi * 0.7),
    stem_base_z + stem_length + 0.0005
)
top_stem_idx = len(stem_verts)
stem_verts.append(stem_top_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((top_stem_idx, top_stem_ring[s_j], top_stem_ring[s_jn]))

stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# ---------------------------------------------------------
# SMOOTH SHADING, JOIN & SUBDIVISION MODIFIER
# ---------------------------------------------------------
fruit_mesh.polygons.foreach_set('use_smooth', [True] * len(fruit_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

# Join stem into main object
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for smooth organic curves
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position fruit angled to showcase star cross-section and stem clearly
fruit_obj.rotation_euler = (math.radians(35), math.radians(-20), math.radians(45))
fruit_obj.location = (0.0, 0.0, 0.0)
