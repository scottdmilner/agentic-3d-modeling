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


def create_cylinder_between(name, r1, r2, p1, p2, segments=16):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    height = vec.length
    if height < 1e-6:
        height = 1e-6

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=height,
    )
    bmesh.ops.translate(bm, vec=Vector((0, 0, height / 2.0)), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = p1
    rot_quat = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = rot_quat

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    return obj


def create_sink_basin():
    # Outer block: 0.80m wide (X), 0.52m deep (Y), 0.20m high (Z: -0.20 to 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.10))
    outer_obj = bpy.context.active_object
    outer_obj.name = "SinkBasin"
    outer_obj.scale = (0.80, 0.52, 0.20)
    bpy.ops.object.transform_apply(scale=True)

    # Inner cutter block: 0.68m wide (X), 0.38m deep (Y), 0.22m high (Z: -0.19 to 0.03)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.02, -0.08))
    cutter_obj = bpy.context.active_object
    cutter_obj.name = "BasinCutter"
    cutter_obj.scale = (0.68, 0.38, 0.22)
    bpy.ops.object.transform_apply(scale=True)

    # Bevel vertical and bottom edges of cutter for smooth interior basin corners
    bm = bmesh.new()
    bm.from_mesh(cutter_obj.data)

    edges_to_bevel = []
    for e in bm.edges:
        v1, v2 = e.verts
        # Vertical edges
        if abs(v1.co.x - v2.co.x) < 1e-4 and abs(v1.co.y - v2.co.y) < 1e-4:
            edges_to_bevel.append(e)
        # Bottom horizontal edges
        elif v1.co.z < -0.15 and v2.co.z < -0.15:
            edges_to_bevel.append(e)

    bmesh.ops.bevel(bm, geom=edges_to_bevel, offset=0.035, segments=4, profile=0.5)
    bm.to_mesh(cutter_obj.data)
    bm.free()

    # Subtract cutter from outer block to create deep open basin cavity
    mod = outer_obj.modifiers.new(name="Boolean", type="BOOLEAN")
    mod.operand_type = "OBJECT"
    mod.object = cutter_obj
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"

    bpy.context.view_layer.objects.active = outer_obj
    bpy.ops.object.modifier_apply(modifier="Boolean")

    bpy.data.objects.remove(cutter_obj, do_unlink=True)

    # Subtle bevel on outer rim edges and inner lip
    bev = outer_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.005
    bev.segments = 3
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(40)
    bpy.ops.object.modifier_apply(modifier="Bevel")

    bpy.ops.object.select_all(action="DESELECT")
    outer_obj.select_set(True)
    bpy.context.view_layer.objects.active = outer_obj
    bpy.ops.object.shade_smooth()

    return outer_obj


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.02, -0.19
    parts = []

    # Flange Ring at bottom of cavity
    flange = create_cylinder(
        "DrainFlange", 0.048, 0.048, 0.003, location=(cx, cy, cz)
    )
    parts.append(flange)

    # Recessed Drain Cup
    cup = create_cylinder(
        "DrainCup", 0.038, 0.038, 0.015, location=(cx, cy, cz - 0.012)
    )
    parts.append(cup)

    # Strainer Grate Disk
    grate = create_cylinder(
        "DrainGrate", 0.036, 0.036, 0.002, location=(cx, cy, cz + 0.001)
    )
    parts.append(grate)

    # Strainer Pin Stem
    stem = create_cylinder(
        "DrainPinStem", 0.004, 0.004, 0.020, location=(cx, cy, cz + 0.002)
    )
    parts.append(stem)

    # Stopper Knob Top
    knob = create_cylinder(
        "DrainPinKnob", 0.011, 0.008, 0.010, location=(cx, cy, cz + 0.020)
    )
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.18, 0.0
    parts = []

    # 1. Base Flange Ring
    base_ring = create_cylinder(
        "FaucetBaseRing", 0.034, 0.030, 0.012, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    # 2. Main Faucet Pillar Body (Hub)
    hub = create_cylinder(
        "FaucetHub", 0.022, 0.022, 0.085, location=(fx, fy, fz + 0.012)
    )
    parts.append(hub)

    # 3. Accent Collar Ring
    collar = create_cylinder(
        "FaucetCollar",
        0.024,
        0.024,
        0.010,
        location=(fx, fy, fz + 0.097),
    )
    parts.append(collar)

    # 4. Spout Retaining Gland Nut / Sleeve
    gland = create_cylinder(
        "FaucetGland",
        0.016,
        0.015,
        0.015,
        location=(fx, fy, fz + 0.107),
    )
    parts.append(gland)

    # 5. Side Handle Mount Socket & Lever
    hx, hy, hz = fx + 0.018, fy, fz + 0.055
    handle_socket = create_cylinder(
        "HandleSocket",
        0.012,
        0.012,
        0.022,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_socket)

    pivot_cap = create_cylinder(
        "HandlePivotCap",
        0.0135,
        0.0135,
        0.008,
        location=(hx + 0.020, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(pivot_cap)

    p_lever_start = Vector((hx + 0.024, hy, hz))
    p_lever_end = Vector((hx + 0.052, hy - 0.022, hz + 0.065))
    lever = create_cylinder_between(
        "HandleLever", 0.006, 0.0035, p_lever_start, p_lever_end
    )
    parts.append(lever)

    cap = create_cylinder(
        "HandleCap",
        0.006,
        0.003,
        0.012,
        location=p_lever_end,
        rotation=(math.radians(20), math.radians(-30), 0),
    )
    parts.append(cap)

    # 6. Curved Gooseneck Spout Tube (starts deep inside pillar hub)
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0125
    curve_data.bevel_resolution = 16
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    # Set handle types to FREE so custom control points are precisely maintained
    for p in pts:
        p.handle_left_type = "FREE"
        p.handle_right_type = "FREE"

    # Point 0: Starts deep inside base pillar (Z = 0.040) to guarantee seamless connection
    pts[0].co = (fx, fy, fz + 0.040)
    pts[0].handle_left = (fx, fy, fz + 0.010)
    pts[0].handle_right = (fx, fy, fz + 0.120)

    # Point 1: Rises straight through collar and gland sleeve
    pts[1].co = (fx, fy, fz + 0.220)
    pts[1].handle_left = (fx, fy, fz + 0.160)
    pts[1].handle_right = (fx, fy, fz + 0.280)

    # Point 2: Top high arch sweeping forward over basin
    pts[2].co = (fx, fy - 0.10, fz + 0.33)
    pts[2].handle_left = (fx, fy - 0.03, fz + 0.33)
    pts[2].handle_right = (fx, fy - 0.16, fz + 0.33)

    # Point 3: Downward exit tip
    pts[3].co = (fx, fy - 0.20, fz + 0.19)
    pts[3].handle_left = (fx, fy - 0.20, fz + 0.24)
    pts[3].handle_right = (fx, fy - 0.20, fz + 0.15)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    # 7. Aerator Nozzle directly at Spout Tip
    nozzle_pos = (fx, fy - 0.20, fz + 0.178)
    nozzle = create_cylinder(
        "AeratorNozzle", 0.014, 0.013, 0.022, location=nozzle_pos
    )
    parts.append(nozzle)

    filter_disk = create_cylinder(
        "AeratorFilter",
        0.012,
        0.012,
        0.003,
        location=(fx, fy - 0.20, fz + 0.168),
    )
    parts.append(filter_disk)

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.22, 0.18, 0.0
    parts = []

    # Seated Base Flange
    flange = create_cylinder(
        "SoapFlange", 0.020, 0.018, 0.008, location=(sx, sy, sz)
    )
    parts.append(flange)

    # Pump Pillar
    head = create_cylinder(
        "SoapHead", 0.013, 0.013, 0.035, location=(sx, sy, sz + 0.008)
    )
    parts.append(head)

    # Press Cap
    cap = create_cylinder(
        "SoapCap", 0.015, 0.015, 0.010, location=(sx, sy, sz + 0.043)
    )
    parts.append(cap)

    # Dispenser Spout Pipe cleanly attached to pump cap
    p_spout_start = Vector((sx, sy - 0.005, sz + 0.046))
    p_spout_end = Vector((sx, sy - 0.075, sz + 0.036))
    spout = create_cylinder_between(
        "SoapSpout", 0.004, 0.003, p_spout_start, p_spout_end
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

    # Position centered at origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()
