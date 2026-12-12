import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 48         # Longitudinal resolution
N_SEGS = 60          # Radial resolution (5 lobes * 12 segments)
LENGTH = 0.14        # Total length along Z axis (14 cm)
R_RIDGE = 0.045      # Outer crest radius (4.5 cm)
R_GROOVE = 0.015     # Inner valley radius (1.5 cm)
TWIST = math.radians(15)  # Subtle spiral twist along length
K_CAP = 15           # Quad grid cap parameter (4 * 15 = 60 boundary verts)

# Helper function to map grid perimeter to ring indices
def get_perimeter_map(K):
    p_map = {}
    m = 0
    # Bottom edge: y=0, x from 0 to K-1
    for x in range(K):
        p_map[(x, 0)] = m
        m += 1
    # Right edge: x=K, y from 0 to K-1
    for y in range(K):
        p_map[(K, y)] = m
        m += 1
    # Top edge: y=K, x from K down to 1
    for x in range(K, 0, -1):
        p_map[(x, K)] = m
        m += 1
    # Left edge: x=0, y from K down to 1
    for y in range(0, K, -1) if K < 0 else range(K, 0, -1):
        p_map[(0, y)] = m
        m += 1
    return p_map

# ---------------------------------------------------------
# BUILD STARFRUIT BODY GEOMETRY
# ---------------------------------------------------------
body_verts = []
body_faces = []
grid_indices = []

for i in range(N_RINGS + 1):
    v = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top apex
    z_raw = (v - 0.5) * LENGTH

    # Overall shape envelope curve along Z
    sin_p = math.sin(math.pi * (v ** 0.82))
    E_raw = sin_p ** 0.55

    if v < 0.08:
        t = v / 0.08
        E = E_raw * (0.15 + 0.85 * (math.sin(t * math.pi / 2.0) ** 1.2))
    elif v > 0.90:
        t = (1.0 - v) / 0.10
        E = E_raw * (0.20 + 0.80 * (math.sin(t * math.pi / 2.0) ** 1.2))
    else:
        E = E_raw

    # Top stem cavity dip
    if v > 0.88:
        t_cav = (v - 0.88) / 0.12
        z_cav = -0.006 * (math.sin(t_cav * math.pi / 2.0) ** 2)
    else:
        z_cav = 0.0

    # Organic axis offset and twist
    x_off = 0.003 * math.sin(math.pi * v)
    y_off = 0.002 * (1.0 - math.cos(math.pi * v))
    twist_angle = (v - 0.5) * TWIST

    # Ridge depth modulation near tips
    depth_factor = math.sin(math.pi * v) ** 0.4
    r_min_local = R_GROOVE + (R_RIDGE - R_GROOVE) * (1.0 - depth_factor) * 0.45
    r_max_local = R_RIDGE

    ring_v_indices = []
    for j in range(N_SEGS):
        theta = (j / N_SEGS) * 2.0 * math.pi + twist_angle
        alpha = 5.0 * theta

        # Sharp wing crests and wide smooth grooves
        g = (math.cos(alpha) + 1.0) / 2.0
        shape_factor = g ** 2.5

        r_local = E * (r_min_local + (r_max_local - r_min_local) * shape_factor)

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_raw + z_cav

        idx = len(body_verts)
        body_verts.append((vx, vy, vz))
        ring_v_indices.append(idx)

    grid_indices.append(ring_v_indices)

# Quad side faces between rings
for i in range(N_RINGS):
    r1 = grid_indices[i]
    r2 = grid_indices[i + 1]
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        v1 = r1[j]
        v2 = r1[j_next]
        v3 = r2[j_next]
        v4 = r2[j]
        body_faces.append((v1, v2, v3, v4))

# Quad Grid Caps for Body Ends
p_map_body = get_perimeter_map(K_CAP)

def add_body_quad_cap(ring_indices, is_top=True):
    ring_positions = [body_verts[idx] for idx in ring_indices]
    center_pos = (
        sum(p[0] for p in ring_positions) / len(ring_positions),
        sum(p[1] for p in ring_positions) / len(ring_positions),
        sum(p[2] for p in ring_positions) / len(ring_positions)
    )

    grid_vert_indices = {}

    for x in range(K_CAP + 1):
        for y in range(K_CAP + 1):
            if (x, y) in p_map_body:
                m = p_map_body[(x, y)]
                grid_vert_indices[(x, y)] = ring_indices[m]
            else:
                u = (x / K_CAP) * 2.0 - 1.0
                v_g = (y / K_CAP) * 2.0 - 1.0
                d = min(1.0, math.sqrt(u * u + v_g * v_g))
                ang = math.atan2(v_g, u)

                ang_norm = (ang % (2.0 * math.pi)) / (2.0 * math.pi)
                ring_idx_float = ang_norm * N_SEGS
                idx_0 = int(ring_idx_float) % N_SEGS
                idx_1 = (idx_0 + 1) % N_SEGS
                t_interp = ring_idx_float - int(ring_idx_float)

                p0 = ring_positions[idx_0]
                p1 = ring_positions[idx_1]
                p_ring = (
                    p0[0] * (1.0 - t_interp) + p1[0] * t_interp,
                    p0[1] * (1.0 - t_interp) + p1[1] * t_interp,
                    p0[2] * (1.0 - t_interp) + p1[2] * t_interp,
                )

                w = d ** 1.2
                px = center_pos[0] * (1.0 - w) + p_ring[0] * w
                py = center_pos[1] * (1.0 - w) + p_ring[1] * w
                pz = center_pos[2] * (1.0 - w) + p_ring[2] * w

                v_idx = len(body_verts)
                body_verts.append((px, py, pz))
                grid_vert_indices[(x, y)] = v_idx

    for x in range(K_CAP):
        for y in range(K_CAP):
            g1 = grid_vert_indices[(x, y)]
            g2 = grid_vert_indices[(x + 1, y)]
            g3 = grid_vert_indices[(x + 1, y + 1)]
            g4 = grid_vert_indices[(x, y + 1)]

            if is_top:
                body_faces.append((g1, g2, g3, g4))
            else:
                body_faces.append((g1, g4, g3, g2))

add_body_quad_cap(grid_indices[0], is_top=False)
add_body_quad_cap(grid_indices[N_RINGS], is_top=True)

# ---------------------------------------------------------
# BUILD STEM GEOMETRY
# ---------------------------------------------------------
stem_verts = []
stem_faces = []

STEM_RINGS = 10
STEM_SEGS = 12
K_STEM = 3           # 4 * 3 = 12 boundary verts
STEM_LENGTH = 0.022
STEM_R_BASE = 0.0035
STEM_R_TIP = 0.0022

top_z_ring = grid_indices[N_RINGS]
top_center_pos = (
    sum(body_verts[idx][0] for idx in top_z_ring) / len(top_z_ring),
    sum(body_verts[idx][1] for idx in top_z_ring) / len(top_z_ring),
    sum(body_verts[idx][2] for idx in top_z_ring) / len(top_z_ring)
)

stem_grid_indices = []
for i in range(STEM_RINGS + 1):
    st = i / STEM_RINGS
    sz = top_center_pos[2] + st * STEM_LENGTH - 0.003  # Starts inside cavity
    sx = top_center_pos[0] + 0.004 * (st ** 1.4)
    sy = top_center_pos[1] + 0.002 * math.sin(st * math.pi)
    sr = STEM_R_BASE * (1.0 - st) + STEM_R_TIP * st

    ring_v = []
    for j in range(STEM_SEGS):
        s_angle = (j / STEM_SEGS) * 2.0 * math.pi + st * 0.35
        px = sx + sr * math.cos(s_angle)
        py = sy + sr * math.sin(s_angle)
        pz = sz
        v_idx = len(stem_verts)
        stem_verts.append((px, py, pz))
        ring_v.append(v_idx)
    stem_grid_indices.append(ring_v)

for i in range(STEM_RINGS):
    r1 = stem_grid_indices[i]
    r2 = stem_grid_indices[i + 1]
    for j in range(STEM_SEGS):
        jn = (j + 1) % STEM_SEGS
        stem_faces.append((r1[j], r1[jn], r2[jn], r2[j]))

p_map_stem = get_perimeter_map(K_STEM)

def add_stem_quad_cap(ring_indices, is_top=True):
    ring_positions = [stem_verts[idx] for idx in ring_indices]
    c_pos = (
        sum(p[0] for p in ring_positions) / len(ring_positions),
        sum(p[1] for p in ring_positions) / len(ring_positions),
        sum(p[2] for p in ring_positions) / len(ring_positions)
    )
    grid_v = {}
    for x in range(K_STEM + 1):
        for y in range(K_STEM + 1):
            if (x, y) in p_map_stem:
                m = p_map_stem[(x, y)]
                grid_v[(x, y)] = ring_indices[m]
            else:
                u = (x / K_STEM) * 2.0 - 1.0
                v_g = (y / K_STEM) * 2.0 - 1.0
                d = min(1.0, math.sqrt(u * u + v_g * v_g))
                px = c_pos[0] * (1.0 - d) + ring_positions[0][0] * d
                py = c_pos[1] * (1.0 - d) + ring_positions[0][1] * d
                pz = c_pos[2] * (1.0 - d) + ring_positions[0][2] * d
                v_idx = len(stem_verts)
                stem_verts.append((px, py, pz))
                grid_v[(x, y)] = v_idx

    for x in range(K_STEM):
        for y in range(K_STEM):
            g1 = grid_v[(x, y)]
            g2 = grid_v[(x + 1, y)]
            g3 = grid_v[(x + 1, y + 1)]
            g4 = grid_v[(x, y + 1)]
            if is_top:
                stem_faces.append((g1, g2, g3, g4))
            else:
                stem_faces.append((g1, g4, g3, g2))

add_stem_quad_cap(stem_grid_indices[0], is_top=False)
add_stem_quad_cap(stem_grid_indices[STEM_RINGS], is_top=True)

# ---------------------------------------------------------
# CREATE OBJECTS, JOIN & APPLY MODIFIERS
# ---------------------------------------------------------
body_mesh = bpy.data.meshes.new("Starfruit_Body")
body_mesh.from_pydata(body_verts, [], body_faces)
body_mesh.update()
body_obj = bpy.data.objects.new("Starfruit", body_mesh)
bpy.context.collection.objects.link(body_obj)

stem_mesh = bpy.data.meshes.new("Starfruit_Stem")
stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()
stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

# Smooth Shading
body_mesh.polygons.foreach_set('use_smooth', [True] * len(body_mesh.polygons))
stem_mesh.polygons.foreach_set('use_smooth', [True] * len(stem_mesh.polygons))

# Join Stem into Main Object
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
bpy.ops.object.join()

# Subdivision Surface Modifier for organic curves
subsurf = body_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Final Object Orientation
body_obj.rotation_euler = (math.radians(15), math.radians(-10), math.radians(20))
body_obj.location = (0.0, 0.0, 0.0)
