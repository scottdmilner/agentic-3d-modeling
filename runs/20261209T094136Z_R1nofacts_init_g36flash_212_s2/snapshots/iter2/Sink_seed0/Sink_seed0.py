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
    mesh = bpy.data.meshes.new("SinkBasin")
    basin_obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(basin_obj)

    bm = bmesh.new()

    dx, dy, dz = 0.38, 0.25, 0.20

    # Outer perimeter vertices
    v0 = bm.verts.new((-dx, -dy, 0.0))
    v1 = bm.verts.new((dx, -dy, 0.0))
    v2 = bm.verts.new((dx, dy, 0.0))
    v3 = bm.verts.new((-dx, dy, 0.0))

    v4 = bm.verts.new((-dx, -dy, -dz))
    v5 = bm.verts.new((dx, -dy, -dz))
    v6 = bm.verts.new((dx, dy, -dz))
    v7 = bm.verts.new((-dx, dy, -dz))

    # Inner cavity top rim opening (wider deck at back for faucet mount)
    v8 = bm.verts.new((-0.32, -0.19, 0.0))
    v9 = bm.verts.new((0.32, -0.19, 0.0))
    v10 = bm.verts.new((0.32, 0.11, 0.0))
    v11 = bm.verts.new((-0.32, 0.11, 0.0))

    # Inner cavity floor (slightly tapered for realistic basin walls)
    v12 = bm.verts.new((-0.29, -0.17, -0.175))
    v13 = bm.verts.new((0.29, -0.17, -0.175))
    v14 = bm.verts.new((0.29, 0.09, -0.175))
    v15 = bm.verts.new((-0.29, 0.09, -0.175))

    # Outer vertical walls
    bm.faces.new((v0, v4, v5, v1))
    bm.faces.new((v1, v5, v6, v2))
    bm.faces.new((v2, v6, v7, v3))
    bm.faces.new((v3, v7, v4, v0))
    # Bottom exterior face
    bm.faces.new((v4, v7, v6, v5))

    # Top rim faces (flat deck around top)
    bm.faces.new((v0, v1, v9, v8))
    bm.faces.new((v1, v2, v10, v9))
    bm.faces.new((v2, v3, v11, v10))
    bm.faces.new((v3, v0, v8, v11))

    # Inner basin interior walls
    bm.faces.new((v8, v9, v13, v12))
    bm.faces.new((v9, v10, v14, v13))
    bm.faces.new((v10, v11, v15, v14))
    bm.faces.new((v11, v8, v12, v15))
    # Interior cavity floor
    bm.faces.new((v12, v13, v14, v15))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading and bevel modifier for rounded interior edges
    bpy.ops.object.select_all(action="DESELECT")
    basin_obj.select_set(True)
    bpy.context.view_layer.objects.active = basin_obj

    bev = basin_obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.02
    bev.segments = 5
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)

    bpy.ops.object.modifier_apply(modifier="Bevel")
    bpy.ops.object.shade_smooth()

    return basin_obj


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.04, -0.175
    parts = []

    # Flange Ring
    flange = create_cylinder(
        "DrainFlange", 0.045, 0.045, 0.003, location=(cx, cy, cz + 0.001)
    )
    parts.append(flange)

    # Recessed Drain Cup
    cup = create_cylinder(
        "DrainCup", 0.036, 0.036, 0.014, location=(cx, cy, cz - 0.012)
    )
    parts.append(cup)

    # Strainer Grate Plate
    grate = create_cylinder(
        "DrainGrate", 0.035, 0.035, 0.003, location=(cx, cy, cz - 0.008)
    )
    parts.append(grate)

    # Central Stem Pin
    stem = create_cylinder(
        "DrainPinStem", 0.004, 0.004, 0.020, location=(cx, cy, cz - 0.004)
    )
    parts.append(stem)

    # Central Stopper Knob
    knob = create_cylinder(
        "DrainPinKnob", 0.010, 0.008, 0.010, location=(cx, cy, cz + 0.012)
    )
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.18, 0.0
    parts = []

    # Base Escutcheon Plate Ring
    base_ring = create_cylinder(
        "FaucetBaseRing", 0.032, 0.027, 0.012, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    # Faucet Hub Column
    hub = create_cylinder(
        "FaucetHub", 0.022, 0.022, 0.075, location=(fx, fy, fz + 0.012)
    )
    parts.append(hub)

    # Collar Ring
    collar = create_cylinder(
        "FaucetCollar",
        0.024,
        0.024,
        0.008,
        location=(fx, fy, fz + 0.012 + 0.075),
    )
    parts.append(collar)

    # Side Handle Socket
    hx, hy, hz = fx + 0.020, fy, fz + 0.052
    handle_socket = create_cylinder(
        "HandleSocket",
        0.010,
        0.010,
        0.025,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_socket)

    # Single Lever Control Arm
    lever = create_cylinder(
        "HandleLever",
        0.006,
        0.004,
        0.080,
        location=(hx + 0.018, hy, hz + 0.030),
        rotation=(math.radians(-15), math.radians(10), 0),
    )
    parts.append(lever)

    # Gooseneck Curved Spout Tube
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.012
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    # Base riser
    pts[0].co = (fx, fy, fz + 0.095)
    pts[0].handle_left = (fx, fy, fz + 0.06)
    pts[0].handle_right = (fx, fy, fz + 0.18)

    # Vertical ascent
    pts[1].co = (fx, fy, fz + 0.25)
    pts[1].handle_left = (fx, fy, fz + 0.20)
    pts[1].handle_right = (fx, fy, fz + 0.31)

    # Top arch curving forward over basin
    pts[2].co = (fx, fy - 0.10, fz + 0.32)
    pts[2].handle_left = (fx, fy - 0.03, fz + 0.32)
    pts[2].handle_right = (fx, fy - 0.16, fz + 0.32)

    # Spout nozzle tip pointing down
    pts[3].co = (fx, fy - 0.18, fz + 0.18)
    pts[3].handle_left = (fx, fy - 0.18, fz + 0.23)
    pts[3].handle_right = (fx, fy - 0.18, fz + 0.13)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    # Aerator Nozzle & Filter Cap at Spout Tip
    nozzle = create_cylinder(
        "AeratorNozzle",
        0.014,
        0.013,
        0.020,
        location=(fx, fy - 0.18, fz + 0.168),
    )
    parts.append(nozzle)

    filter_disk = create_cylinder(
        "AeratorFilter",
        0.012,
        0.012,
        0.003,
        location=(fx, fy - 0.18, fz + 0.157),
    )
    parts.append(filter_disk)

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.20, 0.18, 0.0
    parts = []

    # Flange Base Ring
    flange = create_cylinder(
        "SoapFlange", 0.018, 0.016, 0.008, location=(sx, sy, sz)
    )
    parts.append(flange)

    # Dispenser Pump Head
    head = create_cylinder(
        "SoapHead", 0.012, 0.012, 0.035, location=(sx, sy, sz + 0.008)
    )
    parts.append(head)

    # Dispenser Spout Pipe
    spout = create_cylinder(
        "SoapSpout",
        0.004,
        0.003,
        0.050,
        location=(sx, sy - 0.022, sz + 0.036),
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

    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = basin
    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    # Position centered at origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()
