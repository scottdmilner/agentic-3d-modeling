import math
import bmesh
import bpy
import mathutils


def clear_scene():
    """Clear default scene objects and reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.curves:
        bpy.data.curves.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

    bpy.context.scene.cursor.location = (0, 0, 0)


def generate_rounded_rect_loop(x_size, y_size, radius, z, num_verts=48, center_offset=(0, 0)):
    """Generate a 3D loop of vertices forming a rounded rectangle."""
    cx, cy = center_offset
    hx = max(0.001, x_size / 2.0 - radius)
    hy = max(0.001, y_size / 2.0 - radius)
    radius = max(0.001, radius)

    corners = [
        (cx + hx, cy + hy, 0.0),            # Top-Right
        (cx - hx, cy + hy, math.pi / 2),     # Top-Left
        (cx - hx, cy - hy, math.pi),         # Bottom-Left
        (cx + hx, cy - hy, 3 * math.pi / 2)  # Bottom-Right
    ]

    verts_per_corner = num_verts // 4
    pts = []
    for corner_x, corner_y, start_angle in corners:
        for i in range(verts_per_corner):
            angle = start_angle + (i / verts_per_corner) * (math.pi / 2)
            px = corner_x + math.cos(angle) * radius
            py = corner_y + math.sin(angle) * radius
            pts.append(mathutils.Vector((px, py, z)))
    return pts


def generate_circle_loop(radius, z, num_verts=48, center_offset=(0, 0)):
    """Generate a 3D loop of vertices forming a circle."""
    cx, cy = center_offset
    pts = []
    for i in range(num_verts):
        angle = (i / num_verts) * 2 * math.pi
        px = cx + math.cos(angle) * radius
        py = cy + math.sin(angle) * radius
        pts.append(mathutils.Vector((px, py, z)))
    return pts


def create_sink_basin():
    """Construct the main rectangular kitchen sink basin geometry with rounded interior edges."""
    bm = bmesh.new()
    num_verts = 48

    # Profile rings defining the solid outer rim and interior basin cavity down to the drain
    ring_specs = [
        ("rect", 0.74, 0.42, 0.04, 0.00, -0.04),     # 0: Outer bottom base
        ("rect", 0.79, 0.51, 0.03, 0.16, 0.00),      # 1: Outer side wall lower
        ("rect", 0.80, 0.52, 0.03, 0.18, 0.00),      # 2: Outer rim overhang bottom
        ("rect", 0.80, 0.52, 0.03, 0.20, 0.00),      # 3: Outer rim top edge
        ("rect", 0.68, 0.36, 0.06, 0.20, -0.04),     # 4: Flat deck rim inner border
        ("rect", 0.67, 0.35, 0.055, 0.17, -0.04),    # 5: Upper basin interior wall
        ("rect", 0.66, 0.34, 0.05, 0.04, -0.04),     # 6: Lower basin interior wall
        ("rect", 0.58, 0.26, 0.03, 0.015, -0.04),    # 7: Basin floor outer edge
        ("circle", 0.065, 0.012, -0.04),             # 8: Drain outer bevel rim
        ("circle", 0.055, 0.004, -0.04),             # 9: Drain recessed step
        ("circle", 0.045, 0.004, -0.04),             # 10: Drain inner wall top
        ("circle", 0.045, -0.03, -0.04),             # 11: Drain pipe bottom exit
    ]

    loops = []
    for spec in ring_specs:
        stype = spec[0]
        if stype == "rect":
            _, x_size, y_size, radius, z, cy = spec
            loop = generate_rounded_rect_loop(x_size, y_size, radius, z, num_verts, center_offset=(0.0, cy))
        else:
            _, radius, z, cy = spec
            loop = generate_circle_loop(radius, z, num_verts, center_offset=(0.0, cy))
        loops.append(loop)

    bm_verts = []
    for loop in loops:
        bm_loop = [bm.verts.new(pt) for pt in loop]
        bm_verts.append(bm_loop)

    # Bridge consecutive rings to form a closed, watertight shell
    for i in range(len(bm_verts)):
        rA = bm_verts[i]
        rB = bm_verts[(i + 1) % len(bm_verts)]
        for j in range(num_verts):
            j_next = (j + 1) % num_verts
            bm.faces.new([rA[j], rA[j_next], rB[j_next], rB[j]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("SinkBasinMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SinkBasin", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_drain_strainer(center=(0.0, -0.04, 0.004)):
    """Construct the drain strainer basket with radial openings and central stopper knob."""
    bm = bmesh.new()
    cx, cy, cz = center

    r_outer = 0.044
    r_inner = 0.008
    num_radial = 32

    outer_verts = [bm.verts.new((cx + math.cos(i * 2 * math.pi / num_radial) * r_outer,
                                  cy + math.sin(i * 2 * math.pi / num_radial) * r_outer,
                                  cz)) for i in range(num_radial)]
    inner_verts = [bm.verts.new((cx + math.cos(i * 2 * math.pi / num_radial) * r_inner,
                                  cy + math.sin(i * 2 * math.pi / num_radial) * r_inner,
                                  cz)) for i in range(num_radial)]

    # Perforated strainer plate faces
    for i in range(num_radial):
        i_next = (i + 1) % num_radial
        if (i % 4) != 0:  # Create 8 radial slots around plate
            bm.faces.new([inner_verts[i], inner_verts[i_next], outer_verts[i_next], outer_verts[i]])

    # Center stopper knob
    knob_r = 0.007
    knob_h = 0.016
    knob_top_verts = [bm.verts.new((cx + math.cos(i * 2 * math.pi / 16) * knob_r,
                                    cy + math.sin(i * 2 * math.pi / 16) * knob_r,
                                    cz + knob_h)) for i in range(16)]
    knob_bot_verts = [bm.verts.new((cx + math.cos(i * 2 * math.pi / 16) * knob_r,
                                    cy + math.sin(i * 2 * math.pi / 16) * knob_r,
                                    cz)) for i in range(16)]

    for i in range(16):
        i_next = (i + 1) % 16
        bm.faces.new([knob_bot_verts[i], knob_bot_verts[i_next], knob_top_verts[i_next], knob_top_verts[i]])

    bm.faces.new(knob_top_verts[::-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("StrainerMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("DrainStrainer", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_faucet_body(base_pos=(0.0, 0.15, 0.20)):
    """Construct the main faucet mounting base and vertical stem."""
    bm = bmesh.new()
    bx, by, bz = base_pos

    profile = [
        (0.034, 0.000),
        (0.034, 0.006),
        (0.030, 0.016),
        (0.026, 0.022),
        (0.024, 0.022),
        (0.024, 0.080),
        (0.026, 0.085),
        (0.000, 0.085),
    ]

    num_seg = 32
    rings = []
    for r, dz in profile:
        if r == 0.0:
            v = bm.verts.new((bx, by, bz + dz))
            rings.append([v])
        else:
            ring = []
            for i in range(num_seg):
                angle = i * 2 * math.pi / num_seg
                vx = bx + math.cos(angle) * r
                vy = by + math.sin(angle) * r
                vz = bz + dz
                ring.append(bm.verts.new((vx, vy, vz)))
            rings.append(ring)

    for k in range(len(rings) - 1):
        rA = rings[k]
        rB = rings[k + 1]
        if len(rA) == num_seg and len(rB) == num_seg:
            for j in range(num_seg):
                jn = (j + 1) % num_seg
                bm.faces.new([rA[j], rA[jn], rB[jn], rB[j]])
        elif len(rB) == 1:
            center_v = rB[0]
            for j in range(num_seg):
                jn = (j + 1) % num_seg
                bm.faces.new([rA[j], rA[jn], center_v])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("FaucetBodyMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FaucetBody", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_faucet_handle(mount_pos=(0.024, 0.15, 0.245)):
    """Construct the single lever handle mounted at the base of the faucet."""
    bm = bmesh.new()
    mx, my, mz = mount_pos

    # Side mounting pin
    pin_r = 0.008
    pin_len = 0.015
    num_seg = 16

    pin_base = []
    pin_tip = []
    for i in range(num_seg):
        angle = i * 2 * math.pi / num_seg
        dy = math.cos(angle) * pin_r
        dz = math.sin(angle) * pin_r
        pin_base.append(bm.verts.new((mx, my + dy, mz + dz)))
        pin_tip.append(bm.verts.new((mx + pin_len, my + dy, mz + dz)))

    for i in range(num_seg):
        in_ = (i + 1) % num_seg
        bm.faces.new([pin_base[i], pin_base[in_], pin_tip[in_], pin_tip[i]])

    # Pivot dome hub
    hub_center = mathutils.Vector((mx + pin_len + 0.005, my, mz))
    bmesh.ops.create_uvsphere(
        bm, u_segments=16, v_segments=16, radius=0.012, matrix=mathutils.Matrix.Translation(hub_center)
    )

    # Sleek lever handle stick
    dir_vec = mathutils.Vector((0.15, -0.35, 0.9)).normalized()
    lever_len = 0.095
    lever_start = hub_center + dir_vec * 0.008

    up_vec = mathutils.Vector((0.0, 0.0, 1.0))
    right_vec = dir_vec.cross(up_vec).normalized()
    actual_up = right_vec.cross(dir_vec).normalized()

    w_start, h_start = 0.007, 0.004
    w_tip, h_tip = 0.005, 0.0025

    offsets = [(+1, +1), (-1, +1), (-1, -1), (+1, -1)]

    base_verts = []
    for ox, oy in offsets:
        pos = lever_start + right_vec * (ox * w_start) + actual_up * (oy * h_start)
        base_verts.append(bm.verts.new(pos))

    lever_end = lever_start + dir_vec * lever_len
    tip_verts = []
    for ox, oy in offsets:
        pos = lever_end + right_vec * (ox * w_tip) + actual_up * (oy * h_tip)
        tip_verts.append(bm.verts.new(pos))

    for i in range(4):
        in_ = (i + 1) % 4
        bm.faces.new([base_verts[i], base_verts[in_], tip_verts[in_], tip_verts[i]])

    bm.faces.new(tip_verts[::-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("FaucetHandleMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FaucetHandle", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_gooseneck_spout():
    """Construct the curved gooseneck spout tube and nozzle tip."""
    curve_data = bpy.data.curves.new(name="GooseneckCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 6
    curve_data.resolution_u = 16

    spline = curve_data.splines.new('BEZIER')

    points = [
        ((0.0, 0.15, 0.275), (0.0, 0.15, 0.25), (0.0, 0.15, 0.40)),   # Vertical stem
        ((0.0, 0.06, 0.50),  (0.0, 0.15, 0.50), (0.0, -0.04, 0.50)),  # Top arch
        ((0.0, -0.06, 0.38), (0.0, -0.06, 0.44), (0.0, -0.06, 0.36))   # Downward nozzle tip
    ]

    spline.bezier_points.add(len(points) - 1)
    for i, (co, hl, hr) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = co
        bp.handle_left = hl
        bp.handle_right = hr
        bp.handle_left_type = 'ALIGNED'
        bp.handle_right_type = 'ALIGNED'

    curve_obj = bpy.data.objects.new("GooseneckCurveObj", curve_data)
    bpy.context.collection.objects.link(curve_obj)

    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg))
    spout_obj = bpy.data.objects.new("GooseneckSpout", mesh)
    bpy.context.collection.objects.link(spout_obj)

    bpy.data.objects.remove(curve_obj, do_unlink=True)

    # Aerator nozzle tip ring
    bm = bmesh.new()
    bm.from_mesh(spout_obj.data)

    tip_center = mathutils.Vector((0.0, -0.06, 0.375))
    nozzle_r = 0.0155
    nozzle_h = 0.022
    num_seg = 24

    top_verts = []
    bot_verts = []
    for i in range(num_seg):
        angle = i * 2 * math.pi / num_seg
        vx = tip_center.x + math.cos(angle) * nozzle_r
        vy = tip_center.y + math.sin(angle) * nozzle_r
        top_verts.append(bm.verts.new((vx, vy, tip_center.z)))
        bot_verts.append(bm.verts.new((vx, vy, tip_center.z - nozzle_h)))

    for i in range(num_seg):
        in_ = (i + 1) % num_seg
        bm.faces.new([top_verts[i], top_verts[in_], bot_verts[in_], bot_verts[i]])

    bm.faces.new(bot_verts[::-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(spout_obj.data)
    bm.free()

    return spout_obj


def create_soap_dispenser(pos=(-0.22, 0.15, 0.20)):
    """Construct an additional soap dispenser pump accessory on the left deck rim."""
    bm = bmesh.new()
    px, py, pz = pos

    profile = [
        (0.022, 0.000),
        (0.022, 0.004),
        (0.016, 0.012),
        (0.014, 0.012),
        (0.014, 0.040),
        (0.016, 0.045),
        (0.000, 0.045),
    ]

    num_seg = 24
    rings = []
    for r, dz in profile:
        if r == 0.0:
            v = bm.verts.new((px, py, pz + dz))
            rings.append([v])
        else:
            ring = []
            for i in range(num_seg):
                angle = i * 2 * math.pi / num_seg
                vx = px + math.cos(angle) * r
                vy = py + math.sin(angle) * r
                vz = pz + dz
                ring.append(bm.verts.new((vx, vy, vz)))
            rings.append(ring)

    for k in range(len(rings) - 1):
        rA = rings[k]
        rB = rings[k + 1]
        if len(rA) == num_seg and len(rB) == num_seg:
            for j in range(num_seg):
                jn = (j + 1) % num_seg
                bm.faces.new([rA[j], rA[jn], rB[jn], rB[j]])
        elif len(rB) == 1:
            center_v = rB[0]
            for j in range(num_seg):
                jn = (j + 1) % num_seg
                bm.faces.new([rA[j], rA[jn], center_v])

    # Dispenser spout spout
    spout_start = mathutils.Vector((px, py, pz + 0.036))
    spout_dir = mathutils.Vector((0.08, -0.08, -0.01)).normalized()
    spout_len = 0.075

    s_r = 0.0045
    s_base = []
    s_tip = []

    up_vec = mathutils.Vector((0, 0, 1))
    r_vec = spout_dir.cross(up_vec).normalized()
    u_vec = r_vec.cross(spout_dir).normalized()

    for i in range(12):
        angle = i * 2 * math.pi / 12
        offset = r_vec * (math.cos(angle) * s_r) + u_vec * (math.sin(angle) * s_r)
        s_base.append(bm.verts.new(spout_start + offset))
        s_tip.append(bm.verts.new(spout_start + spout_dir * spout_len + offset))

    for i in range(12):
        in_ = (i + 1) % 12
        bm.faces.new([s_base[i], s_base[in_], s_tip[in_], s_tip[i]])

    bm.faces.new(s_tip[::-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("SoapDispenserMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SoapDispenser", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_kitchen_sink():
    """Build and assemble all components into a single kitchen sink model."""
    clear_scene()

    sink = create_sink_basin()
    strainer = create_drain_strainer()
    faucet_body = create_faucet_body()
    faucet_handle = create_faucet_handle()
    gooseneck = create_gooseneck_spout()
    dispenser = create_soap_dispenser()

    objs = [sink, strainer, faucet_body, faucet_handle, gooseneck, dispenser]

    for obj in objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = sink
    bpy.ops.object.join()

    final_sink = bpy.context.view_layer.objects.active
    final_sink.name = "Kitchen_Sink"

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Recalculate normals on the finalized mesh
    bm = bmesh.new()
    bm.from_mesh(final_sink.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(final_sink.data)
    bm.free()

    final_sink.location = (0, 0, 0)


build_kitchen_sink()
