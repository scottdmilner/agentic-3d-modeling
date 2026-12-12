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
# Control points defining the sinuous S-curve:
# Head elevated at top-left (-X, +Z), body sweeping down and curving across,
# tapering to a very thin tail at bottom-right (+X, -Y, near Z=0).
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


# Sample dense points along Catmull-Rom spline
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

# Calculate cumulative distances for arc-length reparameterization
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
# 2. Parallel Transport Frame Construction (prevents twisting)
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
    """Calculates overall profile radius along body s in [0, 1]."""
    if s < 0.012:
        # Blunt rounded snout tip
        t_snout = s / 0.012
        return 0.016 + 0.038 * math.sin(t_snout * math.pi * 0.5)
    elif s < 0.040:
        # Head widening to jaw
        t_head = (s - 0.012) / 0.028
        return 0.054 + 0.022 * math.sin(t_head * math.pi)
    elif s < 0.075:
        # Neck constriction
        t_neck = (s - 0.040) / 0.035
        return 0.062 - 0.018 * math.sin(t_neck * math.pi * 0.5)
    elif s < 0.35:
        # Main body expansion
        t_body = (s - 0.075) / 0.275
        return 0.044 + 0.044 * math.sin(t_body * math.pi * 0.5)
    elif s < 0.65:
        # Midbody full thickness
        t_mid = (s - 0.35) / 0.30
        return 0.088 - 0.015 * (t_mid**2)
    else:
        # Continuous smooth taper down to thin tail tip
        t_tail = (s - 0.65) / 0.35
        decay = (1.0 - t_tail) ** 1.65
        return 0.073 * decay + 0.0025


def get_profile_shape(s, theta):
    """Returns (x, y) multipliers for bilateral flattening and head shape."""
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    if s < 0.065:
        # Head: dorso-ventrally flattened (wider than tall)
        h_fac = s / 0.065
        width_mult = 1.38 - 0.28 * h_fac
        height_mult = 0.68 + 0.32 * h_fac

        if sin_t > 0:
            sin_t *= 0.85  # Flatten top of head slightly
        x = cos_t * width_mult
        y = sin_t * height_mult
    else:
        # Body: subtle bilateral flattening (laterally compressed)
        width_mult = 0.86
        height_mult = 1.12

        if sin_t < 0:
            # Slightly flattened belly bottom
            sin_t = sin_t * 0.88 - 0.05 * (1.0 - cos_t * cos_t)

        x = cos_t * width_mult
        y = sin_t * height_mult

    return x, y


# ------------------------------------------------------------------------------
# 4. BMesh Generation (Snake Body Mesh)
# ------------------------------------------------------------------------------
mesh = bpy.data.meshes.new("SnakeMesh")
obj = bpy.data.objects.new("Snake", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_VERTS_RING = 24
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

# Cap snout (i = 0)
snout_center = bm.verts.new(spine_pts[0] - frames[0][0] * 0.008)
for j in range(N_VERTS_RING):
    j_next = (j + 1) % N_VERTS_RING
    bm.faces.new([snout_center, grid_verts[0][j_next], grid_verts[0][j]])

# Connect body rings with quad faces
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

# Cap tail tip (i = N_RINGS - 1)
tail_center = bm.verts.new(spine_pts[-1] + frames[-1][0] * 0.005)
for j in range(N_VERTS_RING):
    j_next = (j + 1) % N_VERTS_RING
    bm.faces.new([tail_center, grid_verts[-1][j], grid_verts[-1][j_next]])

# ------------------------------------------------------------------------------
# 5. Add Eyes on Head
# ------------------------------------------------------------------------------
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
    bmesh.ops.create_uvsphere(
        bm, u_segments=12, v_segments=8, radius=eye_r * 0.22, matrix=eye_mat
    )

# Finalize mesh geometry
bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# 6. Smooth Shading & Modifiers
# ------------------------------------------------------------------------------
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for ultra-smooth skin continuity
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
    # Deep uniform olive-green color
    principled.inputs["Base Color"].default_value = (0.12, 0.18, 0.05, 1.0)
    # Slightly matte surface finish
    principled.inputs["Roughness"].default_value = 0.42
    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = 0.30
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = 0.30

obj.data.materials.append(mat)

# Select object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
