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
    """Creates a 3D curve object with varying radii along its length and solid end caps."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.use_fill_caps = True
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
        bp.radius = r

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def remove_disconnected_parts(tree_obj):
    """Removes any isolated mesh components not connected to the main tree base."""
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    # Find root vertices near origin/trunk base
    base_verts = [v for v in bm.verts if v.co.z < 0.6 and (v.co.x**2 + v.co.y**2) < 1.5]
    if not base_verts:
        base_verts = [min(bm.verts, key=lambda v: v.co.length)]

    visited = set(base_verts)
    queue = list(base_verts)

    idx = 0
    while idx < len(queue):
        curr = queue[idx]
        idx += 1
        for edge in curr.link_edges:
            other = edge.other_vert(curr)
            if other not in visited:
                visited.add(other)
                queue.append(other)

    unconnected = [v for v in bm.verts if v not in visited]
    if unconnected:
        bmesh.ops.delete(bm, geom=unconnected, context='VERTS')

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

def generate_dead_tree():
    clear_scene()
    random.seed(101)

    branch_curves = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK (Short, stout, gnarled base)
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 0.70),
        (Vector((0.04, -0.03, 0.35)), 0.62),
        (Vector((-0.03, 0.05, 0.75)), 0.55),
        (Vector((0.02, -0.02, 1.15)), 0.50),
        (Vector((0.0, 0.0, 1.45)), 0.46),
    ]
    branch_curves.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. ROOT FLARES (Gnarly flared roots gripping ground)
    # -------------------------------------------------------------
    num_roots = 6
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
        rad_dist = random.uniform(0.75, 1.05)
        end_x = math.cos(angle) * rad_dist
        end_y = math.sin(angle) * rad_dist
        mid_x = math.cos(angle) * (rad_dist * 0.5) + random.uniform(-0.05, 0.05)
        mid_y = math.sin(angle) * (rad_dist * 0.5) + random.uniform(-0.05, 0.05)

        root_pts = [
            (Vector((0.0, 0.0, 0.45)), 0.52),  # Deep connection inside trunk
            (Vector((mid_x, mid_y, 0.20)), 0.35),
            (Vector((end_x, end_y, 0.02)), 0.18),
            (Vector((end_x * 1.12, end_y * 1.12, -0.04)), 0.08),
        ]
        branch_curves.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Two near-vertical primary limbs)
    # -------------------------------------------------------------
    # Primary Left Limb
    left_main_pts = [
        (Vector((0.0, 0.0, 1.30)), 0.46),
        (Vector((-0.30, 0.12, 1.90)), 0.40),
        (Vector((-0.52, 0.08, 2.60)), 0.34),
        (Vector((-0.58, -0.04, 3.40)), 0.28),
        (Vector((-0.50, -0.12, 4.30)), 0.22),
        (Vector((-0.42, -0.06, 5.10)), 0.16),
        (Vector((-0.35, 0.0, 5.70)), 0.10),
    ]
    branch_curves.append(create_branch_curve(left_main_pts, "Main_Left"))

    # Primary Right Limb
    right_main_pts = [
        (Vector((0.0, 0.0, 1.30)), 0.46),
        (Vector((0.32, -0.14, 1.95)), 0.41),
        (Vector((0.55, -0.06, 2.70)), 0.35),
        (Vector((0.60, 0.10, 3.60)), 0.29),
        (Vector((0.52, 0.15, 4.50)), 0.23),
        (Vector((0.42, 0.08, 5.30)), 0.17),
        (Vector((0.36, -0.03, 5.95)), 0.10),
    ]
    branch_curves.append(create_branch_curve(right_main_pts, "Main_Right"))

    # Central Snapped Stump at the Fork
    center_stub_pts = [
        (Vector((0.0, 0.0, 1.30)), 0.38),
        (Vector((0.03, 0.04, 1.75)), 0.28),
        (Vector((0.05, 0.02, 2.05)), 0.20),
    ]
    branch_curves.append(create_branch_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. SECONDARY & TERTIARY BRANCHING WITH FULL OVERLAP
    # -------------------------------------------------------------
    def grow_sub_branches(parent_pts, count, min_idx, max_idx):
        for k in range(count):
            idx = random.randint(min_idx, max_idx)
            start_p, parent_r = parent_pts[idx]

            p_prev = parent_pts[max(0, idx - 1)][0]
            p_next = parent_pts[min(len(parent_pts) - 1, idx + 1)][0]
            tangent = (p_next - p_prev).normalized()

            out_angle = random.uniform(0, 2.0 * math.pi)
            out_dir = Vector((math.cos(out_angle), math.sin(out_angle), random.uniform(0.1, 0.75))).normalized()
            grow_dir = (tangent * 0.3 + out_dir * 0.7).normalized()

            is_stub = (random.random() < 0.25)
            length = random.uniform(0.5, 0.9) if is_stub else random.uniform(1.4, 2.5)
            steps = 3 if is_stub else random.randint(4, 6)

            sub_pts = []
            # Deeply embed start point inside parent branch volume
            embed_p = start_p - grow_dir * (parent_r * 0.8)
            curr_p = Vector(embed_p)
            curr_r = parent_r * random.uniform(0.65, 0.80)
            curr_d = Vector(grow_dir)

            sub_pts.append((Vector(curr_p), max(curr_r, 0.06)))
            curr_p = Vector(start_p)
            sub_pts.append((Vector(curr_p), max(curr_r * 0.9, 0.055)))

            for step in range(1, steps + 1):
                noise_v = Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0.05, 0.3)))
                curr_d = (curr_d + noise_v * 0.4).normalized()
                curr_p += curr_d * (length / steps)
                curr_r *= 0.80
                sub_pts.append((Vector(curr_p), max(curr_r, 0.045)))

            branch_curves.append(create_branch_curve(sub_pts, f"SubBranch_{len(branch_curves)}"))

            # Fine twigs attached to sub-branch
            if not is_stub and len(sub_pts) > 3:
                num_twigs = random.randint(1, 3)
                for t in range(num_twigs):
                    t_idx = random.randint(2, len(sub_pts) - 2)
                    tp, tr = sub_pts[t_idx]
                    twig_dir = (curr_d + Vector((random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.8), random.uniform(0.1, 0.5)))).normalized()
                    twig_len = random.uniform(0.4, 0.85)
                    twig_steps = 3

                    twig_pts = []
                    tw_embed = tp - twig_dir * (tr * 0.8)
                    tw_p = Vector(tw_embed)
                    tw_r = tr * 0.75
                    tw_d = Vector(twig_dir)
                    twig_pts.append((Vector(tw_p), max(tw_r, 0.04)))
                    tw_p = Vector(tp)
                    twig_pts.append((Vector(tw_p), max(tw_r * 0.9, 0.038)))

                    for tw_s in range(1, twig_steps + 1):
                        tw_p += tw_d * (twig_len / twig_steps)
                        tw_d = (tw_d + Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 0.1))).normalized()
                        tw_r *= 0.78
                        twig_pts.append((Vector(tw_p), max(tw_r, 0.035)))

                    branch_curves.append(create_branch_curve(twig_pts, f"Twig_{len(branch_curves)}"))

    grow_sub_branches(left_main_pts, count=6, min_idx=1, max_idx=5)
    grow_sub_branches(right_main_pts, count=7, min_idx=1, max_idx=5)
    grow_sub_branches(trunk_pts, count=3, min_idx=1, max_idx=3)

    # -------------------------------------------------------------
    # 5. CONVERT & JOIN ALL GEOMETRY INTO SINGLE MESH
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
    # 6. VOXEL REMESH (Fuses all intersecting parts into 1 solid shell)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.018  # Resolution guarantees seamless fusion
    remesh_mod.adaptivity = 0.0

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # Ensure 100% single connected island
    remove_disconnected_parts(tree_obj)

    # -------------------------------------------------------------
    # 7. PROCEDURAL VERTEX DISPLACEMENT FOR DECAY & BARK TEXTURE
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    knots = [
        (Vector((-0.12, 0.38, 1.15)), 0.40, 0.14),
        (Vector((0.28, -0.22, 1.65)), 0.32, 0.11),
        (Vector((-0.35, 0.18, 2.50)), 0.28, 0.09),
        (Vector((0.40, -0.12, 3.20)), 0.25, 0.08),
    ]

    for v in bm.verts:
        p = v.co
        z = p.z

        # Deep bark fissures
        p_bark = Vector((p.x * 6.0, p.y * 6.0, p.z * 1.0))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 3)
        fissure_depth = (abs(n_bark) ** 1.35) * 0.03

        # Rot Cavity on main trunk
        rot_indent = 0.0
        if 0.5 < z < 2.0:
            angle = math.atan2(p.y, p.x)
            angle_factor = math.cos(angle - 0.65)
            if angle_factor > 0.15:
                height_factor = math.sin(math.pi * (z - 0.5) / 1.5)
                rot_noise = mathutils.noise.noise(p * 4.5)
                rot_indent = -(angle_factor ** 2.2) * height_factor * (0.14 + 0.05 * rot_noise)

        # Micro wood roughness
        n_grain = mathutils.noise.noise(p * 10.0) * 0.008

        # Burls / Knots displacement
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

        v.co += rad_vec * (-fissure_depth + rot_indent + n_grain) + burl_disp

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
