import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def r_in(t):
    t_c = max(0.0, t)
    return 1.3 + 0.45 * (t_c ** 1.6)

def r_out(t):
    t_c = max(0.0, t)
    bow = 0.55 * math.sin(math.pi * (t_c ** 0.85))
    return 2.5 + 1.85 * (t_c ** 2) + bow

def z_wall_top(t, total_h):
    t_c = max(0.0, t)
    return total_h * (1.0 - t_c) + 0.18

def create_lathe_template(profile_pts, segments=12):
    verts = []
    faces = []
    n_prof = len(profile_pts)
    
    for r, z in profile_pts:
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            verts.append(Vector((x, y, z)))
    
    for i in range(n_prof - 1):
        for s in range(segments):
            s_next = (s + 1) % segments
            idx1 = i * segments + s
            idx2 = i * segments + s_next
            idx3 = (i + 1) * segments + s_next
            idx4 = (i + 1) * segments + s
            faces.append((idx1, idx2, idx3, idx4))
    
    bot_cap = [s for s in range(segments)]
    faces.append(tuple(reversed(bot_cap)))
    
    top_offset = (n_prof - 1) * segments
    top_cap = [top_offset + s for s in range(segments)]
    faces.append(tuple(top_cap))
    
    return verts, faces

def append_transformed_geometry(bm, template_verts, template_faces, matrix, smooth=True):
    vert_map = []
    for v in template_verts:
        world_v = matrix @ v
        vert_map.append(bm.verts.new(world_v))
    for face_indices in template_faces:
        f = bm.faces.new([vert_map[idx] for idx in face_indices])
        f.smooth = smooth

def sweep_profile(bm, path_points, profile_2d, cap_ends=True, smooth=True):
    if len(path_points) < 2:
        return
    
    rings = []
    n_pts = len(path_points)
    n_prof = len(profile_2d)
    
    for i in range(n_pts):
        p = path_points[i]
        if i == 0:
            t_vec = (path_points[1] - path_points[0]).normalized()
        elif i == n_pts - 1:
            t_vec = (path_points[-1] - path_points[-2]).normalized()
        else:
            t_vec = (path_points[i+1] - path_points[i-1]).normalized()
        
        up_ref = Vector((0, 0, 1))
        right_vec = t_vec.cross(up_ref)
        if right_vec.length < 1e-4:
            up_ref = Vector((0, 1, 0))
            right_vec = t_vec.cross(up_ref)
        right_vec.normalize()
        up_vec = right_vec.cross(t_vec).normalized()
        
        ring_verts = []
        for px, py in profile_2d:
            pos = p + right_vec * px + up_vec * py
            ring_verts.append(bm.verts.new(pos))
        rings.append(ring_verts)
    
    for i in range(n_pts - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(n_prof):
            j_next = (j + 1) % n_prof
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = smooth
    
    if cap_ends:
        try:
            f0 = bm.faces.new(reversed(rings[0]))
            f0.smooth = False
        except:
            pass
        try:
            f1 = bm.faces.new(rings[-1])
            f1.smooth = False
        except:
            pass

def build_staircase():
    clear_scene()
    
    N_STEPS = 22
    TOTAL_HEIGHT = 3.6
    TOTAL_ANGLE = math.radians(200)
    T_MIN = -0.04
    T_MAX = 1.00
    
    bm = bmesh.new()
    
    # --- 1. TREADS AND RISERS ---
    # Top landing extension slab (t = -0.04 to t = 0)
    t_a_land = T_MIN
    t_b_land = 0.0
    z_top_land = TOTAL_HEIGHT
    z_bot_land = TOTAL_HEIGHT - 0.045
    n_samples = 5
    
    land_top_in, land_top_out = [], []
    land_bot_in, land_bot_out = [], []
    for k in range(n_samples):
        frac = k / (n_samples - 1)
        t = t_a_land + (t_b_land - t_a_land) * frac
        angle = t * TOTAL_ANGLE
        r_i = r_in(t)
        r_o = r_out(t)
        xi, yi = r_i * math.cos(angle), r_i * math.sin(angle)
        xo, yo = r_o * math.cos(angle), r_o * math.sin(angle)
        land_top_in.append(bm.verts.new((xi, yi, z_top_land)))
        land_top_out.append(bm.verts.new((xo, yo, z_top_land)))
        land_bot_in.append(bm.verts.new((xi, yi, z_bot_land)))
        land_bot_out.append(bm.verts.new((xo, yo, z_bot_land)))
        
    for k in range(n_samples - 1):
        bm.faces.new([land_top_in[k], land_top_out[k], land_top_out[k+1], land_top_in[k+1]])
        bm.faces.new([land_bot_in[k+1], land_bot_out[k+1], land_bot_out[k], land_bot_in[k]])
        bm.faces.new([land_bot_in[k], land_top_in[k], land_top_in[k+1], land_bot_in[k+1]])
        bm.faces.new([land_top_out[k], land_bot_out[k], land_bot_out[k+1], land_top_out[k+1]])
        
    # Staircase steps
    for i in range(N_STEPS):
        t_a = i / N_STEPS
        t_b = (i + 1) / N_STEPS
        t_front = t_b + 0.014
        z_top = TOTAL_HEIGHT * (1.0 - i / N_STEPS)
        z_bot = z_top - 0.045
        
        top_in, top_out, bot_in, bot_out = [], [], [], []
        
        for k in range(n_samples):
            frac = k / (n_samples - 1)
            t = t_a + (t_front - t_a) * frac
            angle = t * TOTAL_ANGLE
            
            r_i = r_in(t)
            r_o = r_out(t)
            if i == N_STEPS - 1 and k >= 2:
                r_o += 0.35 * (frac ** 1.5)
            
            xi = r_i * math.cos(angle)
            yi = r_i * math.sin(angle)
            xo = r_o * math.cos(angle)
            yo = r_o * math.sin(angle)
            
            top_in.append(bm.verts.new((xi, yi, z_top)))
            top_out.append(bm.verts.new((xo, yo, z_top)))
            bot_in.append(bm.verts.new((xi, yi, z_bot)))
            bot_out.append(bm.verts.new((xo, yo, z_bot)))
        
        for k in range(n_samples - 1):
            bm.faces.new([top_in[k], top_out[k], top_out[k+1], top_in[k+1]])
            bm.faces.new([bot_in[k+1], bot_out[k+1], bot_out[k], bot_in[k]])
            bm.faces.new([bot_in[k], top_in[k], top_in[k+1], bot_in[k+1]])
            bm.faces.new([top_out[k], bot_out[k], bot_out[k+1], top_out[k+1]])
        
        bm.faces.new([bot_in[0], bot_out[0], top_out[0], top_in[0]])
        bm.faces.new([top_in[-1], top_out[-1], bot_out[-1], bot_in[-1]])
        
        # Riser
        t_r = t_b
        angle_r = t_r * TOTAL_ANGLE
        z_r_top = z_bot
        z_r_bot = TOTAL_HEIGHT * (1.0 - (i + 1) / N_STEPS)
        if z_r_top > z_r_bot:
            r_ri = r_in(t_r)
            r_ro = r_out(t_r)
            v_rt, v_rb = [], []
            for k in range(n_samples):
                frac = k / (n_samples - 1)
                r = r_ri + (r_ro - r_ri) * frac
                x = r * math.cos(angle_r)
                y = r * math.sin(angle_r)
                v_rt.append(bm.verts.new((x, y, z_r_top)))
                v_rb.append(bm.verts.new((x, y, z_r_bot)))
            for k in range(n_samples - 1):
                bm.faces.new([v_rb[k], v_rt[k], v_rt[k+1], v_rb[k+1]])

    # --- 2. SOLID OUTER BASE WALL WITH RECESSED PANELS ---
    M_WALL = 92
    wall_thickness = 0.12
    wall_o_top, wall_o_bot, wall_i_top, wall_i_bot = [], [], [], []
    
    for m in range(M_WALL + 1):
        frac = m / M_WALL
        t_m = T_MIN + (T_MAX - T_MIN) * frac
        angle = t_m * TOTAL_ANGLE
        r_o = r_out(t_m)
        z_t = z_wall_top(t_m, TOTAL_HEIGHT)
        z_b = 0.0
        
        xo = r_o * math.cos(angle)
        yo = r_o * math.sin(angle)
        xi = (r_o - wall_thickness) * math.cos(angle)
        yi = (r_o - wall_thickness) * math.sin(angle)
        
        wall_o_top.append(bm.verts.new((xo, yo, z_t)))
        wall_o_bot.append(bm.verts.new((xo, yo, z_b)))
        wall_i_top.append(bm.verts.new((xi, yi, z_t)))
        wall_i_bot.append(bm.verts.new((xi, yi, z_b)))
        
    for m in range(M_WALL):
        # Top cap
        f_top = bm.faces.new([wall_o_top[m], wall_i_top[m], wall_i_top[m+1], wall_o_top[m+1]])
        f_top.smooth = True
        # Bottom cap
        f_bot = bm.faces.new([wall_o_bot[m+1], wall_i_bot[m+1], wall_i_bot[m], wall_o_bot[m]])
        f_bot.smooth = True
        # Inner face
        f_in = bm.faces.new([wall_i_top[m], wall_i_bot[m], wall_i_bot[m+1], wall_i_top[m+1]])
        f_in.smooth = True
        # Outer face
        f_out = bm.faces.new([wall_o_top[m+1], wall_o_bot[m+1], wall_o_bot[m], wall_o_top[m]])
        f_out.smooth = True

    # Recessed Panels on Outer Wall
    for i in range(1, N_STEPS - 1):
        t1 = (i + 0.12) / N_STEPS
        t2 = (i + 0.88) / N_STEPS
        ang1, ang2 = t1 * TOTAL_ANGLE, t2 * TOTAL_ANGLE
        r1, r2 = r_out(t1), r_out(t2)
        
        z_b_p = 0.22
        z_t_p = z_wall_top((t1 + t2) / 2.0, TOTAL_HEIGHT) - 0.16
        if z_t_p <= z_b_p + 0.15:
            continue
            
        n1 = Vector((math.cos(ang1), math.sin(ang1), 0))
        n2 = Vector((math.cos(ang2), math.sin(ang2), 0))
        
        p_bl = Vector((r1 * math.cos(ang1), r1 * math.sin(ang1), z_b_p))
        p_tl = Vector((r1 * math.cos(ang1), r1 * math.sin(ang1), z_t_p))
        p_br = Vector((r2 * math.cos(ang2), r2 * math.sin(ang2), z_b_p))
        p_tr = Vector((r2 * math.cos(ang2), r2 * math.sin(ang2), z_t_p))
        
        depth = 0.022
        n_avg = (n1 + n2).normalized()
        
        v_bl = bm.verts.new(p_bl)
        v_tl = bm.verts.new(p_tl)
        v_br = bm.verts.new(p_br)
        v_tr = bm.verts.new(p_tr)
        
        v_bl_i = bm.verts.new(p_bl - n_avg * depth)
        v_tl_i = bm.verts.new(p_tl - n_avg * depth)
        v_br_i = bm.verts.new(p_br - n_avg * depth)
        v_tr_i = bm.verts.new(p_tr - n_avg * depth)
        
        bm.faces.new([v_bl, v_br, v_br_i, v_bl_i])
        bm.faces.new([v_br, v_tr, v_tr_i, v_br_i])
        bm.faces.new([v_tr, v_tl, v_tl_i, v_tr_i])
        bm.faces.new([v_tl, v_bl, v_bl_i, v_tl_i])
        bm.faces.new([v_bl_i, v_br_i, v_tr_i, v_tl_i])

    # --- 3. SOLID INNER BASE WALL ---
    M_INNER = 64
    inner_wall_o_top, inner_wall_o_bot = [], []
    inner_wall_i_top, inner_wall_i_bot = [], []
    
    for m in range(M_INNER + 1):
        frac = m / M_INNER
        t_m = T_MIN + (T_MAX - T_MIN) * frac
        angle = t_m * TOTAL_ANGLE
        r_i = r_in(t_m)
        z_t = z_wall_top(t_m, TOTAL_HEIGHT)
        z_b = 0.0
        
        xo = r_i * math.cos(angle)
        yo = r_i * math.sin(angle)
        xi = (r_i + 0.10) * math.cos(angle)
        yi = (r_i + 0.10) * math.sin(angle)
        
        inner_wall_o_top.append(bm.verts.new((xo, yo, z_t)))
        inner_wall_o_bot.append(bm.verts.new((xo, yo, z_b)))
        inner_wall_i_top.append(bm.verts.new((xi, yi, z_t)))
        inner_wall_i_bot.append(bm.verts.new((xi, yi, z_b)))
        
    for m in range(M_INNER):
        bm.faces.new([inner_wall_o_top[m], inner_wall_i_top[m], inner_wall_i_top[m+1], inner_wall_o_top[m+1]]).smooth = True
        bm.faces.new([inner_wall_o_bot[m+1], inner_wall_i_bot[m+1], inner_wall_i_bot[m], inner_wall_o_bot[m]]).smooth = True
        bm.faces.new([inner_wall_o_top[m+1], inner_wall_o_bot[m+1], inner_wall_o_bot[m], inner_wall_o_top[m]]).smooth = True
        bm.faces.new([inner_wall_i_top[m], inner_wall_i_bot[m], inner_wall_i_bot[m+1], inner_wall_i_top[m+1]]).smooth = True

    # --- 3B. UNDER-STAIR ENCLOSURE & END CAPS (Fixes issue #2) ---
    # Start end cap (top landing back wall at T_MIN)
    bm.faces.new([wall_o_top[0], wall_o_bot[0], wall_i_bot[0], wall_i_top[0]])
    bm.faces.new([inner_wall_i_top[0], inner_wall_i_bot[0], inner_wall_o_bot[0], inner_wall_o_top[0]])
    # Solid back wall bridging inner wall to outer wall at top landing
    bm.faces.new([inner_wall_o_top[0], wall_i_top[0], wall_i_bot[0], inner_wall_o_bot[0]])
    
    # End cap at bottom landing (T_MAX)
    bm.faces.new([wall_o_top[-1], wall_i_top[-1], wall_i_bot[-1], wall_o_bot[-1]])
    bm.faces.new([inner_wall_o_top[-1], inner_wall_o_bot[-1], inner_wall_i_bot[-1], inner_wall_i_top[-1]])
    # Solid front wall bridging inner wall to outer wall at bottom landing
    bm.faces.new([wall_i_top[-1], inner_wall_o_top[-1], inner_wall_o_bot[-1], wall_i_bot[-1]])
    
    # Under-stair soffit bottom closing slab between outer wall base and inner wall base
    for m in range(min(M_WALL, M_INNER)):
        m_next = m + 1
        bm.faces.new([wall_i_bot[m], inner_wall_o_bot[m], inner_wall_o_bot[m_next], wall_i_bot[m_next]]).smooth = True

    # --- 4. MOLDINGS (CROWN & BASEBOARD) ---
    crown_profile_2d = [
        (0.00, 0.03), (0.025, 0.03), (0.035, 0.02),
        (0.02, 0.00), (0.035, -0.02), (0.025, -0.03), (0.00, -0.03)
    ]
    baseboard_profile_2d = [
        (0.00, 0.00), (0.025, 0.00), (0.025, 0.10),
        (0.015, 0.13), (0.00, 0.15)
    ]
    
    # Outer Stringer Top Crown & Baseboard
    path_outer_top = []
    path_outer_bot = []
    for m in range(M_WALL + 1):
        frac = m / M_WALL
        t_m = T_MIN + (T_MAX - T_MIN) * frac
        ang = t_m * TOTAL_ANGLE
        r_o = r_out(t_m)
        path_outer_top.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT))))
        path_outer_bot.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), 0.0)))
        
    sweep_profile(bm, path_outer_top, crown_profile_2d, cap_ends=True, smooth=True)
    sweep_profile(bm, path_outer_bot, baseboard_profile_2d, cap_ends=True, smooth=True)
    
    # Inner Stringer Top Crown
    path_inner_top = []
    for m in range(M_INNER + 1):
        frac = m / M_INNER
        t_m = T_MIN + (T_MAX - T_MIN) * frac
        ang = t_m * TOTAL_ANGLE
        r_i = r_in(t_m)
        path_inner_top.append(Vector((r_i * math.cos(ang), r_i * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT))))
    sweep_profile(bm, path_inner_top, crown_profile_2d, cap_ends=True, smooth=True)

    # --- 5. BALUSTERS (SPINDLES) ---
    baluster_profile = [
        (0.020, 0.00), (0.020, 0.09),
        (0.028, 0.10), (0.020, 0.11),
        (0.032, 0.17), (0.035, 0.23), (0.026, 0.30), (0.018, 0.38),
        (0.024, 0.40), (0.018, 0.42),
        (0.014, 0.46), (0.016, 0.65), (0.020, 0.72),
        (0.024, 0.74), (0.018, 0.76),
        (0.020, 0.78), (0.020, 0.82)
    ]
    b_verts, b_faces = create_lathe_template(baluster_profile, segments=12)
    
    n_balusters = N_STEPS * 2
    for m in range(n_balusters):
        t_m = (m + 0.5) / n_balusters
        ang = t_m * TOTAL_ANGLE
        
        # Outer Baluster
        r_o = r_out(t_m) - 0.06
        pos_o = Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT) + 0.02))
        mat_o = Matrix.Translation(pos_o)
        append_transformed_geometry(bm, b_verts, b_faces, mat_o, smooth=True)
        
        # Inner Baluster
        r_i = r_in(t_m) + 0.06
        pos_i = Vector((r_i * math.cos(ang), r_i * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT) + 0.02))
        mat_i = Matrix.Translation(pos_i)
        append_transformed_geometry(bm, b_verts, b_faces, mat_i, smooth=True)

    # --- 6. HANDRAILS AND VOLUTE SCROLL ---
    handrail_profile_2d = [
        (0.000, 0.030), (0.020, 0.028), (0.035, 0.018),
        (0.038, 0.005), (0.030, -0.005), (0.024, -0.012),
        (0.034, -0.025), (0.030, -0.032), (-0.030, -0.032),
        (-0.034, -0.025), (-0.024, -0.012), (-0.030, -0.005),
        (-0.038, 0.005), (-0.035, 0.018), (-0.020, 0.028)
    ]
    
    # Outer Handrail Path
    outer_rail_path = []
    n_rail_pts = 64
    for k in range(n_rail_pts + 1):
        t_m = k / n_rail_pts
        ang = t_m * TOTAL_ANGLE
        r_o = r_out(t_m) - 0.06
        z_r = z_wall_top(t_m, TOTAL_HEIGHT) + 0.84
        outer_rail_path.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_r)))
        
    # Dramatic Spiral Volute Extension at bottom
    volute_center = Vector(outer_rail_path[-1])
    last_ang = TOTAL_ANGLE
    n_volute = 18
    for v in range(1, n_volute + 1):
        frac = v / n_volute
        u = frac * 1.35 * math.pi
        ang_v = last_ang + u
        r_v = 0.24 * math.exp(-0.32 * u)
        
        xv = volute_center.x + r_v * math.cos(ang_v) - 0.24 * math.cos(last_ang)
        yv = volute_center.y + r_v * math.sin(ang_v) - 0.24 * math.sin(last_ang)
        zv = volute_center.z - 0.12 * frac
        outer_rail_path.append(Vector((xv, yv, zv)))
        
    sweep_profile(bm, outer_rail_path, handrail_profile_2d, cap_ends=True, smooth=True)
    
    # Inner Handrail Path
    inner_rail_path = []
    for k in range(n_rail_pts + 1):
        t_m = k / n_rail_pts
        ang = t_m * TOTAL_ANGLE
        r_i = r_in(t_m) + 0.06
        z_r = z_wall_top(t_m, TOTAL_HEIGHT) + 0.84
        inner_rail_path.append(Vector((r_i * math.cos(ang), r_i * math.sin(ang), z_r)))
    sweep_profile(bm, inner_rail_path, handrail_profile_2d, cap_ends=True, smooth=True)

    # --- 7. NEWEL POSTS (Fixes issue #1: Correct Matrix @ composition) ---
    newel_profile = [
        (0.065, 0.00), (0.065, 0.28),
        (0.080, 0.30), (0.065, 0.32),
        (0.085, 0.42), (0.080, 0.52), (0.055, 0.65),
        (0.075, 0.68), (0.055, 0.72),
        (0.048, 0.76), (0.052, 0.98), (0.065, 1.02),
        (0.078, 1.05), (0.055, 1.08),
        (0.075, 1.10), (0.085, 1.18), (0.055, 1.24), (0.015, 1.28), (0.000, 1.30)
    ]
    n_verts, n_faces = create_lathe_template(newel_profile, segments=16)
    
    # Bottom Grand Volute Newel Post
    p_volute_base = Vector((volute_center.x - 0.05, volute_center.y - 0.05, 0.0))
    mat_n_bot = Matrix.Translation(p_volute_base)
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_bot, smooth=True)
    
    # Top Outer Newel Post (positioned cleanly on outer top wall landing)
    p_top_out = Vector(((r_out(0) - 0.06), 0, z_wall_top(0, TOTAL_HEIGHT)))
    mat_n_to = Matrix.Translation(p_top_out) @ Matrix.Scale(0.75, 4)
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_to, smooth=True)
    
    # Top Inner Newel Post (properly attached to inner base curved wall top surface)
    p_top_in = Vector(((r_in(0) + 0.06), 0, z_wall_top(0, TOTAL_HEIGHT)))
    mat_n_ti = Matrix.Translation(p_top_in) @ Matrix.Scale(0.75, 4)
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_ti, smooth=True)
    
    # Bottom Inner Newel Post
    ang_end = TOTAL_ANGLE
    p_bot_in = Vector(((r_in(1) + 0.06) * math.cos(ang_end), (r_in(1) + 0.06) * math.sin(ang_end), z_wall_top(1, TOTAL_HEIGHT)))
    mat_n_bi = Matrix.Translation(p_bot_in) @ Matrix.Scale(0.75, 4)
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_bi, smooth=True)

    # --- FINAL MESH CREATION ---
    mesh = bpy.data.meshes.new("CurvedStaircaseMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("CurvedStaircase", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

build_staircase()
