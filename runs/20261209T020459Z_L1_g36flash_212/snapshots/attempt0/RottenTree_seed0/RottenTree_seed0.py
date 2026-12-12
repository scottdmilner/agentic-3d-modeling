import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix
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
    curve_data.bevel_depth = 1.0  # Radii on points scale this bevel depth
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(points_with_radius) - 1)

    for i, (pt, r) in enumerate(points_with_radius):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.radius = r
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_dead_tree():
    clear_scene()
    random.seed(101)  # Fixed seed for consistent organic structure

    branch_curves = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK (Short, stout, gnarled base)
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 0.62),
        (Vector((0.04, -0.03, 0.35)), 0.56),
        (Vector((-0.03, 0.05, 0.75)), 0.50),
        (Vector((0.02, -0.02, 1.15)), 0.46),
        (Vector((0.0, 0.0, 1.45)), 0.43),
    ]
    branch_curves.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. ROOT FLARES (Gnarly flared roots gripping ground)
    # -------------------------------------------------------------
    num_roots = 6
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
        rad_dist = random.uniform(0.7, 1.0)
        end_x = math.cos(angle) * rad_dist
        end_y = math.sin(angle) * rad_dist
        mid_x = math.cos(angle) * (rad_dist * 0.5) + random.uniform(-0.06, 0.06)
        mid_y = math.sin(angle) * (rad_dist * 0.5) + random.uniform(-0.06, 0.06)

        root_pts = [
            (Vector((0.0, 0.0, 0.55)), 0.44),
            (Vector((mid_x, mid_y, 0.2)), 0.28),
            (Vector((end_x, end_y, 0.01)), 0.13),
            (Vector((end_x * 1.12, end_y * 1.12, -0.04)), 0.03),
        ]
        branch_curves.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Two near-vertical primary limbs)
    # -------------------------------------------------------------
    # Primary Left Limb (Shoots up to ~5.6m)
    left_main_pts = [
        (Vector((0.0, 0.0, 1.40)), 0.38),
        (Vector((-0.30, 0.12, 1.90)), 0.34),
        (Vector((-0.52, 0.08, 2.60)), 0.29),
        (Vector((-0.58, -0.04, 3.40)), 0.23),
        (Vector((-0.50, -0.12, 4.30)), 0.17),
        (Vector((-0.42, -0.06, 5.10)), 0.11),
        (Vector((-0.35, 0.0, 5.70)), 0.04),
    ]
    branch_curves.append(create_branch_curve(left_main_pts, "Main_Left"))

    # Primary Right Limb (Shoots up to ~5.9m)
    right_main_pts = [
        (Vector((0.0, 0.0, 1.40)), 0.40),
        (Vector((0.32, -0.14, 1.95)), 0.35),
        (Vector((0.55, -0.06, 2.70)), 0.30),
        (Vector((0.60, 0.10, 3.60)), 0.24),
        (Vector((0.52, 0.15, 4.50)), 0.18),
        (Vector((0.42, 0.08, 5.30)), 0.12),
        (Vector((0.36, -0.03, 5.95)), 0.05),
    ]
    branch_curves.append(create_branch_curve(right_main_pts, "Main_Right"))

    # Central Snapped Stump at the Fork (Dead fractured core)
    center_stub_pts = [
        (Vector((0.0, 0.0, 1.40)), 0.29),
        (Vector((0.03, 0.04, 1.75)), 0.23),
        (Vector((0.05, 0.02, 2.05)), 0.17),
    ]
    branch_curves.append(create_branch_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. SECONDARY & TERTIARY BRANCHING (Bare, weathered twigs)
    # -------------------------------------------------------------
    def grow_sub_branches(parent_pts, count, min_idx, max_idx):
        for k in range(count):
            idx = random.randint(min_idx, max_idx)
            start_p, parent_r = parent_pts[idx]

            # Compute growth vector pointing outward & upward
            p_prev = parent_pts[max(0, idx - 1)][0]
            p_next = parent_pts[min(len(parent_pts) - 1, idx + 1)][0]
            tangent = (p_next - p_prev).normalized()

            out_angle = random.uniform(0, 2.0 * math.pi)
            out_dir = Vector((math.cos(out_angle), math.sin(out_angle), random.uniform(0.1, 0.75))).normalized()
            grow_dir = (tangent * 0.3 + out_dir * 0.7).normalized()

            is_stub = (random.random() < 0.28)  # Snapped stub branch
            length = random.uniform(0.4, 0.8) if is_stub else random.uniform(1.3, 2.4)
            steps = 3 if is_stub else random.randint(5, 7)

            sub_pts = []
            curr_p = Vector(start_p)
            curr_r = parent_r * random.uniform(0.48, 0.62)
            curr_d = Vector(grow_dir)

            for step in range(steps + 1):
                sub_pts.append((Vector(curr_p), max(curr_r, 0.012)))
                if step < steps:
                    noise_v = Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(0.05, 0.35)))
                    curr_d = (curr_d + noise_v * 0.45).normalized()
                    curr_p += curr_d * (length / steps)
                    curr_r *= 0.73

            branch_curves.append(create_branch_curve(sub_pts, f"SubBranch_{len(branch_curves)}"))

            # Fine twigs branching off secondary limbs
            if not is_stub and len(sub_pts) > 3:
                num_twigs = random.randint(2, 4)
                for t in range(num_twigs):
                    t_idx = random.randint(1, len(sub_pts) - 2)
                    tp, tr = sub_pts[t_idx]
                    twig_dir = (curr_d + Vector((random.uniform(-0.85, 0.85), random.uniform(-0.85, 0.85), random.uniform(0.1, 0.5)))).normalized()
                    twig_len = random.uniform(0.4, 0.95)
                    twig_steps = 3

                    twig_pts = []
                    tw_p = Vector(tp)
                    tw_r = tr * 0.55
                    tw_d = Vector(twig_dir)
                    for tw_s in range(twig_steps + 1):
                        twig_pts.append((Vector(tw_p), max(tw_r, 0.005)))
                        if tw_s < twig_steps:
                            tw_p += tw_d * (twig_len / twig_steps)
                            tw_d = (tw_d + Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), 0.1))).normalized()
                            tw_r *= 0.68
                    branch_curves.append(create_branch_curve(twig_pts, f"Twig_{len(branch_curves)}"))

    # Grow sub-branches from Left Main Limb
    grow_sub_branches(left_main_pts, count=7, min_idx=1, max_idx=5)
    # Grow sub-branches from Right Main Limb
    grow_sub_branches(right_main_pts, count=8, min_idx=1, max_idx=5)
    # Grow lower trunk stubs
    grow_sub_branches(trunk_pts, count=3, min_idx=1, max_idx=3)

    # -------------------------------------------------------------
    # 5. CONVERT & JOIN ALL GEOMETRY INTO SINGLE MESH
    # -------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for obj in branch_curves:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = branch_curves[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()

    tree_obj = bpy.context.active_object
    tree_obj.name = "Rotten_Dead_Tree"

    # -------------------------------------------------------------
    # 6. VOXEL REMESH (Fuses overlapping branches organically)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022  # Precise resolution for fine twigs
    remesh_mod.adaptivity = 0.0

    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 7. PROCEDURAL VERTEX DISPLACEMENT (Decay, Bark Fissures, Rot Hollow)
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()

    # Define knot locations (burls/tumors on decaying wood)
    knots = [
        (Vector((-0.12, 0.38, 1.15)), 0.40, 0.14),
        (Vector((0.28, -0.22, 1.65)), 0.32, 0.11),
        (Vector((-0.35, 0.18, 2.50)), 0.28, 0.09),
        (Vector((0.40, -0.12, 3.20)), 0.25, 0.08),
    ]

    for v in bm.verts:
        p = v.co.copy()
        z = p.z

        # A. Deep Vertical Bark Fissures (longitudinal stretching)
        p_bark = Vector((p.x * 6.5, p.y * 6.5, p.z * 1.1))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 4)
        fissure_depth = (abs(n_bark) ** 1.35) * 0.038

        # B. Large Rot Decay Cavity / Hollow Split (Lower trunk to main fork)
        rot_indent = 0.0
        if 0.5 < z < 2.2:
            angle = math.atan2(p.y, p.x)
            angle_factor = math.cos(angle - 0.65)  # Rot cavern centered on front-right
            if angle_factor > 0.15:
                height_factor = math.sin(math.pi * (z - 0.5) / 1.7)
                rot_noise = mathutils.noise.fractal(p * 4.5, 2.0, 2.0, 3)
                rot_indent = -(angle_factor ** 2.2) * height_factor * (0.17 + 0.07 * rot_noise)

        # C. Micro Weathered Wood Roughness
        n_grain = mathutils.noise.noise(p * 14.0) * 0.012

        # D. Burls / Gnarled Knots
        burl_disp = Vector((0, 0, 0))
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                dir_v = (p - k_pos).normalized() if dist > 0.0001 else Vector((1, 0, 0))
                burl_disp += dir_v * (w * k_str)

        # Radial displacement direction
        rad_vec = Vector((p.x, p.y, 0.0))
        if rad_vec.length > 0.001:
            rad_vec.normalize()
        else:
            rad_vec = Vector((1, 0, 0))

        # Apply total combined vertex deformation
        total_disp = rad_vec * (-fissure_depth + rot_indent + n_grain) + burl_disp
        v.co += total_disp

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Set transform origin to trunk base
    tree_obj.location = (0, 0, 0)

    # -------------------------------------------------------------
    # 8. PROCEDURAL ROTTEN WOOD MATERIAL
    # -------------------------------------------------------------
    mat = bpy.data.materials.new(name="Rotten_Wood_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    principled_node = nodes.new(type='ShaderNodeBsdf')

    # Mottled dark brown-black rot texture
    noise_tex = nodes.new(type='ShaderNodeTexNoise')
    noise_tex.inputs['Scale'].default_value = 10.0
    noise_tex.inputs['Detail'].default_value = 10.0
    noise_tex.inputs['Roughness'].default_value = 0.75

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.15
    color_ramp.color_ramp.elements[0].color = (0.04, 0.03, 0.02, 1.0)  # Dark black-brown rot
    color_ramp.color_ramp.elements[1].position = 0.75
    color_ramp.color_ramp.elements[1].color = (0.16, 0.11, 0.07, 1.0)  # Weathered dark brown

    links.new(noise_tex.outputs['Color'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], principled_node.inputs['Base Color'])

    principled_node.inputs['Roughness'].default_value = 0.92

    links.new(principled_node.outputs['BSDF'], output_node.inputs['Surface'])

    if tree_obj.data.materials:
        tree_obj.data.materials[0] = mat
    else:
        tree_obj.data.materials.append(mat)

    return tree_obj

# Execute generator
if __name__ == "__main__":
    generate_dead_tree()
