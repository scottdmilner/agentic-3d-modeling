import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def build_blade_bmesh():
    bm = bmesh.new()

    N_seg = 36
    theta_min = -1.85  # approx -106 degrees
    theta_max = 1.85  # approx +106 degrees
    d_theta = (theta_max - theta_min) / N_seg

    def get_pos(r_norm, theta, fold_sign, gap_offset=0.0, seg_idx=0):
        r_base = 0.07
        var = 0.03 * math.sin(seg_idx * 7.3)
        r_outer = (1.25 + var) * (1.0 - 0.16 * (theta / theta_max) ** 2)
        r = r_base + r_norm * (r_outer - r_base)

        th = theta + gap_offset

        x = r * math.sin(th)
        y = r * math.cos(th)

        # Graceful arching curve along length
        z_arch = 0.25 * math.sin(r_norm * math.pi * 0.72) - 0.36 * (r_norm**1.7)

        # Accordion pleating height
        z_fold = 0.075 * r_norm * (1.0 - 0.15 * r_norm) * fold_sign

        # Transverse cupping across fan width
        z_cup = -0.09 * (theta / theta_max) ** 2 * r_norm

        z = z_arch + z_fold + z_cup
        return Vector((x, y, z))

    # --- ZONE 1: Solid Base (r_norm from 0.0 to 0.45) ---
    r_vals1 = [0.0, 0.08, 0.18, 0.30, 0.45]
    v_grid1 = []

    for m, r_norm in enumerate(r_vals1):
        row = []
        for k in range(2 * N_seg + 1):
            th = theta_min + k * (d_theta / 2.0)
            fold_sign = 1.0 if (k % 2 == 0) else -1.0
            seg_i = min(k // 2, N_seg - 1)
            pos = get_pos(r_norm, th, fold_sign, seg_idx=seg_i)
            v = bm.verts.new(pos)
            row.append(v)
        v_grid1.append(row)

    for m in range(len(r_vals1) - 1):
        for k in range(2 * N_seg):
            v1 = v_grid1[m][k]
            v2 = v_grid1[m][k + 1]
            v3 = v_grid1[m + 1][k + 1]
            v4 = v_grid1[m + 1][k]
            bm.faces.new((v1, v2, v3, v4))

    # --- ZONE 2: Segmented Mid-Blade (r_norm from 0.45 to 0.72) ---
    r_vals2 = [0.45, 0.54, 0.63, 0.72]
    v_grid2 = {}

    for i in range(N_seg):
        v_grid2[(i, 0, 0)] = v_grid1[-1][2 * i]
        v_grid2[(i, 0, 1)] = v_grid1[-1][2 * i + 1]
        v_grid2[(i, 0, 2)] = v_grid1[-1][2 * i + 2]

        th_L = theta_min + (2 * i) * (d_theta / 2.0)
        th_M = theta_min + (2 * i + 1) * (d_theta / 2.0)
        th_R = theta_min + (2 * i + 2) * (d_theta / 2.0)

        fold_L = 1.0 if ((2 * i) % 2 == 0) else -1.0
        fold_M = 1.0 if ((2 * i + 1) % 2 == 0) else -1.0
        fold_R = 1.0 if ((2 * i + 2) % 2 == 0) else -1.0

        for m_idx in range(1, len(r_vals2)):
            r_norm = r_vals2[m_idx]
            gap = 0.02 * ((r_norm - 0.45) / 0.27) * d_theta

            p_L = get_pos(
                r_norm, th_L, fold_L, gap_offset=+gap, seg_idx=i
            )
            p_M = get_pos(
                r_norm, th_M, fold_M, gap_offset=0.0, seg_idx=i
            )
            p_R = get_pos(
                r_norm, th_R, fold_R, gap_offset=-gap, seg_idx=i
            )

            v_grid2[(i, m_idx, 0)] = bm.verts.new(p_L)
            v_grid2[(i, m_idx, 1)] = bm.verts.new(p_M)
            v_grid2[(i, m_idx, 2)] = bm.verts.new(p_R)

        for m_idx in range(len(r_vals2) - 1):
            bm.faces.new(
                (
                    v_grid2[(i, m_idx, 0)],
                    v_grid2[(i, m_idx, 1)],
                    v_grid2[(i, m_idx + 1, 1)],
                    v_grid2[(i, m_idx + 1, 0)],
                )
            )
            bm.faces.new(
                (
                    v_grid2[(i, m_idx, 1)],
                    v_grid2[(i, m_idx, 2)],
                    v_grid2[(i, m_idx + 1, 2)],
                    v_grid2[(i, m_idx + 1, 1)],
                )
            )

    # --- ZONE 3: Split Bifid Tips (r_norm from 0.72 to 1.00) ---
    # Formed purely with quad topology (tapered quad prongs at tips)
    r_vals3 = [0.72, 0.81, 0.90, 1.00]

    for i in range(N_seg):
        th_L = theta_min + (2 * i) * (d_theta / 2.0)
        th_M = theta_min + (2 * i + 1) * (d_theta / 2.0)
        th_R = theta_min + (2 * i + 2) * (d_theta / 2.0)

        fold_L = 1.0 if ((2 * i) % 2 == 0) else -1.0
        fold_M = 1.0 if ((2 * i + 1) % 2 == 0) else -1.0
        fold_R = 1.0 if ((2 * i + 2) % 2 == 0) else -1.0

        curr_L_outer = v_grid2[(i, len(r_vals2) - 1, 0)]
        curr_L_inner = v_grid2[(i, len(r_vals2) - 1, 1)]
        curr_R_inner = v_grid2[(i, len(r_vals2) - 1, 1)]
        curr_R_outer = v_grid2[(i, len(r_vals2) - 1, 2)]

        for m_idx in range(1, len(r_vals3)):
            r_norm = r_vals3[m_idx]
            gap_outer = 0.02 * d_theta
            gap_split = 0.03 * ((r_norm - 0.72) / 0.28) * d_theta

            if m_idx == len(r_vals3) - 1:
                th_L_out = th_L + 0.12 * d_theta
                th_L_in = th_M - gap_split
                th_R_in = th_M + gap_split
                th_R_out = th_R - 0.12 * d_theta
            else:
                th_L_out = th_L + gap_outer
                th_L_in = th_M - gap_split
                th_R_in = th_M + gap_split
                th_R_out = th_R - gap_outer

            p_L_outer = get_pos(
                r_norm, th_L_out, fold_L, gap_offset=0.0, seg_idx=i
            )
            p_L_inner = get_pos(
                r_norm, th_L_in, fold_M, gap_offset=0.0, seg_idx=i
            )
            p_R_inner = get_pos(
                r_norm, th_R_in, fold_M, gap_offset=0.0, seg_idx=i
            )
            p_R_outer = get_pos(
                r_norm, th_R_out, fold_R, gap_offset=0.0, seg_idx=i
            )

            next_L_outer = bm.verts.new(p_L_outer)
            next_L_inner = bm.verts.new(p_L_inner)
            next_R_inner = bm.verts.new(p_R_inner)
            next_R_outer = bm.verts.new(p_R_outer)

            bm.faces.new(
                (curr_L_outer, curr_L_inner, next_L_inner, next_L_outer)
            )
            bm.faces.new(
                (curr_R_inner, curr_R_outer, next_R_outer, next_R_inner)
            )

            curr_L_outer = next_L_outer
            curr_L_inner = next_L_inner
            curr_R_inner = next_R_inner
            curr_R_outer = next_R_outer

    bm.normal_update()
    return bm


def build_petiole_bmesh():
    bm = bmesh.new()

    n_steps = 35
    n_cross = 12
    rings = []

    for s in range(n_steps):
        t = s / (n_steps - 1)

        cy = -0.85 * (t**1.3)
        cz = -1.5 * t
        cx = 0.0
        center = Vector((cx, cy, cz))

        if s < n_steps - 1:
            t_next = (s + 1) / (n_steps - 1)
            next_c = Vector((0.0, -0.85 * (t_next**1.3), -1.5 * t_next))
            tangent = (next_c - center).normalized()
        else:
            tangent = Vector((0.0, -0.85, -1.5)).normalized()

        normal = Vector((0, 0, 1))
        binormal = tangent.cross(normal).normalized()
        normal = binormal.cross(tangent).normalized()

        r_base = 0.016 + 0.022 * t

        ring_verts = []
        for c in range(n_cross):
            angle = (2.0 * math.pi * c) / n_cross
            r_factor = 1.0
            if math.pi * 0.25 <= angle <= math.pi * 0.75:
                r_factor = 0.7 + 0.3 * math.cos((angle - math.pi * 0.5) * 2)

            rx = r_base * math.cos(angle) * r_factor
            ry = r_base * math.sin(angle) * r_factor

            p = center + binormal * rx + normal * ry
            v = bm.verts.new(p)
            ring_verts.append(v)

        rings.append(ring_verts)

    for s in range(n_steps - 1):
        for c in range(n_cross):
            c_next = (c + 1) % n_cross
            v1 = rings[s][c]
            v2 = rings[s][c_next]
            v3 = rings[s + 1][c_next]
            v4 = rings[s + 1][c]
            bm.faces.new((v1, v2, v3, v4))

    # Lateral teeth/spines modeled cleanly as quad faces
    n_spines = 18
    for i_spine in range(n_spines):
        t_spine = 0.2 + 0.7 * (i_spine / n_spines)
        s_idx = int(t_spine * (n_steps - 1))

        for side in [+1, -1]:
            c_idx = 0 if side == 1 else n_cross // 2

            base_v1 = rings[s_idx][c_idx]
            base_v2 = rings[s_idx + 1][c_idx]

            spine_len = 0.012 + 0.008 * t_spine
            spine_dir = Vector((side * 1.0, -0.2, -0.1)).normalized()

            tip_v1_pos = base_v1.co + spine_dir * spine_len
            tip_v2_pos = base_v2.co + spine_dir * (spine_len * 0.35)

            v_tip1 = bm.verts.new(tip_v1_pos)
            v_tip2 = bm.verts.new(tip_v2_pos)

            bm.faces.new((base_v1, base_v2, v_tip2, v_tip1))

    # Quad cap for bottom end of petiole (zero n-gons / triangles)
    cap_ring = rings[-1]
    for i in range(5):
        v1 = cap_ring[i]
        v2 = cap_ring[i + 1]
        v3 = cap_ring[10 - i]
        v4 = cap_ring[11 - i]
        bm.faces.new((v4, v3, v2, v1))

    bm.normal_update()
    return bm


def build_hastula_bmesh():
    bm = bmesh.new()

    # 3x3 quad grid structure (4x4 vertices) for a smooth hastula crest
    n_rows = 4
    n_cols = 4
    v_grid = []

    for r in range(n_rows):
        tr = r / (n_rows - 1)
        y = 0.01 + 0.075 * tr
        z = -0.005 + 0.045 * tr * (1.0 - 0.2 * tr)

        row_verts = []
        for c in range(n_cols):
            tc = (c / (n_cols - 1)) * 2.0 - 1.0  # -1 to 1 range

            # Taper width towards apex crest
            w = 0.045 * (1.0 - 0.75 * tr)
            x = tc * w

            z_arch = z + 0.008 * math.cos(tc * math.pi * 0.5) * (1.0 - 0.5 * tr)

            v = bm.verts.new(Vector((x, y, z_arch)))
            row_verts.append(v)
        v_grid.append(row_verts)

    for r in range(n_rows - 1):
        for c in range(n_cols - 1):
            v1 = v_grid[r][c]
            v2 = v_grid[r][c + 1]
            v3 = v_grid[r + 1][c + 1]
            v4 = v_grid[r + 1][c]
            bm.faces.new((v1, v2, v3, v4))

    bm.normal_update()
    return bm


def main():
    clear_scene()

    # 1. Create Blade Object
    blade_bm = build_blade_bmesh()
    blade_mesh = bpy.data.meshes.new("BladeMesh")
    blade_bm.to_mesh(blade_mesh)
    blade_bm.free()
    blade_obj = bpy.data.objects.new("Blade", blade_mesh)
    bpy.context.collection.objects.link(blade_obj)

    # Apply Solidify modifier to Blade
    mod = blade_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod.thickness = 0.0025
    mod.offset = 0.0
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # 2. Create Petiole Object
    petiole_bm = build_petiole_bmesh()
    petiole_mesh = bpy.data.meshes.new("PetioleMesh")
    petiole_bm.to_mesh(petiole_mesh)
    petiole_bm.free()
    petiole_obj = bpy.data.objects.new("Petiole", petiole_mesh)
    bpy.context.collection.objects.link(petiole_obj)

    # 3. Create Hastula Object
    hastula_bm = build_hastula_bmesh()
    hastula_mesh = bpy.data.meshes.new("HastulaMesh")
    hastula_bm.to_mesh(hastula_mesh)
    hastula_bm.free()
    hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
    bpy.context.collection.objects.link(hastula_obj)

    # 4. Join components into one final object
    bpy.ops.object.select_all(action="DESELECT")
    blade_obj.select_set(True)
    petiole_obj.select_set(True)
    hastula_obj.select_set(True)

    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()

    final_obj = blade_obj
    final_obj.name = "Fan_Palm_Leaf"

    # 5. Apply smooth shading
    bpy.ops.object.shade_smooth()

    # 6. Adjust orientation for optimal display
    final_obj.rotation_euler = (math.radians(18), 0.0, math.radians(-10))


main()
