import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector

# Set deterministic random seed for consistent quality
random.seed(42)

# ==============================================================================
# 1. SCENE CLEANUP
# ==============================================================================
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# ==============================================================================
# 2. MATERIALS SETUP
# ==============================================================================
def create_pine_materials():
    # --- Pine Needle Material ---
    mat_needle = bpy.data.materials.new(name="PineNeedle")
    mat_needle.use_nodes = True
    tree_n = mat_needle.node_tree
    nodes_n = tree_n.nodes
    links_n = tree_n.links
    bsdf_n = nodes_n.get("Principled BSDF")

    # Procedural color noise for needle variation
    tex_coord = nodes_n.new(type="ShaderNodeTexCoord")
    noise = nodes_n.new(type="ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 35.0
    color_ramp = nodes_n.new(type="ShaderNodeValToRGB")
    
    # Deep pine green to fresh evergreen tips
    color_ramp.color_ramp.elements[0].position = 0.2
    color_ramp.color_ramp.elements[0].color = (0.025, 0.11, 0.02, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.8
    color_ramp.color_ramp.elements[1].color = (0.07, 0.22, 0.04, 1.0)

    links_n.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links_n.new(noise.outputs["Factor"], color_ramp.inputs["Fac"])
    links_n.new(color_ramp.outputs["Color"], bsdf_n.inputs["Base Color"])

    if "Roughness" in bsdf_n.inputs:
        bsdf_n.inputs["Roughness"].default_value = 0.32
    if "Subsurface Weight" in bsdf_n.inputs:
        bsdf_n.inputs["Subsurface Weight"].default_value = 0.12

    # --- Bark Material ---
    mat_bark = bpy.data.materials.new(name="PineBark")
    mat_bark.use_nodes = True
    bsdf_b = mat_bark.node_tree.nodes.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.10, 0.06, 0.035, 1.0)
        if "Roughness" in bsdf_b.inputs:
            bsdf_b.inputs["Roughness"].default_value = 0.88

    # --- Sheath Material (Papery Fascicle Base) ---
    mat_sheath = bpy.data.materials.new(name="FascicleSheath")
    mat_sheath.use_nodes = True
    bsdf_s = mat_sheath.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs["Base Color"].default_value = (0.16, 0.11, 0.07, 1.0)
        if "Roughness" in bsdf_s.inputs:
            bsdf_s.inputs["Roughness"].default_value = 0.92

    # --- Terminal Bud Material ---
    mat_bud = bpy.data.materials.new(name="PineBud")
    mat_bud.use_nodes = True
    bsdf_bud = mat_bud.node_tree.nodes.get("Principled BSDF")
    if bsdf_bud:
        bsdf_bud.inputs["Base Color"].default_value = (0.20, 0.09, 0.04, 1.0)
        if "Roughness" in bsdf_bud.inputs:
            bsdf_bud.inputs["Roughness"].default_value = 0.75

    return mat_needle, mat_bark, mat_sheath, mat_bud

mat_needle, mat_bark, mat_sheath, mat_bud = create_pine_materials()

# Material Indices in BMesh
MAT_NEEDLE = 0
MAT_BARK = 1
MAT_SHEATH = 2
MAT_BUD = 3

# ==============================================================================
# 3. GEOMETRY HELPERS & MATH
# ==============================================================================
def interpolate_spline(control_pts, num_samples):
    """Interpolates Catmull-Rom spline points for smooth organic curve paths."""
    pts = []
    n = len(control_pts)
    for i in range(num_samples):
        t = i / (num_samples - 1)
        scaled_t = t * (n - 1)
        idx = min(int(scaled_t), n - 2)
        local_t = scaled_t - idx

        p0 = control_pts[max(0, idx - 1)]
        p1 = control_pts[idx]
        p2 = control_pts[min(n - 1, idx + 1)]
        p3 = control_pts[min(n - 1, idx + 2)]

        t2 = local_t * local_t
        t3 = t2 * local_t

        pt = 0.5 * (
            (2 * p1) +
            (-p0 + p2) * local_t +
            (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
            (-p0 + 3 * p1 - 3 * p2 + p3) * t3
        )
        pts.append(pt)
    return pts

def compute_frames(points):
    """Computes stable parallel-transport coordinate frames along curve path."""
    tangents, normals, binormals = [], [], []
    n = len(points)

    for i in range(n):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        tangents.append(t)

    up = Vector((0, 0, 1))
    if abs(tangents[0].dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    n0 = tangents[0].cross(up).normalized()

    normals.append(n0)
    binormals.append(tangents[0].cross(n0).normalized())

    for i in range(1, n):
        t_prev = tangents[i - 1]
        t_curr = tangents[i]
        q = t_prev.rotation_difference(t_curr)
        n_curr = (q @ normals[i - 1]).normalized()
        b_curr = t_curr.cross(n_curr).normalized()
        normals.append(n_curr)
        binormals.append(b_curr)

    return tangents, normals, binormals

# ==============================================================================
# 4. PROCEDURAL MESH GENERATORS
# ==============================================================================
def build_branch_mesh(bm, points, radii, tangents, normals, binormals, num_sides=8):
    """Constructs the bark-covered twig geometry."""
    all_rings = []
    for i, p in enumerate(points):
        r = radii[i]
        n, b = normals[i], binormals[i]

        ring = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            # Slight bark bumpiness
            r_noise = r * (1.0 + random.uniform(-0.06, 0.06))
            offset = (n * math.cos(angle) + b * math.sin(angle)) * r_noise
            v = bm.verts.new(p + offset)
            ring.append(v)
        all_rings.append(ring)

    for i in range(len(points) - 1):
        r1, r2 = all_rings[i], all_rings[i + 1]
        for s in range(num_sides):
            next_s = (s + 1) % num_sides
            f = bm.faces.new([r1[s], r1[next_s], r2[next_s], r2[s]])
            f.material_index = MAT_BARK

    # Cap base
    f_base = bm.faces.new(reversed(all_rings[0]))
    f_base.material_index = MAT_BARK

def build_terminal_bud(bm, tip_pos, direction, radius=0.0035, height=0.009):
    """Constructs a scaly terminal bud at the tip of a branch."""
    up = Vector((0, 0, 1))
    if abs(direction.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    side = direction.cross(up).normalized()
    normal = side.cross(direction).normalized()

    layers = 5
    sides = 6
    prev_ring = []

    for l in range(layers + 1):
        t = l / layers
        pos = tip_pos + direction * (height * t)
        r = radius * math.sin(t * math.pi) * (1.0 - 0.25 * t) if l > 0 else radius * 0.8
        if l == layers:
            r = 0.0002

        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (side * math.cos(angle) + normal * math.sin(angle)) * r
            v = bm.verts.new(pos + offset)
            ring.append(v)

        if prev_ring:
            for s in range(sides):
                next_s = (s + 1) % sides
                f = bm.faces.new([prev_ring[s], prev_ring[next_s], ring[next_s], ring[s]])
                f.material_index = MAT_BUD

        prev_ring = ring

def build_sheath_mesh(bm, origin, direction, length, radius, num_sides=6):
    """Constructs papery fascicle sheath at needle group base."""
    steps = 3
    up = Vector((0, 0, 1))
    if abs(direction.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    side = direction.cross(up).normalized()
    normal = side.cross(direction).normalized()

    prev_ring = []
    for i in range(steps + 1):
        t = i / steps
        pos = origin + direction * (length * t)
        r = radius * (1.0 + 0.35 * (t ** 2))

        ring = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (side * math.cos(angle) + normal * math.sin(angle)) * r
            v = bm.verts.new(pos + offset)
            ring.append(v)

        if prev_ring:
            for s in range(num_sides):
                next_s = (s + 1) % num_sides
                f = bm.faces.new([prev_ring[s], prev_ring[next_s], ring[next_s], ring[s]])
                f.material_index = MAT_SHEATH

        prev_ring = ring

def build_needle_mesh(bm, origin, direction, length, radius, droop_factor, num_sides=4):
    """Constructs a single slender, gently drooping pine needle."""
    steps = 7

    up = Vector((0, 0, -1))
    if abs(direction.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    side = direction.cross(up).normalized()
    normal = side.cross(direction).normalized()

    # Subtle lateral arch
    bow_dir = normal * random.uniform(-0.12, 0.12) + side * random.uniform(-0.12, 0.12)

    prev_ring = []
    for i in range(steps + 1):
        t = i / steps

        forward = direction * (length * t)
        droop = Vector((0, 0, -1)) * (droop_factor * (t ** 2.1))
        bow = bow_dir * (math.sin(t * math.pi) * length * 0.08)

        pos = origin + forward + droop + bow

        r = radius * (1.0 - 0.88 * (t ** 1.2))
        if i == steps:
            r = 0.00012  # Fine tapered tip

        ring = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (side * math.cos(angle) + normal * math.sin(angle)) * r
            v = bm.verts.new(pos + offset)
            ring.append(v)

        if prev_ring:
            for s in range(num_sides):
                next_s = (s + 1) % num_sides
                f = bm.faces.new([prev_ring[s], prev_ring[next_s], ring[next_s], ring[s]])
                f.material_index = MAT_NEEDLE

        prev_ring = ring

def populate_branch_needles(bm, points, radii, tangents, normals, binormals, density_scale=1.0):
    """Distributes needle bundles (fascicles) in realistic spiral patterns along branch."""
    num_pts = len(points)
    total_clusters = int(140 * density_scale)

    golden_angle = math.radians(137.508)

    for c in range(total_clusters):
        t_factor = 0.10 + 0.88 * (c / total_clusters)

        sample_idx = float(t_factor * (num_pts - 1))
        idx0 = int(sample_idx)
        idx1 = min(idx0 + 1, num_pts - 1)
        local_t = sample_idx - idx0

        pos = points[idx0].lerp(points[idx1], local_t)
        rad = radii[idx0] * (1.0 - local_t) + radii[idx1] * local_t
        tangent = tangents[idx0].lerp(tangents[idx1], local_t).normalized()
        norm = normals[idx0].lerp(normals[idx1], local_t).normalized()
        binorm = binormals[idx0].lerp(binormals[idx1], local_t).normalized()

        angle = c * golden_angle + random.uniform(-0.12, 0.12)
        radial = (norm * math.cos(angle) + binorm * math.sin(angle)).normalized()

        sheath_origin = pos + radial * rad

        # Radial outward vs forward angle along branch
        forward_weight = 0.30 + 0.50 * (t_factor ** 1.5)
        radial_weight = 1.0 - forward_weight * 0.5

        cluster_dir = (radial * radial_weight + tangent * forward_weight).normalized()
        cluster_dir = (cluster_dir + Vector((random.uniform(-0.08, 0.08),
                                             random.uniform(-0.08, 0.08),
                                             random.uniform(-0.08, 0.08)))).normalized()

        sheath_len = random.uniform(0.003, 0.0048)
        sheath_rad = random.uniform(0.0009, 0.0012)

        build_sheath_mesh(bm, sheath_origin, cluster_dir, sheath_len, sheath_rad)

        needle_base = sheath_origin + cluster_dir * sheath_len
        num_needles = 2 if random.random() < 0.60 else 3

        base_length = 0.065 + 0.025 * math.sin(t_factor * math.pi)
        base_length *= random.uniform(0.88, 1.12)

        spread = math.radians(random.uniform(11.0, 20.0))
        base_angle = random.uniform(0, 2 * math.pi)

        for n_i in range(num_needles):
            sub_angle = base_angle + (n_i * 2.0 * math.pi / num_needles)

            c_up = Vector((0, 0, 1))
            if abs(cluster_dir.dot(c_up)) > 0.9:
                c_up = Vector((1, 0, 0))
            c_side = cluster_dir.cross(c_up).normalized()
            c_norm = c_side.cross(cluster_dir).normalized()

            needle_spread_vec = (c_side * math.cos(sub_angle) + c_norm * math.sin(sub_angle))
            needle_dir = (cluster_dir * math.cos(spread) + needle_spread_vec * math.sin(spread)).normalized()

            needle_rad = random.uniform(0.00055, 0.00075)
            gravity_effect = 0.010 + 0.014 * (1.0 - max(0.0, needle_dir.z))

            build_needle_mesh(bm, needle_base, needle_dir, base_length, needle_rad, gravity_effect)

# ==============================================================================
# 5. GENERATE COMPLETE PINE BRANCH
# ==============================================================================
bm = bmesh.new()

# --- Main Branch Spline ---
main_ctrl = [
    Vector((0.0, -0.16, -0.025)),
    Vector((0.008, -0.08, -0.01)),
    Vector((-0.008, 0.0, 0.008)),
    Vector((0.012, 0.08, 0.022)),
    Vector((0.0, 0.16, 0.032))
]
main_pts = interpolate_spline(main_ctrl, 30)
main_radii = [0.0055 * (1.0 - 0.55 * (i / 29)) for i in range(30)]
main_tangents, main_normals, main_binormals = compute_frames(main_pts)

build_branch_mesh(bm, main_pts, main_radii, main_tangents, main_normals, main_binormals)
build_terminal_bud(bm, main_pts[-1], main_tangents[-1])
populate_branch_needles(bm, main_pts, main_radii, main_tangents, main_normals, main_binormals, density_scale=1.0)

# --- Side Branch 1 ---
side1_ctrl = [
    main_pts[10],
    main_pts[10] + Vector((-0.03, 0.03, 0.01)),
    main_pts[10] + Vector((-0.07, 0.07, 0.018)),
    main_pts[10] + Vector((-0.10, 0.10, 0.022))
]
side1_pts = interpolate_spline(side1_ctrl, 20)
side1_radii = [0.0032 * (1.0 - 0.50 * (i / 19)) for i in range(20)]
side1_tangents, side1_normals, side1_binormals = compute_frames(side1_pts)

build_branch_mesh(bm, side1_pts, side1_radii, side1_tangents, side1_normals, side1_binormals)
build_terminal_bud(bm, side1_pts[-1], side1_tangents[-1])
populate_branch_needles(bm, side1_pts, side1_radii, side1_tangents, side1_normals, side1_binormals, density_scale=0.55)

# --- Side Branch 2 ---
side2_ctrl = [
    main_pts[19],
    main_pts[19] + Vector((0.028, 0.035, 0.012)),
    main_pts[19] + Vector((0.065, 0.075, 0.020)),
    main_pts[19] + Vector((0.09, 0.10, 0.025))
]
side2_pts = interpolate_spline(side2_ctrl, 20)
side2_radii = [0.0028 * (1.0 - 0.50 * (i / 19)) for i in range(20)]
side2_tangents, side2_normals, side2_binormals = compute_frames(side2_pts)

build_branch_mesh(bm, side2_pts, side2_radii, side2_tangents, side2_normals, side2_binormals)
build_terminal_bud(bm, side2_pts[-1], side2_tangents[-1])
populate_branch_needles(bm, side2_pts, side2_radii, side2_tangents, side2_normals, side2_binormals, density_scale=0.45)

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("PineBranch_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh.shade_smooth()

# Create Object
obj = bpy.data.objects.new("PineBranch", mesh)
bpy.context.collection.objects.link(obj)

# Assign Materials to slots
obj.data.materials.append(mat_needle)
obj.data.materials.append(mat_bark)
obj.data.materials.append(mat_sheath)
obj.data.materials.append(mat_bud)

# Center object origin at geometry bounds
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
obj.location = (0, 0, 0)

# ==============================================================================
# 6. CAMERA & LIGHTING (Three-Quarter Perspective Setup)
# ==============================================================================
camera_data = bpy.data.cameras.new(name="Camera")
camera_data.lens = 70
camera_obj = bpy.data.objects.new("Camera", camera_data)
bpy.context.collection.objects.link(camera_obj)

# Position camera for cinematic three-quarter perspective
camera_obj.location = Vector((0.28, -0.32, 0.20))

# Point camera at center of pine branch
look_at = Vector((0.0, 0.0, 0.0))
direction = look_at - camera_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
camera_obj.rotation_euler = rot_quat.to_euler()

# Key Light (Warm sunlight angle)
key_light_data = bpy.data.lights.new(name="KeyLight", type='SUN')
key_light_data.energy = 3.5
key_light_data.color = (1.0, 0.95, 0.88)
key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
key_light_obj.location = Vector((1.0, -1.0, 2.0))
key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.collection.objects.link(key_light_obj)

# Fill Light (Cool sky ambient)
fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_light_data.energy = 15.0
fill_light_data.color = (0.7, 0.85, 1.0)
fill_light_data.size = 0.8
fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
fill_light_obj.location = Vector((-1.0, -0.5, 0.5))
bpy.context.collection.objects.link(fill_light_obj)

# Rim Light (Backlight highlighting delicate needles)
rim_light_data = bpy.data.lights.new(name="RimLight", type='SPOT')
rim_light_data.energy = 35.0
rim_light_data.spot_size = math.radians(60)
rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
rim_light_obj.location = Vector((-0.2, 0.8, 0.5))
rim_light_obj.rotation_euler = (math.radians(-45), math.radians(20), math.radians(-120))
bpy.context.collection.objects.link(rim_light_obj)
