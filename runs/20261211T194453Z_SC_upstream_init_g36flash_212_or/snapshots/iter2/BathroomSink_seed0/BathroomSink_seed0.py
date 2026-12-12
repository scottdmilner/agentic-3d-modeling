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

    # Distortion nodes for realistic organic veining
    noise_dist = nodes.new(type='ShaderNodeTexNoise')
    noise_dist.inputs['Scale'].default_value = 2.5
    noise_dist.inputs['Detail'].default_value = 3.0

    scale_dist = nodes.new(type='ShaderNodeVectorMath')
    scale_dist.operation = 'SCALE'
    scale_dist.inputs['Scale'].default_value = 0.12

    add_vec = nodes.new(type='ShaderNodeVectorMath')
    add_vec.operation = 'ADD'

    # Main marble noise
    noise_vein = nodes.new(type='ShaderNodeTexNoise')
    noise_vein.inputs['Scale'].default_value = 4.5
    noise_vein.inputs['Detail'].default_value = 6.0
    noise_vein.inputs['Roughness'].default_value = 0.55

    ramp = nodes.new(type='ShaderNodeValToRGB')
    bump = nodes.new(type='ShaderNodeBump')

    # Dark Forest Green Marble Color Ramp
    ramp.color_ramp.interpolation = 'LINEAR'

    # Base dark forest green stone
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.001, 0.010, 0.004, 1.0)

    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.003, 0.022, 0.009, 1.0)

    # Emerald / Jade green marble veins
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.010, 0.065, 0.028, 1.0)

    e3 = ramp.color_ramp.elements.new(0.85)
    e3.color = (0.040, 0.200, 0.090, 1.0)

    ramp.color_ramp.elements[-1].position = 0.95
    ramp.color_ramp.elements[-1].color = (0.150, 0.400, 0.250, 1.0)

    # Bump for subtle polished surface variation
    bump.inputs['Strength'].default_value = 0.004

    # High gloss polish
    bsdf.inputs['Roughness'].default_value = 0.04

    # Link nodes correctly
    links.new(tex_coord.outputs['Object'], noise_dist.inputs['Vector'])
    links.new(noise_dist.outputs['Color'], scale_dist.inputs['Vector'])
    links.new(tex_coord.outputs['Object'], add_vec.inputs[0])
    links.new(scale_dist.outputs['Vector'], add_vec.inputs[1])
    links.new(add_vec.outputs['Vector'], noise_vein.inputs['Vector'])
    links.new(noise_vein.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(noise_vein.outputs['Fac'], bump.inputs['Height'])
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

    bsdf.inputs['Base Color'].default_value = (0.95, 0.95, 0.96, 1.0)
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = 0.02

    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def make_rounded_rect_pts(x_min, x_max, y_min, y_max, radius, segs_per_corner=6):
    pts = []
    corners = [
        (x_max - radius, y_min + radius, 270, 360), # Bottom-Right
        (x_max - radius, y_max - radius, 0, 90),    # Top-Right
        (x_min + radius, y_max - radius, 90, 180),   # Top-Left
        (x_min + radius, y_min + radius, 180, 270)   # Bottom-Left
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
    N = 24  # Vertex count per loop

    # 1. Outer top boundary (Z = 0.18)
    pts_outer_top = make_rounded_rect_pts(-0.26, 0.26, -0.25, 0.25, radius=0.015, segs_per_corner=6)
    v_outer_top = [bm.verts.new((x, y, 0.18)) for x, y in pts_outer_top]

    # 2. Outer bottom boundary (Z = 0.0)
    v_outer_bot = [bm.verts.new((x, y, 0.0)) for x, y in pts_outer_top]

    # 3. Inner bowl top opening boundary (Z = 0.18)
    pts_inner_top = make_rounded_rect_pts(-0.215, 0.215, -0.205, 0.165, radius=0.045, segs_per_corner=6)
    v_inner_top = [bm.verts.new((x, y, 0.18)) for x, y in pts_inner_top]

    # 4. Inner bowl bottom boundary (Z = 0.035)
    pts_inner_bot = make_rounded_rect_pts(-0.185, 0.185, -0.175, 0.135, radius=0.035, segs_per_corner=6)
    v_inner_bot = [bm.verts.new((x, y, 0.035)) for x, y in pts_inner_bot]

    # 5. Drain outer rim loop (Z = 0.025)
    drain_cx, drain_cy = 0.0, -0.0175
    pts_drain = make_circle_pts(drain_cx, drain_cy, radius=0.036, num_pts=24)
    v_drain = [bm.verts.new((x, y, 0.025)) for x, y in pts_drain]

    # 6. Drain recess floor loop (Z = 0.018)
    v_drain_bot = [bm.verts.new((x, y, 0.018)) for x, y in pts_drain]

    # Build faces
    for i in range(N):
        ni = (i + 1) % N
        # Outer side walls
        bm.faces.new((v_outer_bot[i], v_outer_bot[ni], v_outer_top[ni], v_outer_top[i]))
        # Top rim surface
        bm.faces.new((v_outer_top[i], v_outer_top[ni], v_inner_top[ni], v_inner_top[i]))
        # Bowl interior sloped walls
        bm.faces.new((v_inner_top[i], v_inner_top[ni], v_inner_bot[ni], v_inner_bot[i]))
        # Bowl floor sloping to drain
        bm.faces.new((v_inner_bot[i], v_inner_bot[ni], v_drain[ni], v_drain[i]))
        # Drain recess vertical wall
        bm.faces.new((v_drain[i], v_drain[ni], v_drain_bot[ni], v_drain_bot[i]))

    # Caps
    bm.faces.new(reversed(v_outer_bot))
    bm.faces.new(v_drain_bot)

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


def create_cylinder(name, radius_bot, radius_top, height, segments=32, center=(0, 0, 0), material=None):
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

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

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

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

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
    curve_data.bevel_depth = 0.011
    curve_data.bevel_resolution = 12

    spline = curve_data.splines.new('BEZIER')

    pts = [
        ((-0.14, 0.205, 0.240), (-0.14, 0.205, 0.220), (-0.14, 0.205, 0.310)),
        ((-0.14, 0.205, 0.405), (-0.14, 0.205, 0.350), (-0.14, 0.205, 0.455)),
        ((-0.09, 0.135, 0.455), (-0.12, 0.170, 0.455), (-0.06, 0.090, 0.455)),
        ((-0.04, 0.035, 0.345), (-0.055, 0.065, 0.390), (-0.03, 0.015, 0.315))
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

    stopper_bevel = drain_stopper.modifiers.new(name="Bevel", type='BEVEL')
    stopper_bevel.width = 0.001
    stopper_bevel.segments = 2

    # 3. Faucet Base Escutcheon (Back-left rim)
    faucet_base_pos = (-0.14, 0.205)

    escutcheon = create_cylinder(
        "FaucetEscutcheon",
        radius_bot=0.028,
        radius_top=0.024,
        height=0.012,
        segments=32,
        center=(faucet_base_pos[0], faucet_base_pos[1], 0.180),
        material=chrome_mat
    )

    # 4. Faucet Main Body Pillar
    faucet_pillar = create_cylinder(
        "FaucetPillar",
        radius_bot=0.020,
        radius_top=0.017,
        height=0.048,
        segments=32,
        center=(faucet_base_pos[0], faucet_base_pos[1], 0.192),
        material=chrome_mat
    )

    # 5. Gooseneck Spout Tube
    spout = create_gooseneck_spout(chrome_mat)

    # 6. Aerator Tip
    aerator = create_oriented_cylinder(
        "FaucetAerator",
        r_start=0.013,
        r_end=0.014,
        p_start=(-0.04, 0.035, 0.345),
        p_end=(-0.034, 0.025, 0.326),
        segments=24,
        material=chrome_mat
    )

    # 7. Single Control Handle Assembly
    handle_stem = create_oriented_cylinder(
        "HandleStem",
        r_start=0.006,
        r_end=0.006,
        p_start=(-0.14 + 0.016, 0.205, 0.222),
        p_end=(-0.14 + 0.034, 0.205, 0.222),
        segments=16,
        material=chrome_mat
    )

    handle_hub = create_cylinder(
        "HandleHub",
        radius_bot=0.009,
        radius_top=0.009,
        height=0.014,
        segments=20,
        center=(-0.14 + 0.034, 0.205, 0.215),
        material=chrome_mat
    )

    handle_lever = create_oriented_cylinder(
        "HandleLever",
        r_start=0.005,
        r_end=0.003,
        p_start=(-0.14 + 0.034, 0.205, 0.222),
        p_end=(-0.14 + 0.052, 0.205 - 0.045, 0.290),
        segments=20,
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