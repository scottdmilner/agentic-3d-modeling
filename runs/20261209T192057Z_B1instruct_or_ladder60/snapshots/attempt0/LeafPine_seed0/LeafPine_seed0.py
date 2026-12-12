import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_materials():
    # Twig Bark Material
    mat_bark = bpy.data.materials.new(name="Pine_Bark")
    mat_bark.use_nodes = True
    bsdf_bark = mat_bark.node_tree.nodes.get("Principled BSDF")
    if bsdf_bark:
        bsdf_bark.inputs["Base Color"].default_value = (0.14, 0.08, 0.04, 1.0)
        bsdf_bark.inputs["Roughness"].default_value = 0.85

    # Fascicle Sheath Material
    mat_sheath = bpy.data.materials.new(name="Pine_Sheath")
    mat_sheath.use_nodes = True
    bsdf_sheath = mat_sheath.node_tree.nodes.get("Principled BSDF")
    if bsdf_sheath:
        bsdf_sheath.inputs["Base Color"].default_value = (0.22, 0.16, 0.10, 1.0)
        bsdf_sheath.inputs["Roughness"].default_value = 0.90

    # Pine Needle Material
    mat_needle = bpy.data.materials.new(name="Pine_Needle")
    mat_needle.use_nodes = True
    bsdf_needle = mat_needle.node_tree.nodes.get("Principled BSDF")
    if bsdf_needle:
        bsdf_needle.inputs["Base Color"].default_value = (0.04, 0.22, 0.06, 1.0)
        bsdf_needle.inputs["Roughness"].default_value = 0.35

    return mat_bark, mat_sheath, mat_needle


def build_branch_path(start_pos, initial_dir, length, num_points, curvature):
    points = []
    tangents = []
    normals = []
    binormals = []

    curr_pos = Vector(start_pos)
    curr_dir = Vector(initial_dir).normalized()

    up = Vector((0, 0, 1))
    if abs(curr_dir.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    normal = curr_dir.cross(up).normalized()
    binormal = curr_dir.cross(normal).normalized()

    step = length / (num_points - 1)

    for i in range(num_points):
        points.append(Vector(curr_pos))
        tangents.append(Vector(curr_dir))
        normals.append(Vector(normal))
        binormals.append(Vector(binormal))

        curve_rot = Quaternion(normal, curvature * step)
        twist_rot = Quaternion(curr_dir, random.uniform(-0.03, 0.03))
        curr_dir = (twist_rot @ curve_rot @ curr_dir).normalized()
        normal = (twist_rot @ curve_rot @ normal).normalized()
        binormal = curr_dir.cross(normal).normalized()

        curr_pos += curr_dir * step

    return points, tangents, normals, binormals


def add_tube_to_bmesh(
    bm, points, tangents, normals, binormals, radii, mat_index, close_ends=True
):
    num_rings = len(points)
    num_sides = 8
    ring_verts = []

    for i in range(num_rings):
        p = points[i]
        n = normals[i]
        b = binormals[i]
        r = radii[i]

        current_ring = []
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            offset = (n * math.cos(angle) + b * math.sin(angle)) * r
            v = bm.verts.new(p + offset)
            current_ring.append(v)
        ring_verts.append(current_ring)

    # Quad faces along tube
    for i in range(num_rings - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = mat_index
            f.smooth = True

    if close_ends:
        # Quad grid cap at base
        base_ring = ring_verts[0]
        center_p = points[0] - tangents[0] * radii[0] * 0.5
        inner_ring = []
        r_in = radii[0] * 0.5
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            offset = (
                normals[0] * math.cos(angle) + binormals[0] * math.sin(angle)
            ) * r_in
            v = bm.verts.new(center_p + offset)
            inner_ring.append(v)

        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            f = bm.faces.new(
                (base_ring[j], base_ring[j_next], inner_ring[j_next], inner_ring[j])
            )
            f.material_index = mat_index
            f.smooth = True

        f1 = bm.faces.new(
            (inner_ring[0], inner_ring[1], inner_ring[6], inner_ring[7])
        )
        f2 = bm.faces.new(
            (inner_ring[1], inner_ring[2], inner_ring[5], inner_ring[6])
        )
        f3 = bm.faces.new(
            (inner_ring[2], inner_ring[3], inner_ring[4], inner_ring[5])
        )
        for f in (f1, f2, f3):
            f.material_index = mat_index
            f.smooth = True

        # Tip cap
        tip_ring = ring_verts[-1]
        tip_center = points[-1] + tangents[-1] * radii[-1] * 0.5
        inner_tip = []
        r_tip_in = radii[-1] * 0.5
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            offset = (
                normals[-1] * math.cos(angle) + binormals[-1] * math.sin(angle)
            ) * r_tip_in
            v = bm.verts.new(tip_center + offset)
            inner_tip.append(v)

        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            f = bm.faces.new(
                (tip_ring[j], tip_ring[j_next], inner_tip[j_next], inner_tip[j])
            )
            f.material_index = mat_index
            f.smooth = True

        ft1 = bm.faces.new((inner_tip[0], inner_tip[1], inner_tip[6], inner_tip[7]))
        ft2 = bm.faces.new((inner_tip[1], inner_tip[2], inner_tip[5], inner_tip[6]))
        ft3 = bm.faces.new((inner_tip[2], inner_tip[3], inner_tip[4], inner_tip[5]))
        for f in (ft1, ft2, ft3):
            f.material_index = mat_index
            f.smooth = True


def add_needle(bm, base_pos, base_dir, length, width, thickness, mat_index):
    num_segs = 8
    z_axis = Vector(base_dir).normalized()
    up = Vector((0, 0, -1))
    x_axis = z_axis.cross(up)
    if x_axis.length < 0.001:
        up = Vector((1, 0, 0))
        x_axis = z_axis.cross(up)
    x_axis.normalize()
    y_axis = z_axis.cross(x_axis).normalized()

    curr_p = Vector(base_pos)
    curr_z = Vector(z_axis)

    droop_strength = random.uniform(0.18, 0.38)
    curve_out_strength = random.uniform(0.06, 0.16)
    twist_val = random.uniform(-0.12, 0.12)
    seg_len = length / num_segs

    rings = []

    for i in range(num_segs + 1):
        t = i / num_segs
        w = width * (1.0 - 0.88 * (t**1.1))
        th = thickness * (1.0 - 0.88 * (t**1.1))

        v0 = curr_p + x_axis * (w * 0.5)
        v1 = curr_p + y_axis * (th * 0.5)
        v2 = curr_p - x_axis * (w * 0.5)
        v3 = curr_p - y_axis * (th * 0.5)

        ring_verts = [
            bm.verts.new(v0),
            bm.verts.new(v1),
            bm.verts.new(v2),
            bm.verts.new(v3),
        ]
        rings.append(ring_verts)

        gravity_vec = Vector((0, 0, -droop_strength))
        radial_curve_vec = x_axis * curve_out_strength + y_axis * twist_val
        blend_dir = (
            curr_z + (gravity_vec * (t**1.4) + radial_curve_vec * t) * 0.35
        ).normalized()

        curr_p += blend_dir * seg_len
        curr_z = blend_dir

        x_axis = curr_z.cross(y_axis).normalized()
        y_axis = x_axis.cross(curr_z).normalized()

    for i in range(num_segs):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(4):
            j_next = (j + 1) % 4
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = mat_index
            f.smooth = True

    f_base = bm.faces.new((rings[0][0], rings[0][3], rings[0][2], rings[0][1]))
    f_base.material_index = mat_index
    f_base.smooth = True

    f_tip = bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))
    f_tip.material_index = mat_index
    f_tip.smooth = True


def add_fascicle(
    bm,
    attach_pos,
    stem_tangent,
    stem_normal,
    angle_around,
    tilt_angle,
    length_factor,
    mat_sheath_idx,
    mat_needle_idx,
):
    rot_around = Quaternion(stem_tangent, angle_around)
    radial_dir = rot_around @ stem_normal

    sheath_dir = (
        radial_dir * math.sin(tilt_angle) + stem_tangent * math.cos(tilt_angle)
    ).normalized()

    sheath_len = random.uniform(0.004, 0.006)
    sheath_rad = random.uniform(0.0012, 0.0015)
    num_sides = 6

    sheath_z = sheath_dir
    sheath_x = sheath_z.cross(stem_tangent).normalized()
    sheath_y = sheath_z.cross(sheath_x).normalized()

    sheath_ring0 = []
    sheath_ring1 = []
    p0 = attach_pos
    p1 = attach_pos + sheath_dir * sheath_len

    for j in range(num_sides):
        ang = 2.0 * math.pi * j / num_sides
        off = (sheath_x * math.cos(ang) + sheath_y * math.sin(ang)) * sheath_rad
        v0 = bm.verts.new(p0 + off)
        v1 = bm.verts.new(p1 + off * 0.88)
        sheath_ring0.append(v0)
        sheath_ring1.append(v1)

    for j in range(num_sides):
        j_next = (j + 1) % num_sides
        f = bm.faces.new(
            (
                sheath_ring0[j],
                sheath_ring0[j_next],
                sheath_ring1[j_next],
                sheath_ring1[j],
            )
        )
        f.material_index = mat_sheath_idx
        f.smooth = True

    num_needles = random.choice([2, 3, 3])
    base_needle_pos = p1

    for n_idx in range(num_needles):
        spread_angle = 2.0 * math.pi * n_idx / num_needles + random.uniform(
            -0.2, 0.2
        )
        divergence = random.uniform(0.18, 0.32)

        n_out = sheath_x * math.cos(spread_angle) + sheath_y * math.sin(spread_angle)
        needle_dir = (sheath_dir + n_out * divergence).normalized()

        needle_len = random.uniform(0.075, 0.098) * length_factor
        needle_w = random.uniform(0.0011, 0.0014)
        needle_th = random.uniform(0.0007, 0.0009)

        add_needle(
            bm,
            base_needle_pos,
            needle_dir,
            needle_len,
            needle_w,
            needle_th,
            mat_needle_idx,
        )


def generate_pine_cluster():
    random.seed(101)
    clear_scene()

    mat_bark, mat_sheath, mat_needle = create_materials()

    mesh = bpy.data.meshes.new("PineBranchMesh")
    obj = bpy.data.objects.new("PineBranch", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_bark)
    obj.data.materials.append(mat_sheath)
    obj.data.materials.append(mat_needle)

    bm = bmesh.new()

    # 1. Main Branch Spine Path
    main_len = 0.24
    num_pts = 18
    pts, tangs, norms, binorms = build_branch_path(
        start_pos=(-0.02, -0.12, 0.04),
        initial_dir=(0.1, 0.95, -0.15),
        length=main_len,
        num_points=num_pts,
        curvature=-0.5,
    )

    radii = [
        0.0048 * (1.0 - 0.62 * (i / (num_pts - 1)) ** 0.9) for i in range(num_pts)
    ]
    add_tube_to_bmesh(
        bm,
        pts,
        tangs,
        norms,
        binorms,
        radii,
        mat_index=0,
        close_ends=True,
    )

    # 2. Side Branchlet Path
    branch_idx = 7
    side_start = pts[branch_idx]
    side_dir = (tangs[branch_idx] + norms[branch_idx] * 0.7 - binorms[branch_idx] * 0.3).normalized()
    side_pts, side_tangs, side_norms, side_binorms = build_branch_path(
        start_pos=side_start,
        initial_dir=side_dir,
        length=0.09,
        num_points=10,
        curvature=-0.3,
    )
    side_radii = [
        0.0024 * (1.0 - 0.55 * (i / 9) ** 0.9) for i in range(10)
    ]
    add_tube_to_bmesh(
        bm,
        side_pts,
        side_tangs,
        side_norms,
        side_binorms,
        side_radii,
        mat_index=0,
        close_ends=True,
    )

    # 3. Populate Needles on Main Branch
    num_fascicles_main = 85
    golden_ratio_angle = 137.5 * (math.pi / 180.0)

    for i in range(num_fascicles_main):
        t = (i + 1) / (num_fascicles_main + 1)
        seg_idx = int(t * (num_pts - 2))
        local_t = (t * (num_pts - 2)) - seg_idx

        pos = pts[seg_idx].lerp(pts[seg_idx + 1], local_t)
        tang = tangs[seg_idx].lerp(tangs[seg_idx + 1], local_t).normalized()
        norm = norms[seg_idx].lerp(norms[seg_idx + 1], local_t).normalized()

        angle_around = i * golden_ratio_angle + random.uniform(-0.15, 0.15)
        tilt_angle = math.radians(35.0 + 30.0 * (1.0 - t))

        len_factor = 1.0 - 0.35 * (t**2)

        add_fascicle(
            bm,
            pos,
            tang,
            norm,
            angle_around,
            tilt_angle,
            len_factor,
            mat_sheath_idx=1,
            mat_needle_idx=2,
        )

    # 4. Populate Needles on Side Branch
    num_fascicles_side = 30
    for i in range(num_fascicles_side):
        t = (i + 1) / (num_fascicles_side + 1)
        seg_idx = int(t * 8)
        local_t = (t * 8) - seg_idx

        pos = side_pts[seg_idx].lerp(side_pts[seg_idx + 1], local_t)
        tang = side_tangs[seg_idx].lerp(side_tangs[seg_idx + 1], local_t).normalized()
        norm = side_norms[seg_idx].lerp(side_norms[seg_idx + 1], local_t).normalized()

        angle_around = i * golden_ratio_angle + random.uniform(-0.15, 0.15)
        tilt_angle = math.radians(30.0 + 35.0 * (1.0 - t))
        len_factor = 0.85 * (1.0 - 0.3 * (t**2))

        add_fascicle(
            bm,
            pos,
            tang,
            norm,
            angle_around,
            tilt_angle,
            len_factor,
            mat_sheath_idx=1,
            mat_needle_idx=2,
        )

    bm.to_mesh(mesh)
    bm.free()

    # Add Subdivision Surface for smoothness
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Orientation for a three-quarter perspective view
    obj.rotation_euler = (math.radians(25), math.radians(-35), math.radians(40))

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


generate_pine_cluster()