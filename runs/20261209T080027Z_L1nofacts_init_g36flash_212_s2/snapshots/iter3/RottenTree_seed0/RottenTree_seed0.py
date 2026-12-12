import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def clear_scene():
    """Deletes all existing objects in the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_branch_curve(points_with_radius, name="Branch"):
    """Creates a 3D curve object with filled end caps and smooth radius interpolation."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 6
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(points_with_radius) - 1)

    for i, (pt, r) in enumerate(points_with_radius):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
        bp.radius = max(r, 0.012)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_gnarled_path(start_pt, direction, length, initial_radius, min_radius=0.016, steps=8, curvature_bias=Vector((0, 0, -0.02))):
    """Generates a sequence of (Vector, radius) points along an irregular, gnarled path with organic taper."""
    pts = []
    curr_p = Vector(start_pt)
    curr_d = Vector(direction).normalized()
    step_len = length / float(steps)

    for i in range(steps + 1):
        t = i / float(steps)
        # Smooth, gradual taper so branches remain organic rather than cone/thorn-like
        r = max(initial_radius * (1.0 - 0.68 * t), min_radius)
        pts.append((Vector(curr_p), r))

        if i < steps:
            gnarl = Vector((
                random.uniform(-0.5, 0.5),
                random.uniform(-0.5, 0.5),
                random.uniform(-0.35, 0.35)
            ))
            curr_d = (curr_d + gnarl * 0.45 + curvature_bias * 0.25).normalized()
            curr_p += curr_d * step_len * random.uniform(0.85, 1.15)

    return pts

def generate_dead_tree():
    clear_scene()
    random.seed(101)

    branch_curves = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK (Stout, solid core)
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 0.72),
        (Vector((0.03, -0.02, 0.40)), 0.64),
        (Vector((-0.02, 0.04, 0.80)), 0.56),
        (Vector((0.01, -0.01, 1.20)), 0.49),
        (Vector((0.0, 0.0, 1.50)), 0.45),
    ]
    branch_curves.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. ROOT FLARES & BUTTRESSES (Smooth, spreading flares anchored to ground)
    # -------------------------------------------------------------
    num_roots = 7
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.2, 0.2)
        start_z = random.uniform(0.4, 0.75)
        start_r = random.uniform(0.38, 0.48)
        rad_dist = random.uniform(0.95, 1.35)

        root_pts = []
        num_root_steps = 7
        curr_p = Vector((math.cos(angle) * 0.15, math.sin(angle) * 0.15, start_z))
        dir_out = Vector((math.cos(angle), math.sin(angle), -0.4)).normalized()

        for s in range(num_root_steps):
            st = s / float(num_root_steps - 1)
            # Retain radius along ground flare so roots remain thick and anchored
            r = max(start_r * (1.0 - 0.55 * st), 0.14)

            p_clamped = Vector((curr_p.x, curr_p.y, max(0.01, curr_p.z)))
            root_pts.append((p_clamped, r))

            # Flatten direction outward near ground level to form horizontal root buttresses
            z_factor = -0.3 if curr_p.z > 0.15 else 0.02
            gnarl_root = Vector((
                random.uniform(-0.15, 0.15),
                random.uniform(-0.15, 0.15),
                z_factor
            ))
            dir_out = (dir_out + gnarl_root * 0.4).normalized()

            if curr_p.z < 0.10:
                dir_out.z = max(dir_out.z, 0.0)
                dir_out.normalize()

            step_dist = (rad_dist / num_root_steps) * random.uniform(0.95, 1.1)
            curr_p += dir_out * step_dist
            if curr_p.z < 0.01:
                curr_p.z = 0.01

        branch_curves.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Primary vertical limbs)
    # -------------------------------------------------------------
    left_main_pts = [
        (Vector((0.0, 0.0, 1.35)), 0.44),
        (Vector((-0.18, 0.08, 1.85)), 0.39),
        (Vector((-0.38, 0.12, 2.45)), 0.34),
        (Vector((-0.52, 0.02, 3.15)), 0.29),
        (Vector((-0.58, -0.08, 3.90)), 0.24),
        (Vector((-0.50, -0.12, 4.65)), 0.18),
        (Vector((-0.42, -0.04, 5.35)), 0.12),
        (Vector((-0.35, 0.02, 5.85)), 0.06),
    ]
    branch_curves.append(create_branch_curve(left_main_pts, "Main_Left"))

    right_main_pts = [
        (Vector((0.0, 0.0, 1.35)), 0.44),
        (Vector((0.20, -0.10, 1.90)), 0.39),
        (Vector((0.42, -0.08, 2.55)), 0.34),
        (Vector((0.56, 0.04, 3.30)), 0.29),
        (Vector((0.58, 0.14, 4.10)), 0.23),
        (Vector((0.48, 0.10, 4.90)), 0.17),
        (Vector((0.38, 0.02, 5.55)), 0.11),
        (Vector((0.32, -0.04, 6.05)), 0.06),
    ]
    branch_curves.append(create_branch_curve(right_main_pts, "Main_Right"))

    center_stub_pts = [
        (Vector((0.0, 0.0, 1.35)), 0.36),
        (Vector((0.03, 0.04, 1.75)), 0.28),
        (Vector((0.05, 0.02, 2.15)), 0.20),
    ]
    branch_curves.append(create_branch_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. SECONDARY BRANCHES & FINE TWIGS (Multi-segmented, continuous attachment)
    # -------------------------------------------------------------
    def grow_sub_branches(parent_pts, count, min_idx, max_idx):
        for k in range(count):
            idx = random.randint(min_idx, max_idx)
            start_p, parent_r = parent_pts[idx]

            p_prev = parent_pts[max(0, idx - 1)][0]
            p_next = parent_pts[min(len(parent_pts) - 1, idx + 1)][0]
            tangent = (p_next - p_prev).normalized()

            out_angle = random.uniform(0, 2.0 * math.pi)
            out_dir = Vector((math.cos(out_angle), math.sin(out_angle), random.uniform(-0.1, 0.6))).normalized()
            grow_dir = (tangent * 0.25 + out_dir * 0.75).normalized()

            length = random.uniform(1.2, 2.4)
            steps = random.randint(7, 9)
            curr_r = parent_r * random.uniform(0.55, 0.70)

            # Deeply embed the start point into the parent branch to ensure clean solid geometry connection
            embedded_start = start_p - grow_dir * (parent_r * 1.2)
            bias = Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(-0.1, 0.15)))

            sub_pts_gen = generate_gnarled_path(
                start_pt=start_p,
                direction=grow_dir,
                length=length,
                initial_radius=curr_r,
                min_radius=0.018,
                steps=steps,
                curvature_bias=bias
            )

            sub_pts = [(embedded_start, curr_r * 1.3), (start_p, curr_r * 1.1)] + sub_pts_gen
            branch_curves.append(create_branch_curve(sub_pts, f"SubBranch_{len(branch_curves)}"))

            # Fine Twigs radiating from secondary branches
            if len(sub_pts_gen) > 4:
                num_twigs = random.randint(2, 4)
                for t in range(num_twigs):
                    t_idx = random.randint(2, len(sub_pts_gen) - 2)
                    tp, tr = sub_pts_gen[t_idx]

                    twig_angle = random.uniform(0, 2.0 * math.pi)
                    twig_out = Vector((math.cos(twig_angle), math.sin(twig_angle), random.uniform(0.1, 0.55))).normalized()
                    twig_len = random.uniform(0.5, 1.1)
                    twig_r = tr * random.uniform(0.5, 0.65)

                    embedded_tp = tp - twig_out * (tr * 1.2)
                    twig_pts_gen = generate_gnarled_path(
                        start_pt=tp,
                        direction=twig_out,
                        length=twig_len,
                        initial_radius=twig_r,
                        min_radius=0.014,
                        steps=5,
                        curvature_bias=Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.05))
                    )
                    twig_pts = [(embedded_tp, twig_r * 1.25), (tp, twig_r)] + twig_pts_gen
                    branch_curves.append(create_branch_curve(twig_pts, f"Twig_{len(branch_curves)}"))

    grow_sub_branches(left_main_pts, count=7, min_idx=1, max_idx=6)
    grow_sub_branches(right_main_pts, count=8, min_idx=1, max_idx=6)
    grow_sub_branches(trunk_pts, count=4, min_idx=1, max_idx=3)

    # -------------------------------------------------------------
    # 5. CONVERT & JOIN INTO SINGLE MESH
    # -------------------------------------------------------------
    for obj in branch_curves:
        obj.select_set(True)

    tree_obj = branch_curves[0]
    bpy.context.view_layer.objects.active = tree_obj

    with bpy.context.temp_override(active_object=tree_obj, selected_editable_objects=branch_curves):
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.join()

    tree_obj.name = "Rotten_Dead_Tree"

    # -------------------------------------------------------------
    # 6. VOXEL REMESH (Fuses all branches and twigs into one solid seamless shell)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.013
    remesh_mod.adaptivity = 0.001

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 7. SURFACE DISPLACEMENT (Bark fissures, root flares, decay cavities)
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    knots = [
        (Vector((-0.12, 0.38, 1.15)), 0.35, 0.10),
        (Vector((0.28, -0.22, 1.65)), 0.30, 0.08),
        (Vector((-0.35, 0.18, 2.50)), 0.25, 0.07),
    ]

    for v in bm.verts:
        p = v.co
        z = p.z
        dist_xy = math.sqrt(p.x * p.x + p.y * p.y)

        # Smooth Root Buttress Flare near base
        buttress_disp_val = 0.0
        if z < 0.65:
            h_fac = ((0.65 - max(0.0, z)) / 0.65) ** 1.5
            ang = math.atan2(p.y, p.x)
            buttress_wave = math.cos(ang * 7.0 + math.sin(ang * 3.5)) * 0.5 + 0.5
            buttress_disp_val = h_fac * (0.05 + 0.08 * buttress_wave)

        # Vertical bark fissures
        p_bark = Vector((p.x * 6.0, p.y * 6.0, p.z * 1.4))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 3)
        fissure_depth = (abs(n_bark) ** 1.3) * 0.02

        # Rot cavity on trunk
        rot_indent = 0.0
        if 0.4 < z < 1.6 and dist_xy > 0.2:
            angle = math.atan2(p.y, p.x)
            angle_factor = math.cos(angle - 0.65)
            if angle_factor > 0.2:
                height_factor = math.sin(math.pi * (z - 0.4) / 1.2)
                rot_noise = mathutils.noise.noise(p * 3.5)
                rot_indent = -(angle_factor ** 2.0) * height_factor * (0.04 + 0.025 * rot_noise)

        # Micro wood roughness
        n_grain = mathutils.noise.noise(p * 10.0) * 0.005

        # Knots / Burls
        burl_disp = Vector((0, 0, 0))
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                dir_v = (p - k_pos).normalized() if dist > 0.0001 else Vector((1, 0, 0))
                burl_disp += dir_v * (w * k_str)

        rad_vec = Vector((p.x, p.y, 0.0))
        if rad_vec.length > 0.001:
            rad_vec.normalize()
        else:
            rad_vec = Vector((1, 0, 0))

        v.co += rad_vec * (buttress_disp_val - fissure_depth + rot_indent + n_grain) + burl_disp

        # Solid ground anchoring flat base
        if v.co.z < 0.0:
            v.co.z = 0.0

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Apply smooth shading
    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.shade_smooth()

    tree_obj.location = (0, 0, 0)
    return tree_obj

if __name__ == "__main__":
    generate_dead_tree()
