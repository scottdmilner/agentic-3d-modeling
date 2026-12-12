import math
import random
import bmesh
import bpy
from mathutils import Vector

# Reset scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

def noise_3d(v):
    x, y, z = v.x, v.y, v.z
    n1 = math.sin(x * 2.7 + y * 2.1 + z * 1.5)
    n2 = math.cos(x * 5.3 - y * 4.1 + z * 3.2) * 0.5
    n3 = math.sin(x * 12.1 + y * 9.3 - z * 10.7) * 0.25
    return (n1 + n2 + n3) / 1.75

def get_frame(tangent):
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

            disp = noise_3d(p * 3.0 + Vector((cos_a, sin_a, 0))) * 0.12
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
        tip_pos = points[-1] + last_tangent * (radii[-1] * 2.0)
        tip_v = bm.verts.new(tip_pos)
        last_ring = rings[-1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new([last_ring[s], last_ring[s_next], tip_v])

def generate_branch_tree(bm, start_p, start_dir, start_r, length, depth=0, max_depth=2):
    num_steps = random.randint(4, 6)
    points = [start_p]
    radii = [start_r]

    curr_p = start_p.copy()
    curr_dir = start_dir.normalized()
    curr_r = start_r
    step_len = length / num_steps
    num_sides = max(4, 7 - depth)

    for step in range(1, num_steps + 1):
        wander = Vector((
            random.uniform(-0.3, 0.3),
            random.uniform(-0.4, 0.4),
            random.uniform(-0.2, 0.3)
        ))
        curr_dir = (curr_dir + wander * 0.6).normalized()
        curr_p += curr_dir * step_len

        t = step / num_steps
        curr_r = max(0.008, start_r * (1.0 - 0.85 * t))

        points.append(curr_p.copy())
        radii.append(curr_r)

        if depth < max_depth and step >= 2 and random.random() < 0.5:
            sub_dir = (curr_dir + Vector((
                random.uniform(-0.6, 0.6),
                random.uniform(-0.6, 0.6),
                random.uniform(-0.3, 0.6)
            ))).normalized()
            generate_branch_tree(
                bm, curr_p.copy(), sub_dir, curr_r * random.uniform(0.55, 0.75),
                length * random.uniform(0.45, 0.65), depth + 1, max_depth
            )

    build_branch_tube(bm, points, radii, num_sides=num_sides)

# Create mesh
bm = bmesh.new()

# Trunk path (horizontal along X axis)
N_rings = 80
N_verts = 28
trunk_length = 7.0
x_start = - trunk_length / 2.0

trunk_points = []
trunk_radii = []

for i in range(N_rings):
    t = i / (N_rings - 1)
    x = x_start + t * trunk_length

    # Organic bend along ground
    y = 0.3 * math.sin(t * math.pi * 1.5) + 0.1 * math.cos(t * math.pi * 2.5)
    z = 0.45 + 0.05 * math.sin(t * math.pi)

    p = Vector((x, y, z))
    trunk_points.append(p)

    # Thick flared base on left, taper towards right
    r_base = 0.65 * (1.0 - 0.45 * t)
    if t < 0.15:
        r_base += 0.25 * ((0.15 - t) / 0.15) ** 1.5
    trunk_radii.append(r_base)

# Generate trunk rings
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

        furrow = 0.10 * math.sin(12 * angle + p.x * 0.8)
        ridge = 0.05 * math.cos(20 * angle)
        noise_val = 0.06 * noise_3d(Vector((p.x * 2.5, cos_a * 2.0, sin_a * 2.0)))

        r_eff = r_base * (1.0 + furrow + ridge + noise_val)
        v_pos = p + (norm * cos_a + binorm * sin_a) * r_eff
        ring_verts.append(bm.verts.new(v_pos))

    rings.append(ring_verts)

# Connect trunk faces
for i in range(N_rings - 1):
    r1 = rings[i]
    r2 = rings[i + 1]
    for s in range(N_verts):
        s_next = (s + 1) % N_verts
        bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

# 2. BROKEN STUMP END (LEFT, x_start)
left_ring = rings[0]
left_center = trunk_points[0]

# Beveled rim and inner recessed broken face
inner_ring_verts = []
for v in left_ring:
    vec = v.co - left_center
    jag = random.uniform(-0.12, 0.05)
    p_inner = left_center + vec * 0.85 + Vector((jag, 0, 0))
    inner_ring_verts.append(bm.verts.new(p_inner))

for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([left_ring[s], left_ring[s_next], inner_ring_verts[s_next], inner_ring_verts[s]])

# Broken wood center
center_v = bm.verts.new(left_center + Vector((-0.08, 0, 0)))
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([inner_ring_verts[s], inner_ring_verts[s_next], center_v])

# Natural splinters projecting from broken stump face
for k in range(12):
    idx = int((k / 12) * N_verts)
    v1 = left_ring[idx]
    v2 = left_ring[(idx + 1) % N_verts]
    splinter_len = random.uniform(0.15, 0.35)
    s_pos = (v1.co + v2.co) * 0.5 + Vector((-splinter_len, random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02)))
    s_v = bm.verts.new(s_pos)
    bm.faces.new([v1, v2, s_v])

# Right cap
right_ring = rings[-1]
right_center = trunk_points[-1]
rc_v = bm.verts.new(right_center + Vector((0.1, 0, 0)))
for s in range(N_verts):
    s_next = (s + 1) % N_verts
    bm.faces.new([right_ring[s_next], right_ring[s], rc_v])

# 3. ROOT BUTTRESSES AT BASE
root_dirs = [
    Vector((-0.5, -0.7, -0.3)),
    Vector((-0.4, 0.7, -0.3)),
    Vector((-0.6, 0.2, -0.4)),
    Vector((-0.2, -0.8, -0.2)),
]

for r_dir in root_dirs:
    start_p = trunk_points[1] + r_dir.normalized() * (trunk_radii[1] * 0.6)
    pts = [start_p]
    rads = [0.18]
    curr = start_p.copy()
    step_v = r_dir.normalized() * 0.25

    for step in range(1, 4):
        curr += step_v + Vector((0, 0, -0.05))
        pts.append(curr.copy())
        rads.append(max(0.03, 0.18 * (1.0 - step / 3.0)))

    build_branch_tube(bm, pts, rads, num_sides=6)

# 4. TANGLED BRANCHES (Natural dead fallen tree branching)
branch_locations = [
    (0.18, Vector((0.1, 0.6, 0.7)), 0.16, 2.2),
    (0.28, Vector((-0.2, -0.7, 0.5)), 0.14, 2.0),
    (0.38, Vector((0.2, 0.5, 0.8)), 0.15, 2.4),
    (0.48, Vector((-0.1, -0.8, -0.2)), 0.12, 1.6),
    (0.55, Vector((0.3, -0.6, 0.6)), 0.13, 2.1),
    (0.68, Vector((-0.2, 0.7, 0.6)), 0.11, 1.8),
    (0.78, Vector((0.1, -0.5, 0.7)), 0.10, 1.5),
    (0.88, Vector((0.2, 0.6, 0.4)), 0.08, 1.3),
]

for t_loc, dir_v, r_b, l_b in branch_locations:
    idx = int(t_loc * (N_rings - 1))
    p_t = trunk_points[idx]
    r_t = trunk_radii[idx]

    dir_norm = dir_v.normalized()
    start_p = p_t + dir_norm * (r_t * 0.75)

    generate_branch_tree(bm, start_p, dir_norm, r_b, l_b, depth=0, max_depth=2)

# Peeling bark strips along the trunk
for _ in range(20):
    t_f = random.uniform(0.15, 0.82)
    idx_f = int(t_f * (N_rings - 1))
    p_f = trunk_points[idx_f]
    r_f = trunk_radii[idx_f]

    ang_f = random.uniform(0, 2 * math.pi)
    norm_f = Vector((0, math.cos(ang_f), math.sin(ang_f))).normalized()
    binorm_f = Vector((1, 0, 0))

    center_f = p_f + norm_f * (r_f * 0.99)
    f_len = random.uniform(0.18, 0.35)
    f_w = random.uniform(0.04, 0.08)
    lift = random.uniform(0.03, 0.08)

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

# Smooth shading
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

# Grounding: align bottom to Z = 0
min_z = min((v.co.z for v in mesh.vertices), default=0.0)
for v in mesh.vertices:
    v.co.z -= min_z

# Material setup
mat = bpy.data.materials.new(name="SandyTanBarkMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

bsdf = nodes.get("Principled BSDF")

if bsdf:
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.35, 0.25, 0.16, 1.0)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.72, 0.56, 0.38, 1.0)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.7

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.06

    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.9

obj.data.materials.append(mat)