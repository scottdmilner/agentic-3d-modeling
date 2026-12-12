import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler, Quaternion

def build_rotten_dead_tree():
    # 1. Clear default scene cleanly
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for c in list(bpy.data.curves):
        bpy.data.curves.remove(c)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

    random.seed(101)

    # 2. Build 3D Curve framework for branching structure
    curve_data = bpy.data.curves.new(name='DeadTreeCurveData', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 1.0  # Point radius directly scales thickness
    curve_data.bevel_resolution = 5  # 12-sided cylinder cross section

    def add_spline(points_with_radius):
        spline = curve_data.splines.new('POLY')
        spline.points.add(len(points_with_radius) - 1)
        for i, (pt, r) in enumerate(points_with_radius):
            p = spline.points[i]
            p.co = (pt.x, pt.y, pt.z, 1.0)
            p.radius = max(r, 0.007)

    # --- Trunk Base & Fork ---
    trunk_pts = []
    n_trunk = 16
    h_trunk = 1.85
    for i in range(n_trunk + 1):
        t = i / n_trunk
        z = t * h_trunk
        # Gnarled trunk curve offset
        x = math.sin(t * math.pi * 2.0) * 0.05 + math.cos(t * math.pi * 4.0) * 0.02
        y = math.cos(t * math.pi * 1.5) * 0.04
        if t < 0.25:
            # Flare outward towards base roots
            r = 0.38 * (1.0 + (0.25 - t) * 1.7)
        else:
            r = 0.38 * (1.0 - t * 0.44)
        trunk_pts.append((Vector((x, y, z)), r))
    add_spline(trunk_pts)
    fork_pt = trunk_pts[-1][0]

    # --- Weathered Root Flares (Anchored at Z=0) ---
    n_roots = 6
    for r_i in range(n_roots):
        angle = (r_i / n_roots) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
        root_pts = []
        r_len = random.uniform(0.65, 0.95)
        steps = 10
        for s in range(steps + 1):
            rt = s / steps
            dist = rt * r_len
            rx = math.cos(angle) * dist
            ry = math.sin(angle) * dist
            rz = 0.32 * math.exp(-rt * 3.8) - 0.02
            rx += math.sin(rt * 7.0) * 0.04
            ry += math.cos(rt * 7.0) * 0.04
            rad = 0.25 * (1.0 - rt * 0.72)
            root_pts.append((Vector((rx, ry, max(0.0, rz))), max(rad, 0.02)))
        add_spline(root_pts)

    # --- Pitchfork Primary Arms (Arm A: Right, Arm B: Left) ---
    # Arm A: Leans right then shoots sharply upwards
    arm_a_pts = []
    n_arm = 22
    curr_p = Vector(fork_pt)
    curr_d = Vector((0.32, 0.08, 0.88)).normalized()
    r_arm_a = 0.20
    step_l = 2.7 / n_arm
    for i in range(n_arm + 1):
        t = i / n_arm
        arm_a_pts.append((Vector(curr_p), r_arm_a))
        # Straighten nearly vertically to form pitchfork prong
        curr_d.z += 0.072
        curr_d.x += math.sin(t * math.pi * 2.5) * 0.02 - 0.01
        curr_d.y += math.cos(t * math.pi * 2.0) * 0.02
        curr_d.normalize()
        curr_p += curr_d * step_l
        r_arm_a *= 0.952
    add_spline(arm_a_pts)

    # Arm B: Leans left then shoots sharply upwards
    arm_b_pts = []
    curr_p = Vector(fork_pt)
    curr_d = Vector((-0.30, -0.06, 0.90)).normalized()
    r_arm_b = 0.195
    step_l = 2.5 / n_arm
    for i in range(n_arm + 1):
        t = i / n_arm
        arm_b_pts.append((Vector(curr_p), r_arm_b))
        curr_d.z += 0.075
        curr_d.x += math.cos(t * math.pi * 2.5) * 0.02 + 0.01
        curr_d.y += math.sin(t * math.pi * 2.0) * 0.02
        curr_d.normalize()
        curr_p += curr_d * step_l
        r_arm_b *= 0.952
    add_spline(arm_b_pts)

    # Central snapped leader stump (hollowed broken wood stub in center)
    stump_pts = []
    curr_p = Vector(fork_pt)
    curr_d = Vector((0.02, 0.04, 0.95)).normalized()
    r_stump = 0.165
    for i in range(7):
        stump_pts.append((Vector(curr_p), r_stump))
        curr_p += curr_d * 0.08
        r_stump *= 0.91
    add_spline(stump_pts)

    # --- Secondary & Fine Twig Radiating Branches ---
    def grow_sub_tree(attach_p, init_dir, init_r, length, depth):
        pts = []
        n_sub = 10 if depth == 1 else 7
        curr = Vector(attach_p)
        d = Vector(init_dir).normalized()
        r = init_r
        step = length / n_sub
        
        for s in range(n_sub + 1):
            st = s / n_sub
            pts.append((Vector(curr), r))
            # Weathered, drooping dead branch trajectory
            d.z += (0.01 - st * 0.04)
            d.x += random.uniform(-0.12, 0.12)
            d.y += random.uniform(-0.12, 0.12)
            d.normalize()
            curr += d * step
            r *= 0.91
            if r < 0.007: r = 0.007

        add_spline(pts)

        if depth == 1 and len(pts) > 4:
            num_twigs = random.randint(2, 4)
            for _ in range(num_twigs):
                idx = random.randint(3, len(pts) - 2)
                t_pos, t_r = pts[idx]
                t_angle = random.uniform(0, math.pi * 2)
                t_dir = Vector((math.cos(t_angle), math.sin(t_angle), random.uniform(-0.2, 0.6))).normalized()
                grow_sub_tree(t_pos, t_dir, t_r * 0.65, random.uniform(0.35, 0.7), depth=2)

    # Attach secondary branches along Arm A
    for idx in [3, 6, 9, 12, 15, 18]:
        pos, r_att = arm_a_pts[idx]
        dir1 = Vector((random.uniform(0.4, 0.9), random.uniform(-0.6, 0.6), random.uniform(0.1, 0.5))).normalized()
        grow_sub_tree(pos, dir1, r_att * 0.65, random.uniform(0.9, 1.4), depth=1)
        if idx in [6, 12]:
            dir2 = Vector((random.uniform(-0.3, 0.5), random.uniform(0.4, 0.9), random.uniform(0.2, 0.6))).normalized()
            grow_sub_tree(pos, dir2, r_att * 0.6, random.uniform(0.7, 1.2), depth=1)

    # Attach secondary branches along Arm B
    for idx in [3, 6, 9, 12, 15, 18]:
        pos, r_att = arm_b_pts[idx]
        dir1 = Vector((random.uniform(-0.9, -0.4), random.uniform(-0.6, 0.6), random.uniform(0.1, 0.5))).normalized()
        grow_sub_tree(pos, dir1, r_att * 0.65, random.uniform(0.8, 1.4), depth=1)
        if idx in [6, 12]:
            dir2 = Vector((random.uniform(-0.5, 0.3), random.uniform(-0.9, -0.4), random.uniform(0.2, 0.6))).normalized()
            grow_sub_tree(pos, dir2, r_att * 0.6, random.uniform(0.7, 1.1), depth=1)

    # Broken branch stumps on lower trunk
    stub_positions = [
        (Vector((0.15, -0.1, 0.9)), Vector((0.8, -0.3, 0.2)), 0.10, 0.35),
        (Vector((-0.12, 0.12, 1.3)), Vector((-0.7, 0.5, 0.1)), 0.09, 0.30),
        (Vector((0.05, 0.16, 1.6)), Vector((0.2, 0.8, 0.3)), 0.08, 0.28),
    ]
    for p, d, r_s, l_s in stub_positions:
        grow_sub_tree(p, d, r_s, l_s, depth=2)

    # 3. Instantiate object & convert curve to mesh
    tree_obj = bpy.data.objects.new('RottenDeadTree', curve_data)
    bpy.context.collection.objects.link(tree_obj)

    bpy.context.view_layer.objects.active = tree_obj
    tree_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')

    # 4. Voxel Remesh to fuse all intersecting tubes into a single manifold mesh
    remesh_mod = tree_obj.modifiers.new('VoxelRemesh', 'REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022
    remesh_mod.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier='VoxelRemesh')

    # 5. BMesh Surface Weathering: Bark Fissures & Rot Cavity Displacement
    bm = bmesh.new()
    bm.from_mesh(tree_obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    def pseudo_noise_3d(x, y, z):
        v1 = math.sin(x * 12.3 + y * 7.4 + z * 19.1)
        v2 = math.sin(x * 27.1 - y * 15.8 + z * 33.7) * 0.5
        v3 = math.sin(x * 54.2 + y * 41.3 - z * 62.5) * 0.25
        return (v1 + v2 + v3) / 1.75

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for v in bm.verts:
        co = v.co
        norm = v.normal
        z = co.z
        angle = math.atan2(co.y, co.x)

        disp = 0.0

        # Longitudinal Bark Fissures (Deepest on main trunk z < 2.2)
        if z < 2.2:
            fissure_freq = 16.0
            fissure_phase = angle * fissure_freq + z * 3.5 + math.sin(z * 6.0) * 1.5
            fissure = math.sin(fissure_phase)
            fissure_shape = math.copysign(abs(fissure) ** 0.7, fissure)
            trunk_factor = max(0.0, 1.0 - z / 2.2)
            disp += fissure_shape * 0.024 * trunk_factor

        # Medium Weathered Roughness on Upper Branches
        if z > 1.2:
            branch_roughness = pseudo_noise_3d(co.x * 15.0, co.y * 15.0, co.z * 15.0)
            branch_factor = min(1.0, (z - 1.0) / 1.0)
            disp += branch_roughness * 0.012 * branch_factor

        # Micro Wood Grain / Splinter Noise
        grain = math.sin(co.z * 45.0 + pseudo_noise_3d(co.x * 8, co.y * 8, co.z * 8) * 4.0)
        disp += grain * 0.005

        # Rot Cavity / Hollow Decay Carving on Front Side of Base
        rot_center_z = 0.75
        rot_dist_z = abs(z - rot_center_z)
        if rot_dist_z < 0.45:
            target_angle = -2.1
            angle_diff = math.atan2(math.sin(angle - target_angle), math.cos(angle - target_angle))
            if abs(angle_diff) < 0.9:
                falloff_z = math.cos((rot_dist_z / 0.45) * (math.pi / 2.0))
                falloff_a = math.cos((angle_diff / 0.9) * (math.pi / 2.0))
                rot_depth = 0.16 * falloff_z * falloff_a
                decay_noise = pseudo_noise_3d(co.x * 25.0, co.y * 25.0, co.z * 25.0) * 0.03
                rot_depth += decay_noise * falloff_z
                disp -= rot_depth

        v.co += norm * disp

    bm.to_mesh(tree_obj.data)
    bm.free()
    tree_obj.data.update()

    # 6. Apply Subdivision Surface Modifier & Smooth Shading
    subsurf = tree_obj.modifiers.new('Subsurf', 'SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    bpy.ops.object.modifier_apply(modifier='Subsurf')

    bpy.ops.object.shade_smooth()

    # 7. Create & Assign Dark Mottled Rotten Wood Material
    mat = bpy.data.materials.new(name="DarkRottenWood")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.065, 0.042, 0.028, 1.0)  # Dark brown-black rot color
        bsdf.inputs["Roughness"].default_value = 0.93  # Weathered matte decaying bark
    tree_obj.data.materials.append(mat)

build_rotten_dead_tree()
