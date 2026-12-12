import math
import bmesh
import bpy
from mathutils import Vector, Euler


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

    # Outer sink block: 0.76m wide, 0.50m deep, 0.20m high
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((0.76, 0.50, 0.20)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, 0, -0.10)), verts=bm.verts)

    # Inset top face to create rim deck
    top_face = max(bm.faces, key=lambda f: f.calc_center_median().z)
    inset_res = bmesh.ops.inset_individual(bm, faces=[top_face], thickness=0.04)
    inner_face = max(
        inset_res["faces"], key=lambda f: f.calc_center_median().z
    )

    # Adjust inner basin cavity bounds (wider back deck for faucet mount)
    for v in inner_face.verts:
        if v.co.y > 0:
            v.co.y = 0.14  # 11cm back deck
        else:
            v.co.y = -0.21  # 4cm front rim
        if v.co.x > 0:
            v.co.x = 0.34
        else:
            v.co.x = -0.34

    # Extrude inner face downwards to form basin cavity
    ext_res = bmesh.ops.extrude_face_region(bm, geom=[inner_face])
    ext_verts = [
        v for v in ext_res["geom"] if isinstance(v, bmesh.types.BMVert)
    ]

    # Move extruded floor down into cavity
    bmesh.ops.translate(bm, vec=Vector((0, 0, -0.175)), verts=ext_verts)

    # Slightly taper bottom walls inward
    center_y = -0.035
    for v in ext_verts:
        v.co.x *= 0.93
        v.co.y = center_y + (v.co.y - center_y) * 0.93

    bm.to_mesh(mesh)
    bm.free()

    # Shade smooth
    bpy.ops.object.select_all(action="DESELECT")
    basin_obj.select_set(True)
    bpy.context.view_layer.objects.active = basin_obj
    bpy.ops.object.shade_smooth()

    # Bevel modifier for rounded interior and exterior edges
    bev = basin_obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.028
    bev.segments = 5
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(40)

    bpy.ops.object.modifier_apply(modifier="Bevel")

    return basin_obj


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.035, -0.175
    parts = []

    # Flange Ring
    flange = create_cylinder(
        "DrainFlange", 0.046, 0.046, 0.004, location=(cx, cy, cz + 0.001)
    )
    parts.append(flange)

    # Recessed Basin Drain Cup
    cup = create_cylinder(
        "DrainCup", 0.038, 0.038, 0.016, location=(cx, cy, cz - 0.014)
    )
    parts.append(cup)

    # Strainer Grate Plate
    grate = create_cylinder(
        "DrainGrate", 0.036, 0.036, 0.003, location=(cx, cy, cz - 0.010)
    )
    parts.append(grate)

    # Strainer Center Pin & Stopper Knob
    stem = create_cylinder(
        "DrainPinStem", 0.004, 0.004, 0.022, location=(cx, cy, cz - 0.005)
    )
    parts.append(stem)

    knob = create_cylinder(
        "DrainPinKnob", 0.012, 0.009, 0.010, location=(cx, cy, cz + 0.014)
    )
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.18, 0.0
    parts = []

    # 1. Base Escutcheon Ring (tapered flange)
    base_ring = create_cylinder(
        "FaucetBaseRing", 0.034, 0.028, 0.014, location=(fx, fy, fz)
    )
    parts.append(base_ring)

    # 2. Main Faucet Hub Body
    hub = create_cylinder(
        "FaucetHub", 0.023, 0.023, 0.075, location=(fx, fy, fz + 0.010)
    )
    parts.append(hub)

    # Accent Collar Ring
    collar = create_cylinder(
        "FaucetCollar",
        0.025,
        0.025,
        0.008,
        location=(fx, fy, fz + 0.085),
    )
    parts.append(collar)

    # 3. Side Handle Assembly (Stem, Joint, Lever, Cap - fully interconnected)
    hx, hy, hz = fx + 0.015, fy, fz + 0.052

    # Horizontal stem embedded into hub
    stem = create_cylinder(
        "HandleStem",
        0.008,
        0.008,
        0.022,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(stem)

    # Joint block encasing the end of stem
    joint_loc = (hx + 0.020, hy, hz - 0.010)
    joint = create_cylinder(
        "HandleJoint", 0.012, 0.012, 0.020, location=joint_loc
    )
    parts.append(joint)

    # Lever extending directly from joint center
    lever_rot = (math.radians(-10), math.radians(50), 0)
    lever_loc = (hx + 0.020, hy, hz)

    lever = create_cylinder(
        "HandleLever",
        0.006,
        0.003,
        0.085,
        location=lever_loc,
        rotation=lever_rot,
    )
    parts.append(lever)

    # Lever cap calculated directly at the tip of the lever
    rot_m = Euler(lever_rot, "XYZ").to_matrix()
    lever_dir = rot_m @ Vector((0, 0, 1))
    tip_loc = Vector(lever_loc) + lever_dir * 0.080

    cap = create_cylinder(
        "HandleCap",
        0.005,
        0.002,
        0.012,
        location=tip_loc,
        rotation=lever_rot,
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
    pts[0].co = (fx, fy, fz + 0.090)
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
    sx, sy, sz = -0.19, 0.18, 0.0
    parts = []

    # Flange Base
    flange = create_cylinder(
        "SoapFlange", 0.019, 0.017, 0.008, location=(sx, sy, sz)
    )
    parts.append(flange)

    # Pump Head Hub
    head = create_cylinder(
        "SoapHead", 0.013, 0.013, 0.036, location=(sx, sy, sz + 0.006)
    )
    parts.append(head)

    # Dispenser Spout Pipe
    spout = create_cylinder(
        "SoapSpout",
        0.0045,
        0.0035,
        0.050,
        location=(sx, sy - 0.005, sz + 0.036),
        rotation=(math.radians(85), 0, 0),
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
