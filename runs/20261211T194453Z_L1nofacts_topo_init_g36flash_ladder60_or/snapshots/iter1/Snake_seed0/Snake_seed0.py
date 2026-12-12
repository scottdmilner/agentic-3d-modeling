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
# 1. Spine Curve & Arc-Length Sampling
# ------------------------------------------------------------------------------
# Snake pose: head elevated at upper-left (-X, +Z), body sweeping downward in sinuous S-curve,
# tapering to thin tail at bottom-right (+X, -Z/near ground).
ctrl_pts = [
    Vector((-1.50, 0.20, 1.25)),  # Snout tip
    Vector((-1.32, 0.38, 1.15)),  # Head center / jaw
    Vector((-1.05, 0.55, 0.95)),  # Neck upper curve
    Vector((-0.68, 0.62, 0.60)),  # Neck descending curve
    Vector((-0.25, 0.50, 0.28)),  # Lower neck entering ground level
    Vector((0.15, 0.18, 0.14)),   # First ground S-turn
    Vector((0.55, -0.38, 0.12)),  # Mid body crossing
    Vector((0.98, -0.68, 0.10)),  # Right turn crest
    Vector((1.42, -0.52, 0.08)),  # Bottom curve loop
    Vector((1.78, -0.10, 0.06)),  # Sweeping back right
    Vector((2.10, 0.15, 0.04)),   # Tail loop curve
    Vector((2.38, -0.15, 0.02)),  # Tail sweep right
    Vector((2.60, -0.38, 0.01)),  # Tail tip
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


# Dense sampling of Catmull-Rom spline
padded = [ctrl_pts[0]] + ctrl_pts + [ctrl_pts[-1]]
raw_samples = []
num_segments = len(ctrl_pts) - 1
samples_per_seg = 32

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

# Cumulative distances for uniform arc-length reparameterization
cum_dist = [0.0]
for i in range(1, len(raw_samples)):
    d = (raw_samples[i] - raw_samples[i - 1]).length
    cum_dist.append(cum_dist[-1] + d)

total_length = cum_dist[-1]
N_RINGS = 200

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
# 2. Parallel Transport Frame (Zero Twisting along Spine)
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
# 3. Radius Profile & Shape Functions
# ------------------------------------------------------------------------------
def get_snake_radius(s):
    """Calculates cross-sectional radius along length parameter s in [0, 1]."""
    if s < 0.015:
        # Blunt rounded snout tip
        t = s / 0.015
        return 0.008 + (0.052 - 0.008) * math.sin(t * math.pi * 0.5)
    elif s < 0.045:
        # Head widening to jaw
        t = (s - 0.015) / 0.030
        return 0.052 + 0.010 * math.sin(t * math.pi)
    elif s < 0.080:
        # Neck constriction
        t = (s - 0.045) / 0.035
        return 0.052 - 0.016 * math.sin(t * math.pi * 0.5)
    elif s < 0.35:
        # Neck expanding to main body
        t = (s - 0.080) / 0.270
        return 0.036 + 0.029 * math.sin(t * math.pi * 0.5)
    elif s < 0.60:
        # Full body thickness
        t = (s - 0.35) / 0.250
        return 0.065 - 0.005 * (t**2)
    else:
        # Smooth tail taper down to tiny tip
        t = (s - 0.60) / 0.400
        decay = (1.0 - t) ** 1.85
        return 0.060 * decay + 0.0025


def get_profile_shape(s, theta):
    """Bilateral flattening and serpentine cross-section shape."""
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    if s < 0.060:
        # Head: broader width, slightly flattened vertically
        width_mult = 1.35
        height_mult = 0.72
        if sin_t > 0:
            sin_t *= 0.85
    else:
        # Body: subtle bilateral flattening (taller than wide, flat belly)
        width_mult = 0.88
        height_mult = 1.10
        if sin_t < 0:
            sin_t *= 0.88

    return cos_t * width_mult, sin_t * height_mult


# ------------------------------------------------------------------------------
# 4. Mesh Construction in BMesh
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

# Create body quad rings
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

# Snout tip cap
snout_tip = bm.verts.new(spine_pts[0] - frames[0][0] * 0.006)
for j in range(N_VERTS_RING):
    j_next = (j + 1) % N_VERTS_RING
    bm.faces.new([grid_verts[0][j_next], grid_verts[0][j], snout_tip])

# Tail tip cap
tail_tip = bm.verts.new(spine_pts[-1] + frames[-1][0] * 0.003)
for j in range(N_VERTS_RING):
    j_next = (j + 1) % N_VERTS_RING
    bm.faces.new([grid_verts[-1][j], grid_verts[-1][j_next], tail_tip])

# ------------------------------------------------------------------------------
# 5. Eyes Generation
# ------------------------------------------------------------------------------
eye_s = 0.025
eye_idx = int(eye_s * (N_RINGS - 1))
eye_pos_center = spine_pts[eye_idx]
eye_T, eye_N, eye_B = frames[eye_idx]
eye_r = get_snake_radius(eye_s)

for side in [-1, 1]:  # Right (+1), Left (-1)
    eye_offset = (
        eye_pos_center
        + eye_B * (side * eye_r * 0.96)
        + eye_N * (eye_r * 0.22)
        + eye_T * (eye_r * 0.12)
    )
    eye_mat = Matrix.Translation(eye_offset)
    bmesh.ops.create_icosphere(
        bm, subdivisions=2, radius=eye_r * 0.20, matrix=eye_mat
    )

# ------------------------------------------------------------------------------
# 6. Finalize Geometry & Apply Smooth Shading
# ------------------------------------------------------------------------------
bm.normal_update()
bm.to_mesh(mesh)
bm.free()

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
    # Uniform deep olive green
    principled.inputs["Base Color"].default_value = (0.10, 0.16, 0.04, 1.0)
    principled.inputs["Roughness"].default_value = 0.38
    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = 0.35
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = 0.35

obj.data.materials.append(mat)

# Make generated object active
bpy.context.view_layer.objects.active = obj
obj.select_set(True)