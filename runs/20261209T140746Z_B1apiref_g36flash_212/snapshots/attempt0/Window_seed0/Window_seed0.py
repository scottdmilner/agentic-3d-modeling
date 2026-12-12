import math
import bmesh
import bpy
from mathutils import Euler, Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)


def add_box(bm, center, size, rot_deg=(0, 0, 0), smooth=False):
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0

    corners = [
        Vector((-sx, -sy, -sz)),
        Vector((sx, -sy, -sz)),
        Vector((sx, sy, -sz)),
        Vector((-sx, sy, -sz)),
        Vector((-sx, -sy, sz)),
        Vector((sx, -sy, sz)),
        Vector((sx, sy, sz)),
        Vector((-sx, sy, sz)),
    ]

    rot = Euler(
        (
            math.radians(rot_deg[0]),
            math.radians(rot_deg[1]),
            math.radians(rot_deg[2]),
        ),
        "XYZ",
    ).to_matrix()

    new_verts = [bm.verts.new((rot @ c) + Vector((cx, cy, cz))) for c in corners]

    faces = [
        [new_verts[0], new_verts[1], new_verts[2], new_verts[3]],
        [new_verts[4], new_verts[7], new_verts[6], new_verts[5]],
        [new_verts[0], new_verts[4], new_verts[5], new_verts[1]],
        [new_verts[1], new_verts[5], new_verts[6], new_verts[2]],
        [new_verts[2], new_verts[6], new_verts[7], new_verts[3]],
        [new_verts[3], new_verts[7], new_verts[4], new_verts[0]],
    ]

    new_faces = []
    for f in faces:
        face = bm.faces.new(f)
        face.smooth = smooth
        new_faces.append(face)

    return new_verts, new_faces


def add_slat(bm, center, length, blade_width, thickness, tilt_deg):
    cx, cy, cz = center
    hl = length / 2.0
    hw = blade_width / 2.0
    ht = thickness / 2.0

    profile_2d = [
        (-hw, 0.0),
        (-hw + 0.004, ht),
        (0.0, ht * 1.15),
        (hw - 0.004, ht),
        (hw, 0.0),
        (hw - 0.004, -ht),
        (0.0, -ht * 1.15),
        (-hw + 0.004, -ht),
    ]

    rot_mat = Euler((math.radians(tilt_deg), 0, 0), "XYZ").to_matrix()

    verts_left = []
    verts_right = []

    for y_loc, z_loc in profile_2d:
        p_left = rot_mat @ Vector((0, y_loc, z_loc)) + Vector(
            (-hl + cx, cy, cz)
        )
        p_right = rot_mat @ Vector((0, y_loc, z_loc)) + Vector(
            (hl + cx, cy, cz)
        )

        verts_left.append(bm.verts.new(p_left))
        verts_right.append(bm.verts.new(p_right))

    n = len(profile_2d)
    for i in range(n):
        i_next = (i + 1) % n
        face = bm.faces.new(
            [
                verts_left[i],
                verts_right[i],
                verts_right[i_next],
                verts_left[i_next],
            ]
        )
        face.smooth = True

    f_left = bm.faces.new(verts_left[::-1])
    f_right = bm.faces.new(verts_right)
    f_left.smooth = False
    f_right.smooth = False


def add_cylinder(bm, center, radius, height, segments=12, axis="Z"):
    cx, cy, cz = center
    hh = height / 2.0

    bottom_verts = []
    top_verts = []

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle) * radius
        sin_a = math.sin(angle) * radius

        if axis == "Z":
            p_bot = Vector((cx + cos_a, cy + sin_a, cz - hh))
            p_top = Vector((cx + cos_a, cy + sin_a, cz + hh))
        elif axis == "X":
            p_bot = Vector((cx - hh, cy + cos_a, cz + sin_a))
            p_top = Vector((cx + hh, cy + cos_a, cz + sin_a))
        elif axis == "Y":
            p_bot = Vector((cx + cos_a, cy - hh, cz + sin_a))
            p_top = Vector((cx + cos_a, cy + hh, cz + sin_a))

        bottom_verts.append(bm.verts.new(p_bot))
        top_verts.append(bm.verts.new(p_top))

    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new(
            [
                bottom_verts[i],
                top_verts[i],
                top_verts[i_next],
                bottom_verts[i_next],
            ]
        )
        f.smooth = True

    f_bot = bm.faces.new(bottom_verts[::-1])
    f_top = bm.faces.new(top_verts)
    f_bot.smooth = False
    f_top.smooth = False


def build_window():
    clear_scene()

    bm = bmesh.new()

    # Overall Dimensions
    W_total = 2.8
    H_total = 1.6
    D_frame = 0.12

    # 1. Main Outer Window Sill (Bottom)
    add_box(bm, (0, 0.02, -H_total / 2 + 0.04), (W_total + 0.16, D_frame + 0.06, 0.08))
    # Upper sill step / slope profile
    add_box(bm, (0, 0.03, -H_total / 2 + 0.09), (W_total + 0.14, D_frame + 0.04, 0.02))
    # Sub-sill apron trim
    add_box(bm, (0, 0.01, -H_total / 2 - 0.04), (W_total + 0.10, 0.035, 0.08))

    # 2. Main Outer Header (Top)
    add_box(bm, (0, 0, H_total / 2 - 0.045), (W_total, D_frame, 0.09))
    # Top crown trim projection
    add_box(bm, (0, 0.01, H_total / 2 + 0.015), (W_total + 0.08, D_frame + 0.03, 0.03))

    # 3. Outer Side Jambs
    T_side = 0.08
    H_side = H_total - 0.17
    Z_side_center = 0.015
    add_box(bm, (-W_total / 2 + T_side / 2, 0, Z_side_center), (T_side, D_frame, H_side))
    add_box(bm, (W_total / 2 - T_side / 2, 0, Z_side_center), (T_side, D_frame, H_side))

    # 4. Exterior Trim / Casing along sides and top
    casing_depth = 0.025
    casing_width = 0.07
    add_box(
        bm,
        (0, D_frame / 2 + casing_depth / 2, H_total / 2 - 0.035),
        (W_total + 0.12, casing_depth, casing_width),
    )
    add_box(
        bm,
        (-W_total / 2 - casing_width / 2 + 0.03, D_frame / 2 + casing_depth / 2, Z_side_center),
        (casing_width, casing_depth, H_side + 0.09),
    )
    add_box(
        bm,
        (W_total / 2 + casing_width / 2 - 0.03, D_frame / 2 + casing_depth / 2, Z_side_center),
        (casing_width, casing_depth, H_side + 0.09),
    )

    # 5. Interior Mullions (3 vertical dividers splitting window into 4 panels)
    W_in = W_total - 2 * T_side
    N_panels = 4
    bay_width = W_in / N_panels
    mullion_w = 0.036
    mullion_d = D_frame * 0.85

    for i in range(1, N_panels):
        x_m = -W_in / 2 + i * bay_width
        add_box(bm, (x_m, 0, Z_side_center), (mullion_w, mullion_d, H_side))

    # 6. Panel Louver Sashes & Slats
    sash_d = 0.036
    sash_border = 0.042
    slat_spacing = 0.034
    slat_tilt = 26.0

    for p in range(N_panels):
        Xc = -W_in / 2 + (p + 0.5) * bay_width

        sash_w = bay_width - mullion_w * 0.4
        sash_h = H_side - 0.015

        # Sash stiles (vertical side frames)
        add_box(
            bm,
            (Xc - sash_w / 2 + sash_border / 2, 0, Z_side_center),
            (sash_border, sash_d, sash_h),
        )
        add_box(
            bm,
            (Xc + sash_w / 2 - sash_border / 2, 0, Z_side_center),
            (sash_border, sash_d, sash_h),
        )

        # Sash rails (top, bottom, and mid-rail)
        inner_sash_w = sash_w - 2 * sash_border
        add_box(
            bm,
            (Xc, 0, Z_side_center + sash_h / 2 - sash_border / 2),
            (inner_sash_w, sash_d, sash_border),
        )
        add_box(
            bm,
            (Xc, 0, Z_side_center - sash_h / 2 + sash_border / 2),
            (inner_sash_w, sash_d, sash_border),
        )
        # Mid divider rail
        add_box(
            bm,
            (Xc, 0, Z_side_center),
            (inner_sash_w, sash_d, 0.032),
        )

        # Louver Slats
        slat_len = inner_sash_w + 0.012
        blade_w = 0.046
        blade_t = 0.0045

        # Upper bay slats
        y_top_start = Z_side_center + 0.032 / 2 + slat_spacing / 2
        y_top_end = Z_side_center + sash_h / 2 - sash_border - slat_spacing / 2
        n_top_slats = int((y_top_end - y_top_start) / slat_spacing) + 1

        for k in range(n_top_slats):
            z_slat = y_top_start + k * slat_spacing
            if z_slat <= y_top_end:
                add_slat(
                    bm,
                    center=(Xc, 0, z_slat),
                    length=slat_len,
                    blade_width=blade_w,
                    thickness=blade_t,
                    tilt_deg=slat_tilt,
                )

        # Lower bay slats
        y_bot_start = Z_side_center - sash_h / 2 + sash_border + slat_spacing / 2
        y_bot_end = Z_side_center - 0.032 / 2 - slat_spacing / 2
        n_bot_slats = int((y_bot_end - y_bot_start) / slat_spacing) + 1

        for k in range(n_bot_slats):
            z_slat = y_bot_start + k * slat_spacing
            if z_slat <= y_bot_end:
                add_slat(
                    bm,
                    center=(Xc, 0, z_slat),
                    length=slat_len,
                    blade_width=blade_w,
                    thickness=blade_t,
                    tilt_deg=slat_tilt,
                )

        # 7. Central Tilt Rod per panel
        tilt_rod_r = 0.0055
        tilt_rod_y = sash_d / 2 + 0.012
        add_cylinder(
            bm,
            center=(Xc, tilt_rod_y, Z_side_center),
            radius=tilt_rod_r,
            height=sash_h - 0.04,
            segments=10,
            axis="Z",
        )

        # Connectors / staples joining tilt rod to slats
        for k in range(n_top_slats):
            z_slat = y_top_start + k * slat_spacing
            if z_slat <= y_top_end:
                add_cylinder(
                    bm,
                    center=(Xc, tilt_rod_y / 2, z_slat),
                    radius=0.0018,
                    height=tilt_rod_y,
                    segments=6,
                    axis="Y",
                )

        for k in range(n_bot_slats):
            z_slat = y_bot_start + k * slat_spacing
            if z_slat <= y_bot_end:
                add_cylinder(
                    bm,
                    center=(Xc, tilt_rod_y / 2, z_slat),
                    radius=0.0018,
                    height=tilt_rod_y,
                    segments=6,
                    axis="Y",
                )

        # Knob handle on bottom of tilt rod
        add_cylinder(
            bm,
            center=(Xc, tilt_rod_y, Z_side_center - sash_h / 2 + 0.03),
            radius=0.009,
            height=0.03,
            segments=12,
            axis="Z",
        )

        # Hinge hardware details on side of panel frame
        for hinge_z in [Z_side_center - sash_h * 0.38, Z_side_center + sash_h * 0.38]:
            add_box(
                bm,
                (Xc - sash_w / 2, 0, hinge_z),
                (0.008, 0.025, 0.045),
            )
            add_box(
                bm,
                (Xc + sash_w / 2, 0, hinge_z),
                (0.008, 0.025, 0.045),
            )

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("LouveredWindowMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LouveredWindow", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


build_window()