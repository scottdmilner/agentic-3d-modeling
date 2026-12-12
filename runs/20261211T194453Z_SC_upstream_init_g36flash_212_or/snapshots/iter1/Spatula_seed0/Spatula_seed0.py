import math
import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def get_spatula_section(t):
    if t < 0.45:  # Handle
        rel = t / 0.45
        cap_t = max(0.0, min(1.0, rel / 0.12))
        w = lerp(0.012, 0.022, math.sqrt(cap_t))
        h = lerp(0.006, 0.012, math.sqrt(cap_t))

        bulge = math.sin(rel * math.pi) * 0.002
        w += bulge
        h += bulge * 0.8

        z = 0.003 * (1.0 - rel)
        n = 2.6
        dish = 0.0

    elif t < 0.62:  # Neck transition
        rel = (t - 0.45) / (0.62 - 0.45)
        s = smoothstep(0.0, 1.0, rel)

        w = lerp(0.022, 0.070, s)
        h = lerp(0.012, 0.004, s)
        z = lerp(0.0, 0.010, s)
        n = lerp(2.6, 6.0, s)
        dish = lerp(0.0, 0.0012, s)

    else:  # Spatula head
        rel = (t - 0.62) / (1.0 - 0.62)

        w = lerp(0.070, 0.076, rel)
        h = lerp(0.004, 0.0018, rel)
        z = lerp(0.010, 0.005, rel)
        n = 7.0
        dish = 0.0012 * (1.0 - rel * 0.5)

    return w, h, z, n, dish


def superellipse_point(theta, w, h, z_center, n, dish):
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    abs_c = abs(cos_t)
    abs_s = abs(sin_t)

    sx = (abs_c ** (2.0 / n)) if abs_c > 1e-6 else 0.0
    if cos_t < 0:
        sx = -sx

    sz = (abs_s ** (2.0 / n)) if abs_s > 1e-6 else 0.0
    if sin_t < 0:
        sz = -sz

    x = (w / 2.0) * sx
    z = z_center + (h / 2.0) * sz

    if sin_t > 0 and w > 0.001 and dish > 0:
        norm_x = x / (w / 2.0)
        z -= dish * (1.0 - norm_x * norm_x)

    return x, z


def create_spatula():
    clear_scene()

    num_t = 50
    num_theta = 32

    verts = []
    faces = []

    y_min = -0.17
    y_max = 0.15

    for i in range(num_t):
        t = i / (num_t - 1)
        y = lerp(y_min, y_max, t)
        w, h, z_c, n, dish = get_spatula_section(t)

        for j in range(num_theta):
            theta = (2.0 * math.pi * j) / num_theta
            x, z = superellipse_point(theta, w, h, z_c, n, dish)
            verts.append((x, y, z))

    # Ring faces
    for i in range(num_t - 1):
        for j in range(num_theta):
            j_next = (j + 1) % num_theta
            v0 = i * num_theta + j
            v1 = i * num_theta + j_next
            v2 = (i + 1) * num_theta + j_next
            v3 = (i + 1) * num_theta + j
            faces.append([v0, v1, v2, v3])

    # End caps
    # Back cap
    back_center_idx = len(verts)
    w0, h0, z0, _, _ = get_spatula_section(0.0)
    verts.append((0.0, y_min, z0))
    for j in range(num_theta):
        j_next = (j + 1) % num_theta
        faces.append([back_center_idx, j_next, j])

    # Front cap
    front_center_idx = len(verts)
    w1, h1, z1, _, _ = get_spatula_section(1.0)
    verts.append((0.0, y_max, z1))
    offset = (num_t - 1) * num_theta
    for j in range(num_theta):
        j_next = (j + 1) % num_theta
        faces.append([front_center_idx, offset + j, offset + j_next])

    mesh = bpy.data.meshes.new("Spatula_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    spatula_obj = bpy.data.objects.new("Cooking_Spatula", mesh)
    bpy.context.collection.objects.link(spatula_obj)
    bpy.context.view_layer.objects.active = spatula_obj
    spatula_obj.select_set(True)

    # Recalculate normals
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Cut hanging hole near rear of handle
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0035, depth=0.05, location=(0.0, y_min + 0.025, 0.0)
    )
    hole_cutter = bpy.context.active_object
    hole_cutter.scale = (1.0, 1.8, 1.0)
    bpy.ops.object.transform_apply(scale=True)

    bool_mod = spatula_obj.modifiers.new(name="HangingHole", type="BOOLEAN")
    bool_mod.operation = "DIFFERENCE"
    bool_mod.object = hole_cutter
    bool_mod.solver = "EXACT"

    bpy.context.view_layer.objects.active = spatula_obj
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    bpy.data.objects.remove(hole_cutter, do_unlink=True)

    # Shade smooth
    for poly in spatula_obj.data.polygons:
        poly.use_smooth = True

    # Add Bevel modifier
    bevel = spatula_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.0008
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    bevel.angle_limit = math.radians(40)

    # Dark blue-gray material
    mat = bpy.data.materials.new(name="DarkBlueGray_Silicone")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.12, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        bsdf.inputs["Metallic"].default_value = 0.0

    spatula_obj.data.materials.append(mat)

    # Recenter geometry to origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    spatula_obj.location = (0, 0, 0)


create_spatula()