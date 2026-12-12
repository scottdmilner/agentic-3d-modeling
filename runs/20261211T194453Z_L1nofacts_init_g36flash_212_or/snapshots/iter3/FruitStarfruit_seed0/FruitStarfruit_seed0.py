import bpy
import math

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 80         # Longitudinal resolution along Z
N_SEGS = 100         # Radial resolution (5 lobes * 20 segments per lobe)
LENGTH = 0.14        # Total fruit length (14 cm)
R_MAX_BASE = 0.054   # Wing tip radius at max cross-section (5.4 cm)
R_MIN_BASE = 0.015   # Deep valley radius at max cross-section (1.5 cm)
TWIST_TOTAL = math.radians(15.0) # Organic longitudinal spiral twist

# ---------------------------------------------------------
# BUILD CONTINUOUS 5-RIBBED STARFRUIT BODY MESH
# ---------------------------------------------------------
vertices = []
faces = []

# Single bottom apex vertex (tapering point at bottom tip)
bot_vert = (0.0, 0.0, -0.5 * LENGTH)
bot_idx = len(vertices)
vertices.append(bot_vert)

# Longitudinal rings along body axis
ring_indices = []

for i in range(1, N_RINGS):
    u = i / N_RINGS  # u from ~0.0125 to ~0.9875
    z = (u - 0.5) * LENGTH

    # Smooth envelope tapering gracefully to zero at both ends
    env = math.sin(math.pi * (u ** 0.85)) ** 0.55

    # Center axis natural organic bend
    x_off = 0.004 * math.sin(math.pi * u)
    y_off = 0.002 * (1.0 - math.cos(math.pi * u))

    # Longitudinal spiral twist
    twist = (u - 0.5) * TWIST_TOTAL

    r_max = R_MAX_BASE * env
    r_min = R_MIN_BASE * env

    current_ring = []
    for j in range(N_SEGS):
        angle_base = (j / N_SEGS) * 2.0 * math.pi
        angle = angle_base + twist

        # Pronounced 5-pointed star cross-section with deep V-grooves
        cos5 = math.cos(5.0 * angle_base)
        shape_factor = ((1.0 + cos5) * 0.5) ** 2.2

        r = r_min + (r_max - r_min) * shape_factor

        vx = x_off + r * math.cos(angle)
        vy = y_off + r * math.sin(angle)
        vz = z

        idx = len(vertices)
        vertices.append((vx, vy, vz))
        current_ring.append(idx)

    ring_indices.append(current_ring)

# Single top apex vertex (stem cavity center)
top_vert = (0.004 * math.sin(math.pi), 0.002 * (1.0 - math.cos(math.pi)), 0.5 * LENGTH)
top_idx = len(vertices)
vertices.append(top_vert)

# ---------------------------------------------------------
# BODY FACES GENERATION
# ---------------------------------------------------------

# Bottom tip fan (triangles narrowing seamlessly to bottom apex)
r_first = ring_indices[0]
for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((bot_idx, r_first[jn], r_first[j]))

# Main body quads connecting longitudinal rings
for i in range(len(ring_indices) - 1):
    r1 = ring_indices[i]
    r2 = ring_indices[i + 1]
    for j in range(N_SEGS):
        jn = (j + 1) % N_SEGS
        faces.append((r1[j], r1[jn], r2[jn], r2[j]))

# Top tip fan (triangles tapering into stem cavity apex)
r_last = ring_indices[-1]
for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((top_idx, r_last[j], r_last[jn]))

# Create Fruit Body Mesh Object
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
stem_length = 0.025
stem_r_base = 0.0035

stem_grid = []
for i in range(stem_rings + 1):
    st = i / stem_rings
    sz = 0.5 * LENGTH - 0.003 + st * stem_length

    # Curved stem trajectory
    sx = 0.0 + 0.005 * (st ** 1.3)
    sy = 0.004 + 0.003 * math.sin(st * math.pi)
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
stem_top_pos = (0.005, 0.004, 0.5 * LENGTH - 0.003 + stem_length)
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

# Add Subdivision Surface Modifier for smooth organic contours
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2