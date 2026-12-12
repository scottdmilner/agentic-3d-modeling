import math
import bpy


def lerp(a, b, t):
    return a + (b - a) * t


def evaluate_section(y):
    """
    Evaluates profile dimensions for a given Y position along the spatula.
    Returns: (width, height, z_center, super_ellipse_n, concavity)
    """
    if y < 0.020:
        t = y / 0.020
        w = lerp(0.012, 0.024, math.sqrt(max(0.0, t)))
        h = lerp(0.006, 0.013, math.sqrt(max(0.0, t)))
        z = 0.018
        n = lerp(2.2, 3.5, t)
        concavity = 0.0
    elif y < 0.160:
        t = (y - 0.020) / (0.160 - 0.020)
        swell = math.sin(t * math.pi) * 0.0025
        w = 0.024 + swell
        h = 0.013 + swell * 1.2
        z = 0.018
        n = 3.8
        concavity = 0.0
    elif y < 0.220:
        t = (y - 0.160) / (0.220 - 0.160)
        st = t * t * (3.0 - 2.0 * t)
        w = lerp(0.024, 0.018, st)
        h = lerp(0.013, 0.008, st)
        z = lerp(0.018, 0.005, st)
        n = lerp(3.8, 2.5, st)
        concavity = 0.0
    elif y < 0.250:
        t = (y - 0.220) / (0.250 - 0.220)
        st = t * t * (3.0 - 2.0 * t)
        w = lerp(0.018, 0.065, st)
        h = lerp(0.008, 0.0045, st)
        z = lerp(0.005, 0.002, st)
        n = lerp(2.5, 5.5, st)
        concavity = lerp(0.0, 0.0010, st)
    elif y < 0.330:
        t = (y - 0.250) / (0.330 - 0.250)
        w = lerp(0.065, 0.078, t)
        h = lerp(0.0045, 0.0030, t)
        z = lerp(0.002, 0.001, t)
        n = 7.0
        concavity = 0.0012
    else:
        t = (y - 0.330) / (0.340 - 0.330)
        w = lerp(0.078, 0.080, t)
        h = lerp(0.0030, 0.0015, t)
        z = lerp(0.001, 0.0005, t)
        n = 8.0
        concavity = lerp(0.0012, 0.0, t)

    return w, h, z, n, concavity


def superellipse_pt(theta, w, h, z_center, n, concavity):
    """Computes a point on a super-elliptical cross section."""
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    abs_cos = abs(cos_t)
    abs_sin = abs(sin_t)

    sx = (abs_cos ** (2.0 / n)) if abs_cos > 1e-7 else 0.0
    if cos_t < 0:
        sx = -sx

    sz = (abs_sin ** (2.0 / n)) if abs_sin > 1e-7 else 0.0
    if sin_t < 0:
        sz = -sz

    x = (w / 2.0) * sx
    z_base = z_center + (h / 2.0) * sz

    if sz > 0 and w > 1e-5:
        rel_x = max(-1.0, min(1.0, 2.0 * x / w))
        z = z_base - concavity * (1.0 - rel_x * rel_x)
    else:
        z = z_base

    return x, z


def build_spatula():
    # 1. Clear existing objects
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # 2. Build cross-sectional mesh grid
    y_samples = []

    # Sampling distribution along length
    for i in range(12):
        y_samples.append(0.000 + (0.020 - 0.000) * (i / 11))
    for i in range(1, 21):
        y_samples.append(0.020 + (0.160 - 0.020) * (i / 20))
    for i in range(1, 16):
        y_samples.append(0.160 + (0.220 - 0.160) * (i / 15))
    for i in range(1, 11):
        y_samples.append(0.220 + (0.250 - 0.220) * (i / 10))
    for i in range(1, 21):
        y_samples.append(0.250 + (0.330 - 0.250) * (i / 20))
    for i in range(1, 9):
        y_samples.append(0.330 + (0.340 - 0.330) * (i / 8))

    n_theta = 32
    verts = []
    faces = []

    for y_val in y_samples:
        w, h, z_c, n, conc = evaluate_section(y_val)
        for j in range(n_theta):
            theta = (2.0 * math.pi * j) / n_theta
            x, z = superellipse_pt(theta, w, h, z_c, n, conc)
            verts.append((x, y_val, z))

    n_rings = len(y_samples)

    # Connect ring faces
    for r in range(n_rings - 1):
        for j in range(n_theta):
            j_next = (j + 1) % n_theta
            v0 = r * n_theta + j
            v1 = r * n_theta + j_next
            v2 = (r + 1) * n_theta + j_next
            v3 = (r + 1) * n_theta + j

            faces.append([v0, v3, v2, v1])

    # End caps
    # Rear cap (y=0)
    v_rear_idx = len(verts)
    _, _, z_rear, _, _ = evaluate_section(0.0)
    verts.append((0.0, 0.0, z_rear))
    for j in range(n_theta):
        j_next = (j + 1) % n_theta
        faces.append([v_rear_idx, j, j_next])

    # Front cap (y=0.340)
    v_front_idx = len(verts)
    _, _, z_front, _, _ = evaluate_section(0.340)
    verts.append((0.0, 0.340, z_front))
    base_last_ring = (n_rings - 1) * n_theta
    for j in range(n_theta):
        j_next = (j + 1) % n_theta
        faces.append([v_front_idx, base_last_ring + j_next, base_last_ring + j])

    # 3. Create Mesh & Object
    spatula_mesh = bpy.data.meshes.new("Spatula_Mesh")
    spatula_mesh.from_pydata(verts, [], faces)
    spatula_mesh.update()

    spatula_obj = bpy.data.objects.new("Cooking_Spatula", spatula_mesh)
    bpy.context.collection.objects.link(spatula_obj)
    bpy.context.view_layer.objects.active = spatula_obj
    spatula_obj.select_set(True)

    # Recalculate normals
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # 4. Create Hanging Hole (Boolean Cutout)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0035, depth=0.1, location=(0.0, 0.038, 0.018), vertices=32
    )
    cutter = bpy.context.active_object
    cutter.scale = (1.0, 1.8, 1.0)
    bpy.ops.object.transform_apply(scale=True)

    bool_mod = spatula_obj.modifiers.new(name="Hanging_Hole", type="BOOLEAN")
    bool_mod.operation = "DIFFERENCE"
    bool_mod.object = cutter
    bool_mod.solver = "EXACT"

    bpy.context.view_layer.objects.active = spatula_obj
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

    # 5. Add Bevel & Subdivision Modifiers
    bevel_mod = spatula_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel_mod.width = 0.0006
    bevel_mod.segments = 2
    bevel_mod.limit_method = "ANGLE"
    bevel_mod.angle_limit = math.radians(35)

    subsurf_mod = spatula_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 2

    bpy.ops.object.shade_smooth()

    # 6. Apply Dark Blue-Gray Material
    mat = bpy.data.materials.new(name="DarkBlueGray_Silicone")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        # Dark blue-gray coloring across the entire piece
        bsdf.inputs["Base Color"].default_value = (0.10, 0.14, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        bsdf.inputs["Metallic"].default_value = 0.02

    spatula_obj.data.materials.append(mat)

    # Center origin slightly to model center
    spatula_obj.location = (0.0, -0.17, 0.0)

    # 7. Setup Camera for Slightly Elevated Top-Down View
    cam_data = bpy.data.cameras.new("Spatula_Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Spatula_Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    cam_obj.location = (0.0, -0.18, 0.38)
    cam_obj.rotation_euler = (math.radians(28), 0.0, 0.0)

    # 8. Setup Lighting
    key_light_data = bpy.data.lights.new(name="Key_Light", type="AREA")
    key_light_data.energy = 15.0
    key_light_data.size = 0.5
    key_light = bpy.data.objects.new("Key_Light", key_light_data)
    key_light.location = (0.25, -0.25, 0.45)
    key_light.rotation_euler = (
        math.radians(35),
        math.radians(15),
        math.radians(-20),
    )
    bpy.context.collection.objects.link(key_light)

    fill_light_data = bpy.data.lights.new(name="Fill_Light", type="AREA")
    fill_light_data.energy = 6.0
    fill_light_data.size = 0.6
    fill_light = bpy.data.objects.new("Fill_Light", fill_light_data)
    fill_light.location = (-0.25, 0.10, 0.35)
    fill_light.rotation_euler = (
        math.radians(20),
        math.radians(-20),
        math.radians(45),
    )
    bpy.context.collection.objects.link(fill_light)

    bpy.context.view_layer.objects.active = spatula_obj


build_spatula()
