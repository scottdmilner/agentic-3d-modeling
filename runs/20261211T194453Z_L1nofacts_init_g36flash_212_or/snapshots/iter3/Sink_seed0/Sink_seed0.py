import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_cylinder_obj(
    name, radius, height, location, rotation=(0, 0, 0), segments=32
):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    bmesh.ops.translate(bm, vec=Vector((0, 0, height / 2.0)), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    obj.rotation_euler = rotation

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()

    return obj


def create_sink_basin():
    mesh = bpy.data.meshes.new("SinkBasin")
    basin_obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(basin_obj)

    bm = bmesh.new()

    width = 0.78
    depth = 0.52
    height = 0.22

    # Outer bottom vertices
    v0 = bm.verts.new((-width / 2, -depth / 2, -height))
    v1 = bm.verts.new((width / 2, -depth / 2, -height))
    v2 = bm.verts.new((width / 2, depth / 2, -height))
    v3 = bm.verts.new((-width / 2, depth / 2, -height))

    # Outer top rim vertices
    v4 = bm.verts.new((-width / 2, -depth / 2, 0.0))
    v5 = bm.verts.new((width / 2, -depth / 2, 0.0))
    v6 = bm.verts.new((width / 2, depth / 2, 0.0))
    v7 = bm.verts.new((-width / 2, depth / 2, 0.0))

    # Inner top rim (wider back deck for faucet)
    rim_front = 0.045
    rim_side = 0.045
    rim_back = 0.095

    v8 = bm.verts.new((-width / 2 + rim_side, -depth / 2 + rim_front, 0.0))
    v9 = bm.verts.new((width / 2 - rim_side, -depth / 2 + rim_front, 0.0))
    v10 = bm.verts.new((width / 2 - rim_side, depth / 2 - rim_back, 0.0))
    v11 = bm.verts.new((-width / 2 + rim_side, depth / 2 - rim_back, 0.0))

    # Inner cavity floor
    cav_w = (width / 2 - rim_side) * 0.92
    cav_f = (-depth / 2 + rim_front) * 0.92
    cav_b = (depth / 2 - rim_back) * 0.92

    v12 = bm.verts.new((-cav_w, cav_f, -0.19))
    v13 = bm.verts.new((cav_w, cav_f, -0.19))
    v14 = bm.verts.new((cav_w, cav_b, -0.19))
    v15 = bm.verts.new((-cav_w, cav_b, -0.19))

    # Outer Faces
    bm.faces.new([v0, v3, v2, v1])
    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v1, v2, v6, v5])
    bm.faces.new([v2, v3, v7, v6])
    bm.faces.new([v3, v0, v4, v7])

    # Rim Faces
    bm.faces.new([v4, v5, v9, v8])
    bm.faces.new([v5, v6, v10, v9])
    bm.faces.new([v6, v7, v11, v10])
    bm.faces.new([v7, v4, v8, v11])

    # Cavity Wall Faces
    bm.faces.new([v8, v9, v13, v12])
    bm.faces.new([v9, v10, v14, v13])
    bm.faces.new([v10, v11, v15, v14])
    bm.faces.new([v11, v8, v12, v15])

    # Cavity Floor
    bm.faces.new([v12, v13, v14, v15])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    bm.to_mesh(mesh)
    bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    basin_obj.select_set(True)
    bpy.context.view_layer.objects.active = basin_obj
    bpy.ops.object.shade_smooth()

    bev = basin_obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.02
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)

    return basin_obj


def create_drain(location):
    drain_objs = []

    flange = create_cylinder_obj(
        "DrainFlange",
        radius=0.048,
        height=0.003,
        location=location + Vector((0, 0, 0.001)),
        segments=32,
    )
    drain_objs.append(flange)

    cup = create_cylinder_obj(
        "DrainCup",
        radius=0.038,
        height=0.015,
        location=location - Vector((0, 0, 0.012)),
        segments=32,
    )
    drain_objs.append(cup)

    strainer = create_cylinder_obj(
        "DrainStrainer",
        radius=0.036,
        height=0.002,
        location=location - Vector((0, 0, 0.008)),
        segments=32,
    )
    drain_objs.append(strainer)

    pin = create_cylinder_obj(
        "DrainPin",
        radius=0.004,
        height=0.02,
        location=location - Vector((0, 0, 0.004)),
        segments=16,
    )
    drain_objs.append(pin)

    knob = create_cylinder_obj(
        "DrainKnob",
        radius=0.01,
        height=0.008,
        location=location + Vector((0, 0, 0.008)),
        segments=16,
    )
    drain_objs.append(knob)

    return drain_objs


def create_faucet():
    faucet_objs = []
    base_loc = Vector((0.0, 0.21, 0.0))

    # Base Flange
    base_flange = create_cylinder_obj(
        "FaucetBaseFlange",
        radius=0.034,
        height=0.012,
        location=base_loc,
        segments=32,
    )
    faucet_objs.append(base_flange)

    # Lower Main Hub
    hub_loc = base_loc + Vector((0, 0, 0.012))
    hub = create_cylinder_obj(
        "FaucetHub", radius=0.023, height=0.07, location=hub_loc, segments=32
    )
    faucet_objs.append(hub)

    # Accent Collar
    ring_loc = hub_loc + Vector((0, 0, 0.07))
    ring = create_cylinder_obj(
        "FaucetRing", radius=0.025, height=0.008, location=ring_loc, segments=32
    )
    faucet_objs.append(ring)

    # Handle Mount Socket
    handle_socket_loc = hub_loc + Vector((0.021, 0, 0.04))
    socket = create_cylinder_obj(
        "HandleSocket",
        radius=0.012,
        height=0.022,
        location=handle_socket_loc,
        rotation=(0, math.radians(90), 0),
        segments=24,
    )
    faucet_objs.append(socket)

    # Handle Lever Arm
    lever_loc = handle_socket_loc + Vector((0.018, 0, 0.01))
    lever = create_cylinder_obj(
        "HandleLever",
        radius=0.005,
        height=0.085,
        location=lever_loc,
        rotation=(math.radians(-12), math.radians(35), 0),
        segments=16,
    )
    faucet_objs.append(lever)

    # Handle Tip Knob
    knob_loc = lever_loc + Vector((0.032, -0.01, 0.07))
    knob = create_cylinder_obj(
        "HandleKnob",
        radius=0.007,
        height=0.014,
        location=knob_loc,
        segments=16,
    )
    faucet_objs.append(knob)

    # Gooseneck Spout Curve
    curve_data = bpy.data.curves.new("SpoutCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 10
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)
    pts = spline.bezier_points

    spout_start = ring_loc + Vector((0, 0, 0.008))

    pts[0].co = spout_start
    pts[0].handle_left = spout_start - Vector((0, 0, 0.05))
    pts[0].handle_right = spout_start + Vector((0, 0, 0.08))

    pts[1].co = spout_start + Vector((0, -0.01, 0.15))
    pts[1].handle_left = pts[1].co - Vector((0, 0, 0.06))
    pts[1].handle_right = pts[1].co + Vector((0, -0.03, 0.08))

    pts[2].co = spout_start + Vector((0, -0.15, 0.24))
    pts[2].handle_left = pts[2].co + Vector((0, 0.06, 0.02))
    pts[2].handle_right = pts[2].co - Vector((0, 0.08, 0.02))

    pts[3].co = spout_start + Vector((0, -0.23, 0.11))
    pts[3].handle_left = pts[3].co + Vector((0, 0, 0.06))
    pts[3].handle_right = pts[3].co - Vector((0, 0, 0.04))

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    faucet_objs.append(spout_obj)

    # Aerator Nozzle
    nozzle_loc = spout_start + Vector((0, -0.23, 0.098))
    nozzle = create_cylinder_obj(
        "AeratorNozzle",
        radius=0.014,
        height=0.022,
        location=nozzle_loc,
        segments=24,
    )
    faucet_objs.append(nozzle)

    return faucet_objs


def create_soap_dispenser():
    disp_objs = []
    loc = Vector((-0.24, 0.21, 0.0))

    flange = create_cylinder_obj(
        "SoapFlange", radius=0.018, height=0.008, location=loc, segments=24
    )
    disp_objs.append(flange)

    head = create_cylinder_obj(
        "SoapHead",
        radius=0.012,
        height=0.035,
        location=loc + Vector((0, 0, 0.008)),
        segments=24,
    )
    disp_objs.append(head)

    nozzle = create_cylinder_obj(
        "SoapNozzle",
        radius=0.004,
        height=0.05,
        location=loc + Vector((0, -0.02, 0.035)),
        rotation=(math.radians(82), 0, 0),
        segments=16,
    )
    disp_objs.append(nozzle)

    return disp_objs


def main():
    clear_scene()

    basin = create_sink_basin()
    drain_parts = create_drain(Vector((0.0, -0.023, -0.19)))
    faucet_parts = create_faucet()
    soap_parts = create_soap_dispenser()

    all_objs = [basin] + drain_parts + faucet_parts + soap_parts

    bpy.ops.object.select_all(action="DESELECT")
    basin.select_set(True)
    bpy.context.view_layer.objects.active = basin

    # Apply bevel modifier before join
    bpy.ops.object.modifier_apply(modifier="Bevel")

    # Select all objects and join into single mesh
    for obj in all_objs:
        obj.select_set(True)

    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    # Centered origin at bounds center
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()
