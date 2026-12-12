import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_smooth(obj):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True


def create_cylinder(
    name, radius, height, location, rotation=(0, 0, 0), vertices=32, cap_ends=True
):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=vertices,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    bmesh.ops.translate(bm, vec=Vector((0, 0, height / 2.0)), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    obj.rotation_euler = rotation
    set_smooth(obj)
    return obj


def create_sink_basin():
    mesh = bpy.data.meshes.new("SinkBasin")
    basin_obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(basin_obj)

    bm = bmesh.new()

    # Outer block dimensions: 78cm wide, 52cm deep, 20cm height
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((0.78, 0.52, 0.20)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, 0, -0.085)), verts=bm.verts)

    # 1. Bevel outer vertical corners
    outer_vert_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.15
        and abs(e.verts[0].co.x) > 0.35
        and abs(e.verts[0].co.y) > 0.20
    ]
    if outer_vert_edges:
        bmesh.ops.bevel(
            bm, geom=outer_vert_edges, offset=0.025, segments=4, affect="EDGES"
        )

    # 2. Inset top face for flat rim deck
    top_face = max(bm.faces, key=lambda f: f.normal.z)
    inset_res = bmesh.ops.inset_individual(bm, faces=[top_face], thickness=0.04)
    inner_face = inset_res["faces"][0]

    # Adjust inner cavity profile: wider back deck (8cm) for faucet mounting
    for v in inner_face.verts:
        if v.co.y > 0:
            v.co.y = 0.14
        else:
            v.co.y = -0.22
        if v.co.x > 0:
            v.co.x = 0.34
        else:
            v.co.x = -0.34

    # 3. Extrude cavity downward
    ext_res = bmesh.ops.extrude_face_region(bm, faces=[inner_face])
    ext_faces = [
        f for f in ext_res["geom"] if isinstance(f, bmesh.types.BMFace)
    ]
    bottom_face = min(ext_faces, key=lambda f: f.calc_center_median().z)

    # Move bottom face to cavity depth
    dz = -0.185 - bottom_face.calc_center_median().z
    bmesh.ops.translate(bm, vec=Vector((0, 0, dz)), verts=bottom_face.verts)

    # Slight draft angle for basin walls
    b_center = Vector((0, -0.04, -0.185))
    for v in bottom_face.verts:
        v.co.x = b_center.x + (v.co.x - b_center.x) * 0.94
        v.co.y = b_center.y + (v.co.y - b_center.y) * 0.94

    # 4. Bevel interior vertical corners for smooth rounded edges
    int_vert_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.12
        and abs(e.verts[0].co.x) < 0.36
        and e.verts[0].co.y < 0.16
        and e.verts[0].co.y > -0.24
    ]
    if int_vert_edges:
        bmesh.ops.bevel(
            bm, geom=int_vert_edges, offset=0.045, segments=6, affect="EDGES"
        )

    # 5. Bevel interior bottom edges
    bottom_face = min(bm.faces, key=lambda f: f.calc_center_median().z)
    int_bottom_edges = list(bottom_face.edges)
    if int_bottom_edges:
        bmesh.ops.bevel(
            bm,
            geom=int_bottom_edges,
            offset=0.035,
            segments=6,
            affect="EDGES",
        )

    # 6. Smooth top rim outer edge bevel
    top_outer_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.z - 0.015) < 0.005
        and abs(e.verts[1].co.z - 0.015) < 0.005
        and (abs(e.verts[0].co.x) > 0.35 or abs(e.verts[0].co.y) > 0.22)
    ]
    if top_outer_edges:
        bmesh.ops.bevel(
            bm, geom=top_outer_edges, offset=0.003, segments=3, affect="EDGES"
        )

    bm.to_mesh(mesh)
    bm.free()

    set_smooth(basin_obj)
    return basin_obj


def create_drain_assembly():
    cx, cy, cz = 0.0, -0.04, -0.185
    parts = []

    # Flange Ring
    flange = create_cylinder(
        "DrainFlange", radius=0.048, height=0.004, location=(cx, cy, cz + 0.002)
    )
    bm = bmesh.new()
    bm.from_mesh(flange.data)
    top_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.z - 0.004) < 0.001
        and abs(e.verts[1].co.z - 0.004) < 0.001
    ]
    if top_edges:
        bmesh.ops.bevel(bm, geom=top_edges, offset=0.002, segments=3)
    bm.to_mesh(flange.data)
    bm.free()
    set_smooth(flange)
    parts.append(flange)

    # Recessed Basin Cup
    cup = create_cylinder(
        "DrainCup", radius=0.040, height=0.022, location=(cx, cy, cz - 0.011)
    )
    parts.append(cup)

    # Strainer Plate
    grate = create_cylinder(
        "DrainGrate", radius=0.038, height=0.003, location=(cx, cy, cz - 0.010)
    )
    parts.append(grate)

    # Center Pull Pin / Stopper Knob
    stem = create_cylinder(
        "DrainPinStem", radius=0.005, height=0.025, location=(cx, cy, cz - 0.008)
    )
    parts.append(stem)

    knob = create_cylinder(
        "DrainPinKnob", radius=0.012, height=0.008, location=(cx, cy, cz + 0.014)
    )
    bm_k = bmesh.new()
    bm_k.from_mesh(knob.data)
    top_edges_k = [
        e
        for e in bm_k.edges
        if abs(e.verts[0].co.z - 0.008) < 0.001
        and abs(e.verts[1].co.z - 0.008) < 0.001
    ]
    if top_edges_k:
        bmesh.ops.bevel(bm_k, geom=top_edges_k, offset=0.003, segments=4)
    bm_k.to_mesh(knob.data)
    bm_k.free()
    set_smooth(knob)
    parts.append(knob)

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.19, 0.015
    parts = []

    # 1. Base Escutcheon Ring
    base_ring = create_cylinder(
        "FaucetBaseRing", radius=0.032, height=0.012, location=(fx, fy, fz)
    )
    bm = bmesh.new()
    bm.from_mesh(base_ring.data)
    top_e = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.z - 0.012) < 0.001
        and abs(e.verts[1].co.z - 0.012) < 0.001
    ]
    if top_e:
        bmesh.ops.bevel(bm, geom=top_e, offset=0.003, segments=3)
    bm.to_mesh(base_ring.data)
    bm.free()
    set_smooth(base_ring)
    parts.append(base_ring)

    # 2. Main Lower Hub Body
    hub_h = 0.065
    hub = create_cylinder(
        "FaucetHub", radius=0.024, height=hub_h, location=(fx, fy, fz + 0.012)
    )
    parts.append(hub)

    # Decorative Collar Ring
    collar = create_cylinder(
        "FaucetCollar",
        radius=0.026,
        height=0.008,
        location=(fx, fy, fz + 0.012 + hub_h),
    )
    bm_c = bmesh.new()
    bm_c.from_mesh(collar.data)
    bmesh.ops.bevel(bm_c, geom=list(bm_c.edges), offset=0.002, segments=3)
    bm_c.to_mesh(collar.data)
    bm_c.free()
    set_smooth(collar)
    parts.append(collar)

    # 3. Handle Assembly (mounted on side of base)
    hx, hy, hz = fx + 0.022, fy, fz + 0.012 + 0.035
    handle_socket = create_cylinder(
        "HandleSocket",
        radius=0.013,
        height=0.018,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
    )
    parts.append(handle_socket)

    # Sleek Tapered Handle Lever Arm
    lever_mesh = bpy.data.meshes.new("HandleLever")
    lever_obj = bpy.data.objects.new("HandleLever", lever_mesh)
    bpy.context.collection.objects.link(lever_obj)

    bm_l = bmesh.new()
    bmesh.ops.create_cone(
        bm_l,
        cap_ends=True,
        segments=24,
        radius1=0.0075,
        radius2=0.004,
        depth=0.095,
    )
    bmesh.ops.translate(bm_l, vec=Vector((0, 0, 0.0475)), verts=bm_l.verts)
    top_e_l = [
        e
        for e in bm_l.edges
        if abs(e.verts[0].co.z - 0.095) < 0.001
        and abs(e.verts[1].co.z - 0.095) < 0.001
    ]
    if top_e_l:
        bmesh.ops.bevel(bm_l, geom=top_e_l, offset=0.003, segments=3)
    bm_l.to_mesh(lever_mesh)
    bm_l.free()

    lever_obj.location = (hx + 0.015, hy, hz)
    lever_obj.rotation_euler = (
        math.radians(-15),
        math.radians(70),
        math.radians(0),
    )
    set_smooth(lever_obj)
    parts.append(lever_obj)

    # 4. Curved Gooseneck Spout Tube
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0135
    curve_data.bevel_resolution = 12
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    base_z = fz + 0.012 + hub_h + 0.008
    pts = spline.bezier_points

    # Point 0: Base riser
    pts[0].co = (fx, fy, base_z)
    pts[0].handle_left = (fx, fy, base_z - 0.03)
    pts[0].handle_right = (fx, fy, base_z + 0.08)

    # Point 1: Vertical ascent
    pts[1].co = (fx, fy, base_z + 0.16)
    pts[1].handle_left = (fx, fy, base_z + 0.10)
    pts[1].handle_right = (fx, fy, base_z + 0.23)

    # Point 2: Top sweeping arch over basin
    pts[2].co = (fx, fy - 0.09, base_z + 0.25)
    pts[2].handle_left = (fx, fy - 0.02, base_z + 0.25)
    pts[2].handle_right = (fx, fy - 0.14, base_z + 0.25)

    # Point 3: Downward exit tip
    pts[3].co = (fx, fy - 0.17, base_z + 0.13)
    pts[3].handle_left = (fx, fy - 0.17, base_z + 0.18)
    pts[3].handle_right = (fx, fy - 0.17, base_z + 0.09)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.context.view_layer.objects.active = spout_obj
    spout_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    set_smooth(spout_obj)
    parts.append(spout_obj)

    # 5. Aerator Nozzle at Spout Tip
    nozzle_pos = (fx, fy - 0.17, base_z + 0.125)
    nozzle = create_cylinder(
        "AeratorNozzle", radius=0.0155, height=0.022, location=nozzle_pos
    )
    bm_n = bmesh.new()
    bm_n.from_mesh(nozzle.data)
    bmesh.ops.bevel(bm_n, geom=list(bm_n.edges), offset=0.0015, segments=3)
    bm_n.to_mesh(nozzle.data)
    bm_n.free()
    set_smooth(nozzle)
    parts.append(nozzle)

    # Aerator filter disk
    filter_ring = create_cylinder(
        "AeratorFilter",
        radius=0.0135,
        height=0.003,
        location=(fx, fy - 0.17, base_z + 0.114),
    )
    parts.append(filter_ring)

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.18, 0.19, 0.015
    parts = []

    flange = create_cylinder(
        "SoapFlange", radius=0.020, height=0.008, location=(sx, sy, sz)
    )
    parts.append(flange)

    head = create_cylinder(
        "SoapHead", radius=0.013, height=0.038, location=(sx, sy, sz + 0.008)
    )
    parts.append(head)

    spout = create_cylinder(
        "SoapSpout",
        radius=0.004,
        height=0.055,
        location=(sx, sy - 0.025, sz + 0.038),
        rotation=(math.radians(82), 0, 0),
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

    # Join into a single cohesive mesh assembly
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = basin
    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    # Position cleanly centered at origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)


main()
