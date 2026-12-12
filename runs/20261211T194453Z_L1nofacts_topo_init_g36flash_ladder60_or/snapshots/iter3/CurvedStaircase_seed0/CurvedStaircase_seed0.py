import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def r_in(t):
    return 1.3 + 0.45 * (t ** 1.6)

def r_out(t):
    bow = 0.55 * math.sin(math.pi * (t ** 0.85))
    return 2.5 + 1.85 * (t ** 2) + bow

def z_wall_top(t, total_h):
    return total_h * (1.0 - t) + 0.18

def fill_quad_cap_grid(bm, ring_verts, reverse=False):
    """Caps a closed boundary ring of vertices (length N divisible by 4) using a clean 2D quad grid."""
    n = len(ring_verts)
    if n < 4 or n % 4 != 0:
        return
    k = n // 4
    
    grid = [[None for _ in range(k + 1)] for _ in range(k + 1)]
    
    for u in range(k + 1):
        grid[u][0] = ring_verts[u]
        
    for v in range(k + 1):
        grid[k][v] = ring_verts[k + v]
        
    for u in range(k + 1):
        grid[u][k] = ring_verts[3 * k - u]
        
    for v in range(k + 1):
        idx = (3 * k + (k - v)) % n
        grid[0][v] = ring_verts[idx]
        
    p00 = grid[0][0].co
    p10 = grid[k][0].co
    p11 = grid[k][k].co
    p01 = grid[0][k].co
    
    for u in range(1, k):
        fu = u / k
        for v in range(1, k):
            fv = v / k
            p_bot = grid[u][0].co
            p_top = grid[u][k].co
            p_left = grid[0][v].co
            p_right = grid[k][v].co
            
            pos = (1 - fv) * p_bot + fv * p_top + (1 - fu) * p_left + fu * p_right
            corner_blend = (1 - fu) * (1 - fv) * p00 + fu * (1 - fv) * p10 + fu * fv * p11 + (1 - fu) * fv * p01
            final_pos = pos - corner_blend
            
            grid[u][v] = bm.verts.new(final_pos)
            
    for u in range(k):
        for v in range(k):
            v0 = grid[u][v]
            v1 = grid[u + 1][v]
            v2 = grid[u + 1][v + 1]
            v3 = grid[u][v + 1]
            if reverse:
                f = bm.faces.new([v0, v3, v2, v1])
            else:
                f = bm.faces.new([v0, v1, v2, v3])
            f.smooth = True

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
            
    return verts, faces

def append_transformed_geometry(bm, template_verts, template_faces, matrix, segments, n_prof, smooth=True):
    vert_map = []
    for v in template_verts:
        world_v = matrix @ v
        vert_map.append(bm.verts.new(world_v))
        
    for face_indices in template_faces:
        f = bm.faces.new([vert_map[idx] for idx in face_indices])
        f.smooth = smooth
        
    bot_ring = [vert_map[s] for s in range(segments)]
    fill_quad_cap_grid(bm, bot_ring, reverse=True)
    
    top_offset = (n_prof - 1) * segments
    top_ring = [vert_map[top_offset + s] for s in range(segments)]
    fill_quad_cap_grid(bm, top_ring, reverse=False)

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
        fill_quad_cap_grid(bm, rings[0], reverse=True)
        fill_quad_cap_grid(bm, rings[-1], reverse=False)

def build_staircase():
    clear_scene()
    
    N_STEPS = 22
    TOTAL_HEIGHT = 3.6
    TOTAL_ANGLE = math.radians(200)
    
    bm = bmesh.new()
    
    # --- 1. CONTINUOUS MANIFOLD TREADS AND RISERS ---
    n_samples = 5
    prev_riser_bot = None
    
    for i in range(N_STEPS):
        t_a = i / N_STEPS
        t_b = (i + 1) / N_STEPS
        t_front = t_b + 0.014
        z_top = TOTAL_HEIGHT * (1.0 - i / N_STEPS)
        z_bot = z_top - 0.045
        z_next = TOTAL_HEIGHT * (1.0 - (i + 1) / N_STEPS)
        
        # Determine top back row (share from previous step's riser bottom if available)
        if prev_riser_bot is None:
            r_top_back = []
            ang_a = t_a * TOTAL_ANGLE
            r_ia = r_in(t_a)
            r_oa = r_out(t_a)
            for k in range(n_samples):
                frac = k / (n_samples - 1)
                r = r_ia + (r_oa - r_ia) * frac
                r_top_back.append(bm.verts.new((r * math.cos(ang_a), r * math.sin(ang_a), z_top)))
        else:
            r_top_back = prev_riser_bot
            
        # Build transverse rows for current step
        profile_configs = [
            (t_b, z_top),      # 1: top front
            (t_front, z_top),  # 2: nose top
            (t_front, z_bot),  # 3: nose bot
            (t_b, z_bot),      # 4: bot front
            (t_a, z_bot),      # 5: bot back
            (t_b, z_next)      # 6: riser bot (becomes next top back)
        ]
        
        rows = []
        for (t_val, z_val) in profile_configs:
            row = []
            ang = t_val * TOTAL_ANGLE
            r_i = r_in(t_val)
            r_o = r_out(t_val)
            if i == N_STEPS - 1 and (t_val > t_b - 1e-4):
                r_o += 0.35
            for k in range(n_samples):
                frac = k / (n_samples - 1)
                r = r_i + (r_o - r_i) * frac
                row.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z_val)))
            rows.append(row)
            
        r_top_front, r_nose_top, r_nose_bot, r_bot_front, r_bot_back, r_riser_bot = rows
        
        # Quads spanning step width
        for k in range(n_samples - 1):
            bm.faces.new([r_top_back[k], r_top_front[k], r_top_front[k+1], r_top_back[k+1]])
            bm.faces.new([r_top_front[k], r_nose_top[k], r_nose_top[k+1], r_top_front[k+1]])
            bm.faces.new([r_nose_top[k], r_nose_bot[k], r_nose_bot[k+1], r_nose_top[k+1]])
            bm.faces.new([r_nose_bot[k], r_bot_front[k], r_bot_front[k+1], r_nose_bot[k+1]])
            bm.faces.new([r_bot_front[k], r_bot_back[k], r_bot_back[k+1], r_bot_front[k+1]])
            bm.faces.new([r_bot_front[k], r_riser_bot[k], r_riser_bot[k+1], r_bot_front[k+1]])
            
        # Side cap quads (inner side k=0 and outer side k=-1)
        bm.faces.new([r_top_back[0], r_bot_back[0], r_bot_front[0], r_top_front[0]])
        bm.faces.new([r_top_front[0], r_bot_front[0], r_nose_bot[0], r_nose_top[0]])
        bm.faces.new([r_top_back[-1], r_top_front[-1], r_bot_front[-1], r_bot_back[-1]])
        bm.faces.new([r_top_front[-1], r_nose_top[-1], r_nose_bot[-1], r_bot_front[-1]])
        
        prev_riser_bot = r_riser_bot

    # --- 2. SOLID OUTER BASE WALL WITH RECESSED PANELS ---
    M_WALL = 88
    wall_thickness = 0.12
    panel_depth = 0.022
    
    outer_grid = []
    inner_grid = []
    
    for m in range(M_WALL + 1):
        t_m = m / M_WALL
        angle = t_m * TOTAL_ANGLE
        r_o_base = r_out(t_m)
        z_top = z_wall_top(t_m, TOTAL_HEIGHT)
        
        step_i = m // 4
        sub_i = m % 4
        is_panel_col = (1 <= step_i < N_STEPS - 1) and (sub_i in (1, 2))
        
        z_p_bot = 0.22
        z_p_top = max(z_p_bot + 0.15, z_top - 0.16)
        
        outer_col = []
        inner_col = []
        
        for z_idx, z_val in enumerate([0.0, z_p_bot, z_p_top, z_top]):
            r_o = r_o_base - panel_depth if (is_panel_col and z_idx in (1, 2)) else r_o_base
            r_i = r_o_base - wall_thickness
            
            xo = r_o * math.cos(angle)
            yo = r_o * math.sin(angle)
            xi = r_i * math.cos(angle)
            yi = r_i * math.sin(angle)
            
            outer_col.append(bm.verts.new((xo, yo, z_val)))
            inner_col.append(bm.verts.new((xi, yi, z_val)))
            
        outer_grid.append(outer_col)
        inner_grid.append(inner_col)
        
    for m in range(M_WALL):
        for z_idx in range(3):
            f_out = bm.faces.new([outer_grid[m][z_idx], outer_grid[m+1][z_idx], outer_grid[m+1][z_idx+1], outer_grid[m][z_idx+1]])
            f_out.smooth = True
            f_in = bm.faces.new([inner_grid[m][z_idx+1], inner_grid[m+1][z_idx+1], inner_grid[m+1][z_idx], inner_grid[m][z_idx]])
            f_in.smooth = True
            
        f_top = bm.faces.new([outer_grid[m][3], inner_grid[m][3], inner_grid[m+1][3], outer_grid[m+1][3]])
        f_top.smooth = True
        f_bot = bm.faces.new([outer_grid[m+1][0], inner_grid[m+1][0], inner_grid[m][0], outer_grid[m][0]])
        f_bot.smooth = True
        
    for z_idx in range(3):
        bm.faces.new([outer_grid[0][z_idx+1], inner_grid[0][z_idx+1], inner_grid[0][z_idx], outer_grid[0][z_idx]]).smooth = True
        bm.faces.new([outer_grid[M_WALL][z_idx], inner_grid[M_WALL][z_idx], inner_grid[M_WALL][z_idx+1], outer_grid[M_WALL][z_idx+1]]).smooth = True

    # --- 3. SOLID INNER BASE WALL ---
    M_INNER = 88
    inner_wall_thickness = 0.10
    
    in_wall_o_grid = []
    in_wall_i_grid = []
    
    for m in range(M_INNER + 1):
        t_m = m / M_INNER
        angle = t_m * TOTAL_ANGLE
        r_i_base = r_in(t_m)
        z_top = z_wall_top(t_m, TOTAL_HEIGHT)
        
        o_col = []
        i_col = []
        
        for z_val in [0.0, 0.22, max(0.37, z_top - 0.16), z_top]:
            r_o = r_i_base
            r_i = r_i_base + inner_wall_thickness
            
            xo = r_o * math.cos(angle)
            yo = r_o * math.sin(angle)
            xi = r_i * math.cos(angle)
            yi = r_i * math.sin(angle)
            
            o_col.append(bm.verts.new((xo, yo, z_val)))
            i_col.append(bm.verts.new((xi, yi, z_val)))
            
        in_wall_o_grid.append(o_col)
        in_wall_i_grid.append(i_col)
        
    for m in range(M_INNER):
        for z_idx in range(3):
            bm.faces.new([in_wall_o_grid[m][z_idx], in_wall_o_grid[m+1][z_idx], in_wall_o_grid[m+1][z_idx+1], in_wall_o_grid[m][z_idx+1]]).smooth = True
            bm.faces.new([in_wall_i_grid[m][z_idx+1], in_wall_i_grid[m+1][z_idx+1], in_wall_i_grid[m+1][z_idx], in_wall_i_grid[m][z_idx]]).smooth = True
            
        bm.faces.new([in_wall_o_grid[m][3], in_wall_i_grid[m][3], in_wall_i_grid[m+1][3], in_wall_o_grid[m+1][3]]).smooth = True
        bm.faces.new([in_wall_o_grid[m+1][0], in_wall_i_grid[m+1][0], in_wall_i_grid[m][0], in_wall_o_grid[m][0]]).smooth = True

    for z_idx in range(3):
        bm.faces.new([in_wall_o_grid[0][z_idx+1], in_wall_i_grid[0][z_idx+1], in_wall_i_grid[0][z_idx], in_wall_o_grid[0][z_idx]]).smooth = True
        bm.faces.new([in_wall_o_grid[M_INNER][z_idx], in_wall_i_grid[M_INNER][z_idx], in_wall_i_grid[M_INNER][z_idx+1], in_wall_o_grid[M_INNER][z_idx+1]]).smooth = True

    # --- 4. MOLDINGS (CROWN & BASEBOARD) ---
    crown_profile_2d = [
        (0.00, 0.03), (0.025, 0.03), (0.035, 0.02), (0.028, 0.01),
        (0.02, 0.00), (0.035, -0.02), (0.025, -0.03), (0.00, -0.03)
    ]
    baseboard_profile_2d = [
        (0.000, 0.000), (0.025, 0.000), (0.025, 0.050), (0.025, 0.080),
        (0.020, 0.110), (0.012, 0.130), (0.005, 0.145), (0.000, 0.150)
    ]
    
    path_outer_top = []
    path_outer_bot = []
    for m in range(M_WALL + 1):
        t_m = m / M_WALL
        ang = t_m * TOTAL_ANGLE
        r_o = r_out(t_m)
        path_outer_top.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT))))
        path_outer_bot.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), 0.0)))
        
    sweep_profile(bm, path_outer_top, crown_profile_2d, cap_ends=True, smooth=True)
    sweep_profile(bm, path_outer_bot, baseboard_profile_2d, cap_ends=True, smooth=True)
    
    path_inner_top = []
    for m in range(M_INNER + 1):
        t_m = m / M_INNER
        ang = t_m * TOTAL_ANGLE
        r_i = r_in(t_m)
        path_inner_top.append(Vector((r_i * math.cos(ang), r_i * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT))))
    sweep_profile(bm, path_inner_top, crown_profile_2d, cap_ends=True, smooth=True)

    # --- 5. BALUSTERS ---
    baluster_profile = [
        (0.020, 0.00), (0.020, 0.09),
        (0.028, 0.10), (0.020, 0.11),
        (0.032, 0.17), (0.035, 0.23), (0.026, 0.30), (0.018, 0.38),
        (0.024, 0.40), (0.018, 0.42),
        (0.014, 0.46), (0.016, 0.65), (0.020, 0.72),
        (0.024, 0.74), (0.018, 0.76),
        (0.020, 0.78), (0.020, 0.82), (0.015, 0.84)
    ]
    b_verts, b_faces = create_lathe_template(baluster_profile, segments=12)
    n_b_prof = len(baluster_profile)
    
    n_balusters = N_STEPS * 2
    b_scale_mat = Matrix.Scale(0.90, 4, Vector((0, 0, 1)))
    
    for m in range(n_balusters):
        t_m = (m + 0.5) / n_balusters
        ang = t_m * TOTAL_ANGLE
        
        # Outer Baluster
        r_o = r_out(t_m) - 0.06
        pos_o = Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT) + 0.04))
        mat_o = Matrix.Translation(pos_o) @ b_scale_mat
        append_transformed_geometry(bm, b_verts, b_faces, mat_o, 12, n_b_prof, smooth=True)
        
        # Inner Baluster
        r_i = r_in(t_m) + 0.06
        pos_i = Vector((r_i * math.cos(ang), r_i * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT) + 0.04))
        mat_i = Matrix.Translation(pos_i) @ b_scale_mat
        append_transformed_geometry(bm, b_verts, b_faces, mat_i, 12, n_b_prof, smooth=True)

    # --- 6. HANDRAILS AND VOLUTE SCROLL ---
    handrail_profile_2d = [
        (0.000, 0.030), (0.020, 0.028), (0.035, 0.018), (0.038, 0.005),
        (0.032, -0.002), (0.028, -0.008), (0.034, -0.020), (0.030, -0.032),
        (0.000, -0.032), (-0.030, -0.032), (-0.034, -0.020), (-0.028, -0.008),
        (-0.032, -0.002), (-0.038, 0.005), (-0.035, 0.018), (-0.020, 0.028)
    ]
    
    # Outer Handrail Path
    outer_rail_path = []
    n_rail_pts = 88
    for k in range(n_rail_pts + 1):
        t_m = k / n_rail_pts
        ang = t_m * TOTAL_ANGLE
        r_o = r_out(t_m) - 0.06
        z_r = z_wall_top(t_m, TOTAL_HEIGHT) + 0.84
        outer_rail_path.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_r)))
        
    volute_center = Vector(outer_rail_path[-1])
    last_ang = TOTAL_ANGLE
    n_volute = 12
    for v in range(1, n_volute + 1):
        frac = v / n_volute
        u = frac * 0.75 * math.pi
        ang_v = last_ang + u
        r_v = 0.22 * math.exp(-0.18 * u)
        
        xv = volute_center.x + r_v * math.cos(ang_v) - 0.22 * math.cos(last_ang)
        yv = volute_center.y + r_v * math.sin(ang_v) - 0.22 * math.sin(last_ang)
        zv = volute_center.z - 0.06 * frac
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

    # --- 7. NEWEL POSTS ---
    newel_profile = [
        (0.065, 0.00), (0.065, 0.28),
        (0.080, 0.30), (0.065, 0.32),
        (0.085, 0.42), (0.080, 0.52), (0.055, 0.65),
        (0.075, 0.68), (0.055, 0.72),
        (0.048, 0.76), (0.052, 0.98), (0.065, 1.02),
        (0.078, 1.05), (0.055, 1.08),
        (0.075, 1.10), (0.085, 1.18), (0.055, 1.24), (0.020, 1.28)
    ]
    n_verts, n_faces = create_lathe_template(newel_profile, segments=12)
    n_n_prof = len(newel_profile)
    
    n_scale_mat = Matrix.Scale(0.70, 4)
    
    # Bottom Grand Volute Newel Post
    p_volute_base = Vector((volute_center.x - 0.02, volute_center.y - 0.02, 0.0))
    mat_n_bot = Matrix.Translation(p_volute_base) @ Matrix.Scale(0.85, 4)
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_bot, 12, n_n_prof, smooth=True)
    
    # Top Outer Newel Post
    p_top_out = Vector(((r_out(0) - 0.06), 0.0, z_wall_top(0, TOTAL_HEIGHT)))
    mat_n_to = Matrix.Translation(p_top_out) @ n_scale_mat
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_to, 12, n_n_prof, smooth=True)
    
    # Top Inner Newel Post
    p_top_in = Vector(((r_in(0) + 0.06), 0.0, z_wall_top(0, TOTAL_HEIGHT)))
    mat_n_ti = Matrix.Translation(p_top_in) @ n_scale_mat
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_ti, 12, n_n_prof, smooth=True)

    # Bottom Inner Newel Post
    ang_end = TOTAL_ANGLE
    r_in_end = r_in(1.0) + 0.06
    p_bot_in = Vector((r_in_end * math.cos(ang_end), r_in_end * math.sin(ang_end), z_wall_top(1.0, TOTAL_HEIGHT)))
    mat_n_bi = Matrix.Translation(p_bot_in) @ n_scale_mat
    append_transformed_geometry(bm, n_verts, n_faces, mat_n_bi, 12, n_n_prof, smooth=True)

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
