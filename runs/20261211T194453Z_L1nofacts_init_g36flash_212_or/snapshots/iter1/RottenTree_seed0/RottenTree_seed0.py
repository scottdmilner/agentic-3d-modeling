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

def create_poly_curve(points_with_radius, name="Branch"):
    """Creates a 3D Poly curve object with varying radii along its length."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 6

    spline = curve_data.splines.new('POLY')
    spline.points.add(len(points_with_radius) - 1)

    for i, (pt, r) in enumerate(points_with_radius):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[i].radius = r

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def sample_curve_point(pts_with_r, t_param):
    """Samples a position and radius along a sequence of (Vector, radius) points."""
    total_segments = len(pts_with_r) - 1
    exact_idx = t_param * total_segments
    idx = int(exact_idx)
    idx = max(0, min(total_segments - 1, idx))
    frac = exact_idx - idx

    p0, r0 = pts_with_r[idx]
    p1, r1 = pts_with_r[min(idx + 1, total_segments)]

    pos = p0.lerp(p1, frac)
    r = (1.0 - frac) * r0 + frac * r1
    tangent = (p1 - p0).normalized() if (p1 - p0).length > 0.0001 else Vector((0, 0, 1))

    return pos, r, tangent

def grow_sub_branch(parent_pts, t_param, length, num_steps, initial_angle_offset, radius_factor=0.55):
    """Grows a sub-branch originating directly inside parent curve geometry."""
    start_pos, parent_r, tangent = sample_curve_point(parent_pts, t_param)

    # Outward radial direction relative to tree center
    radial = Vector((start_pos.x, start_pos.y, 0.0))
    if radial.length < 0.05:
        radial = Vector((math.cos(initial_angle_offset), math.sin(initial_angle_offset), 0.2))
    radial.normalize()

    grow_dir = (tangent * 0.25 + radial * 0.75).normalized()
    rot_q = mathutils.Quaternion(tangent, initial_angle_offset)
    grow_dir = rot_q @ grow_dir

    sub_pts = []
    curr_p = Vector(start_pos)
    curr_r = max(parent_r * radius_factor, 0.024)
    step_len = length / float(num_steps)

    sub_pts.append((Vector(curr_p), curr_r))

    curr_dir = Vector(grow_dir)
    for step in range(num_steps):
        noise = Vector((
            random.uniform(-0.35, 0.35),
            random.uniform(-0.35, 0.35),
            random.uniform(-0.10, 0.35)
        ))
        curr_dir = (curr_dir + noise * 0.45).normalized()
        curr_p += curr_dir * step_len
        curr_r = max(curr_r * 0.80, 0.020)
        sub_pts.append((Vector(curr_p), curr_r))

    return sub_pts

def generate_dead_tree():
    clear_scene()
    random.seed(101)

    branch_curves = []

    # -------------------------------------------------------------
    # 1. MAIN SOLID TRUNK
    # -------------------------------------------------------------
    trunk_pts = []
    num_trunk_pts = 14
    for i in range(num_trunk_pts):
        t = i / float(num_trunk_pts - 1)
        z = t * 1.35
        x = math.sin(t * math.pi * 1.2) * 0.03
        y = math.cos(t * math.pi * 1.0) * 0.03
        r = 0.56 * (1.0 - 0.28 * t) # Tapers from 0.56 to 0.40
        trunk_pts.append((Vector((x, y, z)), r))

    branch_curves.append(create_poly_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. HEAVY ROOT FLARES
    # -------------------------------------------------------------
    num_roots = 7
    for i in range(num_roots):
        angle = (i / float(num_roots)) * 2.0 * math.pi + random.uniform(-0.12, 0.12)
        rad_dist = random.uniform(0.85, 1.25)

        root_pts = []
        steps = 8
        for s in range(steps + 1):
            st = s / float(steps)
            rx = math.cos(angle) * (rad_dist * st)
            ry = math.sin(angle) * (rad_dist * st)
            rz = 0.45 * ((1.0 - st) ** 1.7)
            rx += math.sin(st * 3.5) * 0.02
            ry += math.cos(st * 3.5) * 0.02
            rr = 0.36 * (1.0 - 0.78 * st)
            rr = max(rr, 0.03)
            root_pts.append((Vector((rx, ry, rz)), rr))

        branch_curves.append(create_poly_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Two vertical primary limbs + center stub)
    # -------------------------------------------------------------
    # Primary Left Limb (curves outward to x = -0.62, then shoots up vertically)
    left_main_pts = []
    num_limb_pts = 22
    for i in range(num_limb_pts):
        t = i / float(num_limb_pts - 1)
        z = 1.30 + t * 3.50  # z goes from 1.30 to 4.80
        x_offset = -0.62 * math.sin((t ** 0.65) * math.pi * 0.8)
        y_offset = 0.06 * math.sin(t * math.pi * 1.5) - (t * 0.08)
        r = max(0.38 * (1.0 - 0.74 * t), 0.024)
        left_main_pts.append((Vector((x_offset, y_offset, z)), r))

    branch_curves.append(create_poly_curve(left_main_pts, "Main_Left"))

    # Primary Right Limb (curves outward to x = +0.65, then shoots up vertically)
    right_main_pts = []
    for i in range(num_limb_pts):
        t = i / float(num_limb_pts - 1)
        z = 1.30 + t * 3.70  # z goes from 1.30 to 5.00
        x_offset = 0.65 * math.sin((t ** 0.65) * math.pi * 0.8)
        y_offset = -0.05 * math.sin(t * math.pi * 1.4) + (t * 0.06)
        r = max(0.38 * (1.0 - 0.74 * t), 0.024)
        right_main_pts.append((Vector((x_offset, y_offset, z)), r))

    branch_curves.append(create_poly_curve(right_main_pts, "Main_Right"))

    # Central Snapped Stump at the Fork
    center_stub_pts = []
    for i in range(8):
        t = i / 7.0
        z = 1.30 + t * 0.65
        x = 0.02 * math.sin(t * 2.5)
        y = 0.02 * math.cos(t * 2.5)
        r = max(0.28 * (1.0 - 0.50 * t), 0.06)
        center_stub_pts.append((Vector((x, y, z)), r))

    branch_curves.append(create_poly_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. SECONDARY BRANCHES & FINE TWIGS
    # -------------------------------------------------------------
    all_secondary_pts = []

    # Grow secondary branches off Left Main Limb
    left_t_params = [0.18, 0.30, 0.42, 0.55, 0.68, 0.80, 0.90]
    for idx, t_p in enumerate(left_t_params):
        angle_off = (idx * 1.9) + random.uniform(-0.3, 0.3)
        length = random.uniform(1.2, 2.1)
        sub_p = grow_sub_branch(left_main_pts, t_param=t_p, length=length, num_steps=5, initial_angle_offset=angle_off)
        branch_curves.append(create_poly_curve(sub_p, f"Sub_Left_{idx}"))
        all_secondary_pts.append(sub_p)

    # Grow secondary branches off Right Main Limb
    right_t_params = [0.20, 0.32, 0.45, 0.58, 0.70, 0.82, 0.92]
    for idx, t_p in enumerate(right_t_params):
        angle_off = (idx * 2.1) + math.pi + random.uniform(-0.3, 0.3)
        length = random.uniform(1.2, 2.2)
        sub_p = grow_sub_branch(right_main_pts, t_param=t_p, length=length, num_steps=5, initial_angle_offset=angle_off)
        branch_curves.append(create_poly_curve(sub_p, f"Sub_Right_{idx}"))
        all_secondary_pts.append(sub_p)

    # Grow broken lower stubs on Trunk
    for idx, t_p in enumerate([0.45, 0.70, 0.85]):
        angle_off = random.uniform(0, 2.0 * math.pi)
        sub_p = grow_sub_branch(trunk_pts, t_param=t_p, length=0.55, num_steps=3, initial_angle_offset=angle_off, radius_factor=0.4)
        branch_curves.append(create_poly_curve(sub_p, f"Trunk_Stub_{idx}"))

    # Grow fine twigs off secondary branches
    for idx, sec_pts in enumerate(all_secondary_pts):
        num_twigs = random.randint(1, 2)
        for tw in range(num_twigs):
            tw_t = random.uniform(0.35, 0.85)
            tw_angle = random.uniform(0, 2.0 * math.pi)
            tw_length = random.uniform(0.45, 0.85)
            twig_p = grow_sub_branch(sec_pts, t_param=tw_t, length=tw_length, num_steps=3, initial_angle_offset=tw_angle, radius_factor=0.6)
            branch_curves.append(create_poly_curve(twig_p, f"Twig_{idx}_{tw}"))

    # -------------------------------------------------------------
    # 5. CONVERT AND JOIN ALL GEOMETRY INTO SINGLE MESH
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
    # 6. VOXEL REMESH TO FUSE OVERLAPPING BRANCHES
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022
    remesh_mod.adaptivity = 0.0

    with bpy.context.temp_override(object=tree_obj, active_object=tree_obj):
        bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 7. PROCEDURAL DECAY AND BARK DISPLACEMENT
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    knots = [
        (Vector((0.0, 0.0, 1.30)), 0.45, 0.04),
        (Vector((-0.45, 0.0, 2.30)), 0.30, 0.03),
        (Vector((0.48, 0.0, 2.50)), 0.30, 0.03),
        (Vector((0.0, 0.0, 0.70)), 0.50, 0.05),
    ]

    for v in bm.verts:
        p = v.co
        norm = v.normal.copy()
        if norm.length < 0.0001:
            norm = Vector((0, 0, 1))
        else:
            norm.normalize()

        # Deep longitudinal bark fissures
        p_bark = Vector((p.x * 10.0, p.y * 10.0, p.z * 2.2))
        n_bark = mathutils.noise.fractal(p_bark, 2.0, 2.0, 4)
        fissure_disp = (n_bark - 0.15) * 0.022

        # Wood rot roughness
        p_rot = p * 8.0
        n_rot = mathutils.noise.noise(p_rot) * 0.012

        # Burls and knot swells
        burl_disp = 0.0
        for k_pos, k_rad, k_str in knots:
            dist = (p - k_pos).length
            if dist < k_rad:
                w = ((1.0 - dist / k_rad) ** 2)
                burl_disp += w * k_str

        total_disp = fissure_disp + n_rot + burl_disp
        # Clamp negative displacement to prevent mesh inward collapse
        total_disp = max(total_disp, -0.018)

        v.co += norm * total_disp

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
