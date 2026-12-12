import math
import bmesh
import bpy
from mathutils import Euler, Vector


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
    # Move origin to the center of the bottom cap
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
    # Outer block: 0.78m wide (X), 0.52m deep (Y), 0.22m high (Z)
    bm_outer = bmesh.new()
    mesh_outer = bpy.data.meshes.new("SinkOuter")
    outer_obj = bpy.data.objects.new("SinkOuter", mesh_outer)
    bpy.context.collection.objects.link(outer_obj)

    bmesh.ops.create_cube(bm_outer, size=1.0)
    bmesh.ops.scale(bm_outer, vec=Vector((0.78, 0.52, 0.22)), verts=bm_outer.verts)
    bmesh.ops.translate(bm_outer, vec=Vector((0, 0, -0.11)), verts=bm_outer.verts)
    bm_outer.to_mesh(mesh_outer)
    bm_outer.free()

    # Outer bevel for subtle rounded bottom & side corners
    bpy.ops.object.select_all(action="DESELECT")
    outer_obj.select_set(True)
    bpy.context.view_layer.objects.active = outer_obj

    bev_outer = outer_obj.modifiers.new("BevelOuter", "BEVEL")
    bev_outer.width = 0.015
    bev_outer.segments = 4
    bev_outer.limit_method = "ANGLE"
    bev_outer.angle_limit = math.radians(40)
    bpy.ops.object.modifier_apply(modifier="BevelOuter")

    # Cavity Cutter: 0.68m (X), 0.40m (Y), 0.22m (Z)
    # Positioned to leave a 9cm back deck for faucet and 5cm/3cm side/front rims
    bm_cutter = bmesh.new()
    mesh_cutter = bpy.data.meshes.new("SinkCutter")
    cutter_obj = bpy.data.objects.new("SinkCutter", mesh_cutter)
    bpy.context.collection.objects.link(cutter_obj)

    bmesh.ops.create_cube(bm_cutter, size=1.0)
    bmesh.ops.scale(bm_cutter, vec=Vector((0.68, 0.40, 0.22)), verts=bm_cutter.verts)
    bmesh.ops.translate(bm_cutter, vec=Vector((0, -0.03, -0.09)), verts=bm_cutter.verts)
    bm_cutter.to_mesh(mesh_cutter)
    bm_cutter.free()

    # Bevel cutter vertical and bottom edges to form smooth interior basin cavity edges
    bpy.ops.object.select_all(action="DESELECT")
    cutter_obj.select_set(True)
    bpy.context.view_layer.objects.active = cutter_obj

    bev_cutter = cutter_obj.modifiers.new("BevelCutter", "BEVEL")
    bev_cutter.width = 0.045
    bev_cutter.segments = 8
    bev_cutter.limit_method = "ANGLE"
    bev_cutter.angle_limit = math.radians(40)
    bpy.ops.object.modifier_apply(modifier="BevelCutter")

    # Boolean difference to carve deep basin cavity into sink block
    bpy.ops.object.select_all(action="DESELECT")
    outer_obj.select_set(True)
    bpy.context.view_layer.objects.active = outer_obj

    bool_mod = outer_obj.modifiers.new("SinkCavity", "BOOLEAN")
    bool_mod.operation = "DIFFERENCE"
    bool_mod.object = cutter_obj
    bpy.ops.object.modifier_apply(modifier="SinkCavity")

    bpy.data.objects.remove(cutter_obj, do_unlink=True)

    # Bevel top rim edge for a clean smooth rim transition
    bev_rim = outer_obj.modifiers.new("BevelRim", "BEVEL")
    bev_rim.width = 0.004
    bev_rim.segments = 3
    bev_rim.limit_method = "ANGLE"
    bev_rim.angle_limit = math.radians(60)
    bpy.ops.object.modifier_apply(modifier="BevelRim")

    bpy.ops.object.shade_smooth()
    return outer_obj


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.03, -0.19
    parts = []

    # Flange Ring flush with basin floor
    flange = create_cylinder(
        "DrainFlange", 0.046, 0.046, 0.004, location=(cx, cy, cz + 0.001)
    )
    parts.append(flange)

    # Recessed Drain Cup
    cup = create_cylinder(
        "DrainCup", 0.038, 0.038, 0.014, location=(cx, cy, cz - 0.013)
    )
    parts.append(cup)

    # Strainer Grate Plate
    grate = create_cylinder(
        "DrainGrate", 0.036, 0.036, 0.003, location=(cx, cy, cz - 0.008)
    )
    parts.append(grate)

    # Strainer Pin Stem
    stem = create_cylinder(
        "DrainPinStem", 0.004, 0.004, 0.022, location=(cx, cy, cz - 0.005)
    )
    parts.append(stem)

    # Stopper Knob
    knob = create_cylinder(
        "DrainPinKnob", 0.011, 0.008, 0.010, location=(cx, cy, cz + 0.017)
    )
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.17, 0.0
    parts = []

    # 1. Base Escutcheon Ring (tapered flange on deck)
    base_ring = create_cylinder(
        "FaucetBaseRing", 0.032, 0.026, 0.012, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    # 2. Main Vertical Hub Body
    hub = create_cylinder(
        "FaucetHub", 0.022, 0.022, 0.080, location=(fx, fy, fz + 0.012)
    )
    parts.append(hub)

    # Accent Swivel Collar Ring
    collar = create_cylinder(
        "FaucetCollar", 0.024, 0.024, 0.008, location=(fx, fy, fz + 0.092)
    )
    parts.append(collar)

    # 3. Side Handle Assembly (connected directly to faucet body)
    # Socket extending from hub side along +X axis
    socket_pos = (fx + 0.018, fy, fz + 0.055)
    handle_socket = create_cylinder(
        "HandleSocket",
        0.012,
        0.012,
        0.022,
        location=socket_pos,
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_socket)

    # Handle Pivot Ball / Cap
    pivot_pos = (fx + 0.030, fy, fz + 0.055)
    handle_pivot = create_cylinder(
        "HandlePivot",
        0.014,
        0.014,
        0.016,
        location=pivot_pos,
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_pivot)

    # Tapered Lever Rod (angled upward and forward from pivot)
    lever_rot = (math.radians(20), math.radians(-10), 0)
    lever = create_cylinder(
        "HandleLever",
        0.007,
        0.004,
        0.095,
        location=pivot_pos,
        rotation=lever_rot,
    )
    parts.append(lever)

    # Lever Cap Ball (precisely aligned at tip of lever rod)
    rot_matrix = Euler(lever_rot, "XYZ").to_matrix()
    tip_offset = rot_matrix @ Vector((0, 0, 0.095))
    cap_pos = Vector(pivot_pos) + tip_offset

    cap = create_cylinder(
        "HandleCap",
        0.005,
        0.002,
        0.010,
        location=(cap_pos.x, cap_pos.y, cap_pos.z),
        rotation=lever_rot,
    )
    parts.append(cap)

    # 4. Gooseneck Spout Tube
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    pts[0].co = (fx, fy, fz + 0.098)
    pts[0].handle_left = (fx, fy, fz + 0.070)
    pts[0].handle_right = (fx, fy, fz + 0.180)

    pts[1].co = (fx, fy, fz + 0.260)
    pts[1].handle_left = (fx, fy, fz + 0.210)
    pts[1].handle_right = (fx, fy - 0.05, fz + 0.310)

    pts[2].co = (fx, fy - 0.12, fz + 0.300)
    pts[2].handle_left = (fx, fy - 0.07, fz + 0.300)
    pts[2].handle_right = (fx, fy - 0.17, fz + 0.290)

    pts[3].co = (fx, fy - 0.20, fz + 0.180)
    pts[3].handle_left = (fx, fy - 0.20, fz + 0.230)
    pts[3].handle_right = (fx, fy - 0.20, fz + 0.130)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    # 5. Aerator Nozzle at Spout Tip
    nozzle_pos = (fx, fy - 0.20, fz + 0.170)
    nozzle = create_cylinder(
        "AeratorNozzle", 0.014, 0.013, 0.020, location=nozzle_pos
    )
    parts.append(nozzle)

    filter_disk = create_cylinder(
        "AeratorFilter",
        0.012,
        0.012,
        0.003,
        location=(fx, fy - 0.20, fz + 0.159),
    )
    parts.append(filter_disk)

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.22, 0.17, 0.0
    parts = []

    # Base Flange
    flange = create_cylinder(
        "SoapFlange", 0.018, 0.016, 0.008, location=(sx, sy, sz)
    )
    parts.append(flange)

    # Pump Head Body
    head = create_cylinder(
        "SoapHead", 0.012, 0.012, 0.032, location=(sx, sy, sz + 0.008)
    )
    parts.append(head)

    # Spout Nozzle Tube
    spout = create_cylinder(
        "SoapSpout",
        0.004,
        0.003,
        0.050,
        location=(sx, sy - 0.020, sz + 0.035),
        rotation=(math.radians(75), 0, 0),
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

    # Join into a single clean assembly
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = basin
    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    # Centered at origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()
