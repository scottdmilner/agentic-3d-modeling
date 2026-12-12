import math
import bmesh
import bpy
from mathutils import Vector


def create_floor_lamp():
    # Clear existing objects and reset 3D cursor
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # Create main mesh object
    mesh = bpy.data.meshes.new("FloorLampMesh")
    obj = bpy.data.objects.new("FloorLamp", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    # Helper: Add cylinder / frustum segment
    def add_cylinder(
        bm,
        bottom_center,
        top_center,
        r_bottom,
        r_top=None,
        segments=32,
        cap_bottom=True,
        cap_top=True,
    ):
        if r_top is None:
            r_top = r_bottom
        z_bot = bottom_center.z
        z_top = top_center.z
        x_c, y_c = bottom_center.x, bottom_center.y

        bot_verts = []
        top_verts = []

        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            v_bot = bm.verts.new(
                (
                    x_c + r_bottom * cos_a,
                    y_c + r_bottom * sin_a,
                    z_bot,
                )
            )
            v_top = bm.verts.new(
                (
                    x_c + r_top * cos_a,
                    y_c + r_top * sin_a,
                    z_top,
                )
            )
            bot_verts.append(v_bot)
            top_verts.append(v_top)

        # Side faces
        for i in range(segments):
            next_i = (i + 1) % segments
            bm.faces.new(
                [
                    bot_verts[i],
                    bot_verts[next_i],
                    top_verts[next_i],
                    top_verts[i],
                ]
            )

        if cap_bottom:
            bm.faces.new(list(reversed(bot_verts)))
        if cap_top:
            bm.faces.new(top_verts)

        return bot_verts, top_verts

    # Helper: Add torus ring for edge trim / moulding
    def add_torus(
        bm,
        center,
        major_r,
        minor_r,
        major_segments=32,
        minor_segments=12,
    ):
        verts_grid = []
        for i in range(major_segments):
            a_maj = 2.0 * math.pi * i / major_segments
            cos_maj = math.cos(a_maj)
            sin_maj = math.sin(a_maj)
            row = []
            for j in range(minor_segments):
                a_min = 2.0 * math.pi * j / minor_segments
                r = major_r + minor_r * math.cos(a_min)
                z = center.z + minor_r * math.sin(a_min)
                x = center.x + r * cos_maj
                y = center.y + r * sin_maj
                row.append(bm.verts.new((x, y, z)))
            verts_grid.append(row)

        for i in range(major_segments):
            ni = (i + 1) % major_segments
            for j in range(minor_segments):
                nj = (j + 1) % minor_segments
                bm.faces.new(
                    [
                        verts_grid[i][j],
                        verts_grid[ni][j],
                        verts_grid[ni][nj],
                        verts_grid[i][nj],
                    ]
                )

    # 1. FLAT ROUND METALLIC BASE ASSEMBLY
    r_base = 0.16
    segments_large = 64

    # Outer base disc wall (Z=0 to Z=0.015)
    bot_v, top_v = add_cylinder(
        bm,
        Vector((0, 0, 0)),
        Vector((0, 0, 0.015)),
        r_base,
        r_base,
        segments=segments_large,
        cap_bottom=True,
        cap_top=False,
    )

    # Chamfered upper bevel on base plate
    step_v = []
    r_step = 0.152
    z_step = 0.020
    for i in range(segments_large):
        angle = 2.0 * math.pi * i / segments_large
        v = bm.verts.new((r_step * math.cos(angle), r_step * math.sin(angle), z_step))
        step_v.append(v)

    for i in range(segments_large):
        ni = (i + 1) % segments_large
        bm.faces.new([top_v[i], top_v[ni], step_v[ni], step_v[i]])

    # Flat inner upper surface of base plate
    r_collar_bot = 0.032
    collar_bot_v = []
    for i in range(segments_large):
        angle = 2.0 * math.pi * i / segments_large
        v = bm.verts.new(
            (
                r_collar_bot * math.cos(angle),
                r_collar_bot * math.sin(angle),
                z_step,
            )
        )
        collar_bot_v.append(v)

    for i in range(segments_large):
        ni = (i + 1) % segments_large
        bm.faces.new([step_v[i], step_v[ni], collar_bot_v[ni], collar_bot_v[i]])

    # Central base collar flange rising to lower pole joint
    r_pole = 0.012
    r_collar_top = 0.018
    z_collar_top = 0.048
    collar_top_v = []
    for i in range(segments_large):
        angle = 2.0 * math.pi * i / segments_large
        v = bm.verts.new(
            (
                r_collar_top * math.cos(angle),
                r_collar_top * math.sin(angle),
                z_collar_top,
            )
        )
        collar_top_v.append(v)

    for i in range(segments_large):
        ni = (i + 1) % segments_large
        bm.faces.new([collar_bot_v[i], collar_bot_v[ni], collar_top_v[ni], collar_top_v[i]])

    # Collar top cap down to pole radius
    pole_start_v = []
    for i in range(segments_large):
        angle = 2.0 * math.pi * i / segments_large
        v = bm.verts.new((r_pole * math.cos(angle), r_pole * math.sin(angle), z_collar_top))
        pole_start_v.append(v)

    for i in range(segments_large):
        ni = (i + 1) % segments_large
        bm.faces.new([collar_top_v[i], collar_top_v[ni], pole_start_v[ni], pole_start_v[i]])

    # Three rubber foot pads under base
    for k in range(3):
        a_foot = k * (2 * math.pi / 3) + math.pi / 6
        fx = 0.13 * math.cos(a_foot)
        fy = 0.13 * math.sin(a_foot)
        add_cylinder(
            bm,
            Vector((fx, fy, -0.003)),
            Vector((fx, fy, 0.0)),
            0.012,
            0.012,
            segments=16,
            cap_bottom=True,
            cap_top=False,
        )

    # 2. LOWER METALLIC POLE (Z=0.048 to Z=0.65)
    add_cylinder(
        bm,
        Vector((0, 0, 0.048)),
        Vector((0, 0, 0.65)),
        r_pole,
        r_pole,
        segments=32,
        cap_bottom=False,
        cap_top=False,
    )

    # Lower accent brass ring below tray bracket
    add_cylinder(
        bm,
        Vector((0, 0, 0.65)),
        Vector((0, 0, 0.662)),
        r_pole * 1.25,
        r_pole * 1.25,
        segments=32,
        cap_bottom=True,
        cap_top=True,
    )

    # 3. CIRCULAR TRAY / SHELF ELEMENT (partway up pole, Z=0.662 to Z=0.704)
    # Support bracket cone under tray
    add_cylinder(
        bm,
        Vector((0, 0, 0.662)),
        Vector((0, 0, 0.69)),
        r_pole * 1.2,
        0.045,
        segments=32,
        cap_bottom=False,
        cap_top=True,
    )

    # Tray geometry specs
    z_tray_bot = 0.69
    r_tray = 0.138
    r_tray_inner = 0.132
    z_tray_floor = 0.696
    tray_rim_h = 0.014

    # Outer wall of tray
    add_cylinder(
        bm,
        Vector((0, 0, z_tray_bot)),
        Vector((0, 0, z_tray_bot + tray_rim_h)),
        r_tray,
        r_tray,
        segments=segments_large,
        cap_bottom=True,
        cap_top=False,
    )

    # Tray rim lip and recessed inner shelf floor
    tray_top_rim_v = []
    tray_inner_rim_v = []
    tray_floor_v = []
    tray_center_v = []

    for i in range(segments_large):
        angle = 2.0 * math.pi * i / segments_large
        ca, sa = math.cos(angle), math.sin(angle)

        v_top_rim = bm.verts.new((r_tray * ca, r_tray * sa, z_tray_bot + tray_rim_h))
        v_in_rim = bm.verts.new((r_tray_inner * ca, r_tray_inner * sa, z_tray_bot + tray_rim_h))
        v_floor = bm.verts.new((r_tray_inner * ca, r_tray_inner * sa, z_tray_floor))
        v_center = bm.verts.new((r_pole * ca, r_pole * sa, z_tray_floor))

        tray_top_rim_v.append(v_top_rim)
        tray_inner_rim_v.append(v_in_rim)
        tray_floor_v.append(v_floor)
        tray_center_v.append(v_center)

    for i in range(segments_large):
        ni = (i + 1) % segments_large
        # Top rim lip face
        bm.faces.new(
            [
                tray_top_rim_v[i],
                tray_top_rim_v[ni],
                tray_inner_rim_v[ni],
                tray_inner_rim_v[i],
            ]
        )
        # Inner rim vertical wall down to shelf floor
        bm.faces.new(
            [
                tray_inner_rim_v[i],
                tray_inner_rim_v[ni],
                tray_floor_v[ni],
                tray_floor_v[i],
            ]
        )
        # Recessed shelf floor face towards pole
        bm.faces.new([tray_floor_v[i], tray_floor_v[ni], tray_center_v[ni], tray_center_v[i]])

    # Decorative tray rim torus profile
    add_torus(
        bm,
        Vector((0, 0, z_tray_bot + tray_rim_h)),
        r_tray,
        0.0025,
        major_segments=segments_large,
        minor_segments=10,
    )

    # 4. UPPER METALLIC POLE & SWITCH MECHANISM (Z=0.704 to Z=1.34)
    add_cylinder(
        bm,
        Vector((0, 0, z_tray_bot + tray_rim_h)),
        Vector((0, 0, 1.32)),
        r_pole,
        r_pole,
        segments=32,
        cap_bottom=False,
        cap_top=False,
    )

    # Upper accent collar joint
    add_cylinder(
        bm,
        Vector((0, 0, 1.305)),
        Vector((0, 0, 1.32)),
        r_pole * 1.3,
        r_pole * 1.3,
        segments=32,
        cap_bottom=True,
        cap_top=True,
    )

    # Lamp Socket Housing (Z=1.32 to Z=1.38)
    r_socket = 0.018
    add_cylinder(
        bm,
        Vector((0, 0, 1.32)),
        Vector((0, 0, 1.38)),
        r_socket,
        r_socket,
        segments=32,
        cap_bottom=True,
        cap_top=True,
    )

    # Rotary switch stem and knob protruding sideways from socket
    add_cylinder(
        bm,
        Vector((r_socket - 0.002, 0, 1.35)),
        Vector((r_socket + 0.018, 0, 1.35)),
        0.0025,
        0.0025,
        segments=16,
    )
    add_cylinder(
        bm,
        Vector((r_socket + 0.018, 0, 1.35)),
        Vector((r_socket + 0.026, 0, 1.35)),
        0.007,
        0.007,
        segments=20,
    )

    # 5. HARP & BULB ASSEMBLY (Inside Shade)
    # Harp base ring
    add_cylinder(
        bm,
        Vector((0, 0, 1.33)),
        Vector((0, 0, 1.336)),
        0.022,
        0.022,
        segments=32,
        cap_bottom=True,
        cap_top=True,
    )

    # Curved wire harp legs (bowed outward around light bulb)
    harp_steps = 16
    for side in [-1, 1]:
        h_verts = []
        for s in range(harp_steps + 1):
            t = s / harp_steps
            z = 1.336 + t * (1.56 - 1.336)
            bow = 4.0 * t * (1.0 - t)
            x = side * (0.022 + bow * 0.04)
            h_verts.append(Vector((x, 0, z)))

        for s in range(harp_steps):
            add_cylinder(
                bm,
                h_verts[s],
                h_verts[s + 1],
                0.002,
                0.002,
                segments=8,
                cap_bottom=(s == 0),
                cap_top=(s == harp_steps - 1),
            )

    # Light Bulb (Base screw thread + bulb globe)
    add_cylinder(
        bm,
        Vector((0, 0, 1.38)),
        Vector((0, 0, 1.40)),
        0.013,
        0.013,
        segments=24,
    )

    # Bulb sphere geometry (Z=1.44, radius 0.03m)
    b_center = Vector((0, 0, 1.44))
    b_r = 0.030
    b_lat, b_lon = 16, 24
    b_grid = []
    for i in range(1, b_lat):
        phi = math.pi * i / b_lat
        z = b_center.z + b_r * math.cos(phi)
        r = b_r * math.sin(phi)
        row = []
        for j in range(b_lon):
            theta = 2.0 * math.pi * j / b_lon
            row.append(bm.verts.new((r * math.cos(theta), r * math.sin(theta), z)))
        b_grid.append(row)

    v_b_top = bm.verts.new((0, 0, b_center.z + b_r))
    v_b_bot = bm.verts.new((0, 0, b_center.z - b_r))

    for j in range(b_lon):
        nj = (j + 1) % b_lon
        bm.faces.new([v_b_top, b_grid[0][j], b_grid[0][nj]])
        bm.faces.new([v_b_bot, b_grid[-1][nj], b_grid[-1][j]])

    for i in range(b_lat - 2):
        for j in range(b_lon):
            nj = (j + 1) % b_lon
            bm.faces.new(
                [
                    b_grid[i][j],
                    b_grid[i + 1][j],
                    b_grid[i + 1][nj],
                    b_grid[i][nj],
                ]
            )

    # 6. TAPERED CONICAL FABRIC SHADE
    z_shade_bot = 1.28
    z_shade_top = 1.58
    r_shade_bot = 0.20
    r_shade_top = 0.135
    thickness = 0.003
    shade_seg = 64

    # Fabric shade wall geometry (double-sided shell with rim seams)
    v_outer_bot = []
    v_outer_top = []
    v_inner_bot = []
    v_inner_top = []

    for i in range(shade_seg):
        angle = 2.0 * math.pi * i / shade_seg
        ca, sa = math.cos(angle), math.sin(angle)

        vo_b = bm.verts.new((r_shade_bot * ca, r_shade_bot * sa, z_shade_bot))
        vo_t = bm.verts.new((r_shade_top * ca, r_shade_top * sa, z_shade_top))
        v_outer_bot.append(vo_b)
        v_outer_top.append(vo_t)

        vi_b = bm.verts.new(
            (
                (r_shade_bot - thickness) * ca,
                (r_shade_bot - thickness) * sa,
                z_shade_bot,
            )
        )
        vi_t = bm.verts.new(
            (
                (r_shade_top - thickness) * ca,
                (r_shade_top - thickness) * sa,
                z_shade_top,
            )
        )
        v_inner_bot.append(vi_b)
        v_inner_top.append(vi_t)

    for i in range(shade_seg):
        ni = (i + 1) % shade_seg
        # Outer surface
        bm.faces.new(
            [
                v_outer_bot[i],
                v_outer_bot[ni],
                v_outer_top[ni],
                v_outer_top[i],
            ]
        )
        # Inner surface
        bm.faces.new(
            [
                v_inner_bot[ni],
                v_inner_bot[i],
                v_inner_top[i],
                v_inner_top[ni],
            ]
        )
        # Bottom rim connecting face
        bm.faces.new(
            [
                v_outer_bot[i],
                v_inner_bot[i],
                v_inner_bot[ni],
                v_outer_bot[ni],
            ]
        )
        # Top rim connecting face
        bm.faces.new(
            [
                v_outer_top[ni],
                v_inner_top[ni],
                v_inner_top[i],
                v_outer_top[i],
            ]
        )

    # Rolled fabric trim rings at top and bottom shade edges
    add_torus(
        bm,
        Vector((0, 0, z_shade_bot)),
        r_shade_bot - thickness * 0.5,
        0.0035,
        major_segments=shade_seg,
        minor_segments=10,
    )
    add_torus(
        bm,
        Vector((0, 0, z_shade_top)),
        r_shade_top - thickness * 0.5,
        0.0035,
        major_segments=shade_seg,
        minor_segments=10,
    )

    # Spider assembly at top of shade (central ring, finial cap, 3 radial spokes)
    add_cylinder(
        bm,
        Vector((0, 0, 1.555)),
        Vector((0, 0, 1.565)),
        0.014,
        0.014,
        segments=24,
        cap_bottom=True,
        cap_top=True,
    )
    add_cylinder(
        bm,
        Vector((0, 0, 1.565)),
        Vector((0, 0, 1.585)),
        0.008,
        0.006,
        segments=20,
        cap_bottom=False,
        cap_top=True,
    )

    for k in range(3):
        a_sp = k * (2 * math.pi / 3) + math.pi / 6
        arm_start = Vector((0.012 * math.cos(a_sp), 0.012 * math.sin(a_sp), 1.56))
        arm_end = Vector(
            (
                (r_shade_top - thickness) * math.cos(a_sp),
                (r_shade_top - thickness) * math.sin(a_sp),
                1.56,
            )
        )
        add_cylinder(
            bm,
            arm_start,
            arm_end,
            0.002,
            0.002,
            segments=8,
            cap_bottom=True,
            cap_top=True,
        )

    # Write bmesh geometry to mesh
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading
    bpy.ops.object.shade_smooth()


create_floor_lamp()
