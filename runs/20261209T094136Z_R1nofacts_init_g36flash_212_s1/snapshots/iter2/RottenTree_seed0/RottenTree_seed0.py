import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def clear_scene():
    """Deletes all default objects from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def eval_spline(knots, t):
    """
    Evaluates position, radius, and tangent vector along a sequence of (Vector, radius) knots.
    """
    t_clamped = max(0.0, min(1.0, t))
    seg_float = t_clamped * (len(knots) - 1)
    idx = int(seg_float)
    if idx >= len(knots) - 1:
        idx = len(knots) - 2
        local_t = 1.0
    else:
        local_t = seg_float - idx

    p0, r0 = knots[idx]
    p1, r1 = knots[idx + 1]

    pos = p0.lerp(p1, local_t)
    rad = r0 + (r1 - r0) * local_t
    tangent = (p1 - p0).normalized() if (p1 - p0).length > 1e-5 else Vector((0, 0, 1))

    return pos, rad, tangent

def create_branch_curve(knots_with_radius, name="Branch"):
    """Creates a 3D curve object with varying radius along its length."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 5
    curve_data.resolution_u = 10

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(knots_with_radius) - 1)

    for i, (pt, r) in enumerate(knots_with_radius):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.radius = max(r, 0.035)

    for bp in spline.bezier_points:
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_sub_branch(parent_knots, t_param, length, num_steps, is_stub=False):
    """Generates a child branch starting inside its parent branch."""
    pos, rad, tangent = eval_spline(parent_knots, t_param)

    rand_v = Vector((random.uniform(-1.0, 1.0), random.uniform(-1.0, 1.0), random.uniform(-0.1, 0.5)))
    out_dir = (rand_v - tangent * rand_v.dot(tangent)).normalized()
    if out_dir.length < 0.1:
        out_dir = Vector((1, 0, 0))

    grow_dir = (tangent * 0.35 + out_dir * 0.65).normalized()

    start_pos = pos - grow_dir * (rad * 0.6)
    start_rad = max(rad * random.uniform(0.5, 0.65), 0.04)

    sub_knots = []
    curr_pos = Vector(start_pos)
    curr_rad = start_rad
    curr_dir = Vector(grow_dir)
    step_len = length / max(1, num_steps)

    for s in range(num_steps + 1):
        sub_knots.append((Vector(curr_pos), max(curr_rad, 0.035)))
        if s < num_steps:
            noise = Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(-0.1, 0.2)))
            curr_dir = (curr_dir + noise * 0.35).normalized()
            curr_pos += curr_dir * step_len
            curr_rad *= 0.75 if not is_stub else 0.85

    return sub_knots

def generate_dead_tree():
    clear_scene()
    random.seed(42)

    branch_objects = []

    # -------------------------------------------------------------
    # 1. MAIN TRUNK
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 0.70),
        (Vector((0.03, -0.02, 0.4)), 0.58),
        (Vector((-0.03, 0.04, 0.8)), 0.50),
        (Vector((0.01, -0.02, 1.2)), 0.44),
        (Vector((0.0, 0.0, 1.5)), 0.41),
    ]
    branch_objects.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. FLARED ROOT BUTTRESSES
    # -------------------------------------------------------------
    num_roots = 8
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.1, 0.1)
        reach = random.uniform(1.0, 1.4)

        end_x = math.cos(angle) * reach
        end_y = math.sin(angle) * reach
        mid_x = math.cos(angle) * (reach * 0.45)
        mid_y = math.sin(angle) * (reach * 0.45)

        root_pts = [
            (Vector((0.0, 0.0, 0.5)), 0.45),
            (Vector((mid_x * 0.4, mid_y * 0.4, 0.28)), 0.32),
            (Vector((mid_x, mid_y, 0.06)), 0.18),
            (Vector((end_x, end_y, -0.05)), 0.06),
        ]
        branch_objects.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Main vertically shooting branches)
    # -------------------------------------------------------------
    left_main_pts = [
        (Vector((0.0, 0.0, 1.4)), 0.40),
        (Vector((-0.35, 0.08, 2.2)), 0.33),
        (Vector((-0.55, 0.03, 3.1)), 0.26),
        (Vector((-0.58, -0.08, 4.0)), 0.20),
        (Vector((-0.45, -0.10, 4.9)), 0.14),
        (Vector((-0.30, -0.03, 5.6)), 0.08),
        (Vector((-0.20, 0.0, 6.2)), 0.04),
    ]
    branch_objects.append(create_branch_curve(left_main_pts, "Main_Left"))

    right_main_pts = [
        (Vector((0.0, 0.0, 1.4)), 0.40),
        (Vector((0.35, -0.08, 2.2)), 0.33),
        (Vector((0.55, -0.03, 3.1)), 0.26),
        (Vector((0.58, 0.08, 4.0)), 0.20),
        (Vector((0.45, 0.10, 4.9)), 0.14),
        (Vector((0.30, 0.03, 5.6)), 0.08),
        (Vector((0.20, 0.0, 6.2)), 0.04),
    ]
    branch_objects.append(create_branch_curve(right_main_pts, "Main_Right"))

    center_stub_pts = [
        (Vector((0.0, 0.0, 1.4)), 0.33),
        (Vector((0.02, 0.03, 1.9)), 0.24),
        (Vector((0.04, 0.01, 2.3)), 0.14),
    ]
    branch_objects.append(create_branch_curve(center_stub_pts, "Center_Stub"))

    # -------------------------------------------------------------
    # 4. SECONDARY BARE BRANCHES & TWIGS
    # -------------------------------------------------------------
    def add_sub_branches(parent_pts, count):
        for _ in range(count):
            t_val = random.uniform(0.15, 0.85)
            is_stub = (random.random() < 0.25)
            length = random.uniform(0.5, 0.8) if is_stub else random.uniform(1.1, 1.8)
            steps = 3 if is_stub else random.randint(4, 5)

            sub_knots = generate_sub_branch(parent_pts, t_val, length, steps, is_stub=is_stub)
            branch_objects.append(create_branch_curve(sub_knots, f"Sub_{len(branch_objects)}"))

            if not is_stub and len(sub_knots) >= 4:
                num_twigs = random.randint(2, 3)
                for _ in range(num_twigs):
                    t_twig = random.uniform(0.3, 0.85)
                    twig_len = random.uniform(0.4, 0.7)
                    twig_knots = generate_sub_branch(sub_knots, t_twig, twig_len, num_steps=3, is_stub=False)
                    branch_objects.append(create_branch_curve(twig_knots, f"Twig_{len(branch_objects)}"))

    add_sub_branches(left_main_pts, count=7)
    add_sub_branches(right_main_pts, count=7)
    add_sub_branches(trunk_pts, count=3)

    # -------------------------------------------------------------
    # 5. CONVERT AND JOIN INTO SINGLE MESH
    # -------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for obj in branch_objects:
        obj.select_set(True)

    tree_obj = branch_objects[0]
    bpy.context.view_layer.objects.active = tree_obj

    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    tree_obj.name = "Rotten_Dead_Tree"

    # -------------------------------------------------------------
    # 6. VOXEL REMESH (Seamlessly merges all intersecting limbs)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.025
    remesh_mod.adaptivity = 0.0

    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # -------------------------------------------------------------
    # 7. PROCEDURAL DECAY, CAVITIES & BARK FISSURES (BMESH)
    # -------------------------------------------------------------
    mesh = tree_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for v in bm.verts:
        p = v.co
        z = p.z
        norm = v.normal

        # Weathered bark fissures (guaranteed positive base for float exponentiation)
        n_bark = mathutils.noise.noise(Vector((p.x * 5.0, p.y * 5.0, z * 1.5)))
        n_bark_pos = abs(n_bark)
        trunk_factor = max(0.1, 1.0 - (z / 6.2) * 0.7)
        fissure = - (n_bark_pos ** 1.4) * 0.022 * trunk_factor

        # Rot / Decay Cavity on lower trunk (localized deep indentation)
        rot_disp = 0.0
        if 0.35 < z < 1.55:
            rad_xy = math.sqrt(p.x * p.x + p.y * p.y) + 1e-5
            dir_factor = max(0.0, (p.x * 0.707 + p.y * 0.707) / rad_xy)
            h_factor = max(0.0, math.sin(math.pi * (z - 0.35) / 1.2))
            rot_noise = mathutils.noise.noise(p * 3.5)
            rot_disp = - (dir_factor ** 2.0) * h_factor * (0.055 + 0.02 * abs(rot_noise))

        # Micro surface wood roughness
        n_detail = mathutils.noise.noise(Vector((p.x * 12.0, p.y * 12.0, z * 8.0)))
        n_grain = (n_detail - 0.5) * 0.006

        v.co += norm * (fissure + rot_disp + n_grain)

    # Clean up isolated mesh fragments if any exist
    visited = set()
    islands = []
    for v in bm.verts:
        if v not in visited:
            island = []
            queue = [v]
            visited.add(v)
            while queue:
                curr = queue.pop()
                island.append(curr)
                for edge in curr.link_edges:
                    other = edge.other_vert(curr)
                    if other not in visited:
                        visited.add(other)
                        queue.append(other)
            islands.append(island)

    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        verts_to_delete = [v for island in islands[1:] for v in island]
        bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # -------------------------------------------------------------
    # 8. SHADE SMOOTH
    # -------------------------------------------------------------
    bpy.ops.object.shade_smooth()
    tree_obj.location = (0, 0, 0)
    return tree_obj

if __name__ == "__main__":
    generate_dead_tree()
