import math
import bmesh
import bpy


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)

    bpy.context.scene.cursor.location = (0, 0, 0)


def create_tall_cabinet():
    clear_scene()

    mesh = bpy.data.meshes.new("TallCabinet_Mesh")
    cabinet_obj = bpy.data.objects.new("TallCabinet", mesh)

    bpy.context.collection.objects.link(cabinet_obj)
    bpy.context.view_layer.objects.active = cabinet_obj
    cabinet_obj.select_set(True)

    bm = bmesh.new()

    def add_box(bm, center, size):
        dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
        cx, cy, cz = center

        verts = [
            bm.verts.new((cx - dx, cy - dy, cz - dz)),
            bm.verts.new((cx + dx, cy - dy, cz - dz)),
            bm.verts.new((cx + dx, cy + dy, cz - dz)),
            bm.verts.new((cx - dx, cy + dy, cz - dz)),
            bm.verts.new((cx - dx, cy - dy, cz + dz)),
            bm.verts.new((cx + dx, cy - dy, cz + dz)),
            bm.verts.new((cx + dx, cy + dy, cz + dz)),
            bm.verts.new((cx - dx, cy + dy, cz + dz)),
        ]

        bm.faces.new((verts[0], verts[1], verts[2], verts[3]))
        bm.faces.new((verts[4], verts[7], verts[6], verts[5]))
        bm.faces.new((verts[0], verts[4], verts[5], verts[1]))
        bm.faces.new((verts[2], verts[6], verts[7], verts[3]))
        bm.faces.new((verts[0], verts[3], verts[7], verts[4]))
        bm.faces.new((verts[1], verts[5], verts[6], verts[2]))

    # Cabinet overall bounds: 60cm width, 40cm depth, 180cm height
    total_w = 0.60
    total_d = 0.40
    total_h = 1.80

    plinth_h = 0.06
    plinth_inset = 0.03
    foot_h = 0.015

    # 1. Base Corner Foot Pads
    foot_w = 0.04
    foot_d = 0.04
    fx_pos = (total_w / 2.0) - plinth_inset - 0.02
    fy_pos = (total_d / 2.0) - plinth_inset - 0.02
    for sx in [-1, 1]:
        for sy in [-1, 1]:
            add_box(
                bm,
                (sx * fx_pos, sy * fy_pos, foot_h / 2.0),
                (foot_w, foot_d, foot_h),
            )

    # 2. Recessed Plinth Base
    plinth_w = total_w - (plinth_inset * 2)
    plinth_d = total_d - (plinth_inset * 2)
    add_box(
        bm,
        (0, 0, foot_h + (plinth_h / 2.0)),
        (plinth_w, plinth_d, plinth_h),
    )

    # 3. Main Outer Carcass Box
    body_bottom = foot_h + plinth_h
    body_h = total_h - body_bottom
    body_cz = body_bottom + (body_h / 2.0)

    wall_t = 0.022
    back_t = 0.012

    # Carcass Side Panels (Left & Right)
    add_box(
        bm,
        (-total_w / 2.0 + wall_t / 2.0, 0, body_cz),
        (wall_t, total_d, body_h),
    )
    add_box(
        bm,
        (total_w / 2.0 - wall_t / 2.0, 0, body_cz),
        (wall_t, total_d, body_h),
    )

    # Carcass Top & Bottom Panels
    add_box(
        bm,
        (0, 0, total_h - wall_t / 2.0),
        (total_w - 2 * wall_t, total_d, wall_t),
    )
    add_box(
        bm,
        (0, 0, body_bottom + wall_t / 2.0),
        (total_w - 2 * wall_t, total_d, wall_t),
    )

    # Recessed Back Panel
    add_box(
        bm,
        (0, -total_d / 2.0 + back_t / 2.0 + 0.005, body_cz),
        (total_w - 2 * wall_t, back_t, body_h - 2 * wall_t),
    )

    # 4. Interior Structural Shelves
    num_shelves = 4
    interior_h = body_h - 2 * wall_t
    shelf_spacing = interior_h / (num_shelves + 1)
    shelf_d = total_d - wall_t - back_t - 0.01
    shelf_y = (-total_d / 2.0 + back_t + 0.005) + (shelf_d / 2.0) + 0.005

    for i in range(1, num_shelves + 1):
        sz = body_bottom + wall_t + (i * shelf_spacing)
        add_box(
            bm,
            (0, shelf_y, sz),
            (total_w - 2 * wall_t - 0.002, shelf_d, 0.018),
        )

    # 5. Flush Modern Front Panels (Smooth flat doors with fine shadow gap reveal)
    door_gap = 0.0015
    door_t = 0.018
    door_y = (total_d / 2.0) - (door_t / 2.0) - 0.001

    door_z_min = body_bottom + door_gap
    door_z_max = total_h - door_gap
    door_total_h = door_z_max - door_z_min
    door_w = (total_w / 2.0) - door_gap - (door_gap / 2.0)

    # Left Door Panel
    add_box(
        bm,
        (-total_w / 4.0, door_y, door_z_min + door_total_h / 2.0),
        (door_w, door_t, door_total_h),
    )

    # Right Door Panel
    add_box(
        bm,
        (total_w / 4.0, door_y, door_z_min + door_total_h / 2.0),
        (door_w, door_t, door_total_h),
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Add subtle architectural edge bevel for realistic panel highlights
    bevel_mod = cabinet_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel_mod.width = 0.002
    bevel_mod.segments = 3
    bevel_mod.limit_method = "ANGLE"
    bevel_mod.angle_limit = math.radians(35)

    bpy.ops.object.shade_auto_smooth(angle=math.radians(40))


create_tall_cabinet()