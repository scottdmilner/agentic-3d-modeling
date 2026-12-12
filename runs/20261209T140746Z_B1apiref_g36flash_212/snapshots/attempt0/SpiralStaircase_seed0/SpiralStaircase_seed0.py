import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)


def add_cylinder(
    bm,
    bottom_center,
    radius,
    height,
    segments=24,
    top_cap=True,
    bot_cap=True,
):
    bot_verts = []
    top_verts = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = bottom_center.x + radius * math.cos(angle)
        y = bottom_center.y + radius * math.sin(angle)
        bot_verts.append(bm.verts.new((x, y, bottom_center.z)))
        top_verts.append(bm.verts.new((x, y, bottom_center.z + height)))

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new(
            (bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i])
        )

    if bot_cap:
        bm.faces.new(reversed(bot_verts))
    if top_cap:
        bm.faces.new(top_verts)


def add_sphere(bm, center, radius, rings=12, segments=24):
    grid = []
    v_top = bm.verts.new((center.x, center.y, center.z + radius))

    for r in range(1, rings):
        phi = math.pi * r / rings
        z = center.z + radius * math.cos(phi)
        r_xy = radius * math.sin(phi)
        ring_verts = []
        for s in range(segments):
            theta = 2.0 * math.pi * s / segments
            x = center.x + r_xy * math.cos(theta)
            y = center.y + r_xy * math.sin(theta)
            ring_verts.append(bm.verts.new((x, y, z)))
        grid.append(ring_verts)

    v_bot = bm.verts.new((center.x, center.y, center.z - radius))

    for s in range(segments):
        ns = (s + 1) % segments
        bm.faces.new((v_top, grid[0][s], grid[0][ns]))

    for r in range(rings - 2):
        for s in range(segments):
            ns = (s + 1) % segments
            bm.faces.new(
                (grid[r][s], grid[r + 1][s], grid[r + 1][ns], grid[r][ns])
            )

    last = rings - 2
    for s in range(segments):
        ns = (s + 1) % segments
        bm.faces.new((v_bot, grid[last][ns], grid[last][s]))


def add_tread(
    bm,
    z_top,
    z_bot,
    r_in,
    r_out,
    a_start,
    a_end,
    rad_segs=4,
    arc_segs=8,
):
    top_grid = []
    bot_grid = []

    for k in range(rad_segs + 1):
        r = r_in + (r_out - r_in) * (k / rad_segs)
        top_row = []
        bot_row = []
        for j in range(arc_segs + 1):
            a = a_start + (a_end - a_start) * (j / arc_segs)
            x = r * math.cos(a)
            y = r * math.sin(a)
            top_row.append(bm.verts.new((x, y, z_top)))
            bot_row.append(bm.verts.new((x, y, z_bot)))
        top_grid.append(top_row)
        bot_grid.append(bot_row)

    for k in range(rad_segs):
        for j in range(arc_segs):
            bm.faces.new(
                (
                    top_grid[k][j],
                    top_grid[k + 1][j],
                    top_grid[k + 1][j + 1],
                    top_grid[k][j + 1],
                )
            )
            bm.faces.new(
                (
                    bot_grid[k][j],
                    bot_grid[k][j + 1],
                    bot_grid[k + 1][j + 1],
                    bot_grid[k + 1][j],
                )
            )

    for j in range(arc_segs):
        bm.faces.new(
            (
                top_grid[rad_segs][j],
                bot_grid[rad_segs][j],
                bot_grid[rad_segs][j + 1],
                top_grid[rad_segs][j + 1],
            )
        )

    for j in range(arc_segs):
        bm.faces.new(
            (
                top_grid[0][j],
                top_grid[0][j + 1],
                bot_grid[0][j + 1],
                bot_grid[0][j],
            )
        )

    for k in range(rad_segs):
        bm.faces.new(
            (
                top_grid[k][0],
                bot_grid[k][0],
                bot_grid[k + 1][0],
                top_grid[k + 1][0],
            )
        )

    for k in range(rad_segs):
        bm.faces.new(
            (
                top_grid[k][arc_segs],
                top_grid[k + 1][arc_segs],
                bot_grid[k + 1][arc_segs],
                bot_grid[k][arc_segs],
            )
        )


def add_bracket(bm, z_bot, r_in, r_out, a_center, width=0.04, drop=0.14):
    r_bracket_end = r_in + (r_out - r_in) * 0.65
    half_w = width * 0.5

    tx = -math.sin(a_center)
    ty = math.cos(a_center)
    nx = math.cos(a_center)
    ny = math.sin(a_center)

    v_top_in_l = bm.verts.new(
        (r_in * nx - half_w * tx, r_in * ny - half_w * ty, z_bot)
    )
    v_top_in_r = bm.verts.new(
        (r_in * nx + half_w * tx, r_in * ny + half_w * ty, z_bot)
    )
    v_top_out_l = bm.verts.new(
        (
            r_bracket_end * nx - half_w * 0.4 * tx,
            r_bracket_end * ny - half_w * 0.4 * ty,
            z_bot,
        )
    )
    v_top_out_r = bm.verts.new(
        (
            r_bracket_end * nx + half_w * 0.4 * tx,
            r_bracket_end * ny + half_w * 0.4 * ty,
            z_bot,
        )
    )

    v_bot_l = bm.verts.new(
        (
            r_in * nx - half_w * 0.3 * tx,
            r_in * ny - half_w * 0.3 * ty,
            z_bot - drop,
        )
    )
    v_bot_r = bm.verts.new(
        (
            r_in * nx + half_w * 0.3 * tx,
            r_in * ny + half_w * 0.3 * ty,
            z_bot - drop,
        )
    )

    bm.faces.new((v_top_in_l, v_top_out_l, v_top_out_r, v_top_in_r))
    bm.faces.new((v_top_in_l, v_top_in_r, v_bot_r, v_bot_l))
    bm.faces.new((v_top_in_l, v_bot_l, v_top_out_l))
    bm.faces.new((v_top_in_r, v_top_out_r, v_bot_r))
    bm.faces.new((v_top_out_l, v_bot_l, v_bot_r, v_top_out_r))


def add_baluster(bm, x, y, z_start, height, r_main=0.015, segments=12):
    add_cylinder(
        bm, Vector((x, y, z_start)), r_main, height, segments, False, False
    )
    add_cylinder(
        bm,
        Vector((x, y, z_start + 0.04)),
        r_main * 1.6,
        0.03,
        segments,
        True,
        True,
    )
    add_cylinder(
        bm,
        Vector((x, y, z_start + height * 0.45)),
        r_main * 1.5,
        0.05,
        segments,
        True,
        True,
    )
    add_cylinder(
        bm,
        Vector((x, y, z_start + height - 0.07)),
        r_main * 1.6,
        0.03,
        segments,
        True,
        True,
    )


def add_swept_rail(bm, path_points, profile_func, num_profile_verts=12):
    rings = []
    n_pts = len(path_points)

    for i in range(n_pts):
        p = path_points[i]

        if i == 0:
            tangent = (path_points[1] - path_points[0]).normalized()
        elif i == n_pts - 1:
            tangent = (path_points[-1] - path_points[-2]).normalized()
        else:
            tangent = (path_points[i + 1] - path_points[i - 1]).normalized()

        up = Vector((0, 0, 1))
        normal = tangent.cross(up)
        if normal.length < 1e-4:
            normal = Vector((1, 0, 0))
        else:
            normal.normalize()
        binormal = normal.cross(tangent).normalized()

        ring_verts = []
        for j in range(num_profile_verts):
            phi = 2.0 * math.pi * j / num_profile_verts
            off_n, off_b = profile_func(phi)
            v_pos = p + off_n * normal + off_b * binormal
            ring_verts.append(bm.verts.new(v_pos))
        rings.append(ring_verts)

    for i in range(n_pts - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(num_profile_verts):
            nj = (j + 1) % num_profile_verts
            bm.faces.new((r1[j], r2[j], r2[nj], r1[nj]))

    bm.faces.new(reversed(rings[0]))
    bm.faces.new(rings[-1])


def handrail_profile(phi):
    r_n = 0.036 * math.cos(phi)
    r_b = 0.026 * math.sin(phi) + 0.004 * math.cos(2.0 * phi)
    return r_n, r_b


def midrail_profile(phi):
    return 0.016 * math.cos(phi), 0.016 * math.sin(phi)


def build_spiral_staircase():
    clear_scene()

    num_steps = 34
    total_height = 4.4
    turns = 1.25
    post_radius = 0.16
    tread_outer_radius = 1.35
    tread_thickness = 0.045
    handrail_height = 0.95
    midrail_height = 0.48

    step_angle = (2.0 * math.pi * turns) / num_steps
    dz = total_height / num_steps
    tread_angle = step_angle * 1.12

    bm = bmesh.new()

    post_total_height = total_height + handrail_height + 0.35
    add_cylinder(
        bm, Vector((0, 0, -0.1)), post_radius, post_total_height, 32, False, False
    )

    add_cylinder(bm, Vector((0, 0, -0.10)), 0.36, 0.08, 32, True, True)
    add_cylinder(bm, Vector((0, 0, -0.02)), 0.28, 0.07, 32, True, True)
    add_cylinder(bm, Vector((0, 0, 0.05)), 0.22, 0.07, 32, True, True)

    top_finial_z = post_total_height - 0.1
    add_cylinder(
        bm, Vector((0, 0, top_finial_z - 0.06)), 0.22, 0.06, 32, True, True
    )
    add_sphere(bm, Vector((0, 0, top_finial_z + 0.14)), 0.22, 16, 24)

    r_bal = tread_outer_radius - 0.07

    for i in range(num_steps):
        z_top = i * dz
        z_bot = z_top - tread_thickness
        a_start = i * step_angle
        a_end = a_start + tread_angle

        add_tread(
            bm,
            z_top,
            z_bot,
            post_radius - 0.01,
            tread_outer_radius,
            a_start,
            a_end,
            rad_segs=4,
            arc_segs=8,
        )

        add_bracket(
            bm,
            z_bot,
            post_radius,
            tread_outer_radius,
            (a_start + a_end) * 0.5,
            width=0.045,
            drop=0.14,
        )

        for b in range(2):
            a_bal = a_start + (0.28 + 0.44 * b) * tread_angle
            x_bal = r_bal * math.cos(a_bal)
            y_bal = r_bal * math.sin(a_bal)
            add_baluster(bm, x_bal, y_bal, z_top, handrail_height)

    num_rail_samples = num_steps * 6
    rail_path = []
    midrail_path = []
    a_max = (num_steps - 0.1) * step_angle

    for k in range(num_rail_samples + 1):
        t = k / num_rail_samples
        a = t * a_max
        z_tread = (a / step_angle) * dz
        x = r_bal * math.cos(a)
        y = r_bal * math.sin(a)
        rail_path.append(Vector((x, y, z_tread + handrail_height)))
        midrail_path.append(Vector((x, y, z_tread + midrail_height)))

    add_swept_rail(
        bm, rail_path, handrail_profile, num_profile_verts=14
    )
    add_swept_rail(
        bm, midrail_path, midrail_profile, num_profile_verts=10
    )

    mesh = bpy.data.meshes.new("SpiralStaircaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SpiralStaircase", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.shade_smooth()


build_spiral_staircase()
