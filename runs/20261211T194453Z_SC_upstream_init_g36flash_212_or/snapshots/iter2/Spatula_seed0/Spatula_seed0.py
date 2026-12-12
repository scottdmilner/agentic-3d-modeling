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


def get_profile(t):
    # t ranges from 0.0 (rear of handle) to 1.0 (front tip of head)
    if t < 0.45:  # Handle
        rel = t / 0.45
        w = lerp(0.020, 0.017, rel) + math.sin(rel * math.pi) * 0.002
        h = lerp(0.012, 0.009, rel)
        z = 0.0
        n = 2.4
    elif t < 0.60:  # Neck transition
        rel = (t - 0.45) / (0.60 - 0.45)
        s = smoothstep(0.0, 1.0, rel)
        w = lerp(0.017, 0.072, s)
        h = lerp(0.009, 0.0032, s)
        z = lerp(0.0, 0.0025, s)
        n = lerp(2.4, 6.0, s)
    else:  # Broad rectangular head
        rel = (t - 0.60) / (1.0 - 0.60)
        w = lerp(0.072, 0.078, rel)
        h = lerp(0.0032, 0.0018, rel)
        z = lerp(0.0025, 0.004, rel)
        n = 6.0

    return w, h, z, n


def superellipse_point(theta, w, h, z_center, n):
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
    return x, z


def create_spatula():
    clear_scene()

    num_t = 60
    num_theta = 32

    verts = []
    faces = []

    y_min = -0.15
    y_max = 0.15

    for i in range(num_t):
        t = i / (num_t - 1)
        y = lerp(y_min, y_max, t)
        w, h, z_c, n = get_profile(t)

        for j in range(num_theta):
            theta = (2.0 * math.pi * j) / num_theta
            x, z = superellipse_point(theta, w, h, z_c, n)
            verts.append((x, y, z))

    # Connect longitudinal ring faces
    for i in range(num_t - 1):
        for j in range(num_theta):
            j_next = (j + 1) % num_theta
            v0 = i * num_theta + j
            v1 = i * num_theta + j_next
            v2 = (i + 1) * num_theta + j_next
            v3 = (i + 1) * num_theta + j
            faces.append([v0, v1, v2, v3])

    # Rounded end cap for handle base
    back_center_idx = len(verts)
    w0, h0, z0, _ = get_profile(0.0)
    verts.append((0.0, y_min - 0.008, z0))
    for j in range(num_theta):
        j_next = (j + 1) % num_theta
        faces.append([back_center_idx, j_next, j])

    # Flat squared-off cap for front working edge
    front_center_idx = len(verts)
    w1, h1, z1, _ = get_profile(1.0)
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

    # Reorient normals
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Cut hanging hole in handle
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.004, depth=0.05, location=(0.0, y_min + 0.025, 0.0)
    )
    cutter = bpy.context.active_object

    bool_mod = spatula_obj.modifiers.new(name="Hole", type="BOOLEAN")
    bool_mod.operation = "DIFFERENCE"
    bool_mod.object = cutter
    bool_mod.solver = "EXACT"

    bpy.context.view_layer.objects.active = spatula_obj
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

    # Dark blue-gray material setup
    mat = bpy.data.materials.new(name="DarkBlueGray")
    mat.use_nodes = True
    color_rgba = (0.08, 0.12, 0.18, 1.0)
    mat.diffuse_color = color_rgba

    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = 0.4
        bsdf.inputs["Metallic"].default_value = 0.0

    spatula_obj.data.materials.append(mat)

    # Smooth shading and soft bevel modifier
    for p in spatula_obj.data.polygons:
        p.use_smooth = True

    bevel = spatula_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.0006
    bevel.segments = 2

    # Place object origin at bounding center
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    spatula_obj.location = (0, 0, 0)


create_spatula()