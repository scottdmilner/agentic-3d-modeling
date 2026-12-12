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
    """Evaluates position, radius, and tangent vector along a sequence of (Vector, radius) knots."""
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
    """Creates a sealed 3D curve object with varying radius along its length."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.use_fill_caps = True
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 4
    curve_data.resolution_u = 8

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(knots_with_radius) - 1)

    for i, (pt, r) in enumerate(knots_with_radius):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.radius = max(r, 0.02)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

def generate_sub_branch(parent_knots, t_param, length, num_steps, is_stub=False, angle_hint=None):
    """Generates a child branch starting inside its parent branch for seamless joining."""
    pos, rad, tangent = eval_spline(parent_knots, t_param)

    if angle_hint is not None:
        out_dir = Vector((math.cos(angle_hint), math.sin(angle_hint), random.uniform(-0.1, 0.4))).normalized()
    else:
        rand_v = Vector((random.uniform(-1.0, 1.0), random.uniform(-1.0, 1.0), random.uniform(-0.1, 0.5)))
        out_dir = (rand_v - tangent * rand_v.dot(tangent)).normalized()
        if out_dir.length < 0.1:
            out_dir = Vector((1, 0, 0))

    grow_dir = (tangent * 0.35 + out_dir * 0.65).normalized()
    start_pos = pos - grow_dir * (rad * 0.4)
    start_rad = max(rad * random.uniform(0.55, 0.70), 0.03)

    sub_knots = []
    curr_pos = Vector(start_pos)
    curr_rad = start_rad
    curr_dir = Vector(grow_dir)
    step_len = length / max(1, num_steps)

    for s in range(num_steps + 1):
        sub_knots.append((Vector(curr_pos), max(curr_rad, 0.015)))
        if s < num_steps:
            crookedness = Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(-0.1, 0.3)))
            curr_dir = (curr_dir + crookedness * 0.35).normalized()
            curr_pos += curr_dir * step_len
            curr_rad *= 0.72 if not is_stub else 0.82

    return sub_knots

def generate_dead_tree():
    clear_scene()
    random.seed(101)

    branch_objects = []

    # -------------------------------------------------------------
    # 1. MAIN SOLID TAPERING TRUNK
    # -------------------------------------------------------------
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 0.58),
        (Vector((0.02, -0.02, 0.4)), 0.50),
        (Vector((-0.03, 0.03, 0.9)), 0.44),
        (Vector((0.01, -0.01, 1.4)), 0.40),
        (Vector((0.0, 0.0, 1.8)), 0.38),
    ]
    branch_objects.append(create_branch_curve(trunk_pts, "Trunk"))

    # -------------------------------------------------------------
    # 2. FLARED ORGANIC ROOT BUTTRESSES
    # -------------------------------------------------------------
    num_roots = 8
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.12, 0.12)
        reach = random.uniform(1.0, 1.4)

        end_x = math.cos(angle) * reach
        end_y = math.sin(angle) * reach
        mid_x = math.cos(angle) * (reach * 0.48)
        mid_y = math.sin(angle) * (reach * 0.48)

        root_pts = [
            (Vector((0.0, 0.0, 0.6)), 0.44),
            (Vector((mid_x * 0.45, mid_y * 0.45, 0.30)), 0.32),
            (Vector((mid_x, mid_y, 0.08)), 0.18),
            (Vector((end_x, end_y, -0.03)), 0.05),
        ]
        branch_objects.append(create_branch_curve(root_pts, f"Root_{i}"))

    # -------------------------------------------------------------
    # 3. PITCHFORK SILHOUETTE (Two vertical primary branches)
    # -------------------------------------------------------------
    left_main_pts = [
        (Vector((0.0, 0.0, 1.75)), 0.36),
        (Vector((-0.35, 0.05, 2.3)), 0.30),
        (Vector((-0.55, -0.05, 3.2)), 0.24),
        (Vector((-0.58, 0.08, 4.2)), 0.18),
        (Vector((-0.48, -0.04, 5.1)), 0.12),
        (Vector((-0.32, 0.02, 5.8)), 0.05),
    ]
    branch_objects.append(create_branch_curve(left_main_pts, "Main_Left"))

    right_main_pts = [
        (Vector((0.0, 0.0, 1.75)), 0.36),
        (Vector((0.35, -0.05, 2.3)), 0.30),
        (Vector((0.55, 0.05, 3.2)), 0.24),
        (Vector((0.58, -0.08, 4.2)), 0.18),
        (Vector((0.48, 0.04, 5.1)), 0.12),
        (Vector((0.32, -0.02, 5.8)), 0.05),
    ]
    branch_objects.append(create_branch_curve(right_main_pts, "Main_Right"))

    # Central broken snag top
    center_snag_pts = [
        (Vector((0.0, 0.0, 1.75)), 0.34),
        (Vector((0.02, 0.03, 2.15)), 0.28),
        (Vector((0.03, -0.02, 2.5)), 0.20),
    ]
    branch_objects.append(create_branch_curve(center_snag_pts, "Center_Snag"))

    # -------------------------------------------------------------
    # 4. SECONDARY BARE BRANCHES & TERTIARY TWIGS
    # -------------------------------------------------------------
    def populate_branches(parent_pts, count, is_main=True):
        for i in range(count):
            t_val = 0.15 + 0.75 * (i / max(1, count - 1)) + random.uniform(-0.05, 0.05)
            t_val = max(0.12, min(0.92, t_val))

            angle = random.uniform(0, 2.0 * math.pi)
            is_stub = (random.random() < 0.2)
            length = random.uniform(0.5, 0.9) if is_stub else random.uniform(1.2, 1.9)
            steps = 3 if is_stub else random.randint(4, 5)

            sub_knots = generate_sub_branch(parent_pts, t_val, length, steps, is_stub=is_stub, angle_hint=angle)
            branch_objects.append(create_branch_curve(sub_knots, f"Sub_{len(branch_objects)}"))

            # Fine twigs radiating from secondary branches
            if not is_stub and len(sub_knots) >= 3:
                num_twigs = random.randint(2, 4)
                for j in range(num_twigs):
                    t_twig = 0.3 + 0.6 * (j / max(1, num_twigs - 1))
                    twig_len = random.uniform(0.45, 0.8)
                    twig_knots = generate_sub_branch(sub_knots, t_twig, twig_len, num_steps=3, is_stub=False)
                    branch_objects.append(create_branch_curve(twig_knots, f"Twig_{len(branch_objects)}"))

    populate_branches(left_main_pts, count=6, is_main=True)
    populate_branches(right_main_pts, count=6, is_main=True)
    populate_branches(center_snag_pts, count=2, is_main=False)
    populate_branches(trunk_pts, count=3, is_main=False)

    # -------------------------------------------------------------
    # 5. CONVERT AND JOIN ALL SEALED BRANCHES INTO A SINGLE MESH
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
    # 6. VOXEL REMESH (Creates single seamless solid manifold mesh)
    # -------------------------------------------------------------
    remesh_mod = tree_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.03
    remesh_mod.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # Smooth voxel step artifacts
    smooth_mod = tree_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    # -------------------------------------------------------------
    # 7. PROCEDURAL BARK FISSURES, ROT CAVITIES & WEATHERING (BMESH)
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

        # 1. Radial fluting & longitudinal bark fissures on trunk & main limbs
        angle = math.atan2(p.y, p.x)
        b_noise = mathutils.noise.noise(Vector((p.x * 4.0, p.y * 4.0, z * 1.6)))
        fissure_pattern = math.sin(angle * 9.0 + b_noise * 3.5)

        trunk_weight = max(0.05, min(1.0, 1.3 - z / 5.5))
        bark_disp = fissure_pattern * 0.018 * trunk_weight

        # 2. Rot cavity / organic indentation at branch fork (around Z = 1.75)
        rot_disp = 0.0
        if 1.4 < z < 2.3:
            fork_dist = (Vector((p.x, p.y, z)) - Vector((0, 0, 1.85))).length
            if fork_dist < 0.6:
                decay_n = mathutils.noise.noise(p * 4.0)
                rot_disp = - (1.0 - (fork_dist / 0.6) ** 2) * (0.035 + 0.015 * decay_n)

        # 3. Fine wood grain & surface weathering roughness
        wood_noise = mathutils.noise.noise(Vector((p.x * 10.0, p.y * 10.0, z * 7.0)))
        grain_disp = (wood_noise - 0.5) * 0.010 * trunk_weight

        v.co += norm * (bark_disp + rot_disp + grain_disp)

    # Cleanup any loose mesh geometry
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
    # 8. FINAL SMOOTH SHADING
    # -------------------------------------------------------------
    bpy.ops.object.shade_smooth()
    tree_obj.location = (0, 0, 0)
    return tree_obj

if __name__ == "__main__":
    generate_dead_tree()
