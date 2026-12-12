import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def offset_polygon_2d(poly_pts, distance):
    n = len(poly_pts)
    offset_pts = []
    for i in range(n):
        p_prev = poly_pts[(i - 1) % n]
        p_curr = poly_pts[i]
        p_next = poly_pts[(i + 1) % n]

        v1 = (p_curr[0] - p_prev[0], p_curr[1] - p_prev[1])
        len1 = math.hypot(v1[0], v1[1])
        u1 = (v1[0] / len1, v1[1] / len1) if len1 > 1e-6 else (1, 0)
        n1 = (-u1[1], u1[0])

        v2 = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        len2 = math.hypot(v2[0], v2[1])
        u2 = (v2[0] / len2, v2[1] / len2) if len2 > 1e-6 else (1, 0)
        n2 = (-u2[1], u2[0])

        n_sum = (n1[0] + n2[0], n1[1] + n2[1])
        len_sum = math.hypot(n_sum[0], n_sum[1])
        if len_sum < 1e-5:
            bisector = n1
        else:
            bisector = (n_sum[0] / len_sum, n_sum[1] / len_sum)

        dot = bisector[0] * n1[0] + bisector[1] * n1[1]
        dot = max(0.2, min(1.0, dot))
        d_eff = distance / dot

        offset_pts.append(
            (p_curr[0] + bisector[0] * d_eff, p_curr[1] + bisector[1] * d_eff)
        )
    return offset_pts


def get_top_left_poly(num_arc_pts=16):
    poly = [(-0.41, 1.55), (-0.05, 1.55)]
    r = 0.41
    cx, cz = 0.0, 2.00
    a_start = math.pi - math.asin(0.05 / r)
    a_end = math.pi

    for i in range(num_arc_pts + 1):
        t = i / num_arc_pts
        a = a_start + t * (a_end - a_start)
        poly.append((cx + r * math.cos(a), cz + r * math.sin(a)))

    return poly


def get_top_right_poly(num_arc_pts=16):
    poly = [(0.05, 1.55), (0.41, 1.55)]
    r = 0.41
    cx, cz = 0.0, 2.00
    a_start = 0.0
    a_end = math.asin(0.05 / r)

    for i in range(num_arc_pts + 1):
        t = i / num_arc_pts
        a = a_start + t * (a_end - a_start)
        poly.append((cx + r * math.cos(a), cz + r * math.sin(a)))

    return poly


def create_door_slab():
    poly = [(-0.50, 0.0), (0.50, 0.0), (0.50, 2.00)]
    num_arch_pts = 32
    for i in range(1, num_arch_pts):
        angle = (i / num_arch_pts) * math.pi
        x = 0.50 * math.cos(angle)
        z = 2.00 + 0.50 * math.sin(angle)
        poly.append((x, z))
    poly.append((-0.50, 2.00))

    bm = bmesh.new()
    front_verts = [bm.verts.new((x, -0.022, z)) for x, z in poly]
    back_verts = [bm.verts.new((x, 0.022, z)) for x, z in poly]

    bm.faces.new(reversed(front_verts))
    bm.faces.new(back_verts)

    n = len(poly)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new(
            [
                front_verts[i],
                front_verts[i_next],
                back_verts[i_next],
                back_verts[i],
            ]
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Door_Slab")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Door_Slab", me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_raised_panel_side(bm, poly_pts_2d, y_base, direction):
    profile = [
        (0.000, 0.000),
        (0.006, 0.008 * direction),
        (0.014, 0.004 * direction),
        (0.032, -0.004 * direction),
        (0.038, -0.002 * direction),
    ]

    loops_verts = []
    for dist, y_off in profile:
        pts_2d = (
            poly_pts_2d if dist == 0.0 else offset_polygon_2d(poly_pts_2d, dist)
        )
        curr_y = y_base + y_off
        ring = [bm.verts.new((x, curr_y, z)) for x, z in pts_2d]
        loops_verts.append(ring)

    for i in range(len(loops_verts) - 1):
        r1 = loops_verts[i]
        r2 = loops_verts[i + 1]
        n_pts = len(r1)
        for j in range(n_pts):
            j_next = (j + 1) % n_pts
            if direction < 0:
                bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            else:
                bm.faces.new([r1[j], r2[j], r2[j_next], r1[j_next]])

    inner_ring = loops_verts[-1]
    if direction < 0:
        bm.faces.new(reversed(inner_ring))
    else:
        bm.faces.new(inner_ring)


def create_all_panels():
    bm = bmesh.new()

    panels_2d = [
        [(-0.41, 0.15), (-0.05, 0.15), (-0.05, 0.85), (-0.41, 0.85)],
        [(0.05, 0.15), (0.41, 0.15), (0.41, 0.85), (0.05, 0.85)],
        [(-0.41, 0.95), (-0.05, 0.95), (-0.05, 1.45), (-0.41, 1.45)],
        [(0.05, 0.95), (0.41, 0.95), (0.41, 1.45), (0.05, 1.45)],
        get_top_left_poly(num_arc_pts=16),
        get_top_right_poly(num_arc_pts=16),
    ]

    for poly in panels_2d:
        build_raised_panel_side(bm, poly, y_base=-0.022, direction=-1.0)
        build_raised_panel_side(bm, poly, y_base=0.022, direction=1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Door_Panels")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Door_Panels", me)
    bpy.context.collection.objects.link(obj)
    return obj


def create_bar_handle():
    bm = bmesh.new()

    x_min, x_max = -0.36, 0.36
    r_bar = 0.013
    y_bar = -0.075
    z_bar = 1.05
    seg = 24

    left_verts = []
    right_verts = []
    for i in range(seg):
        ang = (i / seg) * 2.0 * math.pi
        dy = r_bar * math.cos(ang)
        dz = r_bar * math.sin(ang)
        left_verts.append(bm.verts.new((x_min, y_bar + dy, z_bar + dz)))
        right_verts.append(bm.verts.new((x_max, y_bar + dy, z_bar + dz)))

    for i in range(seg):
        i_next = (i + 1) % seg
        bm.faces.new(
            [left_verts[i], right_verts[i], right_verts[i_next], left_verts[i_next]]
        )

    center_l = bm.verts.new((x_min - 0.012, y_bar, z_bar))
    for i in range(seg):
        i_next = (i + 1) % seg
        bm.faces.new([center_l, left_verts[i_next], left_verts[i]])

    center_r = bm.verts.new((x_max + 0.012, y_bar, z_bar))
    for i in range(seg):
        i_next = (i + 1) % seg
        bm.faces.new([center_r, right_verts[i], right_verts[i_next]])

    post_xs = [-0.26, 0.26]
    r_post = 0.010
    y_start = -0.022

    for px in post_xs:
        p_door = []
        p_bar = []
        for i in range(16):
            ang = (i / 16) * 2.0 * math.pi
            dx = r_post * math.cos(ang)
            dz = r_post * math.sin(ang)
            p_door.append(bm.verts.new((px + dx, y_start, z_bar + dz)))
            p_bar.append(bm.verts.new((px + dx, y_bar, z_bar + dz)))

        for i in range(16):
            i_next = (i + 1) % 16
            bm.faces.new([p_door[i], p_door[i_next], p_bar[i_next], p_bar[i]])

        r_flange = 0.024
        f_front = []
        f_back = []
        for i in range(20):
            ang = (i / 20) * 2.0 * math.pi
            dx = r_flange * math.cos(ang)
            dz = r_flange * math.sin(ang)
            f_front.append(
                bm.verts.new((px + dx, y_start - 0.005, z_bar + dz))
            )
            f_back.append(bm.verts.new((px + dx, y_start, z_bar + dz)))

        for i in range(20):
            i_next = (i + 1) % 20
            bm.faces.new(
                [f_front[i], f_front[i_next], f_back[i_next], f_back[i]]
            )
        bm.faces.new(f_front)

    kx = 0.42
    kz = 0.97
    kw, kh, kd = 0.032, 0.075, 0.005
    ky_front = y_start - kd

    plate_pts = []
    for i in range(9):
        ang = math.pi + (i / 8) * math.pi
        dx = (kw / 2) * math.cos(ang)
        dz = -kh / 2 + (kw / 2) * (1 + math.sin(ang))
        plate_pts.append((kx + dx, kz + dz))
    for i in range(9):
        ang = (i / 8) * math.pi
        dx = (kw / 2) * math.cos(ang)
        dz = kh / 2 + (kw / 2) * (-1 + math.sin(ang))
        plate_pts.append((kx + dx, kz + dz))

    p_front = [bm.verts.new((x, ky_front, z)) for x, z in plate_pts]
    p_back = [bm.verts.new((x, y_start, z)) for x, z in plate_pts]

    n_p = len(plate_pts)
    for i in range(n_p):
        i_next = (i + 1) % n_p
        bm.faces.new([p_front[i], p_front[i_next], p_back[i_next], p_back[i]])
    bm.faces.new(reversed(p_front))

    cyl_v = []
    for i in range(12):
        ang = (i / 12) * 2.0 * math.pi
        dx = 0.007 * math.cos(ang)
        dz = 0.007 * math.sin(ang)
        cyl_v.append(bm.verts.new((kx + dx, ky_front - 0.003, kz + 0.01 + dz)))
    bm.faces.new(cyl_v)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Door_Handle")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Door_Handle", me)
    bpy.context.collection.objects.link(obj)
    return obj


def create_frame_and_casing():
    bm = bmesh.new()

    path = []
    num_side_pts = 10
    for i in range(num_side_pts):
        z = 0.20 + (i / num_side_pts) * 1.80
        path.append((-0.505, z, -1.0, 0.0))

    num_arch_pts = 32
    for i in range(num_arch_pts + 1):
        ang = math.pi - (i / num_arch_pts) * math.pi
        nx = math.cos(ang)
        nz = math.sin(ang)
        x = 0.505 * nx
        z = 2.00 + 0.505 * nz
        path.append((x, z, nx, nz))

    for i in range(1, num_side_pts + 1):
        z = 2.00 - (i / num_side_pts) * 1.80
        path.append((0.505, z, 1.0, 0.0))

    casing_profile = [
        (0.000, 0.000),
        (0.006, -0.010),
        (0.030, -0.012),
        (0.048, -0.024),
        (0.075, -0.012),
        (0.090, 0.000),
    ]

    grid_verts = []
    y_base = -0.065

    for x_p, z_p, nx, nz in path:
        row = []
        for dx, dy in casing_profile:
            vx = x_p + dx * nx
            vy = y_base + dy
            vz = z_p + dx * nz
            row.append(bm.verts.new((vx, vy, vz)))
        grid_verts.append(row)

    n_path = len(path)
    n_prof = len(casing_profile)
    for p in range(n_path - 1):
        r1 = grid_verts[p]
        r2 = grid_verts[p + 1]
        for k in range(n_prof - 1):
            bm.faces.new([r1[k], r1[k + 1], r2[k + 1], r2[k]])

    jamb_depth_front = -0.065
    jamb_depth_back = 0.065
    jamb_thick = 0.022

    jamb_grid_front = []
    jamb_grid_back = []

    for x_p, z_p, nx, nz in path:
        v_in_f = bm.verts.new((x_p, jamb_depth_front, z_p))
        v_in_b = bm.verts.new((x_p, jamb_depth_back, z_p))
        v_out_f = bm.verts.new(
            (x_p + jamb_thick * nx, jamb_depth_front, z_p + jamb_thick * nz)
        )
        v_out_b = bm.verts.new(
            (x_p + jamb_thick * nx, jamb_depth_back, z_p + jamb_thick * nz)
        )
        jamb_grid_front.append((v_in_f, v_out_f))
        jamb_grid_back.append((v_in_b, v_out_b))

    for p in range(n_path - 1):
        in_f1, out_f1 = jamb_grid_front[p]
        in_f2, out_f2 = jamb_grid_front[p + 1]
        in_b1, out_b1 = jamb_grid_back[p]
        in_b2, out_b2 = jamb_grid_back[p + 1]
        bm.faces.new([in_f1, in_f2, in_b2, in_b1])

    for side in [-1, 1]:
        px_min = -0.600 if side < 0 else 0.495
        px_max = -0.495 if side < 0 else 0.600
        py_min = -0.090
        py_max = 0.065
        pz_min = 0.000
        pz_max = 0.205

        v000 = bm.verts.new((px_min, py_max, pz_min))
        v100 = bm.verts.new((px_max, py_max, pz_min))
        v110 = bm.verts.new((px_max, py_min, pz_min))
        v010 = bm.verts.new((px_min, py_min, pz_min))

        v001 = bm.verts.new((px_min, py_max, pz_max))
        v101 = bm.verts.new((px_max, py_max, pz_max))
        v111 = bm.verts.new((px_max, py_min, pz_max - 0.010))
        v011 = bm.verts.new((px_min, py_min, pz_max - 0.010))

        bm.faces.new([v000, v100, v110, v010])
        bm.faces.new([v001, v011, v111, v101])
        bm.faces.new([v000, v010, v011, v001])
        bm.faces.new([v100, v101, v111, v110])
        bm.faces.new([v010, v110, v111, v011])
        bm.faces.new([v000, v001, v101, v100])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Door_Frame")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Door_Frame", me)
    bpy.context.collection.objects.link(obj)
    return obj


def create_hinges_and_threshold():
    bm = bmesh.new()

    hinge_zs = [0.35, 1.15, 1.80]
    r_barrel = 0.009
    h_barrel = 0.085
    hx = 0.503
    hy = 0.000

    for hz in hinge_zs:
        top_v = []
        bot_v = []
        seg = 16
        z_bot = hz - h_barrel / 2
        z_top = hz + h_barrel / 2

        for i in range(seg):
            ang = (i / seg) * 2.0 * math.pi
            dx = r_barrel * math.cos(ang)
            dy = r_barrel * math.sin(ang)
            bot_v.append(bm.verts.new((hx + dx, hy + dy, z_bot)))
            top_v.append(bm.verts.new((hx + dx, hy + dy, z_top)))

        for i in range(seg):
            i_next = (i + 1) % seg
            bm.faces.new([bot_v[i], bot_v[i_next], top_v[i_next], top_v[i]])

        bm.faces.new(reversed(bot_v))
        bm.faces.new(top_v)

        dp_v0 = bm.verts.new((0.470, -0.003, z_bot + 0.01))
        dp_v1 = bm.verts.new((0.500, -0.003, z_bot + 0.01))
        dp_v2 = bm.verts.new((0.500, 0.003, z_bot + 0.01))
        dp_v3 = bm.verts.new((0.470, 0.003, z_bot + 0.01))

        dp_v4 = bm.verts.new((0.470, -0.003, z_top - 0.01))
        dp_v5 = bm.verts.new((0.500, -0.003, z_top - 0.01))
        dp_v6 = bm.verts.new((0.500, 0.003, z_top - 0.01))
        dp_v7 = bm.verts.new((0.470, 0.003, z_top - 0.01))

        bm.faces.new([dp_v0, dp_v1, dp_v2, dp_v3])
        bm.faces.new([dp_v4, dp_v7, dp_v6, dp_v5])
        bm.faces.new([dp_v0, dp_v4, dp_v5, dp_v1])
        bm.faces.new([dp_v1, dp_v5, dp_v6, dp_v2])
        bm.faces.new([dp_v2, dp_v6, dp_v7, dp_v3])
        bm.faces.new([dp_v3, dp_v7, dp_v4, dp_v0])

    tx_min, tx_max = -0.520, 0.520
    ty_min, ty_max = -0.075, 0.075
    tz_bot, tz_top = -0.025, 0.000

    t0 = bm.verts.new((tx_min, ty_max, tz_bot))
    t1 = bm.verts.new((tx_max, ty_max, tz_bot))
    t2 = bm.verts.new((tx_max, ty_min, tz_bot))
    t3 = bm.verts.new((tx_min, ty_min, tz_bot))

    t4 = bm.verts.new((tx_min, ty_max - 0.015, tz_top))
    t5 = bm.verts.new((tx_max, ty_max - 0.015, tz_top))
    t6 = bm.verts.new((tx_max, ty_min + 0.015, tz_top))
    t7 = bm.verts.new((tx_min, ty_min + 0.015, tz_top))

    bm.faces.new([t0, t1, t2, t3])
    bm.faces.new([t4, t7, t6, t5])
    bm.faces.new([t0, t3, t7, t4])
    bm.faces.new([t1, t5, t6, t2])
    bm.faces.new([t3, t2, t6, t7])
    bm.faces.new([t0, t4, t5, t1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Door_Hardware")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Door_Hardware", me)
    bpy.context.collection.objects.link(obj)
    return obj


def main():
    clear_scene()

    obj_slab = create_door_slab()
    obj_panels = create_all_panels()
    obj_handle = create_bar_handle()
    obj_frame = create_frame_and_casing()
    obj_hardware = create_hinges_and_threshold()

    all_objs = [obj_slab, obj_panels, obj_handle, obj_frame, obj_hardware]

    bpy.context.view_layer.objects.active = obj_slab
    for o in all_objs:
        o.select_set(True)

    bpy.ops.object.join()

    final_obj = bpy.context.view_layer.objects.active
    final_obj.name = "Arched_Six_Panel_Door"

    bpy.ops.object.shade_smooth()
    final_obj.location = (0, 0, 0)


main()
