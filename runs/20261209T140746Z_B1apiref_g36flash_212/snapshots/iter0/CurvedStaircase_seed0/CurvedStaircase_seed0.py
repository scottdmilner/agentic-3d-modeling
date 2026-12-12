import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def create_baluster_mesh():
    bm = bmesh.new()
    profile = [
        (0.000, 0.00), (0.035, 0.00), (0.035, 0.08), (0.040, 0.09), (0.032, 0.11),
        (0.022, 0.15), (0.025, 0.18), (0.042, 0.28), (0.038, 0.35), (0.024, 0.48),
        (0.030, 0.58), (0.020, 0.64), (0.028, 0.67), (0.020, 0.70),
        (0.025, 0.73), (0.025, 0.82), (0.000, 0.82)
    ]

    SEGS = 12
    ring_verts = []

    for r, z in profile:
        if r <= 0.0001:
            v = bm.verts.new((0, 0, z))
            ring_verts.append([v] * SEGS)
        else:
            ring = []
            for s in range(SEGS):
                a = (s / SEGS) * 2.0 * math.pi
                x = r * math.cos(a)
                y = r * math.sin(a)
                ring.append(bm.verts.new((x, y, z)))
            ring_verts.append(ring)

    for i in range(len(profile) - 1):
        r1, z1 = profile[i]
        r2, z2 = profile[i+1]
        g1 = ring_verts[i]
        g2 = ring_verts[i+1]

        if r1 <= 0.0001 and r2 > 0.0001:
            for s in range(SEGS):
                s_next = (s + 1) % SEGS
                bm.faces.new([g1[0], g2[s], g2[s_next]])
        elif r1 > 0.0001 and r2 <= 0.0001:
            for s in range(SEGS):
                s_next = (s + 1) % SEGS
                bm.faces.new([g1[s], g1[s_next], g2[0]])
        elif r1 > 0.0001 and r2 > 0.0001:
            for s in range(SEGS):
                s_next = (s + 1) % SEGS
                bm.faces.new([g1[s], g1[s_next], g2[s_next], g2[s]])

    me = bpy.data.meshes.new("BalusterMaster")
    bm.to_mesh(me)
    bm.free()
    return me

def create_newel_post_mesh():
    bm = bmesh.new()

    def add_box(z_min, z_max, w_bottom, w_top):
        hw_b = w_bottom * 0.5
        hw_t = w_top * 0.5
        v1 = bm.verts.new((-hw_b, -hw_b, z_min))
        v2 = bm.verts.new(( hw_b, -hw_b, z_min))
        v3 = bm.verts.new(( hw_b,  hw_b, z_min))
        v4 = bm.verts.new((-hw_b,  hw_b, z_min))
        v5 = bm.verts.new((-hw_t, -hw_t, z_max))
        v6 = bm.verts.new(( hw_t, -hw_t, z_max))
        v7 = bm.verts.new(( hw_t,  hw_t, z_max))
        v8 = bm.verts.new((-hw_t,  hw_t, z_max))

        bm.faces.new([v4, v3, v2, v1])
        bm.faces.new([v5, v6, v7, v8])
        bm.faces.new([v1, v2, v6, v5])
        bm.faces.new([v2, v3, v7, v6])
        bm.faces.new([v3, v4, v8, v7])
        bm.faces.new([v4, v1, v5, v8])

    add_box(0.00, 0.20, 0.18, 0.18)
    add_box(0.20, 0.24, 0.20, 0.15)
    add_box(0.24, 0.80, 0.14, 0.14)
    add_box(0.80, 0.84, 0.15, 0.20)
    add_box(0.84, 0.90, 0.20, 0.16)

    finial_center = Vector((0, 0, 1.00))
    bmesh.ops.create_uvsphere(
        bm, 
        u_segments=12, 
        v_segments=8, 
        radius=0.08, 
        matrix=Matrix.Translation(finial_center)
    )

    me = bpy.data.meshes.new("NewelPostMaster")
    bm.to_mesh(me)
    bm.free()
    return me

def build_curved_staircase():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    STEPS = 22
    TOTAL_HEIGHT = 3.6
    TOTAL_ANGLE = math.radians(210.0)
    R_IN_START = 1.3
    R_IN_END = 1.6
    R_OUT_START = 4.4
    R_OUT_END = 2.4

    def get_r_in(t):
        return R_IN_START + (R_IN_END - R_IN_START) * t

    def get_r_out(t):
        return R_OUT_END + (R_OUT_START - R_OUT_END) * ((1.0 - t) ** 2.2)

    bm_main = bmesh.new()

    tread_thick = 0.045
    nosing = 0.05
    for i in range(STEPS):
        t0 = i / STEPS
        t1 = (i + 1) / STEPS
        z_top = t1 * TOTAL_HEIGHT
        z_bot = z_top - tread_thick
        z_riser_start = t0 * TOTAL_HEIGHT

        ang0 = t0 * TOTAL_ANGLE
        ang1 = t1 * TOTAL_ANGLE

        r_mid = (get_r_in(t0) + get_r_out(t0)) * 0.5
        ang_nosing = ang0 - (nosing / r_mid)
        if i == 0:
            ang_nosing -= 0.06

        subdiv = 5
        top_verts = []
        bot_verts = []

        for s in range(subdiv + 1):
            f = s / subdiv
            a = ang_nosing + f * (ang1 - ang_nosing)
            tf = t0 + f * (t1 - t0)
            ro = get_r_out(tf) + nosing
            top_verts.append(bm_main.verts.new((ro * math.cos(a), ro * math.sin(a), z_top)))
            bot_verts.append(bm_main.verts.new((ro * math.cos(a), ro * math.sin(a), z_bot)))

        for s in range(subdiv + 1):
            f = 1.0 - (s / subdiv)
            a = ang_nosing + f * (ang1 - ang_nosing)
            tf = t0 + f * (t1 - t0)
            ri = get_r_in(tf) - 0.02
            top_verts.append(bm_main.verts.new((ri * math.cos(a), ri * math.sin(a), z_top)))
            bot_verts.append(bm_main.verts.new((ri * math.cos(a), ri * math.sin(a), z_bot)))

        num_v = len(top_verts)
        bm_main.faces.new(top_verts)
        bm_main.faces.new(reversed(bot_verts))

        for k in range(num_v):
            k_next = (k + 1) % num_v
            bm_main.faces.new([top_verts[k], top_verts[k_next], bot_verts[k_next], bot_verts[k]])

        r_in_r = get_r_in(t0)
        r_out_r = get_r_out(t0)
        r_sub = 8
        rv_top = []
        rv_bot = []
        for s in range(r_sub + 1):
            f = s / r_sub
            r = r_in_r + f * (r_out_r - r_in_r)
            x = r * math.cos(ang0)
            y = r * math.sin(ang0)
            rv_top.append(bm_main.verts.new((x, y, z_bot)))
            rv_bot.append(bm_main.verts.new((x, y, z_riser_start)))

        for s in range(r_sub):
            bm_main.faces.new([rv_top[s], rv_top[s+1], rv_bot[s+1], rv_bot[s]])

    M = 90
    outer_top_v, outer_bot_v = [], []
    inner_top_v, inner_bot_v = [], []

    for j in range(M + 1):
        t = j / M
        ang = t * TOTAL_ANGLE
        r_out = get_r_out(t)
        r_in = get_r_in(t)
        z_top = t * TOTAL_HEIGHT

        if t <= 0.35:
            z_bot = 0.0
        else:
            tf = (t - 0.35) / 0.65
            z_bot = (TOTAL_HEIGHT - 0.35) * (tf ** 1.3)

        ca, sa = math.cos(ang), math.sin(ang)

        outer_top_v.append(bm_main.verts.new((r_out * ca, r_out * sa, z_top)))
        outer_bot_v.append(bm_main.verts.new((r_out * ca, r_out * sa, z_bot)))

        inner_top_v.append(bm_main.verts.new((r_in * ca, r_in * sa, z_top)))
        inner_bot_v.append(bm_main.verts.new((r_in * ca, r_in * sa, z_bot)))

    for j in range(M):
        bm_main.faces.new([outer_top_v[j], outer_top_v[j+1], outer_bot_v[j+1], outer_bot_v[j]])
        bm_main.faces.new([inner_bot_v[j], inner_bot_v[j+1], inner_top_v[j+1], inner_top_v[j]])
        bm_main.faces.new([outer_bot_v[j], inner_bot_v[j], inner_bot_v[j+1], outer_bot_v[j+1]])

    bm_main.faces.new([outer_top_v[0], inner_top_v[0], inner_bot_v[0], outer_bot_v[0]])
    bm_main.faces.new([outer_top_v[M], outer_bot_v[M], inner_bot_v[M], inner_top_v[M]])

    skirt_M = 35
    skirt_v0, skirt_v1, skirt_v2 = [], [], []
    for j in range(skirt_M + 1):
        t = (j / skirt_M) * 0.38
        ang = t * TOTAL_ANGLE
        r_out = get_r_out(t)
        ca, sa = math.cos(ang), math.sin(ang)

        p0 = Vector(((r_out + 0.12) * ca, (r_out + 0.12) * sa, 0.0))
        p1 = Vector(((r_out + 0.08) * ca, (r_out + 0.08) * sa, 0.12))
        p2 = Vector((r_out * ca, r_out * sa, 0.22))

        skirt_v0.append(bm_main.verts.new(p0))
        skirt_v1.append(bm_main.verts.new(p1))
        skirt_v2.append(bm_main.verts.new(p2))

    for j in range(skirt_M):
        bm_main.faces.new([skirt_v0[j], skirt_v0[j+1], skirt_v1[j+1], skirt_v1[j]])
        bm_main.faces.new([skirt_v1[j], skirt_v1[j+1], skirt_v2[j+1], skirt_v2[j]])

    handrail_prof = [
        (-0.045,  0.035), (-0.035,  0.045), ( 0.035,  0.045), ( 0.045,  0.035),
        ( 0.050,  0.010), ( 0.040, -0.010), ( 0.045, -0.035), (-0.045, -0.035),
        (-0.040, -0.010), (-0.050,  0.010)
    ]

    outer_rail_pts = []
    volute_segs = 12
    r_start = get_r_out(0.0) - 0.10
    z_rail_start = 0.92
    for s in range(volute_segs, 0, -1):
        frac = s / volute_segs
        a = -frac * 0.6 * math.pi
        r = r_start + (1.0 - frac) * 0.18
        z = z_rail_start - (1.0 - frac) * 0.05
        outer_rail_pts.append(Vector((r * math.cos(a), r * math.sin(a), z)))

    rail_M = 100
    for j in range(rail_M + 1):
        t = j / rail_M
        ang = t * TOTAL_ANGLE
        r = get_r_out(t) - 0.10
        z = t * TOTAL_HEIGHT + 0.92
        outer_rail_pts.append(Vector((r * math.cos(ang), r * math.sin(ang), z)))

    inner_rail_pts = []
    for j in range(rail_M + 1):
        t = j / rail_M
        ang = t * TOTAL_ANGLE
        r = get_r_in(t) + 0.08
        z = t * TOTAL_HEIGHT + 0.92
        inner_rail_pts.append(Vector((r * math.cos(ang), r * math.sin(ang), z)))

    def sweep_profile(path, profile):
        K = len(path)
        rings = []
        for k in range(K):
            P = path[k]
            if k == 0:
                T = (path[1] - path[0]).normalized()
            elif k == K - 1:
                T = (path[K-1] - path[K-2]).normalized()
            else:
                T = (path[k+1] - path[k-1]).normalized()

            Up = Vector((0, 0, 1))
            Side = Up.cross(T)
            if Side.length < 1e-4:
                Side = Vector((1, 0, 0))
            else:
                Side.normalize()
            Binormal = T.cross(Side).normalized()

            ring = []
            for u, v in profile:
                ring.append(bm_main.verts.new(P + u * Side + v * Binormal))
            rings.append(ring)

        num_p = len(profile)
        for k in range(K - 1):
            r1 = rings[k]
            r2 = rings[k+1]
            for j in range(num_p):
                j_next = (j + 1) % num_p
                bm_main.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
        bm_main.faces.new(rings[0])
        bm_main.faces.new(reversed(rings[-1]))

    sweep_profile(outer_rail_pts, handrail_prof)
    sweep_profile(inner_rail_pts, handrail_prof)

    main_mesh = bpy.data.meshes.new("StaircaseStructure")
    bm_main.to_mesh(main_mesh)
    bm_main.free()

    main_obj = bpy.data.objects.new("CurvedStaircase", main_mesh)
    bpy.context.collection.objects.link(main_obj)

    baluster_mesh = create_baluster_mesh()
    newel_mesh = create_newel_post_mesh()

    baluster_objs = []
    for i in range(STEPS):
        for f in [0.28, 0.72]:
            t = (i + f) / STEPS
            ang = t * TOTAL_ANGLE
            r = get_r_out(t) - 0.10
            z_tread = (i + 1) * (TOTAL_HEIGHT / STEPS)
            x, y = r * math.cos(ang), r * math.sin(ang)

            b_obj = bpy.data.objects.new(f"Baluster_Out_{i}_{f}", baluster_mesh)
            b_obj.location = (x, y, z_tread)
            b_obj.rotation_euler = (0, 0, ang + math.pi/2)
            bpy.context.collection.objects.link(b_obj)
            baluster_objs.append(b_obj)

        t_in = (i + 0.5) / STEPS
        ang_in = t_in * TOTAL_ANGLE
        r_in = get_r_in(t_in) + 0.08
        z_tread_in = (i + 1) * (TOTAL_HEIGHT / STEPS)
        xi, yi = r_in * math.cos(ang_in), r_in * math.sin(ang_in)

        b_in_obj = bpy.data.objects.new(f"Baluster_In_{i}", baluster_mesh)
        b_in_obj.location = (xi, yi, z_tread_in)
        b_in_obj.rotation_euler = (0, 0, ang_in + math.pi/2)
        bpy.context.collection.objects.link(b_in_obj)
        baluster_objs.append(b_in_obj)

    newel_configs = [
        (0.0, -0.10, True, 0.0),
        (0.0,  0.08, False, 0.0),
        (1.0, -0.10, True, TOTAL_HEIGHT),
        (1.0,  0.08, False, TOTAL_HEIGHT)
    ]

    newel_objs = []
    for idx, (t, r_off, is_outer, z_base) in enumerate(newel_configs):
        ang = t * TOTAL_ANGLE
        r = (get_r_out(t) if is_outer else get_r_in(t)) + r_off
        x, y = r * math.cos(ang), r * math.sin(ang)
        n_obj = bpy.data.objects.new(f"NewelPost_{idx}", newel_mesh)
        n_obj.location = (x, y, z_base)
        n_obj.rotation_euler = (0, 0, ang)
        n_obj.scale = (1.15, 1.15, 1.0)
        bpy.context.collection.objects.link(n_obj)
        newel_objs.append(n_obj)

    bpy.ops.object.select_all(action='DESELECT')
    main_obj.select_set(True)
    bpy.context.view_layer.objects.active = main_obj

    for b in baluster_objs:
        b.select_set(True)
    for n in newel_objs:
        n.select_set(True)

    bpy.ops.object.join()

    bm_final = bmesh.new()
    bm_final.from_mesh(main_obj.data)
    bmesh.ops.recalc_face_normals(bm_final, faces=bm_final.faces)
    bm_final.to_mesh(main_obj.data)
    bm_final.free()

    main_obj.select_set(True)
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.shade_smooth()

    bpy.ops.object.select_all(action='DESELECT')
    main_obj.select_set(True)

build_curved_staircase()