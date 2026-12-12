import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix


def safe_pow(val, p):
    return math.pow(max(0.0, float(val)), float(p))


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_tube(bm, points, radii, num_sides=8, cap_ends=True, mat_idx=0):
    if len(points) < 2:
        return []

    if isinstance(radii, (int, float)):
        radii = [float(radii)] * len(points)

    rings = []
    for i in range(len(points)):
        p = Vector(points[i])
        r = radii[i]

        if i == 0:
            tangent = (Vector(points[1]) - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - Vector(points[i - 1])).normalized()
        else:
            tangent = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()

        if tangent.length < 1e-6:
            tangent = Vector((0, 1, 0))

        if abs(tangent.z) < 0.9:
            up = Vector((0, 0, 1))
        else:
            up = Vector((1, 0, 0))

        u = tangent.cross(up).normalized()
        v = tangent.cross(u).normalized()

        ring_verts = []
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            offset = (u * math.cos(angle) + v * math.sin(angle)) * r
            v_mesh = bm.verts.new(p + offset)
            ring_verts.append(v_mesh)
        rings.append(ring_verts)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(num_sides):
            jn = (j + 1) % num_sides
            f = bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            f.material_index = mat_idx

    if cap_ends:
        f1 = bm.faces.new(rings[0][::-1])
        f2 = bm.faces.new(rings[-1])
        f1.material_index = mat_idx
        f2.material_index = mat_idx

    return rings


def build_carapace_into_bm(bm):
    num_y = 24
    num_ring = 20
    ring_verts = []

    for i in range(num_y):
        t = i / (num_y - 1)
        y = 1.35 * (1.0 - t) + (-0.65) * t

        if y > 0.95:
            frac = min(1.0, max(0.0, (y - 0.95) / 0.40))
            rx = 0.38 * safe_pow(1.0 - frac, 1.3) + 0.02
            rz = 0.30 * safe_pow(1.0 - frac, 1.3) + 0.02
            z_off = 0.18 * (1.0 - safe_pow(1.0 - frac, 2.0))
        else:
            rel_y = (y - (-0.65)) / 1.60
            shape = math.sin(rel_y * math.pi * 0.85 + 0.25)
            rx = 0.54 * shape
            rz = 0.44 * shape
            z_off = 0.04 * shape

        ring = []
        for j in range(num_ring):
            angle = j / num_ring * 2 * math.pi
            z_factor = 1.0 if math.sin(angle) >= -0.1 else 0.72
            x = math.cos(angle) * rx
            z = math.sin(angle) * rz * z_factor + z_off
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

    for i in range(num_y - 1):
        for j in range(num_ring):
            jn = (j + 1) % num_ring
            bm.faces.new((ring_verts[i][j], ring_verts[i][jn], ring_verts[i + 1][jn], ring_verts[i + 1][j]))

    tip_v = bm.verts.new((0, 1.42, 0.22))
    for j in range(num_ring):
        jn = (j + 1) % num_ring
        bm.faces.new((tip_v, ring_verts[0][jn], ring_verts[0][j]))


def build_carapace_details(bm):
    for side in [-1, 1]:
        stalk_start = Vector((side * 0.08, 0.98, 0.14))
        stalk_end = Vector((side * 0.16, 1.10, 0.20))
        create_tube(bm, [stalk_start, stalk_end], radii=[0.035, 0.038], num_sides=8)
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.048, matrix=Matrix.Translation(stalk_end))

    for side in [-1, 1]:
        for spine_y, spine_z in [(1.12, 0.24), (1.25, 0.26), (1.35, 0.27)]:
            base_p = Vector((side * 0.04, spine_y, spine_z))
            tip_p = Vector((side * 0.10, spine_y + 0.02, spine_z + 0.02))
            create_tube(bm, [base_p, tip_p], radii=[0.015, 0.003], num_sides=6)

    for side in [-1, 1]:
        base_p = Vector((side * 0.22, 0.85, 0.25))
        tip_p = Vector((side * 0.26, 0.92, 0.30))
        create_tube(bm, [base_p, tip_p], radii=[0.020, 0.004], num_sides=6)

    cg_pts = []
    num_cg = 12
    for i in range(num_cg):
        t = i / (num_cg - 1)
        angle = (t - 0.5) * math.pi * 0.8
        x = math.sin(angle) * 0.52
        z = math.cos(angle) * 0.42 * (1.0 if math.cos(angle) > 0 else 0.7) + 0.05
        y = 0.25 - 0.08 * math.cos(angle * 2)
        cg_pts.append(Vector((x, y, z)))
    create_tube(bm, cg_pts, radii=0.018, num_sides=6, cap_ends=False)


def build_abdomen_segment(bm, k):
    scale = 1.0 - k * 0.07
    y_center = -0.72 - k * 0.27
    seg_len = 0.30 * scale

    rx = 0.46 * scale
    rz = 0.38 * scale

    num_rings = 8
    num_pts = 16

    rings = []
    for r in range(num_rings):
        t_r = r / (num_rings - 1)
        y = y_center + (0.5 - t_r) * seg_len
        bulge = math.sin(t_r * math.pi) * 0.035 * scale

        ring = []
        for p in range(num_pts):
            angle = p / num_pts * 2 * math.pi
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            x = cos_a * (rx + bulge)
            z = sin_a * (rz + bulge)

            if sin_a < -0.1:
                pleura_drop = abs(sin_a) * 0.18 * scale
                z -= pleura_drop
                x += math.copysign(0.04 * scale, cos_a)
                y_adj = y - 0.05 * scale * (1.0 - t_r)
            else:
                y_adj = y

            v = bm.verts.new((x, y_adj, z))
            ring.append(v)
        rings.append(ring)

    for r in range(num_rings - 1):
        for p in range(num_pts):
            pn = (p + 1) % num_pts
            bm.faces.new((rings[r][p], rings[r][pn], rings[r + 1][pn], rings[r + 1][p]))

    create_tube(
        bm,
        [
            (0, y_center + 0.12 * scale, rz + 0.02 * scale),
            (0, y_center - 0.12 * scale, rz + 0.03 * scale),
        ],
        radii=[0.015 * scale, 0.025 * scale],
        num_sides=6,
    )


def build_tail_fan(bm):
    telson_pts = [
        (0.0, -2.35, 0.0),
        (-0.12, -2.50, 0.02),
        (-0.16, -2.70, 0.01),
        (0.0, -2.85, -0.01),
        (0.16, -2.70, 0.01),
        (0.12, -2.50, 0.02),
    ]

    top_verts = [bm.verts.new((x, y, z + 0.012)) for x, y, z in telson_pts]
    bot_verts = [bm.verts.new((x, y, z - 0.012)) for x, y, z in telson_pts]

    bm.faces.new(top_verts)
    bm.faces.new(bot_verts[::-1])
    for i in range(len(telson_pts)):
        inext = (i + 1) % len(telson_pts)
        bm.faces.new((top_verts[i], top_verts[inext], bot_verts[inext], bot_verts[i]))

    create_tube(bm, [(0, -2.35, 0.02), (0, -2.75, 0.01)], radii=[0.015, 0.005], num_sides=6)

    for side in [-1, 1]:
        for angle_deg, length, width, z_off in [
            (side * 18, 0.48, 0.18, 0.0),
            (side * 38, 0.52, 0.22, -0.01),
        ]:
            ang = math.radians(angle_deg)
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)

            origin = Vector((side * 0.08, -2.35, z_off))

            blade_shape = [
                (0.0, 0.0),
                (0.4 * length, -0.4 * width),
                (0.8 * length, -0.5 * width),
                (1.0 * length, 0.0),
                (0.8 * length, 0.5 * width),
                (0.4 * length, 0.4 * width),
            ]

            blade_top = []
            blade_bot = []
            for u, v in blade_shape:
                dx = u * sin_a + v * cos_a
                dy = -u * cos_a + v * sin_a
                pos = origin + Vector((dx, dy, 0))

                blade_top.append(bm.verts.new((pos.x, pos.y, pos.z + 0.008)))
                blade_bot.append(bm.verts.new((pos.x, pos.y, pos.z - 0.008)))

            bm.faces.new(blade_top)
            bm.faces.new(blade_bot[::-1])
            for i in range(len(blade_shape)):
                inext = (i + 1) % len(blade_shape)
                bm.faces.new((blade_top[i], blade_top[inext], blade_bot[inext], blade_bot[i]))

            p_start = origin
            p_end = origin + Vector((length * sin_a, -length * cos_a, 0))
            create_tube(bm, [p_start, p_end], radii=[0.012, 0.004], num_sides=6)


def build_claw_mesh(bm, is_crusher=True):
    num_y = 16
    num_ring = 14

    palm_length = 0.90 if is_crusher else 1.10
    finger_length = 0.70 if is_crusher else 0.90
    total_len = palm_length + finger_length

    prop_rings = []
    for i in range(num_y):
        t = i / (num_y - 1)
        y = t * total_len

        if y <= palm_length:
            rel = y / palm_length
            bulge = math.sin(rel * math.pi)
            if is_crusher:
                rx = 0.28 * (0.3 + 0.9 * bulge)
                rz = 0.20 * (0.3 + 0.8 * bulge)
                x_center = -0.05 * bulge
            else:
                rx = 0.20 * (0.3 + 0.8 * bulge)
                rz = 0.14 * (0.3 + 0.7 * bulge)
                x_center = 0.0
            z_center = 0.0
        else:
            rel = (y - palm_length) / finger_length
            curve_x = math.sin(rel * math.pi * 0.5) * (0.15 if is_crusher else 0.10)
            x_center = -0.10 + curve_x

            r_factor = 1.0 - rel * 0.80
            rx = (0.14 if is_crusher else 0.10) * r_factor
            rz = (0.12 if is_crusher else 0.08) * r_factor
            z_center = 0.0

        ring = []
        for j in range(num_ring):
            angle = j / num_ring * 2 * math.pi
            x = x_center + math.cos(angle) * rx
            z = z_center + math.sin(angle) * rz
            v = bm.verts.new((x, y, z))
            ring.append(v)
        prop_rings.append(ring)

    for i in range(num_y - 1):
        for j in range(num_ring):
            jn = (j + 1) % num_ring
            f = bm.faces.new((prop_rings[i][j], prop_rings[i][jn], prop_rings[i + 1][jn], prop_rings[i + 1][j]))
            if (i / num_y) > 0.85:
                f.material_index = 1

    tip_v = bm.verts.new((prop_rings[-1][0].co.x, total_len + 0.05, 0))
    for j in range(num_ring):
        jn = (j + 1) % num_ring
        f = bm.faces.new((tip_v, prop_rings[-1][jn], prop_rings[-1][j]))
        f.material_index = 1

    num_d_y = 12
    d_rings = []
    start_y = palm_length * 0.85
    d_length = finger_length * 1.05

    for i in range(num_d_y):
        t = i / (num_d_y - 1)
        y = start_y + t * d_length
        rel = t

        curve_x = -math.sin(rel * math.pi * 0.5) * (0.22 if is_crusher else 0.18)
        x_center = 0.12 + curve_x

        r_factor = 1.0 - rel * 0.82
        rx = (0.13 if is_crusher else 0.09) * r_factor
        rz = (0.11 if is_crusher else 0.07) * r_factor

        ring = []
        for j in range(num_ring):
            angle = j / num_ring * 2 * math.pi
            x = x_center + math.cos(angle) * rx
            z = math.sin(angle) * rz
            v = bm.verts.new((x, y, z))
            ring.append(v)
        d_rings.append(ring)

    for i in range(num_d_y - 1):
        for j in range(num_ring):
            jn = (j + 1) % num_ring
            f = bm.faces.new((d_rings[i][j], d_rings[i][jn], d_rings[i + 1][jn], d_rings[i + 1][j]))
            if (i / num_d_y) > 0.80:
                f.material_index = 1

    d_tip_v = bm.verts.new((d_rings[-1][0].co.x, start_y + d_length + 0.04, 0))
    for j in range(num_ring):
        jn = (j + 1) % num_ring
        f = bm.faces.new((d_tip_v, d_rings[-1][jn], d_rings[-1][j]))
        f.material_index = 1

    d_base_v = bm.verts.new((0.12, start_y - 0.05, 0))
    for j in range(num_ring):
        jn = (j + 1) % num_ring
        bm.faces.new((d_base_v, d_rings[0][j], d_rings[0][jn]))

    if is_crusher:
        num_teeth = 5
        for t_idx in range(num_teeth):
            frac = (t_idx + 0.5) / num_teeth
            ty = palm_length + frac * finger_length * 0.8
            r_tooth = 0.045 if t_idx in [1, 2] else 0.035
            res1 = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r_tooth, matrix=Matrix.Translation((-0.02, ty, 0.0)))
            for v in res1['verts']:
                for f in v.link_faces:
                    f.material_index = 1
            res2 = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r_tooth * 0.9, matrix=Matrix.Translation((0.03, ty, 0.0)))
            for v in res2['verts']:
                for f in v.link_faces:
                    f.material_index = 1
    else:
        num_teeth = 12
        for t_idx in range(num_teeth):
            frac = (t_idx + 0.5) / num_teeth
            ty = palm_length + frac * finger_length * 0.85
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.018, matrix=Matrix.Translation((0.01, ty, 0.0)))
            for v in res['verts']:
                for f in v.link_faces:
                    f.material_index = 1


def build_claws_and_arms(bm):
    p0_l = Vector((-0.30, 0.55, -0.12))
    p1_l = Vector((-0.62, 0.82, -0.08))
    p2_l = Vector((-0.72, 1.02, -0.02))

    create_tube(bm, [p0_l, p1_l], radii=[0.08, 0.07], num_sides=10)
    for s_y in [0.65, 0.75]:
        create_tube(bm, [Vector((-0.50, s_y, 0.02)), Vector((-0.54, s_y + 0.02, 0.08))], radii=[0.015, 0.003], num_sides=6)
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.075, matrix=Matrix.Translation(p1_l))

    create_tube(bm, [p1_l, p2_l], radii=[0.075, 0.085], num_sides=10)
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.088, matrix=Matrix.Translation(p2_l))

    bm_crusher = bmesh.new()
    build_claw_mesh(bm_crusher, is_crusher=True)
    mat_scale = Matrix.Scale(1.15, 4)
    mat_rot = Euler((math.radians(5), math.radians(-15), math.radians(20)), 'XYZ').to_matrix().to_4x4()
    mat_trans = Matrix.Translation(p2_l)
    bm_crusher.transform(mat_trans @ mat_rot @ mat_scale)

    vert_map = {}
    for v in bm_crusher.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in bm_crusher.faces:
        new_f = bm.faces.new([vert_map[v] for v in f.verts])
        new_f.material_index = f.material_index
    bm_crusher.free()

    p0_r = Vector((0.30, 0.55, -0.12))
    p1_r = Vector((0.62, 0.82, -0.08))
    p2_r = Vector((0.72, 1.02, -0.02))

    create_tube(bm, [p0_r, p1_r], radii=[0.075, 0.065], num_sides=10)
    for s_y in [0.65, 0.75]:
        create_tube(bm, [Vector((0.50, s_y, 0.02)), Vector((0.54, s_y + 0.02, 0.08))], radii=[0.015, 0.003], num_sides=6)
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.070, matrix=Matrix.Translation(p1_r))

    create_tube(bm, [p1_r, p2_r], radii=[0.070, 0.078], num_sides=10)
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.080, matrix=Matrix.Translation(p2_r))

    bm_cutter = bmesh.new()
    build_claw_mesh(bm_cutter, is_crusher=False)
    mat_scale_r = Matrix.Scale(-1, 4, Vector((1, 0, 0))) @ Matrix.Scale(1.05, 4)
    mat_rot_r = Euler((math.radians(5), math.radians(15), math.radians(-20)), 'XYZ').to_matrix().to_4x4()
    mat_trans_r = Matrix.Translation(p2_r)
    bm_cutter.transform(mat_trans_r @ mat_rot_r @ mat_scale_r)

    vert_map_r = {}
    for v in bm_cutter.verts:
        vert_map_r[v] = bm.verts.new(v.co)
    for f in bm_cutter.faces:
        new_f = bm.faces.new([vert_map_r[v] for v in reversed(f.verts)])
        new_f.material_index = f.material_index
    bm_cutter.free()


def build_walking_legs(bm):
    leg_configs = [
        (0.35, 1.00, 0.10, True),
        (0.15, 1.05, 0.05, True),
        (-0.05, 1.00, -0.05, False),
        (-0.25, 0.95, -0.12, False),
    ]

    for side in [-1, 1]:
        for y_base, l_scale, y_off, has_pincer in leg_configs:
            p0 = Vector((side * 0.22, y_base, -0.22))
            p1 = Vector((side * 0.48, y_base + y_off, -0.32))
            p2 = Vector((side * 0.68, y_base + y_off * 1.5 - 0.10, -0.52))
            p3 = Vector((side * 0.72, y_base + y_off * 2.0 - 0.18, -0.60))

            create_tube(bm, [p0, p1], radii=[0.045 * l_scale, 0.035 * l_scale], num_sides=8)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.038 * l_scale, matrix=Matrix.Translation(p1))

            create_tube(bm, [p1, p2], radii=[0.035 * l_scale, 0.025 * l_scale], num_sides=8)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.028 * l_scale, matrix=Matrix.Translation(p2))

            if has_pincer:
                p3_a = p2 + (p3 - p2) * 0.8 + Vector((side * 0.02, 0.03, -0.02))
                p3_b = p2 + (p3 - p2) * 0.8 + Vector((-side * 0.01, -0.02, -0.02))
                create_tube(bm, [p2, p3_a], radii=[0.025 * l_scale, 0.008], num_sides=6, mat_idx=1)
                create_tube(bm, [p2, p3_b], radii=[0.022 * l_scale, 0.008], num_sides=6, mat_idx=1)
            else:
                create_tube(bm, [p2, p3], radii=[0.025 * l_scale, 0.008], num_sides=6)


def build_swimmerets(bm):
    for k in range(5):
        scale = 1.0 - k * 0.075
        y_center = -0.72 - k * 0.27
        for side in [-1, 1]:
            p_base = Vector((side * 0.12 * scale, y_center, -0.22 * scale))
            p_tip = Vector((side * 0.18 * scale, y_center - 0.12 * scale, -0.38 * scale))
            create_tube(bm, [p_base, p_tip], radii=[0.020 * scale, 0.008 * scale], num_sides=6)


def build_antennae(bm):
    for side in [-1, 1]:
        p_base = Vector((side * 0.16, 1.02, 0.10))
        p_j1 = Vector((side * 0.22, 1.12, 0.14))
        p_j2 = Vector((side * 0.28, 1.20, 0.20))

        create_tube(bm, [p_base, p_j1], radii=[0.045, 0.038], num_sides=8)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.040, matrix=Matrix.Translation(p_j1))
        create_tube(bm, [p_j1, p_j2], radii=[0.038, 0.030], num_sides=8)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.032, matrix=Matrix.Translation(p_j2))

        num_pts = 22
        whip_pts = []
        whip_radii = []

        for i in range(num_pts):
            t = i / (num_pts - 1)
            x = side * (0.28 + 0.45 * math.sin(t * math.pi * 0.8) + 0.15 * t)
            y = 1.20 + 0.6 * math.sin(t * math.pi * 0.5) - 1.8 * safe_pow(t, 1.3)
            z = 0.20 + 0.95 * math.sin(t * math.pi * 0.75) + 0.3 * t
            r = 0.028 * (1.0 - 0.85 * t)
            whip_pts.append(Vector((x, y, z)))
            whip_radii.append(r)

        create_tube(bm, whip_pts, whip_radii, num_sides=8)

        a_base = Vector((side * 0.07, 1.15, 0.16))
        a_mid = Vector((side * 0.09, 1.32, 0.28))
        create_tube(bm, [a_base, a_mid], radii=[0.022, 0.015], num_sides=6)

        f1_end = a_mid + Vector((side * 0.04, 0.25, 0.12))
        f2_end = a_mid + Vector((-side * 0.02, 0.28, 0.08))
        create_tube(bm, [a_mid, f1_end], radii=[0.014, 0.004], num_sides=6)
        create_tube(bm, [a_mid, f2_end], radii=[0.012, 0.004], num_sides=6)


def create_materials(obj):
    mat_shell = bpy.data.materials.new(name="LobsterShell")
    nodes = mat_shell.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.12, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.7
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.15

    mat_tip = bpy.data.materials.new(name="LobsterWhiteTip")
    nodes_tip = mat_tip.node_tree.nodes
    bsdf_tip = nodes_tip.get("Principled BSDF")
    if bsdf_tip:
        bsdf_tip.inputs["Base Color"].default_value = (0.92, 0.88, 0.78, 1.0)
        bsdf_tip.inputs["Roughness"].default_value = 0.3

    obj.data.materials.append(mat_shell)
    obj.data.materials.append(mat_tip)


def main():
    clear_scene()

    bm = bmesh.new()

    build_carapace_into_bm(bm)
    build_carapace_details(bm)

    for k in range(6):
        build_abdomen_segment(bm, k)

    build_tail_fan(bm)
    build_claws_and_arms(bm)
    build_walking_legs(bm)
    build_swimmerets(bm)
    build_antennae(bm)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("LobsterMesh")
    bm.to_mesh(mesh)
    bm.free()

    lobster_obj = bpy.data.objects.new("Lobster", mesh)
    bpy.context.collection.objects.link(lobster_obj)

    bpy.context.view_layer.objects.active = lobster_obj
    lobster_obj.select_set(True)

    create_materials(lobster_obj)

    subsurf = lobster_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2


main()
