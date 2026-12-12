import bpy
import math

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 120        # Longitudinal resolution along Z
N_SEGS = 120         # Radial resolution (5 lobes * 24 segments per lobe)
LENGTH = 0.14        # Total length (14 cm)
R_MAX_BASE = 0.048   # Maximum wing tip radius (4.8 cm)
R_MIN_BASE = 0.018   # Deep valley radius (1.8 cm)
TWIST_TOTAL = math.radians(12.0) # Organic longitudinal twist

# ---------------------------------------------------------
# BUILD CONTINUOUS 5-RIBBED STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []
grid = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem base

    # Smooth profile envelope maintaining 5 distinct ribs from tip to tip
    if u < 0.02:
        # Bottom tip taper
        t = u / 0.02
        env = 0.06 + 0.94 * (t ** 0.8)
    else:
        # Main body plump envelope, tapering gracefully towards both ends
        env = math.sin(math.pi * (u ** 0.82))

    # Recess into stem cavity at very top
    env_valley = env
    env_wing = env
    if u > 0.94:
        top_t = (1.0 - u) / 0.06
        env_valley *= (0.35 + 0.65 * top_t)
        env_wing *= (0.50 + 0.50 * top_t)

    z = (u - 0.5) * LENGTH

    # Organic subtle curvature along central axis
    x_off = 0.003 * math.sin(math.pi * u)
    y_off = 0.0015 * (1.0 - math.cos(math.pi * u))

    # Slight longitudinal spiral twist
    twist = (u - 0.5) * TWIST_TOTAL

    r_max = R_MAX_BASE * env_wing
    r_min = R_MIN_BASE * env_valley

    ring = []
    for j in range(N_SEGS):
        angle_base = (j / N_SEGS) * 2.0 * math.pi
        angle = angle_base + twist

        # Continuous 5-pointed star cross-section across entire height
        cos5 = math.cos(5.0 * angle_base)
        shape_factor = ((1.0 + cos5) * 0.5) ** 2.4  # Creates distinct thin wings and deep valleys

        r = r_min + (r_max - r_min) * shape_factor

        vx = x_off + r * math.cos(angle)
        vy = y_off + r * math.sin(angle)
        vz = z

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring.append(idx)

    grid.append(ring)

# Quad faces connecting longitudinal rings
for i in range(N_RINGS):
    r1 = grid[i]
    r2 = grid[i + 1]
    for j in range(N_SEGS):
        jn = (j + 1) % N_SEGS
        faces.append((r1[j], r1[jn], r2[jn], r2[j]))

# Bottom tip closing cap
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.0015)
bot_idx = len(vertices)
vertices.append(bot_center)
r0 = grid[0]
for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[jn], r0[j]))

# Top stem cavity closing cap
top_center = (0.003, 0.0015, 0.5 * LENGTH)
top_idx = len(vertices)
vertices.append(top_center)
r_top = grid[N_RINGS]
for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((top_idx, r_top[j], r_top[jn]))

# Create Fruit Body Mesh
fruit_mesh = bpy.data.meshes.new("Starfruit_Body_Mesh")
fruit_mesh.from_pydata(vertices, [], faces)
fruit_mesh.update()

fruit_obj = bpy.data.objects.new("Starfruit", fruit_mesh)
bpy.context.collection.objects.link(fruit_obj)

# ---------------------------------------------------------
# BUILD STEM GEOMETRY
# ---------------------------------------------------------
stem_verts = []
stem_faces = []
stem_rings = 16
stem_segs = 16
stem_length = 0.024
stem_r_base = 0.0038

stem_grid = []
for i in range(stem_rings + 1):
    st = i / stem_rings
    sz = 0.5 * LENGTH - 0.002 + st * stem_length

    # Curved stem trajectory
    sx = 0.003 + 0.005 * (st ** 1.3)
    sy = 0.0015 + 0.003 * math.sin(st * math.pi)
    sr = stem_r_base * (1.0 - 0.35 * st)

    s_ring = []
    for j in range(stem_segs):
        sa = (j / stem_segs) * 2.0 * math.pi + st * 0.4
        px = sx + sr * math.cos(sa)
        py = sy + sr * math.sin(sa)
        pz = sz
        idx = len(stem_verts)
        stem_verts.append((px, py, pz))
        s_ring.append(idx)
    stem_grid.append(s_ring)

# Stem quad faces
for i in range(stem_rings):
    for j in range(stem_segs):
        jn = (j + 1) % stem_segs
        stem_faces.append((
            stem_grid[i][j],
            stem_grid[i][jn],
            stem_grid[i + 1][jn],
            stem_grid[i + 1][j]
        ))

# Stem top cap
stem_top_idx = len(stem_verts)
stem_top_pos = (0.008, 0.0015, 0.5 * LENGTH - 0.002 + stem_length)
stem_verts.append(stem_top_pos)
s_top_ring = stem_grid[stem_rings]
for j in range(stem_segs):
    jn = (j + 1) % stem_segs
    stem_faces.append((stem_top_idx, s_top_ring[j], s_top_ring[jn]))

# Create Stem Mesh Object
stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# ---------------------------------------------------------
# SHADING & MODIFIERS
# ---------------------------------------------------------
fruit_mesh.polygons.foreach_set('use_smooth', [True] * len(fruit_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

# Join stem to main body
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for organic smooth contours
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2