import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()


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

    # Configure Noise 1 (large scale marble veining)
    noise1.inputs['Scale'].default_value = 4.0
    noise1.inputs['Detail'].default_value = 5.0
    noise1.inputs['Roughness'].default_value = 0.65

    # Configure Noise 2 (fine surface detail)
    noise2.inputs['Scale'].default_value = 18.0
    noise2.inputs['Detail'].default_value = 3.0
    noise2.inputs['Roughness'].default_value = 0.4

    # Configure Mix Node for noise blending
    mix_noise.data_type = 'FLOAT'
    mix_noise.inputs[0].default_value = 0.35

    # Configure ColorRamp (Dark Forest Green with Jade & White Marble Veins)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.008, 0.04, 0.02, 1.0) # Deep dark green base

    element1 = ramp.color_ramp.elements.new(0.55)
    element1.color = (0.03, 0.12, 0.06, 1.0) # Mid forest green

    element2 = ramp.color_ramp.elements.new(0.72)
    element2.color = (0.10, 0.28, 0.18, 1.0) # Light jade green vein

    ramp.color_ramp.elements[-1].position = 0.88
    ramp.color_ramp.elements[-1].color = (0.35, 0.48, 0.40, 1.0) # Pale green-white vein highlight

    # Configure Bump for polished stone feel
    bump.inputs['Strength'].default_value = 0.012

    # Configure Principled BSDF
    bsdf.inputs['Roughness'].default_value = 0.06  # Highly reflective glossy polished finish

    # Link nodes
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


def create_quad_cap_grid_verts_and_faces(bm, k, transform_fn, reverse_winding=False):
    """
    Creates a k x k pure quad grid projected via transform_fn.
    Returns:
        grid_verts: dict (i, j) -> BMVert
        boundary_verts: list of BMVert in CCW order around the perimeter (length 4*k)
    """
    grid_verts = {}
    for j in range(k + 1):
        v_norm = -1.0 + 2.0 * j / k
        for i in range(k + 1):
            u_norm = -1.0 + 2.0 * i / k
            # Square-to-disk mapping
            px = u_norm * math.sqrt(max(0.0, 1.0 - v_norm * v_norm / 2.0))
            py = v_norm * math.sqrt(max(0.0, 1.0 - u_norm * u_norm / 2.0))
            pos = transform_fn(px, py)
            grid_verts[(i, j)] = bm.verts.new(pos)

    # Build cap quad faces
    for j in range(k):
        for i in range(k):
            v00 = grid_verts[(i, j)]
            v10 = grid_verts[(i + 1, j)]
            v11 = grid_verts[(i + 1, j + 1)]
            v01 = grid_verts[(i, j + 1)]
            if reverse_winding:
                bm.faces.new((v00, v01, v11, v10))
            else:
                bm.faces.new((v00, v10, v11, v01))

    # Collect perimeter boundary vertices in counter-clockwise order
    boundary = []
    # Bottom edge: j=0, i=0..k-1
    for i in range(k):
        boundary.append(grid_verts[(i, 0)])
    # Right edge: i=k, j=0..k-1
    for j in range(k):
        boundary.append(grid_verts[(k, j)])
    # Top edge: j=k, i=k..1
    for i in range(k, 0, -1):
        boundary.append(grid_verts[(i, k)])
    # Left edge: i=0, j=k..1
    for j in range(k, 0, -1):
        boundary.append(grid_verts[(0, j)])

    return grid_verts, boundary


def get_rounded_rect_pos(px, py, x_min, x_max, y_min, y_max, radius, z):
    cx = (x_min + x_max) / 2.0
    cy = (y_min + y_max) / 2.0
    w = (x_max - x_min) / 2.0 - radius
    h = (y_max - y_min) / 2.0 - radius
    angle = math.atan2(py, px)
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    sgn_x = 1.0 if cos_a >= 0 else -1.0
    sgn_y = 1.0 if sin_a >= 0 else -1.0
    x = cx + sgn_x * w + radius * cos_a
    y = cy + sgn_y * h + radius * sin_a
    return (x, y, z)


def get_circle_pos(px, py, cx, cy, radius, z):
    return (cx + radius * px, cy + radius * py, z)


def create_sink_block(marble_mat):
    mesh = bpy.data.meshes.new("SinkBlock")
    obj = bpy.data.objects.new("SinkBlock", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    k = 6
    N = 4 * k  # 24

    # Prepare perimeter loop coordinates normalized (-1..1)
    boundary_coords = []
    for i_idx in range(k):
        boundary_coords.append((-1.0 + 2.0 * i_idx / k, -1.0))
    for j_idx in range(k):
        boundary_coords.append((1.0, -1.0 + 2.0 * j_idx / k))
    for i_idx in range(k, 0, -1):
        boundary_coords.append((-1.0 + 2.0 * i_idx / k, 1.0))
    for j_idx in range(k, 0, -1):
        boundary_coords.append((-1.0, -1.0 + 2.0 * j_idx / k))

    # Helper functions to build rings of BMVerts
    def make_rect_loop(x_min, x_max, y_min, y_max, radius, z):
        verts = []
        for u_norm, v_norm in boundary_coords:
            px = u_norm * math.sqrt(max(0.0, 1.0 - v_norm * v_norm / 2.0))
            py = v_norm * math.sqrt(max(0.0, 1.0 - u_norm * u_norm / 2.0))
            pos = get_rounded_rect_pos(px, py, x_min, x_max, y_min, y_max, radius, z)
            verts.append(bm.verts.new(pos))
        return verts

    def make_circle_loop(cx, cy, radius, z):
        verts = []
        for u_norm, v_norm in boundary_coords:
            px = u_norm * math.sqrt(max(0.0, 1.0 - v_norm * v_norm / 2.0))
            py = v_norm * math.sqrt(max(0.0, 1.0 - u_norm * u_norm / 2.0))
            pos = get_circle_pos(px, py, cx, cy, radius, z)
            verts.append(bm.verts.new(pos))
        return verts

    # 1. Outer bottom floor quad cap (Z = 0.0)
    transform_outer_bot = lambda px, py: get_rounded_rect_pos(
        px, py, -0.257, 0.257, -0.247, 0.247, radius=0.012, z=0.0
    )
    _, loop_0_bot = create_quad_cap_grid_verts_and_faces(
        bm, k, transform_outer_bot, reverse_winding=True
    )

    # 2. Sequential ring definitions from bottom to top, outer to inner, down to drain
    loop_1 = make_rect_loop(-0.260, 0.260, -0.250, 0.250, 0.015, 0.004)  # bot bevel
    loop_2 = make_rect_loop(-0.260, 0.260, -0.250, 0.250, 0.015, 0.080)  # mid wall
    loop_3 = make_rect_loop(-0.260, 0.260, -0.250, 0.250, 0.015, 0.156)  # top bevel
    loop_4 = make_rect_loop(-0.257, 0.257, -0.247, 0.247, 0.012, 0.160)  # outer top rim edge

    loop_5 = make_rect_loop(-0.212, 0.212, -0.202, 0.162, 0.042, 0.160)  # inner rim top edge
    loop_6 = make_rect_loop(-0.215, 0.215, -0.205, 0.165, 0.045, 0.156)  # inner bowl upper bevel

    loop_7 = make_rect_loop(-0.200, 0.200, -0.190, 0.150, 0.040, 0.090)  # bowl mid wall
    loop_8 = make_rect_loop(-0.185, 0.185, -0.175, 0.135, 0.035, 0.038)  # bowl bot bevel
    loop_9 = make_rect_loop(-0.180, 0.180, -0.170, 0.130, 0.030, 0.035)  # bowl floor outer edge

    loop_10 = make_circle_loop(0.0, -0.0175, 0.036, 0.028)                # drain rim upper
    loop_11 = make_circle_loop(0.0, -0.0175, 0.036, 0.020)                # drain rim lower wall

    # 3. Drain floor quad cap (Z = 0.020)
    transform_drain_bot = lambda px, py: get_circle_pos(
        px, py, 0.0, -0.0175, radius=0.036, z=0.020
    )
    _, loop_12_drain_bot = create_quad_cap_grid_verts_and_faces(
        bm, k, transform_drain_bot, reverse_winding=False
    )

    # 4. Connect all consecutive loops into a continuous pure quad surface
    all_rings = [
        loop_0_bot, loop_1, loop_2, loop_3, loop_4, loop_5, loop_6,
        loop_7, loop_8, loop_9, loop_10, loop_11, loop_12_drain_bot
    ]

    for r_idx in range(len(all_rings) - 1):
        r1 = all_rings[r_idx]
        r2 = all_rings[r_idx + 1]
        for i in range(N):
            ni = (i + 1) % N
            bm.faces.new((r1[i], r1[ni], r2[ni], r2[i]))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if marble_mat:
        mesh.materials.append(marble_mat)

    return obj


def create_cylinder(name, radius_bot, radius_top, height, segments=32, center=(0, 0, 0), material=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    cx, cy, cz = center
    k = max(1, segments // 4)

    transform_bot = lambda px, py: (cx + radius_bot * px, cy + radius_bot * py, cz)
    transform_top = lambda px, py: (cx + radius_top * px, cy + radius_top * py, cz + height)

    _, bot_verts = create_quad_cap_grid_verts_and_faces(bm, k, transform_bot, reverse_winding=True)
    _, top_verts = create_quad_cap_grid_verts_and_faces(bm, k, transform_top, reverse_winding=False)

    N = 4 * k
    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if material:
        mesh.materials.append(material)

    return obj


def create_oriented_cylinder(name, r_start, r_end, p_start, p_end, segments=24, material=None):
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
    k = max(1, segments // 4)

    z_axis = Vector((0, 0, 1))
    rot_quat = z_axis.rotation_difference(direction)
    rot_mat = rot_quat.to_matrix().to_4x4()

    transform_bot = lambda px, py: p1 + (rot_mat @ Vector((r_start * px, r_start * py, 0)))
    transform_top = lambda px, py: p1 + (rot_mat @ Vector((r_end * px, r_end * py, length)))

    _, bot_verts = create_quad_cap_grid_verts_and_faces(bm, k, transform_bot, reverse_winding=True)
    _, top_verts = create_quad_cap_grid_verts_and_faces(bm, k, transform_top, reverse_winding=False)

    N = 4 * k
    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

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
        # (position, left_handle, right_handle)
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
    # Build procedural materials
    marble_mat = create_marble_material()
    chrome_mat = create_chrome_material()

    # 1. Main Sink Block
    sink_block = create_sink_block(marble_mat)

    # 2. Drain Flange & Pop-up Stopper
    drain_center = (0.0, -0.0175)
    drain_flange = create_cylinder(
        "DrainFlange",
        radius_bot=0.035,
        radius_top=0.038,
        height=0.005,
        segments=32,
        center=(drain_center[0], drain_center[1], 0.024),
        material=chrome_mat
    )

    drain_stopper = create_cylinder(
        "DrainStopper",
        radius_bot=0.024,
        radius_top=0.024,
        height=0.007,
        segments=32,
        center=(drain_center[0], drain_center[1], 0.030),
        material=chrome_mat
    )

    # 3. Faucet Base Escutcheon (Back-left rim)
    faucet_base_pos = (-0.14, 0.205)

    escutcheon = create_cylinder(
        "FaucetEscutcheon",
        radius_bot=0.028,
        radius_top=0.024,
        height=0.012,
        segments=32,
        center=(faucet_base_pos[0], faucet_base_pos[1], 0.160),
        material=chrome_mat
    )

    # 4. Faucet Main Body Pillar
    faucet_pillar = create_cylinder(
        "FaucetPillar",
        radius_bot=0.020,
        radius_top=0.017,
        height=0.048,
        segments=32,
        center=(faucet_base_pos[0], faucet_base_pos[1], 0.172),
        material=chrome_mat
    )

    # 5. Gooseneck Spout Tube
    spout = create_gooseneck_spout(chrome_mat)

    # 6. Aerator Nozzle Tip at Spout Outlet
    aerator = create_oriented_cylinder(
        "FaucetAerator",
        r_start=0.0125,
        r_end=0.0135,
        p_start=(-0.04, 0.035, 0.325),
        p_end=(-0.034, 0.025, 0.306),
        segments=24,
        material=chrome_mat
    )

    # 7. Single Control Handle Assembly (Side Mounted Lever)
    handle_stem = create_oriented_cylinder(
        "HandleStem",
        r_start=0.006,
        r_end=0.006,
        p_start=(-0.14 + 0.016, 0.205, 0.202),
        p_end=(-0.14 + 0.034, 0.205, 0.202),
        segments=16,
        material=chrome_mat
    )

    handle_hub = create_cylinder(
        "HandleHub",
        radius_bot=0.009,
        radius_top=0.009,
        height=0.014,
        segments=20,
        center=(-0.14 + 0.034, 0.205, 0.195),
        material=chrome_mat
    )

    handle_lever = create_oriented_cylinder(
        "HandleLever",
        r_start=0.005,
        r_end=0.003,
        p_start=(-0.14 + 0.034, 0.205, 0.202),
        p_end=(-0.14 + 0.052, 0.205 - 0.045, 0.270),
        segments=20,
        material=chrome_mat
    )

    # Parent all components to main Sink Block for clean object hierarchy
    children = [
        drain_flange, drain_stopper, escutcheon, faucet_pillar,
        spout, aerator, handle_stem, handle_hub, handle_lever
    ]

    for child in children:
        if child:
            child.parent = sink_block
            child.matrix_parent_inverse = sink_block.matrix_world.inverted()

    # Ensure sink block is active and selected
    sink_block.select_set(True)
    bpy.context.view_layer.objects.active = sink_block


if __name__ == "__main__":
    main()