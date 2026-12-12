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
    val += 0.50 * math.sin(x * 5.1 + y * 3.3 + 1.2)
    val += 0.30 * math.cos(x * 10.7 - y * 8.2 + 2.5)
    val += 0.15 * math.sin(x * 21.3 + y * 19.1 + z * 5.1)
    val += 0.08 * math.cos(x * 43.2 - y * 37.4)
    return val


def create_leaf_quad(bm, p0, p_mid, p_tip, side_vec):
    v0 = bm.verts.new(p0)
    v1 = bm.verts.new(p_mid - side_vec)
    v2 = bm.verts.new(p_tip)
    v3 = bm.verts.new(p_mid + side_vec)
    try:
        bm.faces.new((v0, v1, v2, v3))
    except ValueError:
        pass


def add_moss_shoot(bm, origin, normal, scale, shoot_type, rng):
    up = normal.normalized()
    if abs(up.z) < 0.9:
        tangent = up.cross(Vector((0, 0, 1))).normalized()
    else:
        tangent = up.cross(Vector((1, 0, 0))).normalized()
    bitangent = up.cross(tangent).normalized()

    if shoot_type == 0:
        # Rosette-style cluster of small leaves
        num_leaves = rng.randint(5, 7)
        leaf_len = 0.045 * scale
        leaf_w = 0.016 * scale
        angle_offset = rng.uniform(0, math.pi * 2)

        for k in range(num_leaves):
            ang = angle_offset + k * (2 * math.pi / num_leaves)
            dir_vec = (
                math.cos(ang) * tangent + math.sin(ang) * bitangent + 0.4 * up
            ).normalized()

            p0 = origin
            p_mid = origin + dir_vec * (leaf_len * 0.5) + up * (leaf_len * 0.1)
            p_tip = origin + dir_vec * leaf_len + up * (leaf_len * 0.2)
            side_vec = dir_vec.cross(up).normalized() * (leaf_w * 0.5)

            create_leaf_quad(bm, p0, p_mid, p_tip, side_vec)

    elif shoot_type == 1:
        # Spiral leafy shoot along stem
        height = 0.07 * scale
        num_steps = 6
        leaf_len = 0.038 * scale
        leaf_w = 0.012 * scale

        for step in range(num_steps):
            t = step / float(num_steps)
            pos = origin + up * (t * height)
            ang = step * 2.3
            dir_vec = (
                math.cos(ang) * tangent
                + math.sin(ang) * bitangent
                + (0.3 + 0.4 * t) * up
            ).normalized()

            p0 = pos
            p_mid = pos + dir_vec * (leaf_len * 0.5)
            p_tip = pos + dir_vec * leaf_len + up * (leaf_len * 0.15)
            side_vec = dir_vec.cross(up).normalized() * (leaf_w * 0.5)

            create_leaf_quad(bm, p0, p_mid, p_tip, side_vec)

    else:
        # Tiny moss stalk with capsule (sporophyte)
        stalk_h = 0.09 * scale
        stalk_top = origin + up * stalk_h + tangent * (0.015 * scale)
        p0 = origin
        dir_vec = (stalk_top - p0).normalized()
        side_vec = dir_vec.cross(bitangent).normalized() * (0.004 * scale)

        create_leaf_quad(bm, p0, p0 + dir_vec * 0.5 * stalk_h, stalk_top, side_vec)

        # Micro capsule at tip
        cap_r = 0.012 * scale
        c_center = stalk_top + up * cap_r
        cv0 = bm.verts.new(c_center - side_vec * 1.5)
        cv1 = bm.verts.new(c_center + up * cap_r * 1.5)
        cv2 = bm.verts.new(c_center + side_vec * 1.5)
        cv3 = bm.verts.new(c_center - up * cap_r * 0.8)
        try:
            bm.faces.new((cv0, cv3, cv2, cv1))
        except ValueError:
            pass


def build_moss_fragment():
    clear_scene()

    bm = bmesh.new()

    Nu = 44
    Nv = 22
    arc_span = math.radians(115.0)

    top_grid = []
    bot_grid = []

    # Construct curved wedge / crescent substrate mesh
    for i in range(Nu + 1):
        u = i / Nu
        theta = -arc_span / 2.0 + u * arc_span
        taper = math.sin(u * math.pi) ** 0.5
        w = 0.50 * (0.15 + 0.85 * taper)
        r_center = 1.0 + 0.035 * math.sin(theta * 3.0)

        r_in = r_center - w * 0.5
        r_out = r_center + w * 0.5

        row_top = []
        row_bot = []

        for j in range(Nv + 1):
            v = j / Nv
            r = r_in + v * (r_out - r_in)

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            v_arch = math.sin(v * math.pi) ** 0.70
            n_val = organic_noise(x * 4.0, y * 4.0) * 0.03

            z_top = 0.02 + 0.28 * taper * v_arch + n_val
            z_top = max(0.005, z_top)

            v_top = bm.verts.new((x, y, z_top))
            v_bot = bm.verts.new((x, y, 0.0))

            row_top.append(v_top)
            row_bot.append(v_bot)

        top_grid.append(row_top)
        bot_grid.append(row_bot)

    # Top faces (rounded substrate top)
    for i in range(Nu):
        for j in range(Nv):
            try:
                bm.faces.new(
                    (
                        top_grid[i][j],
                        top_grid[i + 1][j],
                        top_grid[i + 1][j + 1],
                        top_grid[i][j + 1],
                    )
                )
            except ValueError:
                pass

    # Bottom faces (flat base)
    for i in range(Nu):
        for j in range(Nv):
            try:
                bm.faces.new(
                    (
                        bot_grid[i][j],
                        bot_grid[i][j + 1],
                        bot_grid[i + 1][j + 1],
                        bot_grid[i + 1][j],
                    )
                )
            except ValueError:
                pass

    # Inner side rim
    for i in range(Nu):
        try:
            bm.faces.new(
                (
                    bot_grid[i][0],
                    bot_grid[i + 1][0],
                    top_grid[i + 1][0],
                    top_grid[i][0],
                )
            )
        except ValueError:
            pass

    # Outer side rim
    for i in range(Nu):
        try:
            bm.faces.new(
                (
                    bot_grid[i][Nv],
                    top_grid[i][Nv],
                    top_grid[i + 1][Nv],
                    bot_grid[i + 1][Nv],
                )
            )
        except ValueError:
            pass

    # Tip end caps
    for j in range(Nv):
        try:
            bm.faces.new(
                (
                    bot_grid[0][j],
                    top_grid[0][j],
                    top_grid[0][j + 1],
                    bot_grid[0][j + 1],
                )
            )
        except ValueError:
            pass

        try:
            bm.faces.new(
                (
                    bot_grid[Nu][j],
                    bot_grid[Nu][j + 1],
                    top_grid[Nu][j + 1],
                    top_grid[Nu][j],
                )
            )
        except ValueError:
            pass

    # Scatter procedural micro moss shoots on upper surface
    rng = random.Random(101)
    num_shoots = 550

    for _ in range(num_shoots):
        u = rng.uniform(0.04, 0.96)
        v = rng.uniform(0.08, 0.92)

        theta = -arc_span / 2.0 + u * arc_span
        taper = math.sin(u * math.pi) ** 0.5
        w = 0.50 * (0.15 + 0.85 * taper)
        r_center = 1.0 + 0.035 * math.sin(theta * 3.0)

        r_in = r_center - w * 0.5
        r_out = r_center + w * 0.5
        r = r_in + v * (r_out - r_in)

        x = r * math.cos(theta)
        y = r * math.sin(theta)

        v_arch = math.sin(v * math.pi) ** 0.70
        n_val = organic_noise(x * 4.0, y * 4.0) * 0.03
        z_top = 0.02 + 0.28 * taper * v_arch + n_val

        pos = Vector((x, y, z_top))
        norm = Vector(
            (
                -math.cos(theta) * (v - 0.5) * 0.8,
                -math.sin(theta) * (v - 0.5) * 0.8,
                1.0,
            )
        ).normalized()

        scale = rng.uniform(0.7, 1.3)
        shoot_type = rng.choice([0, 0, 1, 1, 2])
        add_moss_shoot(bm, pos, norm, scale, shoot_type, rng)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("Moss_Fragment_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Moss_Fragment", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.shade_smooth()

    # Muted olive-brown material
    mat = bpy.data.materials.new(name="Moss_OliveBrown")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.27, 0.24, 0.11, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.80

    mesh.materials.append(mat)


build_moss_fragment()
