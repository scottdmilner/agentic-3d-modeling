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

    # Broad palmate envelope with 5 primary lobe regions (Center, Upper L/R, Lower L/R)
    c_lobe = math.exp(-((abs_t - 0.0) / 22.0) ** 2) * 1.00
    u_lobe = math.exp(-((abs_t - 50.0) / 20.0) ** 2) * 0.88
    l_lobe = math.exp(-((abs_t - 100.0) / 18.0) ** 2) * 0.62

    # Prominent sub-lobes/teeth on each major lobe
    c_sub = 0.15 * math.exp(-((abs_t - 15.0) / 6.0) ** 2) + 0.15 * math.exp(-((abs_t - 30.0) / 6.0) ** 2)
    u_sub1 = 0.12 * math.exp(-((abs_t - 38.0) / 6.0) ** 2) + 0.12 * math.exp(-((abs_t - 65.0) / 6.0) ** 2)
    l_sub1 = 0.10 * math.exp(-((abs_t - 86.0) / 5.0) ** 2) + 0.10 * math.exp(-((abs_t - 114.0) / 5.0) ** 2)

    r_envelope = max(c_lobe + c_sub, u_lobe + u_sub1, l_lobe + l_sub1)

    # Moderate sinus dips (filled webbing between lobes for classic maple shape)
    s1 = 1.0 - 0.35 * math.exp(-((abs_t - 27.0) / 8.0) ** 2)
    s2 = 1.0 - 0.40 * math.exp(-((abs_t - 76.0) / 8.0) ** 2)
    s_base = 1.0 - 0.88 * math.exp(-((abs_t - 122.0) / 8.0) ** 2)

    r_shape = r_envelope * s1 * s2 * s_base

    # Sharp serrated teeth along blade margin
    tooth_wave = math.pow(abs(math.sin(abs_t * 0.7)), 0.5) * math.sin(abs_t * 1.4)
    tooth_sharp = 0.03 * tooth_wave

    mask = min(1.0, max(0.0, (124.0 - abs_t) / 12.0))
    r_total = (r_shape + tooth_sharp * mask) * 2.20

    return max(0.05, r_total)


def build_vein_network():
    veins = []

    # Primary Veins radiating to major lobes
    primary_configs = [
        (0.0, 2.15, 0.070, 0.016, 1.0),
        (50.0, 1.85, 0.058, 0.014, 0.85),
        (-50.0, 1.85, 0.058, 0.014, 0.85),
        (100.0, 1.30, 0.048, 0.012, 0.70),
        (-100.0, 1.30, 0.048, 0.012, 0.70),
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

    # Secondary Veins branching off primary veins into sub-lobes
    c_branches = [
        (0.30, 32.0, 0.55, 0.024, 0.007),
        (0.30, -32.0, 0.55, 0.024, 0.007),
        (0.58, 28.0, 0.48, 0.018, 0.006),
        (0.58, -28.0, 0.48, 0.018, 0.006),
        (0.78, 26.0, 0.35, 0.014, 0.005),
        (0.78, -26.0, 0.35, 0.014, 0.005),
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

    for side in [1.0, -1.0]:
        u_ang = 50.0 * side
        u_rad = math.radians(u_ang)
        u_len = 1.85
        u_branches = [
            (0.32, -26.0 * side, 0.45, 0.020, 0.006),
            (0.32, 26.0 * side, 0.40, 0.020, 0.006),
            (0.60, -23.0 * side, 0.38, 0.015, 0.005),
            (0.60, 23.0 * side, 0.35, 0.015, 0.005),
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

        l_ang = 100.0 * side
        l_rad = math.radians(l_ang)
        l_len = 1.30
        l_branches = [
            (0.38, -24.0 * side, 0.35, 0.016, 0.005),
            (0.38, 24.0 * side, 0.32, 0.016, 0.005),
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
    u = r / R_max
    abs_t = abs(theta_deg)

    # Smooth undulating base surface across blade
    z_center_dip = -0.02 * math.exp(-((r / 0.5) ** 2))
    z_cup = 0.04 * (u**1.5) * math.sin(math.radians(abs_t * 2.0))
    z_wave = 0.025 * (u**2) * math.sin(math.radians(theta_deg * 0.15))
    z_base = z_center_dip + z_cup + z_wave

    z_top_vein = 0.0
    z_bot_vein = 0.0
    max_v_factor = 0.0

    # Raised 3D vein ridges on both top (+Z) and bottom (-Z) surfaces
    for seg in veins:
        dist, t = point_segment_distance(
            x, y, seg["ax"], seg["ay"], seg["bx"], seg["by"]
        )
        w_cur = (1.0 - t) * seg["w_start"] + t * seg["w_end"]
        if w_cur < 1e-4:
            continue
        d_norm = dist / w_cur

        if d_norm < 3.0:
            v_profile = math.exp(-(d_norm**2))
            h_eff = seg["h_scale"] * v_profile

            if seg["is_primary"]:
                z_top_vein += h_eff * 0.038
                z_bot_vein -= h_eff * 0.048
            else:
                z_top_vein += h_eff * 0.018
                z_bot_vein -= h_eff * 0.024

            max_v_factor = max(max_v_factor, v_profile * seg["h_scale"])

    # Mild inter-vein pillowing on lamina
    lamina_pillow = 0.012 * (u**1.2) * (1.0 - min(1.0, max_v_factor * 1.5))

    z_top = z_base + z_top_vein + lamina_pillow
    z_bot = z_base + z_bot_vein - 0.008

    return z_top, z_bot


def build_petiole_stem(parent_obj):
    bm = bmesh.new()
    bm.from_mesh(parent_obj.data)

    N_rings = 36
    N_sides = 18

    stem_vert_rings = []

    for k in range(N_rings):
        s = k / (N_rings - 1)
        # Petiole curves backward along -Y and slightly down along -Z
        y = -0.04 - s * 1.60
        z_curve = -0.01 - 0.20 * (s**1.3)
        x_curve = -0.03 * math.sin(s * math.pi)

        # Smooth tapering: flares seamlessly at junction (s=0) into vein base
        r_stem = 0.034 + 0.030 * math.exp(-s * 5.0) + 0.008 * (s**3)

        ring = []
        for p in range(N_sides):
            phi = (p / N_sides) * 2.0 * math.pi
            dx = r_stem * math.cos(phi)
            dz = r_stem * math.sin(phi)

            if dz > 0:
                dz *= 0.75 + 0.15 * s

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

    end_ring = stem_vert_rings[-1]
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
        r_frac = 0.02 + 0.98 * u
        for j in range(N_theta):
            t_frac = j / (N_theta - 1)
            theta_deg = -124.0 + t_frac * 248.0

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
        math.radians(25),
        math.radians(-15),
        math.radians(30),
    )

    bpy.context.view_layer.objects.active = obj_blade
    obj_blade.select_set(True)


create_maple_leaf()
