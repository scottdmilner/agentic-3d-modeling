import math
import random
import bmesh
import bpy
from mathutils import Vector, Noise, Matrix, Quaternion

# ---------------------------------------------------------
# Scene Reset
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(101)

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------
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
            r_eff = r

            if bark_texture and r > 0.025:
                # Add procedural bark displacement noise
                n_val = Noise.noise(Vector((p.x * 3.5, math.cos(angle) * 2.5, math.sin(angle) * 2.5))) * 0.12
                r_eff = r * (1.0 + n_val)

            offset = norm * (math.cos(angle) * r_eff) + binorm * (math.sin(angle) * r_eff)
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
        tip_pos = points[-1] + last_tangent * (radii[-1] * 1.8)
        tip_v = bm.verts.new(tip_pos)
        last_ring = rings[-1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([last_ring[s], last_ring[s_next], tip_v])

def generate_branch_tree(bm, start_p, start_dir, start_r, length, depth=0, max_depth=3, num_sides=8):
    """Recursively generates tangled bare branches ending in pointed twigs."""
    num_steps = random.randint(6, 9)
    points = [start_p]
    radii = [start_r]

    curr_p = start_p.copy()
    curr_dir = start_dir.normalized()
    curr_r = start_r
    step_len = length / num_steps

    for step in range(1, num_steps + 1):
        # Add natural wandering and slight upward tendancy
        wander = Vector((
            random.uniform(-0.28, 0.28),
            random.uniform(-0.28, 0.28),
            random.uniform(-0.15, 0.32)
        ))
        curr_dir = (curr_dir + wander).normalized()
        curr_p = curr_p + curr_dir * step_len

        t = step / num_steps
        curr_r = max(0.008, start_r * (1.0 - 0.88 * t))

        points.append(curr_p.copy())
        radii.append(curr_r)

        # Chance to split into sub-branches
        if depth < max_depth and step >= 2 and step < num_steps and random.random() < 0.48:
            side_angle_dir = (curr_dir + Vector((
                random.uniform(-0.85, 0.85),
                random.uniform(-0.85, 0.85),
                random.uniform(-0.4, 0.85)
            ))).normalized()

            sub_r = curr_r * random.uniform(0.55, 0.75)
            sub_len = length * random.uniform(0.45, 0.72)
            generate_branch_tree(
                bm, curr_p.copy(), side_angle_dir, sub_r, sub_len,
                depth=depth + 1, max_depth=max_depth, num_sides=max(4, num_sides - 2)
            )

    build_tube(bm, points, radii, num_sides=num_sides, cap_end=True, bark_texture=True)

# ---------------------------------------------------------
# Main Mesh Construction
# ---------------------------------------------------------
bm = bmesh.new()

# 1. TRUNK GENERATION
N_rings = 120
N_verts = 32
rings = []
trunk_points = []
trunk_radii = []

for i in range(N_rings):
    t = i / (N_rings - 1)
    x = -4.0 + t * 7.5

    # Organic spine curvature (slight S-curve and sagging)
    y = 0.25 * math.sin(t * math.pi * 1.5) + 0.12 * math.cos(t * math.pi * 3.2)
    z = 0.48 + 0.15 * math.sin(t * math.pi * 1.2) - 0.22 * ((t - 0.35) ** 2)
    
    p = Vector((x, y, z))
    trunk_points.append(p)

    # Base taper & flare
    r_base = 0.68 * (1.0 - 0.60 * t)
    if t < 0.15:
        r_base += 0.28 * ((0.15 - t) / 0.15) ** 2  # Buttress/root flare
    trunk_radii.append(max(0.18, r_base))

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

        # Deep bark furrows and longitudinal ridges
        furrow = 0.09 * math.sin(14 * angle + p.x * 0.9)
        ridge = 0.05 * math.sin(28 * angle)
        noise_val = 0.045 * Noise.noise(Vector((p.x * 3.2, cos_a * 2.8, sin_a * 2.8)))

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

# 2. BROKEN STUMP (LEFT END, X = -4.0)
left_center = trunk_points[0]
left_ring = rings[0]

# Inner wood face (recessed concentric rings)
inner_ring_verts = []
for v in left_ring:
    recessed_p = left_center + (v.co - left_center) * 0.78 + Vector((0.08, 0, 0))
    inner_ring_verts.append(bm.verts.new(recessed_p))

for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([left_ring[s], left_ring[s_next], inner_ring_verts[s_next], inner_ring_verts[s]])

center_v = bm.verts.new(left_center + Vector((0.12, 0, 0)))
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([inner_ring_verts[s], inner_ring_verts[s_next], center_v])

# Jagged wood splinters extending from broken stump
num_splinters = 22
for k in range(num_splinters):
    idx = int((k / num_splinters) * N_verts)
    v_base1 = left_ring[idx]
    v_base2 = left_ring[(idx + 1) % N_verts]
    
    splinter_len = random.uniform(0.25, 0.70)
    splinter_tip = (v_base1.co + v_base2.co) * 0.5 + Vector((-splinter_len, random.uniform(-0.06, 0.06), random.uniform(-0.06, 0.06)))
    v_tip = bm.verts.new(splinter_tip)
    
    bm.faces.new([v_base1, v_base2, v_tip])

# 3. ROOT FLARES AT BASE
root_angles = [-2.2, -1.2, -0.4, 0.6, 1.8, 2.5]
for angle in root_angles:
    root_start = trunk_points[4] + Vector((0, math.cos(angle)*0.5, math.sin(angle)*0.5))
    root_dir = Vector((-random.uniform(0.3, 0.7), math.cos(angle)*1.2, math.sin(angle)*1.2 - 0.4)).normalized()
    
    root_pts = [root_start]
    root_rads = [0.22]
    curr = root_start.copy()
    
    for r_step in range(4):
        curr += root_dir * 0.35 + Vector((0, 0, -0.08))
        root_pts.append(curr.copy())
        root_rads.append(0.22 * (1.0 - (r_step + 1) / 4.0))
        
    build_tube(bm, root_pts, root_rads, num_sides=6, cap_end=True, bark_texture=True)

# 4. TANGLED BARE BRANCH NETWORK
num_primary_branches = 16
for b_idx in range(num_primary_branches):
    t_branch = 0.12 + (b_idx / num_primary_branches) * 0.82
    ring_idx = int(t_branch * (N_rings - 1))
    
    p_trunk = trunk_points[ring_idx]
    r_trunk = trunk_radii[ring_idx]
    
    # Orient branches mostly upward (+Z) and outward (+/- Y), some touching ground
    b_angle = random.uniform(-math.pi * 0.8, math.pi * 0.8)
    if b_idx % 3 == 0:
        # Branch pointing down towards ground to support log
        dir_vector = Vector((random.uniform(-0.3, 0.3), math.sin(b_angle), -abs(math.cos(b_angle)))).normalized()
    else:
        # Upward and outward
        dir_vector = Vector((random.uniform(-0.4, 0.4), math.sin(b_angle) * 0.8, abs(math.cos(b_angle)) + 0.3)).normalized()

    start_pos = p_trunk + dir_vector * (r_trunk * 0.7)
    branch_r = max(0.04, r_trunk * random.uniform(0.28, 0.45))
    branch_len = random.uniform(1.8, 3.6)
    
    generate_branch_tree(bm, start_pos, dir_vector, branch_r, branch_len, depth=0, max_depth=3, num_sides=8)

# 5. PEELING BARK FLAKES ALONG TRUNK
num_flakes = 32
for _ in range(num_flakes):
    t_f = random.uniform(0.08, 0.90)
    idx_f = int(t_f * (N_rings - 1))
    p_f = trunk_points[idx_f]
    r_f = trunk_radii[idx_f]
    
    ang_f = random.uniform(0, 2.0 * math.pi)
    norm_f = Vector((0, math.cos(ang_f), math.sin(ang_f))).normalized()
    binorm_f = Vector((1, 0, 0))
    
    center_f = p_f + norm_f * (r_f * 0.98)
    
    flake_len = random.uniform(0.18, 0.38)
    flake_w = random.uniform(0.05, 0.10)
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

# Smooth shading for organic look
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

# Position object cleanly sitting on the ground (Z = 0)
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
    # Warm sandy tan-brown base color
    principled.inputs["Base Color"].default_value = (0.64, 0.48, 0.32, 1.0)
    principled.inputs["Roughness"].default_value = 0.90

obj.data.materials.append(mat)
