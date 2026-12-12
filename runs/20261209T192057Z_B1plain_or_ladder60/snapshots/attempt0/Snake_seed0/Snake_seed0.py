import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def get_profile_size(u):
    """Returns (width, height) for the snake cross-section at normalized coordinate u in [0, 1]."""
    if u < 0.03:
        # Snout tip to widest head region
        t = u / 0.03
        t_smooth = 3 * t**2 - 2 * t**3
        w = 0.018 + (0.078 - 0.018) * t_smooth
        h = 0.014 + (0.036 - 0.014) * t_smooth
    elif u < 0.07:
        # Widest head to neck transition
        t = (u - 0.03) / 0.04
        t_smooth = 3 * t**2 - 2 * t**3
        w = 0.078 + (0.046 - 0.078) * t_smooth
        h = 0.036 + (0.034 - 0.036) * t_smooth
    elif u < 0.20:
        # Neck to maximum body girth
        t = (u - 0.07) / 0.13
        t_smooth = 3 * t**2 - 2 * t**3
        w = 0.046 + (0.070 - 0.046) * t_smooth
        h = 0.034 + (0.050 - 0.034) * t_smooth
    elif u < 0.55:
        # Main body section
        w = 0.070
        h = 0.050
    elif u < 0.85:
        # Tapering body towards tail
        t = (u - 0.55) / 0.30
        t_smooth = 3 * t**2 - 2 * t**3
        w = 0.070 + (0.026 - 0.070) * t_smooth
        h = 0.050 + (0.020 - 0.050) * t_smooth
    else:
        # Tail tip taper
        t = (u - 0.85) / 0.15
        factor = (1.0 - t) ** 1.8
        w = 0.026 * factor + 0.001
        h = 0.020 * factor + 0.001
    return w, h


# Spine path control points for S-curve (head elevated upper left, body sweeping down to tail)
ctrl_pts = [
    Vector((-1.50, 0.85, 0.75)),  # Snout tip
    Vector((-1.32, 0.78, 0.68)),  # Back of head / jaw
    Vector((-1.05, 0.62, 0.48)),  # Upper neck arching down
    Vector((-0.70, 0.35, 0.18)),  # Lower neck reaching floor
    Vector((-0.30, -0.05, 0.08)),  # S-curve loop 1
    Vector((0.20, -0.35, 0.06)),  # S-curve bottom apex
    Vector((0.70, -0.10, 0.05)),  # S-curve mid-transition
    Vector((1.15, 0.30, 0.04)),  # S-curve top apex
    Vector((1.55, 0.05, 0.03)),  # Sweeping down to tail
    Vector((1.85, -0.35, 0.01)),  # Tail tip
]

pts = [ctrl_pts[0]] + ctrl_pts + [ctrl_pts[-1]]

# Dense Catmull-Rom spline sampling
num_samples = 2000
dense_pts = []
num_segments = len(ctrl_pts) - 1
samples_per_seg = num_samples // num_segments

for i in range(num_segments):
    p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
    for s in range(samples_per_seg):
        t = s / samples_per_seg
        pt = 0.5 * (
            (2 * p1)
            + (-p0 + p2) * t
            + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
            + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3
        )
        dense_pts.append(pt)
dense_pts.append(ctrl_pts[-1])

# Arc length parameterization
arc_lengths = [0.0]
for i in range(1, len(dense_pts)):
    arc_lengths.append(arc_lengths[-1] + (dense_pts[i] - dense_pts[i - 1]).length)
total_length = arc_lengths[-1]

N_rings = 220
spine_pts = []
spine_u = []
target_dists = [i * total_length / (N_rings - 1) for i in range(N_rings)]

curr_idx = 0
for td in target_dists:
    while curr_idx < len(arc_lengths) - 1 and arc_lengths[curr_idx + 1] < td:
        curr_idx += 1
    if curr_idx >= len(arc_lengths) - 1:
        spine_pts.append(dense_pts[-1])
    else:
        l0, l1 = arc_lengths[curr_idx], arc_lengths[curr_idx + 1]
        factor = (td - l0) / (l1 - l0) if (l1 - l0) > 1e-8 else 0.0
        spine_pts.append(dense_pts[curr_idx].lerp(dense_pts[curr_idx + 1], factor))
    spine_u.append(td / total_length)

# Tangents, Normals, and Binormals along spine
tangents = []
for i in range(N_rings):
    if i == 0:
        tan = (spine_pts[1] - spine_pts[0]).normalized()
    elif i == N_rings - 1:
        tan = (spine_pts[-1] - spine_pts[-2]).normalized()
    else:
        tan = (spine_pts[i + 1] - spine_pts[i - 1]).normalized()
    tangents.append(tan)

normals = []
binormals = []
up_ref = Vector((0, 0, 1))

for i in range(N_rings):
    tan = tangents[i]
    proj_up = up_ref - tan * tan.dot(up_ref)
    if proj_up.length > 0.08:
        norm = proj_up.normalized()
    else:
        if i > 0:
            norm = normals[-1] - tan * tan.dot(normals[-1])
            norm = norm.normalized() if norm.length > 0.08 else Vector((0, 1, 0))
        else:
            norm = Vector((0, 1, 0))
    binorm = tan.cross(norm).normalized()
    normals.append(norm)
    binormals.append(binorm)

# Construct 3D mesh geometry in BMesh
bm = bmesh.new()
M = 24  # Cross-section resolution
ring_verts = []

for i in range(N_rings):
    u = spine_u[i]
    center = spine_pts[i]
    norm = normals[i]
    binorm = binormals[i]
    w, h = get_profile_size(u)

    r_verts = []
    for j in range(M):
        theta = 2.0 * math.pi * j / M
        sin_t = math.sin(theta)
        cos_t = math.cos(theta)

        curr_w = w
        curr_h = h

        # Head shaping: flatten ventral side and widen jaw angles
        if u < 0.05:
            if cos_t < 0:
                curr_h *= 0.85
            jaw_factor = 1.0 + 0.15 * (sin_t**2) * (1.0 - u / 0.05)
            curr_w *= jaw_factor

        pos = center + (curr_w * sin_t) * binorm + (curr_h * cos_t) * norm
        v = bm.verts.new(pos)
        r_verts.append(v)
    ring_verts.append(r_verts)

# Create quad faces along tubular body
for i in range(N_rings - 1):
    r1 = ring_verts[i]
    r2 = ring_verts[i + 1]
    for j in range(M):
        j_next = (j + 1) % M
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# Cap blunt rounded snout
snout_center = bm.verts.new(spine_pts[0] - tangents[0] * 0.015)
r0 = ring_verts[0]
for j in range(M):
    j_next = (j + 1) % M
    bm.faces.new([snout_center, r0[j_next], r0[j]])

# Cap tail tip
tail_center = bm.verts.new(spine_pts[-1] + tangents[-1] * 0.008)
r_last = ring_verts[-1]
for j in range(M):
    j_next = (j + 1) % M
    bm.faces.new([tail_center, r_last[j], r_last[j_next]])

# Center object horizontally and place base at ground level Z=0
all_coords = [v.co for v in bm.verts]
min_x = min(v.x for v in all_coords)
max_x = max(v.x for v in all_coords)
min_y = min(v.y for v in all_coords)
max_y = max(v.y for v in all_coords)
min_z = min(v.z for v in all_coords)

shift = Vector(((min_x + max_x) / 2.0, (min_y + max_y) / 2.0, min_z))
for v in bm.verts:
    v.co -= shift

# Finalize Mesh and Object
mesh = bpy.data.meshes.new("SnakeMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Snake", mesh)
bpy.context.collection.objects.link(obj)

# Smooth Shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Subdivision Surface Modifier for high detail
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.render_levels = 2
subsurf.levels = 2

# Deep Olive Green Matte Material
mat = bpy.data.materials.new(name="DeepOliveGreenSkin")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.10, 0.18, 0.04, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.04

obj.data.materials.append(mat)
