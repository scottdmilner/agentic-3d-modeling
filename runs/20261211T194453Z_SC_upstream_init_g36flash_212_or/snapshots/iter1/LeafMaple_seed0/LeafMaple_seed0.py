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


def get_maple_radius(theta_deg):
    abs_t = abs(theta_deg)

    # 1. Main Palmate Lobes (Center, Upper Left/Right, Lower Left/Right)
    c_peak = math.exp(-((abs_t - 0.0) / 14.0) ** 2) * 1.00
    c_sub = math.exp(-((abs_t - 15.0) / 5.5) ** 2) * 0.82

    u_peak = math.exp(-((abs_t - 50.0) / 14.0) ** 2) * 0.88
    u_sub1 = math.exp(-((abs_t - 35.0) / 5.0) ** 2) * 0.72
    u_sub2 = math.exp(-((abs_t - 65.0) / 5.0) ** 2) * 0.68

    l_peak = math.exp(-((abs_t - 98.0) / 12.0) ** 2) * 0.58
    l_sub1 = math.exp(-((abs_t - 84.0) / 4.5) ** 2) * 0.48
    l_sub2 = math.exp(-((abs_t - 112.0) / 4.5) ** 2) * 0.42

    r_envelope = max(
        c_peak, c_sub, u_peak, u_sub1, u_sub2, l_peak, l_sub1, l_sub2
    )

    # 2. Sinus indentations (controlled so the body remains a unified blade)
    s1 = 1.0 - 0.45 * math.exp(-((abs_t - 25.5) / 5.0) ** 2)
    s2 = 1.0 - 0.52 * math.exp(-((abs_t - 74.5) / 5.5) ** 2)

    # Base tapering into petiole
    if abs_t > 120.0:
        s_base = max(0.05, 1.0 - ((abs_t - 120.0) / 22.0) ** 1.5)
    else:
        s_base = 1.0

    r_shape = r_envelope * s1 * s2 * s_base

    # 3. Serrated teeth along edges
    tooth = 0.025 * math.sin(abs_t * 0.7) * math.sin(abs_t * 1.8)
    mask = min(1.0, max(0.0, (125.0 - abs_t) / 15.0))

    r_final = (r_shape + tooth * mask) * 2.10
    return max(0.06, r_final)


def build_vein_network():
    veins = []

    # 5 Main Primary Veins radiating from origin
    primary_configs = [
        (0.0, 2.05, 0.065, 0.012, 1.0),
        (50.0, 1.80, 0.055, 0.010, 0.9),
        (-50.0, 1.80, 0.055, 0.010, 0.9),
        (98.0, 1.20, 0.045, 0.008, 0.75),
        (-98.0, 1.20, 0.045, 0.008, 0.75),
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

    # Secondary Veins
    # Central lobe branches
    for side in [1.0, -1.0]:
        for t_p, rel_ang, branch_len in [
            (0.28, 30.0 * side, 0.55),
            (0.52, 28.0 * side, 0.48),
            (0.72, 25.0 * side, 0.35),
        ]:
            ay = 2.05 * t_p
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
                    "w_start": 0.022,
                    "w_end": 0.005,
                    "h_scale": 0.55,
                    "is_primary": False,
                }
            )

    # Upper and Lower side lobe branches
    for side in [1.0, -1.0]:
        # Upper lobes
        u_rad = math.radians(50.0 * side)
        for t_p, rel_ang, branch_len in [
            (0.30, -25.0 * side, 0.45),
            (0.30, 25.0 * side, 0.42),
            (0.58, -22.0 * side, 0.38),
            (0.58, 22.0 * side, 0.35),
        ]:
            ax = 1.80 * t_p * math.sin(u_rad)
            ay = 1.80 * t_p * math.cos(u_rad)
            abs_rad = math.radians(50.0 * side + rel_ang)
            bx = ax + branch_len * math.sin(abs_rad)
            by = ay + branch_len * math.cos(abs_rad)
            veins.append(
                {
                    "ax": ax,
                    "ay": ay,
                    "bx": bx,
                    "by": by,
                    "w_start": 0.018,
                    "w_end": 0.004,
                    "h_scale": 0.45,
                    "is_primary": False,
                }
            )

        # Lower lobes
        l_rad = math.radians(98.0 * side)
        for t_p, rel_ang, branch_len in [
            (0.35, -22.0 * side, 0.35),
            (0.35, 22.0 * side, 0.32),
            (0.65, -18.0 * side, 0.25),
        ]:
            ax = 1.20 * t_p * math.sin(l_rad)
            ay = 1.20 * t_p * math.cos(l_rad)
            abs_rad = math.radians(98.0 * side + rel_ang)
            bx = ax + branch_len * math.sin(abs_rad)
            by = ay + branch_len * math.cos(abs_rad)
            veins.append(
                {
                    "ax": ax,
                    "ay": ay,
                    "bx": bx,
                    "by": by,
                    "w_start": 0.015,
                    "w_end": 0.004,
                    "h_scale": 0.40,
                    "is_primary": False,
                }
            )

    return veins


def get_surface_elevation(x, y, r, theta_deg, R_max, veins):
    u = r / R_max
    abs_t = abs(theta_deg)

    # Natural overall 3D curving of a maple leaf
    z_center_dip = -0.04 * math.exp(-((r / 0.4) ** 2))
    z_cup = 0.08 * (u**1.5) * math.sin(math.radians(abs_t * 1.8))
    z_tips = (
        0.06
        * (u**2.0)
        * (
            math.exp(-((abs_t - 0) / 20) ** 2)
            + math.exp(-((abs_t - 50) / 20) ** 2)
            + math.exp(-((abs_t - 98) / 20) ** 2)
        )
    )
    z_base = z_center_dip + z_cup + z_tips

    z_top_vein = 0.0
    z_bot_vein = 0.0
    max_v_factor = 0.0

    for seg in veins:
        dist, t = point_segment_distance(
            x, y, seg["ax"], seg["ay"], seg["bx"], seg["by"]
        )
        w_cur = (1.0 - t) * seg["w_start"] + t * seg["w_end"]
        if w_cur < 1e-4:
            continue
        d_norm = dist / w_cur

        if d_norm < 2.8:
            v_profile = math.exp(-(d_norm**2))
            h_eff = seg["h_scale"] * v_profile

            # Vein ridges prominent on underside, sharp channels on top side
            z_bot_vein -= h_eff * 0.045
            groove = (
                0.010 * math.exp(-((d_norm / 0.6) ** 2))
                if seg["is_primary"]
                else 0.0
            )
            z_top_vein += h_eff * 0.022 - groove

            max_v_factor = max(max_v_factor, v_profile * seg["h_scale"])

    # Lamina "pillow" puffiness between veins
    lamina_pillow = 0.018 * (u**1.2) * (1.0 - min(1.0, max_v_factor * 1.3))

    z_top = z_base + z_top_vein + lamina_pillow
    z_bot = z_base + z_bot_vein - 0.012

    return z_top, z_bot


def build_petiole_stem(parent_obj):
    bm = bmesh.new()
    bm.from_mesh(parent_obj.data)

    N_rings = 36
    N_sides = 16

    stem_rings = []
    stem_length = 1.60

    for k in range(N_rings):
        s = k / (N_rings - 1)
        y = -s * stem_length
        # Elegant s-curve bend for realistic long petiole
        z_curve = -0.18 * (s**1.4) - 0.02
        x_curve = -0.03 * math.sin(s * math.pi)

        # Flared base and flared leaf attachment
        r_stem = 0.045 + 0.025 * ((1.0 - s) ** 3.0) + 0.015 * (s**2.5)

        ring = []
        for p in range(N_sides):
            phi = (p / N_sides) * 2.0 * math.pi
            dx = r_stem * math.cos(phi)
            dz = r_stem * math.sin(phi)

            # Slightly flattened top groove along petiole stem
            if dz > 0:
                dz *= 0.75 - 0.10 * math.cos(2 * phi)

            v_pos = Vector(
                (
                    x_curve + dx,
                    y + r_stem * 0.20 * (1.0 - s),
                    z_curve + dz - 0.01,
                )
            )
            v = bm.verts.new(v_pos)
            ring.append(v)
        stem_rings.append(ring)

    for k in range(N_rings - 1):
        ring1 = stem_rings[k]
        ring2 = stem_rings[k + 1]
        for p in range(N_sides):
            p_next = (p + 1) % N_sides
            v1 = ring1[p]
            v2 = ring1[p_next]
            v3 = ring2[p_next]
            v4 = ring2[p]
            bm.faces.new((v1, v4, v3, v2))

    # Cap end of petiole
    end_ring = stem_rings[-1]
    bm.faces.new(reversed(end_ring))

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
        r_frac = 0.015 + 0.985 * u
        for j in range(N_theta):
            t_frac = j / (N_theta - 1)
            theta_deg = -128.0 + t_frac * 256.0

            R_max = get_maple_radius(theta_deg)
            r = r_frac * R_max
            rad = math.radians(theta_deg)

            x = r * math.sin(rad)
            y = r * math.cos(rad)

            z_top, z_bot = get_surface_elevation(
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

    # Slight organic angle tilt for natural 3/4 perspective
    obj_blade.rotation_euler = (
        math.radians(18),
        math.radians(-5),
        math.radians(10),
    )

    bpy.context.view_layer.objects.active = obj_blade
    obj_blade.select_set(True)


create_maple_leaf()