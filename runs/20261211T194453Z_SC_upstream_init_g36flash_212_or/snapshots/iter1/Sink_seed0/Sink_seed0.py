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
    mesh = bpy.data.meshes.new("SinkBasinMesh")
    obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Outer dimensions
    x_out = 0.38
    y_front = -0.25
    y_back = 0.25
    z_top = 0.0
    z_bot = -0.22

    # Inner cavity top rim dimensions
    x_in = 0.34
    y_in_front = -0.20
    y_in_back = 0.13  # Wide back rim deck for faucet mount

    # Inner cavity bottom floor dimensions (slight taper)
    x_in_bot = 0.31
    y_in_bot_front = -0.18
    y_in_bot_back = 0.11
    z_in_bot = -0.19

    # Vertices creation
    v_b0 = bm.verts.new((-x_out, y_front, z_bot))
    v_b1 = bm.verts.new((x_out, y_front, z_bot))
    v_b2 = bm.verts.new((x_out, y_back, z_bot))
    v_b3 = bm.verts.new((-x_out, y_back, z_bot))

    v_t0 = bm.verts.new((-x_out, y_front, z_top))
    v_t1 = bm.verts.new((x_out, y_front, z_top))
    v_t2 = bm.verts.new((x_out, y_back, z_top))
    v_t3 = bm.verts.new((-x_out, y_back, z_top))

    v_it0 = bm.verts.new((-x_in, y_in_front, z_top))
    v_it1 = bm.verts.new((x_in, y_in_front, z_top))
    v_it2 = bm.verts.new((x_in, y_in_back, z_top))
    v_it3 = bm.verts.new((-x_in, y_in_back, z_top))

    v_ib0 = bm.verts.new((-x_in_bot, y_in_bot_front, z_in_bot))
    v_ib1 = bm.verts.new((x_in_bot, y_in_bot_front, z_in_bot))
    v_ib2 = bm.verts.new((x_in_bot, y_in_bot_back, z_in_bot))
    v_ib3 = bm.verts.new((-x_in_bot, y_in_bot_back, z_in_bot))

    # Outer bottom face
    bm.faces.new((v_b0, v_b3, v_b2, v_b1))

    # Outer side faces
    bm.faces.new((v_b0, v_b1, v_t1, v_t0))
    bm.faces.new((v_b1, v_b2, v_t2, v_t1))
    bm.faces.new((v_b2, v_b3, v_t3, v_t2))
    bm.faces.new((v_b3, v_b0, v_t0, v_t3))

    # Top rim deck faces
    bm.faces.new((v_t0, v_t1, v_it1, v_it0))
    bm.faces.new((v_t1, v_t2, v_it2, v_it1))
    bm.faces.new((v_t2, v_t3, v_it3, v_it2))
    bm.faces.new((v_t3, v_t0, v_it0, v_it3))

    # Inner cavity side faces
    bm.faces.new((v_it0, v_it1, v_ib1, v_ib0))
    bm.faces.new((v_it1, v_it2, v_ib2, v_ib1))
    bm.faces.new((v_it2, v_it3, v_ib3, v_ib2))
    bm.faces.new((v_it3, v_it0, v_ib0, v_ib3))

    # Inner cavity bottom floor face
    bm.faces.new((v_ib0, v_ib1, v_ib2, v_ib3))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()

    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.024
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)

    bpy.ops.object.modifier_apply(modifier="Bevel")

    return obj


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.035, -0.19
    parts = []

    flange = create_cylinder(
        "DrainFlange", 0.048, 0.048, 0.004, location=(cx, cy, cz + 0.002)
    )
    parts.append(flange)

    cup = create_cylinder(
        "DrainCup", 0.038, 0.038, 0.015, location=(cx, cy, cz - 0.012)
    )
    parts.append(cup)

    grate = create_cylinder(
        "DrainGrate", 0.036, 0.036, 0.003, location=(cx, cy, cz - 0.008)
    )
    parts.append(grate)

    knob = create_cylinder(
        "DrainPinKnob", 0.010, 0.008, 0.012, location=(cx, cy, cz + 0.010)
    )
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.19, 0.0
    parts = []

    # 1. Base ring
    base_ring = create_cylinder(
        "FaucetBaseRing", 0.032, 0.028, 0.012, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    # 2. Main vertical hub
    hub = create_cylinder(
        "FaucetHub", 0.022, 0.022, 0.070, location=(fx, fy, fz + 0.012)
    )
    parts.append(hub)

    # Collar ring
    collar = create_cylinder(
        "FaucetCollar",
        0.024,
        0.024,
        0.008,
        location=(fx, fy, fz + 0.012 + 0.070),
    )
    parts.append(collar)

    # 3. Side handle attached at base of faucet
    hx, hy, hz = fx + 0.020, fy, fz + 0.045
    handle_socket = create_cylinder(
        "HandleSocket",
        0.012,
        0.010,
        0.018,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_socket)

    lever = create_cylinder(
        "HandleLever",
        0.006,
        0.004,
        0.085,
        location=(hx + 0.015, hy, hz + 0.030),
        rotation=(math.radians(-10), math.radians(60), 0),
    )
    parts.append(lever)

    # 4. Curved Gooseneck Spout
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.012
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    # Start vertically above hub
    pts[0].co = (fx, fy, fz + 0.090)
    pts[0].handle_left = (fx, fy, fz + 0.06)
    pts[0].handle_right = (fx, fy, fz + 0.15)

    # Straight rise
    pts[1].co = (fx, fy, fz + 0.22)
    pts[1].handle_left = (fx, fy, fz + 0.17)
    pts[1].handle_right = (fx, fy, fz + 0.29)

    # Arc forward over sink basin
    pts[2].co = (fx, fy - 0.12, fz + 0.31)
    pts[2].handle_left = (fx, fy - 0.04, fz + 0.31)
    pts[2].handle_right = (fx, fy - 0.18, fz + 0.31)

    # Descend downward over drain area
    pts[3].co = (fx, fy - 0.21, fz + 0.17)
    pts[3].handle_left = (fx, fy - 0.21, fz + 0.22)
    pts[3].handle_right = (fx, fy - 0.21, fz + 0.12)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    # Aerator Nozzle
    nozzle = create_cylinder(
        "AeratorNozzle",
        0.014,
        0.013,
        0.020,
        location=(fx, fy - 0.21, fz + 0.158),
    )
    parts.append(nozzle)

    return parts


def main():
    clear_scene()

    basin = create_sink_basin()
    drain_parts = create_drain_assembly()
    faucet_parts = create_faucet()

    all_objs = [basin] + drain_parts + faucet_parts

    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = basin
    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()