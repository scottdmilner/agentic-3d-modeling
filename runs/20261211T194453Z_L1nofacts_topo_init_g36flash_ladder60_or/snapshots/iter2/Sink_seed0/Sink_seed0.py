import math
import bmesh
import mathutils
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_rounded_rect_points(
    width, depth, center_y, radius, z_val, n_pts_per_corner=6
):
    pts = []
    hx = width / 2.0 - radius
    hy = depth / 2.0 - radius

    corners = [
        (hx, center_y + hy, 0.0, math.pi / 2.0),
        (-hx, center_y + hy, math.pi / 2.0, math.pi),
        (-hx, center_y - hy, math.pi, 1.5 * math.pi),
        (hx, center_y - hy, 1.5 * math.pi, 2.0 * math.pi),
    ]

    for cx, cy, a_start, a_end in corners:
        for i in range(n_pts_per_corner):
            a = a_start + (a_end - a_start) * (i / n_pts_per_corner)
            x = cx + radius * math.cos(a)
            y = cy + radius * math.sin(a)
            pts.append((x, y, z_val))

    return pts


def get_circle_points(radius, center_y, z_val, n_pts=24):
    pts = []
    for i in range(n_pts):
        a = 2.0 * math.pi * (i / n_pts)
        x = radius * math.cos(a)
        y = center_y + radius * math.sin(a)
        pts.append((x, y, z_val))
    return pts


def create_cylinder_mesh(
    bm,
    radius,
    height,
    center=(0, 0, 0),
    axis=(0, 0, 1),
    n_segments=16,
    cap_top=True,
    cap_bot=True,
):
    base_center = mathutils.Vector(center)
    axis_vec = mathutils.Vector(axis).normalized()

    up = (
        mathutils.Vector((0, 1, 0))
        if abs(axis_vec.z) > 0.9
        else mathutils.Vector((0, 0, 1))
    )
    normal = axis_vec.cross(up).normalized()
    binormal = axis_vec.cross(normal).normalized()

    top_center = base_center + axis_vec * height

    bot_ring = []
    top_ring = []

    for i in range(n_segments):
        a = 2.0 * math.pi * (i / n_segments)
        off = radius * (math.cos(a) * normal + math.sin(a) * binormal)
        bot_ring.append(bm.verts.new(base_center + off))
        top_ring.append(bm.verts.new(top_center + off))

    for i in range(n_segments):
        i_next = (i + 1) % n_segments
        bm.faces.new(
            (bot_ring[i], bot_ring[i_next], top_ring[i_next], top_ring[i])
        )

    if cap_bot:
        v_bot = bm.verts.new(base_center)
        for i in range(n_segments):
            i_next = (i + 1) % n_segments
            bm.faces.new((v_bot, bot_ring[i_next], bot_ring[i]))

    if cap_top:
        v_top = bm.verts.new(top_center)
        for i in range(n_segments):
            i_next = (i + 1) % n_segments
            bm.faces.new((v_top, top_ring[i], top_ring[i_next]))


def create_sphere_mesh(bm, radius, center=(0, 0, 0), n_rings=8, n_segments=16):
    center_v = mathutils.Vector(center)
    v_south = bm.verts.new(center_v + mathutils.Vector((0, 0, -radius)))

    rings = []
    for r in range(1, n_rings):
        phi = math.pi * (r / n_rings) - math.pi / 2.0
        z = radius * math.sin(phi)
        r_slice = radius * math.cos(phi)
        ring_v = []
        for s in range(n_segments):
            theta = 2.0 * math.pi * (s / n_segments)
            x = r_slice * math.cos(theta)
            y = r_slice * math.sin(theta)
            ring_v.append(bm.verts.new(center_v + mathutils.Vector((x, y, z))))
        rings.append(ring_v)

    v_north = bm.verts.new(center_v + mathutils.Vector((0, 0, radius)))

    for s in range(n_segments):
        s_next = (s + 1) % n_segments
        bm.faces.new((v_south, rings[0][s_next], rings[0][s]))

    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(n_segments):
            s_next = (s + 1) % n_segments
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))

    for s in range(n_segments):
        s_next = (s + 1) % n_segments
        bm.faces.new((v_north, rings[-1][s], rings[-1][s_next]))


def generate_pipe_mesh(bm, path_points, radius=0.014, n_circle=16):
    rings = []
    num_pts = len(path_points)

    for i, p in enumerate(path_points):
        if i == 0:
            tangent = (path_points[1] - p).normalized()
        elif i == num_pts - 1:
            tangent = (p - path_points[i - 1]).normalized()
        else:
            tangent = (path_points[i + 1] - path_points[i - 1]).normalized()

        up = (
            mathutils.Vector((0, 1, 0))
            if abs(tangent.z) > 0.9
            else mathutils.Vector((0, 0, 1))
        )
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring_verts = []
        for j in range(n_circle):
            angle = 2.0 * math.pi * (j / n_circle)
            offset = (
                radius * math.cos(angle) * normal
                + radius * math.sin(angle) * binormal
            )
            v_co = p + offset
            ring_verts.append(bm.verts.new(v_co))
        rings.append(ring_verts)

    for i in range(num_pts - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(n_circle):
            j_next = (j + 1) % n_circle
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    return rings


def build_sink_assembly():
    clear_scene()

    mesh = bpy.data.meshes.new("Sink_Assembly_Mesh")
    obj = bpy.data.objects.new("Sink_Assembly", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    n_pts_corner = 6
    n_pts_total = 4 * n_pts_corner

    # 1. SINK BASIN GEOMETRY
    ring_skirt_bot = get_rounded_rect_points(
        0.82, 0.54, 0.0, 0.02, -0.025, n_pts_corner
    )
    ring_skirt_bot_in = get_rounded_rect_points(
        0.78, 0.50, 0.0, 0.01, -0.025, n_pts_corner
    )
    ring_skirt_top = get_rounded_rect_points(
        0.82, 0.54, 0.0, 0.02, 0.0, n_pts_corner
    )
    ring_deck_in = get_rounded_rect_points(
        0.70, 0.38, -0.04, 0.03, 0.0, n_pts_corner
    )
    ring_basin_top = get_rounded_rect_points(
        0.68, 0.36, -0.04, 0.04, -0.03, n_pts_corner
    )
    ring_basin_mid = get_rounded_rect_points(
        0.65, 0.33, -0.04, 0.05, -0.12, n_pts_corner
    )
    ring_basin_low = get_rounded_rect_points(
        0.58, 0.26, -0.04, 0.07, -0.20, n_pts_corner
    )
    ring_basin_floor = get_rounded_rect_points(
        0.48, 0.16, -0.04, 0.05, -0.22, n_pts_corner
    )

    drain_cy = -0.04
    ring_drain_rim = get_circle_points(0.065, drain_cy, -0.22, n_pts_total)
    ring_drain_step = get_circle_points(0.055, drain_cy, -0.23, n_pts_total)
    ring_drain_bot = get_circle_points(0.040, drain_cy, -0.25, n_pts_total)

    def convert_ring(pt_list):
        return [bm.verts.new(p) for p in pt_list]

    v_skirt_bot = convert_ring(ring_skirt_bot)
    v_skirt_bot_in = convert_ring(ring_skirt_bot_in)
    v_skirt_top = convert_ring(ring_skirt_top)
    v_deck_in = convert_ring(ring_deck_in)
    v_basin_top = convert_ring(ring_basin_top)
    v_basin_mid = convert_ring(ring_basin_mid)
    v_basin_low = convert_ring(ring_basin_low)
    v_basin_floor = convert_ring(ring_basin_floor)
    v_drain_rim = convert_ring(ring_drain_rim)
    v_drain_step = convert_ring(ring_drain_step)
    v_drain_bot = convert_ring(ring_drain_bot)

    def add_quad_strip(r_src, r_dst, reversed_norm=False):
        for i in range(n_pts_total):
            i_next = (i + 1) % n_pts_total
            if reversed_norm:
                bm.faces.new(
                    (r_src[i], r_src[i_next], r_dst[i_next], r_dst[i])
                )
            else:
                bm.faces.new(
                    (r_src[i], r_dst[i], r_dst[i_next], r_src[i_next])
                )

    # Skirt underside lip
    add_quad_strip(v_skirt_bot_in, v_skirt_bot, reversed_norm=False)
    # Skirt vertical wall
    add_quad_strip(v_skirt_bot, v_skirt_top, reversed_norm=True)
    # Deck top surface
    add_quad_strip(v_skirt_top, v_deck_in, reversed_norm=False)
    # Basin interior walls
    add_quad_strip(v_deck_in, v_basin_top, reversed_norm=False)
    add_quad_strip(v_basin_top, v_basin_mid, reversed_norm=False)
    add_quad_strip(v_basin_mid, v_basin_low, reversed_norm=False)
    add_quad_strip(v_basin_low, v_basin_floor, reversed_norm=False)
    # Transition to drain
    add_quad_strip(v_basin_floor, v_drain_rim, reversed_norm=False)
    add_quad_strip(v_drain_rim, v_drain_step, reversed_norm=False)
    add_quad_strip(v_drain_step, v_drain_bot, reversed_norm=False)

    # Cap bottom of drain cup
    v_drain_center = bm.verts.new((0.0, drain_cy, -0.25))
    for i in range(n_pts_total):
        i_next = (i + 1) % n_pts_total
        bm.faces.new((v_drain_center, v_drain_bot[i_next], v_drain_bot[i]))

    # 2. DRAIN HARDWARE DETAILS
    create_cylinder_mesh(
        bm,
        radius=0.005,
        height=0.035,
        center=(0.0, drain_cy, -0.25),
        axis=(0, 0, 1),
        n_segments=12,
    )
    create_sphere_mesh(
        bm, radius=0.010, center=(0.0, drain_cy, -0.21), n_rings=8, n_segments=16
    )
    create_cylinder_mesh(
        bm,
        radius=0.043,
        height=0.003,
        center=(0.0, drain_cy, -0.235),
        axis=(0, 0, 1),
        n_segments=20,
    )

    # 3. GOOSENECK FAUCET ASSEMBLY
    faucet_center = (0.0, 0.17, 0.0)

    # Base escutcheon plate
    create_cylinder_mesh(
        bm,
        radius=0.036,
        height=0.012,
        center=faucet_center,
        axis=(0, 0, 1),
        n_segments=24,
    )
    # Main lower hub
    create_cylinder_mesh(
        bm,
        radius=0.024,
        height=0.08,
        center=(0.0, 0.17, 0.012),
        axis=(0, 0, 1),
        n_segments=24,
    )
    # Swivel ring accent
    create_cylinder_mesh(
        bm,
        radius=0.026,
        height=0.012,
        center=(0.0, 0.17, 0.07),
        axis=(0, 0, 1),
        n_segments=24,
    )

    # Gooseneck Pipe Curve
    def bezier_pt(p0, p1, p2, p3, t):
        return (
            (1 - t) ** 3 * p0
            + 3 * (1 - t) ** 2 * t * p1
            + 3 * (1 - t) * t**2 * p2
            + t**3 * p3
        )

    p0 = mathutils.Vector((0.0, 0.17, 0.09))
    p1 = mathutils.Vector((0.0, 0.17, 0.37))
    p2 = mathutils.Vector((0.0, -0.02, 0.36))
    p3 = mathutils.Vector((0.0, -0.04, 0.22))

    path = [bezier_pt(p0, p1, p2, p3, t / 32.0) for t in range(33)]
    generate_pipe_mesh(bm, path, radius=0.013, n_circle=16)

    # Aerator Nozzle Tip at spout end
    create_cylinder_mesh(
        bm,
        radius=0.016,
        height=0.025,
        center=(0.0, -0.04, 0.195),
        axis=(0, 0, 1),
        n_segments=16,
    )

    # 4. SINGLE LEVER HANDLE ASSEMBLY
    # Side socket stem
    create_cylinder_mesh(
        bm,
        radius=0.011,
        height=0.028,
        center=(0.02, 0.17, 0.05),
        axis=(1, 0, 0.2),
        n_segments=16,
    )
    # Control Lever Stick
    lever_base = mathutils.Vector((0.045, 0.17, 0.055))
    lever_dir = mathutils.Vector((0.5, -0.3, 0.8)).normalized()
    create_cylinder_mesh(
        bm,
        radius=0.0055,
        height=0.095,
        center=lever_base,
        axis=lever_dir,
        n_segments=12,
    )
    # Lever end tip
    lever_tip_pos = lever_base + lever_dir * 0.095
    create_sphere_mesh(
        bm, radius=0.0075, center=lever_tip_pos, n_rings=6, n_segments=12
    )

    # 5. SOAP DISPENSER ACCESSORY (Left Rear Deck)
    soap_center = (-0.24, 0.17, 0.0)
    create_cylinder_mesh(
        bm,
        radius=0.022,
        height=0.01,
        center=soap_center,
        axis=(0, 0, 1),
        n_segments=20,
    )
    create_cylinder_mesh(
        bm,
        radius=0.014,
        height=0.035,
        center=(-0.24, 0.17, 0.01),
        axis=(0, 0, 1),
        n_segments=16,
    )
    create_cylinder_mesh(
        bm,
        radius=0.005,
        height=0.045,
        center=(-0.24, 0.17, 0.04),
        axis=(0.3, -0.9, 0.2),
        n_segments=12,
    )

    # Update normals & finalize mesh
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Apply Subdivision Modifier for smooth finish
    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Shade Smooth
    for f in mesh.polygons:
        f.use_smooth = True

    obj.location = (0, 0, 0)
    return obj


build_sink_assembly()
