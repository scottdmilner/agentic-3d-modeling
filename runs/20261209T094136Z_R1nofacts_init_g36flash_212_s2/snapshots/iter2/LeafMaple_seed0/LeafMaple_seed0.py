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
    """Returns radius R(theta) for classic 5-lobed broad maple leaf profile."""
    abs_t = min(139.9, abs(theta_deg))

    # Key control points (angle in degrees, radius in units) defining the palmate maple contour
    pts = [
        (0.0, 2.25),  # Main central lobe tip
        (6.0, 1.95),  # Central lobe notch
        (12.0, 2.08),  # Central lobe side tooth
        (22.0, 1.65),  # Central lobe shoulder
        (32.0, 1.25),  # Sinus 1 (Valley between central & upper lobe)
        (42.0, 1.65),  # Upper lobe inner tooth
        (48.0, 1.55),  # Upper lobe notch
        (56.0, 1.98),  # Upper lobe main tip
        (64.0, 1.52),  # Upper lobe notch
        (72.0, 1.65),  # Upper lobe outer tooth
        (84.0, 0.92),  # Sinus 2 (Valley between upper & lower lobe)
        (94.0, 1.18),  # Lower lobe inner tooth
        (104.0, 1.38),  # Lower lobe main tip
        (114.0, 1.08),  # Lower lobe outer tooth
        (124.0, 0.72),  # Basal lobe shoulder
        (134.0, 0.32),  # Basal notch entering leaf stem
        (140.0, 0.08),  # Leaf base attachment
    ]

    idx = 0
    for k in range(len(pts) - 1):
        if pts[k][0] <= abs_t <= pts[k + 1][0]:
            idx = k
            break
    else:
        idx = len(pts) - 2

    t0, r0 = pts[idx]
    t1, r1 = pts[idx + 1]
    t_frac = (abs_t - t0) / (t1 - t0) if t1 > t0 else 0.0

    # Catmull-Rom spline interpolation
    r_prev = pts[1][1] if idx == 0 else pts[idx - 1][1]
    r_next = pts[idx + 2][1] if idx + 2 < len(pts) else pts[-1][1]

    r_interp = 0.5 * (
        (2.0 * r0)
        + (-r_prev + r1) * t_frac
        + (2.0 * r_prev - 5.0 * r0 + 4.0 * r1 - r_next) * (t_frac**2)
        + (-r_prev + 3.0 * r0 - 3.0 * r1 + r_next) * (t_frac**3)
    )

    # Fine sharp edge serrations
    teeth = 0.018 * math.sin(abs_t * 2.5) * math.sin(abs_t * 0.8)
    mask = min(1.0, max(0.0, (130.0 - abs_t) / 20.0)) * min(
        1.0, abs_t / 10.0
    )

    r_final = r_interp + teeth * mask
    return max(0.05, r_final)


def build_vein_network():
    veins = []

    # Primary veins aligned with major lobe tips
    primary_configs = [
        (0.0, 2.25, 0.075, 0.016, 1.0),
        (56.0, 1.98, 0.060, 0.014, 0.85),
        (-56.0, 1.98, 0.060, 0.014, 0.85),
        (104.0, 1.38, 0.048, 0.012, 0.70),
        (-104.0, 1.38, 0.048, 0.012, 0.70),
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

    # Secondary veins branching into sub-lobes and teeth
    c_branches = [
        (0.35, 24.0, 0.50, 0.022, 0.007),
        (0.35, -24.0, 0.50, 0.022, 0.007),
        (0.62, 20.0, 0.42, 0.018, 0.006),
        (0.62, -20.0, 0.42, 0.018, 0.006),
        (0.80, 16.0, 0.32, 0.014, 0.005),
        (0.80, -16.0, 0.32, 0.014, 0.005),
    ]
    for t_p, rel_ang, branch_len, w_s, w_e in c_branches:
        ay = 2.25 * t_p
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
        u_ang = 56.0 * side
        u_rad = math.radians(u_ang)
        u_len = 1.98
        u_branches = [
            (0.35, -16.0 * side, 0.45, 0.020, 0.006),
            (0.35, 16.0 * side, 0.42, 0.020, 0.006),
            (0.62, -14.0 * side, 0.36, 0.015, 0.005),
            (0.62, 16.0 * side, 0.35, 0.015, 0.005),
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

        l_ang = 104.0 * side
        l_rad = math.radians(l_ang)
        l_len = 1.38
        l_branches = [
            (0.40, -14.0 * side, 0.35, 0.016, 0.005),
            (0.40, 14.0 * side, 0.32, 0.016, 0.005),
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

    z_center_dip = -0.015 * math.exp(-((r / 0.3) ** 2))
    z_cup = 0.035 * (u**1.5) * math.sin(math.radians(abs_t * 1.8))
    z_wave = 0.025 * (u**2.0) * math.cos(math.radians(theta_deg * 0.5))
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

        if d_norm < 3.2:
            v_profile = math.exp(-(d_norm**2))
            h_eff = seg["h_scale"] * v_profile

            if seg["is_primary"]:
                z_top_vein += h_eff * 0.040
                z_bot_vein -= h_eff * 0.052
            else:
                z_top_vein += h_eff * 0.020
                z_bot_vein -= h_eff * 0.026

            max_v_factor = max(max_v_factor, v_profile * seg["h_scale"])

    lamina_pillow = 0.014 * (u**1.2) * (1.0 - min(1.0, max_v_factor * 1.4))
    thickness = 0.008 * (1.0 - 0.5 * u)

    z_top = z_base + z_top_vein + lamina_pillow + thickness
    z_bot = z_base + z_bot_vein - thickness

    return z_top, z_bot


def create_maple_leaf_model():
    clear_scene()

    bm = bmesh.new()
    veins = build_vein_network()

    N_r = 44
    N_theta = 120

    top_grid = []
    bot_grid = []

    # 1. Build leaf blade surface grid
    for i in range(N_r):
        u = i / (N_r - 1)
        r_frac = 0.04 + 0.96 * u

        top_row = []
        bot_row = []
        for j in range(N_theta):
            t_frac = j / (N_theta - 1)
            theta_deg = -136.0 + t_frac * 272.0

            R_max = get_leaf_profile(theta_deg)
            r = r_frac * R_max
            rad = math.radians(theta_deg)

            x = r * math.sin(rad)
            y = r * math.cos(rad)

            z_top, z_bot = get_leaf_surface_elevation(
                x, y, r, theta_deg, R_max, veins
            )

            v_top = bm.verts.new(Vector((x, y, z_top)))
            v_bot = bm.verts.new(Vector((x, y, z_bot)))

            top_row.append(v_top)
            bot_row.append(v_bot)

        top_grid.append(top_row)
        bot_grid.append(bot_row)

    # Top & Bottom faces
    for i in range(N_r - 1):
        for j in range(N_theta - 1):
            bm.faces.new(
                (
                    top_grid[i][j],
                    top_grid[i + 1][j],
                    top_grid[i + 1][j + 1],
                    top_grid[i][j + 1],
                )
            )
            bm.faces.new(
                (
                    bot_grid[i][j],
                    bot_grid[i][j + 1],
                    bot_grid[i + 1][j + 1],
                    bot_grid[i + 1][j],
                )
            )

    # Outer perimeter rim faces
    i_outer = N_r - 1
    for j in range(N_theta - 1):
        bm.faces.new(
            (
                top_grid[i_outer][j],
                top_grid[i_outer][j + 1],
                bot_grid[i_outer][j + 1],
                bot_grid[i_outer][j],
            )
        )

    # Basal notch side rim faces
    for i in range(N_r - 1):
        bm.faces.new(
            (
                top_grid[i][0],
                bot_grid[i][0],
                bot_grid[i + 1][0],
                top_grid[i + 1][0],
            )
        )
        j_last = N_theta - 1
        bm.faces.new(
            (
                top_grid[i][j_last],
                top_grid[i + 1][j_last],
                bot_grid[i + 1][j_last],
                bot_grid[i][j_last],
            )
        )

    # Collect leaf inner boundary loop (around i=0)
    leaf_inner_edges = []
    # Top inner edges
    for j in range(N_theta - 1):
        e = bm.edges.get((top_grid[0][j], top_grid[0][j + 1]))
        if not e:
            e = bm.edges.new((top_grid[0][j], top_grid[0][j + 1]))
        leaf_inner_edges.append(e)

    # Side transition edge at j = N_theta - 1
    e_side_right = bm.edges.get(
        (top_grid[0][N_theta - 1], bot_grid[0][N_theta - 1])
    )
    if not e_side_right:
        e_side_right = bm.edges.new(
            (top_grid[0][N_theta - 1], bot_grid[0][N_theta - 1])
        )
    leaf_inner_edges.append(e_side_right)

    # Bottom inner edges (reversed)
    for j in range(N_theta - 1, 0, -1):
        e = bm.edges.get((bot_grid[0][j], bot_grid[0][j - 1]))
        if not e:
            e = bm.edges.new((bot_grid[0][j], bot_grid[0][j - 1]))
        leaf_inner_edges.append(e)

    # Side transition edge at j = 0
    e_side_left = bm.edges.get((bot_grid[0][0], top_grid[0][0]))
    if not e_side_left:
        e_side_left = bm.edges.new((bot_grid[0][0], top_grid[0][0]))
    leaf_inner_edges.append(e_side_left)

    # 2. Build Petiole Stem cleanly connected to leaf blade node
    N_rings = 32
    N_sides = 24
    stem_vert_rings = []

    for k in range(N_rings):
        s = k / (N_rings - 1)
        y = -0.01 - s * 1.55
        z_curve = -0.018 - 0.22 * (s**1.2)
        x_curve = -0.035 * math.sin(s * math.pi)

        # Smooth flaring into leaf blade base at s=0
        r_stem = 0.052 * math.exp(-s * 4.5) + 0.030 + 0.008 * (s**2.5)

        ring = []
        for p in range(N_sides):
            phi = (p / N_sides) * 2.0 * math.pi
            dx = r_stem * math.cos(phi)
            dz = r_stem * math.sin(phi)

            # Flatten/groove top side (+Z) of petiole
            if dz > 0:
                dz *= 0.72 + 0.15 * s

            v_pos = Vector((x_curve + dx, y, z_curve + dz))
            v = bm.verts.new(v_pos)
            ring.append(v)
        stem_vert_rings.append(ring)

    # Stem side faces
    for k in range(N_rings - 1):
        ring1 = stem_vert_rings[k]
        ring2 = stem_vert_rings[k + 1]
        for p in range(N_sides):
            p_next = (p + 1) % N_sides
            bm.faces.new(
                (ring1[p], ring1[p_next], ring2[p_next], ring2[p])
            )

    # Cap stem end
    end_ring = stem_vert_rings[-1]
    bm.faces.new(reversed(end_ring))

    # Collect stem head loop edges (k=0)
    head_ring = stem_vert_rings[0]
    stem_head_edges = []
    for p in range(N_sides):
        p_next = (p + 1) % N_sides
        e = bm.edges.get((head_ring[p], head_ring[p_next]))
        if not e:
            e = bm.edges.new((head_ring[p], head_ring[p_next]))
        stem_head_edges.append(e)

    # Seamlessly bridge leaf blade central base hole directly into petiole stem head
    bmesh.ops.bridge_loops(
        bm, edges=leaf_inner_edges + stem_head_edges
    )

    # 3. Finalize mesh topology & normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("MapleLeafMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MapleLeaf", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Presentation: Three-quarter perspective view
    obj.rotation_euler = (
        math.radians(25),
        math.radians(-15),
        math.radians(30),
    )

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


create_maple_leaf_model()
