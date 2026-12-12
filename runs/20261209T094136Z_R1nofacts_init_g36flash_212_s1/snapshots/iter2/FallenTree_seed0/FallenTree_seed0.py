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
                n_val = noise_3d(disp_vec) * 0.12
                r_eff = r * (1.0 + n_val)

            offset = norm * (cos_a * r_eff) + binorm * (sin_a * r_eff)
            v = bm.verts.new(p + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    # Quad faces connecting rings
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    # Pointed tip cap for small twigs/branches
    if cap_end and len(rings) > 0:
        last_tangent = (points[-1] - points[-2]).normalized() if len(points) > 1 else Vector((1, 0, 0))
        tip_pos = points[-1] + last_tangent * (radii[-1] * 2.0)
        tip_v = bm.verts.new(tip_pos)
        last_ring = rings[-1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([last_ring[s], last_ring[s_next], tip_v])

def generate_branch_tree(bm, start_p, start_dir, start_r, length, depth=0, max_depth=3, num_sides=8):
    """Recursively generates natural bare branches radiating outward from the trunk."""
    num_steps = random.randint(6, 9)
    points = [start_p]
    radii = [start_r]

    curr_p = start_p.copy()
    curr_dir = start_dir.normalized()
    curr_r = start_r
    step_len = length / num_steps

    for step in range(1, num_steps + 1):
        # Prevent branches from going too far into the ground
        ground_deflect = 0.0
        if curr_p.z < 0.15 and curr_dir.z < 0.0:
            ground_deflect = 0.25

        wander = Vector((
            random.uniform(-0.15, 0.15),
            random.uniform(-0.15, 0.15),
            random.uniform(-0.08, 0.15) + ground_deflect
        ))
        curr_dir = (curr_dir + wander).normalized()
        curr_p = curr_p + curr_dir * step_len

        t = step / num_steps
        curr_r = max(0.008, start_r * (1.0 - 0.85 * t))

        points.append(curr_p.copy())
        radii.append(curr_r)

        # Chance to split into sub-branches naturally diverging
        if depth < max_depth and step >= 2 and step < num_steps and random.random() < 0.52:
            norm, binorm = get_frame(curr_dir)
            split_angle = random.uniform(math.radians(25), math.radians(55))
            rot_around_axis = random.uniform(0, 2 * math.pi)

            side_dir = (curr_dir * math.cos(split_angle) +
                        (norm * math.cos(rot_around_axis) + binorm * math.sin(rot_around_axis)) * math.sin(split_angle)).normalized()

            sub_r = curr_r * random.uniform(0.55, 0.75)
            sub_len = length * random.uniform(0.50, 0.75)
            generate_branch_tree(
                bm, curr_p.copy(), side_dir, sub_r, sub_len,
                depth=depth + 1, max_depth=max_depth, num_sides=max(4, num_sides - 2)
            )

    build_tube(bm, points, radii, num_sides=num_sides, cap_end=True, bark_texture=True)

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
    x = -4.0 + t * 7.5

    # Organic horizontal curvature (slight curve along log lying on ground)
    y = 0.22 * math.sin(t * math.pi * 1.5) + 0.10 * math.cos(t * math.pi * 3.2)
    z = 0.45 + 0.12 * math.sin(t * math.pi * 1.2) - 0.20 * ((t - 0.4) ** 2)

    p = Vector((x, y, z))
    trunk_points.append(p)

    # Base taper & root flare
    r_base = 0.65 * (1.0 - 0.58 * t)
    if t < 0.15:
        r_base += 0.30 * ((0.15 - t) / 0.15) ** 2
    trunk_radii.append(max(0.18, r_base))

for i in range(N_rings):
    p = trunk_points[i]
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

        # Deep bark furrows and longitudinal rough ridges
        furrow = 0.08 * math.sin(14 * angle + p.x * 0.9)
        ridge = 0.05 * math.sin(28 * angle)
        noise_val = 0.045 * noise_3d(Vector((p.x * 3.2, cos_a * 2.8, sin_a * 2.8)))

        r_eff = r_base * (1.0 + furrow + ridge + noise_val)
        v_pos = p + (norm * cos_a + binorm * sin_a) * r_eff
        ring_verts.append(bm.verts.new(v_pos))

    rings.append(ring_verts)

# Create trunk faces
for i in range(N_rings - 1):
    r1 = rings[i]
    r2 = rings[i + 1]
    for s in range(N_verts):
        s_next = (s + 1) % N_verts
        bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

# 2. JAGGED BROKEN STUMP (LEFT END, X = -4.0)
# Replaced cone spikes with irregular fractured wood faces and flat splinter ribbons
left_center = trunk_points[0]
left_ring = rings[0]

# Irregular, non-planar stepped broken face for wood stump core
fractured_ring_verts = []
for s, v in enumerate(left_ring):
    angle = 2.0 * math.pi * s / N_verts
    # Jagged break offset along the trunk axis (-X / +X depth variations)
    jagged_x = 0.12 * math.sin(5 * angle) + 0.08 * math.cos(9 * angle) + random.uniform(-0.04, 0.04)
    v_fractured = v.co + Vector((jagged_x, 0, 0))
    v.co = v_fractured
    fractured_ring_verts.append(v)

# Recessed concentric inner wood core
inner_ring_verts = []
for v in fractured_ring_verts:
    recessed_p = left_center + (v.co - left_center) * 0.72 + Vector((random.uniform(0.04, 0.12), 0, 0))
    inner_ring_verts.append(bm.verts.new(recessed_p))

for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([fractured_ring_verts[s], fractured_ring_verts[s_next], inner_ring_verts[s_next], inner_ring_verts[s]])

center_v = bm.verts.new(left_center + Vector((0.15, 0, 0)))
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([inner_ring_verts[s], inner_ring_verts[s_next], center_v])

# Realistic flat wood splinters and torn fiber ribbons extending from broken break point
num_splinters = 16
for k in range(num_splinters):
    idx = int((k / num_splinters) * N_verts)
    v_base1 = fractured_ring_verts[idx]
    v_base2 = fractured_ring_verts[(idx + 1) % N_verts]

    splinter_len = random.uniform(0.20, 0.55)
    width_factor = random.uniform(0.3, 0.7)

    mid_base = (v_base1.co + v_base2.co) * 0.5
    splinter_dir = Vector((
        -splinter_len,
        random.uniform(-0.08, 0.08),
        random.uniform(-0.08, 0.08)
    ))

    # Create 3D rectangular/ribbon splinter strip
    sp_v1 = bm.verts.new(v_base1.co)
    sp_v2 = bm.verts.new(v_base1.co * (1 - width_factor) + v_base2.co * width_factor)
    sp_v3 = bm.verts.new(sp_v2.co + splinter_dir)
    sp_v4 = bm.verts.new(sp_v1.co + splinter_dir)

    bm.faces.new([sp_v1, sp_v2, sp_v3, sp_v4])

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

# 4. TANGLED BARE BRANCH NETWORK (RADIATING NATURALLY AROUND TRUNK AXIS)
# Major branches radiate in 3D around the trunk axis simulating a full fallen crown
num_primary_branches = 22
for b_idx in range(num_primary_branches):
    t_branch = 0.20 + (b_idx / num_primary_branches) * 0.76
    ring_idx = int(t_branch * (N_rings - 1))

    p_trunk = trunk_points[ring_idx]
    r_trunk = trunk_radii[ring_idx]

    # Trunk tangent at this point
    tangent = (trunk_points[ring_idx + 1] - trunk_points[ring_idx]).normalized() if ring_idx < N_rings - 1 else Vector((1, 0, 0))
    norm, binorm = get_frame(tangent)

    # Crotch angle relative to trunk (30 to 65 degrees forward along trunk)
    crotch_angle = random.uniform(math.radians(32), math.radians(68))

    # Radial angle around trunk (full 360 degrees rotation)
    radial_angle = random.uniform(0, 2.0 * math.pi)

    radial_dir = norm * math.cos(radial_angle) + binorm * math.sin(radial_angle)
    dir_vector = (tangent * math.cos(crotch_angle) + radial_dir * math.sin(crotch_angle)).normalized()

    # Adjust downward branches so they spread/support on ground rather than pointing straight into soil
    if dir_vector.z < -0.2:
        dir_vector.z = max(-0.15, dir_vector.z * 0.4)
        dir_vector = dir_vector.normalized()

    start_pos = p_trunk + radial_dir * (r_trunk * 0.85)
    branch_r = max(0.035, r_trunk * random.uniform(0.30, 0.48))
    branch_len = random.uniform(2.0, 3.8)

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