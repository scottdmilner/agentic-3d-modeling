import math
import bmesh
import bpy


def clear_scene():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def smoothstep(edge0, edge1, x):
    if x <= edge0:
        return 0.0
    if x >= edge1:
        return 1.0
    t = (x - edge0) / (edge1 - edge0)
    return t * t * (3.0 - 2.0 * t)


def get_spoon_params(y):
    # Length spans y in [-0.136, 0.064] (total length 0.20m)
    if y < 0.0:
        # Handle section (-0.136 to 0.0)
        u = (y - (-0.136)) / 0.136  # 0 at tail, 1 at neck

        # Handle width profile (half-width in meters)
        if u < 0.15:
            s = smoothstep(0.0, 0.15, u)
            w = 0.001 * (1 - s) + 0.0075 * s
        elif u < 0.6:
            s = smoothstep(0.15, 0.6, u)
            w = 0.0075 * (1 - s) + 0.0038 * s
        else:
            s = smoothstep(0.6, 1.0, u)
            w = 0.0038 * (1 - s) + 0.0045 * s

        # Handle Z centerline profile (ergonomic arch)
        if u < 0.5:
            s = smoothstep(0.0, 0.5, u)
            z_c = 0.010 * (1 - s) + 0.003 * s
        else:
            s = smoothstep(0.5, 1.0, u)
            z_c = 0.003 * (1 - s) + 0.002 * s

        z_r = z_c

    else:
        # Bowl section (0.0 to 0.064)
        u = y / 0.064  # 0 at neck, 1 at tip

        # Bowl width profile (oval head)
        oval_factor = math.sin(math.pi * (u**0.68))
        w_oval = 0.0215 * oval_factor

        blend = smoothstep(0.0, 0.2, u)
        w = 0.0045 * (1 - blend) + w_oval * blend

        if u > 0.85:
            taper = smoothstep(0.85, 1.0, u)
            w = w * (1 - taper) + 0.001 * taper

        # Bowl Z centerline (concave dish drop)
        dish_drop = math.sin(math.pi * (u**0.75)) * 0.013
        z_base = 0.002 * (1 - u) + 0.005 * u
        z_c = z_base - dish_drop

        # Rim Z height
        z_r = z_base + 0.002 * math.sin(math.pi * u)

    return w, z_c, z_r


def get_point(y, t):
    w, z_c, z_r = get_spoon_params(y)
    x = w * t

    # Cross-section profiles:
    # Handle top: subtle convex crown
    z_handle = z_c + 0.0010 * (1.0 - t**2)

    # Bowl dish: smooth concave curve
    z_bowl = z_c + (z_r - z_c) * (t**1.7)

    # Smooth transition around neck
    blend = smoothstep(-0.012, 0.012, y)
    z = z_handle * (1.0 - blend) + z_bowl * blend

    return x, y, z


def create_spoon():
    clear_scene()

    bm = bmesh.new()

    num_y = 70
    num_t = 7

    y_start = -0.136
    y_end = 0.064

    grid_verts = []

    # Generate vertices for top surface sheet (half width, X >= 0)
    for i in range(num_y):
        y_frac = i / (num_y - 1)
        y = y_start + (y_end - y_start) * y_frac
        row = []
        for j in range(num_t):
            t = j / (num_t - 1)
            x, y_co, z = get_point(y, t)
            v = bm.verts.new((x, y_co, z))
            row.append(v)
        grid_verts.append(row)

    # Create quad faces
    for i in range(num_y - 1):
        for j in range(num_t - 1):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            bm.faces.new((v1, v2, v3, v4))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Convert BMesh to Mesh object
    mesh = bpy.data.meshes.new("SpoonMesh")
    bm.to_mesh(mesh)
    bm.free()

    spoon_obj = bpy.data.objects.new("DiningSpoon", mesh)
    bpy.context.collection.objects.link(spoon_obj)
    bpy.context.view_layer.objects.active = spoon_obj
    spoon_obj.select_set(True)

    # 1. Mirror Modifier (across X axis for symmetry)
    mirror_mod = spoon_obj.modifiers.new(name="Mirror", type="MIRROR")
    mirror_mod.use_axis[0] = True
    mirror_mod.use_clip = True
    mirror_mod.merge_threshold = 0.0001

    # 2. Solidify Modifier (give spoon realistic wall thickness)
    solid_mod = spoon_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid_mod.thickness = 0.0022
    solid_mod.offset = -1.0
    solid_mod.use_rim = True
    solid_mod.use_even_offset = True

    # 3. Subdivision Surface Modifier (silky smooth continuous curvature)
    subsurf_mod = spoon_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2

    # Enable smooth shading
    for poly in spoon_obj.data.polygons:
        poly.use_smooth = True
    bpy.ops.object.shade_smooth()

    # Dark blue-gray material
    mat = bpy.data.materials.new(name="DarkBlueGraySpoon")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.09, 0.13, 0.18, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.75
        bsdf.inputs["Roughness"].default_value = 0.25

    spoon_obj.data.materials.append(mat)


create_spoon()
