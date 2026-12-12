import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)


def create_beveled_box(
    name, size, loc, radius=0.0, segments=4, bevel_vertical_only=False
):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    scale_mat = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    trans_mat = Matrix.Translation(Vector(loc))
    mat = trans_mat @ scale_mat
    bmesh.ops.transform(bm, matrix=mat, verts=bm.verts[:])

    if radius > 0:
        if bevel_vertical_only:
            edges = [
                e
                for e in bm.edges
                if abs(e.verts[0].co.z - e.verts[1].co.z) > size[2] * 0.5
            ]
        else:
            edges = bm.edges[:]
        max_r = min(size) * 0.45
        r = min(radius, max_r)
        if edges:
            bmesh.ops.bevel(
                bm,
                geom=edges,
                offset=r,
                segments=segments,
                profile=0.5,
            )

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_cylinder(name, radius, depth, loc, rot_euler=(0, 0, 0), segments=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )

    rot_mat = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    trans_mat = Matrix.Translation(Vector(loc))
    mat = trans_mat @ rot_mat

    bmesh.ops.transform(bm, matrix=mat, verts=bm.verts[:])

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_microwave():
    clear_scene()

    # 1. Main body shell (wide, low-profile rectangular body with rounded corners)
    create_beveled_box(
        "Body", (0.58, 0.38, 0.24), (0.0, 0.0, 0.135), radius=0.025, segments=4
    )

    # 2. Smooth navy blue top surface cap panel
    create_beveled_box(
        "TopPanel",
        (0.584, 0.384, 0.016),
        (0.0, 0.0, 0.258),
        radius=0.012,
        segments=4,
    )

    # 3. Lower Front Ventilation Slots & Bezel
    create_beveled_box(
        "VentBar",
        (0.56, 0.014, 0.035),
        (0.0, -0.185, 0.0325),
        radius=0.004,
        segments=2,
    )

    num_slots = 16
    x_start, x_end = -0.24, 0.24
    for i in range(num_slots):
        x_pos = x_start + (x_end - x_start) * (i / (num_slots - 1))
        create_beveled_box(
            f"Slot_T_{i}",
            (0.02, 0.008, 0.005),
            (x_pos, -0.190, 0.038),
            radius=0.001,
            segments=2,
        )
        create_beveled_box(
            f"Slot_B_{i}",
            (0.02, 0.008, 0.005),
            (x_pos, -0.190, 0.027),
            radius=0.001,
            segments=2,
        )

    # 4. Front Face Recessed Frame
    create_beveled_box(
        "FrontFrame",
        (0.55, 0.01, 0.20),
        (0.0, -0.185, 0.15),
        radius=0.005,
        segments=2,
    )

    # 5. Microwave Front Door Assembly
    create_beveled_box(
        "DoorFrame",
        (0.35, 0.018, 0.195),
        (-0.09, -0.192, 0.15),
        radius=0.008,
        segments=3,
    )
    create_beveled_box(
        "DoorWindowBezel",
        (0.26, 0.006, 0.135),
        (-0.11, -0.197, 0.15),
        radius=0.004,
        segments=2,
    )
    create_beveled_box(
        "DoorGlass",
        (0.24, 0.004, 0.12),
        (-0.11, -0.199, 0.15),
        radius=0.002,
        segments=2,
    )

    # Door Bar Handle
    create_cylinder(
        "HandlePinTop",
        0.005,
        0.025,
        (0.05, -0.205, 0.20),
        rot_euler=(math.pi / 2, 0, 0),
    )
    create_cylinder(
        "HandlePinBot",
        0.005,
        0.025,
        (0.05, -0.205, 0.10),
        rot_euler=(math.pi / 2, 0, 0),
    )
    create_cylinder(
        "HandleBar",
        0.007,
        0.13,
        (0.05, -0.218, 0.15),
        rot_euler=(0, 0, 0),
        segments=16,
    )

    # 6. Door Latch Detail (Right Side Edge Seam)
    create_beveled_box(
        "LatchHousing",
        (0.014, 0.018, 0.085),
        (0.082, -0.191, 0.15),
        radius=0.002,
        segments=2,
    )
    create_beveled_box(
        "LatchHookUpper",
        (0.01, 0.014, 0.014),
        (0.086, -0.192, 0.172),
        radius=0.001,
        segments=2,
    )
    create_beveled_box(
        "LatchHookLower",
        (0.01, 0.014, 0.014),
        (0.086, -0.192, 0.128),
        radius=0.001,
        segments=2,
    )
    create_beveled_box(
        "LatchStrikePlate",
        (0.004, 0.022, 0.095),
        (0.093, -0.191, 0.15),
        radius=0.001,
        segments=2,
    )
    create_cylinder(
        "LatchReleasePin",
        0.0035,
        0.012,
        (0.093, -0.193, 0.15),
        rot_euler=(0, math.pi / 2, 0),
    )

    # 7. Right Control Panel
    create_beveled_box(
        "ControlPanel",
        (0.17, 0.018, 0.195),
        (0.18, -0.192, 0.15),
        radius=0.008,
        segments=3,
    )
    create_beveled_box(
        "DisplayBezel",
        (0.13, 0.006, 0.048),
        (0.18, -0.197, 0.21),
        radius=0.003,
        segments=2,
    )
    create_beveled_box(
        "DisplayGlass",
        (0.118, 0.004, 0.038),
        (0.18, -0.199, 0.21),
        radius=0.002,
        segments=2,
    )

    btn_x = [0.15, 0.18, 0.21]
    btn_z = [0.16, 0.14]
    for idx_z, z_p in enumerate(btn_z):
        for idx_x, x_p in enumerate(btn_x):
            create_beveled_box(
                f"Button_{idx_z}_{idx_x}",
                (0.022, 0.006, 0.014),
                (x_p, -0.198, z_p),
                radius=0.002,
                segments=2,
            )

    create_cylinder(
        "DialRing",
        0.018,
        0.004,
        (0.18, -0.198, 0.098),
        rot_euler=(math.pi / 2, 0, 0),
    )
    create_cylinder(
        "DialKnob",
        0.015,
        0.012,
        (0.18, -0.204, 0.098),
        rot_euler=(math.pi / 2, 0, 0),
    )
    create_beveled_box(
        "DialNotch",
        (0.003, 0.005, 0.006),
        (0.18, -0.209, 0.108),
        radius=0.0008,
        segments=2,
    )

    create_beveled_box(
        "DoorPushBar",
        (0.13, 0.008, 0.025),
        (0.18, -0.197, 0.058),
        radius=0.003,
        segments=2,
    )

    # 8. Bottom Feet
    feet_pos = [
        (-0.24, -0.14, 0.0075),
        (0.24, -0.14, 0.0075),
        (-0.24, 0.14, 0.0075),
        (0.24, 0.14, 0.0075),
    ]
    for i, f_pos in enumerate(feet_pos):
        create_cylinder(
            f"Foot_{i}",
            0.018,
            0.015,
            f_pos,
            rot_euler=(0, 0, 0),
            segments=20,
        )
        create_cylinder(
            f"FootPad_{i}",
            0.013,
            0.004,
            (f_pos[0], f_pos[1], 0.002),
            rot_euler=(0, 0, 0),
            segments=20,
        )

    # 9. Rear Exhaust Housing & Louvres
    create_beveled_box(
        "RearExhaust",
        (0.22, 0.025, 0.13),
        (-0.05, 0.195, 0.14),
        radius=0.005,
        segments=2,
    )
    for j in range(5):
        z_slat = 0.095 + j * 0.02
        create_beveled_box(
            f"RearSlat_{j}",
            (0.18, 0.006, 0.005),
            (-0.05, 0.208, z_slat),
            radius=0.001,
            segments=2,
        )

    create_cylinder(
        "PowerCordNub",
        0.011,
        0.025,
        (0.20, 0.195, 0.06),
        rot_euler=(math.pi / 2, 0, 0),
    )

    # Join all sub-meshes into a single clean final object
    mesh_objs = [o for o in bpy.context.collection.objects if o.type == "MESH"]
    if mesh_objs:
        bpy.context.view_layer.objects.active = mesh_objs[0]
        for o in mesh_objs:
            o.select_set(True)
        bpy.ops.object.join()

        final_obj = bpy.context.active_object
        final_obj.name = "Microwave_Oven"

        bpy.ops.object.shade_smooth()
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
        final_obj.location = (0.0, 0.0, final_obj.dimensions.z / 2.0)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


build_microwave()
