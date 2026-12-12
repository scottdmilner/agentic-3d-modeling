import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def cap_ring_quads(bm, ring_verts, reverse=False):
    n = len(ring_verts)
    if n != 8:
        return
    center = sum((v.co for v in ring_verts), Vector((0, 0, 0))) / float(n)
    
    inner_verts = []
    for i in range(4):
        v_a = ring_verts[i * 2].co
        v_b = ring_verts[i * 2 + 1].co
        mid = (v_a + v_b) * 0.5
        p_inner = center + (mid - center) * 0.4
        iv = bm.verts.new(p_inner)
        inner_verts.append(iv)

    faces_indices = [
        [ring_verts[0], ring_verts[1], inner_verts[1], inner_verts[0]],
        [ring_verts[2], ring_verts[3], inner_verts[2], inner_verts[1]],
        [ring_verts[4], ring_verts[5], inner_verts[3], inner_verts[2]],
        [ring_verts[6], ring_verts[7], inner_verts[0], inner_verts[3]],
        [inner_verts[0], inner_verts[1], inner_verts[2], inner_verts[3]]
    ]

    for f_verts in faces_indices:
        if reverse:
            f = bm.faces.new(list(reversed(f_verts)))
        else:
            f = bm.faces.new(f_verts)
        f.smooth = True

def add_tube(bm, points, radii, sides=8, cap_bottom=True, cap_top=True):
    n_pts = len(points)
    if n_pts < 2:
        return []

    if isinstance(radii, (int, float)):
        radii = [float(radii)] * n_pts

    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i+1] - points[i-1]).normalized()
        tangents.append(t)

    normals = []
    binormals = []

    t0 = tangents[0]
    up = Vector((0, 0, 1))
    if abs(t0.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    n0 = t0.cross(up).normalized()
    b0 = t0.cross(n0).normalized()
    normals.append(n0)
    binormals.append(b0)

    for i in range(1, n_pts):
        t_curr = tangents[i]
        n_prev = normals[-1]
        n_curr = (n_prev - t_curr * t_curr.dot(n_prev)).normalized()
        b_curr = t_curr.cross(n_curr).normalized()
        normals.append(n_curr)
        binormals.append(b_curr)

    rings = []
    for i in range(n_pts):
        p = points[i]
        r = radii[i]
        n_vec = normals[i]
        b_vec = binormals[i]

        ring = []
        for j in range(sides):
            theta = 2.0 * math.pi * j / sides
            v_pos = p + r * (math.cos(theta) * n_vec + math.sin(theta) * b_vec)
            v = bm.verts.new(v_pos)
            ring.append(v)
        rings.append(ring)

    for i in range(n_pts - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(sides):
            j_next = (j + 1) % sides
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = True

    if cap_bottom and sides == 8:
        cap_ring_quads(bm, rings[0], reverse=True)
    if cap_top and sides == 8:
        cap_ring_quads(bm, rings[-1], reverse=False)

    return rings

def add_leaf(bm, transform_mat, length=0.4, max_width=0.16, arch=0.06, fold=0.03):
    rows = 10
    cols = 6
    grid = []
    
    for r in range(rows + 1):
        tr = r / float(rows)
        if tr < 0.2:
            t_pet = tr / 0.2
            w = 0.015 + 0.01 * t_pet
            y = length * tr
            z_arch = 0.0
        else:
            tb = max(0.0, min(1.0, (tr - 0.2) / 0.8))
            sin_tb = max(0.0, math.sin(math.pi * tb))
            w = 0.025 + max_width * (sin_tb ** 0.7) * (1.0 - 0.2 * tb)
            y = length * tr
            z_arch = arch * math.sin(math.pi * tb) - 0.1 * length * (tb ** 2)

        row_verts = []
        for c in range(cols + 1):
            tc = (c / float(cols)) * 2.0 - 1.0
            x = tc * w * 0.5

            if tr < 0.2:
                z = z_arch - 0.003 * (1.0 - tc**2)
            else:
                tb = max(0.0, min(1.0, (tr - 0.2) / 0.8))
                z_fold = fold * (1.0 - (abs(tc) ** 1.5)) * math.sin(math.pi * tb)
                z = z_arch + z_fold

            p_local = Vector((x, y, z))
            p_world = transform_mat @ p_local
            v = bm.verts.new(p_world)
            row_verts.append(v)
        grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new([grid[r][c], grid[r][c+1], grid[r+1][c+1], grid[r+1][c]])
            f.smooth = True

    # Underside midrib vein stem for realism
    midrib_pts = []
    midrib_radii = []
    for r in range(rows + 1):
        tr = r / float(rows)
        center_v = grid[r][cols // 2]
        r_vein = 0.005 * (1.0 - 0.7 * tr) + 0.001
        p_vein = center_v.co - (transform_mat.to_3x3() @ Vector((0, 0, r_vein * 0.7)))
        midrib_pts.append(p_vein)
        midrib_radii.append(r_vein)
    add_tube(bm, midrib_pts, midrib_radii, sides=8, cap_bottom=True, cap_top=True)

def add_flower(bm, transform_mat, scale=1.0):
    s_mat = Matrix.Diagonal((scale, scale, scale, 1.0))
    mat = transform_mat @ s_mat

    # Receptacle / Calyx
    calyx_pts = [mat @ Vector((0, -0.01, 0)), mat @ Vector((0, 0.005, 0)), mat @ Vector((0, 0.015, 0))]
    add_tube(bm, calyx_pts, [0.005, 0.008, 0.01], sides=8, cap_bottom=True, cap_top=False)

    num_petals = 5
    petal_len = 0.045
    petal_width = 0.026

    for i in range(num_petals):
        p_angle = (2.0 * math.pi * i / num_petals) + random.uniform(-0.05, 0.05)
        rot_y = Matrix.Rotation(p_angle, 4, 'Y')
        rot_x = Matrix.Rotation(math.radians(65 + random.uniform(-5, 5)), 4, 'X')
        petal_mat = mat @ rot_y @ rot_x

        rows, cols = 4, 4
        p_grid = []
        for r in range(rows + 1):
            tr = r / float(rows)
            sin_tr = max(0.0, math.sin(math.pi * tr))
            w = petal_width * (sin_tr ** 0.6)
            if tr < 0.15:
                w *= (tr / 0.15)

            y_p = petal_len * tr
            z_p = 0.008 * math.sin(math.pi * tr) - 0.004 * (tr ** 2)

            row_v = []
            for c in range(cols + 1):
                tc = (c / float(cols)) * 2.0 - 1.0
                x_p = tc * w * 0.5
                z_cup = z_p - 0.003 * (1.0 - tc**2) * math.sin(math.pi * tr)
                p_loc = Vector((x_p, y_p, z_cup))
                v = bm.verts.new(petal_mat @ p_loc)
                row_v.append(v)
            p_grid.append(row_v)

        for r in range(rows):
            for c in range(cols):
                f = bm.faces.new([p_grid[r][c], p_grid[r][c+1], p_grid[r+1][c+1], p_grid[r+1][c]])
                f.smooth = True

    # Pistil
    pistil_pts = [mat @ Vector((0, 0.005, 0)), mat @ Vector((0, 0.025, 0))]
    add_tube(bm, pistil_pts, [0.002, 0.0015], sides=8, cap_bottom=False, cap_top=True)

    # Stamens
    num_stamens = 5
    for j in range(num_stamens):
        s_angle = (2.0 * math.pi * j / num_stamens) + 0.3
        stamen_r = 0.005
        stamen_base = mat @ Vector((stamen_r * math.cos(s_angle), 0.01, stamen_r * math.sin(s_angle)))
        stamen_tip = mat @ Vector((stamen_r * 1.4 * math.cos(s_angle), 0.022, stamen_r * 1.4 * math.sin(s_angle)))
        add_tube(bm, [stamen_base, stamen_tip], [0.001, 0.0008], sides=8, cap_bottom=False, cap_top=True)

def add_bud(bm, transform_mat, scale=1.0):
    s_mat = Matrix.Diagonal((scale, scale, scale, 1.0))
    mat = transform_mat @ s_mat

    rows, cols = 5, 8
    bud_grid = []

    for r in range(rows + 1):
        tr = r / float(rows)
        sin_tr = max(0.0, math.sin(math.pi * tr))
        rad = 0.01 * sin_tr * (1.0 - 0.6 * tr) + 0.002
        y = 0.03 * tr

        row_v = []
        for c in range(cols):
            theta = 2.0 * math.pi * c / cols
            x = rad * math.cos(theta)
            z = rad * math.sin(theta)
            v = bm.verts.new(mat @ Vector((x, y, z)))
            row_v.append(v)
        bud_grid.append(row_v)

    for r in range(rows):
        for c in range(cols):
            c_next = (c + 1) % cols
            f = bm.faces.new([bud_grid[r][c], bud_grid[r][c_next], bud_grid[r+1][c_next], bud_grid[r+1][c]])
            f.smooth = True

    cap_ring_quads(bm, bud_grid[-1], reverse=False)
    cap_ring_quads(bm, bud_grid[0], reverse=True)

def make_frame(pos, direction, up_hint=Vector((0, 0, 1))):
    dir_norm = direction.normalized()
    if abs(dir_norm.dot(up_hint)) > 0.9:
        up_hint = Vector((1, 0, 0))
    x_axis = dir_norm.cross(up_hint).normalized()
    z_axis = x_axis.cross(dir_norm).normalized()

    mat = Matrix.Identity(4)
    mat.col[0] = x_axis.to_4d()
    mat.col[1] = dir_norm.to_4d()
    mat.col[2] = z_axis.to_4d()
    mat.col[3] = pos.to_4d()
    mat.col[0].w = 0.0
    mat.col[1].w = 0.0
    mat.col[2].w = 0.0
    mat.col[3].w = 1.0
    return mat

def build_plant():
    random.seed(42)
    clear_scene()

    bm = bmesh.new()

    # 1. Branching Leaf Stalks with broad leaves
    num_leaf_stalks = 8
    for i in range(num_leaf_stalks):
        base_angle = (2.0 * math.pi * i / num_leaf_stalks) + random.uniform(-0.15, 0.15)
        dir_xy = Vector((math.cos(base_angle), math.sin(base_angle), 0.0))

        stalk_len = random.uniform(0.55, 0.75)
        num_pts = 12
        pts = []
        radii = []

        start_p = Vector((0.02 * math.cos(base_angle), 0.02 * math.sin(base_angle), 0.02))
        for k in range(num_pts):
            t = k / float(num_pts - 1)
            tilt = math.radians(30 + 35 * t)
            p_dir = Vector((dir_xy.x * math.sin(tilt), dir_xy.y * math.sin(tilt), math.cos(tilt)))
            p = start_p + p_dir * (stalk_len * t)
            p.z -= 0.08 * (t ** 2) * stalk_len
            pts.append(p)

            r_stem = 0.018 * (1.0 - 0.6 * t) + 0.003
            radii.append(r_stem)

        add_tube(bm, pts, radii, sides=8, cap_bottom=True, cap_top=True)

        num_leaves = random.randint(4, 5)
        for L in range(num_leaves):
            t_node = 0.2 + 0.75 * (L / float(num_leaves))
            idx = int(t_node * (num_pts - 1))
            node_pos = pts[idx]

            tangent = (pts[min(idx+1, num_pts-1)] - pts[max(idx-1, 0)]).normalized()
            side_sign = 1.0 if (L % 2 == 0) else -1.0
            side_vec = tangent.cross(Vector((0, 0, 1))).normalized() * side_sign
            leaf_dir = (tangent * 0.3 + side_vec * 0.8 + Vector((0, 0, 0.2))).normalized()

            frame = make_frame(node_pos, leaf_dir, up_hint=Vector((0, 0, 1)))

            leaf_scale = (1.0 - 0.35 * t_node) * random.uniform(0.85, 1.1)
            l_length = 0.38 * leaf_scale
            l_width = 0.16 * leaf_scale

            add_leaf(bm, frame, length=l_length, max_width=l_width, arch=0.06*leaf_scale, fold=0.03*leaf_scale)

    # 2. Basal Cluster Leaves (dense lower foliage)
    num_basal = 10
    for b in range(num_basal):
        b_angle = (2.0 * math.pi * b / num_basal) + random.uniform(-0.2, 0.2)
        b_dir = Vector((math.cos(b_angle), math.sin(b_angle), 0.2)).normalized()
        b_pos = Vector((0.015 * math.cos(b_angle), 0.015 * math.sin(b_angle), 0.01))
        b_frame = make_frame(b_pos, b_dir)
        add_leaf(bm, b_frame, length=0.32, max_width=0.14, arch=0.05, fold=0.03)

    # 3. Tall Flower Stalks (Inflorescences rising high above leaves)
    num_flower_stalks = 5
    for f in range(num_flower_stalks):
        f_angle = (2.0 * math.pi * f / num_flower_stalks) + random.uniform(-0.2, 0.2) + 0.2
        dir_f = Vector((math.cos(f_angle), math.sin(f_angle), 0.0))

        stalk_h = random.uniform(0.9, 1.15)
        num_f_pts = 14
        f_pts = []
        f_radii = []

        f_start = Vector((0.015 * math.cos(f_angle), 0.015 * math.sin(f_angle), 0.03))
        for k in range(num_f_pts):
            t = k / float(num_f_pts - 1)
            s_curve = math.sin(math.pi * t) * 0.06
            p = f_start + Vector((dir_f.x * s_curve, dir_f.y * s_curve, stalk_h * t))
            f_pts.append(p)

            r_fstem = 0.016 * (1.0 - 0.65 * t) + 0.0025
            f_radii.append(r_fstem)

        add_tube(bm, f_pts, f_radii, sides=8, cap_bottom=True, cap_top=True)

        # Flower branches near upper stem
        num_branches = random.randint(4, 6)
        for B in range(num_branches):
            t_b = 0.55 + 0.42 * (B / float(num_branches))
            idx = int(t_b * (num_f_pts - 1))
            b_pos = f_pts[idx]

            branch_angle = (2.0 * math.pi * B / num_branches) + random.uniform(-0.2, 0.2)
            out_dir = Vector((math.cos(branch_angle), math.sin(branch_angle), random.uniform(0.4, 0.8))).normalized()

            pedicel_len = random.uniform(0.1, 0.18)
            ped_pts = [b_pos, b_pos + out_dir * (pedicel_len * 0.5), b_pos + out_dir * pedicel_len + Vector((0, 0, -0.01))]
            add_tube(bm, ped_pts, [0.004, 0.003, 0.002], sides=8, cap_bottom=False, cap_top=True)

            flower_end = ped_pts[-1]
            flower_dir = (ped_pts[-1] - ped_pts[-2]).normalized()
            fl_frame = make_frame(flower_end, flower_dir)

            if random.random() < 0.75:
                add_flower(bm, fl_frame, scale=random.uniform(0.85, 1.15))
            else:
                add_bud(bm, fl_frame, scale=random.uniform(0.9, 1.2))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("FloweringPlant_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FloweringPlant", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

build_plant()