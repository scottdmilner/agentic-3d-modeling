import bpy
import math

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
NUM_LOBES = 5
N_RINGS = 80          # Height resolution
N_SEGS = 100          # Radial resolution (20 segments per lobe)
LENGTH = 0.15         # 15 cm long
R_MAX = 0.058         # 5.8 cm outer wing tip radius
R_MIN = 0.018         # 1.8 cm inner valley radius (deep star grooves)
TWIST = math.radians(6)  # Subtle natural twist along height

verts = []
faces = []

# Envelope function defining the longitudinal taper of the fruit
def get_envelope(u):
    return math.sin(math.pi * u) ** 0.55

# Star cross-section profile calculation
def get_star_radius(angle, env):
    # Angle relative to nearest lobe tip (-pi/5 to pi/5)
    phi = angle * NUM_LOBES
    rel_angle = math.atan2(math.sin(phi), math.cos(phi)) / NUM_LOBES
    t_angle = abs(rel_angle) / (math.pi / NUM_LOBES)  # 0 at tip, 1 at valley

    # Sharp wing tip profile using cosine falloff exponent
    w = math.cos(t_angle * math.pi * 0.5) ** 2.8

    r_local = R_MIN + (R_MAX - R_MIN) * w
    return env * r_local, w

# Generate main fruit body grid
grid = []
u_min = 0.012
u_max = 0.988

for i in range(N_RINGS + 1):
    u = u_min + (i / N_RINGS) * (u_max - u_min)
    z_base = (u - 0.5) * LENGTH
    env = get_envelope(u)
    twist_angle = (u - 0.5) * TWIST

    ring_indices = []
    for j in range(N_SEGS):
        angle = (j / N_SEGS) * 2.0 * math.pi
        r_local, w = get_star_radius(angle, env)
        
        rot_angle = angle + twist_angle

        # Top stem cavity depression in central valley region
        z_dep = 0.0
        if u > 0.82:
            t_top = (u - 0.82) / 0.18
            z_dep = -0.005 * (t_top ** 2) * (1.0 - 0.7 * w)

        vx = r_local * math.cos(rot_angle)
        vy = r_local * math.sin(rot_angle)
        vz = z_base + z_dep

        idx = len(verts)
        verts.append((vx, vy, vz))
        ring_indices.append(idx)

    grid.append(ring_indices)

# Quads between rings
for i in range(N_RINGS):
    r_curr = grid[i]
    r_next = grid[i + 1]
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        faces.append((r_curr[j], r_curr[j_next], r_next[j_next], r_next[j]))

# Bottom Cap Topology (concentric transition rings to prevent pole artifacts)
r0 = grid[0]
z_bot = (u_min - 0.5) * LENGTH
bot_ring_1 = []
bot_ring_2 = []

for j in range(N_SEGS):
    v = verts[r0[j]]
    bot_ring_1.append(len(verts))
    verts.append((v[0] * 0.6, v[1] * 0.6, z_bot - 0.0015))

for j in range(N_SEGS):
    v = verts[r0[j]]
    bot_ring_2.append(len(verts))
    verts.append((v[0] * 0.25, v[1] * 0.25, z_bot - 0.0025))

v_bot_center = len(verts)
verts.append((0.0, 0.0, z_bot - 0.003))

for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((r0[j], r0[jn], bot_ring_1[jn], bot_ring_1[j]))
    faces.append((bot_ring_1[j], bot_ring_1[jn], bot_ring_2[jn], bot_ring_2[j]))
    faces.append((v_bot_center, bot_ring_2[jn], bot_ring_2[j]))

# Top Cap Topology (stem depression cavity)
r_last = grid[N_RINGS]
z_top = (u_max - 0.5) * LENGTH - 0.005
top_ring_1 = []
top_ring_2 = []

for j in range(N_SEGS):
    v = verts[r_last[j]]
    top_ring_1.append(len(verts))
    verts.append((v[0] * 0.6, v[1] * 0.6, z_top + 0.001))

for j in range(N_SEGS):
    v = verts[r_last[j]]
    top_ring_2.append(len(verts))
    verts.append((v[0] * 0.25, v[1] * 0.25, z_top - 0.001))

v_top_center = len(verts)
verts.append((0.0, 0.0, z_top - 0.002))

for j in range(N_SEGS):
    jn = (j + 1) % N_SEGS
    faces.append((r_last[j], top_ring_1[j], top_ring_1[jn], r_last[jn]))
    faces.append((top_ring_1[j], top_ring_2[j], top_ring_2[jn], top_ring_1[jn]))
    faces.append((v_top_center, top_ring_2[j], top_ring_2[jn]))

# Create Fruit Mesh Object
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
stem_rings = 14
stem_length = 0.024
stem_r_base = 0.0035
stem_r_top = 0.0022

stem_grid = []
for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sr = stem_r_base + (stem_r_top - stem_r_base) * st

    # Curved stem emerging from cavity center
    sx = 0.005 * (st ** 1.4)
    sy = 0.003 * math.sin(st * math.pi)
    sz = z_top - 0.002 + st * stem_length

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

# Flat stem cap
top_stem_ring = stem_grid[stem_rings]
stem_top_center = (
    0.005,
    0.0,
    z_top - 0.002 + stem_length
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
fruit_mesh.polygons.foreach_set('use_smooth', [True] * len(fruit_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

# Join stem into main object
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for clean, organic curvature
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position object elegantly at origin
fruit_obj.rotation_euler = (math.radians(25), math.radians(-15), math.radians(35))
fruit_obj.location = (0.0, 0.0, 0.0)
