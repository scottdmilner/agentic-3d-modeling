import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def clear_scene():
    """Deletes all existing objects to ensure a clean setup."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def sample_smooth_path(key_pts, samples_per_seg=8):
    """
    Evaluates key points (Vector, radius) using Catmull-Rom spline interpolation
    to produce a dense, smooth path of 3D positions and radii.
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
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new('POLY')
    spline.points.add(len(dense_pts) - 1)

    for i, (pt, r) in enumerate(dense_pts):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        # Ensure minimum radius so voxel remesh never erodes small twigs
        spline.points[i].radius = max(r, 0.022)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_dead_tree():
    clear_scene()
    random.seed(2025)

    all_curve_objs = []
    dense_branches = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK & PRIMARY PITCHFORK PRONGS (Continuous base to top)
    # -------------------------------------------------------------
    # Short, thick weathered trunk rising from base to main fork at Z=1.3
    trunk_key = [
        (Vector((0.0, 0.0, -0.10)), 0.55),
        (Vector((0.02, -0.02, 0.35)), 0.48),
        (Vector((-0.02, 0.03, 0.75)), 0.43),
        (Vector((0.01, -0.01, 1.10)), 0.39),
        (Vector((0.0, 0.0, 1.35)), 0.36),
    ]
    dense_trunk = sample_smooth_path(trunk_key, samples_per_seg=8)
    dense_branches.append(dense_trunk)
    all_curve_objs.append(create_poly_curve_object(dense_trunk, "Trunk"))

    # Primary Left Limb (starts deep inside trunk at Z=0.9, curves out and shoots vertically up)
    left_main_key = [
        (Vector((0.0, 0.0, 0.90)), 0.38),
        (Vector((-0.25, 0.05, 1.40)), 0.33),
        (Vector((-0.55, 0.10, 2.10)), 0.28),
        (Vector((-0.62, 0.02, 3.00)), 0.22),
        (Vector((-0.54, -0.06, 3.90)), 0.16),
        (Vector((-0.45, -0.02, 4.70)), 0.10),
        (Vector((-0.38, 0.0, 5.40)), 0.04),
    ]
    dense_left_main = sample_smooth_path(left_main_key, samples_per_seg=8)
    dense_branches.append(dense_left_main)
    all_curve_objs.append(create_poly_curve_object(dense_left_main, "Main_Left"))

    # Primary Right Limb (starts deep inside trunk at Z=0.9, curves out and shoots vertically up)
    right_main_key = [
        (Vector((0.0, 0.0, 0.90)), 0.38),
        (Vector((0.26, -0.06, 1.40)), 0.33),
        (Vector((0.56, -0.10, 2.15)), 0.28),
        (Vector((0.64, 0.02, 3.10)), 0.22),
        (Vector((0.55, 0.08, 4.00)), 0.16),
        (Vector((0.46, 0.03, 4.80)), 0.10),
        (Vector((0.38, -0.02, 5.50)), 0.04),
    ]
    dense_right_main = sample_smooth_path(right_main_key, samples_per_seg=8)
    dense_branches.append(dense_right_main)
    all_curve_objs.append(create_poly_curve_object(dense_right_main, "Main_Right"))

    # Central Snapped Trunk Stub (decayed broken core between main limbs)
    center_stub_key = [
        (Vector((0.0, 0.0, 0.95)), 0.36),
        (Vector((0.01, 0.02, 1.45)), 0.27),
        (Vector((0.03, 0.01, 1.85)), 0.18),
    ]
    dense_center_stub = sample_smooth_path(center_stub_key, samples_per_seg=6)
    dense_branches.append(dense_center_stub)
    all_curve_objs.append(create_poly_curve_object(dense_center_stub, "Center_Stub"))

    # -------------------------------------------------------------
    # 2. ROOT FLARES (Continuous, heavily overlapping base support)
    # -------------------------------------------------------------
    num_roots = 8
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.12, 0.12)
        rad_dist = random.uniform(0.75, 1.10)
        end_x = math.cos(angle) * rad_dist
        end_y = math.sin(angle) * rad_dist
        mid_x = math.cos(angle) * (rad_dist * 0.45)
        mid_y = math.sin(angle) * (rad_dist * 0.45)

        root_key = [
            (Vector((0.0, 0.0, 0.45)), 0.44),
            (Vector((mid_x, mid_y, 0.16)), 0.28),
            (Vector((end_x, end_y, 0.01)), 0.14),
            (Vector((end_x * 1.12, end_y * 1.12, -0.06)), 0.06),
        ]
        dense_root = sample_smooth_path(root_key, samples_per_seg=6)
        dense_branches.append(dense_root)
        all_curve_objs.append(create_poly_curve_object(dense_root, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. SECONDARY & TERTIARY BRANCH GENERATION
    # Continuous attachment ensured by embedding starting points inside parent volume
    # -------------------------------------------------------------
    def grow_branches_from_parent(parent_dense_pts, count, min_pct=0.15, max_pct=0.88):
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
            ortho = Vector((math.cos(rand_angle), math.sin(rand_angle), random.uniform(0.1, 0.6))).normalized()
            grow_dir = (tangent * 0.30 + ortho * 0.70).normalized()

            is_stub = (random.random() < 0.25)
            length = random.uniform(0.5, 0.9) if is_stub else random.uniform(1.2, 2.2)
            num_segs = 3 if is_stub else random.randint(4, 5)

            # Embedded root point inside parent volume
            start_pt = p_pos - grow_dir * (p_rad * 0.65)
            curr_r = max(p_rad * random.uniform(0.55, 0.70), 0.035)

            child_key = [(start_pt, curr_r)]
            curr_p = Vector(start_pt)
            curr_d = Vector(grow_dir)

            step_len = length / num_segs
            for step in range(num_segs):
                noise = Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(-0.1, 0.3)))
                curr_d = (curr_d + noise * 0.40).normalized()
                curr_p += curr_d * step_len
                curr_r = max(curr_r * 0.75, 0.024)
                child_key.append((Vector(curr_p), curr_r))

            dense_child = sample_smooth_path(child_key, samples_per_seg=5)
            dense_branches.append(dense_child)
            all_curve_objs.append(create_poly_curve_object(dense_child, f"SubBranch_{len(all_curve_objs)}"))

            # Fine tertiary twigs radiating outward
            if not is_stub and len(dense_child) > 5:
                num_twigs = random.randint(1, 3)
                for _ in range(num_twigs):
                    tw_idx = random.randint(2, len(dense_child) - 2)
                    tw_pos, tw_rad = dense_child[tw_idx]
                    tw_dir = (curr_d + Vector((random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), random.uniform(0.0, 0.5)))).normalized()
                    tw_len = random.uniform(0.4, 0.8)

                    tw_key = [
                        (tw_pos - tw_dir * (tw_rad * 0.6), tw_rad * 0.70),
                        (tw_pos + tw_dir * (tw_len * 0.5), tw_rad * 0.45),
                        (tw_pos + tw_dir * tw_len + Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), 0.06)), max(tw_rad * 0.3, 0.022))
                    ]
                    dense_twig = sample_smooth_path(tw_key, samples_per_seg=4)
                    dense_branches.append(dense_twig)
                    all_curve_objs.append(create_poly_curve_object(dense_twig, f"Twig_{len(all_curve_objs)}"))

    grow_branches_from_parent(dense_left_main, count=7, min_pct=0.15, max_pct=0.88)
    grow_branches_from_parent(dense_right_main, count=7, min_pct=0.15, max_pct=0.88)
    grow_branches_from_parent(dense_trunk, count=3, min_pct=0.35, max_pct=0.75)

    # -------------------------------------------------------------
    # 4. CONVERT & JOIN ALL CURVES INTO SINGLE MESH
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
    # 5. VOXEL REMESH (Seamlessly fuses all geometry into 1 solid manifold)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.013
    remesh_mod.adaptivity = 0.0

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 6. BARK FISSURES & ROTTEN WOOD DECAY DISPLACEMENT
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    knots = [
        (Vector((-0.12, 0.28, 1.05)), 0.35, 0.06),
        (Vector((0.22, -0.18, 1.45)), 0.30, 0.05),
        (Vector((-0.38, 0.08, 2.30)), 0.25, 0.04),
        (Vector((0.42, -0.06, 2.95)), 0.22, 0.04),
    ]

    for v in bm.verts:
        p = v.co
        z = p.z
        norm = v.normal

        # Vertical bark fissures (deep vertical cracks along Z)
        p_bark = Vector((p.x * 6.5, p.y * 6.5, p.z * 1.3))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 3)
        fissure = -(abs(n_bark) ** 1.3) * 0.020

        # Extensive rot cavity carved into lower/mid trunk (Z between 0.25 and 1.35)
        rot_cavity = 0.0
        if 0.25 < z < 1.35:
            h_factor = math.sin(math.pi * (z - 0.25) / 1.10)
            ang = math.atan2(p.y, p.x)
            ang_factor = max(0.0, math.cos(ang - 0.7)) ** 1.5
            r_dist = math.sqrt(p.x * p.x + p.y * p.y)
            if r_dist > 0.12:
                rot_noise = mathutils.noise.fractal(p * 3.8, 2.0, 2.0, 2)
                rot_cavity = -ang_factor * h_factor * (0.050 + 0.025 * rot_noise)

        # Micro surface weathering roughness
        n_micro = mathutils.noise.noise(p * 15.0) * 0.004

        # Knots / Burls displacement
        burl_disp = 0.0
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                burl_disp += w * k_str

        # Combine displacements along surface normal safely
        total_disp = fissure + rot_cavity + n_micro + burl_disp
        total_disp = max(-0.06, min(0.05, total_disp))

        v.co += norm * total_disp

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Apply smooth shading across the entire tree mesh
    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.shade_smooth()

    tree_obj.location = (0, 0, 0)
    return tree_obj

if __name__ == "__main__":
    generate_dead_tree()
