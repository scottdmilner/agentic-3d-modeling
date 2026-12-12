import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 80         # Longitudinal resolution along Z
N_SEGS = 100         # Radial resolution (5 lobes * 20 segments)
LENGTH = 0.14        # Total length (14 cm)
R_MAX_BASE = 0.052   # Maximum wing tip radius (5.2 cm)
R_MIN_BASE = 0.018   # Deep valley radius (1.8 cm) - gives prominent thin star wings
TWIST_TOTAL = math.radians(14.0) # Organic twist along length

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []
grid_indices = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top stem base
    z = (u - 0.5) * LENGTH

    # Radius profile envelope along Z
    if u < 0.04:
        # Bottom tip taper
        t = u / 0.04
        env_max = math.sin(t * math.pi / 2.0)
        env_min = math.sin(t * math.pi / 2.0)
    elif u > 0.94:
        # Top taper towards stem cavity
        t = (1.0 - u) / 0.06
        env_max = 0.10 + 0.90 * math.sin(t * math.pi / 2.0)
        env_min = 0.16 + 0.84 * math.sin(t * math.pi / 2.0)
    else:
        # Plump main body
        t = (u - 0.04) / 0.90
        env_max = math.sin(math.pi * (t ** 0.82))
        env_min = math.sin(math.pi * (t ** 0.82))

    # Organic subtle axis curvature
    x_off = 0.004 * math.sin(math.pi * u)
    y_off = 0.002 * (1.0 - math.cos(math.pi * u))

    # Spiral twist along length
    twist = (u - 0.5) * TWIST_TOTAL

    r_max = R_MAX_BASE * env_max
    r_min = R_MIN_BASE * env_min
    if r_max < r_min:
        r_max = r_min

    ring = []
    for j in range(N_SEGS):
        theta_base = (j / N_SEGS) * 2.0 * math.pi
        theta = theta_base + twist

        # 5-pointed star profile: thin radiating wings and deep scooped valleys
        cos5 = math.cos(5.0 * theta_base)
        shape_factor = ((1.0 + cos5) * 0.5) ** 2.2

        r = r_min + (r_max - r_min) * shape_factor

        vx = x_off + r * math.cos(theta)
        vy = y_off + r * math.sin(theta)
        vz = z

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        ring.append(idx)

    grid_indices.append(ring)

# Generate quad faces between rings
for i in range(N_RINGS):
    r1 = grid_indices[i]
    r2 = grid_indices[i + 1]
    for j in range(N_SEGS):
        jn = (j + 1) % N_SEGS
        v1 = r1[j]
        v2 = r1[jn]
        v3 = r2[jn]
        v4 = r2[j]
        faces.append((v1, v2, v3, v4))

# Bottom tip cap fan
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.002)
bot_idx = len(vertices)
vertices.append(bot_center)
r0 = grid_indices[0]
for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((bot_idx, r0[jn], r0[j]))

# Top stem attachment center fan
top_center = (0.004, 0.002, 0.5 * LENGTH)
top_idx = len(vertices)
vertices.append(top_center)
r_top = grid_indices[N_RINGS]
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
# BUILD STEM GEOMETRY (No calyx/sepals)
# ---------------------------------------------------------
stem_verts = []
stem_faces = []
stem_rings = 12
stem_segs = 16
stem_length = 0.022
stem_r_base = 0.0035
stem_r_top = 0.0022

stem_grid = []
for i in range(stem_rings + 1):
    st = i / stem_rings
    sz = 0.5 * LENGTH + st * stem_length

    # Curved stem trajectory
    sx = 0.004 + 0.005 * (st ** 1.4)
    sy = 0.002 + 0.003 * math.sin(st * math.pi)
    sr = stem_r_base * (1.0 - st) + stem_r_top * st

    s_ring = []
    for j in range(stem_segs):
        sa = (j / stem_segs) * 2.0 * math.pi + st * 0.3
        px = sx + sr * math.cos(sa)
        py = sy + sr * math.sin(sa)
        pz = sz
        idx = len(stem_verts)
        stem_verts.append((px, py, pz))
        s_ring.append(idx)
    stem_grid.append(s_ring)

# Stem ring faces
for i in range(stem_rings):
    for j in range(stem_segs):
        jn = (j + 1) % stem_segs
        stem_faces.append((
            stem_grid[i][j],
            stem_grid[i][jn],
            stem_grid[i + 1][jn],
            stem_grid[i + 1][j]
        ))

# Top cap of stem
stem_top_idx = len(stem_verts)
stem_top_pos = (0.009, 0.002, 0.5 * LENGTH + stem_length)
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
# SMOOTH SHADING & MODIFIERS
# ---------------------------------------------------------
fruit_mesh.polygons.foreach_set('use_smooth', [True] * len(fruit_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

# Join stem to fruit body
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for smooth organic contours
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2