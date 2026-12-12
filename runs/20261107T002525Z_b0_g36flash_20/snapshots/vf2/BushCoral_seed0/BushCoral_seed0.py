import math
import random
import bmesh
import bpy
from mathutils import Vector, Quaternion


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_child_directions(parent_dir, count, spread_angle_deg):
    p_dir = parent_dir.normalized()
    if abs(p_dir.z) < 0.9:
        perp = p_dir.cross(Vector((0, 0, 1))).normalized()
    else:
        perp = p_dir.cross(Vector((1, 0, 0))).normalized()

    dirs = []
    base_angle = random.uniform(0, 2 * math.pi)
    for i in range(count):
        angle = base_angle + (2 * math.pi * i / count) + random.uniform(-0.25, 0.25)
        spread = math.radians(spread_angle_deg + random.uniform(-6, 6))

        q_rot_axis = Quaternion(p_dir, angle)
        out_vec = q_rot_axis @ perp

        q_spread = Quaternion(out_vec.cross(p_dir), -spread)
        child_dir = (q_spread @ p_dir).normalized()

        child_dir.z = max(child_dir.z, 0.12)
        child_dir.normalize()

        dirs.append(child_dir)
    return dirs


def generate_coral_structure():
    random.seed(101)
    branches = []

    def grow_branch(start_p, direction, length, r_start, r_end, depth, max_depth):
        num_pts = 6
        pts = []
        radii = []

        cur_p = start_p.copy()
        cur_dir = direction.normalized()

        for i in range(num_pts):
            t = i / (num_pts - 1)
            r = r_start * (1.0 - t) + r_end * t

            wobble = Vector((
                random.uniform(-0.02, 0.02),
                random.uniform(-0.02, 0.02),
                random.uniform(-0.005, 0.02),
            ))
            if 0 < i < num_pts - 1:
                cur_p = cur_p + cur_dir * (length / (num_pts - 1)) + wobble
            elif i == num_pts - 1:
                cur_p = start_p + cur_dir * length

            pts.append(cur_p.copy())
            radii.append(r)

        branches.append((pts, radii))

        if depth < max_depth:
            if depth == 0:
                num_children = 6
                spread_angle = 45
            elif depth == 1:
                num_children = random.randint(3, 4)
                spread_angle = 38
            elif depth == 2:
                num_children = random.randint(2, 3)
                spread_angle = 30
            else:
                num_children = 2
                spread_angle = 24

            child_dirs = get_child_directions(cur_dir, num_children, spread_angle)

            for c_dir in child_dirs:
                child_len = length * random.uniform(0.75, 0.92)
                child_r_start = r_end * random.uniform(0.85, 0.95)
                child_r_end = child_r_start * random.uniform(0.55, 0.72)

                child_start = cur_p - c_dir * (child_r_start * 0.4)
                grow_branch(
                    child_start,
                    c_dir,
                    child_len,
                    child_r_start,
                    child_r_end,
                    depth + 1,
                    max_depth,
                )

    trunk_start = Vector((0.0, 0.0, 0.0))
    trunk_dir = Vector((0.0, 0.0, 1.0))
    grow_branch(
        trunk_start,
        trunk_dir,
        length=0.22,
        r_start=0.18,
        r_end=0.13,
        depth=0,
        max_depth=3,
    )

    return branches


def add_polyp_at(bm, center, normal, radius, height):
    if normal.length < 1e-4:
        return
    rot_q = Vector((0, 0, 1)).rotation_difference(normal)
    rot_m = rot_q.to_matrix().to_4x4()

    segments = 6
    outer_verts = []
    rim_verts = []

    for i in range(segments):
        angle = 2 * math.pi * i / segments
        r_var = radius * (1.0 + 0.15 * math.cos(angle * 6))
        x = r_var * math.cos(angle)
        y = r_var * math.sin(angle)
        local_pos = Vector((x, y, 0.0))
        outer_verts.append(bm.verts.new(center + (rot_m @ local_pos)))

    rim_radius = radius * 0.68
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        r_var = rim_radius * (1.0 + 0.15 * math.cos(angle * 6))
        x = r_var * math.cos(angle)
        y = r_var * math.sin(angle)
        local_pos = Vector((x, y, height))
        rim_verts.append(bm.verts.new(center + (rot_m @ local_pos)))

    pit_vert = bm.verts.new(center + (rot_m @ Vector((0, 0, height * 0.35))))

    for i in range(segments):
        i_next = (i + 1) % segments
        try:
            bm.faces.new([
                outer_verts[i],
                outer_verts[i_next],
                rim_verts[i_next],
                rim_verts[i],
            ])
        except ValueError:
            pass

        try:
            bm.faces.new([rim_verts[i], rim_verts[i_next], pit_vert])
        except ValueError:
            pass


def build_coral():
    clear_scene()

    branch_list = generate_coral_structure()

    curve_data = bpy.data.curves.new(name="CoralCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 6

    for pts, radii in branch_list:
        spline = curve_data.splines.new("POLY")
        spline.points.add(len(pts) - 1)
        for i, (p, r) in enumerate(zip(pts, radii)):
            spline.points[i].co = (p.x, p.y, p.z, 1.0)
            spline.points[i].radius = r

    coral_obj = bpy.data.objects.new("BranchingCoral", curve_data)
    bpy.context.collection.objects.link(coral_obj)

    bpy.ops.object.select_all(action='DESELECT')
    coral_obj.select_set(True)
    bpy.context.view_layer.objects.active = coral_obj

    bpy.ops.object.convert(target='MESH')

    remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.014
    remesh_mod.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier="VoxelRemesh")

    disp_mod = coral_obj.modifiers.new(name="Displace", type='DISPLACE')
    tex = bpy.data.textures.new("CoralOrganicNoise", type='CLOUDS')
    tex.noise_scale = 0.14
    tex.noise_depth = 2
    disp_mod.texture = tex
    disp_mod.strength = 0.012
    bpy.ops.object.modifier_apply(modifier="Displace")

    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    bm.faces.ensure_lookup_table()

    candidate_faces = [
        f for f in bm.faces if f.normal.z > -0.55 and f.center.z > 0.03
    ]
    random.shuffle(candidate_faces)

    placed_centers = []
    min_dist_sq = 0.019**2

    polyps_to_add = []
    for f in candidate_faces:
        c = f.center
        n = f.normal
        too_close = False
        for pc in reversed(placed_centers[-120:]):
            if (c - pc).length_squared < min_dist_sq:
                too_close = True
                break
        if not too_close:
            placed_centers.append(c)
            r = random.uniform(0.006, 0.011)
            h = random.uniform(0.005, 0.009)
            polyps_to_add.append((c, n, r, h))

    for c, n, r, h in polyps_to_add:
        add_polyp_at(bm, c, n, r, h)

    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()

    bpy.ops.object.shade_smooth()

    min_z = min((v.co.z for v in coral_obj.data.vertices), default=0.0)
    if min_z < 0:
        for v in coral_obj.data.vertices:
            v.co.z -= min_z

    if hasattr(coral_obj.data, "color_attributes"):
        vcol = coral_obj.data.color_attributes.new(
            name="CoralColor", type="FLOAT_COLOR", domain="POINT"
        )
        max_z = max((v.co.z for v in coral_obj.data.vertices), default=1.0)
        for i, v in enumerate(coral_obj.data.vertices):
            t = max(0.0, min(1.0, v.co.z / max_z))
            n_val = (
                math.sin(v.co.x * 15.0)
                * math.cos(v.co.y * 15.0)
                * math.sin(v.co.z * 15.0)
                * 0.08
            )
            factor = max(0.0, min(1.0, t + n_val))

            r = 0.88 + 0.06 * factor
            g = 0.74 - 0.32 * factor
            b = 0.58 - 0.22 * factor
            vcol.data[i].color = (r, g, b, 1.0)

    mat = bpy.data.materials.new(name="CoralPinkSalmonMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (600, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (200, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.75

    if "Subsurface Weight" in node_bsdf.inputs:
        node_bsdf.inputs["Subsurface Weight"].default_value = 0.25
    elif "Subsurface" in node_bsdf.inputs:
        node_bsdf.inputs["Subsurface"].default_value = 0.25

    node_geom = nodes.new(type="ShaderNodeNewGeometry")
    node_geom.location = (-800, 100)

    node_sep = nodes.new(type="ShaderNodeSeparateXYZ")
    node_sep.location = (-600, 100)
    links.new(node_geom.outputs["Position"], node_sep.inputs["Vector"])

    node_map = nodes.new(type="ShaderNodeMapRange")
    node_map.location = (-400, 100)
    node_map.inputs["From Min"].default_value = 0.0
    node_map.inputs["From Max"].default_value = 0.9
    links.new(node_sep.outputs["Z"], node_map.inputs["Value"])

    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.location = (-600, -150)
    node_noise.inputs["Scale"].default_value = 5.0
    node_noise.inputs["Detail"].default_value = 3.0

    node_noise_scale = nodes.new(type="ShaderNodeMath")
    node_noise_scale.operation = "MULTIPLY"
    node_noise_scale.location = (-400, -150)
    node_noise_scale.inputs[1].default_value = 0.2
    links.new(node_noise.outputs["Factor"], node_noise_scale.inputs[0])

    node_add = nodes.new(type="ShaderNodeMath")
    node_add.operation = "ADD"
    node_add.location = (-200, 50)
    links.new(node_map.outputs["Result"], node_add.inputs[0])
    links.new(node_noise_scale.outputs["Value"], node_add.inputs[1])

    node_ramp = nodes.new(type="ShaderNodeValToRGB")
    node_ramp.location = (0, 50)
    elements = node_ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.88, 0.74, 0.58, 1.0)

    elem_mid = elements.new(0.45)
    elem_mid.color = (0.91, 0.52, 0.42, 1.0)

    elements[-1].position = 1.0
    elements[-1].color = (0.95, 0.42, 0.36, 1.0)

    links.new(node_add.outputs["Value"], node_ramp.inputs["Factor"])
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    coral_obj.data.materials.append(mat)


build_coral()
