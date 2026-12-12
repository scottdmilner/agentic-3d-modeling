import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_material(name, color, metallic=0.0, roughness=0.3):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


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

    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj


def create_sink_basin(sink_mat):
    mesh = bpy.data.meshes.new("SinkBasinMesh")
    obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Outer dimensions (0.76m x 0.50m x 0.22m)
    x_out = 0.38
    y_front_out = -0.25
    y_back_out = 0.25
    z_top = 0.0
    z_bot = -0.22

    # Rim deck dimensions
    margin_side = 0.035
    margin_front = 0.035
    margin_back = 0.08  # Faucet deck

    x_in = x_out - margin_side
    y_front_in = y_front_out + margin_front
    y_back_in = y_back_out - margin_back

    # Inner floor dimensions
    taper = 0.015
    x_in_bot = x_in - taper
    y_front_in_bot = y_front_in + taper
    y_back_in_bot = y_back_in - taper
    z_in_bot = -0.195

    # Vertices
    v_ob0 = bm.verts.new((-x_out, y_front_out, z_bot))
    v_ob1 = bm.verts.new((x_out, y_front_out, z_bot))
    v_ob2 = bm.verts.new((x_out, y_back_out, z_bot))
    v_ob3 = bm.verts.new((-x_out, y_back_out, z_bot))

    v_ot0 = bm.verts.new((-x_out, y_front_out, z_top))
    v_ot1 = bm.verts.new((x_out, y_front_out, z_top))
    v_ot2 = bm.verts.new((x_out, y_back_out, z_top))
    v_ot3 = bm.verts.new((-x_out, y_back_out, z_top))

    v_it0 = bm.verts.new((-x_in, y_front_in, z_top))
    v_it1 = bm.verts.new((x_in, y_front_in, z_top))
    v_it2 = bm.verts.new((x_in, y_back_in, z_top))
    v_it3 = bm.verts.new((-x_in, y_back_in, z_top))

    v_ib0 = bm.verts.new((-x_in_bot, y_front_in_bot, z_in_bot))
    v_ib1 = bm.verts.new((x_in_bot, y_front_in_bot, z_in_bot))
    v_ib2 = bm.verts.new((x_in_bot, y_back_in_bot, z_in_bot))
    v_ib3 = bm.verts.new((-x_in_bot, y_back_in_bot, z_in_bot))

    # Outer faces
    bm.faces.new((v_ob0, v_ob3, v_ob2, v_ob1))
    bm.faces.new((v_ob0, v_ob1, v_ot1, v_ot0))
    bm.faces.new((v_ob1, v_ob2, v_ot2, v_ot1))
    bm.faces.new((v_ob2, v_ob3, v_ot3, v_ot2))
    bm.faces.new((v_ob3, v_ob0, v_ot0, v_ot3))

    # Rim deck
    bm.faces.new((v_ot0, v_ot1, v_it1, v_it0))
    bm.faces.new((v_ot1, v_ot2, v_it2, v_it1))
    bm.faces.new((v_ot2, v_ot3, v_it3, v_it2))
    bm.faces.new((v_ot3, v_ot0, v_it0, v_it3))

    # Inner cavity
    bm.faces.new((v_it0, v_it1, v_ib1, v_ib0))
    bm.faces.new((v_it1, v_it2, v_ib2, v_ib1))
    bm.faces.new((v_it2, v_it3, v_ib3, v_ib2))
    bm.faces.new((v_it3, v_it0, v_ib0, v_ib3))

    # Basin floor
    bm.faces.new((v_ib0, v_ib1, v_ib2, v_ib3))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.016
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(30)
    bev.harden_normals = True

    bpy.ops.object.modifier_apply(modifier="Bevel")

    obj.data.materials.append(sink_mat)
    return obj


def create_drain_assembly(chrome_mat):
    cx, cy, cz = 0.0, -0.02, -0.195
    parts = []

    flange = create_cylinder(
        "DrainFlange", 0.045, 0.045, 0.003, location=(cx, cy, cz + 0.001)
    )
    cup = create_cylinder(
        "DrainCup", 0.035, 0.035, 0.012, location=(cx, cy, cz - 0.010)
    )
    grate = create_cylinder(
        "DrainGrate", 0.033, 0.033, 0.002, location=(cx, cy, cz - 0.006)
    )
    knob = create_cylinder(
        "DrainKnob", 0.008, 0.006, 0.012, location=(cx, cy, cz + 0.008)
    )

    parts.extend([flange, cup, grate, knob])
    for p in parts:
        p.data.materials.append(chrome_mat)
    return parts


def create_faucet(chrome_mat):
    fx, fy, fz = 0.0, 0.21, 0.0
    parts = []

    base_ring = create_cylinder(
        "FaucetBase", 0.028, 0.030, 0.012, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    hub = create_cylinder(
        "FaucetHub", 0.018, 0.018, 0.065, location=(fx, fy, fz + 0.012)
    )
    parts.append(hub)

    collar = create_cylinder(
        "FaucetCollar", 0.020, 0.020, 0.008, location=(fx, fy, fz + 0.077)
    )
    parts.append(collar)

    # Side handle
    hx, hy, hz = fx + 0.018, fy, fz + 0.042
    socket = create_cylinder(
        "HandleSocket",
        0.010,
        0.008,
        0.016,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(socket)

    lever = create_cylinder(
        "HandleLever",
        0.005,
        0.003,
        0.075,
        location=(hx + 0.012, hy, hz + 0.025),
        rotation=(math.radians(-15), math.radians(50), 0),
    )
    parts.append(lever)

    # Curved Gooseneck Spout
    curve_data = bpy.data.curves.new("SpoutCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.010
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)
    pts = spline.bezier_points

    pts[0].co = (fx, fy, fz + 0.080)
    pts[0].handle_left = (fx, fy, fz + 0.050)
    pts[0].handle_right = (fx, fy, fz + 0.140)

    pts[1].co = (fx, fy, fz + 0.260)
    pts[1].handle_left = (fx, fy, fz + 0.210)
    pts[1].handle_right = (fx, fy, fz + 0.290)

    pts[2].co = (fx, fy - 0.12, fz + 0.270)
    pts[2].handle_left = (fx, fy - 0.04, fz + 0.290)
    pts[2].handle_right = (fx, fy - 0.18, fz + 0.230)

    pts[3].co = (fx, fy - 0.20, fz + 0.150)
    pts[3].handle_left = (fx, fy - 0.20, fz + 0.190)
    pts[3].handle_right = (fx, fy - 0.20, fz + 0.110)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")

    for poly in spout_obj.data.polygons:
        poly.use_smooth = True
    parts.append(spout_obj)

    nozzle = create_cylinder(
        "AeratorNozzle",
        0.012,
        0.011,
        0.018,
        location=(fx, fy - 0.20, fz + 0.138),
    )
    parts.append(nozzle)

    for p in parts:
        p.data.materials.append(chrome_mat)

    return parts


def main():
    clear_scene()

    sink_mat = create_material(
        "SinkStainless", (0.75, 0.77, 0.80, 1.0), metallic=0.7, roughness=0.25
    )
    chrome_mat = create_material(
        "FaucetChrome", (0.90, 0.92, 0.95, 1.0), metallic=0.95, roughness=0.1
    )

    basin = create_sink_basin(sink_mat)
    drain_parts = create_drain_assembly(chrome_mat)
    faucet_parts = create_faucet(chrome_mat)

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