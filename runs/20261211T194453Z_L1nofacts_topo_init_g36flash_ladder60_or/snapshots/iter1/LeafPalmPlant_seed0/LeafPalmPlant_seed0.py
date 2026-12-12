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

            p_L = get_pos(r_norm, th_L, fold_L, gap_offset=+gap, seg_idx=i)
            p_M = get_pos(r_norm, th_M, fold_M, gap_offset=0.0, seg_idx=i)
            p_R = get_pos(r_norm, th_R, fold_R, gap_offset=-gap, seg_idx=i)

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

        for m_idx in range(1, len(r_vals3) - 1):
            r_norm = r_vals3[m_idx]
            gap_outer = 0.02 * d_theta
            gap_split = 0.025 * ((r_norm - 0.72) / 0.28) * d_theta

            p_L_outer = get_pos(
                r_norm, th_L, fold_L, gap_offset=+gap_outer, seg_idx=i
            )
            p_L_inner = get_pos(
                r_norm, th_M, fold_M, gap_offset=-gap_split, seg_idx=i
            )
            p_R_inner = get_pos(
                r_norm, th_M, fold_M, gap_offset=+gap_split, seg_idx=i
            )
            p_R_outer = get_pos(
                r_norm, th_R, fold_R, gap_offset=-gap_outer, seg_idx=i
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

        # Terminal tips modeled as narrow quads to avoid triangles
        gap_outer = 0.02 * d_theta
        gap_split = 0.025 * d_theta

        p_tip_L_outer = get_pos(
            1.00, th_L + 0.08 * d_theta, fold_L * 0.5, gap_offset=+gap_outer, seg_idx=i
        )
        p_tip_L_inner = get_pos(
            1.00, th_M - 0.08 * d_theta, fold_M * 0.5, gap_offset=-gap_split, seg_idx=i
        )

        v_tip_L_outer = bm.verts.new(p_tip_L_outer)
        v_tip_L_inner = bm.verts.new(p_tip_L_inner)

        bm.faces.new((curr_L_outer, curr_L_inner, v_tip_L_inner, v_tip_L_outer))

        p_tip_R_inner = get_pos(
            1.00, th_M + 0.08 * d_theta, fold_M * 0.5, gap_offset=+gap_split, seg_idx=i
        )
        p_tip_R_outer = get_pos(
            1.00, th_R - 0.08 * d_theta, fold_R * 0.5, gap_offset=-gap_outer, seg_idx=i
        )

        v_tip_R_inner = bm.verts.new(p_tip_R_inner)
        v_tip_R_outer = bm.verts.new(p_tip_R_outer)

        bm.faces.new((curr_R_inner, curr_R_outer, v_tip_R_outer, v_tip_R_inner))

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

    # Add lateral teeth/spines along petiole margins using quads
    n_spines = 18
    for i_spine in range(n_spines):
        t_spine = 0.2 + 0.7 * (i_spine / n_spines)
        s_idx = int(t_spine * (n_steps - 1))

        for side in [+1, -1]:
            base_v = rings[s_idx][0 if side == 1 else n_cross // 2]
            base_v_next = rings[s_idx + 1][0 if side == 1 else n_cross // 2]

            spine_len = 0.012 + 0.008 * t_spine
            spine_dir = Vector((side * 1.0, -0.2, -0.1)).normalized()
            tangent_stem = (base_v_next.co - base_v.co).normalized()

            center_spine = (base_v.co + base_v_next.co) * 0.5
            spine_tip_center = center_spine + spine_dir * spine_len

            v_tip1 = bm.verts.new(spine_tip_center - tangent_stem * 0.001)
            v_tip2 = bm.verts.new(spine_tip_center + tangent_stem * 0.001)

            bm.faces.new((base_v, base_v_next, v_tip2, v_tip1))

    # Bottom end cap structured with 100% quads (quad grid cap)
    c_verts = [rings[-1][c] for c in range(n_cross)]

    center_pt = Vector((0.0, -0.85, -1.5))
    tangent = Vector((0.0, -0.85, -1.5)).normalized()
    normal = Vector((0, 0, 1))
    binormal = tangent.cross(normal).normalized()
    normal = binormal.cross(tangent).normalized()

    r_inner = 0.018 * 0.4
    in0 = bm.verts.new(center_pt + binormal * r_inner + normal * r_inner)
    in1 = bm.verts.new(center_pt - binormal * r_inner + normal * r_inner)
    in2 = bm.verts.new(center_pt - binormal * r_inner - normal * r_inner)
    in3 = bm.verts.new(center_pt + binormal * r_inner - normal * r_inner)

    bm.faces.new((in0, in1, in2, in3))

    bm.faces.new((c_verts[0], c_verts[1], in1, in0))
    bm.faces.new((c_verts[1], c_verts[2], c_verts[3], in1))
    bm.faces.new((c_verts[3], c_verts[4], in2, in1))
    bm.faces.new((c_verts[4], c_verts[5], c_verts[6], in2))
    bm.faces.new((c_verts[6], c_verts[7], in3, in2))
    bm.faces.new((c_verts[7], c_verts[8], c_verts[9], in3))
    bm.faces.new((c_verts[9], c_verts[10], in0, in3))
    bm.faces.new((c_verts[10], c_verts[11], c_verts[0], in0))

    bm.normal_update()
    return bm


def build_hastula_bmesh():
    bm = bmesh.new()

    # Clean 3D quad volume Hastula crest with continuous quad topology
    v00 = bm.verts.new(Vector((-0.025, 0.010, -0.005)))
    v01 = bm.verts.new(Vector((0.000, 0.000, -0.010)))
    v02 = bm.verts.new(Vector((0.025, 0.010, -0.005)))

    v10 = bm.verts.new(Vector((-0.035, 0.022, 0.005)))
    v11 = bm.verts.new(Vector((0.000, 0.042, 0.014)))
    v12 = bm.verts.new(Vector((0.035, 0.022, 0.005)))

    v20 = bm.verts.new(Vector((-0.045, 0.035, 0.015)))
    v21 = bm.verts.new(Vector((0.000, 0.085, 0.038)))
    v22 = bm.verts.new(Vector((0.045, 0.035, 0.015)))

    # Top surface (4 quads)
    bm.faces.new((v00, v01, v11, v10))
    bm.faces.new((v01, v02, v12, v11))
    bm.faces.new((v10, v11, v21, v20))
    bm.faces.new((v11, v12, v22, v21))

    # Bottom surface with quad offset
    offset = Vector((0.0, -0.002, -0.004))
    b00 = bm.verts.new(v00.co + offset)
    b01 = bm.verts.new(v01.co + offset)
    b02 = bm.verts.new(v02.co + offset)
    b10 = bm.verts.new(v10.co + offset)
    b11 = bm.verts.new(v11.co + offset)
    b12 = bm.verts.new(v12.co + offset)
    b20 = bm.verts.new(v20.co + offset)
    b21 = bm.verts.new(v21.co + offset)
    b22 = bm.verts.new(v22.co + offset)

    bm.faces.new((b00, b10, b11, b01))
    bm.faces.new((b01, b11, b12, b02))
    bm.faces.new((b10, b20, b21, b11))
    bm.faces.new((b11, b21, b22, b12))

    # Outer wall quads
    bm.faces.new((v00, v10, b10, b00))
    bm.faces.new((v10, v20, b20, b10))
    bm.faces.new((v20, v21, b21, b20))
    bm.faces.new((v21, v22, b22, b21))
    bm.faces.new((v22, v12, b12, b22))
    bm.faces.new((v12, v02, b02, b12))
    bm.faces.new((v02, v01, b01, b02))
    bm.faces.new((v01, v00, b00, b01))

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
