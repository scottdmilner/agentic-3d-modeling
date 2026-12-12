import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing objects and materials from scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ------------------------------------------------------------------------------
# 1. Curve Setup & Arc-Length Sampling for Snake Spine
# ------------------------------------------------------------------------------
ctrl_pts = [
    Vector((-1.60, 0.30, 1.30)),  # Snout tip
    Vector((-1.42, 0.45, 1.22)),  # Head center / jaw
    Vector((-1.18, 0.62, 1.05)),  # Neck upper curve
    Vector((-0.80, 0.75, 0.70)),  # Neck descending curve
    Vector((-0.35, 0.68, 0.35)),  # Lower neck entering ground loop
    Vector((0.05, 0.38, 0.18)),  # First ground bend
    Vector((0.45, -0.25, 0.14)),  # S-curve mid crossing
    Vector((0.85, -0.70, 0.12)),  # Right crest of main body loop
    Vector((1.30, -0.65, 0.10)),  # Bottom bend
    Vector((1.65, -0.15, 0.08)),  # Sweeping back up
    Vector((1.95, 0.20, 0.05)),  # Tail loop turn
    Vector((2.25, -0.10, 0.03)),  # Tail sweep right
    Vector((2.50, -0.35, 0.02)),  # Tail tip
]


def catmull_rom(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


padded = [ctrl_pts[0]] + ctrl_pts + [ctrl_pts[-1]]
raw_samples = []
num_segments = len(ctrl_pts) - 1
samples_per_seg = 24

for i in range(num_segments):
    p0, p1, p2, p3 = (
        padded[i],
        padded[i + 1],
        padded[i + 2],
        padded[i + 3],
    )
    for j in range(samples_per_seg):
        u = j / float(samples_per_seg)
        raw_samples.append(catmull_rom(p0, p1, p2, p3, u))
raw_samples.append(ctrl_pts[-1])

cum_dist = [0.0]
for i in range(1, len(raw_samples)):
    d = (raw_samples[i] - raw_samples[i - 1]).length
    cum_dist.append(cum_dist[-1] + d)

total_length = cum_dist[-1]
N_RINGS = 180

spine_pts = []
for k in range(N_RINGS):
    target_d = (k / float(N_RINGS - 1)) * total_length
    idx = 0
    while idx < len(cum_dist) - 2 and cum_dist[idx + 1] < target_d:
        idx += 1
    d0, d1 = cum_dist[idx], cum_dist[idx + 1]
    fac = (target_d - d0) / (d1 - d0) if (d1 > d0) else 0.0
    pt = raw_samples[idx].lerp(raw_samples[idx + 1], fac)
    spine_pts.append(pt)

# ------------------------------------------------------------------------------
# 2. Parallel Transport Frame Construction
# ------------------------------------------------------------------------------
frames = []
T0 = (spine_pts[1] - spine_pts[0]).normalized()
up_ref = Vector((0, 0, 1))
if abs(T0.dot(up_ref)) > 0.85:
    up_ref = Vector((0, 1, 0))

N0 = (up_ref - T0 * T0.dot(up_ref)).normalized()
B0 = T0.cross(N0).normalized()
frames.append((T0, N0, B0))

for i in range(1, N_RINGS):
    prev_T, prev_N, prev_B = frames[-1]
    if i < N_RINGS - 1:
        T = (spine_pts[i + 1] - spine_pts[i - 1]).normalized()
    else:
        T = (spine_pts[i] - spine_pts[i - 1]).normalized()

    N = prev_N - T * T.dot(prev_N)
    if N.length < 1e-5:
        N = prev_N
    else:
        N.normalize()
    B = T.cross(N).normalized()
    frames.append((T, N, B))


# ------------------------------------------------------------------------------
# 3. Shape Profiles & Tapering Functions
# ------------------------------------------------------------------------------
def get_snake_radius(s):
    if s < 0.012:
        t_snout = s / 0.012
        return 0.016 + 0.038 * math.sin(t_snout * math.pi * 0.5)
    elif s < 0.040:
        t_head = (s - 0.012) / 0.028
        return 0.054 + 0.022 * math.sin(t_head * math.pi)
    elif s < 0.075:
        t_neck = (s - 0.040) / 0.035
        return 0.062 - 0.018 * math.sin(t_neck * math.pi * 0.5)
    elif s < 0.35:
        t_body = (s - 0.075) / 0.275
        return 0.044 + 0.044 * math.sin(t_body * math.pi * 0.5)
    elif s < 0.65:
        t_mid = (s - 0.35) / 0.30
        return 0.088 - 0.015 * (t_mid**2)
    else:
        t_tail = (s - 0.65) / 0.35
        decay = (1.0 - t_tail) ** 1.65
        return 0.073 * decay + 0.0025


def get_profile_shape(s, theta):
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    if s < 0.065:
        h_fac = s / 0.065
        width_mult = 1.38 - 0.28 * h_fac
        height_mult = 0.68 + 0.32 * h_fac
        if sin_t > 0:
            sin_t *= 0.85
        x = cos_t * width_mult
        y = sin_t * height_mult
    else:
        width_mult = 0.86
        height_mult = 1.12
        if sin_t < 0:
            sin_t = sin_t * 0.88 - 0.05 * (1.0 - cos_t * cos_t)
        x = cos_t * width_mult
        y = sin_t * height_mult

    return x, y


# ------------------------------------------------------------------------------
# 4. Topology Helpers: All-Quad Sphere and Quad Grid Cap
# ------------------------------------------------------------------------------
def create_quad_sphere(bm, radius=1.0, matrix=None):
    """Generates a 2x2 per-face spherized cube (24 quad faces, 0 triangles, max valence 4)."""
    v_grid = {}
    for i in range(3):
        for j in range(3):
            for k in range(3):
                if i == 1 and j == 1 and k == 1:
                    continue
                dir_vec = Vector((i - 1.0, j - 1.0, k - 1.0)).normalized()
                pt = dir_vec * radius
                if matrix:
                    pt = matrix @ pt
                v_grid[(i, j, k)] = bm.verts.new(pt)

    def add_q(v1, v2, v3, v4):
        bm.faces.new([v1, v2, v3, v4])

    # +Z face
    for i in range(2):
        for j in range(2):
            add_q(
                v_grid[(i, j, 2)],
                v_grid[(i + 1, j, 2)],
                v_grid[(i + 1, j + 1, 2)],
                v_grid[(i, j + 1, 2)],
            )
    # -Z face
    for i in range(2):
        for j in range(2):
            add_q(
                v_grid[(i, j + 1, 0)],
                v_grid[(i + 1, j + 1, 0)],
                v_grid[(i + 1, j, 0)],
                v_grid[(i, j, 0)],
            )
    # +X face
    for j in range(2):
        for k in range(2):
            add_q(
                v_grid[(2, j, k)],
                v_grid[(2, j + 1, k)],
                v_grid[(2, j + 1, k + 1)],
                v_grid[(2, j, k + 1)],
            )
    # -X face
    for j in range(2):
        for k in range(2):
            add_q(
                v_grid[(0, j, k + 1)],
                v_grid[(0, j + 1, k + 1)],
                v_grid[(0, j + 1, k)],
                v_grid[(0, j, k)],
            )
    # +Y face
    for i in range(2):
        for k in range(2):
            add_q(
                v_grid[(i + 1, 2, k)],
                v_grid[(i, 2, k)],
                v_grid[(i, 2, k + 1)],
                v_grid[(i + 1, 2, k + 1)],
            )
    # -Y face
    for i in range(2):
        for k in range(2):
            add_q(
                v_grid[(i, 0, k)],
                v_grid[(i + 1, 0, k)],
                v_grid[(i + 1, 0, k + 1)],
                v_grid[(i, 0, k + 1)],
            )


def cap_ring_with_quad_grid(bm, ring_verts, center_pt, frame, dome_sign, r_avg):
    """Fills a 16-vertex end ring with a smooth 4x4 quad grid dome cap (16 quads, 0 tris)."""
    T, N, B = frame
    dome_height = r_avg * 0.70

    g = [[None for _ in range(5)] for _ in range(5)]
    perim = ring_verts

    # Map ring perimeter to 5x5 grid boundary
    g[0][0] = perim[0]
    g[1][0] = perim[1]
    g[2][0] = perim[2]
    g[3][0] = perim[3]
    g[4][0] = perim[4]
    g[4][1] = perim[5]
    g[4][2] = perim[6]
    g[4][3] = perim[7]
    g[4][4] = perim[8]
    g[3][4] = perim[9]
    g[2][4] = perim[10]
    g[1][4] = perim[11]
    g[0][4] = perim[12]
    g[0][3] = perim[13]
    g[0][2] = perim[14]
    g[0][1] = perim[15]

    # Create 9 interior quad vertices
    for i in range(1, 4):
        for j in range(1, 4):
            u = (i - 2.0) / 2.0
            v = (j - 2.0) / 2.0
            r_frac = math.sqrt(u * u + v * v) / 0.70710678
            r_frac = min(1.0, max(0.0, r_frac))
            bulge = dome_height * (1.0 - r_frac * r_frac)
            pos = (
                center_pt
                + B * (u * 1.8 * r_avg)
                + N * (v * 1.8 * r_avg)
                + T * (dome_sign * bulge)
            )
            g[i][j] = bm.verts.new(pos)

    # Add 16 quad faces
    for i in range(4):
        for j in range(4):
            if dome_sign < 0:
                bm.faces.new([g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]])
            else:
                bm.faces.new([g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]])


# ------------------------------------------------------------------------------
# 5. BMesh Generation (Body Tube, Quad Caps, Eyes)
# ------------------------------------------------------------------------------
mesh = bpy.data.meshes.new("SnakeMesh")
obj = bpy.data.objects.new("Snake", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_VERTS_RING = 16
grid_verts = []

for i in range(N_RINGS):
    s = i / float(N_RINGS - 1)
    pos = spine_pts[i]
    T, N, B = frames[i]
    r = get_snake_radius(s)

    ring = []
    for j in range(N_VERTS_RING):
        theta = (j / float(N_VERTS_RING)) * 2.0 * math.pi
        rx, ry = get_profile_shape(s, theta)
        v_pos = pos + B * (rx * r) + N * (ry * r)
        v = bm.verts.new(v_pos)
        ring.append(v)
    grid_verts.append(ring)

# Connect rings with 100% quad faces
for i in range(N_RINGS - 1):
    r1 = grid_verts[i]
    r2 = grid_verts[i + 1]
    for j in range(N_VERTS_RING):
        j_next = (j + 1) % N_VERTS_RING
        v1 = r1[j]
        v2 = r1[j_next]
        v3 = r2[j_next]
        v4 = r2[j]
        bm.faces.new([v1, v2, v3, v4])

# Cap snout with 4x4 quad grid dome
cap_ring_with_quad_grid(
    bm,
    grid_verts[0],
    spine_pts[0],
    frames[0],
    dome_sign=-1.0,
    r_avg=get_snake_radius(0.0),
)

# Cap tail with 4x4 quad grid dome
cap_ring_with_quad_grid(
    bm,
    grid_verts[-1],
    spine_pts[-1],
    frames[-1],
    dome_sign=1.0,
    r_avg=get_snake_radius(1.0),
)

# Add eyes using quad spheres (no UV poles)
eye_s = 0.026
eye_idx = int(eye_s * (N_RINGS - 1))
eye_pos_center = spine_pts[eye_idx]
eye_T, eye_N, eye_B = frames[eye_idx]
eye_r = get_snake_radius(eye_s)

for side in [-1, 1]:  # Right (+1), Left (-1)
    eye_offset = (
        eye_pos_center
        + eye_B * (side * eye_r * 0.92)
        + eye_N * (eye_r * 0.22)
        + eye_T * (eye_r * 0.12)
    )
    eye_mat = Matrix.Translation(eye_offset)
    create_quad_sphere(bm, radius=eye_r * 0.22, matrix=eye_mat)

# Finalize mesh geometry
bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# 6. Smooth Shading & Modifiers
# ------------------------------------------------------------------------------
for poly in mesh.polygons:
    poly.use_smooth = True

subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# ------------------------------------------------------------------------------
# 7. Material Definition (Uniform Deep Olive-Green, Smooth Matte)
# ------------------------------------------------------------------------------
mat = bpy.data.materials.new(name="DeepOliveGreenMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    principled.inputs["Base Color"].default_value = (0.12, 0.18, 0.05, 1.0)
    principled.inputs["Roughness"].default_value = 0.42
    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = 0.30
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = 0.30

obj.data.materials.append(mat)

# Select object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
