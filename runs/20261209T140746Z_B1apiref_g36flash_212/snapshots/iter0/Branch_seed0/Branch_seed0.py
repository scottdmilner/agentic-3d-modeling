import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector

# ---------------------------------------------------------
# Scene setup & clearing
# ---------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()

bpy.context.scene.cursor.location = (0, 0, 0)


# ---------------------------------------------------------
# Helper: Bishop Frame calculation along 3D paths
# ---------------------------------------------------------
def compute_bishop_frames(points):
    n = len(points)
    tangents = []
    for i in range(n):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[n - 1] - points[n - 2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        if t.length < 1e-6:
            t = Vector((1.0, 0.0, 0.0))
        tangents.append(t)

    normals = []
    binormals = []

    t0 = tangents[0]
    up = Vector((0.0, 0.0, 1.0)) if abs(t0.z) < 0.85 else Vector((0.0, 1.0, 0.0))
    n0 = t0.cross(up).normalized()
    b0 = t0.cross(n0).normalized()

    normals.append(n0)
    binormals.append(b0)

    for i in range(1, n):
        rot = tangents[i - 1].rotation_difference(tangents[i])
        n_curr = (rot @ normals[i - 1]).normalized()
        b_curr = (rot @ binormals[i - 1]).normalized()
        normals.append(n_curr)
        binormals.append(b_curr)

    return tangents, normals, binormals


# ---------------------------------------------------------
# BMesh Loft Generator for Branch Tubes
# ---------------------------------------------------------
def add_branch_tube(
    bm, points, radii, sides=8, cap_start=True, cap_end=True, noise_seed=0
):
    if len(points) < 2:
        return

    tangents, normals, binormals = compute_bishop_frames(points)
    ring_verts = []
    rng = random.Random(noise_seed)

    for i in range(len(points)):
        p = points[i]
        r = radii[i]
        n = normals[i]
        b = binormals[i]

        ring = []
        for k in range(sides):
            angle = 2.0 * math.pi * k / sides
            r_noise = 1.0 + rng.uniform(-0.05, 0.05)
            rk = max(0.0002, r * r_noise)
            offset = (math.cos(angle) * n + math.sin(angle) * b) * rk
            v = bm.verts.new(p + offset)
            ring.append(v)
        ring_verts.append(ring)

    for i in range(len(points) - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new([r1[k], r1[kn], r2[kn], r2[k]])
            f.smooth = True

    if cap_start:
        v_center = bm.verts.new(points[0] - tangents[0] * radii[0] * 0.5)
        r0 = ring_verts[0]
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new([v_center, r0[kn], r0[k]])
            f.smooth = True

    if cap_end:
        v_tip = bm.verts.new(points[-1] + tangents[-1] * radii[-1] * 1.5)
        rend = ring_verts[-1]
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new([v_tip, rend[k], rend[kn]])
            f.smooth = True


# ---------------------------------------------------------
# BMesh Generator for Slim Organic Leaves
# ---------------------------------------------------------
def add_leaf(
    bm,
    origin,
    dir_forward,
    dir_up,
    scale=1.0,
    leaf_length=0.032,
    leaf_width=0.010,
):
    Y = dir_forward.normalized()
    Z = dir_up.normalized()
    X = Y.cross(Z).normalized()
    Z = X.cross(Y).normalized()

    L = leaf_length * scale
    W = leaf_width * scale
    petiole_L = 0.005 * scale
    pr = 0.0005 * scale

    petiole_end = origin + Y * petiole_L
    p_base_verts = []
    p_top_verts = []

    for k in range(4):
        ang = math.pi / 4.0 + k * math.pi / 2.0
        off = (math.cos(ang) * X + math.sin(ang) * Z) * pr
        p_base_verts.append(bm.verts.new(origin + off))
        p_top_verts.append(bm.verts.new(petiole_end + off))

    for k in range(4):
        kn = (k + 1) % 4
        f = bm.faces.new(
            [
                p_base_verts[k],
                p_base_verts[kn],
                p_top_verts[kn],
                p_top_verts[k],
            ]
        )
        f.smooth = True

    num_sections = 5
    blade_rows = []

    for j in range(num_sections):
        t = j / (num_sections - 1)
        w_factor = math.sin(math.pi * (t**0.65)) if t > 0 else 0.12
        current_w = W * w_factor
        z_arch = -0.12 * L * math.sin(math.pi * t)

        row_verts = []
        for i in range(5):
            u = -1.0 + i * 0.5
            x_pos = u * 0.5 * current_w
            z_fold = 0.3 * current_w * (u * u - 0.5)

            pos = (
                petiole_end + Y * (t * L) + X * x_pos + Z * (z_arch + z_fold)
            )
            row_verts.append(bm.verts.new(pos))
        blade_rows.append(row_verts)

    for j in range(num_sections - 1):
        r1 = blade_rows[j]
        r2 = blade_rows[j + 1]
        for i in range(4):
            f = bm.faces.new([r1[i], r1[i + 1], r2[i + 1], r2[i]])
            f.smooth = True

    v_tip = bm.verts.new(petiole_end + Y * (L * 1.04) + Z * (-0.12 * L * 0.1))
    last_row = blade_rows[-1]
    for i in range(4):
        f = bm.faces.new([v_tip, last_row[i], last_row[i + 1]])
        f.smooth = True


# ---------------------------------------------------------
# Procedural Twig Construction
# ---------------------------------------------------------
def generate_twig():
    bm = bmesh.new()
    rng = random.Random(1337)

    def build_branch_path(
        start_pos,
        start_dir,
        length,
        r_start,
        r_end,
        steps=20,
        curve_bias=Vector((0, 0, 0)),
    ):
        pts = [start_pos.copy()]
        radii = [r_start]
        curr_p = start_pos.copy()
        curr_d = start_dir.normalized()

        for i in range(1, steps + 1):
            t = i / steps
            step_l = length / steps

            noise_vec = Vector(
                (
                    rng.uniform(-0.12, 0.12),
                    rng.uniform(-0.12, 0.12),
                    rng.uniform(-0.12, 0.12),
                )
            )
            curr_d = (
                curr_d + noise_vec * 0.25 + curve_bias * (step_l * 0.4)
            ).normalized()
            curr_p = curr_p + curr_d * step_l
            r = r_start * (1.0 - t**0.8) + r_end * (t**0.8)

            pts.append(curr_p.copy())
            radii.append(r)

        return pts, radii, curr_d

    leaf_attachments = []

    # Main trunk/stem path
    main_start = Vector((-0.42, -0.05, -0.02))
    main_dir = Vector((1.0, 0.12, 0.06))
    main_pts, main_radii, _ = build_branch_path(
        main_start,
        main_dir,
        length=0.85,
        r_start=0.007,
        r_end=0.0016,
        steps=32,
        curve_bias=Vector((0.0, 0.06, -0.04)),
    )

    add_branch_tube(
        bm,
        main_pts,
        main_radii,
        sides=8,
        cap_start=True,
        cap_end=True,
        noise_seed=10,
    )

    # Offshoots parameters: (main_node_index, angle_deg, roll_deg, length, r_start, r_end, sub_branches)
    offshoot_specs = [
        (7, 44, 25, 0.26, 0.0034, 0.0009, 2),
        (13, 50, -115, 0.32, 0.0038, 0.0009, 3),
        (19, 40, 80, 0.27, 0.0035, 0.0008, 2),
        (24, 46, -65, 0.19, 0.0028, 0.0007, 1),
        (28, 36, 135, 0.14, 0.0020, 0.0006, 1),
    ]

    for idx, angle_deg, roll_deg, o_len, o_rs, o_re, num_sub in offshoot_specs:
        p_node = main_pts[idx]
        t_node = (
            (main_pts[idx + 1] - main_pts[idx]).normalized()
            if idx < len(main_pts) - 1
            else (main_pts[idx] - main_pts[idx - 1]).normalized()
        )

        up_ref = (
            Vector((0, 0, 1)) if abs(t_node.z) < 0.85 else Vector((0, 1, 0))
        )
        side = t_node.cross(up_ref).normalized()
        normal = side.cross(t_node).normalized()

        q1 = Quaternion(side, math.radians(angle_deg))
        dir_off = q1 @ t_node
        q2 = Quaternion(t_node, math.radians(roll_deg))
        dir_off = (q2 @ dir_off).normalized()

        off_pts, off_radii, end_dir = build_branch_path(
            p_node,
            dir_off,
            length=o_len,
            r_start=o_rs,
            r_end=o_re,
            steps=18,
            curve_bias=Vector(
                (
                    rng.uniform(-0.04, 0.04),
                    rng.uniform(-0.04, 0.04),
                    -0.05,
                )
            ),
        )

        add_branch_tube(
            bm,
            off_pts,
            off_radii,
            sides=8,
            cap_start=False,
            cap_end=True,
            noise_seed=20 + idx,
        )

        # Offshoot tip leaf
        leaf_attachments.append(
            (off_pts[-1], end_dir, side, rng.uniform(0.85, 1.1))
        )

        # Micro sub-branches
        for s in range(num_sub):
            sub_frac = 0.35 + 0.45 * (s / max(1, num_sub - 1))
            sub_idx = max(2, min(len(off_pts) - 2, int(len(off_pts) * sub_frac)))
            p_sub_node = off_pts[sub_idx]
            t_sub = (off_pts[sub_idx + 1] - off_pts[sub_idx]).normalized()

            q_sub = Quaternion(
                t_sub.cross(normal).normalized(),
                math.radians(rng.uniform(35, 55)),
            )
            dir_sub = (q_sub @ t_sub).normalized()

            sub_pts, sub_radii, sub_end_dir = build_branch_path(
                p_sub_node,
                dir_sub,
                length=rng.uniform(0.06, 0.10),
                r_start=off_radii[sub_idx] * 0.65,
                r_end=0.0005,
                steps=10,
                curve_bias=Vector((0, 0, -0.06)),
            )

            add_branch_tube(
                bm,
                sub_pts,
                sub_radii,
                sides=6,
                cap_start=False,
                cap_end=True,
                noise_seed=100 + idx * 5 + s,
            )

            leaf_attachments.append(
                (sub_pts[-1], sub_end_dir, normal, rng.uniform(0.7, 0.9))
            )

            leaf_attachments.append(
                (
                    p_sub_node,
                    (dir_sub + t_sub).normalized(),
                    side,
                    rng.uniform(0.65, 0.85),
                )
            )

        mid_i = len(off_pts) // 2
        leaf_attachments.append(
            (
                off_pts[mid_i],
                (dir_off + side).normalized(),
                normal,
                rng.uniform(0.8, 1.0),
            )
        )

    # Main tip leaf
    main_end_dir = (main_pts[-1] - main_pts[-2]).normalized()
    leaf_attachments.append(
        (main_pts[-1], main_end_dir, Vector((0, 0, 1)), 1.15)
    )

    # Build sparse leaves
    for pos, dir_fwd, dir_up_ref, scale in leaf_attachments:
        q_tilt = Quaternion(
            dir_fwd.cross(dir_up_ref).normalized(),
            math.radians(rng.uniform(25, 45)),
        )
        lf_fwd = (q_tilt @ dir_fwd).normalized()
        lf_up = lf_fwd.cross(dir_fwd.cross(dir_up_ref)).normalized()
        add_leaf(bm, pos, lf_fwd, lf_up, scale=scale)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


# ---------------------------------------------------------
# Mesh Instantiation
# ---------------------------------------------------------
bm = generate_twig()
mesh = bpy.data.meshes.new("TwigMesh")
bm.to_mesh(mesh)
bm.free()

twig_obj = bpy.data.objects.new("Twig", mesh)
bpy.context.collection.objects.link(twig_obj)

bpy.context.view_layer.objects.active = twig_obj
twig_obj.select_set(True)

bpy.ops.object.shade_smooth()
