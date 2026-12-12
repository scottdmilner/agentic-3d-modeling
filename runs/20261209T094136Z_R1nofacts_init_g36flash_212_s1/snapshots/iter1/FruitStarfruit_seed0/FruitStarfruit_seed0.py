import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 80          # Longitudinal resolution
N_SEGS = 100         # Radial resolution (5 lobes * 20 segments for sharp fins)
LENGTH = 0.14        # Total length along Z axis (14 cm)
R_MAX = 0.048        # Outer radius at the fin tips (4.8 cm)
R_MIN_RATIO = 0.32   # Deep valley ratio for thin, prominent star arms
TWIST = math.radians(10) # Natural slight spiral twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 (bottom tip) to 1.0 (top stem cavity)
    z_raw = (u - 0.5) * LENGTH

    # Overall radius profile envelope along Z
    if u < 0.06:
        # Bottom tapered tip transition
        t = u / 0.06
        r_env = math.sin(t * math.pi / 2.0) * 0.25
        z_pos = z_raw
    elif u > 0.90:
        # Top stem cavity recess transition
        t = (u - 0.90) / 0.10
        r_env = (1.0 - t * 0.55) * 0.78
        z_pos = z_raw - 0.006 * math.sin(t * math.pi) - 0.005 * t
    else:
        # Plump main body profile envelope
        t = (u - 0.06) / 0.84
        r_env = math.sin(math.pi * (t ** 0.75))
        z_pos = z_raw

    # Organic curvature offset along fruit axis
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

        x_norm = phase / (math.pi / 5.0)  # Normalized [-1, 1] across lobe width

        # Fin profile shape: sharp outer crest, steep drop into wide valley
        # Exponential attenuation creates thin, fin-like rib projections
        shape_factor = math.exp(-4.2 * (abs(x_norm) ** 1.25))

        # Rib sharpness control near tips
        end_softening = math.sin(math.pi * (u ** 0.85)) ** 0.35 if (0.01 < u < 0.99) else 0.1
        current_min_ratio = R_MIN_RATIO + (1.0 - R_MIN_RATIO) * (1.0 - end_softening) * 0.35

        r_local = R_MAX * r_env * (current_min_ratio + (1.0 - current_min_ratio) * shape_factor)

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_pos

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring_idx_list.append(idx)

    grid_indices.append(ring_idx_list)

# Generate Quad Faces for body rings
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

# Top cavity center fan (recessed point for stem insertion)
top_center = (0.004, 0.002, 0.5 * LENGTH - 0.011)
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
# BUILD STEM GEOMETRY (Simple curved stem directly into cavity)
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 12
stem_length = 0.022
stem_base = top_center
stem_r_base = 0.0032

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    # Gentle natural twist and curvature for stem
    sx = stem_base[0] + 0.006 * (st ** 1.4)
    sy = stem_base[1] + 0.003 * math.sin(st * math.pi)
    sz = stem_base[2] + st * stem_length
    sr = stem_r_base * (1.0 - 0.35 * st)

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

# Stem bottom cap (inside cavity)
bot_stem_ring = stem_grid[0]
stem_bot_center = (stem_base[0], stem_base[1], stem_base[2] - 0.001)
bot_stem_idx = len(stem_verts)
stem_verts.append(stem_bot_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((bot_stem_idx, bot_stem_ring[s_jn], bot_stem_ring[s_j]))

# Stem top cap
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (stem_base[0] + 0.006, stem_base[1], stem_base[2] + stem_length)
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

# Join Stem into Main Object
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Subdivision surface modifier for smooth realistic curvature
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position starfruit naturally at origin
fruit_obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(30))
fruit_obj.location = (0.0, 0.0, 0.0)