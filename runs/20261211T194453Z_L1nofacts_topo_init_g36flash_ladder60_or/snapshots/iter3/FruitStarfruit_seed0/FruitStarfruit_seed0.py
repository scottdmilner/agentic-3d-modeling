import bpy
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 64         # Longitudinal resolution along length
N_SEGS = 60          # Radial resolution (5 lobes * 12 segments = 60 verts/ring)

LENGTH = 0.16        # Total length along Z axis (16 cm)
R_CREST = 0.058      # Outer star wing crest radius (5.8 cm)
R_GROOVE = 0.015     # Inner valley groove radius (1.5 cm)
TWIST = math.radians(14)  # Organic spiral twist along Z

# Helper function: Transfinite Quad Grid Cap generator for clean all-quad end caps
def add_transfinite_quad_cap(verts, faces, ring_indices, is_top=True):
    N = len(ring_indices)
    K = N // 4

    boundary_map = {}
    for x in range(K):
        boundary_map[(x, 0)] = ring_indices[x]
    for y in range(K):
        boundary_map[(K, y)] = ring_indices[K + y]
    for x in range(K, 0, -1):
        boundary_map[(x, K)] = ring_indices[2 * K + (K - x)]
    for y in range(K, 0, -1):
        boundary_map[(0, y)] = ring_indices[3 * K + (K - y)]

    grid = {}
    for x in range(K + 1):
        for y in range(K + 1):
            if (x, y) in boundary_map:
                grid[(x, y)] = boundary_map[(x, y)]
            else:
                u = x / K
                w = y / K

                p_x0 = verts[boundary_map[(x, 0)]]
                p_xK = verts[boundary_map[(x, K)]]
                p_0y = verts[boundary_map[(0, y)]]
                p_Ky = verts[boundary_map[(K, y)]]

                p_00 = verts[boundary_map[(0, 0)]]
                p_K0 = verts[boundary_map[(K, 0)]]
                p_KK = verts[boundary_map[(K, K)]]
                p_0K = verts[boundary_map[(0, K)]]

                px = (1 - w) * p_x0[0] + w * p_xK[0] + (1 - u) * p_0y[0] + u * p_Ky[0] - \
                     ((1 - u) * (1 - w) * p_00[0] + u * (1 - w) * p_K0[0] + (1 - u) * w * p_0K[0] + u * w * p_KK[0])
                py = (1 - w) * p_x0[1] + w * p_xK[1] + (1 - u) * p_0y[1] + u * p_Ky[1] - \
                     ((1 - u) * (1 - w) * p_00[1] + u * (1 - w) * p_K0[1] + (1 - u) * w * p_0K[1] + u * w * p_KK[1])
                pz = (1 - w) * p_x0[2] + w * p_xK[2] + (1 - u) * p_0y[2] + u * p_Ky[2] - \
                     ((1 - u) * (1 - w) * p_00[2] + u * (1 - w) * p_K0[2] + (1 - u) * w * p_0K[2] + u * w * p_KK[2])

                idx = len(verts)
                verts.append((px, py, pz))
                grid[(x, y)] = idx

    for x in range(K):
        for y in range(K):
            g1 = grid[(x, y)]
            g2 = grid[(x + 1, y)]
            g3 = grid[(x + 1, y + 1)]
            g4 = grid[(x, y + 1)]

            if is_top:
                faces.append((g1, g2, g3, g4))
            else:
                faces.append((g1, g4, g3, g2))

# ---------------------------------------------------------
# BUILD STARFRUIT BODY GEOMETRY
# ---------------------------------------------------------
body_verts = []
body_faces = []
grid_indices = []

angle_per_lobe = 2.0 * math.pi / 5.0

for i in range(N_RINGS + 1):
    v = i / N_RINGS  # 0.0 at bottom tip to 1.0 at top tip
    z_raw = (v - 0.5) * LENGTH

    # Main longitudinal envelope curve (plump middle, tapered ends)
    E = math.sin(math.pi * v) ** 0.42

    # Top stem cavity depression
    if v > 0.86:
        t_cav = (v - 0.86) / 0.14
        z_cav = -0.008 * (math.sin(t_cav * math.pi / 2.0) ** 2)
    else:
        z_cav = 0.0

    # Organic subtle axis curvature and spiral twist
    x_off = 0.003 * math.sin(math.pi * v)
    y_off = 0.002 * (1.0 - math.cos(math.pi * v))
    twist_angle = (v - 0.5) * TWIST

    # Star prominence dampens smoothly right at extreme tips to ensure clean quad cap
    star_prominence = math.sin(math.pi * v) ** 0.25

    r_min = R_GROOVE * E
    r_max = (R_GROOVE + (R_CREST - R_GROOVE) * star_prominence) * E

    ring_v_indices = []
    for j in range(N_SEGS):
        theta = (j / N_SEGS) * 2.0 * math.pi

        # Determine angle relative to nearest lobe center
        rel_angle = (theta - twist_angle / 5.0) % angle_per_lobe
        rel_angle_centered = rel_angle - (angle_per_lobe / 2.0)
        a = rel_angle_centered / (angle_per_lobe / 2.0)  # in [-1, 1], 0 at crest center, +/-1 at valley
        abs_a = abs(a)

        # Fin profile: sharp outwards-extending wing crest and deep wide groove
        fin_profile = (1.0 - abs_a ** 0.45) ** 1.35

        r_local = r_min + (r_max - r_min) * fin_profile

        vx = x_off + r_local * math.cos(theta)
        vy = y_off + r_local * math.sin(theta)
        vz = z_raw + z_cav

        idx = len(body_verts)
        body_verts.append((vx, vy, vz))
        ring_v_indices.append(idx)

    grid_indices.append(ring_v_indices)

# Quad side faces connecting longitudinal rings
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

# Add clean quad grid caps at bottom and top tips
add_transfinite_quad_cap(body_verts, body_faces, grid_indices[0], is_top=False)
add_transfinite_quad_cap(body_verts, body_faces, grid_indices[N_RINGS], is_top=True)

# ---------------------------------------------------------
# BUILD STEM GEOMETRY
# ---------------------------------------------------------
stem_verts = []
stem_faces = []

STEM_RINGS = 12
STEM_SEGS = 12
STEM_LENGTH = 0.026
STEM_R_BASE = 0.0042
STEM_R_TIP = 0.0026

top_z_ring = grid_indices[N_RINGS]
top_center_pos = (
    sum(body_verts[idx][0] for idx in top_z_ring) / len(top_z_ring),
    sum(body_verts[idx][1] for idx in top_z_ring) / len(top_z_ring),
    sum(body_verts[idx][2] for idx in top_z_ring) / len(top_z_ring)
)

stem_grid_indices = []
for i in range(STEM_RINGS + 1):
    st = i / STEM_RINGS
    sz = top_center_pos[2] + st * STEM_LENGTH - 0.004  # Starts inside top cavity
    sx = top_center_pos[0] + 0.005 * (st ** 1.3)
    sy = top_center_pos[1] + 0.002 * math.sin(st * math.pi)
    sr = STEM_R_BASE * (1.0 - st) + STEM_R_TIP * st

    ring_v = []
    for j in range(STEM_SEGS):
        s_angle = (j / STEM_SEGS) * 2.0 * math.pi + st * 0.4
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

add_transfinite_quad_cap(stem_verts, stem_faces, stem_grid_indices[0], is_top=False)
add_transfinite_quad_cap(stem_verts, stem_faces, stem_grid_indices[STEM_RINGS], is_top=True)

# ---------------------------------------------------------
# CREATE BLENDER OBJECTS & JOIN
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

# Set smooth shading
for poly in body_mesh.polygons:
    poly.use_smooth = True
for poly in stem_mesh.polygons:
    poly.use_smooth = True

# Join stem into main object
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
bpy.ops.object.join()

# Add Subdivision Surface Modifier for smooth organic curves
subsurf = body_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Final Object Placement
body_obj.rotation_euler = (math.radians(12), math.radians(-8), math.radians(18))
body_obj.location = (0.0, 0.0, 0.0)
