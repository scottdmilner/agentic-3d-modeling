import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def cap_ring(bm, ring_verts, reverse=False):
    if len(ring_verts) != 8:
        return
    center = Vector((0, 0, 0))
    for v in ring_verts:
        center += v.co
    center /= 8.0

    inner_verts = []
    for i in range(4):
        v_a = ring_verts[i * 2].co
        v_b = ring_verts[i * 2 + 1].co
        p_inner = center + ((v_a + v_b) * 0.5 - center) * 0.35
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

def add_tube(bm, points, radii, sides=8, close_bottom=True, close_top=True):
    n_pts = len(points)
    if n_pts < 2:
        return []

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
        t_prev = tangents[i-1]
        t_curr = tangents[i]
        axis = t_prev.cross(t_curr)
        if axis.length > 1e-6:
            axis.normalize()
            dot_val = max(-1.0, min(1.0, t_prev.dot(t_curr)))
            angle = math.acos(dot_val)
            q = Quaternion(axis, angle)
            n_curr = q @ normals[-1]
        else:
            n_curr = normals[-1].copy()

        n_curr = (n_curr - t_curr * t_curr.dot(n_curr)).normalized()
        b_curr = t_curr.cross(n_curr).normalized()
        normals.append(n_curr)
        binormals.append(b_curr)

    rings = []
    for i in range(n_pts):
        p = points[i]
        r = radii[i] if isinstance(radii, list) else radii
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

    if close_bottom and sides == 8:
        cap_ring(bm, rings[0], reverse=True)
    if close_top and sides == 8:
        cap_ring(bm, rings[-1], reverse=False)

    return rings

def add_quad_cube(bm, transform_mat):
    v_locs = [
        Vector((-1, -1, -1)), Vector((1, -1, -1)), Vector((1, 1, -1)), Vector((-1, 1, -1)),
        Vector((-1, -1,  1)), Vector((1, -1,  1)), Vector((1, 1,  1)), Vector((-1, 1,  1))
    ]
    verts = [bm.verts.new(transform_mat @ v) for v in v_locs]
    faces_indices = [
        [0, 1, 2, 3], [4, 7, 6, 5],
        [0, 4, 5, 1], [1, 5, 6, 2],
        [2, 6, 7, 3], [3, 7, 4, 0]
    ]
    for fi in faces_indices:
        f = bm.faces.new([verts[i] for i in fi])
        f.smooth = True

def add_leaf(bm, transform_mat, length=0.45, max_width=0.18, arch=0.08, fold=0.04, rows=12, cols=6):
    grid = []
    for r in range(rows + 1):
        tr = r / float(rows)
        if tr < 0.18:
            t_pet = tr / 0.18
            w = 0.012 + 0.008 * t_pet
            y = length * tr
            z_base = 0.0
        else:
            tb = (tr - 0.18) / 0.82
            w = (0.02 + max_width * (math.sin(math.pi * tb**0.65)**0.8) * (1.0 - 0.15 * tb))
            y = length * tr
            z_base = arch * math.sin(math.pi * tb**0.8) - 0.12 * length * (tb ** 2.2)

        row_verts = []
        for c in range(cols + 1):
            tc = (c / float(cols)) * 2.0 - 1.0
            x = tc * w * 0.5

            if tr < 0.18:
                z = z_base - 0.006 * (1.0 - tc**2)
            else:
                tb = (tr - 0.18) / 0.82
                z_fold = fold * (1.0 - abs(tc)**1.6) * math.sin(math.pi * tb)
                z = z_base + z_fold

            p_local = Vector((x, y, z))
            p_world = transform_mat @ p_local
            v = bm.verts.new(p_world)
            row_verts.append(v)
        grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new([grid[r][c], grid[r][c+1], grid[r+1][c+1], grid[r+1][c]])
            f.smooth = True

    # Underside midrib vein stem
    midrib_pts = []
    midrib_radii = []
    for r in range(rows + 1):
        tr = r / float(rows)
        center_v = grid[r][cols // 2]
        r_vein = 0.006 * (1.0 - 0.7 * tr) + 0.001
        p_vein = center_v.co - (transform_mat.to_3x3() @ Vector((0, 0, r_vein * 0.8)))
        midrib_pts.append(p_vein)
        midrib_radii.append(r_vein)
    add_tube(bm, midrib_pts, midrib_radii, sides=8, close_bottom=True, close_top=True)

def add_flower(bm, transform_mat, scale=1.0):
    s_mat = Matrix.Diagonal((scale, scale, scale, 1.0))
    mat = transform_mat @ s_mat

    # Receptacle / Calyx
    calyx_pts = [mat @ Vector((0, -0.012, 0)), mat @ Vector((0, 0.008, 0)), mat @ Vector((0, 0.02, 0))]
    add_tube(bm, calyx_pts, [0.006, 0.009, 0.012], sides=8, close_bottom=True, close_top=False)

    num_petals = 5
    petal_len = 0.05
    petal_width = 0.03

    for i in range(num_petals):
        p_angle = (2.0 * math.pi * i / num_petals) + random.uniform(-0.08, 0.08)
        rot_y = Matrix.Rotation(p_angle, 4, 'Y')
        rot_x = Matrix.Rotation(math.radians(60 + random.uniform(-6, 6)), 4, 'X')
        petal_mat = mat @ rot_y @ rot_x

        rows, cols = 5, 4
        p_grid = []
        for r in range(rows + 1):
            tr = r / float(rows)
            w = petal_width * (math.sin(math.pi * tr**0.6)**0.75)
            if tr < 0.15:
                w *= (tr / 0.15)

            y_p = petal_len * tr
            z_p = 0.01 * math.sin(math.pi * tr) - 0.006 * (tr ** 2)

            row_v = []
            for c in range(cols + 1):
                tc = (c / float(cols)) * 2.0 - 1.0
                x_p = tc * w * 0.5
                z_cup = z_p - 0.004 * (1.0 - tc**2) * math.sin(math.pi * tr)
                p_loc = Vector((x_p, y_p, z_cup))
                v = bm.verts.new(petal_mat @ p_loc)
                row_v.append(v)
            p_grid.append(row_v)

        for r in range(rows):
            for c in range(cols):
                f = bm.faces.new([p_grid[r][c], p_grid[r][c+1], p_grid[r+1][c+1], p_grid[r+1][c]])
                f.smooth = True

    # Pistil
    pistil_pts = [mat @ Vector((0, 0.008, 0)), mat @ Vector((0, 0.03, 0))]
    add_tube(bm, pistil_pts, [0.0025, 0.002], sides=8, close_bottom=False, close_top=True)

    # Stamens with Anthers
    num_stamens = 6
    for j in range(num_stamens):
        s_angle = (2.0 * math.pi * j / num_stamens) + 0.2
        stamen_r = 0.006
        stamen_base = mat @ Vector((stamen_r * math.cos(s_angle), 0.012, stamen_r * math.sin(s_angle)))
        stamen_tip = mat @ Vector((stamen_r * 1.5 * math.cos(s_angle), 0.026, stamen_r * 1.5 * math.sin(s_angle)))

        add_tube(bm, [stamen_base, stamen_tip], [0.001, 0.0008], sides=8, close_bottom=False, close_top=False)

        anther_pos = stamen_tip + (stamen_tip - stamen_base).normalized() * 0.002
        anther_mat = Matrix.Translation(anther_pos) @ Matrix.Scale(0.002, 4)
        add_quad_cube(bm, anther_mat)

def add_bud(bm, transform_mat, scale=1.0):
    s_mat = Matrix.Diagonal((scale, scale, scale, 1.0))
    mat = transform_mat @ s_mat

    rows, cols = 5, 8
    bud_grid = []

    for r in range(rows + 1):
        tr = r / float(rows)
        rad = 0.012 * math.sin(math.pi * tr**0.6) * (1.0 - 0.75 * tr)
        if tr < 0.1:
            rad = 0.004 + rad
        y = 0.035 * tr

        row_v = []
        for c in range(cols):
            theta = 2.0 * math.pi * c / cols
            x = rad * math.cos(theta)
            z = rad * math.sin(theta)
            v = bm.verts.new(mat @ Vector((x, y, z)))
            row_v.append(v)
        bud_grid.append(row_v)

    for r in range(rows - 1):
        for c in range(cols):
            c_next = (c + 1) % cols
            f = bm.faces.new([bud_grid[r][c], bud_grid[r][c_next], bud_grid[r+1][c_next], bud_grid[r+1][c]])
            f.smooth = True

    cap_ring(bm, bud_grid[-1], reverse=False)
    cap_ring(bm, bud_grid[0], reverse=True)

def make_frame(pos, direction, up_hint=Vector((0, 0, 1))):
    dir_norm = direction.normalized()
    if abs(dir_norm.dot(up_hint)) > 0.92:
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
    random.seed(101)
    clear_scene()

    bm = bmesh.new()

    # 1. Main Basal Leaf Stalks
    num_leaf_stalks = 7
    for i in range(num_leaf_stalks):
        base_angle = (2.0 * math.pi * i / num_leaf_stalks) + random.uniform(-0.15, 0.15)
        dir_xy = Vector((math.cos(base_angle), math.sin(base_angle), 0.0))

        stalk_len = random.uniform(0.6, 0.85)
        num_pts = 14
        pts = []
        radii = []

        start_p = Vector((0.02 * math.cos(base_angle), 0.02 * math.sin(base_angle), 0.02))
        for k in range(num_pts):
            t = k / float(num_pts - 1)
            # Curve outward then arch down
            tilt = math.radians(35 + 25 * t)
            p_dir = Vector((dir_xy.x * math.sin(tilt), dir_xy.y * math.sin(tilt), math.cos(tilt)))
            p = start_p + p_dir * (stalk_len * t)
            p.z -= 0.1 * (t ** 2) * stalk_len
            pts.append(p)

            r_stem = 0.022 * (1.0 - 0.65 * t) + 0.003
            radii.append(r_stem)

        add_tube(bm, pts, radii, sides=8, close_bottom=True, close_top=True)

        # Attach leaves along stalk
        num_leaves = random.randint(4, 6)
        for L in range(num_leaves):
            t_node = 0.18 + 0.75 * (L / float(num_leaves))
            idx = int(t_node * (num_pts - 1))
            node_pos = pts[idx]

            tangent = (pts[min(idx+1, num_pts-1)] - pts[max(idx-1, 0)]).normalized()

            # Side tilt for leaf
            side_sign = 1.0 if (L % 2 == 0) else -1.0
            side_vec = tangent.cross(Vector((0, 0, 1))).normalized() * side_sign
            leaf_dir = (tangent * 0.4 + side_vec * 0.8 + Vector((0, 0, 0.2))).normalized()

            frame = make_frame(node_pos, leaf_dir, up_hint=Vector((0, 0, 1)))

            leaf_scale = (1.0 - 0.4 * t_node) * random.uniform(0.85, 1.1)
            l_length = 0.42 * leaf_scale
            l_width = 0.18 * leaf_scale

            add_leaf(bm, frame, length=l_length, max_width=l_width, arch=0.07*leaf_scale, fold=0.04*leaf_scale)

    # 2. Basal Core Leaves (dense lower foliage)
    num_basal = 10
    for b in range(num_basal):
        b_angle = (2.0 * math.pi * b / num_basal) + random.uniform(-0.2, 0.2)
        b_dir = Vector((math.cos(b_angle), math.sin(b_angle), 0.25)).normalized()
        b_pos = Vector((0.015 * math.cos(b_angle), 0.015 * math.sin(b_angle), 0.01))
        b_frame = make_frame(b_pos, b_dir)
        add_leaf(bm, b_frame, length=0.35, max_width=0.15, arch=0.06, fold=0.035)

    # 3. Tall Flower Stalks (Inflorescences)
    num_flower_stalks = 5
    for f in range(num_flower_stalks):
        f_angle = (2.0 * math.pi * f / num_flower_stalks) + random.uniform(-0.2, 0.2) + 0.3
        dir_f = Vector((math.cos(f_angle), math.sin(f_angle), 0.0))

        stalk_h = random.uniform(0.95, 1.25)
        num_f_pts = 16
        f_pts = []
        f_radii = []

        f_start = Vector((0.015 * math.cos(f_angle), 0.015 * math.sin(f_angle), 0.03))
        for k in range(num_f_pts):
            t = k / float(num_f_pts - 1)
            # Rising mostly upright with gentle S-curve
            s_curve = math.sin(math.pi * t) * 0.08
            p = f_start + Vector((dir_f.x * s_curve, dir_f.y * s_curve, stalk_h * t))
            f_pts.append(p)

            r_fstem = 0.018 * (1.0 - 0.7 * t) + 0.0025
            f_radii.append(r_fstem)

        add_tube(bm, f_pts, f_radii, sides=8, close_bottom=True, close_top=True)

        # Flower branching pedicels in upper canopy
        num_branches = random.randint(4, 6)
        for B in range(num_branches):
            t_b = 0.55 + 0.42 * (B / float(num_branches))
            idx = int(t_b * (num_f_pts - 1))
            b_pos = f_pts[idx]

            branch_angle = (2.0 * math.pi * B / num_branches) + random.uniform(-0.2, 0.2)
            out_dir = Vector((math.cos(branch_angle), math.sin(branch_angle), random.uniform(0.4, 0.8))).normalized()

            pedicel_len = random.uniform(0.12, 0.22)
            ped_pts = [b_pos, b_pos + out_dir * (pedicel_len * 0.5), b_pos + out_dir * pedicel_len + Vector((0, 0, -0.02))]
            add_tube(bm, ped_pts, [0.005, 0.0035, 0.002], sides=8, close_bottom=False, close_top=True)

            flower_end = ped_pts[-1]
            flower_dir = (ped_pts[-1] - ped_pts[-2]).normalized()
            fl_frame = make_frame(flower_end, flower_dir)

            if random.random() < 0.7:
                add_flower(bm, fl_frame, scale=random.uniform(0.85, 1.15))
            else:
                add_bud(bm, fl_frame, scale=random.uniform(0.9, 1.2))

    # Create mesh object from BMesh
    mesh = bpy.data.meshes.new("FloweringPlant_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FloweringPlant", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Add Subdivision Surface modifier for ultra-smooth organic realism
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

build_plant()
