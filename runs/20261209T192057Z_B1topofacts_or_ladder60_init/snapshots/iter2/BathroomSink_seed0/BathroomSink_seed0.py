import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()


def fill_loop_with_quad_grid(bm, vert_loop, N_side, reverse_faces=False):
    """Fills a closed boundary loop of 4 * N_side vertices with a clean quad grid."""
    grid = [[None for _ in range(N_side + 1)] for _ in range(N_side + 1)]

    C00 = Vector(vert_loop[0].co)
    C10 = Vector(vert_loop[N_side].co)
    C11 = Vector(vert_loop[2 * N_side].co)
    C01 = Vector(vert_loop[3 * N_side].co)

    for i in range(N_side + 1):
        for j in range(N_side + 1):
            if i == 0 and j == 0:
                grid[i][j] = vert_loop[0]
            elif i == N_side and j == 0:
                grid[i][j] = vert_loop[N_side]
            elif i == N_side and j == N_side:
                grid[i][j] = vert_loop[2 * N_side]
            elif i == 0 and j == N_side:
                grid[i][j] = vert_loop[3 * N_side]
            elif j == 0:
                grid[i][j] = vert_loop[i]
            elif i == N_side:
                grid[i][j] = vert_loop[N_side + j]
            elif j == N_side:
                grid[i][j] = vert_loop[3 * N_side - i]
            elif i == 0:
                grid[i][j] = vert_loop[4 * N_side - j]
            else:
                u = i / float(N_side)
                v = j / float(N_side)

                S_u = Vector(vert_loop[i].co)
                N_u = Vector(vert_loop[3 * N_side - i].co)
                W_v = Vector(vert_loop[4 * N_side - j].co)
                E_v = Vector(vert_loop[N_side + j].co)

                L_u = (1.0 - u) * W_v + u * E_v
                L_v = (1.0 - v) * S_u + v * N_u
                B = (1.0 - u) * (1.0 - v) * C00 + u * (1.0 - v) * C10 + (1.0 - u) * v * C01 + u * v * C11

                pos = L_u + L_v - B
                grid[i][j] = bm.verts.new(pos)

    for i in range(N_side):
        for j in range(N_side):
            v0 = grid[i][j]
            v1 = grid[i + 1][j]
            v2 = grid[i + 1][j + 1]
            v3 = grid[i][j + 1]
            if reverse_faces:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))


def create_marble_material():
    mat = bpy.data.materials.new(name="DarkGreenMarble")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    noise1 = nodes.new(type='ShaderNodeTexNoise')
    noise2 = nodes.new(type='ShaderNodeTexNoise')
    mix_noise = nodes.new(type='ShaderNodeMix')
    ramp = nodes.new(type='ShaderNodeValToRGB')
    bump = nodes.new(type='ShaderNodeBump')

    noise1.inputs['Scale'].default_value = 4.0
    noise1.inputs['Detail'].default_value = 5.0
    noise1.inputs['Roughness'].default_value = 0.65

    noise2.inputs['Scale'].default_value = 18.0
    noise2.inputs['Detail'].default_value = 3.0
    noise2.inputs['Roughness'].default_value = 0.4

    mix_noise.data_type = 'FLOAT'
    mix_noise.inputs[0].default_value = 0.35

    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.008, 0.04, 0.02, 1.0)

    element1 = ramp.color_ramp.elements.new(0.55)
    element1.color = (0.03, 0.12, 0.06, 1.0)

    element2 = ramp.color_ramp.elements.new(0.72)
    element2.color = (0.10, 0.28, 0.18, 1.0)

    ramp.color_ramp.elements[-1].position = 0.88
    ramp.color_ramp.elements[-1].color = (0.35, 0.48, 0.40, 1.0)

    bump.inputs['Strength'].default_value = 0.012

    bsdf.inputs['Roughness'].default_value = 0.06

    links.new(tex_coord.outputs['Object'], noise1.inputs['Vector'])
    links.new(tex_coord.outputs['Object'], noise2.inputs['Vector'])
    links.new(noise1.outputs['Fac'], mix_noise.inputs[2])
    links.new(noise2.outputs['Fac'], mix_noise.inputs[3])
    links.new(mix_noise.outputs[0], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(mix_noise.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat


def create_chrome_material():
    mat = bpy.data.materials.new(name="Chrome")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

    bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = 0.04

    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def make_rounded_rect_pts(x_min, x_max, y_min, y_max, radius, segs_per_corner=6):
    pts = []
    corners = [
        (x_max - radius, y_min + radius, 270, 360), # Bottom-Right (SE)
        (x_max - radius, y_max - radius, 0, 90),    # Top-Right (NE)
        (x_min + radius, y_max - radius, 90, 180),   # Top-Left (NW)
        (x_min + radius, y_min + radius, 180, 270)   # Bottom-Left (SW)
    ]
    for cx, cy, a_start, a_end in corners:
        for i in range(segs_per_corner):
            angle = math.radians(a_start + (a_end - a_start) * (i / segs_per_corner))
            pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return pts


def make_circle_pts(cx, cy, radius, num_pts=24):
    pts = []
    for i in range(num_pts):
        angle = math.radians(360.0 * i / num_pts)
        pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return pts


def create_sink_block(marble_mat):
    mesh = bpy.data.meshes.new("SinkBlock")
    obj = bpy.data.objects.new("SinkBlock", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N_side = 6
    N = 4 * N_side

    pts_outer_top = make_rounded_rect_pts(-0.26, 0.26, -0.25, 0.25, radius=0.015, segs_per_corner=N_side)
    v_outer_top = [bm.verts.new((x, y, 0.16)) for x, y in pts_outer_top]

    pts_outer_bot = pts_outer_top
    v_outer_bot = [bm.verts.new((x, y, 0.0)) for x, y in pts_outer_bot]

    pts_inner_top = make_rounded_rect_pts(-0.215, 0.215, -0.205, 0.165, radius=0.045, segs_per_corner=N_side)
    v_inner_top = [bm.verts.new((x, y, 0.16)) for x, y in pts_inner_top]

    pts_inner_bot = make_rounded_rect_pts(-0.185, 0.185, -0.175, 0.135, radius=0.035, segs_per_corner=N_side)
    v_inner_bot = [bm.verts.new((x, y, 0.035)) for x, y in pts_inner_bot]

    drain_cx, drain_cy = 0.0, -0.0175
    pts_drain = make_circle_pts(drain_cx, drain_cy, radius=0.036, num_pts=N)
    v_drain = [bm.verts.new((x, y, 0.028)) for x, y in pts_drain]
    v_drain_bot = [bm.verts.new((x, y, 0.020)) for x, y in pts_drain]

    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((v_outer_bot[i], v_outer_bot[ni], v_outer_top[ni], v_outer_top[i]))

    fill_loop_with_quad_grid(bm, v_outer_bot, N_side=N_side, reverse_faces=True)

    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((v_outer_top[i], v_outer_top[ni], v_inner_top[ni], v_inner_top[i]))

    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((v_inner_top[i], v_inner_top[ni], v_inner_bot[ni], v_inner_bot[i]))

    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((v_inner_bot[i], v_inner_bot[ni], v_drain[ni], v_drain[i]))

    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((v_drain[i], v_drain[ni], v_drain_bot[ni], v_drain_bot[i]))

    fill_loop_with_quad_grid(bm, v_drain_bot, N_side=N_side, reverse_faces=False)

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.003
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    if marble_mat:
        mesh.materials.append(marble_mat)

    return obj


def create_cylinder(name, radius_bot, radius_top, height, N_side=6, center=(0, 0, 0), material=None):
    segments = 4 * N_side
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    cx, cy, cz = center

    bot_verts = []
    top_verts = []

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        v_b = bm.verts.new((cx + radius_bot * cos_a, cy + radius_bot * sin_a, cz))
        v_t = bm.verts.new((cx + radius_top * cos_a, cy + radius_top * sin_a, cz + height))
        bot_verts.append(v_b)
        top_verts.append(v_t)

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

    fill_loop_with_quad_grid(bm, bot_verts, N_side, reverse_faces=True)
    fill_loop_with_quad_grid(bm, top_verts, N_side, reverse_faces=False)

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if material:
        mesh.materials.append(material)

    return obj


def create_oriented_cylinder(name, r_start, r_end, p_start, p_end, N_side=6, material=None):
    segments = 4 * N_side
    p1 = Vector(p_start)
    p2 = Vector(p_end)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return None

    direction = vec.normalized()

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bot_verts = []
    top_verts = []

    z_axis = Vector((0, 0, 1))
    rot_quat = z_axis.rotation_difference(direction)
    rot_mat = rot_quat.to_matrix().to_4x4()

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        lp_bot = Vector((r_start * cos_a, r_start * sin_a, 0))
        lp_top = Vector((r_end * cos_a, r_end * sin_a, length))

        wp_bot = p1 + (rot_mat @ lp_bot)
        wp_top = p1 + (rot_mat @ lp_top)

        bot_verts.append(bm.verts.new(wp_bot))
        top_verts.append(bm.verts.new(wp_top))

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

    fill_loop_with_quad_grid(bm, bot_verts, N_side, reverse_faces=True)
    fill_loop_with_quad_grid(bm, top_verts, N_side, reverse_faces=False)

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if material:
        mesh.materials.append(material)

    return obj


def create_gooseneck_spout(chrome_mat):
    curve_data = bpy.data.curves.new(name='GooseneckCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0105
    curve_data.bevel_resolution = 10

    spline = curve_data.splines.new('BEZIER')

    pts = [
        ((-0.14, 0.205, 0.220), (-0.14, 0.205, 0.200), (-0.14, 0.205, 0.290)),
        ((-0.14, 0.205, 0.385), (-0.14, 0.205, 0.330), (-0.14, 0.205, 0.435)),
        ((-0.09, 0.135, 0.435), (-0.12, 0.170, 0.435), (-0.06, 0.090, 0.435)),
        ((-0.04, 0.035, 0.325), (-0.055, 0.065, 0.370), (-0.03, 0.015, 0.295))
    ]

    spline.bezier_points.add(len(pts) - 1)
    for i, (pos, lh, rh) in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = pos
        bp.handle_left = lh
        bp.handle_right = rh
        bp.handle_left_type = 'FREE'
        bp.handle_right_type = 'FREE'

    curve_obj = bpy.data.objects.new("GooseneckSpoutTemp", curve_data)
    bpy.context.collection.objects.link(curve_obj)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh_data = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(depsgraph))
    spout_obj = bpy.data.objects.new("GooseneckSpout", mesh_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.data.objects.remove(curve_obj)

    for poly in spout_obj.data.polygons:
        poly.use_smooth = True

    if chrome_mat:
        spout_obj.data.materials.append(chrome_mat)

    return spout_obj


def main():
    marble_mat = create_marble_material()
    chrome_mat = create_chrome_material()

    sink_block = create_sink_block(marble_mat)

    drain_center = (0.0, -0.0175)
    drain_flange = create_cylinder(
        "DrainFlange",
        radius_bot=0.035,
        radius_top=0.038,
        height=0.005,
        N_side=6,
        center=(drain_center[0], drain_center[1], 0.024),
        material=chrome_mat
    )

    drain_stopper = create_cylinder(
        "DrainStopper",
        radius_bot=0.024,
        radius_top=0.024,
        height=0.007,
        N_side=6,
        center=(drain_center[0], drain_center[1], 0.030),
        material=chrome_mat
    )

    stopper_bevel = drain_stopper.modifiers.new(name="Bevel", type='BEVEL')
    stopper_bevel.width = 0.001
    stopper_bevel.segments = 2

    faucet_base_pos = (-0.14, 0.205)

    escutcheon = create_cylinder(
        "FaucetEscutcheon",
        radius_bot=0.028,
        radius_top=0.024,
        height=0.012,
        N_side=6,
        center=(faucet_base_pos[0], faucet_base_pos[1], 0.160),
        material=chrome_mat
    )

    faucet_pillar = create_cylinder(
        "FaucetPillar",
        radius_bot=0.020,
        radius_top=0.017,
        height=0.048,
        N_side=6,
        center=(faucet_base_pos[0], faucet_base_pos[1], 0.172),
        material=chrome_mat
    )

    spout = create_gooseneck_spout(chrome_mat)

    aerator = create_oriented_cylinder(
        "FaucetAerator",
        r_start=0.0125,
        r_end=0.0135,
        p_start=(-0.04, 0.035, 0.325),
        p_end=(-0.034, 0.025, 0.306),
        N_side=6,
        material=chrome_mat
    )

    handle_stem = create_oriented_cylinder(
        "HandleStem",
        r_start=0.006,
        r_end=0.006,
        p_start=(-0.14 + 0.016, 0.205, 0.202),
        p_end=(-0.14 + 0.034, 0.205, 0.202),
        N_side=4,
        material=chrome_mat
    )

    handle_hub = create_cylinder(
        "HandleHub",
        radius_bot=0.009,
        radius_top=0.009,
        height=0.014,
        N_side=6,
        center=(-0.14 + 0.034, 0.205, 0.195),
        material=chrome_mat
    )

    handle_lever = create_oriented_cylinder(
        "HandleLever",
        r_start=0.005,
        r_end=0.003,
        p_start=(-0.14 + 0.034, 0.205, 0.202),
        p_end=(-0.14 + 0.052, 0.205 - 0.045, 0.270),
        N_side=4,
        material=chrome_mat
    )

    children = [
        drain_flange, drain_stopper, escutcheon, faucet_pillar,
        spout, aerator, handle_stem, handle_hub, handle_lever
    ]

    for child in children:
        if child:
            child.parent = sink_block
            child.matrix_parent_inverse = sink_block.matrix_world.inverted()

    sink_block.select_set(True)
    bpy.context.view_layer.objects.active = sink_block


if __name__ == "__main__":
    main()
