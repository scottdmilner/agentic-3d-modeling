import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing objects and materials
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ------------------------------------------------------------------------------
# 1. Smooth S-Curve Spine Definition
# ------------------------------------------------------------------------------
ctrl_pts = [
    Vector((-1.35, -0.35, 0.95)),  # Snout tip (elevated top-left)
    Vector((-1.15, -0.25, 0.85)),  # Head / Jaw
    Vector((-0.85, 0.05, 0.65)),   # Upper neck curve
    Vector((-0.45, 0.42, 0.38)),   # Descending neck curve
    Vector((0.00, 0.45, 0.18)),    # Body top curve
    Vector((0.45, 0.10, 0.08)),    # Midbody crossing
    Vector((0.85, -0.35, 0.04)),   # Lower curve bend
    Vector((1.25, -0.30, 0.02)),   # Tail sweep start
    Vector((1.55, -0.05, 0.01)),   # Tail tip curve (bottom right)
    Vector((1.75, 0.12, 0.00)),    # Thin tail tip end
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
samples_per_seg = 32

for i in range(num_segments):
    p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
    for j in range(samples_per_seg):
        u = j / float(samples_per_seg)
        raw_samples.append(catmull_rom(p0, p1, p2, p3, u))
raw_samples.append(ctrl_pts[-1])

cum_dist = [0.0]
for i in range(1, len(raw_samples)):
    cum_dist.append(cum_dist[-1] + (raw_samples[i] - raw_samples[i - 1]).length)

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
    spine_pts.append(raw_samples[idx].lerp(raw_samples[idx + 1], fac))

# ------------------------------------------------------------------------------
# 2. Frame Alignment (Rotation Minimizing Frame)
# ------------------------------------------------------------------------------
frames = []
T0 = (spine_pts[1] - spine_pts[0]).normalized()
up_ref = Vector((0, 0, 1))
if abs(T0.dot(up_ref)) > 0.8:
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

    v = prev_T.cross(T)
    if v.length > 1e-6:
        angle = math.atan2(v.length, prev_T.dot(T))
        axis = v.normalized()
        rot = Matrix.Rotation(angle, 3, axis)
        N = (rot @ prev_N).normalized()
        B = (rot @ prev_B).normalized()
    else:
        N, B = prev_N, prev_B
    frames.append((T, N, B))

# ------------------------------------------------------------------------------
# 3. Radius & Profile Shaping
# ------------------------------------------------------------------------------
def get_snake_radius(s):
    """Smooth realistic snake tapering from blunt head to thin tail."""
    if s < 0.015:
        # Blunt snout tip
        t = s / 0.015
        return 0.012 + 0.028 * math.sin(t * math.pi * 0.5)
    elif s < 0.05:
        # Head width
        t = (s - 0.015) / 0.035
        return 0.040 + 0.014 * math.sin(t * math.pi)
    elif s < 0.10:
        # Neck constriction
        t = (s - 0.05) / 0.05
        return 0.045 - 0.012 * math.sin(t * math.pi * 0.5)
    elif s < 0.50:
        # Main body expansion
        t = (s - 0.10) / 0.40
        return 0.033 + 0.035 * math.sin(t * math.pi * 0.5)
    else:
        # Continuous smooth taper to fine tail tip
        t = (s - 0.50) / 0.50
        decay = (1.0 - t) ** 1.8
        return 0.068 * decay + 0.0015

def get_profile_shape(s, theta):
    """Bilateral flattening and flattened head shape."""
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    if s < 0.06:
        # Head: slightly flattened dorso-ventrally (wider than tall)
        width_mult = 1.35
        height_mult = 0.75
    else:
        # Body: subtle bilateral flattening (slightly taller than wide)
        width_mult = 0.88
        height_mult = 1.10
        if sin_t < 0:
            # Flat belly
            sin_t *= 0.88

    return cos_t * width_mult, sin_t * height_mult

# ------------------------------------------------------------------------------
# 4. Construct Snake Mesh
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

# Cap snout
snout_v = bm.verts.new(spine_pts[0] - frames[0][0] * 0.005)
for j in range(N_VERTS_RING):
    j_next = (j + 1) % N_VERTS_RING
    bm.faces.new([snout_v, grid_verts[0][j_next], grid_verts[0][j]])

# Loft body rings
for i in range(N_RINGS - 1):
    r1, r2 = grid_verts[i], grid_verts[i + 1]
    for j in range(N_VERTS_RING):
        j_next = (j + 1) % N_VERTS_RING
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# Cap tail
tail_v = bm.verts.new(spine_pts[-1] + frames[-1][0] * 0.003)
for j in range(N_VERTS_RING):
    j_next = (j + 1) % N_VERTS_RING
    bm.faces.new([tail_v, grid_verts[-1][j], grid_verts[-1][j_next]])

# Add subtle eyes integrated on head
eye_s = 0.032
eye_idx = int(eye_s * (N_RINGS - 1))
eye_pos = spine_pts[eye_idx]
e_T, e_N, e_B = frames[eye_idx]
e_r = get_snake_radius(eye_s)

for side in [-1, 1]:
    eye_center = eye_pos + e_B * (side * e_r * 1.1) + e_N * (e_r * 0.25) + e_T * (e_r * 0.1)
    mat_eye = Matrix.Translation(eye_center)
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=e_r * 0.18, matrix=mat_eye)

bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# 5. Smooth Shading & Modifiers
# ------------------------------------------------------------------------------
for p in mesh.polygons:
    p.use_smooth = True

subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# ------------------------------------------------------------------------------
# 6. Deep Olive Green Material
# ------------------------------------------------------------------------------
mat = bpy.data.materials.new(name="DeepOliveGreenMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Linear RGB for uniform deep olive-green
    principled.inputs["Base Color"].default_value = (0.035, 0.055, 0.012, 1.0)
    principled.inputs["Roughness"].default_value = 0.45
    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = 0.25
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = 0.25

obj.data.materials.append(mat)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)