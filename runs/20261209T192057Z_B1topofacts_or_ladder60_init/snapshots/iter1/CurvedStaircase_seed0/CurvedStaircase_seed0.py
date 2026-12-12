import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def r_in(t):
    return 1.1 + 0.45 * (t ** 1.5)

def r_out(t):
    # Dramatic outward-bowing curve that sweeps gracefully to one side at the base
    bow = 0.65 * math.sin(math.pi * (t ** 0.85))
    return 2.0 + 2.1 * (t ** 1.8) + bow

def z_wall_top(t, total_h):
    return total_h * (1.0 - t) + 0.12

def add_lathe_object(bm, profile_pts, segments=12, matrix=None):
    """
    Creates a revolved lathe shape around Z axis, transformed by matrix.
    Safe, robust, and completely free of vertex indexing errors.
    """
    n_prof = len(profile_pts)
    if n_prof < 2:
        return
    
    rings = []
    for r, z in profile_pts:
        ring = []
        if abs(r) < 1e-5:
            p = Vector((0.0, 0.0, z))
            if matrix:
                p = matrix @ p
            v = bm.verts.new(p)
            ring = [v] * segments
        else:
            for s in range(segments):
                ang = 2.0 * math.pi * s / segments
                p = Vector((r * math.cos(ang), r * math.sin(ang), z))
                if matrix:
                    p = matrix @ p
                ring.append(bm.verts.new(p))
        rings.append(ring)

    for i in range(n_prof - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(segments):
            s_next = (s + 1) % segments
            v1, v2, v3, v4 = r1[s], r1[s_next], r2[s_next], r2[s]
            
            uverts = []
            for v in [v1, v2, v3, v4]:
                if not uverts or v != uverts[-1]:
                    uverts.append(v)
            if len(uverts) > 1 and uverts[0] == uverts[-1]:
                uverts.pop()
                
            if len(uverts) >= 3:
                try:
                    f = bm.faces.new(uverts)
                    f.smooth = True
                except ValueError:
                    pass

    # Cap bottom ring if non-zero radius
    if profile_pts[0][0] > 1e-5:
        p_bot = Vector((0.0, 0.0, profile_pts[0][1]))
        if matrix:
            p_bot = matrix @ p_bot
        v_bot = bm.verts.new(p_bot)
        r0 = rings[0]
        for s in range(segments):
            s_next = (s + 1) % segments
            try:
                f = bm.faces.new([v_bot, r0[s_next], r0[s]])
                f.smooth = True
            except ValueError:
                pass

    # Cap top ring if non-zero radius
    if profile_pts[-1][0] > 1e-5:
        p_top = Vector((0.0, 0.0, profile_pts[-1][1]))
        if matrix:
            p_top = matrix @ p_top
        v_top = bm.verts.new(p_top)
        rn = rings[-1]
        for s in range(segments):
            s_next = (s + 1) % segments
            try:
                f = bm.faces.new([v_top, rn[s], rn[s_next]])
                f.smooth = True
            except ValueError:
                pass

def sweep_profile(bm, path_points, profile_2d, cap_ends=True, smooth=True):
    """
    Sweeps a 2D profile curve along a 3D path of points.
    """
    if len(path_points) < 2:
        return
    
    n_pts = len(path_points)
    n_prof = len(profile_2d)
    rings = []
    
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
            try:
                f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
                f.smooth = smooth
            except ValueError:
                pass
            
    if cap_ends:
        try:
            f_start = bm.faces.new(list(reversed(rings[0])))
            f_start.smooth = False
        except ValueError:
            pass
        try:
            f_end = bm.faces.new(rings[-1])
            f_end.smooth = False
        except ValueError:
            pass

def build_staircase():
    clear_scene()
    
    N_STEPS = 24
    TOTAL_HEIGHT = 3.8
    TOTAL_ANGLE = math.radians(210)
    
    bm = bmesh.new()
    
    # --- 1. TREADS AND RISERS ---
    for i in range(N_STEPS):
        t_a = i / N_STEPS
        t_b = (i + 1.25) / N_STEPS  # Overhang / bullnose edge
        t_b_clean = (i + 1.0) / N_STEPS
        
        z_top = TOTAL_HEIGHT * (1.0 - i / N_STEPS)
        z_bot = z_top - 0.05
        z_next = TOTAL_HEIGHT * (1.0 - (i + 1) / N_STEPS)
        
        n_r = 6
        n_a = 4
        
        top_grid = []
        bot_grid = []
        
        for a_idx in range(n_a):
            frac_a = a_idx / (n_a - 1)
            t_curr = t_a + (t_b - t_a) * frac_a
            ang = t_curr * TOTAL_ANGLE
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            
            ri = r_in(t_curr)
            ro = r_out(t_curr)
            
            top_row = []
            bot_row = []
            for r_idx in range(n_r):
                frac_r = r_idx / (n_r - 1)
                r_curr = ri + (ro - ri) * frac_r
                x = r_curr * cos_a
                y = r_curr * sin_a
                top_row.append(bm.verts.new((x, y, z_top)))
                bot_row.append(bm.verts.new((x, y, z_bot)))
            top_grid.append(top_row)
            bot_grid.append(bot_row)
            
        for a in range(n_a - 1):
            for r in range(n_r - 1):
                bm.faces.new([top_grid[a][r], top_grid[a+1][r], top_grid[a+1][r+1], top_grid[a][r+1]])
                bm.faces.new([bot_grid[a][r+1], bot_grid[a+1][r+1], bot_grid[a+1][r], bot_grid[a][r]])
                
        for a in range(n_a - 1):
            bm.faces.new([bot_grid[a][0], top_grid[a][0], top_grid[a+1][0], bot_grid[a+1][0]])
            bm.faces.new([top_grid[a][n_r-1], bot_grid[a][n_r-1], bot_grid[a+1][n_r-1], top_grid[a+1][n_r-1]])
            
        for r in range(n_r - 1):
            bm.faces.new([top_grid[0][r], bot_grid[0][r], bot_grid[0][r+1], top_grid[0][r+1]])
            bm.faces.new([bot_grid[n_a-1][r], top_grid[n_a-1][r], top_grid[n_a-1][r+1], bot_grid[n_a-1][r+1]])
            
        # Riser
        ang_r = t_b_clean * TOTAL_ANGLE
        cos_ar = math.cos(ang_r)
        sin_ar = math.sin(ang_r)
        ri_r = r_in(t_b_clean)
        ro_r = r_out(t_b_clean)
        
        riser_top = []
        riser_bot = []
        for r_idx in range(n_r):
            frac_r = r_idx / (n_r - 1)
            r_curr = ri_r + (ro_r - ri_r) * frac_r
            x = r_curr * cos_ar
            y = r_curr * sin_ar
            riser_top.append(bm.verts.new((x, y, z_bot)))
            riser_bot.append(bm.verts.new((x, y, z_next)))
            
        for r in range(n_r - 1):
            bm.faces.new([riser_bot[r], riser_top[r], riser_top[r+1], riser_bot[r+1]])

    # --- 2. SOLID OUTER BASE WALL WITH RECESSED PANELS ---
    M_WALL = 80
    wall_thickness = 0.14
    outer_grid = []
    inner_grid = []
    
    for m in range(M_WALL + 1):
        t_m = m / M_WALL
        ang = t_m * TOTAL_ANGLE
        r_o_base = r_out(t_m)
        z_t = z_wall_top(t_m, TOTAL_HEIGHT)
        
        step_idx = int(t_m * N_STEPS)
        t_in_step = (t_m * N_STEPS) - step_idx
        
        z_p_bot = 0.25
        z_p_top = z_t - 0.20
        has_panel = (1 <= step_idx <= N_STEPS - 2) and (0.2 <= t_in_step <= 0.8) and (z_p_top > z_p_bot + 0.2)
        
        z_levels = [0.0, 0.18, 
                    z_p_bot if has_panel else 0.18 + (z_t - 0.18) * 0.33,
                    z_p_top if has_panel else 0.18 + (z_t - 0.18) * 0.66, 
                    z_t]
        
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        
        o_row = []
        i_row = []
        
        for j, z_val in enumerate(z_levels):
            r_o = r_o_base
            if has_panel and (j == 2 or j == 3):
                r_o -= 0.025
            
            xo = r_o * cos_a
            yo = r_o * sin_a
            xi = (r_o_base - wall_thickness) * cos_a
            yi = (r_o_base - wall_thickness) * sin_a
            
            o_row.append(bm.verts.new((xo, yo, z_val)))
            i_row.append(bm.verts.new((xi, yi, z_val)))
            
        outer_grid.append(o_row)
        inner_grid.append(i_row)
        
    for m in range(M_WALL):
        for j in range(4):
            bm.faces.new([outer_grid[m][j], outer_grid[m+1][j], outer_grid[m+1][j+1], outer_grid[m][j+1]]).smooth = True
            bm.faces.new([inner_grid[m+1][j], inner_grid[m][j], inner_grid[m][j+1], inner_grid[m+1][j+1]]).smooth = True
            
        bm.faces.new([outer_grid[m][4], inner_grid[m][4], inner_grid[m+1][4], outer_grid[m+1][4]]).smooth = True
        bm.faces.new([outer_grid[m+1][0], inner_grid[m+1][0], inner_grid[m][0], outer_grid[m][0]]).smooth = True
        
    for j in range(4):
        bm.faces.new([outer_grid[0][j+1], inner_grid[0][j+1], inner_grid[0][j], outer_grid[0][j]]).smooth = True
        bm.faces.new([outer_grid[M_WALL][j], inner_grid[M_WALL][j], inner_grid[M_WALL][j+1], outer_grid[M_WALL][j+1]]).smooth = True

    # --- 3. SOLID INNER BASE WALL ---
    M_INNER = 60
    inner_wall_o_grid = []
    inner_wall_i_grid = []
    
    for m in range(M_INNER + 1):
        t_m = m / M_INNER
        ang = t_m * TOTAL_ANGLE
        r_i = r_in(t_m)
        z_t = z_wall_top(t_m, TOTAL_HEIGHT)
        
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        
        o_row = []
        i_row = []
        z_levels = [0.0, z_t * 0.33, z_t * 0.66, z_t]
        
        for z_val in z_levels:
            xo = r_i * cos_a
            yo = r_i * sin_a
            xi = (r_i + 0.10) * cos_a
            yi = (r_i + 0.10) * sin_a
            
            o_row.append(bm.verts.new((xo, yo, z_val)))
            i_row.append(bm.verts.new((xi, yi, z_val)))
            
        inner_wall_o_grid.append(o_row)
        inner_wall_i_grid.append(i_row)
        
    for m in range(M_INNER):
        for j in range(3):
            bm.faces.new([inner_wall_o_grid[m+1][j], inner_wall_o_grid[m][j], inner_wall_o_grid[m][j+1], inner_wall_o_grid[m+1][j+1]]).smooth = True
            bm.faces.new([inner_wall_i_grid[m][j], inner_wall_i_grid[m+1][j], inner_wall_i_grid[m+1][j+1], inner_wall_i_grid[m][j+1]]).smooth = True
        bm.faces.new([inner_wall_o_grid[m][3], inner_wall_i_grid[m][3], inner_wall_i_grid[m+1][3], inner_wall_o_grid[m+1][3]]).smooth = True
        bm.faces.new([inner_wall_o_grid[m+1][0], inner_wall_i_grid[m+1][0], inner_wall_i_grid[m][0], inner_wall_o_grid[m][0]]).smooth = True
        
    for j in range(3):
        bm.faces.new([inner_wall_o_grid[0][j], inner_wall_i_grid[0][j], inner_wall_i_grid[0][j+1], inner_wall_o_grid[0][j+1]]).smooth = True
        bm.faces.new([inner_wall_o_grid[M_INNER][j+1], inner_wall_i_grid[M_INNER][j+1], inner_wall_i_grid[M_INNER][j], inner_wall_o_grid[M_INNER][j]]).smooth = True

    # --- 4. MOLDINGS (CROWN & BASEBOARD) ---
    crown_profile_2d = [
        (0.00, 0.04), (0.02, 0.04), (0.035, 0.03), (0.04, 0.015),
        (0.03, 0.00), (0.04, -0.015), (0.035, -0.03), (0.02, -0.04),
        (0.00, -0.04), (-0.015, -0.025), (-0.015, 0.0), (-0.015, 0.025)
    ]
    baseboard_profile_2d = [
        (0.00, 0.00), (0.03, 0.00), (0.035, 0.02), (0.035, 0.08),
        (0.025, 0.11), (0.015, 0.13), (0.00, 0.15), (-0.01, 0.12),
        (-0.01, 0.09), (-0.01, 0.06), (-0.01, 0.03), (-0.01, 0.01)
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
    
    n_balusters = N_STEPS * 2
    for m in range(n_balusters):
        t_m = (m + 0.5) / n_balusters
        ang = t_m * TOTAL_ANGLE
        
        r_o = r_out(t_m) - 0.06
        pos_o = Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT) + 0.02))
        add_lathe_object(bm, baluster_profile, segments=12, matrix=Matrix.Translation(pos_o))
        
        r_i = r_in(t_m) + 0.06
        pos_i = Vector((r_i * math.cos(ang), r_i * math.sin(ang), z_wall_top(t_m, TOTAL_HEIGHT) + 0.02))
        add_lathe_object(bm, baluster_profile, segments=12, matrix=Matrix.Translation(pos_i))

    # --- 6. HANDRAILS AND VOLUTE SCROLL ---
    handrail_profile_2d = [
        (0.00, 0.035), (0.018, 0.033), (0.032, 0.025), (0.038, 0.012),
        (0.036, -0.002), (0.026, -0.012), (0.032, -0.024), (0.025, -0.032),
        (0.00, -0.035), (-0.025, -0.032), (-0.032, -0.024), (-0.026, -0.012),
        (-0.036, -0.002), (-0.038, 0.012), (-0.032, 0.025), (-0.018, 0.033)
    ]
    
    outer_rail_path = []
    n_rail_pts = 64
    for k in range(n_rail_pts + 1):
        t_m = k / n_rail_pts
        ang = t_m * TOTAL_ANGLE
        r_o = r_out(t_m) - 0.06
        z_r = z_wall_top(t_m, TOTAL_HEIGHT) + 0.86
        outer_rail_path.append(Vector((r_o * math.cos(ang), r_o * math.sin(ang), z_r)))
        
    volute_center = outer_rail_path[-1]
    last_ang = TOTAL_ANGLE
    n_volute = 16
    for v in range(1, n_volute + 1):
        frac = v / n_volute
        u = frac * 1.2 * math.pi
        ang_v = last_ang + u
        r_v = 0.22 * math.exp(-0.30 * u)
        
        xv = volute_center.x + r_v * math.cos(ang_v) - 0.22 * math.cos(last_ang)
        yv = volute_center.y + r_v * math.sin(ang_v) - 0.22 * math.sin(last_ang)
        zv = volute_center.z - 0.12 * frac
        outer_rail_path.append(Vector((xv, yv, zv)))
        
    sweep_profile(bm, outer_rail_path, handrail_profile_2d, cap_ends=True, smooth=True)
    
    inner_rail_path = []
    for k in range(n_rail_pts + 1):
        t_m = k / n_rail_pts
        ang = t_m * TOTAL_ANGLE
        r_i = r_in(t_m) + 0.06
        z_r = z_wall_top(t_m, TOTAL_HEIGHT) + 0.86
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
        (0.075, 1.10), (0.085, 1.18), (0.055, 1.24), (0.025, 1.28), (0.000, 1.30)
    ]
    
    p_volute_base = Vector((volute_center.x - 0.04, volute_center.y - 0.04, 0.0))
    add_lathe_object(bm, newel_profile, segments=16, matrix=Matrix.Translation(p_volute_base))
    
    p_top_out = Vector(((r_out(0) - 0.06), 0, z_wall_top(0, TOTAL_HEIGHT)))
    add_lathe_object(bm, newel_profile, segments=16, matrix=Matrix.Translation(p_top_out) @ Matrix.Scale(0.75, 4))
    
    p_top_in = Vector(((r_in(0) + 0.06), 0, z_wall_top(0, TOTAL_HEIGHT)))
    add_lathe_object(bm, newel_profile, segments=16, matrix=Matrix.Translation(p_top_in) @ Matrix.Scale(0.75, 4))

    # --- FINAL MESH GENERATION ---
    mesh = bpy.data.meshes.new("CurvedStaircaseMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("CurvedStaircase", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    for poly in mesh.polygons:
        poly.use_smooth = True

build_staircase()