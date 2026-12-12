import bpy
import bmesh
import math


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)


def create_tapered_leg(name, location, r_top=0.035, r_bot=0.022, height=0.14, tilt_x=0.0, tilt_y=0.0):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.z = (v.co.z + 0.5) * height

    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, height / 2.0),
        plane_no=(0, 0, 1),
    )

    for v in bm.verts:
        factor = v.co.z / height
        r = r_bot + (r_top - r_bot) * factor
        nx = v.co.x * 2.0
        ny = v.co.y * 2.0
        x_circ = nx * math.sqrt(max(0.0, 1.0 - 0.5 * ny**2))
        y_circ = ny * math.sqrt(max(0.0, 1.0 - 0.5 * nx**2))
        v.co.x = x_circ * r + (v.co.z) * math.sin(tilt_x)
        v.co.y = y_circ * r + (v.co.z) * math.sin(tilt_y)

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_armchair_frame(name="Armchair_Frame", location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    # Base scale
    w_outer = 0.90
    d_outer = 0.86
    h_base = 0.22
    z_start = 0.23

    for v in bm.verts:
        v.co.x *= w_outer
        v.co.y *= d_outer
        v.co.z = z_start + v.co.z * h_base

    # Bisect along X and Y to define armrests, seat well, and backrest
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(-0.30, 0, 0),
        plane_no=(-1, 0, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0.30, 0, 0),
        plane_no=(1, 0, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0.24, 0),
        plane_no=(0, 1, 0),
    )

    top_faces = [f for f in bm.faces if f.normal.z > 0.8 and f.calc_center_median().z > 0.30]

    arm_faces = [f for f in top_faces if abs(f.calc_center_median().x) > 0.28 and f.calc_center_median().y < 0.23]
    back_faces = [f for f in top_faces if f.calc_center_median().y > 0.23]
    seat_faces = [f for f in top_faces if abs(f.calc_center_median().x) < 0.28 and f.calc_center_median().y < 0.23]

    # Recess the seat well floor
    for f in seat_faces:
        for v in f.verts:
            v.co.z -= 0.08

    # Extrude arms and back rim together up to armrest height
    rim_faces = arm_faces + back_faces
    res_rim = bmesh.ops.extrude_face_region(bm, geometry=rim_faces)
    extruded_rim_verts = [v for v in res_rim['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in extruded_rim_verts:
        v.co.z += 0.26

    # Extrude backrest top further up
    new_top_faces = [
        f for f in res_rim['geom']
        if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.8 and f.calc_center_median().y > 0.23
    ]
    res_back = bmesh.ops.extrude_face_region(bm, geometry=new_top_faces)
    extruded_back_verts = [v for v in res_back['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in extruded_back_verts:
        v.co.z += 0.22

    # Recline upper backrest vertices
    for v in bm.verts:
        if v.co.z > 0.35 and v.co.y > 0.20:
            h_ratio = (v.co.z - 0.35) / 0.47
            v.co.y += h_ratio * 0.10

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location

    mod_bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.025
    mod_bev.segments = 2
    mod_bev.limit_method = 'ANGLE'
    mod_bev.angle_limit = math.radians(35)

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_cushion(name, location, size, bulge=0.035, recline_angle=0.0):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz

    # Grid cuts for organic cushion pillowing
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(-sx * 0.25, 0, 0),
        plane_no=(-1, 0, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(sx * 0.25, 0, 0),
        plane_no=(1, 0, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, -sy * 0.25, 0),
        plane_no=(0, -1, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, sy * 0.25, 0),
        plane_no=(0, 1, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, 1),
    )

    for v in bm.verts:
        nx = v.co.x / (sx * 0.5)
        ny = v.co.y / (sy * 0.5)
        nz = v.co.z / (sz * 0.5)

        factor = (1.0 - nx**2) * (1.0 - ny**2) * (1.0 - nz**2)
        if factor > 0:
            v.co.x += nx * bulge * factor
            v.co.y += ny * bulge * factor
            v.co.z += nz * bulge * factor * 1.25

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    if recline_angle != 0.0:
        obj.rotation_euler.x = recline_angle

    mod_bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.018
    mod_bev.segments = 2
    mod_bev.limit_method = 'ANGLE'
    mod_bev.angle_limit = math.radians(40)

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_ottoman_frame(name="Ottoman_Frame", location=(0, -0.85, 0)):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    sx, sy, sz = 0.64, 0.50, 0.18
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z = 0.21 + v.co.z * sz

    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(-sx * 0.3, 0, 0),
        plane_no=(-1, 0, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(sx * 0.3, 0, 0),
        plane_no=(1, 0, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, -sy * 0.3, 0),
        plane_no=(0, -1, 0),
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, sy * 0.3, 0),
        plane_no=(0, 1, 0),
    )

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

    # 1. Main Armchair Boxy Frame
    chair_frame = create_armchair_frame("Armchair_Frame", location=(0, 0, 0))

    # 2. Armchair Seat Cushion
    seat_cushion = create_cushion(
        "Armchair_Seat_Cushion",
        location=(0, -0.04, 0.30),
        size=(0.58, 0.58, 0.15),
        bulge=0.032,
    )

    # 3. Armchair Reclined Back Cushion
    back_cushion = create_cushion(
        "Armchair_Back_Cushion",
        location=(0, 0.22, 0.57),
        size=(0.57, 0.15, 0.44),
        bulge=0.030,
        recline_angle=math.radians(10),
    )

    # 4. Armchair Tapered Legs
    leg_offset_x = 0.37
    leg_offset_y = 0.35
    tilt = 0.07

    create_tapered_leg(
        "Chair_Leg_FL",
        location=(-leg_offset_x, -leg_offset_y, 0.0),
        tilt_x=-tilt,
        tilt_y=-tilt,
    )
    create_tapered_leg(
        "Chair_Leg_FR",
        location=(leg_offset_x, -leg_offset_y, 0.0),
        tilt_x=tilt,
        tilt_y=-tilt,
    )
    create_tapered_leg(
        "Chair_Leg_BL",
        location=(-leg_offset_x, leg_offset_y, 0.0),
        tilt_x=-tilt,
        tilt_y=tilt,
    )
    create_tapered_leg(
        "Chair_Leg_BR",
        location=(leg_offset_x, leg_offset_y, 0.0),
        tilt_x=tilt,
        tilt_y=tilt,
    )

    # 5. Matching Ottoman (Footrest)
    ottoman_y = -0.86
    ottoman_frame = create_ottoman_frame("Ottoman_Frame", location=(0, ottoman_y, 0))

    ottoman_cushion = create_cushion(
        "Ottoman_Top_Cushion",
        location=(0, ottoman_y, 0.36),
        size=(0.66, 0.52, 0.13),
        bulge=0.030,
    )

    # 6. Ottoman Tapered Legs
    otto_leg_x = 0.27
    otto_leg_y_front = ottoman_y - 0.20
    otto_leg_y_back = ottoman_y + 0.20

    create_tapered_leg(
        "Ottoman_Leg_FL",
        location=(-otto_leg_x, otto_leg_y_front, 0.0),
        tilt_x=-tilt,
        tilt_y=-tilt,
    )
    create_tapered_leg(
        "Ottoman_Leg_FR",
        location=(otto_leg_x, otto_leg_y_front, 0.0),
        tilt_x=tilt,
        tilt_y=-tilt,
    )
    create_tapered_leg(
        "Ottoman_Leg_BL",
        location=(-otto_leg_x, otto_leg_y_back, 0.0),
        tilt_x=-tilt,
        tilt_y=tilt,
    )
    create_tapered_leg(
        "Ottoman_Leg_BR",
        location=(otto_leg_x, otto_leg_y_back, 0.0),
        tilt_x=tilt,
        tilt_y=tilt,
    )


build_upholstered_armchair_and_ottoman()
