import math
import random
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def organic_noise(x, y, z=0.0):
    val = 0.0
    val += 0.50 * math.sin(x * 4.1 + y * 2.3 + 1.2)
    val += 0.30 * math.cos(x * 8.7 - y * 6.2 + 2.5)
    val += 0.15 * math.sin(x * 17.3 + y * 19.1 + z * 5.1)
    val += 0.08 * math.cos(x * 35.2 - y * 31.4)
    return val


def set_face_color(face, color_layer, color_rgba):
    for loop in face.loops:
        loop[color_layer] = color_rgba


def add_moss_shoot(bm, origin, normal, scale, shoot_type, color_layer, random_seed):
    rng = random.Random(random_seed)

    up = normal.normalized()
    if abs(up.z) < 0.9:
        tangent = up.cross(Vector((0, 0, 1))).normalized()
    else:
        tangent = up.cross(Vector((1, 0, 0))).normalized()
    bitangent = up.cross(tangent).normalized()

    var = rng.uniform(-0.035, 0.035)
    c_stem = (0.24 + var, 0.21 + var, 0.09 + var * 0.5, 1.0)
    c_leaf_mid = (0.30 + var, 0.27 + var, 0.11 + var * 0.5, 1.0)
    c_leaf_tip = (0.38 + var, 0.34 + var, 0.14 + var * 0.5, 1.0)

    if shoot_type == 0:
        num_leaves = rng.randint(5, 7)
        stem_h = 0.04 * scale

        for layer in range(2):
            layer_h = stem_h * (0.3 + 0.5 * layer)
            layer_base = origin + up * layer_h
            leaf_len = (0.045 - 0.01 * layer) * scale
            leaf_w = 0.015 * scale

            angle_offset = rng.uniform(0, math.pi * 2)
            for k in range(num_leaves):
                ang = angle_offset + k * (2 * math.pi / num_leaves)
                dir_vec = (
                    math.cos(ang) * tangent + math.sin(ang) * bitangent + 0.45 * up
                ).normalized()

                p0 = layer_base
                p_mid = layer_base + dir_vec * (leaf_len * 0.5)
                p_tip = layer_base + dir_vec * leaf_len + up * (leaf_len * 0.2)
                side_vec = dir_vec.cross(up).normalized() * (leaf_w * 0.5)

                v0 = bm.verts.new(p0)
                v1 = bm.verts.new(p_mid - side_vec)
                v2 = bm.verts.new(p_tip)
                v3 = bm.verts.new(p_mid + side_vec)

                try:
                    f = bm.faces.new((v0, v1, v2, v3))
                    f.loops[0][color_layer] = c_stem
                    f.loops[1][color_layer] = c_leaf_mid
                    f.loops[2][color_layer] = c_leaf_tip
                    f.loops[3][color_layer] = c_leaf_mid
                except ValueError:
                    pass

    elif shoot_type == 1:
        height = 0.065 * scale
        num_verts = 7
        angle_step = 2.4
        leaf_len = 0.038 * scale
        leaf_w = 0.012 * scale

        for step in range(num_verts):
            t = step / float(num_verts)
            pos = origin + up * (t * height)
            ang = step * angle_step
            dir_vec = (
                math.cos(ang) * tangent
                + math.sin(ang) * bitangent
                + (0.3 + 0.3 * t) * up
            ).normalized()

            p0 = pos
            p_mid = pos + dir_vec * (leaf_len * 0.5)
            p_tip = pos + dir_vec * leaf_len + up * (leaf_len * 0.15)
            side_vec = dir_vec.cross(up).normalized() * (leaf_w * 0.5)

            v0 = bm.verts.new(p0)
            v1 = bm.verts.new(p_mid - side_vec)
            v2 = bm.verts.new(p_tip)
            v3 = bm.verts.new(p_mid + side_vec)

            try:
                f = bm.faces.new((v0, v1, v2, v3))
                f.loops[0][color_layer] = c_stem
                f.loops[1][color_layer] = c_leaf_mid
                f.loops[2][color_layer] = c_leaf_tip
                f.loops[3][color_layer] = c_leaf_mid
            except ValueError:
                pass

    else:
        num_petals = rng.randint(4, 6)
        radius = 0.032 * scale
        angle_offset = rng.uniform(0, math.pi * 2)

        for k in range(num_petals):
            ang = angle_offset + k * (2 * math.pi / num_petals)
            dir_vec = (
                math.cos(ang) * tangent + math.sin(ang) * bitangent + 0.6 * up
            ).normalized()

            p0 = origin
            p_tip = origin + dir_vec * radius
            p_mid = origin + dir_vec * (radius * 0.5) + up * (radius * 0.2)
            side_vec = dir_vec.cross(up).normalized() * (radius * 0.3)

            v0 = bm.verts.new(p0)
            v1 = bm.verts.new(p_mid - side_vec)
            v2 = bm.verts.new(p_tip)
            v3 = bm.verts.new(p_mid + side_vec)

            try:
                f = bm.faces.new((v0, v1, v2, v3))
                f.loops[0][color_layer] = c_stem
                f.loops[1][color_layer] = c_leaf_mid
                f.loops[2][color_layer] = c_leaf_tip
                f.loops[3][color_layer] = c_leaf_mid
            except ValueError:
                pass


def build_moss_fragment():
    clear_scene()

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")

    Nu = 48
    Nv = 24
    arc_span = math.radians(115.0)

    top_grid = []
    bot_grid = []

    for i in range(Nu + 1):
        u = i / Nu
        theta = -arc_span / 2.0 + u * arc_span
        taper = math.sin(u * math.pi) ** 0.5
        w = 0.48 * (taper**0.7)
        r_center = 1.0 + 0.03 * math.sin(theta * 3.0)

        r_in = r_center - w * 0.5
        r_out = r_center + w * 0.5

        row_top = []
        row_bot = []

        for j in range(Nv + 1):
            v = j / Nv
            r = r_in + v * (r_out - r_in)

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            v_arch = math.sin(v * math.pi) ** 0.75
            n_val = organic_noise(x * 3.5, y * 3.5) * 0.025

            z_top = 0.03 + 0.30 * taper * v_arch + n_val
            z_top = max(0.008, z_top)

            v_top = bm.verts.new((x, y, z_top))
            v_bot = bm.verts.new((x, y, 0.0))

            row_top.append(v_top)
            row_bot.append(v_bot)

        top_grid.append(row_top)
        bot_grid.append(row_bot)

    # Top faces (rounded substrate top)
    for i in range(Nu):
        for j in range(Nv):
            f = bm.faces.new(
                (
                    top_grid[i][j],
                    top_grid[i + 1][j],
                    top_grid[i + 1][j + 1],
                    top_grid[i][j + 1],
                )
            )
            c_val = organic_noise(i * 0.2, j * 0.2) * 0.025
            col = (0.23 + c_val, 0.20 + c_val, 0.09 + c_val * 0.5, 1.0)
            set_face_color(f, color_layer, col)

    # Bottom faces (flat base)
    for i in range(Nu):
        for j in range(Nv):
            f = bm.faces.new(
                (
                    bot_grid[i][j],
                    bot_grid[i][j + 1],
                    bot_grid[i + 1][j + 1],
                    bot_grid[i + 1][j],
                )
            )
            set_face_color(f, color_layer, (0.15, 0.12, 0.07, 1.0))

    # Side faces: Inner rim
    for i in range(Nu):
        f = bm.faces.new(
            (
                bot_grid[i][0],
                bot_grid[i + 1][0],
                top_grid[i + 1][0],
                top_grid[i][0],
            )
        )
        set_face_color(f, color_layer, (0.19, 0.16, 0.08, 1.0))

    # Side faces: Outer rim
    for i in range(Nu):
        f = bm.faces.new(
            (
                bot_grid[i][Nv],
                top_grid[i][Nv],
                top_grid[i + 1][Nv],
                bot_grid[i + 1][Nv],
            )
        )
        set_face_color(f, color_layer, (0.19, 0.16, 0.08, 1.0))

    # Side caps at crescent ends
    for j in range(Nv):
        f1 = bm.faces.new(
            (
                bot_grid[0][j],
                top_grid[0][j],
                top_grid[0][j + 1],
                bot_grid[0][j + 1],
            )
        )
        set_face_color(f1, color_layer, (0.19, 0.16, 0.08, 1.0))

        f2 = bm.faces.new(
            (
                bot_grid[Nu][j],
                bot_grid[Nu][j + 1],
                top_grid[Nu][j + 1],
                top_grid[Nu][j],
            )
        )
        set_face_color(f2, color_layer, (0.19, 0.16, 0.08, 1.0))

    # Scatter dense micro moss shoots across upper surface
    random.seed(101)
    num_shoots = 500

    for idx in range(num_shoots):
        u = random.uniform(0.04, 0.96)
        v = random.uniform(0.08, 0.92)

        theta = -arc_span / 2.0 + u * arc_span
        taper = math.sin(u * math.pi) ** 0.5
        w = 0.48 * (taper**0.7)
        r_center = 1.0 + 0.03 * math.sin(theta * 3.0)

        r_in = r_center - w * 0.5
        r_out = r_center + w * 0.5
        r = r_in + v * (r_out - r_in)

        x = r * math.cos(theta)
        y = r * math.sin(theta)

        v_arch = math.sin(v * math.pi) ** 0.75
        n_val = organic_noise(x * 3.5, y * 3.5) * 0.025
        z_top = 0.03 + 0.30 * taper * v_arch + n_val

        pos = Vector((x, y, z_top))
        norm = Vector(
            (
                -math.cos(theta) * (v - 0.5) * 0.7,
                -math.sin(theta) * (v - 0.5) * 0.7,
                1.0,
            )
        ).normalized()

        scale = random.uniform(0.65, 1.35)
        shoot_type = random.choice([0, 0, 1, 1, 2])
        add_moss_shoot(bm, pos, norm, scale, shoot_type, color_layer, idx * 37 + 13)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("Moss_Fragment_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Moss_Fragment", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.shade_smooth()

    # Material with muted olive-brown shading driven by vertex color attributes
    mat = bpy.data.materials.new(name="Moss_OliveBrown")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output_node = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    attr_node = nodes.new(type="ShaderNodeColorAttribute")
    attr_node.attribute_name = "Color"

    links.new(attr_node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.65

    links.new(bsdf.outputs["BSDF"], output_node.inputs["Surface"])
    mesh.materials.append(mat)


build_moss_fragment()
