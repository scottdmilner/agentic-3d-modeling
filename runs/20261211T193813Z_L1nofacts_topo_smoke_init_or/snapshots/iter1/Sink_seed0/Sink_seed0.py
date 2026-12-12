import math
import bmesh
import bpy
from mathutils import Vector, Matrix, Euler


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_rounded_rect_ring(bm, x_min, x_max, y_min, y_max, r, z, num_verts=24):
    """Generates a list of 24 BMVerts forming a rounded rectangle loop at height z with quad alignment."""
    verts = []
    r_x = min(r, (x_max - x_min) / 2.0 - 0.001)
    r_y = min(r, (y_max - y_min) / 2.0 - 0.001)

    centers = [
        (x_max - r_x, y_max - r_y),
        (x_min + r_x, y_max - r_y),
        (x_min + r_x, y_min + r_y),
        (x_max - r_x, y_min + r_y),
    ]

    for q in range(4):
        cx, cy = centers[q]
        for i in range(6):
            t = i / 5.0
            angle = (q + t) * (math.pi / 2.0)
            x = cx + r_x * math.cos(angle)
            y = cy + r_y * math.sin(angle)
            v = bm.verts.new((x, y, z))
            verts.append(v)
    return verts


def bridge_rings(bm, ring1, ring2):
    """Bridges two rings of equal vertex count with 100% quad faces."""
    faces = []
    n = len(ring1)
    for i in range(n):
        i_next = (i + 1) % n
        f = bm.faces.new((ring1[i], ring1[i_next], ring2[i_next], ring2[i]))
        faces.append(f)
    return faces


def add_quad_cylinder(
    bm,
    radius1,
    radius2,
    height,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    segments=16,
):
    """Creates a cylinder with 100% quad topology using quad grid caps."""
    verts_before = set(bm.verts)

    bottom_verts = []
    for i in range(segments):
        angle = i * 2.0 * math.pi / segments
        x = radius1 * math.cos(angle)
        y = radius1 * math.sin(angle)
        bottom_verts.append(bm.verts.new((x, y, 0.0)))

    top_verts = []
    for i in range(segments):
        angle = i * 2.0 * math.pi / segments
        x = radius2 * math.cos(angle)
        y = radius2 * math.sin(angle)
        top_verts.append(bm.verts.new((x, y, height)))

    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new(
            (
                bottom_verts[i],
                bottom_verts[i_next],
                top_verts[i_next],
                top_verts[i],
            )
        )

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    bottom_edges = []
    top_edges = []
    for i in range(segments):
        i_next = (i + 1) % segments
        eb = bm.edges.get((bottom_verts[i], bottom_verts[i_next]))
        et = bm.edges.get((top_verts[i], top_verts[i_next]))
        if eb:
            bottom_edges.append(eb)
        if et:
            top_edges.append(et)

    if len(bottom_edges) == segments:
        try:
            bmesh.ops.grid_fill(bm, edges=bottom_edges)
        except Exception:
            pass

    if len(top_edges) == segments:
        try:
            bmesh.ops.grid_fill(bm, edges=top_edges)
        except Exception:
            pass

    new_verts = [v for v in bm.verts if v not in verts_before]

    mat_rot = Euler(rotation, "XYZ").to_matrix().to_4x4()
    mat_loc = Matrix.Translation(Vector(location))
    mat_trans = mat_loc @ mat_rot

    for v in new_verts:
        v.co = mat_trans @ v.co


def create_object_from_bm(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    return obj


def create_sink_basin():
    bm = bmesh.new()

    # Outer skirt bottom (outer wall bottom rim)
    r1 = make_rounded_rect_ring(
        bm,
        -0.38,
        0.38,
        -0.26,
        0.26,
        0.04,
        -0.21,
    )
    # Outer top rim deck outer edge
    r2 = make_rounded_rect_ring(
        bm,
        -0.38,
        0.38,
        -0.26,
        0.26,
        0.04,
        0.0,
    )
    # Top rim deck inner edge (opening of interior cavity)
    r3 = make_rounded_rect_ring(
        bm,
        -0.32,
        0.32,
        -0.20,
        0.13,
        0.04,
        0.0,
    )
    # Upper cavity wall bevel control loop
    r4 = make_rounded_rect_ring(
        bm,
        -0.315,
        0.315,
        -0.195,
        0.125,
        0.04,
        -0.015,
    )
    # Mid cavity wall loop
    r5 = make_rounded_rect_ring(
        bm,
        -0.29,
        0.29,
        -0.17,
        0.10,
        0.045,
        -0.10,
    )
    # Cavity floor outer edge loop
    r6 = make_rounded_rect_ring(
        bm,
        -0.27,
        0.27,
        -0.15,
        0.08,
        0.05,
        -0.185,
    )
    # Sloped floor inner ring towards drain
    r7 = make_rounded_rect_ring(
        bm,
        -0.14,
        0.14,
        -0.12,
        0.05,
        0.08,
        -0.192,
    )
    # Drain flange top edge loop (circular opening around drain)
    r8 = make_rounded_rect_ring(
        bm,
        -0.055,
        0.055,
        -0.09,
        0.02,
        0.055,
        -0.198,
    )
    # Drain cup upper wall loop
    r9 = make_rounded_rect_ring(
        bm,
        -0.045,
        0.045,
        -0.08,
        0.01,
        0.045,
        -0.205,
    )
    # Drain cup floor edge loop
    r10 = make_rounded_rect_ring(
        bm,
        -0.04,
        0.04,
        -0.075,
        0.005,
        0.04,
        -0.22,
    )

    # Bridge all adjacent loops with quad faces
    bridge_rings(bm, r1, r2)  # Outer side walls
    bridge_rings(bm, r2, r3)  # Top flat rim deck
    bridge_rings(bm, r3, r4)  # Basin upper edge bevel
    bridge_rings(bm, r4, r5)  # Cavity upper walls
    bridge_rings(bm, r5, r6)  # Cavity lower walls
    bridge_rings(bm, r6, r7)  # Basin floor outer slope
    bridge_rings(bm, r7, r8)  # Basin floor inner slope to drain
    bridge_rings(bm, r8, r9)  # Drain flange drop step
    bridge_rings(bm, r9, r10)  # Drain cup vertical wall

    # Underside shell wall: connect outer bottom edge to cavity floor underside
    bridge_rings(bm, r1, r6)

    # Grid fill the drain cup bottom for pure quad cap
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    cup_bottom_edges = []
    n10 = len(r10)
    for i in range(n10):
        e = bm.edges.get((r10[i], r10[(i + 1) % n10]))
        if e:
            cup_bottom_edges.append(e)

    if len(cup_bottom_edges) == n10:
        try:
            bmesh.ops.grid_fill(bm, edges=cup_bottom_edges)
        except Exception:
            pass

    basin_obj = create_object_from_bm("SinkBasin", bm)

    # Apply Subdivision Surface modifier for smooth interior edges
    subsurf = basin_obj.modifiers.new("Subsurf", "SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return basin_obj


def create_drain_assembly():
    parts = []
    cx, cy, cz = 0.0, -0.035, -0.198

    # Drain Flange Ring
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.048,
        0.048,
        0.004,
        location=(cx, cy, cz + 0.001),
        segments=24,
    )
    parts.append(create_object_from_bm("DrainFlange", bm))

    # Strainer Grate Disk
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.038,
        0.038,
        0.003,
        location=(cx, cy, cz - 0.008),
        segments=24,
    )
    parts.append(create_object_from_bm("DrainGrate", bm))

    # Strainer Pin Stem
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.004,
        0.004,
        0.022,
        location=(cx, cy, cz - 0.005),
        segments=16,
    )
    parts.append(create_object_from_bm("DrainPinStem", bm))

    # Strainer Stopper Knob
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.012,
        0.009,
        0.010,
        location=(cx, cy, cz + 0.014),
        segments=16,
    )
    parts.append(create_object_from_bm("DrainPinKnob", bm))

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.18, 0.0
    parts = []

    # 1. Base Escutcheon Ring
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.034,
        0.028,
        0.014,
        location=(fx, fy, fz),
        segments=24,
    )
    parts.append(create_object_from_bm("FaucetBaseRing", bm))

    # 2. Main Faucet Hub Body
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.023,
        0.023,
        0.075,
        location=(fx, fy, fz + 0.014),
        segments=24,
    )
    parts.append(create_object_from_bm("FaucetHub", bm))

    # Accent Collar Ring
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.025,
        0.025,
        0.008,
        location=(fx, fy, fz + 0.089),
        segments=24,
    )
    parts.append(create_object_from_bm("FaucetCollar", bm))

    # 3. Side Handle Mount Socket & Lever
    hx, hy, hz = fx + 0.021, fy, fz + 0.052

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.013,
        0.013,
        0.020,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
        segments=16,
    )
    parts.append(create_object_from_bm("HandleSocket", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.007,
        0.004,
        0.095,
        location=(hx + 0.018, hy, hz + 0.035),
        rotation=(math.radians(-12), math.radians(65), 0),
        segments=16,
    )
    parts.append(create_object_from_bm("HandleLever", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.007,
        0.003,
        0.012,
        location=(hx + 0.052, hy - 0.010, hz + 0.076),
        segments=16,
    )
    parts.append(create_object_from_bm("HandleCap", bm))

    # 4. Curved Gooseneck Spout Tube
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = False

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    pts[0].co = (fx, fy, fz + 0.097)
    pts[0].handle_left = (fx, fy, fz + 0.06)
    pts[0].handle_right = (fx, fy, fz + 0.16)

    pts[1].co = (fx, fy, fz + 0.23)
    pts[1].handle_left = (fx, fy, fz + 0.18)
    pts[1].handle_right = (fx, fy, fz + 0.30)

    pts[2].co = (fx, fy - 0.11, fz + 0.32)
    pts[2].handle_left = (fx, fy - 0.04, fz + 0.32)
    pts[2].handle_right = (fx, fy - 0.17, fz + 0.32)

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
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.015,
        0.014,
        0.022,
        location=nozzle_pos,
        segments=16,
    )
    parts.append(create_object_from_bm("AeratorNozzle", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.0125,
        0.0125,
        0.003,
        location=(fx, fy - 0.20, fz + 0.158),
        segments=16,
    )
    parts.append(create_object_from_bm("AeratorFilter", bm))

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.19, 0.18, 0.0
    parts = []

    # Flange Base
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.019,
        0.017,
        0.008,
        location=(sx, sy, sz),
        segments=16,
    )
    parts.append(create_object_from_bm("SoapFlange", bm))

    # Pump Head Hub
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.013,
        0.013,
        0.036,
        location=(sx, sy, sz + 0.008),
        segments=16,
    )
    parts.append(create_object_from_bm("SoapHead", bm))

    # Dispenser Spout Pipe
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.0045,
        0.0035,
        0.055,
        location=(sx, sy - 0.024, sz + 0.038),
        rotation=(math.radians(80), 0, 0),
        segments=16,
    )
    parts.append(create_object_from_bm("SoapSpout", bm))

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

    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)
    bpy.ops.object.shade_smooth()


main()
