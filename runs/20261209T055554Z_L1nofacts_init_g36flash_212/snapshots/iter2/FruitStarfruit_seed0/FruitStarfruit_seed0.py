import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 90          # Longitudinal resolution
N_SEGS = 120          # Radial resolution (5 lobes * 24 segments)
LENGTH = 0.140        # Total length along Z axis (14.0 cm)
R_MAX = 0.052         # Maximum outer wing radius (5.2 cm)
R_MIN_RATIO = 0.28    # Deep valley ratio for sharp 5-point star cross section
TWIST = math.radians(12) # Gentle spiral twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH (5-POINTED STAR WINGS)
# ---------------------------------------------------------
vertices = []
faces = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem base
    z_raw = (u - 0.5) * LENGTH

    # Overall longitudinal envelope profile
    if u < 0.05:
        # Bottom tip sharp taper
        t = u / 0.05
        r_env = math.sin(t * math.pi / 2.0) * 0.25
    elif u > 0.94:
        # Top stem attachment taper directly into the top tip
        t = (1.0 - u) / 0.06
        r_env = 0.12 + 0.80 * math.sin(t * math.pi / 2.0)
    else:
        # Plump barrel body profile
        t = (u - 0.05) / 0.89
        r_env = (math.sin(math.pi * (t ** 0.80))) ** 0.60

    z_pos = z_raw

    # Organic slight curve along longitudinal axis
    x_off = 0.003 * math.sin(math.pi * u)
    y_off = 0.0015 * (1.0 - math.cos(math.pi * u))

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

        x_norm = abs(phase) / (math.pi / 5.0)  # Normalized [0, 1] from ridge crest to valley bottom

        # Prominent sharp star wing profile with deep concave valley
        wing_shape = (1.0 - x_norm ** 0.85) ** 2.4

        # Maintain strong star section through most of length, tapering near extreme tips
        if u < 0.04:
            tip_factor = u / 0.04
        elif u > 0.96:
            tip_factor = (1.0 - u) / 0.04
        else:
            tip_factor = 1.0

        current_min = R_MIN_RATIO + (1.0 - R_MIN_RATIO) * (1.0 - tip_factor) * 0.4
        r_local = R_MAX * r_env * (current_min + (1.0 - current_min) * wing_shape)

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_pos

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring_idx_list.append(idx)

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
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.002)
bot_idx = len(vertices)
vertices.append(bot_center)
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[j_next], r0[j]))

# Top stem attachment center cap fan
top_center = (0.003, 0.0015, 0.5 * LENGTH + 0.001)
top_idx = len(vertices)
vertices.append(top_center)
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

# ---------------------------------------------------------
# BUILD STEM GEOMETRY (SHORT TWISTED STEM AT TOP TIP)
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 12
stem_length = 0.022
stem_base_z = 0.5 * LENGTH - 0.002
stem_r_base = 0.0038

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sz = stem_base_z + st * stem_length
    # Slight curve and taper
    sx = 0.003 + 0.004 * (st ** 1.3)
    sy = 0.0015 + 0.002 * math.sin(st * math.pi * 0.8)
    sr = stem_r_base * (1.0 - 0.35 * st)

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

# Top cap of stem
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (0.007, 0.0035, stem_base_z + stem_length)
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

# Position fruit centered in scene, angled to display star profile clearly
fruit_obj.rotation_euler = (math.radians(25), math.radians(-15), math.radians(35))
fruit_obj.location = (0.0, 0.0, 0.0)
