import bpy
import bmesh
import math
from mathutils import Vector, Euler


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if hasattr(bpy.context.scene, "cursor"):
        bpy.context.scene.cursor.location = (0, 0, 0)


def create_materials():
    mat_ceramic = bpy.data.materials.new(name="PorcelainWhite")
    mat_ceramic.use_nodes = True
    nodes = mat_ceramic.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.95, 0.96, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.06

    mat_chrome = bpy.data.materials.new(name="ChromeMetallic")
    mat_chrome.use_nodes = True
    nodes = mat_chrome.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.90, 0.90, 0.92, 1.0)
        bsdf.inputs['Metallic'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = 0.12

    return mat_ceramic, mat_chrome


def build_toilet_body(mat_ceramic):
    bm = bmesh.new()

    segments = 32
    profiles = [
        # (z, rx, ry_front, ry_back, y_center)
        (0.00, 0.140, 0.24, 0.20, 0.02),
        (0.10, 0.145, 0.25, 0.21, 0.02),
        (0.24, 0.165, 0.28, 0.22, 0.02),
        (0.36, 0.185, 0.31, 0.23, 0.02),
        (0.40, 0.190, 0.32, 0.23, 0.02)
    ]

    rings = []
    for z, rx, ry_f, ry_b, y_c in profiles:
        ring = []
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            x = rx * sin_a
            if cos_a >= 0:
                y = y_c + ry_f * cos_a
            else:
                y = y_c + ry_b * cos_a

            if cos_a < -0.6:
                y = max(y, y_c - ry_b * 0.95)

            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    # Outer skirt quads
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(segments):
            inxt = (i + 1) % segments
            bm.faces.new([r1[i], r1[inxt], r2[inxt], r2[i]])

    # Bottom floor face
    bm.faces.new(rings[0])

    # Inner bowl opening & rear tank deck
    top_outer = rings[-1]
    inner_verts = []
    basin_verts = []
    drain_verts = []

    for i in range(segments):
        v_out = top_outer[i]
        x_o, y_o, z_o = v_out.co

        angle = 2.0 * math.pi * i / segments
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)

        if y_o > -0.04:
            rx_in = 0.15
            ry_in = 0.22
            y_c_in = 0.06

            x_in = rx_in * sin_a
            y_in = y_c_in + ry_in * cos_a

            if abs(x_o) > 0.05:
                limit_x = x_o - 0.025 if x_o > 0 else x_o + 0.025
                x_in = max(min(x_in, max(limit_x, 0.01)), min(limit_x, -0.01))

            v_in = bm.verts.new((x_in, y_in, 0.40))
            v_b = bm.verts.new((x_in * 0.7, y_c_in + (ry_in * 0.7) * cos_a, 0.22))
            v_d = bm.verts.new((sin_a * 0.05, 0.04 + cos_a * 0.06, 0.12))
        else:
            x_in = x_o * 0.5
            y_in = -0.04
            v_in = bm.verts.new((x_in, y_in, 0.40))
            v_b = bm.verts.new((x_in * 0.6, -0.03, 0.22))
            v_d = bm.verts.new((sin_a * 0.05, 0.04 + cos_a * 0.06, 0.12))

        inner_verts.append(v_in)
        basin_verts.append(v_b)
        drain_verts.append(v_d)

    # Connecting rim deck
    for i in range(segments):
        inxt = (i + 1) % segments
        bm.faces.new([top_outer[i], top_outer[inxt], inner_verts[inxt], inner_verts[i]])

    # Connecting basin slope
    for i in range(segments):
        inxt = (i + 1) % segments
        bm.faces.new([inner_verts[i], inner_verts[inxt], basin_verts[inxt], basin_verts[i]])

    # Connecting drain slope
    for i in range(segments):
        inxt = (i + 1) % segments
        bm.faces.new([basin_verts[i], basin_verts[inxt], drain_verts[inxt], drain_verts[i]])

    # Drain cap
    bm.faces.new(drain_verts)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("ToiletBodyMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ToiletBody", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ceramic)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj


def build_water_tank(mat_ceramic):
    bm = bmesh.new()

    z_min = 0.40
    z_max = 0.72
    n_ring = 24
    z_steps = 6
    rings = []

    for s in range(z_steps + 1):
        t = s / z_steps
        z = z_min + t * (z_max - z_min)
        taper = 1.0 + 0.04 * t
        half_x = 0.185 * taper
        half_y = 0.10 * taper

        ring = []
        for i in range(n_ring):
            angle = 2.0 * math.pi * i / n_ring
            ca = math.cos(angle)
            sa = math.sin(angle)

            p = 0.5
            x_raw = math.copysign(abs(ca) ** p, ca) * half_x
            y_raw = math.copysign(abs(sa) ** p, sa) * half_y

            ring.append(bm.verts.new((x_raw, y_raw - 0.14, z)))
        rings.append(ring)

    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(n_ring):
            inxt = (i + 1) % n_ring
            bm.faces.new([r1[i], r1[inxt], r2[inxt], r2[i]])

    bm.faces.new(rings[0])
    bm.faces.new(reversed(rings[-1]))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TankMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("WaterTank", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ceramic)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj


def build_tank_lid(mat_ceramic):
    bm = bmesh.new()

    z_bottom = 0.72
    z_top = 0.748
    n_ring = 24
    half_x = 0.198
    half_y = 0.112

    profiles = [
        (z_bottom, 1.00, 0.000),
        (z_bottom + 0.012, 1.01, 0.000),
        (z_top - 0.006, 0.98, 0.000),
        (z_top, 0.90, 0.005)
    ]

    rings = []
    for z, scale, z_offset in profiles:
        ring = []
        for i in range(n_ring):
            angle = 2.0 * math.pi * i / n_ring
            ca = math.cos(angle)
            sa = math.sin(angle)

            p = 0.5
            x = math.copysign(abs(ca) ** p, ca) * half_x * scale
            y = math.copysign(abs(sa) ** p, sa) * half_y * scale

            ring.append(bm.verts.new((x, y - 0.14, z + z_offset)))
        rings.append(ring)

    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(n_ring):
            inxt = (i + 1) % n_ring
            bm.faces.new([r1[i], r1[inxt], r2[inxt], r2[i]])

    bm.faces.new(rings[0])
    bm.faces.new(reversed(rings[-1]))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TankLidMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TankLid", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ceramic)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj


def build_flush_handle(mat_chrome):
    bm = bmesh.new()

    collar_center = Vector((-0.19, -0.10, 0.655))
    n_seg = 16
    r_collar = 0.015
    len_collar = 0.012

    v_back, v_front = [], []
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        dy = r_collar * math.cos(a)
        dz = r_collar * math.sin(a)
        v_back.append(bm.verts.new((collar_center.x, collar_center.y + dy, collar_center.z + dz)))
        v_front.append(bm.verts.new((collar_center.x - len_collar, collar_center.y + dy, collar_center.z + dz)))

    for i in range(n_seg):
        inxt = (i + 1) % n_seg
        bm.faces.new([v_back[i], v_back[inxt], v_front[inxt], v_front[i]])

    bm.faces.new(v_back)

    arm_start = collar_center + Vector((-len_collar - 0.002, 0, 0))
    arm_pts = [
        arm_start,
        arm_start + Vector((-0.004, 0.025, -0.005)),
        arm_start + Vector((-0.004, 0.065, -0.015)),
        arm_start + Vector((-0.004, 0.095, -0.022))
    ]

    tube_r = 0.007
    arm_rings = []
    for idx, pt in enumerate(arm_pts):
        r = tube_r * (1.0 - 0.2 * (idx / (len(arm_pts) - 1)))
        ring = []
        for i in range(12):
            a = 2.0 * math.pi * i / 12
            dx = r * math.cos(a)
            dz = r * math.sin(a)
            ring.append(bm.verts.new((pt.x + dx, pt.y, pt.z + dz)))
        arm_rings.append(ring)

    for r in range(len(arm_rings) - 1):
        r1 = arm_rings[r]
        r2 = arm_rings[r + 1]
        for i in range(12):
            inxt = (i + 1) % 12
            bm.faces.new([r1[i], r1[inxt], r2[inxt], r2[i]])

    bm.faces.new(arm_rings[-1])

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("FlushHandleMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FlushHandle", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_chrome)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2

    return obj


def build_seat_ring(mat_ceramic):
    bm = bmesh.new()

    segments = 32
    z_base = 0.405
    height = 0.018

    rx_out, ry_out = 0.178, 0.225
    rx_in, ry_in = 0.115, 0.165
    y_c = 0.06

    l0, l1, l2, l3 = [], [], [], []

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca = math.cos(angle)
        sa = math.sin(angle)

        xo = rx_out * sa
        yo = y_c + ry_out * ca
        xi = rx_in * sa
        yi = y_c + ry_in * ca

        if ca < -0.6:
            blend = (-ca - 0.6) / 0.4
            yo = yo * (1.0 - blend) + (-0.035) * blend
            yi = yi * (1.0 - blend) + (-0.020) * blend

        v_b_in = bm.verts.new((xi, yi, z_base))
        v_t_in = bm.verts.new((xi * 1.02, yi + (0.003 if ca >= 0 else -0.003), z_base + height))
        v_t_out = bm.verts.new((xo * 0.98, yo - (0.003 if ca >= 0 else -0.003), z_base + height))
        v_b_out = bm.verts.new((xo, yo, z_base))

        l0.append(v_b_in)
        l1.append(v_t_in)
        l2.append(v_t_out)
        l3.append(v_b_out)

    for i in range(segments):
        inxt = (i + 1) % segments
        bm.faces.new([l0[i], l0[inxt], l1[inxt], l1[i]])
        bm.faces.new([l1[i], l1[inxt], l2[inxt], l2[i]])
        bm.faces.new([l2[i], l2[inxt], l3[inxt], l3[i]])
        bm.faces.new([l3[i], l3[inxt], l0[inxt], l0[i]])

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SeatRingMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SeatRing", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ceramic)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2

    return obj


def build_seat_lid(mat_ceramic):
    bm = bmesh.new()

    segments = 32
    thickness = 0.016
    rx, ry = 0.180, 0.228
    y_c = 0.06
    hinge_y = -0.04
    hinge_z = 0.422

    r_top, r_bot = [], []

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca = math.cos(angle)
        sa = math.sin(angle)

        x = rx * sa
        y = y_c + ry * ca

        if ca < -0.6:
            blend = (-ca - 0.6) / 0.4
            y = y * (1.0 - blend) + (-0.038) * blend

        r_bot.append(bm.verts.new((x, y, 0)))
        r_top.append(bm.verts.new((x * 0.97, y - (0.003 if ca >= 0 else -0.003), thickness)))

    v_center_top = bm.verts.new((0, y_c * 0.5, thickness + 0.002))
    v_center_bot = bm.verts.new((0, y_c * 0.5, 0))

    for i in range(segments):
        inxt = (i + 1) % segments
        bm.faces.new([r_bot[i], r_bot[inxt], r_top[inxt], r_top[i]])
        bm.faces.new([r_top[i], r_top[inxt], v_center_top])
        bm.faces.new([r_bot[inxt], r_bot[i], v_center_bot])

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SeatLidMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Move mesh origin to hinge axis (Y = hinge_y)
    for v in mesh.vertices:
        v.co.y -= hinge_y

    obj = bpy.data.objects.new("SeatLid", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ceramic)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2

    # Set object location at hinge point and rotate upright (~82 deg)
    obj.location = (0, hinge_y, hinge_z)
    obj.rotation_euler = (math.radians(82), 0, 0)

    return obj


def build_hinges(mat_chrome):
    bm = bmesh.new()

    for side in [-1, 1]:
        x_c = side * 0.075
        y_c = -0.04
        z_c = 0.405

        n_seg = 16
        r = 0.015
        h = 0.018

        bot_ring, top_ring = [], []
        for i in range(n_seg):
            a = 2.0 * math.pi * i / n_seg
            dx = r * math.cos(a)
            dy = r * math.sin(a)
            bot_ring.append(bm.verts.new((x_c + dx, y_c + dy, z_c)))
            top_ring.append(bm.verts.new((x_c + dx * 0.9, y_c + dy * 0.9, z_c + h)))

        for i in range(n_seg):
            inxt = (i + 1) % n_seg
            bm.faces.new([bot_ring[i], bot_ring[inxt], top_ring[inxt], top_ring[i]])

        bm.faces.new(top_ring)

        r_pin = 0.006
        pin_bot, pin_top = [], []
        for i in range(12):
            a = 2.0 * math.pi * i / 12
            dy = r_pin * math.cos(a)
            dz = r_pin * math.sin(a)
            pin_bot.append(bm.verts.new((x_c - 0.012, y_c + dy, z_c + 0.012 + dz)))
            pin_top.append(bm.verts.new((x_c + 0.012, y_c + dy, z_c + 0.012 + dz)))

        for i in range(12):
            inxt = (i + 1) % 12
            bm.faces.new([pin_bot[i], pin_bot[inxt], pin_top[inxt], pin_top[i]])

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("HingesMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SeatHinges", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_chrome)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    return obj


def main():
    clear_scene()
    mat_ceramic, mat_chrome = create_materials()

    body = build_toilet_body(mat_ceramic)
    tank = build_water_tank(mat_ceramic)
    lid = build_tank_lid(mat_ceramic)
    handle = build_flush_handle(mat_chrome)
    seat = build_seat_ring(mat_ceramic)
    seat_lid = build_seat_lid(mat_ceramic)
    hinges = build_hinges(mat_chrome)

    # Set primary active object
    bpy.context.view_layer.objects.active = body
    body.select_set(True)


if __name__ == "__main__":
    main()
