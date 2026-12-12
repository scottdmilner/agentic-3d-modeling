import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def create_trunk():
    bm = bmesh.new()
    n_rings = 58
    n_sides = 24
    height = 7.0

    def radius_func(z):
        if z < 0.6:
            r = 0.34 + 0.16 * ((0.6 - z) / 0.6) ** 2
        elif z < 2.8:
            r = 0.34 + 0.03 * ((z - 0.6) / 2.2)
        elif z < 5.2:
            r = 0.37 + 0.13 * math.sin(math.pi * (z - 2.8) / 2.4)
        else:
            r = 0.37 - 0.09 * ((z - 5.2) / 1.8)
        return max(r, 0.22)

    ring_loops = []
    for i in range(n_rings):
        z_base = (i / n_rings) * height
        z_step = ((i + 0.45) / n_rings) * height
        r_base = radius_func(z_base)
        r_ridge = r_base * 1.075

        loop_base = []
        for j in range(n_sides):
            angle = (j / n_sides) * 2 * math.pi
            x = r_base * math.cos(angle)
            y = r_base * math.sin(angle)
            v = bm.verts.new(Vector((x, y, z_base)))
            loop_base.append(v)
        ring_loops.append(loop_base)

        loop_ridge = []
        for j in range(n_sides):
            angle = (j / n_sides) * 2 * math.pi
            x = r_ridge * math.cos(angle)
            y = r_ridge * math.sin(angle)
            v = bm.verts.new(Vector((x, y, z_step)))
            loop_ridge.append(v)
        ring_loops.append(loop_ridge)

    for i in range(len(ring_loops) - 1):
        l1 = ring_loops[i]
        l2 = ring_loops[i + 1]
        for j in range(n_sides):
            j_next = (j + 1) % n_sides
            bm.faces.new([l1[j], l1[j_next], l2[j_next], l2[j]])

    bm.faces.new(ring_loops[0])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TrunkMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Trunk", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_stubs():
    bm = bmesh.new()

    random.seed(42)
    n_stubs = 80
    z_min = 2.7
    z_max = 5.4

    def radius_func(z):
        return 0.37 + 0.13 * math.sin(math.pi * (z - 2.8) / 2.4)

    for i in range(n_stubs):
        frac = i / n_stubs
        z = z_min + frac * (z_max - z_min)
        angle = i * 2.39996 + random.uniform(-0.08, 0.08)
        r_trunk = radius_func(z)

        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        radial_dir = Vector((cos_a, sin_a, 0.0))
        tangent_dir = Vector((-sin_a, cos_a, 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))

        pos = Vector((r_trunk * cos_a, r_trunk * sin_a, z))

        length = random.uniform(0.24, 0.38)
        width_base = random.uniform(0.13, 0.19)
        thickness = random.uniform(0.045, 0.075)
        tilt_up = random.uniform(0.35, 0.65)

        out_vec = (radial_dir + up_dir * tilt_up).normalized()

        v_b_l = pos - tangent_dir * (width_base * 0.5)
        v_b_r = pos + tangent_dir * (width_base * 0.5)
        v_b_top = pos + up_dir * (thickness * 1.5)

        tip_center = pos + out_vec * length
        jitter = Vector(
            (
                random.uniform(-0.015, 0.015),
                random.uniform(-0.015, 0.015),
                random.uniform(-0.015, 0.015),
            )
        )
        v_t_l = tip_center - tangent_dir * (width_base * 0.28) + jitter
        v_t_r = tip_center + tangent_dir * (width_base * 0.28) + jitter
        v_t_mid = (
            tip_center - out_vec * 0.04 + up_dir * (thickness * 0.8) + jitter
        )

        bm_v_bl = bm.verts.new(v_b_l)
        bm_v_br = bm.verts.new(v_b_r)
        bm_v_bt = bm.verts.new(v_b_top)
        bm_v_tl = bm.verts.new(v_t_l)
        bm_v_tr = bm.verts.new(v_t_r)
        bm_v_tm = bm.verts.new(v_t_mid)

        bm.faces.new([bm_v_bl, bm_v_br, bm_v_tr, bm_v_tl])
        bm.faces.new([bm_v_bl, bm_v_bt, bm_v_tm, bm_v_tl])
        bm.faces.new([bm_v_br, bm_v_tr, bm_v_tm, bm_v_bt])
        bm.faces.new([bm_v_tl, bm_v_tr, bm_v_tm])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("StubsMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Stubs", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_fan_frond_mesh():
    bm = bmesh.new()

    L_petiole = 2.3
    n_petiole_steps = 14
    n_segments = 28
    angle_spread = math.radians(165)
    R_max = 1.8
    R_split_ratio = 0.42

    pet_l, pet_r, pet_b = [], [], []
    for step in range(n_petiole_steps + 1):
        t = step / n_petiole_steps
        y = -L_petiole * (1.0 - t)
        z = -0.32 * (1.0 - t) ** 2
        w = 0.055 * (1.0 - 0.35 * t)
        depth = 0.035 * (1.0 - 0.3 * t)

        vl = bm.verts.new(Vector((-w, y, z + depth)))
        vr = bm.verts.new(Vector((w, y, z + depth)))
        vb = bm.verts.new(Vector((0, y, z)))
        pet_l.append(vl)
        pet_r.append(vr)
        pet_b.append(vb)

    for i in range(n_petiole_steps):
        bm.faces.new([pet_l[i], pet_b[i], pet_b[i + 1], pet_l[i + 1]])
        bm.faces.new([pet_b[i], pet_r[i], pet_r[i + 1], pet_b[i + 1]])

        if 2 <= i <= n_petiole_steps - 3 and i % 2 == 0:
            sp_l = bm.verts.new(pet_l[i].co + Vector((-0.035, 0.02, 0.008)))
            bm.faces.new([pet_l[i], sp_l, pet_l[i + 1]])
            sp_r = bm.verts.new(pet_r[i].co + Vector((0.035, 0.02, 0.008)))
            bm.faces.new([pet_r[i], pet_r[i + 1], sp_r])

    hastula = bm.verts.new(Vector((0, 0, 0)))
    half_angle = angle_spread / 2.0
    n_rad_steps = 3

    inner_grid = []
    for r_idx in range(n_rad_steps + 1):
        r_frac = r_idx / n_rad_steps
        row = []
        for i in range(n_segments + 1):
            ang = -half_angle + (i / n_segments) * angle_spread
            l_max = R_max * (1.0 - 0.32 * (ang / half_angle) ** 2)
            r = 0.06 + (l_max * R_split_ratio - 0.06) * r_frac

            fold_z = 0.03 * (1 if i % 2 == 0 else -1) * (1.0 - r_frac * 0.25)
            droop = -0.12 * (r / R_max) ** 2

            x = r * math.sin(ang)
            y = r * math.cos(ang)
            z = droop + fold_z

            v = bm.verts.new(Vector((x, y, z)))
            row.append(v)
        inner_grid.append(row)

    for r_idx in range(n_rad_steps):
        for i in range(n_segments):
            v1 = inner_grid[r_idx][i]
            v2 = inner_grid[r_idx][i + 1]
            v3 = inner_grid[r_idx + 1][i + 1]
            v4 = inner_grid[r_idx + 1][i]
            bm.faces.new([v1, v2, v3, v4])

    for i in range(n_segments):
        bm.faces.new([hastula, inner_grid[0][i], inner_grid[0][i + 1]])

    for i in range(n_segments):
        ang_center = -half_angle + ((i + 0.5) / n_segments) * angle_spread
        l_max = R_max * (1.0 - 0.32 * (ang_center / half_angle) ** 2)

        v_left_base = inner_grid[n_rad_steps][i]
        v_right_base = inner_grid[n_rad_steps][i + 1]

        r_mid = l_max * 0.72
        r_tip = l_max

        ang_l = -half_angle + (i / n_segments) * angle_spread
        ang_r = -half_angle + ((i + 1) / n_segments) * angle_spread

        droop_mid = -0.32 * (r_mid / R_max) ** 2.2
        droop_tip = -0.52 * (r_tip / R_max) ** 2.2

        v_mid_l = bm.verts.new(
            Vector(
                (
                    r_mid * math.sin(ang_l + 0.008),
                    r_mid * math.cos(ang_l + 0.008),
                    droop_mid + (0.02 if i % 2 == 0 else -0.02),
                )
            )
        )
        v_mid_r = bm.verts.new(
            Vector(
                (
                    r_mid * math.sin(ang_r - 0.008),
                    r_mid * math.cos(ang_r - 0.008),
                    droop_mid + (0.02 if i % 2 == 0 else -0.02),
                )
            )
        )

        v_tip = bm.verts.new(
            Vector(
                (
                    r_tip * math.sin(ang_center),
                    r_tip * math.cos(ang_center),
                    droop_tip,
                )
            )
        )

        bm.faces.new([v_left_base, v_right_base, v_mid_r, v_mid_l])
        bm.faces.new([v_mid_l, v_mid_r, v_tip])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("FanFrondBaseMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_crown(trunk_top_z=6.85):
    frond_mesh = create_fan_frond_mesh()
    frond_objs = []

    random.seed(101)

    tiers = [
        (10, math.radians(-42), math.radians(-20), 1.05, 1.15, -0.15),
        (11, math.radians(-10), math.radians(18), 0.95, 1.05, 0.0),
        (8, math.radians(28), math.radians(48), 0.85, 0.95, 0.12),
        (5, math.radians(58), math.radians(78), 0.60, 0.75, 0.22),
    ]

    for count, p_min, p_max, s_min, s_max, z_off in tiers:
        base_yaw = random.uniform(0, math.pi * 2)
        for i in range(count):
            yaw = base_yaw + (i / count) * math.pi * 2 + random.uniform(-0.1, 0.1)
            pitch = random.uniform(p_min, p_max)
            roll = random.uniform(-0.12, 0.12)
            scale = random.uniform(s_min, s_max)

            f_obj = bpy.data.objects.new("Frond", frond_mesh)
            bpy.context.collection.objects.link(f_obj)

            rot_matrix = (
                Matrix.Rotation(yaw, 4, "Z")
                @ Matrix.Rotation(pitch, 4, "X")
                @ Matrix.Rotation(roll, 4, "Y")
            )

            petiole_len = 2.3 * scale
            offset = rot_matrix @ Vector((0, petiole_len, 0))
            f_obj.location = Vector((0, 0, trunk_top_z + z_off)) + offset
            f_obj.matrix_world = (
                Matrix.Translation(f_obj.location)
                @ rot_matrix
                @ Matrix.Scale(scale, 4)
            )

            frond_objs.append(f_obj)

    return frond_objs


def main():
    clear_scene()

    trunk_obj = create_trunk()
    stubs_obj = create_stubs()
    frond_objs = build_crown(trunk_top_z=6.85)

    bpy.ops.object.select_all(action="DESELECT")

    all_objs = [trunk_obj, stubs_obj] + frond_objs
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = trunk_obj
    bpy.ops.object.join()

    final_palm = bpy.context.active_object
    final_palm.name = "PalmTree"

    for poly in final_palm.data.polygons:
        poly.use_smooth = True

    final_palm.location = (0, 0, 0)


main()
