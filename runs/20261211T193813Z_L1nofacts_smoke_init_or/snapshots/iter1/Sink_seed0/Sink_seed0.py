import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_cylinder(
    name,
    radius1,
    radius2,
    height,
    location,
    rotation=(0, 0, 0),
    segments=32,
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
        radius1=radius1,
        radius2=radius2,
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
    # 1. Main outer rim deck plate
    mesh_rim = bpy.data.meshes.new("SinkRim")
    rim_obj = bpy.data.objects.new("SinkRim", mesh_rim)
    bpy.context.collection.objects.link(rim_obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((0.76, 0.52, 0.025)), verts=bm.verts)
    bm.to_mesh(mesh_rim)
    bm.free()

    # 2. Outer basin box below rim deck
    mesh_box = bpy.data.meshes.new("SinkBox")
    box_obj = bpy.data.objects.new("SinkBox", mesh_box)
    bpy.context.collection.objects.link(box_obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((0.68, 0.40, 0.20)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, -0.035, -0.10)), verts=bm.verts)
    bm.to_mesh(mesh_box)
    bm.free()

    # Join rim and outer box into outer body
    bpy.ops.object.select_all(action="DESELECT")
    rim_obj.select_set(True)
    box_obj.select_set(True)
    bpy.context.view_layer.objects.active = rim_obj
    bpy.ops.object.join()
    basin_outer = bpy.context.active_object
    basin_outer.name = "SinkOuter"

    # 3. Inner cavity cutter object
    mesh_cutter = bpy.data.meshes.new("CavityCutter")
    cutter_obj = bpy.data.objects.new("CavityCutter", mesh_cutter)
    bpy.context.collection.objects.link(cutter_obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((0.64, 0.36, 0.22)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, -0.035, -0.09)), verts=bm.verts)
    bm.to_mesh(mesh_cutter)
    bm.free()

    # Bevel cutter edges to create rounded interior edges inside basin
    bev_cutter = cutter_obj.modifiers.new("CutterBevel", "BEVEL")
    bev_cutter.width = 0.04
    bev_cutter.segments = 5
    bev_cutter.limit_method = "NONE"

    bpy.ops.object.select_all(action="DESELECT")
    cutter_obj.select_set(True)
    bpy.context.view_layer.objects.active = cutter_obj
    bpy.ops.object.modifier_apply(modifier="CutterBevel")

    # 4. Perform Boolean Difference to carve out recessed sink cavity
    bool_mod = basin_outer.modifiers.new("CavityCut", "BOOLEAN")
    bool_mod.operation = "DIFFERENCE"
    bool_mod.object = cutter_obj
    bool_mod.solver = "EXACT"

    bpy.ops.object.select_all(action="DESELECT")
    basin_outer.select_set(True)
    bpy.context.view_layer.objects.active = basin_outer
    bpy.ops.object.modifier_apply(modifier="CavityCut")

    bpy.data.objects.remove(cutter_obj, do_unlink=True)

    # 5. Drain Hole Cutout in cavity floor
    mesh_drain_hole = bpy.data.meshes.new("DrainHoleCutter")
    drain_hole_obj = bpy.data.objects.new("DrainHoleCutter", mesh_drain_hole)
    bpy.context.collection.objects.link(drain_hole_obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=32,
        radius1=0.046,
        radius2=0.046,
        depth=0.06,
    )
    bmesh.ops.translate(bm, vec=Vector((0, -0.035, -0.19)), verts=bm.verts)
    bm.to_mesh(mesh_drain_hole)
    bm.free()

    bool_drain = basin_outer.modifiers.new("DrainCut", "BOOLEAN")
    bool_drain.operation = "DIFFERENCE"
    bool_drain.object = drain_hole_obj
    bool_drain.solver = "EXACT"

    bpy.ops.object.select_all(action="DESELECT")
    basin_outer.select_set(True)
    bpy.context.view_layer.objects.active = basin_outer
    bpy.ops.object.modifier_apply(modifier="DrainCut")

    bpy.data.objects.remove(drain_hole_obj, do_unlink=True)

    # 6. Smooth shading and subtle rim edge bevel
    bpy.ops.object.select_all(action="DESELECT")
    basin_outer.select_set(True)
    bpy.context.view_layer.objects.active = basin_outer
    bpy.ops.object.shade_smooth()

    bev_rim = basin_outer.modifiers.new("RimBevel", "BEVEL")
    bev_rim.width = 0.003
    bev_rim.segments = 3
    bev_rim.limit_method = "ANGLE"
    bev_rim.angle_limit = math.radians(35)
    bpy.ops.object.modifier_apply(modifier="RimBevel")

    return basin_outer


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.035, -0.19
    parts = []

    # Flange Ring flush with bottom cavity floor
    flange = create_cylinder(
        "DrainFlange", 0.048, 0.046, 0.004, location=(cx, cy, cz + 0.001)
    )
    parts.append(flange)

    # Recessed Basin Drain Cup
    cup = create_cylinder(
        "DrainCup", 0.038, 0.038, 0.016, location=(cx, cy, cz - 0.012)
    )
    parts.append(cup)

    # Strainer Grate Plate
    grate = create_cylinder(
        "DrainGrate", 0.036, 0.036, 0.003, location=(cx, cy, cz - 0.008)
    )
    parts.append(grate)

    # Strainer Center Pin & Stopper Knob
    stem = create_cylinder(
        "DrainPinStem", 0.004, 0.004, 0.022, location=(cx, cy, cz - 0.003)
    )
    parts.append(stem)

    knob = create_cylinder(
        "DrainPinKnob", 0.012, 0.009, 0.010, location=(cx, cy, cz + 0.016)
    )
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.18, 0.0125
    parts = []

    # 1. Base Escutcheon Ring (tapered flange)
    base_ring = create_cylinder(
        "FaucetBaseRing", 0.034, 0.028, 0.014, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    # 2. Main Faucet Hub Body
    hub = create_cylinder(
        "FaucetHub", 0.023, 0.023, 0.075, location=(fx, fy, fz + 0.014)
    )
    parts.append(hub)

    # Accent Collar Ring
    collar = create_cylinder(
        "FaucetCollar",
        0.025,
        0.025,
        0.008,
        location=(fx, fy, fz + 0.014 + 0.075),
    )
    parts.append(collar)

    # 3. Side Handle Mount Socket & Lever
    hx, hy, hz = fx + 0.021, fy, fz + 0.052
    handle_socket = create_cylinder(
        "HandleSocket",
        0.013,
        0.013,
        0.020,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_socket)

    # Tapered Lever Arm
    lever = create_cylinder(
        "HandleLever",
        0.007,
        0.004,
        0.095,
        location=(hx + 0.018, hy, hz + 0.035),
        rotation=(math.radians(-12), math.radians(65), 0),
    )
    parts.append(lever)

    # Lever Cap Ball
    cap = create_cylinder(
        "HandleCap",
        0.007,
        0.003,
        0.010,
        location=(hx + 0.052, hy - 0.010, hz + 0.076),
    )
    parts.append(cap)

    # 4. Curved Gooseneck Spout Tube
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    # Point 0: Base riser above hub
    pts[0].co = (fx, fy, fz + 0.097)
    pts[0].handle_left = (fx, fy, fz + 0.06)
    pts[0].handle_right = (fx, fy, fz + 0.16)

    # Point 1: Vertical ascent
    pts[1].co = (fx, fy, fz + 0.23)
    pts[1].handle_left = (fx, fy, fz + 0.18)
    pts[1].handle_right = (fx, fy, fz + 0.30)

    # Point 2: Top arch forward over basin
    pts[2].co = (fx, fy - 0.11, fz + 0.32)
    pts[2].handle_left = (fx, fy - 0.04, fz + 0.32)
    pts[2].handle_right = (fx, fy - 0.17, fz + 0.32)

    # Point 3: Downward exit tip
    pts[3].co = (fx, fy - 0.20, fz + 0.18)
    pts[3].handle_left = (fx, fy - 0.20, fz + 0.23)
    pts[3].handle_right = (fx, fy - 0.20, fz + 0.13)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    # 5. Aerator Nozzle at Spout Tip
    nozzle_pos = (fx, fy - 0.20, fz + 0.168)
    nozzle = create_cylinder(
        "AeratorNozzle", 0.015, 0.014, 0.022, location=nozzle_pos
    )
    parts.append(nozzle)

    filter_disk = create_cylinder(
        "AeratorFilter",
        0.0125,
        0.0125,
        0.003,
        location=(fx, fy - 0.20, fz + 0.158),
    )
    parts.append(filter_disk)

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.20, 0.18, 0.0125
    parts = []

    # Flange Base
    flange = create_cylinder(
        "SoapFlange", 0.019, 0.017, 0.008, location=(sx, sy, sz)
    )
    parts.append(flange)

    # Pump Head Hub
    head = create_cylinder(
        "SoapHead", 0.013, 0.013, 0.036, location=(sx, sy, sz + 0.008)
    )
    parts.append(head)

    # Dispenser Spout Pipe
    spout = create_cylinder(
        "SoapSpout",
        0.0045,
        0.0035,
        0.055,
        location=(sx, sy - 0.024, sz + 0.038),
        rotation=(math.radians(80), 0, 0),
    )
    parts.append(spout)

    return parts


def main():
    clear_scene()

    basin = create_sink_basin()
    drain_parts = create_drain_assembly()
    faucet_parts = create_faucet()
    soap_parts = create_soap_dispenser()

    all_objs = [basin] + drain_parts + faucet_parts + soap_parts

    # Join into a single mesh assembly
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = basin
    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    # Position clean and centered at origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()
