import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def clear_scene():
    """Deletes all objects in the scene to ensure a clean setup."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def sample_smooth_path(key_pts, samples_per_seg=8):
    """
    Evaluates key points (Vector, radius) using Catmull-Rom spline interpolation
    to produce a dense, smooth path of points and radii.
    """
    if len(key_pts) < 2:
        return key_pts

    extended = [key_pts[0]] + key_pts + [key_pts[-1]]
    dense_pts = []

    for i in range(1, len(extended) - 2):
        p0, r0 = extended[i - 1]
        p1, r1 = extended[i]
        p2, r2 = extended[i + 1]
        p3, r3 = extended[i + 2]

        for s in range(samples_per_seg):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t

            pos = 0.5 * (
                (2.0 * p1) +
                (-p0 + p2) * t +
                (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )

            rad = r1 * (1.0 - t) + r2 * t
            dense_pts.append((pos, rad))

    dense_pts.append(key_pts[-1])
    return dense_pts

def create_poly_curve_object(dense_pts, name="Branch"):
    """Creates a 3D curve object from evaluated dense points using POLY spline."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('POLY')
    spline.points.add(len(dense_pts) - 1)

    for i, (pt, r) in enumerate(dense_pts):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[i].radius = max(r, 0.012)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_dead_tree():
    clear_scene()
    random.seed(101)

    all_curve_objs = []
    dense_branches = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK & PITCHFORK SILHOUETTE KEY POINTS
    # -------------------------------------------------------------
    trunk_key = [
        (Vector((0.0, 0.0, -0.05)), 0.58),
        (Vector((0.03, -0.02, 0.40)), 0.50),
        (Vector((-0.03, 0.03, 0.85)), 0.44),
        (Vector((0.02, -0.01, 1.30)), 0.40),
        (Vector((0.0, 0.0, 1.65)), 0.36),
    ]
    dense_trunk = sample_smooth_path(trunk_key, samples_per_seg=8)
    dense_branches.append(dense_trunk)
    all_curve_objs.append(create_poly_curve_object(dense_trunk, "Trunk"))

    # Primary Left Limb (shooting vertically up forming pitchfork left prong)
    left_main_key = [
        (Vector((0.0, 0.0, 1.50)), 0.36),
        (Vector((-0.28, 0.08, 2.10)), 0.31),
        (Vector((-0.52, 0.12, 2.80)), 0.26),
        (Vector((-0.58, 0.02, 3.60)), 0.21),
        (Vector((-0.50, -0.08, 4.40)), 0.16),
        (Vector((-0.42, -0.04, 5.20)), 0.11),
        (Vector((-0.35, 0.0, 5.80)), 0.06),
    ]
    dense_left_main = sample_smooth_path(left_main_key, samples_per_seg=8)
    dense_branches.append(dense_left_main)
    all_curve_objs.append(create_poly_curve_object(dense_left_main, "Main_Left"))

    # Primary Right Limb (shooting vertically up forming pitchfork right prong)
    right_main_key = [
        (Vector((0.0, 0.0, 1.50)), 0.36),
        (Vector((0.30, -0.10, 2.15)), 0.32),
        (Vector((0.54, -0.14, 2.90)), 0.27),
        (Vector((0.62, 0.02, 3.75)), 0.22),
        (Vector((0.52, 0.10, 4.60)), 0.17),
        (Vector((0.42, 0.05, 5.40)), 0.12),
        (Vector((0.35, -0.02, 6.00)), 0.07),
    ]
    dense_right_main = sample_smooth_path(right_main_key, samples_per_seg=8)
    dense_branches.append(dense_right_main)
    all_curve_objs.append(create_poly_curve_object(dense_right_main, "Main_Right"))

    # Central Snapped Stub (snapped trunk center at fork)
    center_stub_key = [
        (Vector((0.0, 0.0, 1.55)), 0.32),
        (Vector((0.02, 0.03, 1.95)), 0.23),
        (Vector((0.04, 0.01, 2.25)), 0.14),
    ]
    dense_center_stub = sample_smooth_path(center_stub_key, samples_per_seg=6)
    dense_branches.append(dense_center_stub)
    all_curve_objs.append(create_poly_curve_object(dense_center_stub, "Center_Stub"))

    # -------------------------------------------------------------
    # 2. ROOT FLARES (Continuous flared roots at trunk base)
    # -------------------------------------------------------------
    num_roots = 7
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
        rad_dist = random.uniform(0.75, 1.15)
        end_x = math.cos(angle) * rad_dist
        end_y = math.sin(angle) * rad_dist
        mid_x = math.cos(angle) * (rad_dist * 0.45)
        mid_y = math.sin(angle) * (rad_dist * 0.45)

        root_key = [
            (Vector((0.0, 0.0, 0.45)), 0.42),
            (Vector((mid_x, mid_y, 0.18)), 0.26),
            (Vector((end_x, end_y, 0.01)), 0.12),
            (Vector((end_x * 1.12, end_y * 1.12, -0.05)), 0.05),
        ]
        dense_root = sample_smooth_path(root_key, samples_per_seg=6)
        dense_branches.append(dense_root)
        all_curve_objs.append(create_poly_curve_object(dense_root, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. SECONDARY & TERTIARY BRANCH GENERATION
    # Guaranteed continuous attachment by sampling exact points on parent paths
    # -------------------------------------------------------------
    def grow_branches_from_parent(parent_dense_pts, count, min_pct=0.15, max_pct=0.85):
        n_pts = len(parent_dense_pts)
        min_idx = int(n_pts * min_pct)
        max_idx = int(n_pts * max_pct)

        for _ in range(count):
            idx = random.randint(min_idx, max_idx)
            p_pos, p_rad = parent_dense_pts[idx]

            idx_prev = max(0, idx - 1)
            idx_next = min(n_pts - 1, idx + 1)
            tangent = (parent_dense_pts[idx_next][0] - parent_dense_pts[idx_prev][0]).normalized()

            rand_angle = random.uniform(0, 2.0 * math.pi)
            ortho = Vector((math.cos(rand_angle), math.sin(rand_angle), random.uniform(0.1, 0.65))).normalized()
            grow_dir = (tangent * 0.35 + ortho * 0.65).normalized()

            is_stub = (random.random() < 0.22)
            length = random.uniform(0.6, 1.0) if is_stub else random.uniform(1.2, 2.3)
            num_segs = 3 if is_stub else random.randint(4, 5)

            # Start inside parent geometry volume to ensure flawless manifold join
            start_pt = p_pos - grow_dir * (p_rad * 0.35)
            curr_r = max(p_rad * random.uniform(0.50, 0.65), 0.035)

            child_key = [(start_pt, curr_r)]
            curr_p = Vector(start_pt)
            curr_d = Vector(grow_dir)

            step_len = length / num_segs
            for step in range(num_segs):
                noise = Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(0.0, 0.3)))
                curr_d = (curr_d + noise * 0.45).normalized()
                curr_p += curr_d * step_len
                curr_r = max(curr_r * 0.76, 0.02)
                child_key.append((Vector(curr_p), curr_r))

            dense_child = sample_smooth_path(child_key, samples_per_seg=5)
            dense_branches.append(dense_child)
            all_curve_objs.append(create_poly_curve_object(dense_child, f"SubBranch_{len(all_curve_objs)}"))

            # Grow fine tertiary twigs from secondary branch
            if not is_stub and len(dense_child) > 5:
                num_twigs = random.randint(1, 3)
                for _ in range(num_twigs):
                    tw_idx = random.randint(2, len(dense_child) - 2)
                    tw_pos, tw_rad = dense_child[tw_idx]
                    tw_dir = (curr_d + Vector((random.uniform(-0.75, 0.75), random.uniform(-0.75, 0.75), random.uniform(0.1, 0.55)))).normalized()
                    tw_len = random.uniform(0.4, 0.85)

                    tw_key = [
                        (tw_pos - tw_dir * (tw_rad * 0.4), tw_rad * 0.65),
                        (tw_pos + tw_dir * (tw_len * 0.5), tw_rad * 0.42),
                        (tw_pos + tw_dir * tw_len + Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.08)), max(tw_rad * 0.25, 0.015))
                    ]
                    dense_twig = sample_smooth_path(tw_key, samples_per_seg=4)
                    dense_branches.append(dense_twig)
                    all_curve_objs.append(create_poly_curve_object(dense_twig, f"Twig_{len(all_curve_objs)}"))

    grow_branches_from_parent(dense_left_main, count=7, min_pct=0.15, max_pct=0.85)
    grow_branches_from_parent(dense_right_main, count=7, min_pct=0.15, max_pct=0.85)
    grow_branches_from_parent(dense_trunk, count=3, min_pct=0.3, max_pct=0.7)

    # -------------------------------------------------------------
    # 4. CONVERT & JOIN ALL BRANCHES INTO SINGLE MESH
    # -------------------------------------------------------------
    for obj in all_curve_objs:
        obj.select_set(True)

    tree_obj = all_curve_objs[0]
    bpy.context.view_layer.objects.active = tree_obj

    with bpy.context.temp_override(active_object=tree_obj, selected_editable_objects=all_curve_objs):
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.join()

    tree_obj.name = "Rotten_Dead_Tree"

    # -------------------------------------------------------------
    # 5. VOXEL REMESH (Seamlessly fuses all branches into 1 solid manifold geometry)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022
    remesh_mod.adaptivity = 0.0

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 6. BARK FISSURES & ROT DECAY DISPLACEMENT
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    knots = [
        (Vector((-0.15, 0.30, 1.10)), 0.35, 0.07),
        (Vector((0.25, -0.20, 1.50)), 0.30, 0.06),
        (Vector((-0.40, 0.10, 2.40)), 0.25, 0.05),
        (Vector((0.45, -0.08, 3.10)), 0.22, 0.04),
    ]

    for v in bm.verts:
        p = v.co
        z = p.z
        r_xy = math.sqrt(p.x * p.x + p.y * p.y)

        # Dynamic displacement clamp prevents thin branches/twigs from collapsing
        max_disp_limit = min(0.045, max(0.005, r_xy * 0.25))

        # Bark fissures (deep vertical noise pattern)
        p_bark = Vector((p.x * 5.5, p.y * 5.5, p.z * 1.2))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 3)
        fissure = (abs(n_bark) ** 1.2) * 0.016

        # Rot Cavity (confined safely to lower trunk)
        rot_indent = 0.0
        if 0.4 < z < 1.5 and r_xy > 0.18:
            angle = math.atan2(p.y, p.x)
            angle_factor = math.cos(angle - 0.5)
            if angle_factor > 0.25:
                height_factor = math.sin(math.pi * (z - 0.4) / 1.1)
                rot_noise = mathutils.noise.noise(p * 3.5)
                rot_indent = -(angle_factor ** 2.0) * height_factor * (0.04 + 0.02 * rot_noise)

        # Micro surface roughness
        n_micro = mathutils.noise.noise(p * 14.0) * 0.004

        net_radial = -fissure + rot_indent + n_micro
        net_radial = max(-max_disp_limit, min(max_disp_limit, net_radial))

        # Outward displacement vector
        if z < 1.8:
            dir_v = Vector((p.x, p.y, 0.0))
            if dir_v.length > 0.001:
                dir_v.normalize()
            else:
                dir_v = v.normal
        else:
            dir_v = v.normal

        # Burls / Knots
        burl_disp = Vector((0, 0, 0))
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                k_dir = (p - k_pos).normalized() if dist > 0.0001 else dir_v
                burl_disp += k_dir * (w * k_str)

        v.co += dir_v * net_radial + burl_disp

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Smooth shading
    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.shade_smooth()

    tree_obj.location = (0, 0, 0)
    return tree_obj

if __name__ == "__main__":
    generate_dead_tree()
