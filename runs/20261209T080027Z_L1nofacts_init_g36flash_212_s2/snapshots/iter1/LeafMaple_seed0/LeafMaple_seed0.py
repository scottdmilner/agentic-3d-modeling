import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)


def point_segment_distance(px, py, ax, ay, bx, by):
    abx = bx - ax
    aby = by - ay
    apx = px - ax
    apy = py - ay
    ab2 = abx * abx + aby * aby
    if ab2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, (apx * abx + apy * aby) / ab2))
    proj_x = ax + t * abx
    proj_y = ay + t * aby
    dist = math.hypot(px - proj_x, py - proj_y)
    return dist, t


def get_leaf_profile(theta_deg):
    abs_t = abs(theta_deg)

    # 1. Main lobes and sub-lobe envelopes
    c_peak = math.exp(-((abs_t - 0) / 16.0) ** 2) * 1.00
    c_sub1 = math.exp(-((abs_t - 14) / 5.0) ** 2) * 0.78

    u_peak = math.exp(-((abs_t - 52) / 15.0) ** 2) * 0.88
    u_sub1 = math.exp(-((abs_t - 36) / 4.8) ** 2) * 0.68
    u_sub2 = math.exp(-((abs_t - 66) / 4.8) ** 2) * 0.64

    l_peak = math.exp(-((abs_t - 102) / 13.0) ** 2) * 0.60
    l_sub1 = math.exp(-((abs_t - 86) / 4.5) ** 2) * 0.46
    l_sub2 = math.exp(-((abs_t - 114) / 4.5) ** 2) * 0.42

    r_envelope = max(
        c_peak, c_sub1, u_peak, u_sub1, u_sub2, l_peak, l_sub1, l_sub2
    )

    # 2. Sinus dips between lobes
    s1 = 1.0 - 0.65 * math.exp(-((abs_t - 26.5) / 6.0) ** 2)
    s2 = 1.0 - 0.72 * math.exp(-((abs_t - 76.5) / 6.0) ** 2)
    s_base = 1.0 - 0.94 * math.exp(-((abs_t - 124.0) / 5.5) ** 2)

    r_shape = r_envelope * s1 * s2 * s_base

    # 3. Serrated teeth along edges
    tooth_wave = math.pow(abs(math.sin(abs_t * 0.65)), 0.4) * math.sin(
        abs_t * 1.3
    )
    tooth_sharp = math.sin(abs_t * 0.2) * 0.015 + tooth_wave * 0.038

    mask = min(1.0, max(0.0, (126.0 - abs_t) / 14.0))
    r_total = (r_shape + tooth_sharp * mask) * 2.20

    return max(0.04, r_total)


def build_vein_network():
    veins = []

    # Primary Veins (radiating from central junction)
    primary_configs = [
        (0.0, 2.15, 0.055, 0.012, 1.0),
        (52.0, 1.90, 0.048, 0.010, 0.9),
        (-52.0, 1.90, 0.048, 0.010, 0.9),
        (102.0, 1.30, 0.042, 0.008, 0.75),
        (-102.0, 1.30, 0.042, 0.008, 0.75),
    ]

    for angle_d, length, w_start, w_end, h_scale in primary_configs:
        rad = math.radians(angle_d)
        bx = length * math.sin(rad)
        by = length * math.cos(rad)
        veins.append(
            {
                "ax": 0.0,
                "ay": 0.0,
                "bx": bx,
                "by": by,
                "w_start": w_start,
                "w_end": w_end,
                "h_scale": h_scale,
                "is_primary": True,
            }
        )

    # Secondary Veins - Center Lobe
    c_branches = [
        (0.32, 32.0, 0.55, 0.020, 0.006),
        (0.32, -32.0, 0.55, 0.020, 0.006),
        (0.58, 30.0, 0.48, 0.016, 0.005),
        (0.58, -30.0, 0.48, 0.016, 0.005),
        (0.78, 28.0, 0.35, 0.012, 0.004),
        (0.78, -28.0, 0.35, 0.012, 0.004),
    ]
    for t_p, rel_ang, branch_len, w_s, w_e in c_branches:
        ay = 2.15 * t_p
        ax = 0.0
        abs_rad = math.radians(rel_ang)
        bx = ax + branch_len * math.sin(abs_rad)
        by = ay + branch_len * math.cos(abs_rad)
        veins.append(
            {
                "ax": ax,
                "ay": ay,
                "bx": bx,
                "by": by,
                "w_start": w_s,
                "w_end": w_e,
                "h_scale": 0.5,
                "is_primary": False,
            }
        )

    # Secondary Veins - Upper & Lower Lobes
    for side in [1.0, -1.0]:
        u_ang = 52.0 * side
        u_rad = math.radians(u_ang)
        u_len = 1.90
        u_branches = [
            (0.32, -26.0 * side, 0.45, 0.018, 0.005),
            (0.32, 26.0 * side, 0.40, 0.018, 0.005),
            (0.58, -23.0 * side, 0.38, 0.014, 0.004),
            (0.58, 23.0 * side, 0.35, 0.014, 0.004),
            (0.78, -20.0 * side, 0.28, 0.010, 0.003),
            (0.78, 20.0 * side, 0.25, 0.010, 0.003),
        ]
        for t_p, rel_ang, branch_len, w_s, w_e in u_branches:
            ax = u_len * t_p * math.sin(u_rad)
            ay = u_len * t_p * math.cos(u_rad)
            abs_rad = math.radians(u_ang + rel_ang)
            bx = ax + branch_len * math.sin(abs_rad)
            by = ay + branch_len * math.cos(abs_rad)
            veins.append(
                {
                    "ax": ax,
                    "ay": ay,
                    "bx": bx,
                    "by": by,
                    "w_start": w_s,
                    "w_end": w_e,
                    "h_scale": 0.45,
                    "is_primary": False,
                }
            )

        l_ang = 102.0 * side
        l_rad = math.radians(l_ang)
        l_len = 1.30
        l_branches = [
            (0.38, -24.0 * side, 0.35, 0.015, 0.004),
            (0.38, 24.0 * side, 0.32, 0.015, 0.004),
            (0.68, -20.0 * side, 0.25, 0.010, 0.003),
            (0.68, 20.0 * side, 0.22, 0.010, 0.003),
        ]
        for t_p, rel_ang, branch_len, w_s, w_e in l_branches:
            ax = l_len * t_p * math.sin(l_rad)
            ay = l_len * t_p * math.cos(l_rad)
            abs_rad = math.radians(l_ang + rel_ang)
            bx = ax + branch_len * math.sin(abs_rad)
            by = ay + branch_len * math.cos(abs_rad)
            veins.append(
                {
                    "ax": ax,
                    "ay": ay,
                    "bx": bx,
                    "by": by,
                    "w_start": w_s,
                    "w_end": w_e,
                    "h_scale": 0.4,
                    "is_primary": False,
                }
            )

    return veins


def get_leaf_surface_elevation(x, y, r, theta_deg, R_max, veins):
    u = r / max(R_max, 1e-4)
    abs_t = abs(theta_deg)

    # Smooth organic 3D arching across main lobes
    c_arch = math.exp(-((abs_t - 0) / 24.0) ** 2) * (0.11 * math.sin(u * math.pi * 0.85))
    u_arch = math.exp(-((abs_t - 52) / 20.0) ** 2) * (0.08 * math.sin(u * math.pi * 0.85))
    l_arch = math.exp(-((abs_t - 102) / 18.0) ** 2) * (0.05 * math.sin(u * math.pi * 0.85))

    # Valleys / dips in the sinuses between main lobes
    sinus_dip = -0.045 * (u ** 1.4) * (
        math.exp(-((abs_t - 26.5) / 10.0) ** 2) +
        math.exp(-((abs_t - 76.5) / 10.0) ** 2)
    )

    # Edge curling for natural realism
    edge_curl = 0.018 * (u ** 2.2) * math.sin(math.radians(theta_deg * 3.5))

    z_base = c_arch + u_arch + l_arch + sinus_dip + edge_curl

    # Smooth rounded vein ridges (top convex ridge, bottom rounded rib)
    # Taper vein height near central junction (r < 0.20) to prevent accumulation artifact underneath
    center_fade = min(1.0, (r / 0.20) ** 1.8)

    max_top_ridge = 0.0
    max_bot_ridge = 0.0

    for seg in veins:
        dist, t = point_segment_distance(
            x, y, seg["ax"], seg["ay"], seg["bx"], seg["by"]
        )
        w_cur = (1.0 - t) * seg["w_start"] + t * seg["w_end"]
        if w_cur < 1e-4:
            continue
        d_norm = dist / w_cur

        if d_norm < 2.5:
            v_profile = math.exp(-1.8 * (d_norm ** 2)) * center_fade
            h_eff = seg["h_scale"] * v_profile

            if seg["is_primary"]:
                max_top_ridge = max(max_top_ridge, h_eff * 0.030)
                max_bot_ridge = max(max_bot_ridge, h_eff * 0.048)
            else:
                max_top_ridge = max(max_top_ridge, h_eff * 0.014)
                max_bot_ridge = max(max_bot_ridge, h_eff * 0.022)

    # Blade thickness
    blade_thick = 0.007 + 0.003 * (1.0 - u)

    z_top = z_base + max_top_ridge + blade_thick * 0.5
    z_bot = z_base - max_bot_ridge - blade_thick * 0.5

    return z_top, z_bot


def build_petiole_stem(parent_obj):
    bm = bmesh.new()
    bm.from_mesh(parent_obj.data)

    N_rings = 36
    N_sides = 16

    stem_vert_rings = []

    for k in range(N_rings):
        s = k / (N_rings - 1)
        y = 0.03 - s * 1.58
        z_curve = -0.24 * (s ** 1.3)
        x_curve = -0.03 * math.sin(s * math.pi)

        r_stem = 0.038 + 0.014 * ((1.0 - s) ** 2.0) + 0.010 * (s ** 2.5)

        ring = []
        for p in range(N_sides):
            phi = (p / N_sides) * 2.0 * math.pi
            dx = r_stem * math.cos(phi)
            dz = r_stem * math.sin(phi)

            if dz > 0:
                dz *= 0.80

            v_pos = Vector((x_curve + dx, y, z_curve + dz))
            v = bm.verts.new(v_pos)
            ring.append(v)
        stem_vert_rings.append(ring)

    for k in range(N_rings - 1):
        ring1 = stem_vert_rings[k]
        ring2 = stem_vert_rings[k + 1]
        for p in range(N_sides):
            p_next = (p + 1) % N_sides
            v1 = ring1[p]
            v2 = ring1[p_next]
            v3 = ring2[p_next]
            v4 = ring2[p]
            bm.faces.new((v1, v4, v3, v2))

    # Cap both ends of the stem cleanly
    bm.faces.new(stem_vert_rings[0])
    bm.faces.new(reversed(stem_vert_rings[-1]))

    bm.to_mesh(parent_obj.data)
    bm.free()
    parent_obj.data.update()


def create_maple_leaf():
    clear_scene()

    veins = build_vein_network()

    N_r = 50
    N_theta = 200

    def idx_top(i, j):
        return i * N_theta + j

    total_top_verts = N_r * N_theta

    def idx_bot(i, j):
        return total_top_verts + i * N_theta + j

    top_verts_pos = []
    bot_verts_pos = []

    for i in range(N_r):
        u = i / (N_r - 1)
        r_frac = 0.02 + 0.98 * u
        for j in range(N_theta):
            t_frac = j / (N_theta - 1)
            theta_deg = -126.0 + t_frac * 252.0

            R_max = get_leaf_profile(theta_deg)
            r = r_frac * R_max
            rad = math.radians(theta_deg)

            x = r * math.sin(rad)
            y = r * math.cos(rad)

            z_top, z_bot = get_leaf_surface_elevation(
                x, y, r, theta_deg, R_max, veins
            )

            top_verts_pos.append((x, y, z_top))
            bot_verts_pos.append((x, y, z_bot))

    verts = top_verts_pos + bot_verts_pos
    faces = []

    # Top surface quads
    for i in range(N_r - 1):
        for j in range(N_theta - 1):
            faces.append(
                (
                    idx_top(i, j),
                    idx_top(i + 1, j),
                    idx_top(i + 1, j + 1),
                    idx_top(i, j + 1),
                )
            )

    # Bottom surface quads
    for i in range(N_r - 1):
        for j in range(N_theta - 1):
            faces.append(
                (
                    idx_bot(i, j),
                    idx_bot(i, j + 1),
                    idx_bot(i + 1, j + 1),
                    idx_bot(i + 1, j),
                )
            )

    # Perimeter edge rim faces
    i_outer = N_r - 1
    for j in range(N_theta - 1):
        faces.append(
            (
                idx_top(i_outer, j),
                idx_top(i_outer, j + 1),
                idx_bot(i_outer, j + 1),
                idx_bot(i_outer, j),
            )
        )

    # Base side rim faces
    for i in range(N_r - 1):
        faces.append(
            (
                idx_top(i, 0),
                idx_bot(i, 0),
                idx_bot(i + 1, 0),
                idx_top(i + 1, 0),
            )
        )
        j_last = N_theta - 1
        faces.append(
            (
                idx_top(i, j_last),
                idx_top(i + 1, j_last),
                idx_bot(i + 1, j_last),
                idx_bot(i, j_last),
            )
        )

    # Base cap rim faces
    for j in range(N_theta - 1):
        faces.append(
            (
                idx_top(0, j),
                idx_bot(0, j),
                idx_bot(0, j + 1),
                idx_top(0, j + 1),
            )
        )

    mesh_blade = bpy.data.meshes.new("MapleLeafMesh")
    mesh_blade.from_pydata(verts, [], faces)
    mesh_blade.update()

    obj_blade = bpy.data.objects.new("MapleLeaf", mesh_blade)
    bpy.context.collection.objects.link(obj_blade)

    build_petiole_stem(obj_blade)

    for poly in mesh_blade.polygons:
        poly.use_smooth = True

    subsurf = obj_blade.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Three-quarter perspective angle presentation
    obj_blade.rotation_euler = (
        math.radians(22),
        math.radians(-12),
        math.radians(35),
    )

    bpy.context.view_layer.objects.active = obj_blade
    obj_blade.select_set(True)


create_maple_leaf()
