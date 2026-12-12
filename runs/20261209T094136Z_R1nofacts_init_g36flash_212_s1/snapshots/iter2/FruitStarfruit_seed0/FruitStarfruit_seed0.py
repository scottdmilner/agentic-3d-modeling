import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 80          # Longitudinal resolution
N_SEGS = 120         # Radial resolution (5 lobes * 24 segments)
LENGTH = 0.14        # Length along Z axis (14 cm)
R_OUTER = 0.048      # Max outer radius at lobe crest (4.8 cm)
R_INNER = 0.023      # Inner radius at valley bottom (2.3 cm)
TWIST = math.radians(8) # Natural slight spiral twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 (bottom tip) to 1.0 (top stem cavity)

    # Longitudinal profile envelope (plump middle body, tapered tips)
    if u < 0.04:
        # Bottom tip taper
        t = u / 0.04
        r_env = 0.15 + 0.85 * math.sin(t * math.pi / 2.0)
        z_pos = -0.5 * LENGTH + u * LENGTH
    elif u > 0.90:
        # Top shoulder and stem cavity indentation
        t = (u - 0.90) / 0.10
        r_env = (1.0 - 0.35 * t) * (math.sin(math.pi * 0.90) ** 0.5)
        # Recess Z slightly near top center for natural stem pit
        cavity_dip = 0.007 * (t ** 1.5)
        z_pos = -0.5 * LENGTH + u * LENGTH - cavity_dip
    else:
        # Main plump body envelope
        r_env = (math.sin(math.pi * u)) ** 0.5
        z_pos = -0.5 * LENGTH + u * LENGTH

    # Gentle organic curvature along axis
    x_off = 0.003 * math.sin(math.pi * u)
    y_off = 0.0015 * math.sin(2.0 * math.pi * u)

    # Twist along Z length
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

        # Plump, convex lobe profile: rounded crest and smooth concave valley
        lobe_factor = (math.cos(math.pi * x_norm * 0.5)) ** 1.25

        # Radius interpolation between valley floor and rounded ridge crest
        r_local = (R_INNER + (R_OUTER - R_INNER) * lobe_factor) * r_env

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
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.001)
bot_idx = len(vertices)
vertices.append(bot_center)
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[j_next], r0[j]))

# Top cavity center pit (recessed insertion for stem)
top_center = (x_off, y_off, 0.5 * LENGTH - 0.010)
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
# BUILD STEM GEOMETRY (Simple short brown stem directly from cavity)
# ---------------------------------------------------------
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 10
stem_length = 0.024
stem_base = top_center
stem_r_base = 0.0035

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    # Curved, slightly twisted stem path
    sx = stem_base[0] + 0.005 * (st ** 1.3)
    sy = stem_base[1] + 0.003 * math.sin(st * math.pi * 0.8)
    sz = stem_base[2] + st * stem_length
    sr = stem_r_base * (1.0 - 0.30 * st)  # Slight taper towards tip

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

# Stem bottom cap (recessed inside cavity)
bot_stem_ring = stem_grid[0]
stem_bot_center = (stem_base[0], stem_base[1], stem_base[2] - 0.001)
bot_stem_idx = len(stem_verts)
stem_verts.append(stem_bot_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((bot_stem_idx, bot_stem_ring[s_jn], bot_stem_ring[s_j]))

# Stem top cut cap
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (stem_base[0] + 0.005, stem_base[1] + 0.003 * math.sin(math.pi * 0.8), stem_base[2] + stem_length)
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

# Subdivision surface modifier for smooth organic curvature
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position starfruit naturally at origin
fruit_obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(30))
fruit_obj.location = (0.0, 0.0, 0.0)
