import bpy
import bmesh
import math


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)


def create_tapered_leg(name, location, r_top=0.035, r_bot=0.02, height=0.15, tilt_x=0.0, tilt_y=0.0):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.z = (v.co.z + 0.5) * height

    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.calc_length() - height) < height * 0.1], cuts=1)

    for v in bm.verts:
        factor = v.co.z / height
        r = r_bot + (r_top - r_bot) * factor
        nx = v.co.x * 2.0
        ny = v.co.y * 2.0
        x_circ = nx * math.sqrt(max(0.0, 1.0 - 0.5 * ny**2))
        y_circ = ny * math.sqrt(max(0.0, 1.0 - 0.5 * nx**2))
        
        v.co.x = x_circ * r + v.co.z * math.sin(tilt_x)
        v.co.y = y_circ * r + v.co.z * math.sin(tilt_y)

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_armchair_frame(name="Armchair_Frame"):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    w, d, h = 0.96, 0.88, 0.40
    z_base = 0.14
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z = z_base + (v.co.z + 0.5) * h

    arm_w = 0.14
    back_d = 0.15
    front_d = 0.08

    x_left = -w / 2.0 + arm_w
    x_right = w / 2.0 - arm_w
    y_back = d / 2.0 - back_d
    y_front = -d / 2.0 + front_d

    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x_left, 0, 0), plane_no=(-1, 0, 0))
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x_right, 0, 0), plane_no=(1, 0, 0))
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, y_back, 0), plane_no=(0, 1, 0))
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, y_front, 0), plane_no=(0, -1, 0))

    top_faces = [f for f in bm.faces if f.normal.z > 0.9]

    seat_faces = []
    arm_faces = []
    back_faces = []

    for f in top_faces:
        c = f.calc_center_median()
        if c.y > y_back - 0.01:
            back_faces.append(f)
        elif c.x < x_left + 0.01 or c.x > x_right - 0.01:
            arm_faces.append(f)
        else:
            seat_faces.append(f)

    for f in seat_faces:
        for v in f.verts:
            if v.co.z > z_base + h - 0.01:
                v.co.z -= 0.16

    if arm_faces:
        res_arm = bmesh.ops.extrude_face_region(bm, faces=arm_faces)
        arm_top_verts = [v for v in res_arm['geom'] if isinstance(v, bmesh.types.BMVert)]
        for v in arm_top_verts:
            if v.co.z > z_base + h - 0.05:
                v.co.z += 0.20

    if back_faces:
        res_back = bmesh.ops.extrude_face_region(bm, faces=back_faces)
        back_top_verts = [v for v in res_back['geom'] if isinstance(v, bmesh.types.BMVert)]
        for v in back_top_verts:
            if v.co.z > z_base + h - 0.05:
                v.co.z += 0.45
                v.co.y += 0.09

    bm.to_mesh(mesh)
    bm.free()

    obj.location = (0, 0, 0)

    mod_bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.02
    mod_bev.segments = 3
    mod_bev.limit_method = 'ANGLE'
    mod_bev.angle_limit = math.radians(35)

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_cushion(name, location, size, bulge=0.03, recline_angle=0.0):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx / 2.0
        v.co.y *= sy / 2.0
        v.co.z *= sz / 2.0

    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)

    for v in bm.verts:
        nx = v.co.x / (sx * 0.5)
        ny = v.co.y / (sy * 0.5)
        nz = v.co.z / (sz * 0.5)

        factor = (1.0 - nx**2) * (1.0 - ny**2) * (1.0 - nz**2)
        if factor > 0:
            v.co.x += nx * bulge * factor
            v.co.y += ny * bulge * factor
            v.co.z += nz * bulge * factor * 1.3

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    if recline_angle != 0.0:
        obj.rotation_euler.x = recline_angle

    mod_bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.015
    mod_bev.segments = 2
    mod_bev.limit_method = 'ANGLE'
    mod_bev.angle_limit = math.radians(40)

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_ottoman_frame(name="Ottoman_Frame", location=(0, -0.88, 0)):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    sx, sy, sz = 0.68, 0.52, 0.18
    z_base = 0.14
    for v in bm.verts:
        v.co.x *= sx / 2.0
        v.co.y *= sy / 2.0
        v.co.z = z_base + (v.co.z + 0.5) * sz

    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location

    mod_bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.02
    mod_bev.segments = 2
    mod_bev.limit_method = 'ANGLE'
    mod_bev.angle_limit = math.radians(40)

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def build_upholstered_armchair_and_ottoman():
    clear_scene()

    # 1. Main Armchair Frame
    create_armchair_frame("Armchair_Frame")

    # 2. Armchair Seat Cushion
    create_cushion(
        "Armchair_Seat_Cushion",
        location=(0, -0.04, 0.28),
        size=(0.64, 0.62, 0.14),
        bulge=0.032,
    )

    # 3. Armchair Reclined Back Cushion
    create_cushion(
        "Armchair_Back_Cushion",
        location=(0, 0.24, 0.58),
        size=(0.62, 0.15, 0.44),
        bulge=0.030,
        recline_angle=math.radians(12),
    )

    # 4. Armchair Tapered Legs
    leg_x = 0.38
    leg_y = 0.36
    tilt = 0.07

    create_tapered_leg("Chair_Leg_FL", location=(-leg_x, -leg_y, 0.0), tilt_x=-tilt, tilt_y=-tilt)
    create_tapered_leg("Chair_Leg_FR", location=(leg_x, -leg_y, 0.0), tilt_x=tilt, tilt_y=-tilt)
    create_tapered_leg("Chair_Leg_BL", location=(-leg_x, leg_y, 0.0), tilt_x=-tilt, tilt_y=tilt)
    create_tapered_leg("Chair_Leg_BR", location=(leg_x, leg_y, 0.0), tilt_x=tilt, tilt_y=tilt)

    # 5. Ottoman Frame
    ottoman_y = -0.88
    create_ottoman_frame("Ottoman_Frame", location=(0, ottoman_y, 0))

    # 6. Ottoman Top Cushion
    create_cushion(
        "Ottoman_Top_Cushion",
        location=(0, ottoman_y, 0.36),
        size=(0.66, 0.50, 0.13),
        bulge=0.030,
    )

    # 7. Ottoman Tapered Legs
    otto_x = 0.28
    otto_y_front = ottoman_y - 0.20
    otto_y_back = ottoman_y + 0.20

    create_tapered_leg("Ottoman_Leg_FL", location=(-otto_x, otto_y_front, 0.0), tilt_x=-tilt, tilt_y=-tilt)
    create_tapered_leg("Ottoman_Leg_FR", location=(otto_x, otto_y_front, 0.0), tilt_x=tilt, tilt_y=-tilt)
    create_tapered_leg("Ottoman_Leg_BL", location=(-otto_x, otto_y_back, 0.0), tilt_x=-tilt, tilt_y=tilt)
    create_tapered_leg("Ottoman_Leg_BR", location=(otto_x, otto_y_back, 0.0), tilt_x=tilt, tilt_y=tilt)


build_upholstered_armchair_and_ottoman()
