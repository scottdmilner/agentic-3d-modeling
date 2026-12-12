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

    # Classic 5-lobed maple leaf shape with wide webbing and U-shaped sinuses
    # 1. Central Lobe ( peak at 0 deg, sub-points at +/- 14 deg )
    c_main = math.exp(-((abs_t - 0) / 18.0) ** 2) * 1.00
    c_sub = math.exp(-((abs_t - 14) / 6.0) ** 2) * 0.82

    # 2. Upper Lateral Lobes ( peak at 52 deg, sub-points at 38 deg and 66 deg )
    u_main = math.exp(-((abs_t - 52) / 16.0) ** 2) * 0.85
    u_sub1 = math.exp(-((abs_t - 38) / 6.0) ** 2) * 0.70
    u_sub2 = math.exp(-((abs_t - 66) / 6.0) ** 2) * 0.65

    # 3. Lower Basal Lobes ( peak at 98 deg, sub-points at 86 deg and 110 deg )
    l_main = math.exp(-((abs_t - 98) / 14.0) ** 2) * 0.58
    l_sub1 = math.exp(-((abs_t - 86) / 5.0) ** 2) * 0.48
    l_sub2 = math.exp(-((abs_t - 110) / 5.0) ** 2) * 0.42

    r_envelope = max(
        c_main, c_sub, u_main, u_sub1, u_sub2, l_main, l_sub1, l_sub2
    )

    # Broad U-shaped sinuses between primary lobes
    s1 = 1.0 - 0.48 * math.exp(-((abs_t - 27.0) / 7.5) ** 2)
    s2 = 1.0 - 0.52 * math.exp(-((abs_t - 77.0) / 7.5) ** 2)
    s_base = 1.0 - 0.85 * math.exp(-((abs_t - 122.0) / 6.5) ** 2)

    r_shape = r_envelope * s1 * s2 * s_base

    # Serrated edge teeth
    tooth = math.sin(abs_t * 0.75) * 0.035 + math.sin(abs_t * 1.8) * 0.02
    tooth_mask = max(0.0, min(1.0, (125.0 - abs_t) / 15.0))

    r_total = (r_shape + tooth * tooth_mask) * 2.2

    return max(0.08, r_total)


def build_vein_network():
    veins = []

    # 5 Primary Radiating Veins
    primary_configs = [
        (0.0, 2.10, 0.060, 0.014, 1.0),
        (52.0, 1.80, 0.050, 0.012, 0.88),
        (-52.0, 1.80, 0.050, 0.012, 0.88),
        (98.0, 1.25, 0.042, 0.010, 0.72),
        (-98.0, 1.25, 0.042, 0.010, 0.72),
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

    # Secondary Branching Veins - Central Lobe
    c_branches = [
        (0.28, 34.0, 0.55, 0.022, 0.006),
        (0.28, -34.0, 0.55, 0.022, 0.006),
        (0.52, 32.0, 0.48, 0.018, 0.005),
        (0.52, -32.0, 0.48, 0.018, 0.005),
        (0.72, 28.0, 0.38, 0.014, 0.004),
        (0.72, -28.0, 0.38, 0.014, 0.004),
    ]
    for t_p, rel_ang, branch_len, w_s, w_e in c_branches:
        ay = 2.10 * t_p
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
                "h_scale": 0.55,
                "is_primary": False,
            }
        )

    # Secondary Branching Veins - Upper & Lower Lobes
    for side in [1.0, -1.0]:
        u_ang = 52.0 * side
        u_rad = math.radians(u_ang)
        u_len = 1.80
        u_branches = [
            (0.30, -28.0 * side, 0.45, 0.018, 0.005),
            (0.30, 28.0 * side, 0.42, 0.018, 0.005),
            (0.55, -25.0 * side, 0.38, 0.014, 0.004),
            (0.55, 25.0 * side, 0.35, 0.014, 0.004),
            (0.75, -22.0 * side, 0.28, 0.010, 0.003),
            (0.75, 22.0 * side, 0.25, 0.010, 0.003),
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
                    "h_scale": 0.48,
                    "is_primary": False,
                }
            )

        l_ang = 98.0 * side
        l_rad = math.radians(l_ang)
        l_len = 1.25
        l_branches = [
            (0.35, -24.0 * side, 0.35, 0.015, 0.004),
            (0.35, 24.0 * side, 0.32, 0.015, 0.004),
            (0.65, -20.0 * side, 0.25, 0.010, 0.003),
            (0.65, 20.0 * side, 0.22, 0.010, 0.003),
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
                    "h_scale": 0.42,
                    "is_primary": False,
                }
            )

    return veins


def get_leaf_surface_elevation(x, y, r, theta_deg, R_max, veins):
    u = r / max(1e-4, R_max)
    abs_t = abs(theta_deg)

    # 3D surface curvature: dish/cupping and undulating lobe edges
    z_center_dip = -0.02 * math.exp(-((r / 0.4) ** 2))
    z_cup = 0.04 * (u**1.5) * math.sin(math.radians(abs_t * 1.8))
    z_wave = 0.025 * (u**2) * math.cos(math.radians(theta_deg * 2.5))
    z_base = z_center_dip + z_cup + z_wave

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

        if d_norm < 3.0:
            v_profile = math.exp(-(d_norm**2))
            h_eff = seg["h_scale"] * (1.0 - 0.35 * t) * v_profile

            if seg["is_primary"]:
                # Raised distinct primary ridges on top surface and prominent tubular underside
                z_top_vein += h_eff * 0.038
                z_bot_vein -= h_eff * 0.065
            else:
                # Secondary veins
                z_top_vein += h_eff * 0.020
                z_bot_vein -= h_eff * 0.035

            max_v_factor = max(max_v_factor, v_profile * seg["h_scale"])

    # Pillow displacement between veins
    lamina_pillow = 0.022 * (u**1.2) * (1.0 - min(1.0, max_v_factor * 1.2))

    z_top = z_base + z_top_vein + lamina_pillow + 0.005
    z_bot = z_base + z_bot_vein - 0.010

    return z_top, z_bot


def build_petiole_stem(parent_obj):
    bm = bmesh.new()
    bm.from_mesh(parent_obj.data)

    N_rings = 36
    N_sides = 16

    stem_vert_rings = []

    for k in range(N_rings):
        s = k / (N_rings - 1)
        # Stem extends backwards from origin (y=0) to y=-1.75
        y = -s * 1.75

        # Smooth downward curve for realistic petiole drop
        z_center = -0.018 - 0.25 * (s**1.3)
        x_center = -0.04 * math.sin(s * math.pi * 0.8)

        # Flared junction at leaf base tapering down the stem
        r_stem = 0.055 * math.exp(-s * 2.2) + 0.032 + 0.010 * (s**3)

        ring = []
        for p in range(N_sides):
            phi = (p / N_sides) * 2.0 * math.pi
            dx = r_stem * math.cos(phi)
            dz = r_stem * math.sin(phi)

            # Flatten upper half near base (s < 0.25) so stem attaches to underside without piercing top surface
            if s < 0.25 and dz > 0:
                dz *= 0.15 + s * 3.4

            v_pos = Vector((x_center + dx, y, z_center + dz))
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

    # Cap bottom end of stem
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
        r_frac = 0.015 + 0.985 * u
        for j in range(N_theta):
            t_frac = j / (N_theta - 1)
            theta_deg = -125.0 + t_frac * 250.0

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

    # Add petiole stem seamlessly at the base
    build_petiole_stem(obj_blade)

    # Set smooth shading
    for poly in mesh_blade.polygons:
        poly.use_smooth = True

    # Subdivision modifier for organic curvature
    subsurf = obj_blade.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Three-quarter perspective view rotation
    obj_blade.rotation_euler = (
        math.radians(25),
        math.radians(-15),
        math.radians(30),
    )

    bpy.context.view_layer.objects.active = obj_blade
    obj_blade.select_set(True)


create_maple_leaf()
