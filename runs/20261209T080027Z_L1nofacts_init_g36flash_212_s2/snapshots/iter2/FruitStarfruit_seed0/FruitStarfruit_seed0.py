import bpy
import math

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 90          # Longitudinal resolution (rings along Z)
N_SEGS = 120          # Radial resolution (5 lobes * 24 segments per lobe)
NUM_LOBES = 5
LENGTH = 0.14         # 14 cm total length
R_MAX = 0.056         # Outer wing peak radius (5.6 cm) - prominent star wings
R_MIN = 0.017         # Inner valley trough radius (1.7 cm) - deep grooves
TWIST = math.radians(10)  # Subtle natural longitudinal twist

# ---------------------------------------------------------
# BUILD STARFRUIT BODY MESH
# ---------------------------------------------------------
verts = []
faces = []

# Envelope function for smooth tapering ends
def get_envelope(u):
    return math.sin(math.pi * u) ** 0.75

# Bottom apex vertex at u = 0.0
x_bot_c = 0.0
y_bot_c = 0.0
z_bot_c = -0.5 * LENGTH
v_bottom_idx = len(verts)
verts.append((x_bot_c, y_bot_c, z_bot_c))

grid_indices = []

u_min = 0.006
u_max = 0.988

# Rings along Z axis
for i in range(N_RINGS + 1):
    u = u_min + (i / N_RINGS) * (u_max - u_min)
    z_raw = (u - 0.5) * LENGTH

    # Envelope profile along height
    env = get_envelope(u)

    # Natural subtle bend along fruit axis
    x_center = 0.003 * math.sin(math.pi * u)
    y_center = 0.002 * (1.0 - math.cos(math.pi * u))

    # Top stem cavity depression
    z_dep = 0.0
    if u > 0.88:
        t_top = (u - 0.88) / 0.12
        z_dep = -0.004 * (t_top ** 2)

    twist_angle = (u - 0.5) * TWIST

    ring_indices = []
    for j in range(N_SEGS):
        angle = (j / N_SEGS) * 2.0 * math.pi + twist_angle

        # 5-Lobe Star Profile Math
        lobe_cos = math.cos(NUM_LOBES * angle)
        t_lobe = (lobe_cos + 1.0) * 0.5  # Maps [-1, 1] to [0, 1] (0 = valley, 1 = crest)
        
        # Exponent controls wing shape: narrow, deep protruding wings and rounded valleys
        lobe_factor = t_lobe ** 2.2

        # Radius at current point
        r_out = R_MAX * env
        r_in = R_MIN * env
        r_local = r_in + (r_out - r_in) * lobe_factor

        vx = x_center + r_local * math.cos(angle)
        vy = y_center + r_local * math.sin(angle)
        vz = z_raw + z_dep

        idx = len(verts)
        verts.append((vx, vy, vz))
        ring_indices.append(idx)

    grid_indices.append(ring_indices)

# Top cavity center vertex at u = 1.0
x_top_c = 0.003 * math.sin(math.pi * u_max)
y_top_c = 0.002 * (1.0 - math.cos(math.pi * u_max))
z_top_c = (u_max - 0.5) * LENGTH - 0.004
v_top_idx = len(verts)
verts.append((x_top_c, y_top_c, z_top_c))

# Create faces:
# 1. Bottom triangle fan connecting apex to ring 0
r0 = grid_indices[0]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((v_bottom_idx, r0[j_next], r0[j]))

# 2. Quad faces between rings
for i in range(N_RINGS):
    r_curr = grid_indices[i]
    r_next = grid_indices[i + 1]
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        faces.append((r_curr[j], r_curr[j_next], r_next[j_next], r_next[j]))

# 3. Top triangle fan connecting top ring to cavity center
r_last = grid_indices[N_RINGS]
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((v_top_idx, r_last[j], r_last[j_next]))

# Create Body Mesh Object
fruit_mesh = bpy.data.meshes.new("Starfruit_Mesh")
fruit_mesh.from_pydata(verts, [], faces)
fruit_mesh.update()

fruit_obj = bpy.data.objects.new("Starfruit", fruit_mesh)
bpy.context.collection.objects.link(fruit_obj)

# ---------------------------------------------------------
# BUILD STEM GEOMETRY
# ---------------------------------------------------------
stem_verts = []
stem_faces = []

stem_segs = 16
stem_rings = 12
stem_length = 0.022
stem_r_base = 0.0035
stem_r_top = 0.0024

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sr = stem_r_base + (stem_r_top - stem_r_base) * st

    # Curved stem path emerging directly from top cavity
    sx = x_top_c + 0.004 * (st ** 1.3)
    sy = y_top_c + 0.003 * math.sin(st * math.pi * 0.8)
    sz = z_top_c + st * stem_length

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

# Flat cap at top end of stem
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (
    x_top_c + 0.004,
    y_top_c + 0.003 * math.sin(math.pi * 0.8),
    z_top_c + stem_length
)
stem_top_idx = len(stem_verts)
stem_verts.append(stem_top_center)
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((stem_top_idx, top_stem_ring[s_j], top_stem_ring[s_jn]))

# Create Stem Mesh Object
stem_mesh = bpy.data.meshes.new("Stem_Mesh")
stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# ---------------------------------------------------------
# FINALIZE GEOMETRY & MODIFIERS
# ---------------------------------------------------------
# Set smooth shading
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

# Tilt object slightly for a natural presentation angle at origin
fruit_obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(30))
fruit_obj.location = (0.0, 0.0, 0.0)