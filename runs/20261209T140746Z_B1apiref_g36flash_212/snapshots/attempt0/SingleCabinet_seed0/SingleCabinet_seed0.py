import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def add_box(
    bm, center, size, rot=Euler((0, 0, 0)), matrix=None, select_faces=False
):
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    verts = [
        Vector((-dx, -dy, -dz)),
        Vector((dx, -dy, -dz)),
        Vector((dx, dy, -dz)),
        Vector((-dx, dy, -dz)),
        Vector((-dx, -dy, dz)),
        Vector((dx, -dy, dz)),
        Vector((dx, dy, dz)),
        Vector((-dx, dy, dz)),
    ]

    rot_mat = rot.to_matrix().to_4x4() if matrix is None else matrix
    trans_mat = Matrix.Translation(center)
    mat = trans_mat @ rot_mat

    bm_verts = [bm.verts.new(mat @ v) for v in verts]

    face_indices = [
        (0, 1, 2, 3),  # Bottom
        (4, 7, 6, 5),  # Top
        (0, 4, 5, 1),  # Front
        (1, 5, 6, 2),  # Right
        (2, 6, 7, 3),  # Back
        (3, 7, 4, 0),  # Left
    ]

    bm_faces = []
    for idxs in face_indices:
        f = bm.faces.new([bm_verts[i] for i in idxs])
        bm_faces.append(f)

    return bm_verts, bm_faces


def create_cylinder_bmesh(
    bm,
    radius,
    height,
    segments=16,
    matrix=Matrix.Identity(4),
    cap_top=True,
    cap_bottom=True,
):
    top_verts = []
    bot_verts = []
    half_h = height / 2.0

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        bot_verts.append(bm.verts.new(matrix @ Vector((x, y, -half_h))))
        top_verts.append(bm.verts.new(matrix @ Vector((x, y, half_h))))

    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new(
            [
                bot_verts[i],
                bot_verts[i_next],
                top_verts[i_next],
                top_verts[i],
            ]
        )

    if cap_bottom:
        bm.faces.new(reversed(bot_verts))
    if cap_top:
        bm.faces.new(top_verts)


def create_raised_panel(
    bm, x_min, x_max, z_min, z_max, y_back, y_front, margin=0.030, bevel_depth=0.008
):
    rx_min = x_min + margin
    rx_max = x_max - margin
    rz_min = z_min + margin
    rz_max = z_max - margin

    y_raised = y_front
    y_recess = y_front - bevel_depth

    # Outer frame boundary vertices at y_recess
    v_o_bl = bm.verts.new(Vector((x_min, y_recess, z_min)))
    v_o_br = bm.verts.new(Vector((x_max, y_recess, z_min)))
    v_o_tr = bm.verts.new(Vector((x_max, y_recess, z_max)))
    v_o_tl = bm.verts.new(Vector((x_min, y_recess, z_max)))

    # Inner raised vertices at y_raised
    v_i_bl = bm.verts.new(Vector((rx_min, y_raised, rz_min)))
    v_i_br = bm.verts.new(Vector((rx_max, y_raised, rz_min)))
    v_i_tr = bm.verts.new(Vector((rx_max, y_raised, rz_max)))
    v_i_tl = bm.verts.new(Vector((rx_min, y_raised, rz_max)))

    # Center face of raised field
    bm.faces.new([v_i_bl, v_i_br, v_i_tr, v_i_tl])

    # Beveled slope faces connecting inner to outer
    bm.faces.new([v_o_bl, v_o_br, v_i_br, v_i_bl])
    bm.faces.new([v_o_br, v_o_tr, v_i_tr, v_i_br])
    bm.faces.new([v_o_tr, v_o_tl, v_i_tl, v_i_tr])
    bm.faces.new([v_o_tl, v_o_bl, v_i_bl, v_i_tl])

    # Back face of panel
    v_b_bl = bm.verts.new(Vector((x_min, y_back, z_min)))
    v_b_br = bm.verts.new(Vector((x_max, y_back, z_min)))
    v_b_tr = bm.verts.new(Vector((x_max, y_back, z_max)))
    v_b_tl = bm.verts.new(Vector((x_min, y_back, z_max)))

    bm.faces.new([v_b_br, v_b_bl, v_b_tl, v_b_tr])

    # Side faces closing panel thickness
    bm.faces.new([v_b_bl, v_o_bl, v_o_tl, v_b_tl])
    bm.faces.new([v_o_br, v_b_br, v_b_tr, v_o_tr])
    bm.faces.new([v_b_bl, v_b_br, v_o_br, v_o_bl])
    bm.faces.new([v_o_tl, v_o_tr, v_b_tr, v_b_tl])


def create_carcase(bm):
    # Left side panel
    add_box(bm, (-0.25, 0.0, 0.89), (0.02, 0.42, 1.62))
    # Right side panel
    add_box(bm, (0.25, 0.0, 0.89), (0.02, 0.42, 1.62))
    # Top carcase panel
    add_box(bm, (0.0, 0.0, 1.69), (0.48, 0.42, 0.02))
    # Bottom carcase panel
    add_box(bm, (0.0, 0.0, 0.09), (0.48, 0.42, 0.02))
    # Back panel
    add_box(bm, (0.0, -0.205, 0.89), (0.50, 0.01, 1.60))

    # Interior shelves
    for sz in [0.48, 0.88, 1.28]:
        add_box(bm, (0.0, 0.005, sz), (0.478, 0.39, 0.018))


def create_base_plinth(bm):
    # Plinth cap molding
    cap_layers = [
        (0.070, 0.260, -0.215, 0.210),
        (0.078, 0.270, -0.215, 0.220),
        (0.088, 0.265, -0.215, 0.215),
    ]
    ring_verts = []
    for z, xw, y0, y1 in cap_layers:
        v0 = bm.verts.new(Vector((-xw, y0, z)))
        v1 = bm.verts.new(Vector((xw, y0, z)))
        v2 = bm.verts.new(Vector((xw, y1, z)))
        v3 = bm.verts.new(Vector((-xw, y1, z)))
        ring_verts.append([v0, v1, v2, v3])

    for i in range(len(cap_layers) - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(4):
            j_next = (j + 1) % 4
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.faces.new(reversed(ring_verts[0]))
    bm.faces.new(ring_verts[-1])

    # Corner bracket feet
    feet_pos = [
        (-0.235, 0.185),
        (0.235, 0.185),
        (0.235, -0.185),
        (-0.235, -0.185),
    ]
    for fx, fy in feet_pos:
        add_box(bm, (fx, fy, 0.035), (0.05, 0.05, 0.07))

    # Front arched apron
    num_sub = 16
    front_verts_bot = []
    front_verts_top = []
    back_verts_bot = []
    back_verts_top = []

    for i in range(num_sub + 1):
        t = i / num_sub
        x = -0.21 + t * 0.42
        arch_z = 0.038 * math.sin(t * math.pi)
        front_verts_bot.append(bm.verts.new(Vector((x, 0.208, arch_z))))
        front_verts_top.append(bm.verts.new(Vector((x, 0.208, 0.07))))
        back_verts_bot.append(bm.verts.new(Vector((x, 0.193, arch_z))))
        back_verts_top.append(bm.verts.new(Vector((x, 0.193, 0.07))))

    for i in range(num_sub):
        bm.faces.new(
            [
                front_verts_bot[i],
                front_verts_bot[i + 1],
                front_verts_top[i + 1],
                front_verts_top[i],
            ]
        )
        bm.faces.new(
            [
                back_verts_bot[i + 1],
                back_verts_bot[i],
                back_verts_top[i],
                back_verts_top[i + 1],
            ]
        )
        bm.faces.new(
            [
                front_verts_bot[i],
                back_verts_bot[i],
                back_verts_bot[i + 1],
                front_verts_bot[i + 1],
            ]
        )

    # Side arched aprons
    for side_x in [-0.24, 0.24]:
        sign = 1 if side_x > 0 else -1
        s_front_bot = []
        s_front_top = []
        s_back_bot = []
        s_back_top = []

        for i in range(num_sub + 1):
            t = i / num_sub
            y = -0.16 + t * 0.32
            arch_z = 0.03 * math.sin(t * math.pi)
            x_outer = side_x
            x_inner = side_x - sign * 0.015
            s_front_bot.append(bm.verts.new(Vector((x_outer, y, arch_z))))
            s_front_top.append(bm.verts.new(Vector((x_outer, y, 0.07))))
            s_back_bot.append(bm.verts.new(Vector((x_inner, y, arch_z))))
            s_back_top.append(bm.verts.new(Vector((x_inner, y, 0.07))))

        for i in range(num_sub):
            if sign > 0:
                bm.faces.new(
                    [
                        s_front_bot[i],
                        s_front_bot[i + 1],
                        s_front_top[i + 1],
                        s_front_top[i],
                    ]
                )
                bm.faces.new(
                    [
                        s_back_bot[i + 1],
                        s_back_bot[i],
                        s_back_top[i],
                        s_back_top[i + 1],
                    ]
                )
            else:
                bm.faces.new(
                    [
                        s_front_bot[i + 1],
                        s_front_bot[i],
                        s_front_top[i],
                        s_front_top[i + 1],
                    ]
                )
                bm.faces.new(
                    [
                        s_back_bot[i],
                        s_back_bot[i + 1],
                        s_back_top[i + 1],
                        s_back_top[i],
                    ]
                )

            bm.faces.new(
                [
                    s_front_bot[i],
                    s_back_bot[i],
                    s_back_bot[i + 1],
                    s_front_bot[i + 1],
                ]
            )


def create_crown_molding(bm):
    layers = [
        (1.700, 0.265, -0.215, 0.215),
        (1.712, 0.270, -0.215, 0.220),
        (1.735, 0.285, -0.215, 0.235),
        (1.765, 0.298, -0.215, 0.248),
        (1.790, 0.302, -0.215, 0.252),
    ]

    ring_verts = []
    for z, xw, y0, y1 in layers:
        v0 = bm.verts.new(Vector((-xw, y0, z)))
        v1 = bm.verts.new(Vector((xw, y0, z)))
        v2 = bm.verts.new(Vector((xw, y1, z)))
        v3 = bm.verts.new(Vector((-xw, y1, z)))
        ring_verts.append([v0, v1, v2, v3])

    for i in range(len(layers) - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(4):
            j_next = (j + 1) % 4
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.faces.new(reversed(ring_verts[0]))
    bm.faces.new(ring_verts[-1])


def create_door(bm):
    # Door Outer Frame
    # Left stile
    add_box(bm, (-0.210, 0.223, 0.890), (0.070, 0.022, 1.590))
    # Right stile
    add_box(bm, (0.210, 0.223, 0.890), (0.070, 0.022, 1.590))
    # Top rail
    add_box(bm, (0.0, 0.223, 1.650), (0.350, 0.022, 0.070))
    # Bottom rail
    add_box(bm, (0.0, 0.223, 0.130), (0.350, 0.022, 0.070))
    # Mid rail
    add_box(bm, (0.0, 0.223, 0.880), (0.350, 0.022, 0.080))

    # Upper Raised Panel
    create_raised_panel(
        bm,
        x_min=-0.175,
        x_max=0.175,
        z_min=0.920,
        z_max=1.615,
        y_back=0.214,
        y_front=0.232,
        margin=0.030,
        bevel_depth=0.008,
    )

    # Lower Raised Panel
    create_raised_panel(
        bm,
        x_min=-0.175,
        x_max=0.175,
        z_min=0.165,
        z_max=0.840,
        y_back=0.214,
        y_front=0.232,
        margin=0.030,
        bevel_depth=0.008,
    )


def create_handle(bm):
    hx = 0.185
    hy_base = 0.234
    hz_center = 0.90

    # Backplate
    add_box(bm, (hx, hy_base + 0.002, hz_center), (0.022, 0.004, 0.18))

    # Screw heads on backplate
    for sz in [hz_center - 0.075, hz_center + 0.075]:
        screw_mat = Matrix.Translation(
            Vector((hx, hy_base + 0.0045, sz))
        ) @ Euler((math.radians(90), 0, 0)).to_matrix().to_4x4()
        create_cylinder_bmesh(
            bm, radius=0.003, height=0.002, segments=10, matrix=screw_mat
        )

    # Mounting posts
    for pz in [hz_center - 0.055, hz_center + 0.055]:
        post_mat = Matrix.Translation(
            Vector((hx, hy_base + 0.014, pz))
        ) @ Euler((math.radians(90), 0, 0)).to_matrix().to_4x4()
        create_cylinder_bmesh(
            bm, radius=0.0055, height=0.020, segments=12, matrix=post_mat
        )

    # D-pull main vertical bar
    bar_mat = Matrix.Translation(Vector((hx, hy_base + 0.026, hz_center)))
    create_cylinder_bmesh(
        bm, radius=0.0065, height=0.15, segments=14, matrix=bar_mat
    )

    # Decorative finial tips on bar
    for pz in [hz_center - 0.075, hz_center + 0.075]:
        ball_mat = Matrix.Translation(Vector((hx, hy_base + 0.026, pz)))
        create_cylinder_bmesh(
            bm, radius=0.0085, height=0.012, segments=12, matrix=ball_mat
        )


def create_hinges(bm):
    z_hinges = [0.30, 0.89, 1.48]
    for hz in z_hinges:
        mat_pin = Matrix.Translation(Vector((-0.246, 0.216, hz)))
        create_cylinder_bmesh(
            bm, radius=0.0045, height=0.045, segments=12, matrix=mat_pin
        )
        add_box(bm, (-0.246, 0.212, hz), (0.012, 0.008, 0.035))


def main():
    clear_scene()

    mesh = bpy.data.meshes.new("CabinetMesh")
    obj = bpy.data.objects.new("Cabinet", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    # Construct geometry parts
    create_carcase(bm)
    create_base_plinth(bm)
    create_crown_molding(bm)
    create_door(bm)
    create_handle(bm)
    create_hinges(bm)

    # Clean topology
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Apply subtle bevel modifier for realistic wood edges
    bevel_mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2
    bevel_mod.limit_method = "ANGLE"
    bevel_mod.angle_limit = math.radians(35)

    # Shade smooth
    bpy.ops.object.shade_smooth()


if __name__ == "__main__":
    main()
