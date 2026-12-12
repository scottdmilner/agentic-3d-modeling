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
    """Creates a 3D curve object with solid capped ends and varying radii along its length."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 6
    curve_data.use_fill_caps = True  # Ensures solid closed mesh volumes upon conversion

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

def generate_dead_tree():
    clear_scene()
    random.seed(101)

    branch_curves = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK (Thick, continuous central core)
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, -0.05)), 0.75),
        (Vector((0.0, 0.0, 0.35)), 0.68),
        (Vector((0.03, -0.02, 0.75)), 0.60),
        (Vector((-0.02, 0.03, 1.15)), 0.54),
        (Vector((0.01, -0.01, 1.55)), 0.50),
        (Vector((0.0, 0.0, 1.85)), 0.46),
    ]
    branch_curves.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. ROOT FLARES (Continuous flared roots deeply embedded in trunk)
    # -------------------------------------------------------------
    num_roots = 7
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.1, 0.1)
        rad_dist = random.uniform(0.8, 1.1)
        end_x = math.cos(angle) * rad_dist
        end_y = math.sin(angle) * rad_dist
        mid_x = math.cos(angle) * (rad_dist * 0.5) + random.uniform(-0.04, 0.04)
        mid_y = math.sin(angle) * (rad_dist * 0.5) + random.uniform(-0.04, 0.04)

        root_pts = [
            (Vector((0.0, 0.0, 0.60)), 0.50),
            (Vector((mid_x, mid_y, 0.25)), 0.35),
            (Vector((end_x, end_y, 0.03)), 0.18),
            (Vector((end_x * 1.1, end_y * 1.1, -0.05)), 0.08),
        ]
        branch_curves.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Primary limbs rooted deep inside trunk)
    # -------------------------------------------------------------
    # Left Primary Limb (starts deep inside trunk at z=1.10)
    left_main_pts = [
        (Vector((0.0, 0.0, 1.10)), 0.48),
        (Vector((-0.28, 0.10, 1.75)), 0.42),
        (Vector((-0.52, 0.06, 2.50)), 0.35),
        (Vector((-0.60, -0.04, 3.35)), 0.28),
        (Vector((-0.50, -0.10, 4.25)), 0.22),
        (Vector((-0.40, -0.05, 5.05)), 0.16),
        (Vector((-0.33, 0.0, 5.75)), 0.09),
    ]
    branch_curves.append(create_branch_curve(left_main_pts, "Main_Left"))

    # Right Primary Limb (starts deep inside trunk at z=1.10)
    right_main_pts = [
        (Vector((0.0, 0.0, 1.10)), 0.48),
        (Vector((0.30, -0.12, 1.80)), 0.42),
        (Vector((0.55, -0.05, 2.60)), 0.35),
        (Vector((0.62, 0.08, 3.50)), 0.28),
        (Vector((0.52, 0.12, 4.40)), 0.22),
        (Vector((0.42, 0.06, 5.20)), 0.16),
        (Vector((0.35, -0.02, 5.90)), 0.09),
    ]
    branch_curves.append(create_branch_curve(right_main_pts, "Main_Right"))

    # Central Broken Stub at the Fork
    center_stub_pts = [
        (Vector((0.0, 0.0, 1.10)), 0.42),
        (Vector((0.02, 0.03, 1.65)), 0.32),
        (Vector((0.04, 0.02, 2.15)), 0.22),
    ]
    branch_curves.append(create_branch_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. SECONDARY & TERTIARY BRANCHING (With deep parent insertion)
    # -------------------------------------------------------------
    def grow_sub_branches(parent_pts, count, min_idx, max_idx):
        for k in range(count):
            idx = random.randint(min_idx, max_idx)
            start_p, parent_r = parent_pts[idx]

            p_prev = parent_pts[max(0, idx - 1)][0]
            p_next = parent_pts[min(len(parent_pts) - 1, idx + 1)][0]
            tangent = (p_next - p_prev).normalized()

            out_angle = random.uniform(0, 2.0 * math.pi)
            out_dir = Vector((math.cos(out_angle), math.sin(out_angle), random.uniform(0.15, 0.65))).normalized()
            grow_dir = (tangent * 0.3 + out_dir * 0.7).normalized()

            is_stub = (random.random() < 0.2)
            length = random.uniform(0.6, 1.0) if is_stub else random.uniform(1.3, 2.2)
            steps = 3 if is_stub else random.randint(4, 5)

            sub_pts = []
            # Start deeply inside parent volume to guarantee intersection
            start_embedded = start_p - grow_dir * (parent_r * 1.2)
            sub_pts.append((start_embedded, parent_r * 0.75))

            curr_p = Vector(start_p)
            curr_r = max(parent_r * random.uniform(0.55, 0.7), 0.08)
            curr_d = Vector(grow_dir)

            for step in range(steps + 1):
                sub_pts.append((Vector(curr_p), max(curr_r, 0.05)))
                if step < steps:
                    noise_v = Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), random.uniform(0.05, 0.25)))
                    curr_d = (curr_d + noise_v * 0.35).normalized()
                    curr_p += curr_d * (length / steps)
                    curr_r = max(curr_r * 0.75, 0.05)

            branch_curves.append(create_branch_curve(sub_pts, f"SubBranch_{len(branch_curves)}"))

            # Fine twigs attached to sub-branches
            if not is_stub and len(sub_pts) > 3:
                num_twigs = random.randint(1, 2)
                for t in range(num_twigs):
                    t_idx = random.randint(2, len(sub_pts) - 2)
                    tp, tr = sub_pts[t_idx]
                    twig_dir = (curr_d + Vector((random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), random.uniform(0.1, 0.4)))).normalized()
                    twig_len = random.uniform(0.5, 0.9)
                    twig_steps = 3

                    twig_pts = []
                    # Embed twig origin deep inside parent sub-branch
                    twig_pts.append((tp - twig_dir * (tr * 1.2), tr * 0.8))

                    tw_p = Vector(tp)
                    tw_r = max(tr * 0.65, 0.045)
                    tw_d = Vector(twig_dir)
                    for tw_s in range(twig_steps + 1):
                        twig_pts.append((Vector(tw_p), max(tw_r, 0.04)))
                        if tw_s < twig_steps:
                            tw_p += tw_d * (twig_len / twig_steps)
                            tw_d = (tw_d + Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 0.1))).normalized()
                            tw_r = max(tw_r * 0.72, 0.04)
                    branch_curves.append(create_branch_curve(twig_pts, f"Twig_{len(branch_curves)}"))

    grow_sub_branches(left_main_pts, count=7, min_idx=1, max_idx=5)
    grow_sub_branches(right_main_pts, count=7, min_idx=1, max_idx=5)
    grow_sub_branches(trunk_pts, count=3, min_idx=1, max_idx=4)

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
    # 6. VOXEL REMESH (Fuses all intersecting branches into 1 solid mesh)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.025
    remesh_mod.adaptivity = 0.005

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # Failsafe: keep only the main connected mesh island (removes any loose voxels)
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    visited = set()
    islands = []
    for v in bm.verts:
        if v not in visited:
            island = []
            stack = [v]
            visited.add(v)
            while stack:
                curr = stack.pop()
                island.append(curr)
                for edge in curr.link_edges:
                    other = edge.other_vert(curr)
                    if other not in visited:
                        visited.add(other)
                        stack.append(other)
            islands.append(island)

    if len(islands) > 1:
        islands.sort(key=lambda isl: len(isl), reverse=True)
        verts_to_delete = []
        for isl in islands[1:]:
            verts_to_delete.extend(isl)
        bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')
        bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # -------------------------------------------------------------
    # 7. PROCEDURAL DECAY & BARK DISPLACEMENT
    # -------------------------------------------------------------
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    knots = [
        (Vector((-0.12, 0.38, 1.15)), 0.38, 0.12),
        (Vector((0.28, -0.22, 1.65)), 0.30, 0.10),
        (Vector((-0.35, 0.18, 2.50)), 0.25, 0.08),
        (Vector((0.40, -0.12, 3.20)), 0.22, 0.07),
    ]

    for v in bm.verts:
        p = v.co
        z = p.z
        n = v.normal

        # Deep bark fissures (vertical grooving along vertex normals)
        p_bark = Vector((p.x * 5.0, p.y * 5.0, p.z * 1.5))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 3)
        fissure_depth = (abs(n_bark) ** 1.3) * 0.02

        # Rot Cavity in main trunk
        rot_indent = 0.0
        if 0.5 < z < 2.0:
            angle = math.atan2(p.y, p.x)
            angle_factor = math.cos(angle - 0.65)
            if angle_factor > 0.2:
                height_factor = math.sin(math.pi * (z - 0.5) / 1.5)
                rot_noise = mathutils.noise.noise(p * 3.5)
                rot_indent = -(angle_factor ** 2.0) * height_factor * (0.035 + 0.015 * rot_noise)

        # Micro wood grain roughness
        n_grain = mathutils.noise.noise(p * 12.0) * 0.006

        # Burls / Knots
        burl_disp = 0.0
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                burl_disp += w * k_str

        disp = -fissure_depth + rot_indent + n_grain + burl_disp
        v.co += n * disp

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
