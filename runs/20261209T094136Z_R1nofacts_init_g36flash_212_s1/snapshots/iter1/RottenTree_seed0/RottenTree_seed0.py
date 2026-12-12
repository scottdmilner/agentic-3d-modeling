import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def clear_scene():
    """Deletes all objects in the default scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_branch_curve(points_with_radius, name="Branch"):
    """Creates a 3D curve object with varying radii along its length."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 6

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(points_with_radius) - 1)

    for i, (pt, r) in enumerate(points_with_radius):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = pt
        bp.handle_right = pt
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
        bp.radius = max(r, 0.035)  # Enforce minimum thickness to prevent remesh fracturing

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_dead_tree():
    clear_scene()
    random.seed(42)

    branch_curves = []

    # -------------------------------------------------------------
    # 1. MAIN SOLID TRUNK
    # Continuous stout trunk rising from ground level to the pitchfork split
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, -0.05)), 0.68),
        (Vector((0.02, -0.02, 0.35)), 0.58),
        (Vector((-0.03, 0.04, 0.75)), 0.50),
        (Vector((0.01, -0.02, 1.15)), 0.45),
        (Vector((0.0, 0.0, 1.55)), 0.42),
    ]
    branch_curves.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. FLARED BUTTRESS ROOTS (Realistic tapering connections to ground)
    # Roots originate deep within the trunk core to guarantee seamless merge
    # -------------------------------------------------------------
    num_roots = 7
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.1, 0.1)
        reach = random.uniform(0.9, 1.35)
        
        end_x = math.cos(angle) * reach
        end_y = math.sin(angle) * reach
        mid_x = math.cos(angle) * (reach * 0.45) + random.uniform(-0.05, 0.05)
        mid_y = math.sin(angle) * (reach * 0.45) + random.uniform(-0.05, 0.05)

        root_pts = [
            (Vector((0.0, 0.0, 0.50)), 0.44),                             # Deep inside trunk base
            (Vector((mid_x * 0.4, mid_y * 0.4, 0.28)), 0.32),            # Flaring outward
            (Vector((mid_x, mid_y, 0.08)), 0.18),                         # Sweeping down to ground
            (Vector((end_x, end_y, -0.02)), 0.06),                        # Root tip in ground
        ]
        branch_curves.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Two main near-vertical limbs + center broken stub)
    # Overlap starts cleanly inside top of trunk (Z=1.45)
    # -------------------------------------------------------------
    left_main_pts = [
        (Vector((0.0, 0.0, 1.45)), 0.40),
        (Vector((-0.32, 0.10, 2.05)), 0.34),
        (Vector((-0.55, 0.06, 2.85)), 0.28),
        (Vector((-0.62, -0.05, 3.75)), 0.22),
        (Vector((-0.52, -0.12, 4.65)), 0.16),
        (Vector((-0.38, -0.04, 5.45)), 0.10),
        (Vector((-0.30, 0.0, 6.05)), 0.045),
    ]
    branch_curves.append(create_branch_curve(left_main_pts, "Main_Left"))

    right_main_pts = [
        (Vector((0.0, 0.0, 1.45)), 0.40),
        (Vector((0.34, -0.12, 2.10)), 0.35),
        (Vector((0.58, -0.04, 2.95)), 0.29),
        (Vector((0.64, 0.08, 3.85)), 0.23),
        (Vector((0.54, 0.14, 4.75)), 0.17),
        (Vector((0.40, 0.06, 5.55)), 0.11),
        (Vector((0.32, -0.02, 6.15)), 0.045),
    ]
    branch_curves.append(create_branch_curve(right_main_pts, "Main_Right"))

    center_stub_pts = [
        (Vector((0.0, 0.0, 1.45)), 0.32),
        (Vector((0.02, 0.03, 1.85)), 0.25),
        (Vector((0.04, 0.01, 2.20)), 0.17),
    ]
    branch_curves.append(create_branch_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. FULLY CONNECTED SECONDARY & TERTIARY BRANCHING
    # Start of every sub-branch is embedded inside its parent
    # -------------------------------------------------------------
    def grow_sub_branches(parent_pts, count, min_idx, max_idx):
        for k in range(count):
            idx = random.randint(min_idx, max_idx)
            start_p, parent_r = parent_pts[idx]

            p_prev = parent_pts[max(0, idx - 1)][0]
            p_next = parent_pts[min(len(parent_pts) - 1, idx + 1)][0]
            tangent = (p_next - p_prev).normalized()

            out_angle = random.uniform(0, 2.0 * math.pi)
            out_dir = Vector((math.cos(out_angle), math.sin(out_angle), random.uniform(0.2, 0.7))).normalized()
            grow_dir = (tangent * 0.3 + out_dir * 0.7).normalized()

            # Embedded start point inside parent radius to ensure no floating geometry
            embedded_start = start_p - grow_dir * (parent_r * 0.6)

            is_stub = (random.random() < 0.25)
            length = random.uniform(0.5, 0.9) if is_stub else random.uniform(1.2, 2.1)
            steps = 3 if is_stub else random.randint(4, 5)

            sub_pts = []
            curr_p = Vector(embedded_start)
            curr_r = parent_r * random.uniform(0.55, 0.68)
            curr_d = Vector(grow_dir)

            for step in range(steps + 1):
                sub_pts.append((Vector(curr_p), max(curr_r, 0.04)))
                if step < steps:
                    noise_v = Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0.05, 0.3)))
                    curr_d = (curr_d + noise_v * 0.4).normalized()
                    curr_p += curr_d * (length / steps)
                    curr_r *= 0.75

            branch_curves.append(create_branch_curve(sub_pts, f"SubBranch_{len(branch_curves)}"))

            # Fine twigs connected to sub-branches
            if not is_stub and len(sub_pts) > 3:
                num_twigs = random.randint(2, 3)
                for t in range(num_twigs):
                    t_idx = random.randint(1, len(sub_pts) - 2)
                    tp, tr = sub_pts[t_idx]
                    twig_dir = (curr_d + Vector((random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), random.uniform(0.1, 0.5)))).normalized()
                    
                    embedded_twig_start = tp - twig_dir * (tr * 0.6)
                    twig_len = random.uniform(0.45, 0.85)
                    twig_steps = 3

                    twig_pts = []
                    tw_p = Vector(embedded_twig_start)
                    tw_r = tr * 0.60
                    tw_d = Vector(twig_dir)
                    for tw_s in range(twig_steps + 1):
                        twig_pts.append((Vector(tw_p), max(tw_r, 0.035)))
                        if tw_s < twig_steps:
                            tw_p += tw_d * (twig_len / twig_steps)
                            tw_d = (tw_d + Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 0.1))).normalized()
                            tw_r *= 0.72
                    branch_curves.append(create_branch_curve(twig_pts, f"Twig_{len(branch_curves)}"))

    grow_sub_branches(left_main_pts, count=7, min_idx=1, max_idx=5)
    grow_sub_branches(right_main_pts, count=7, min_idx=1, max_idx=5)
    grow_sub_branches(trunk_pts, count=3, min_idx=1, max_idx=3)

    # -------------------------------------------------------------
    # 5. CONVERT AND MERGE INTO SINGLE CONTINUOUS MESH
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
    # 6. VOXEL REMESH (Welds all overlapping parts into a single seamless solid)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022
    remesh_mod.adaptivity = 0.002

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 7. ORGANIC BARK & ROT DISPLACEMENT VIA BMESH
    # Adds weathered texture, deep bark fissures, and rot hollows
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    knots = [
        (Vector((-0.15, 0.35, 1.10)), 0.38, 0.12),
        (Vector((0.25, -0.20, 1.60)), 0.30, 0.10),
        (Vector((-0.32, 0.15, 2.40)), 0.25, 0.08),
        (Vector((0.35, -0.10, 3.10)), 0.22, 0.07),
    ]

    for v in bm.verts:
        p = v.co
        z = p.z

        # Radial outward vector from vertical tree center
        rad_vec = Vector((p.x, p.y, 0.0))
        rad_dist = rad_vec.length
        rad_dir = rad_vec / rad_dist if rad_dist > 0.001 else Vector((1, 0, 0))

        # Deep bark fissures (stronger near trunk base, fading towards upper branches)
        bark_scale = 5.5
        n_bark = mathutils.noise.fractal(Vector((p.x * bark_scale, p.y * bark_scale, z * 0.9)), 2.0, 2.0, 3)
        trunk_height_factor = max(0.15, 1.0 - (z / 6.0) * 0.65)
        fissure_depth = (abs(n_bark) ** 1.3) * 0.028 * trunk_height_factor

        # Rot Cavity on lower trunk
        rot_indent = 0.0
        if 0.4 < z < 1.7:
            angle = math.atan2(p.y, p.x)
            angle_factor = math.cos(angle - 0.5)
            if angle_factor > 0.1:
                height_factor = math.sin(math.pi * (z - 0.4) / 1.3)
                rot_noise = mathutils.noise.noise(p * 4.0)
                rot_indent = -(angle_factor ** 2.0) * height_factor * (0.13 + 0.04 * rot_noise)

        # Micro wood roughness
        n_grain = mathutils.noise.noise(p * 11.0) * 0.007

        # Burls and Knots
        burl_disp = Vector((0, 0, 0))
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                dir_v = (p - k_pos).normalized() if dist > 0.0001 else Vector((1, 0, 0))
                burl_disp += dir_v * (w * k_str)

        v.co += rad_dir * (-fissure_depth + rot_indent + n_grain) + burl_disp

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # -------------------------------------------------------------
    # 8. FINAL SMOOTHING
    # -------------------------------------------------------------
    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.shade_smooth()

    tree_obj.location = (0, 0, 0)
    return tree_obj

if __name__ == "__main__":
    generate_dead_tree()
