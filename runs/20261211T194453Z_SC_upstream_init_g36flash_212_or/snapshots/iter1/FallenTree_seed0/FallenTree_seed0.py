import math
import random
import bmesh
import bpy
from mathutils import Vector

# ---------------------------------------------------------
# Scene Reset
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(101)

# ---------------------------------------------------------
# Utility Noise & Frame Helpers
# ---------------------------------------------------------
def noise_3d(v):
    """3D noise for organic bark and branch deformation."""
    x, y, z = v.x, v.y, v.z
    n1 = math.sin(x * 2.7 + y * 2.1 + z * 1.5)
    n2 = math.cos(x * 6.3 - y * 5.1 + z * 4.2) * 0.5
    n3 = math.sin(x * 15.1 + y * 11.3 - z * 13.7) * 0.25
    return (n1 + n2 + n3) / 1.75

def get_frame(tangent):
    """Generates an orthonormal frame given a tangent vector."""
    t = tangent.normalized()
    if t.length < 0.001:
        t = Vector((1, 0, 0))
    up = Vector((0, 0, 1))
    if abs(t.dot(up)) > 0.85:
        up = Vector((0, 1, 0))
    norm = t.cross(up).normalized()
    binorm = t.cross(norm).normalized()
    return norm, binorm

def build_branch_tube(bm, points, radii, num_sides=8):
    """Constructs tube geometry for branches with tapered end."""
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

            disp = noise_3d(Vector((p.x * 4.0, cos_a * 3.0, sin_a * 3.0))) * 0.15
            r_eff = r * (1.0 + disp)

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

    # Pointed tip cap
    if len(rings) > 0:
        last_tangent = (points[-1] - points[-2]).normalized() if len(points) > 1 else Vector((1, 0, 0))
        tip_pos = points[-1] + last_tangent * (radii[-1] * 2.5)
        tip_v = bm.verts.new(tip_pos)
        last_ring = rings[-1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([last_ring[s], last_ring[s_next], tip_v])

def generate_branch_tree(bm, start_p, start_dir, start_r, length, depth=0, max_depth=3):
    """Recursive generation of tangled bare branches and twigs."""
    num_steps = random.randint(5, 8)
    points = [start_p]
    radii = [start_r]

    curr_p = start_p.copy()
    curr_dir = start_dir.normalized()
    curr_r = start_r
    step_len = length / num_steps
    num_sides = max(4, 8 - depth)

    for step in range(1, num_steps + 1):
        wander = Vector((
            random.uniform(-0.2, 0.2),
            random.uniform(-0.25, 0.25),
            random.uniform(-0.05, 0.3)
        ))
        curr_dir = (curr_dir + wander).normalized()
        curr_p += curr_dir * step_len

        t = step / num_steps
        curr_r = max(0.006, start_r * (1.0 - 0.85 * t))

        points.append(curr_p.copy())
        radii.append(curr_r)

        if depth < max_depth and step >= 2 and random.random() < 0.55:
            sub_dir = (curr_dir + Vector((
                random.uniform(-0.7, 0.7),
                random.uniform(-0.7, 0.7),
                random.uniform(-0.2, 0.7)
            ))).normalized()
            generate_branch_tree(
                bm, curr_p.copy(), sub_dir, curr_r * random.uniform(0.5, 0.7),
                length * random.uniform(0.5, 0.75), depth + 1, max_depth
            )

    build_branch_tube(bm, points, radii, num_sides=num_sides)

# ---------------------------------------------------------
# Main Mesh Construction
# ---------------------------------------------------------
bm = bmesh.new()

# 1. TRUNK GENERATION
N_rings = 100
N_verts = 32
trunk_points = []
trunk_radii = []

for i in range(N_rings):
    t = i / (N_rings - 1)
    x = -3.8 + t * 7.6

    # Natural horizontal curve resting on ground
    y = 0.25 * math.sin(t * math.pi * 1.8) + 0.1 * math.cos(t * math.pi * 3.0)
    z = 0.40 + 0.08 * math.sin(t * math.pi * 1.5)

    p = Vector((x, y, z))
    trunk_points.append(p)

    # Base flare tapering down along trunk
    r_base = 0.55 * (1.0 - 0.5 * t)
    if t < 0.12:
        r_base += 0.25 * ((0.12 - t) / 0.12) ** 2
    trunk_radii.append(max(0.16, r_base))

rings = []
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

        # Deep organic bark furrows and longitudinal ridges
        furrow = 0.12 * math.sin(10 * angle + p.x * 1.2)
        ridge = 0.06 * math.sin(24 * angle)
        noise_val = 0.08 * noise_3d(Vector((p.x * 3.5, cos_a * 2.5, sin_a * 2.5)))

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

# 2. BROKEN STUMP END (LEFT)
left_center = trunk_points[0]
left_ring = rings[0]

# Inner recessed broken wood core
inner_ring = []
for v in left_ring:
    rec_p = left_center + (v.co - left_center) * 0.78 + Vector((0.1, 0, 0))
    inner_ring.append(bm.verts.new(rec_p))

for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([left_ring[s], left_ring[s_next], inner_ring[s_next], inner_ring[s]])

core_center = bm.verts.new(left_center + Vector((0.15, 0, 0)))
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([inner_ring[s], inner_ring[s_next], core_center])

# Splinter projections along the broken edge (pointing left -X)
for k in range(16):
    idx = int((k / 16) * N_verts)
    v1 = left_ring[idx]
    v2 = left_ring[(idx + 1) % N_verts]
    splinter_len = random.uniform(0.15, 0.45)
    tip = (v1.co + v2.co) * 0.5 + Vector((-splinter_len, random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03)))
    bm.faces.new([v1, v2, bm.verts.new(tip)])

# Right end cap
right_center = trunk_points[-1]
right_ring = rings[-1]
r_center = bm.verts.new(right_center)
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([right_ring[s_next], right_ring[s], r_center])

# 3. ROOT FLARES (Resting naturally on ground at base)
root_configs = [
    (Vector((0.2, -0.6, -0.3)), 0.18, 0.7),
    (Vector((0.1, 0.6, -0.3)), 0.16, 0.65),
    (Vector((-0.3, -0.4, -0.2)), 0.15, 0.6),
    (Vector((-0.3, 0.5, -0.2)), 0.15, 0.6),
    (Vector((0.4, 0.2, -0.35)), 0.14, 0.5)
]

for dir_vec, r_root, len_root in root_configs:
    start_p = trunk_points[2] + dir_vec.normalized() * (trunk_radii[2] * 0.7)
    pts = [start_p]
    rads = [r_root]
    curr = start_p.copy()
    step_vec = dir_vec.normalized() * (len_root / 4)

    for step in range(1, 5):
        curr += step_vec + Vector((0, 0, -0.04))
        pts.append(curr.copy())
        rads.append(max(0.02, r_root * (1.0 - step / 4.0)))

    build_branch_tube(bm, pts, rads, num_sides=6)

# 4. TANGLED BRANCHES
num_branches = 16
for b in range(num_branches):
    t_b = 0.12 + (b / num_branches) * 0.82
    idx = int(t_b * (N_rings - 1))
    p_t = trunk_points[idx]
    r_t = trunk_radii[idx]

    angle = random.uniform(-math.pi * 0.75, math.pi * 0.75)
    if b % 4 == 0:
        # Ground support prop branch
        dir_v = Vector((random.uniform(-0.2, 0.2), math.sin(angle), -abs(math.cos(angle)))).normalized()
    else:
        # Upward and outward reaching branches
        dir_v = Vector((random.uniform(-0.3, 0.3), math.sin(angle) * 0.8, abs(math.cos(angle)) + 0.3)).normalized()

    start_p = p_t + dir_v * (r_t * 0.7)
    b_rad = max(0.03, r_t * random.uniform(0.25, 0.38))
    b_len = random.uniform(1.6, 3.2)

    generate_branch_tree(bm, start_p, dir_v, b_rad, b_len, depth=0, max_depth=3)

# 5. PEELING BARK FLAKES
for _ in range(30):
    t_f = random.uniform(0.1, 0.88)
    idx_f = int(t_f * (N_rings - 1))
    p_f = trunk_points[idx_f]
    r_f = trunk_radii[idx_f]

    ang_f = random.uniform(0, 2 * math.pi)
    norm_f = Vector((0, math.cos(ang_f), math.sin(ang_f))).normalized()
    binorm_f = Vector((1, 0, 0))

    center_f = p_f + norm_f * (r_f * 0.98)
    f_len = random.uniform(0.15, 0.3)
    f_w = random.uniform(0.04, 0.08)
    lift = random.uniform(0.03, 0.09)

    v1 = bm.verts.new(center_f - binorm_f * (f_w * 0.5))
    v2 = bm.verts.new(center_f + binorm_f * (f_w * 0.5))

    mid = center_f + Vector((f_len * 0.5, 0, 0)) + norm_f * (lift * 0.5)
    v3 = bm.verts.new(mid - binorm_f * (f_w * 0.5))
    v4 = bm.verts.new(mid + binorm_f * (f_w * 0.5))

    tip = center_f + Vector((f_len, 0, 0)) + norm_f * lift
    v5 = bm.verts.new(tip - binorm_f * (f_w * 0.3))
    v6 = bm.verts.new(tip + binorm_f * (f_w * 0.3))

    bm.faces.new([v1, v2, v4, v3])
    bm.faces.new([v3, v4, v6, v5])

# Smooth shading & Normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

# Create Mesh and Object
mesh = bpy.data.meshes.new("FallenTreeMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("FallenTree", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Snap bottom to Z = 0
min_z = min((v.co.z for v in mesh.vertices), default=0.0)
obj.location.z -= min_z

# ---------------------------------------------------------
# Material & Shader Nodes (Sandy Tan Bark + Procedural Bump)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="SandyTanBarkMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Color Ramp for sandy tan-brown organic tones
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.38, 0.28, 0.18, 1.0)  # Darker bark crevice
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (0.68, 0.53, 0.36, 1.0)  # Warm sandy tan surface

    # Noise texture for bark bump and color variation
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 22.0
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.75

    # Bump map for deep tactile bark texture
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.75
    bump.inputs["Distance"].default_value = 0.08

    # Connect nodes
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.92

obj.data.materials.append(mat)