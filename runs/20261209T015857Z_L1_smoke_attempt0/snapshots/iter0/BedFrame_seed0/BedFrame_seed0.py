import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    """Creates an axis-aligned box in bmesh."""
    dx = x_max - x_min
    dy = y_max - y_min
    dz = z_max - z_min
    cx = (x_min + x_max) / 2.0
    cy = (y_min + y_max) / 2.0
    cz = (z_min + z_max) / 2.0

    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Scale(
        dx, 4, (1, 0, 0)
    ) @ Matrix.Scale(dy, 4, (0, 1, 0)) @ Matrix.Scale(dz, 4, (0, 0, 1))

    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    return res["verts"]


def create_cylinder(bm, radius, height, pos_center_base, segments=16):
    """Creates a cylinder with base at pos_center_base."""
    cx, cy, cz_base = pos_center_base
    cz = cz_base + height / 2.0
    mat = Matrix.Translation((cx, cy, cz))
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
        matrix=mat,
    )
    return res["verts"]


def create_tapered_cone(
    bm, radius_bottom, radius_top, height, pos_center_base, segments=16
):
    """Creates a tapered cone with base at pos_center_base."""
    cx, cy, cz_base = pos_center_base
    cz = cz_base + height / 2.0
    mat = Matrix.Translation((cx, cy, cz))
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius_bottom,
        radius2=radius_top,
        depth=height,
        matrix=mat,
    )
    return res["verts"]


def build_corner_leg_and_post(bm, x, y, total_height):
    """Builds a tapered leg with metallic ferrule accent and square post."""
    post_w = 0.08
    leg_trans_z = 0.25

    # 1. Metallic Ferrule Base Pad & Sleeve
    create_cylinder(bm, radius=0.022, height=0.005, pos_center_base=(x, y, 0.0))
    create_tapered_cone(
        bm,
        radius_bottom=0.024,
        radius_top=0.028,
        height=0.050,
        pos_center_base=(x, y, 0.005),
    )
    # Metallic Lip / Accent Ring
    create_cylinder(
        bm, radius=0.031, height=0.008, pos_center_base=(x, y, 0.055)
    )

    # 2. Tapered Wooden Leg
    create_tapered_cone(
        bm,
        radius_bottom=0.028,
        radius_top=0.038,
        height=leg_trans_z - 0.063,
        pos_center_base=(x, y, 0.063),
    )

    # 3. Upper Corner Post (Square section)
    create_box(
        bm,
        x - post_w / 2,
        x + post_w / 2,
        y - post_w / 2,
        y + post_w / 2,
        leg_trans_z,
        total_height,
    )


def build_paneled_board(
    bm, x_min, x_max, y_center, y_thick, z_min, z_max, is_headboard=True
):
    """Builds a main wooden board with recessed molded panel details."""
    # Main backing frame
    create_box(
        bm, x_min, x_max, y_center - y_thick / 2, y_center + y_thick / 2, z_min, z_max
    )

    w_total = x_max - x_min
    stile_w = 0.06
    rail_h = 0.10 if is_headboard else 0.06

    panel_z_min = z_min + rail_h
    panel_z_max = z_max - rail_h

    # 3 horizontal panel divisions
    p_width = (w_total - 4 * stile_w) / 3.0
    panel_x_bounds = []
    curr_x = x_min + stile_w
    for _ in range(3):
        panel_x_bounds.append((curr_x, curr_x + p_width))
        curr_x += p_width + stile_w

    faces_y = [y_center - y_thick / 2, y_center + y_thick / 2]

    for px_min, px_max in panel_x_bounds:
        for fy in faces_y:
            direction = -1.0 if fy < y_center else 1.0

            # Outer molded trim border
            trim_thick = 0.012
            trim_width = 0.035
            create_box(
                bm,
                px_min,
                px_max,
                fy,
                fy + direction * trim_thick,
                panel_z_min,
                panel_z_max,
            )

            # Inner stepped molding tier
            create_box(
                bm,
                px_min + trim_width / 2,
                px_max - trim_width / 2,
                fy + direction * (trim_thick * 0.4),
                fy + direction * (trim_thick * 1.4),
                panel_z_min + trim_width / 2,
                panel_z_max - trim_width / 2,
            )

            # Center recessed panel field
            create_box(
                bm,
                px_min + trim_width,
                px_max - trim_width,
                fy + direction * (trim_thick * 0.4),
                fy - direction * 0.008,
                panel_z_min + trim_width,
                panel_z_max - trim_width,
            )


def build_crown_molding(bm, x_min, x_max, y_center, z_base, height):
    """Builds a decorative crown molding top cap for headboard/footboard."""
    t1_h = height * 0.25
    t2_h = height * 0.35
    t3_h = height * 0.40

    y_w1 = 0.070
    y_w2 = 0.085
    y_w3 = 0.100

    x_ov1 = 0.012
    x_ov2 = 0.028
    x_ov3 = 0.045

    # Base necking strip
    create_box(
        bm,
        x_min - x_ov1,
        x_max + x_ov1,
        y_center - y_w1 / 2,
        y_center + y_w1 / 2,
        z_base,
        z_base + t1_h,
    )
    # Mid cove chamfer block
    create_box(
        bm,
        x_min - x_ov2,
        x_max + x_ov2,
        y_center - y_w2 / 2,
        y_center + y_w2 / 2,
        z_base + t1_h,
        z_base + t1_h + t2_h,
    )
    # Top overhanging cap rail
    create_box(
        bm,
        x_min - x_ov3,
        x_max + x_ov3,
        y_center - y_w3 / 2,
        y_center + y_w3 / 2,
        z_base + t1_h + t2_h,
        z_base + height,
    )


def build_side_rails(bm, x_left, x_right, y_front, y_back, z_bottom, z_top):
    """Builds side rails, support ledgers, and metallic corner joint brackets."""
    rail_thick = 0.04
    ledger_w = 0.035
    ledger_h = 0.035

    # Left Rail & Ledger
    create_box(
        bm, x_left - rail_thick, x_left, y_front, y_back, z_bottom, z_top
    )
    create_box(
        bm,
        x_left,
        x_left + ledger_w,
        y_front + 0.04,
        y_back - 0.04,
        z_bottom + 0.03,
        z_bottom + 0.03 + ledger_h,
    )

    # Right Rail & Ledger
    create_box(
        bm, x_right, x_right + rail_thick, y_front, y_back, z_bottom, z_top
    )
    create_box(
        bm,
        x_right - ledger_w,
        x_right,
        y_front + 0.04,
        y_back - 0.04,
        z_bottom + 0.03,
        z_bottom + 0.03 + ledger_h,
    )

    # Metallic Hardware Bracket Accent Plates at Rail Ends
    for x_pos in [x_left, x_right]:
        for y_pos in [y_front + 0.02, y_back - 0.02]:
            bx1 = x_pos + (0.002 if x_pos == x_left else -0.014)
            bx2 = x_pos + (0.014 if x_pos == x_left else -0.002)
            create_box(
                bm,
                bx1,
                bx2,
                y_pos - 0.035,
                y_pos + 0.035,
                z_bottom + 0.02,
                z_top - 0.02,
            )


def build_slats_and_center_support(
    bm, x_left, x_right, y_front, y_back, slat_z, num_slats=13
):
    """Builds open slatted support frame, central support beam, and middle legs."""
    beam_w = 0.05
    beam_h = 0.04
    beam_z_bot = slat_z - beam_h

    # Longitudinal Center Support Beam
    create_box(
        bm,
        -beam_w / 2,
        beam_w / 2,
        y_front + 0.04,
        y_back - 0.04,
        beam_z_bot,
        slat_z,
    )

    # Central Support Legs to floor
    leg_y_positions = [
        y_front + (y_back - y_front) * 0.25,
        (y_front + y_back) / 2.0,
        y_front + (y_back - y_front) * 0.75,
    ]
    for ly in leg_y_positions:
        create_cylinder(
            bm,
            radius=0.018,
            height=beam_z_bot,
            pos_center_base=(0.0, ly, 0.0),
            segments=12,
        )
        create_cylinder(
            bm,
            radius=0.025,
            height=0.015,
            pos_center_base=(0.0, ly, 0.0),
            segments=12,
        )

    # Slats Array across bed frame
    slat_thick = 0.018
    slat_width = 0.075
    y_start = y_front + 0.06
    y_step = (y_back - y_front - 0.12) / (num_slats - 1)

    for i in range(num_slats):
        sy = y_start + i * y_step

        # Wooden Slat Board
        create_box(
            bm,
            x_left - 0.01,
            x_right + 0.01,
            sy - slat_width / 2,
            sy + slat_width / 2,
            slat_z,
            slat_z + slat_thick,
        )

        # End Cap Clips (side ledgers & center beam clips)
        cap_w = 0.022
        cap_h = slat_thick + 0.005

        # Left Slat Pocket Cap
        create_box(
            bm,
            x_left - 0.012,
            x_left - 0.012 + cap_w,
            sy - slat_width / 2 - 0.003,
            sy + slat_width / 2 + 0.003,
            slat_z - 0.002,
            slat_z + cap_h,
        )
        # Right Slat Pocket Cap
        create_box(
            bm,
            x_right + 0.012 - cap_w,
            x_right + 0.012,
            sy - slat_width / 2 - 0.003,
            sy + slat_width / 2 + 0.003,
            slat_z - 0.002,
            slat_z + cap_h,
        )
        # Center Slat Retainer Clip
        create_box(
            bm,
            -0.018,
            0.018,
            sy - slat_width / 2 - 0.003,
            sy + slat_width / 2 + 0.003,
            slat_z - 0.002,
            slat_z + cap_h,
        )


def build_wooden_bed_frame():
    clear_scene()

    bm = bmesh.new()

    # Overall Dimensions
    x_leg_pos = 0.76
    y_rear = 1.00
    y_front = -1.00

    headboard_h = 1.35
    footboard_h = 0.58

    # 1. Corner Posts & Tapered Legs
    build_corner_leg_and_post(bm, -x_leg_pos, y_rear, headboard_h)
    build_corner_leg_and_post(bm, x_leg_pos, y_rear, headboard_h)
    build_corner_leg_and_post(bm, -x_leg_pos, y_front, footboard_h)
    build_corner_leg_and_post(bm, x_leg_pos, y_front, footboard_h)

    # 2. Headboard Assembly (Tall, Molded Panels, Crown Top Cap)
    board_x_min = -x_leg_pos + 0.04
    board_x_max = x_leg_pos - 0.04

    build_paneled_board(
        bm,
        board_x_min,
        board_x_max,
        y_center=y_rear,
        y_thick=0.04,
        z_min=0.35,
        z_max=headboard_h,
        is_headboard=True,
    )
    build_crown_molding(
        bm,
        x_min=board_x_min - 0.04,
        x_max=board_x_max + 0.04,
        y_center=y_rear,
        z_base=headboard_h,
        height=0.06,
    )

    # 3. Footboard Assembly (Shorter, Molded Panels, Top Cap)
    build_paneled_board(
        bm,
        board_x_min,
        board_x_max,
        y_center=y_front,
        y_thick=0.04,
        z_min=0.25,
        z_max=footboard_h,
        is_headboard=False,
    )
    build_crown_molding(
        bm,
        x_min=board_x_min - 0.04,
        x_max=board_x_max + 0.04,
        y_center=y_front,
        z_base=footboard_h,
        height=0.05,
    )

    # 4. Side Rails & Hardware Brackets
    rail_z_bot = 0.20
    rail_z_top = 0.38
    build_side_rails(
        bm,
        x_left=-x_leg_pos + 0.04,
        x_right=x_leg_pos - 0.04,
        y_front=y_front + 0.04,
        y_back=y_rear - 0.04,
        z_bottom=rail_z_bot,
        z_top=rail_z_top,
    )

    # 5. Open Slatted Support Frame & Center Support
    slat_z_pos = rail_z_bot + 0.07
    build_slats_and_center_support(
        bm,
        x_left=-x_leg_pos + 0.04,
        x_right=x_leg_pos - 0.04,
        y_front=y_front + 0.04,
        y_back=y_rear - 0.04,
        slat_z=slat_z_pos,
        num_slats=13,
    )

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("WoodenBedFrameMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Wooden_Bed_Frame", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Recalculate Normals
    bmesh_obj = bmesh.new()
    bmesh_obj.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bmesh_obj, faces=bmesh_obj.faces)
    bmesh_obj.to_mesh(mesh)
    bmesh_obj.free()

    # Apply Bevel Modifier for realistic crisp edges
    bevel_mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel_mod.width = 0.0025
    bevel_mod.segments = 2
    bevel_mod.limit_method = "ANGLE"
    bevel_mod.angle_limit = math.radians(35)


if __name__ == "__main__":
    build_wooden_bed_frame()
