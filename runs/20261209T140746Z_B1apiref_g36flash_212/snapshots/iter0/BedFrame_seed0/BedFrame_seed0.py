import math
import bmesh
import bpy


def reset_scene():
    """Clears the default scene and resets cursor position without using operators."""
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def add_box(bm, x0, x1, y0, y1, z0, z1):
    """Adds an axis-aligned box to the bmesh."""
    v = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    faces = [
        bm.faces.new((v[0], v[3], v[2], v[1])),
        bm.faces.new((v[4], v[5], v[6], v[7])),
        bm.faces.new((v[0], v[1], v[5], v[4])),
        bm.faces.new((v[1], v[2], v[6], v[5])),
        bm.faces.new((v[2], v[3], v[7], v[6])),
        bm.faces.new((v[3], v[0], v[4], v[7])),
    ]
    return v, faces


def add_tapered_box(bm, cx, cy, z0, z1, w0, d0, w1, d1):
    """Adds a box tapering from bottom size (w0, d0) to top size (w1, d1)."""
    hw0, hd0 = w0 / 2.0, d0 / 2.0
    hw1, hd1 = w1 / 2.0, d1 / 2.0
    v = [
        bm.verts.new((cx - hw0, cy - hd0, z0)),
        bm.verts.new((cx + hw0, cy - hd0, z0)),
        bm.verts.new((cx + hw0, cy + hd0, z0)),
        bm.verts.new((cx - hw0, cy + hd0, z0)),
        bm.verts.new((cx - hw1, cy - hd1, z1)),
        bm.verts.new((cx + hw1, cy - hd1, z1)),
        bm.verts.new((cx + hw1, cy + hd1, z1)),
        bm.verts.new((cx - hw1, cy + hd1, z1)),
    ]
    faces = [
        bm.faces.new((v[0], v[3], v[2], v[1])),
        bm.faces.new((v[4], v[5], v[6], v[7])),
        bm.faces.new((v[0], v[1], v[5], v[4])),
        bm.faces.new((v[1], v[2], v[6], v[5])),
        bm.faces.new((v[2], v[3], v[7], v[6])),
        bm.faces.new((v[3], v[0], v[4], v[7])),
    ]
    return v, faces


def add_cylinder(bm, cx, cy, z0, z1, r0, r1=None, segments=16, smooth=True):
    """Adds a vertical cylinder with optional smooth shading."""
    if r1 is None:
        r1 = r0
    bot_v, top_v = [], []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        bot_v.append(bm.verts.new((cx + r0 * ca, cy + r0 * sa, z0)))
        top_v.append(bm.verts.new((cx + r1 * ca, cy + r1 * sa, z1)))

    faces = []
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
        f.smooth = smooth
        faces.append(f)

    f_bot = bm.faces.new(reversed(bot_v))
    f_top = bm.faces.new(top_v)
    f_bot.smooth = False
    f_top.smooth = False
    faces.extend([f_bot, f_top])
    return faces


def add_recessed_panel(
    bm, x0, x1, z0, z1, y_center, thickness, y_dir=1.0, add_diamond=True
):
    """Adds molded inset panel detailing onto a board face."""
    frame_w = 0.04
    px0, px1 = x0 + frame_w, x1 - frame_w
    pz0, pz1 = z0 + frame_w, z1 - frame_w
    if px1 <= px0 or pz1 <= pz0:
        return

    y_front = y_center + (thickness / 2.0) * y_dir
    y_recess = y_front - 0.012 * y_dir

    bevel_m = 0.014
    bx0, bx1 = px0 + bevel_m, px1 - bevel_m
    bz0, bz1 = pz0 + bevel_m, pz1 - bevel_m

    y_raised = y_recess + 0.007 * y_dir
    center_m = 0.025
    cx0, cx1 = bx0 + center_m, bx1 - center_m
    cz0, cz1 = bz0 + center_m, bz1 - center_m

    # Outer frame to recessed transition
    v_front = [
        bm.verts.new((px0, y_front, pz0)),
        bm.verts.new((px1, y_front, pz0)),
        bm.verts.new((px1, y_front, pz1)),
        bm.verts.new((px0, y_front, pz1)),
    ]
    v_rec = [
        bm.verts.new((px0, y_recess, pz0)),
        bm.verts.new((px1, y_recess, pz0)),
        bm.verts.new((px1, y_recess, pz1)),
        bm.verts.new((px0, y_recess, pz1)),
    ]

    if y_dir < 0:
        bm.faces.new((v_front[0], v_rec[0], v_rec[1], v_front[1]))
        bm.faces.new((v_front[1], v_rec[1], v_rec[2], v_front[2]))
        bm.faces.new((v_front[2], v_rec[2], v_rec[3], v_front[3]))
        bm.faces.new((v_front[3], v_rec[3], v_rec[0], v_front[0]))
    else:
        bm.faces.new((v_front[0], v_front[1], v_rec[1], v_rec[0]))
        bm.faces.new((v_front[1], v_front[2], v_rec[2], v_rec[1]))
        bm.faces.new((v_front[2], v_front[3], v_rec[3], v_rec[2]))
        bm.faces.new((v_front[3], v_front[0], v_rec[0], v_rec[3]))

    if cx1 > cx0 and cz1 > cz0:
        v_r_base = [
            bm.verts.new((bx0, y_recess, bz0)),
            bm.verts.new((bx1, y_recess, bz0)),
            bm.verts.new((bx1, y_recess, bz1)),
            bm.verts.new((bx0, y_recess, bz1)),
        ]
        v_r_top = [
            bm.verts.new((cx0, y_raised, cz0)),
            bm.verts.new((cx1, y_raised, cz0)),
            bm.verts.new((cx1, y_raised, cz1)),
            bm.verts.new((cx0, y_raised, cz1)),
        ]

        if y_dir < 0:
            bm.faces.new((v_rec[0], v_r_base[0], v_r_base[1], v_rec[1]))
            bm.faces.new((v_rec[1], v_r_base[1], v_r_base[2], v_rec[2]))
            bm.faces.new((v_rec[2], v_r_base[2], v_r_base[3], v_rec[3]))
            bm.faces.new((v_rec[3], v_r_base[3], v_r_base[0], v_rec[0]))

            bm.faces.new((v_r_base[0], v_r_top[0], v_r_top[1], v_r_base[1]))
            bm.faces.new((v_r_base[1], v_r_top[1], v_r_top[2], v_r_base[2]))
            bm.faces.new((v_r_base[2], v_r_top[2], v_r_top[3], v_r_base[3]))
            bm.faces.new((v_r_base[3], v_r_top[3], v_r_top[0], v_r_base[0]))

            bm.faces.new((v_r_top[0], v_r_top[3], v_r_top[2], v_r_top[1]))
        else:
            bm.faces.new((v_rec[0], v_rec[1], v_r_base[1], v_r_base[0]))
            bm.faces.new((v_rec[1], v_rec[2], v_r_base[2], v_r_base[1]))
            bm.faces.new((v_rec[2], v_rec[3], v_r_base[3], v_r_base[2]))
            bm.faces.new((v_rec[3], v_rec[0], v_r_base[0], v_r_base[3]))

            bm.faces.new((v_r_base[0], v_r_base[1], v_r_top[1], v_r_top[0]))
            bm.faces.new((v_r_base[1], v_r_base[2], v_r_top[2], v_r_top[1]))
            bm.faces.new((v_r_base[2], v_r_base[3], v_r_top[3], v_r_top[2]))
            bm.faces.new((v_r_base[3], v_r_base[0], v_r_top[0], v_r_top[3]))

            bm.faces.new((v_r_top[0], v_r_top[1], v_r_top[2], v_r_top[3]))

        # Optional center diamond carved accent motif
        if add_diamond:
            mid_x, mid_z = (cx0 + cx1) * 0.5, (cz0 + cz1) * 0.5
            d_sz = min(cx1 - cx0, cz1 - cz0) * 0.22
            y_dia = y_raised + 0.005 * y_dir
            v_d = [
                bm.verts.new((mid_x, y_dia, mid_z + d_sz)),
                bm.verts.new((mid_x + d_sz, y_dia, mid_z)),
                bm.verts.new((mid_x, y_dia, mid_z - d_sz)),
                bm.verts.new((mid_x - d_sz, y_dia, mid_z)),
            ]
            v_dc = bm.verts.new((mid_x, y_dia + 0.004 * y_dir, mid_z))
            if y_dir < 0:
                bm.faces.new((v_d[0], v_dc, v_d[1]))
                bm.faces.new((v_d[1], v_dc, v_d[2]))
                bm.faces.new((v_d[2], v_dc, v_d[3]))
                bm.faces.new((v_d[3], v_dc, v_d[0]))
            else:
                bm.faces.new((v_d[0], v_d[1], v_dc))
                bm.faces.new((v_d[1], v_d[2], v_dc))
                bm.faces.new((v_d[2], v_d[3], v_dc))
                bm.faces.new((v_d[3], v_d[0], v_dc))
    else:
        if y_dir < 0:
            bm.faces.new((v_rec[0], v_rec[3], v_rec[2], v_rec[1]))
        else:
            bm.faces.new((v_rec[0], v_rec[1], v_rec[2], v_rec[3]))


def add_molded_crown(
    bm, x0, x1, y_center, z_start, height, depth, is_headboard=True
):
    """Extrudes a decorative crown molding profile along X."""
    half_d = depth / 2.0
    if is_headboard:
        rel_pts = [
            (-half_d, 0.0),
            (half_d, 0.0),
            (half_d + 0.008, height * 0.15),
            (half_d + 0.016, height * 0.42),
            (half_d + 0.012, height * 0.70),
            (half_d + 0.020, height * 0.88),
            (half_d + 0.012, height * 1.00),
            (-half_d - 0.006, height * 1.00),
            (-half_d, height * 0.82),
        ]
    else:
        rel_pts = [
            (-half_d, 0.0),
            (half_d, 0.0),
            (half_d + 0.006, height * 0.35),
            (half_d + 0.008, height * 0.70),
            (half_d + 0.004, height * 1.00),
            (-half_d - 0.004, height * 1.00),
            (-half_d - 0.008, height * 0.70),
            (-half_d - 0.006, height * 0.35),
        ]

    vx0 = [bm.verts.new((x0, y_center + dy, z_start + dz)) for dy, dz in rel_pts]
    vx1 = [bm.verts.new((x1, y_center + dy, z_start + dz)) for dy, dz in rel_pts]

    n_pts = len(rel_pts)
    for i in range(n_pts):
        ni = (i + 1) % n_pts
        bm.faces.new((vx0[i], vx1[i], vx1[ni], vx0[ni]))

    bm.faces.new(reversed(vx0))
    bm.faces.new(vx1)


def build_bed_frame():
    reset_scene()
    bm = bmesh.new()

    # Overall Dimensions
    bed_w = 1.60  # Width (X)
    bed_l = 2.06  # Length (Y)
    post_w = 0.08  # Corner post width
    head_z = 1.35  # Headboard total height
    foot_z = 0.62  # Footboard total height
    rail_top_z = 0.35  # Side rail top height
    rail_h = 0.15  # Side rail height
    leg_taper_z = 0.22  # Height where leg finishes taper
    ferrule_h = 0.06  # Metal accent leg ferrule height

    hx = bed_w / 2.0 - post_w / 2.0
    hy = bed_l / 2.0 - post_w / 2.0

    post_positions = [
        (-hx, -hy, foot_z),  # Front Left
        (hx, -hy, foot_z),  # Front Right
        (-hx, hy, head_z),  # Rear Left
        (hx, hy, head_z),  # Rear Right
    ]

    # --- 1. FOUR CORNER LEGS WITH METALLIC ACCENTS ---
    for px, py, p_top_z in post_positions:
        # Metallic Brass Ferrule (Bottom cap)
        add_cylinder(
            bm,
            px,
            py,
            z0=0.0,
            z1=ferrule_h,
            r0=0.033,
            r1=0.035,
            segments=16,
            smooth=True,
        )
        # Ferrule Lip Ring
        add_cylinder(
            bm,
            px,
            py,
            z0=ferrule_h - 0.008,
            z1=ferrule_h,
            r0=0.037,
            r1=0.037,
            segments=16,
            smooth=True,
        )

        # Tapered Wooden Leg
        add_tapered_box(
            bm,
            px,
            py,
            z0=ferrule_h,
            z1=leg_taper_z,
            w0=0.054,
            d0=0.054,
            w1=post_w,
            d1=post_w,
        )

        # Main Square Post Shaft
        add_box(
            bm,
            px - post_w / 2.0,
            px + post_w / 2.0,
            py - post_w / 2.0,
            py + post_w / 2.0,
            z0=leg_taper_z,
            z1=p_top_z - 0.04,
        )

        # Decorative Post Finial Top Cap
        cap_z = p_top_z - 0.04
        add_box(
            bm,
            px - (post_w / 2.0 + 0.005),
            px + (post_w / 2.0 + 0.005),
            py - (post_w / 2.0 + 0.005),
            py + (post_w / 2.0 + 0.005),
            z0=cap_z,
            z1=cap_z + 0.015,
        )
        add_tapered_box(
            bm,
            px,
            py,
            z0=cap_z + 0.015,
            z1=p_top_z,
            w0=post_w + 0.01,
            d0=post_w + 0.01,
            w1=0.02,
            d1=0.02,
        )

    # --- 2. TALL DECORATIVE HEADBOARD ASSEMBLY ---
    hb_x0 = -hx + post_w / 2.0
    hb_x1 = hx - post_w / 2.0
    hb_thick = 0.044
    hb_z0 = rail_top_z - 0.02
    hb_z1 = head_z - 0.12

    # Headboard Main Frame Board
    add_box(
        bm,
        hb_x0,
        hb_x1,
        hy - hb_thick / 2.0,
        hy + hb_thick / 2.0,
        hb_z0,
        hb_z1,
    )

    # 3 Recessed Molded Panels on Headboard
    num_panels = 3
    total_w = hb_x1 - hb_x0
    stile_w = 0.045
    panel_w = (total_w - (num_panels + 1) * stile_w) / num_panels

    for i in range(num_panels):
        px0 = hb_x0 + stile_w + i * (panel_w + stile_w)
        px1 = px0 + panel_w
        # Front Molded Panel
        add_recessed_panel(
            bm,
            px0,
            px1,
            hb_z0 + 0.02,
            hb_z1 - 0.02,
            hy,
            hb_thick,
            y_dir=-1.0,
            add_diamond=True,
        )
        # Rear Molded Panel
        add_recessed_panel(
            bm,
            px0,
            px1,
            hb_z0 + 0.02,
            hb_z1 - 0.02,
            hy,
            hb_thick,
            y_dir=1.0,
            add_diamond=False,
        )

    # Headboard Top Crown Molding
    add_molded_crown(
        bm,
        hb_x0 - 0.01,
        hb_x1 + 0.01,
        hy,
        hb_z1,
        height=0.08,
        depth=hb_thick,
        is_headboard=True,
    )

    # --- 3. SHORTER FOOTBOARD ASSEMBLY ---
    fb_z0 = leg_taper_z
    fb_z1 = foot_z - 0.07

    # Footboard Main Frame Board
    add_box(
        bm,
        hb_x0,
        hb_x1,
        -hy - hb_thick / 2.0,
        -hy + hb_thick / 2.0,
        fb_z0,
        fb_z1,
    )

    # 3 Recessed Panels on Footboard Front
    for i in range(num_panels):
        px0 = hb_x0 + stile_w + i * (panel_w + stile_w)
        px1 = px0 + panel_w
        add_recessed_panel(
            bm,
            px0,
            px1,
            fb_z0 + 0.015,
            fb_z1 - 0.015,
            -hy,
            hb_thick,
            y_dir=-1.0,
            add_diamond=False,
        )

    # Footboard Top Cap Molding
    add_molded_crown(
        bm,
        hb_x0 - 0.005,
        hb_x1 + 0.005,
        -hy,
        fb_z1,
        height=0.05,
        depth=hb_thick,
        is_headboard=False,
    )

    # --- 4. SIDE RAILS & CORNER BRACKET ACCENTS ---
    rail_w = 0.035
    rail_y0 = -hy + post_w / 2.0
    rail_y1 = hy - post_w / 2.0
    rail_z0 = rail_top_z - rail_h

    # Left & Right Wooden Side Rails
    for side_x in [-hx, hx]:
        rx0 = (
            side_x - rail_w / 2.0
            if side_x < 0
            else side_x - rail_w / 2.0 + 0.005
        )
        rx1 = rx0 + rail_w
        add_box(bm, rx0, rx1, rail_y0, rail_y1, rail_z0, rail_top_z)

        # Outer decorative bevel trim strip along rail
        trim_x = rx0 - 0.003 if side_x < 0 else rx1 + 0.003
        add_box(
            bm,
            trim_x - 0.002,
            trim_x + 0.002,
            rail_y0,
            rail_y1,
            rail_z0 + 0.04,
            rail_z0 + 0.06,
        )

        # Slat Support Cleats (L-ledges on inner side of rails)
        cleat_x0 = rx1 if side_x < 0 else rx0 - 0.03
        cleat_x1 = cleat_x0 + 0.03
        add_box(
            bm,
            cleat_x0,
            cleat_x1,
            rail_y0,
            rail_y1,
            rail_z0 + 0.02,
            rail_z0 + 0.05,
        )

    # Metallic Joint Accent Brackets (at 4 rail-to-post corner joints)
    for side_x in [-hx, hx]:
        for end_y in [rail_y0, rail_y1]:
            b_dir_y = 1.0 if end_y == rail_y0 else -1.0
            bx_center = side_x + (0.041 if side_x < 0 else -0.041)

            # Metal bracket plate
            add_box(
                bm,
                bx_center - 0.003,
                bx_center + 0.003,
                end_y,
                end_y + 0.06 * b_dir_y,
                rail_z0 + 0.02,
                rail_top_z - 0.02,
            )
            # Bolt head rivets on bracket
            for bz in [rail_z0 + 0.035, rail_top_z - 0.035]:
                add_cylinder(
                    bm,
                    cx=bx_center + (-0.005 if side_x < 0 else 0.005),
                    cy=end_y + 0.03 * b_dir_y,
                    z0=bz - 0.006,
                    z1=bz + 0.006,
                    r0=0.005,
                    segments=6,
                    smooth=False,
                )

    # --- 5. CENTER SUPPORT BEAM & FEET ---
    beam_w = 0.045
    beam_z0 = rail_z0 + 0.02
    beam_z1 = beam_z0 + 0.05
    add_box(
        bm,
        -beam_w / 2.0,
        beam_w / 2.0,
        rail_y0,
        rail_y1,
        beam_z0,
        beam_z1,
    )

    # Center Vertical Support Legs down to floor
    for leg_y in [-0.45, 0.45]:
        add_cylinder(
            bm,
            cx=0.0,
            cy=leg_y,
            z0=0.03,
            z1=beam_z0,
            r0=0.018,
            segments=12,
            smooth=True,
        )
        # Leg foot pad accent
        add_cylinder(
            bm,
            cx=0.0,
            cy=leg_y,
            z0=0.0,
            z1=0.03,
            r0=0.024,
            segments=12,
            smooth=True,
        )

    # --- 6. OPEN SLATTED SUPPORT STRUCTURE ---
    num_slats = 14
    slat_w = 0.065
    slat_thick = 0.018
    slat_z0 = beam_z1
    slat_z1 = slat_z0 + slat_thick
    slat_x0 = -hx + rail_w / 2.0 + 0.02
    slat_x1 = hx - rail_w / 2.0 - 0.02

    margin_y = 0.08
    usable_l = (rail_y1 - margin_y) - (rail_y0 + margin_y)
    slat_spacing = usable_l / (num_slats - 1)

    for i in range(num_slats):
        sy_center = (rail_y0 + margin_y) + i * slat_spacing
        add_box(
            bm,
            slat_x0,
            slat_x1,
            sy_center - slat_w / 2.0,
            sy_center + slat_w / 2.0,
            slat_z0,
            slat_z1,
        )

    # --- 7. FINAL MESH CONVERSION & CLEANUP ---
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Wooden_Bed_Frame_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Wooden_Bed_Frame", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj


if __name__ == "__main__":
    build_bed_frame()
