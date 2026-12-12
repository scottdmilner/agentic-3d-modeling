import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def create_sink_basin(mat):
    mesh = bpy.data.meshes.new("SinkBasin")
    obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    z_bottom_out = -0.22
    z_top = 0.0

    x_outer = 0.40
    y_front_out = -0.26
    y_back_out = 0.26

    x_inner = 0.34
    y_front_in = -0.20
    y_back_in = 0.12

    z_bottom_in = -0.19
    x_in_bot = 0.31
    y_front_in_bot = -0.18
    y_back_in_bot = 0.10

    # Outer bottom
    v0 = bm.verts.new((-x_outer, y_front_out, z_bottom_out))
    v1 = bm.verts.new((x_outer, y_front_out, z_bottom_out))
    v2 = bm.verts.new((x_outer, y_back_out, z_bottom_out))
    v3 = bm.verts.new((-x_outer, y_back_out, z_bottom_out))

    # Outer top
    v4 = bm.verts.new((-x_outer, y_front_out, z_top))
    v5 = bm.verts.new((x_outer, y_front_out, z_top))
    v6 = bm.verts.new((x_outer, y_back_out, z_top))
    v7 = bm.verts.new((-x_outer, y_back_out, z_top))

    # Inner top rim opening
    v8 = bm.verts.new((-x_inner, y_front_in, z_top))
    v9 = bm.verts.new((x_inner, y_front_in, z_top))
    v10 = bm.verts.new((x_inner, y_back_in, z_top))
    v11 = bm.verts.new((-x_inner, y_back_in, z_top))

    # Inner bottom
    v12 = bm.verts.new((-x_in_bot, y_front_in_bot, z_bottom_in))
    v13 = bm.verts.new((x_in_bot, y_front_in_bot, z_bottom_in))
    v14 = bm.verts.new((x_in_bot, y_back_in_bot, z_bottom_in))
    v15 = bm.verts.new((-x_in_bot, y_back_in_bot, z_bottom_in))

    # Outer faces
    bm.faces.new([v0, v1, v2, v3])
    bm.faces.new([v0, v4, v5, v1])
    bm.faces.new([v1, v5, v6, v2])
    bm.faces.new([v2, v6, v7, v3])
    bm.faces.new([v3, v7, v4, v0])

    # Rim faces
    bm.faces.new([v4, v8, v9, v5])
    bm.faces.new([v5, v9, v10, v6])
    bm.faces.new([v6, v10, v11, v7])
    bm.faces.new([v7, v11, v8, v4])

    # Basin cavity faces
    bm.faces.new([v8, v12, v13, v9])
    bm.faces.new([v9, v13, v14, v10])
    bm.faces.new([v10, v14, v15, v11])
    bm.faces.new([v11, v15, v12, v8])
    bm.faces.new([v12, v15, v14, v13])

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)

    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.02
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Bevel")
    bpy.ops.object.shade_smooth()

    return obj


def create_cylinder(
    name,
    radius1,
    radius2,
    height,
    location,
    rotation=(0, 0, 0),
    segments=32,
    mat=None,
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
    if mat:
        obj.data.materials.append(mat)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    return obj


def create_faucet(chrome_mat):
    fx, fy, fz = 0.0, 0.19, 0.0
    parts = []

    base = create_cylinder(
        "FaucetBase", 0.028, 0.024, 0.012, (fx, fy, fz), mat=chrome_mat
    )
    parts.append(base)

    hub = create_cylinder(
        "FaucetHub", 0.022, 0.020, 0.07, (fx, fy, fz + 0.012), mat=chrome_mat
    )
    parts.append(hub)

    hx, hy, hz = fx + 0.018, fy, fz + 0.045
    h_socket = create_cylinder(
        "HandleSocket",
        0.010,
        0.010,
        0.018,
        (hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
        mat=chrome_mat,
    )
    parts.append(h_socket)

    h_lever = create_cylinder(
        "HandleLever",
        0.006,
        0.004,
        0.08,
        (hx + 0.015, hy, hz + 0.03),
        rotation=(0, math.radians(50), 0),
        mat=chrome_mat,
    )
    parts.append(h_lever)

    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.011
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points
    pts[0].co = (fx, fy, fz + 0.082)
    pts[0].handle_left = (fx, fy, fz + 0.05)
    pts[0].handle_right = (fx, fy, fz + 0.15)

    pts[1].co = (fx, fy, fz + 0.24)
    pts[1].handle_left = (fx, fy, fz + 0.19)
    pts[1].handle_right = (fx, fy, fz + 0.31)

    pts[2].co = (fx, fy - 0.12, fz + 0.31)
    pts[2].handle_left = (fx, fy - 0.05, fz + 0.31)
    pts[2].handle_right = (fx, fy - 0.18, fz + 0.31)

    pts[3].co = (fx, fy - 0.21, fz + 0.17)
    pts[3].handle_left = (fx, fy - 0.21, fz + 0.22)
    pts[3].handle_right = (fx, fy - 0.21, fz + 0.12)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    spout_obj.data.materials.append(chrome_mat)
    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    nozzle = create_cylinder(
        "Aerator", 0.013, 0.012, 0.02, (fx, fy - 0.21, fz + 0.155), mat=chrome_mat
    )
    parts.append(nozzle)

    return parts


def create_drain(chrome_mat, dark_mat):
    cx, cy, cz = 0.0, -0.04, -0.19
    parts = []

    flange = create_cylinder(
        "DrainFlange", 0.045, 0.045, 0.003, (cx, cy, cz), mat=chrome_mat
    )
    parts.append(flange)

    strainer = create_cylinder(
        "DrainStrainer", 0.038, 0.038, 0.008, (cx, cy, cz - 0.006), mat=dark_mat
    )
    parts.append(strainer)

    knob = create_cylinder(
        "DrainKnob", 0.01, 0.008, 0.015, (cx, cy, cz + 0.008), mat=chrome_mat
    )
    parts.append(knob)

    return parts


def main():
    clear_scene()

    steel_mat = create_material(
        "Steel", (0.75, 0.76, 0.78, 1.0), metallic=0.85, roughness=0.25
    )
    chrome_mat = create_material(
        "Chrome", (0.95, 0.95, 0.96, 1.0), metallic=0.95, roughness=0.1
    )
    dark_mat = create_material(
        "DarkRubber", (0.1, 0.1, 0.12, 1.0), metallic=0.5, roughness=0.4
    )

    basin = create_sink_basin(steel_mat)
    faucet_parts = create_faucet(chrome_mat)
    drain_parts = create_drain(chrome_mat, dark_mat)

    all_objs = [basin] + faucet_parts + drain_parts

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