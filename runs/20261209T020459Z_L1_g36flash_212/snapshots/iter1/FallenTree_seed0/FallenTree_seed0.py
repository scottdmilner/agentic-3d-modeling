import math
import random
import bmesh
import bpy
from mathutils import Vector, Matrix, Quaternion

# ---------------------------------------------------------
# Scene Reset
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

# ---------------------------------------------------------
# Utility Noise & Geometry Helpers
# ---------------------------------------------------------
def noise_3d(v):
    """Deterministic multi-octave 3D sine noise function."""
    x, y, z = v.x, v.y, v.z
    n1 = math.sin(x * 2.3 + y * 1.9 + z * 1.3)
    n2 = math.cos(x * 5.1 - y * 4.3 + z * 3.7) * 0.5
    n3 = math.sin(x * 12.7 + y * 9.1 - z * 11.3) * 0.25
    return (n1 + n2 + n3) / 1.75

def get_frame(tangent):
    """Generates an orthonormal basis (normal, binormal) given a tangent vector."""
    tangent = tangent.normalized()
    if tangent.length < 0.001:
        tangent = Vector((1, 0, 0))
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.85:
        up = Vector((0, 1, 0))
    norm = tangent.cross(up).normalized()
    binorm = tangent.cross(norm).normalized()
    return norm, binorm

def build_tube(bm, points, radii, num_sides=8, cap_end=True, bark_texture=True):
    """Constructs a 3D tube along a series of points with varying radii."""
    if len(points) < 2:
        return

    rings = []
    for i, (p, r) in enumerate(zip(points, radii)):
        if i < len(points) - 1:
            tangent = (points[i + 1] - p).normalized()
        else:
            tangent = (p - points[i - 1]).normalized()

        norm, binorm = get_frame(tangent)
        ring_verts = []

        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            r_eff = r

            if bark_texture and r > 0.025:
                disp_vec = Vector((p.x * 3.5, cos_a * 2.5, sin_a * 2.5))
                n_val = noise_3d(disp_vec) * 0.14
                r_eff = r * (1.0 + n_val)

            offset = norm * (cos_a * r_eff) + binorm * (sin_a * r_eff)
            v = bm.verts.new(p + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    if cap_end and len(rings) > 0:
        last_tangent = (points[-1] - points[-2]).normalized() if len(points) > 1 else Vector((1, 0, 0))
        tip_pos = points[-1] + last_tangent * (radii[-1] * 1.8)
        tip_v = bm.verts.new(tip_pos)
        last_ring = rings[-1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([last_ring[s], last_ring[s_next], tip_v])

def generate_branch_tree(bm, start_p, start_dir, start_r, length, depth=0, max_depth=3, num_sides=8):
    """Recursively generates tangled bare branches ending in pointed twigs with realistic proportions."""
    num_steps = random.randint(5, 8)
    points = [start_p]
    radii = [start_r]

    curr_p = start_p.copy()
    curr_dir = start_dir.normalized()
    curr_r = start_r
    step_len = length / num_steps

    for step in range(1, num_steps + 1):
        # Flattened wander: restrain vertical (+Z) wander so branches spread out naturally
        wander = Vector((
            random.uniform(-0.35, 0.35),
            random.uniform(-0.35, 0.35),
            random.uniform(-0.15, 0.12)
        ))
        curr_dir = (curr_dir + wander).normalized()
        curr_p = curr_p + curr_dir * step_len

        t = step / num_steps
        curr_r = max(0.008, start_r * (1.0 - 0.85 * t))

        points.append(curr_p.copy())
        radii.append(curr_r)

        # Chance to split into sub-branches
        if depth < max_depth and step >= 2 and step < num_steps and random.random() < 0.45:
            side_angle_dir = (curr_dir + Vector((
                random.uniform(-0.75, 0.75),
                random.uniform(-0.75, 0.75),
                random.uniform(-0.25, 0.25)
            ))).normalized()

            sub_r = curr_r * random.uniform(0.55, 0.72)
            sub_len = length * random.uniform(0.40, 0.65)
            generate_branch_tree(
                bm, curr_p.copy(), side_angle_dir, sub_r, sub_len,
                depth=depth + 1, max_depth=max_depth, num_sides=max(4, num_sides - 2)
            )

    build_tube(bm, points, radii, num_sides=num_sides, cap_end=True, bark_texture=True)

def create_3d_splinter(bm, base_center, norm, binorm, length, width, thickness):
    """Creates a volumetric 3D wood splinter shard projecting from the broken stump."""
    dir_len = Vector((
        -1.0,
        random.uniform(-0.2, 0.2),
        random.uniform(-0.2, 0.2)
    )).normalized()

    v0 = bm.verts.new(base_center - norm * (width * 0.5) - binorm * (thickness * 0.5))
    v1 = bm.verts.new(base_center + norm * (width * 0.5) - binorm * (thickness * 0.5))
    v2 = bm.verts.new(base_center + norm * (width * 0.5) + binorm * (thickness * 0.5))
    v3 = bm.verts.new(base_center - norm * (width * 0.5) + binorm * (thickness * 0.5))

    mid_pos = base_center + dir_len * (length * 0.45)
    v4 = bm.verts.new(mid_pos - norm * (width * 0.3) - binorm * (thickness * 0.3))
    v5 = bm.verts.new(mid_pos + norm * (width * 0.3) - binorm * (thickness * 0.3))
    v6 = bm.verts.new(mid_pos + norm * (width * 0.3) + binorm * (thickness * 0.3))
    v7 = bm.verts.new(mid_pos - norm * (width * 0.3) + binorm * (thickness * 0.3))

    tip_pos = base_center + dir_len * length
    v_tip = bm.verts.new(tip_pos)

    bm.faces.new([v3, v2, v1, v0])
    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v1, v2, v6, v5])
    bm.faces.new([v2, v3, v7, v6])
    bm.faces.new([v3, v0, v4, v7])
    bm.faces.new([v4, v5, v_tip])
    bm.faces.new([v5, v6, v_tip])
    bm.faces.new([v6, v7, v_tip])
    bm.faces.new([v7, v4, v_tip])

# ---------------------------------------------------------
# Main Mesh Construction
# ---------------------------------------------------------
bm = bmesh.new()

# 1. TRUNK GENERATION
N_rings = 110
N_verts = 32
rings = []
trunk_points = []
trunk_radii = []

for i in range(N_rings):
    t = i / (N_rings - 1)
    x = -4.0 + t * 8.0

    # Organic horizontal curvature along ground
    y = 0.25 * math.sin(t * math.pi * 1.5) + 0.12 * math.cos(t * math.pi * 3.2)
    z = 0.40 + 0.08 * math.sin(t * math.pi * 1.2) - 0.15 * ((t - 0.4) ** 2)

    p = Vector((x, y, z))
    trunk_points.append(p)

    r_base = 0.65 * (1.0 - 0.55 * t)
    if t < 0.15:
        r_base += 0.28 * ((0.15 - t) / 0.15) ** 2
    trunk_radii.append(max(0.20, r_base))

for i in range(N_rings):
    p = trunk_points[i]
    t = i / (N_rings - 1)
    r_base = trunk_radii[i]

    if i < N_rings - 1:
        tangent = (trunk_points[i + 1] - p).normalized()
    else:
        tangent = (p - trunk_points[i - 1]).normalized()

    norm, binorm = get_frame(tangent)
    ring_verts = []

    for s in range(N_verts):
        angle = 2.0 * math.pi * s / N_verts
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        furrow = 0.08 * math.sin(14 * angle + p.x * 0.9)
        ridge = 0.05 * math.sin(28 * angle)
        noise_val = 0.045 * noise_3d(Vector((p.x * 3.2, cos_a * 2.8, sin_a * 2.8)))

        r_eff = r_base * (1.0 + furrow + ridge + noise_val)
        v_pos = p + (norm * cos_a + binorm * sin_a) * r_eff

        # Apply irregular torn break offset to the leftmost trunk ring
        if i == 0:
            jagged_x = 0.18 * math.sin(5 * angle) + 0.12 * math.cos(11 * angle) + random.uniform(-0.06, 0.06)
            v_pos.x += jagged_x

        ring_verts.append(bm.verts.new(v_pos))

    rings.append(ring_verts)

# Create trunk faces
for i in range(N_rings - 1):
    r1 = rings[i]
    r2 = rings[i + 1]
    for s in range(N_verts):
        s_next = (s + 1) % N_verts
        bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

# 2. IRREGULAR JAGGED BROKEN STUMP (LEFT END, X ≈ -4.0)
left_center = trunk_points[0]
left_ring = rings[0]

# Inner stepped ring for torn wood fiber core
inner_ring_verts = []
for v in left_ring:
    recessed_p = left_center + (v.co - left_center) * 0.72 + Vector((0.15 + random.uniform(-0.05, 0.05), 0, 0))
    inner_ring_verts.append(bm.verts.new(recessed_p))

for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([left_ring[s], left_ring[s_next], inner_ring_verts[s_next], inner_ring_verts[s]])

center_v = bm.verts.new(left_center + Vector((0.25, 0, 0)))
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([inner_ring_verts[s], inner_ring_verts[s_next], center_v])

# Generate realistic 3D volumetric wood splinters protruding from the broken end
num_splinters = 32
for k in range(num_splinters):
    angle = random.uniform(0, 2.0 * math.pi)
    r_frac = random.uniform(0.15, 0.95)
    splinter_r = trunk_radii[0] * r_frac

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    base_pos = left_center + Vector((random.uniform(0.02, 0.18), cos_a * splinter_r, sin_a * splinter_r))
    norm_vec = Vector((0, cos_a, sin_a)).normalized()
    binorm_vec = Vector((0, -sin_a, cos_a)).normalized()

    s_len = random.uniform(0.25, 0.85)
    s_width = random.uniform(0.03, 0.09)
    s_thick = random.uniform(0.015, 0.04)

    create_3d_splinter(bm, base_pos, norm_vec, binorm_vec, s_len, s_width, s_thick)

# Right end cap
right_center = trunk_points[-1]
right_ring = rings[-1]
r_center_v = bm.verts.new(right_center)
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([right_ring[s_next], right_ring[s], r_center_v])

# 3. ROOT FLARES AT BASE
root_angles = [-2.2, -1.3, -0.4, 0.6, 1.7, 2.5]
for angle in root_angles:
    root_start = trunk_points[3] + Vector((0, math.cos(angle) * 0.45, math.sin(angle) * 0.45))
    root_dir = Vector((-random.uniform(0.3, 0.6), math.cos(angle) * 1.1, math.sin(angle) * 1.1 - 0.35)).normalized()

    root_pts = [root_start]
    root_rads = [0.20]
    curr = root_start.copy()

    for r_step in range(4):
        curr += root_dir * 0.32 + Vector((0, 0, -0.06))
        root_pts.append(curr.copy())
        root_rads.append(0.20 * (1.0 - (r_step + 1) / 4.0))

    build_tube(bm, root_pts, root_rads, num_sides=6, cap_end=True, bark_texture=True)

# 4. TANGLED BARE BRANCH NETWORK (MODERATED VERTICAL EXTENT)
num_primary_branches = 18
for b_idx in range(num_primary_branches):
    t_branch = 0.12 + (b_idx / num_primary_branches) * 0.82
    ring_idx = int(t_branch * (N_rings - 1))

    p_trunk = trunk_points[ring_idx]
    r_trunk = trunk_radii[ring_idx]

    b_angle = random.uniform(-math.pi * 0.85, math.pi * 0.85)
    if b_idx % 3 == 0:
        # Branch pointing down towards ground for log support
        dir_vector = Vector((
            random.uniform(-0.4, 0.4),
            math.sin(b_angle),
            -abs(math.cos(b_angle)) * 0.5
        )).normalized()
    else:
        # Upward and outward branches flattened horizontally to keep vertical height proportional
        dir_vector = Vector((
            random.uniform(-0.5, 0.5),
            math.sin(b_angle) * 0.95,
            math.cos(b_angle) * 0.35 + random.uniform(0.05, 0.25)
        )).normalized()

    start_pos = p_trunk + dir_vector * (r_trunk * 0.7)
    branch_r = max(0.03, r_trunk * random.uniform(0.25, 0.38))
    # Moderate branch length so vertical bounding height remains proportional to log width/length
    branch_len = random.uniform(1.2, 2.2)

    generate_branch_tree(bm, start_pos, dir_vector, branch_r, branch_len, depth=0, max_depth=3, num_sides=8)

# 5. PEELING BARK FLAKES
num_flakes = 40
for _ in range(num_flakes):
    t_f = random.uniform(0.08, 0.90)
    idx_f = int(t_f * (N_rings - 1))
    p_f = trunk_points[idx_f]
    r_f = trunk_radii[idx_f]

    ang_f = random.uniform(0, 2.0 * math.pi)
    norm_f = Vector((0, math.cos(ang_f), math.sin(ang_f))).normalized()
    binorm_f = Vector((1, 0, 0))

    center_f = p_f + norm_f * (r_f * 0.98)

    flake_len = random.uniform(0.18, 0.35)
    flake_w = random.uniform(0.04, 0.09)
    lift = random.uniform(0.04, 0.12)

    v1 = bm.verts.new(center_f - binorm_f * (flake_w * 0.5))
    v2 = bm.verts.new(center_f + binorm_f * (flake_w * 0.5))

    mid_pos = center_f + Vector((flake_len * 0.5, 0, 0)) + norm_f * (lift * 0.6)
    v3 = bm.verts.new(mid_pos - binorm_f * (flake_w * 0.5))
    v4 = bm.verts.new(mid_pos + binorm_f * (flake_w * 0.5))

    tip_pos = center_f + Vector((flake_len, 0, 0)) + norm_f * lift
    v5 = bm.verts.new(tip_pos - binorm_f * (flake_w * 0.3))
    v6 = bm.verts.new(tip_pos + binorm_f * (flake_w * 0.3))

    bm.faces.new([v1, v2, v4, v3])
    bm.faces.new([v3, v4, v6, v5])

# Recalculate face normals and enable smooth shading
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

# ---------------------------------------------------------
# Create Mesh & Object
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("FallenTreeMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("FallenTree", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Adjust object location so lowest point touches Z = 0
min_z = min((v.co.z for v in mesh.vertices), default=0.0)
obj.location.z -= min_z

# ---------------------------------------------------------
# Material Setup (Warm Sandy Tan-Brown Bark)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="SandyTanBarkMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    principled.inputs["Base Color"].default_value = (0.62, 0.46, 0.30, 1.0)
    principled.inputs["Roughness"].default_value = 0.92

obj.data.materials.append(mat)