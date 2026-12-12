import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

def create_lathe_mesh(bm, profile_pts, segments, transform_mat=Matrix.Identity(4), close_top=False, close_bottom=False):
    """Generates a lathe/revolute surface from a 2D profile (r, z) around local Z axis."""
    num_pts = len(profile_pts)
    ring_verts = []

    for i, (r, z) in enumerate(profile_pts):
        ring = []
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            pos = transform_mat @ Vector((x, y, z))
            v = bm.verts.new(pos)
            ring.append(v)
        ring_verts.append(ring)

    # Create side quad faces
    for i in range(num_pts - 1):
        for j in range(segments):
            j_next = (j + 1) % segments
            v1 = ring_verts[i][j]
            v2 = ring_verts[i][j_next]
            v3 = ring_verts[i + 1][j_next]
            v4 = ring_verts[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    # Caps
    if close_bottom and profile_pts[0][0] > 0.001:
        bottom_center = bm.verts.new(transform_mat @ Vector((0, 0, profile_pts[0][1])))
        for j in range(segments):
            j_next = (j + 1) % segments
            bm.faces.new((bottom_center, ring_verts[0][j_next], ring_verts[0][j]))

    if close_top and profile_pts[-1][0] > 0.001:
        top_center = bm.verts.new(transform_mat @ Vector((0, 0, profile_pts[-1][1])))
        for j in range(segments):
            j_next = (j + 1) % segments
            bm.faces.new((top_center, ring_verts[-1][j], ring_verts[-1][j_next]))

def build_central_column(bm, post_radius, total_height, num_steps, step_rise):
    """Builds central pole with base flange, step collars, and top ornamental finial."""
    # 1. Base Flange
    base_profile = [
        (post_radius * 2.2, 0.00),
        (post_radius * 2.0, 0.03),
        (post_radius * 1.6, 0.08),
        (post_radius * 1.2, 0.15),
        (post_radius * 1.0, 0.30),
    ]
    create_lathe_mesh(bm, base_profile, 32, close_bottom=True)

    # 2. Central Shaft Body
    shaft_profile = [
        (post_radius, 0.30),
        (post_radius, total_height + 0.30)
    ]
    create_lathe_mesh(bm, shaft_profile, 32)

    # 3. Decorative Collars at each step level
    for i in range(num_steps + 1):
        z_pos = (i + 1) * step_rise
        collar_mat = Matrix.Translation((0, 0, z_pos))
        collar_profile = [
            (post_radius * 1.00, -0.015),
            (post_radius * 1.12, -0.010),
            (post_radius * 1.12,  0.010),
            (post_radius * 1.00,  0.015)
        ]
        create_lathe_mesh(bm, collar_profile, 32, transform_mat=collar_mat)

    # 4. Ornamental Top Finial
    z_top = total_height + 0.30
    finial_profile = [
        (post_radius * 1.00, z_top + 0.00),
        (post_radius * 1.25, z_top + 0.04),
        (post_radius * 0.85, z_top + 0.10),
        (post_radius * 1.40, z_top + 0.22),
        (post_radius * 1.50, z_top + 0.32),
        (post_radius * 1.10, z_top + 0.42),
        (post_radius * 0.60, z_top + 0.50),
        (post_radius * 0.30, z_top + 0.55),
        (0.001,             z_top + 0.60)
    ]
    create_lathe_mesh(bm, finial_profile, 32, close_top=True)

def build_tread(bm, r_in, r_out, angle_span, thickness, transform_mat):
    """Builds a single wedge-shaped tread with under-support bracket."""
    arc_segs_radial = 8
    arc_segs_wedge = 6
    
    # Top and bottom vertex grids
    top_grid = []
    bot_grid = []

    for i in range(arc_segs_radial + 1):
        top_row = []
        bot_row = []
        frac_r = i / arc_segs_radial
        r = r_in + frac_r * (r_out - r_in)

        for j in range(arc_segs_wedge + 1):
            frac_a = j / arc_segs_wedge
            a = frac_a * angle_span
            x = r * math.cos(a)
            y = r * math.sin(a)

            v_top = bm.verts.new(transform_mat @ Vector((x, y, 0)))
            v_bot = bm.verts.new(transform_mat @ Vector((x, y, -thickness)))

            top_row.append(v_top)
            bot_row.append(v_bot)

        top_grid.append(top_row)
        bot_grid.append(bot_row)

    # Quad faces for Top and Bottom surface
    for i in range(arc_segs_radial):
        for j in range(arc_segs_wedge):
            # Top face
            bm.faces.new((
                top_grid[i][j],
                top_grid[i+1][j],
                top_grid[i+1][j+1],
                top_grid[i][j+1]
            ))
            # Bottom face
            bm.faces.new((
                bot_grid[i][j],
                bot_grid[i][j+1],
                bot_grid[i+1][j+1],
                bot_grid[i+1][j]
            ))

    # Side faces
    for j in range(arc_segs_wedge):
        # Inner radial wall
        bm.faces.new((top_grid[0][j], top_grid[0][j+1], bot_grid[0][j+1], bot_grid[0][j]))
        # Outer radial wall (nosing)
        bm.faces.new((top_grid[arc_segs_radial][j+1], top_grid[arc_segs_radial][j], bot_grid[arc_segs_radial][j], bot_grid[arc_segs_radial][j+1]))

    for i in range(arc_segs_radial):
        # Start edge wall
        bm.faces.new((top_grid[i+1][0], top_grid[i][0], bot_grid[i][0], bot_grid[i+1][0]))
        # End edge wall
        bm.faces.new((top_grid[i][arc_segs_wedge], top_grid[i+1][arc_segs_wedge], bot_grid[i+1][arc_segs_wedge], bot_grid[i][arc_segs_wedge]))

    # Under-tread triangular support bracket
    bracket_r_end = r_in + (r_out - r_in) * 0.65
    mid_angle = angle_span * 0.5
    half_w = 0.025

    sin_m = math.sin(mid_angle)
    cos_m = math.cos(mid_angle)

    b_p1 = Vector((r_in * cos_m - half_w * sin_m, r_in * sin_m + half_w * cos_m, -thickness))
    b_p2 = Vector((r_in * cos_m + half_w * sin_m, r_in * sin_m - half_w * cos_m, -thickness))
    b_p3 = Vector((bracket_r_end * cos_m + half_w * sin_m, bracket_r_end * sin_m - half_w * cos_m, -thickness))
    b_p4 = Vector((bracket_r_end * cos_m - half_w * sin_m, bracket_r_end * sin_m + half_w * cos_m, -thickness))

    drop_z = -thickness - 0.12
    b_pb1 = Vector((r_in * cos_m - half_w * sin_m, r_in * sin_m + half_w * cos_m, drop_z))
    b_pb2 = Vector((r_in * cos_m + half_w * sin_m, r_in * sin_m - half_w * cos_m, drop_z))

    v1 = bm.verts.new(transform_mat @ b_p1)
    v2 = bm.verts.new(transform_mat @ b_p2)
    v3 = bm.verts.new(transform_mat @ b_p3)
    v4 = bm.verts.new(transform_mat @ b_p4)
    vb1 = bm.verts.new(transform_mat @ b_pb1)
    vb2 = bm.verts.new(transform_mat @ b_pb2)

    bm.faces.new((v1, v2, v3, v4))
    bm.faces.new((v1, vb1, vb2, v2))
    bm.faces.new((v4, v3, vb2, vb1))
    bm.faces.new((v1, v4, vb1))
    bm.faces.new((v2, vb2, v3))

def build_turned_baluster(bm, transform_mat, height):
    """Builds an ornate turned baluster spindle scaled to target height."""
    profile_base = [
        (0.022, 0.00),
        (0.022, 0.06),
        (0.030, 0.08),
        (0.020, 0.10),
        (0.032, 0.16),
        (0.032, 0.22),
        (0.018, 0.27),
        (0.014, 0.35),
        (0.018, 0.50),
        (0.014, 0.65),
        (0.022, 0.72),
        (0.030, 0.78),
        (0.030, 0.84),
        (0.020, 0.87),
        (0.022, 0.92),
        (0.022, 1.00),
    ]
    scaled_profile = [(r, z * height) for (r, z) in profile_base]
    create_lathe_mesh(bm, scaled_profile, 16, transform_mat=transform_mat, close_top=True, close_bottom=True)

def build_helical_handrail(bm, r_rail, total_steps, step_rise, angle_per_step, rail_height):
    """Builds a continuous smooth swept helical handrail."""
    samples_per_step = 10
    total_samples = total_steps * samples_per_step + 1

    rail_shape = [
        (-0.035, -0.025),
        ( 0.035, -0.025),
        ( 0.042, -0.005),
        ( 0.035,  0.025),
        ( 0.018,  0.038),
        (-0.018,  0.038),
        (-0.035,  0.025),
        (-0.042, -0.005),
    ]

    rings = []

    for k in range(total_samples):
        t = (k / samples_per_step) - 0.2
        angle = t * angle_per_step
        z = (t + 1.0) * step_rise + rail_height

        pos = Vector((r_rail * math.cos(angle), r_rail * math.sin(angle), z))

        tangent = Vector((
            -r_rail * math.sin(angle) * angle_per_step,
             r_rail * math.cos(angle) * angle_per_step,
             step_rise
        )).normalized()

        normal = Vector((-math.cos(angle), -math.sin(angle), 0)).normalized()
        binormal = tangent.cross(normal).normalized()
        normal = binormal.cross(tangent).normalized()

        ring_v = []
        for (du, dv) in rail_shape:
            pt_3d = pos + (du * normal) + (dv * binormal)
            v = bm.verts.new(pt_3d)
            ring_v.append(v)
        rings.append(ring_v)

    # Loft faces between consecutive rings
    n_pts = len(rail_shape)
    for k in range(len(rings) - 1):
        r1 = rings[k]
        r2 = rings[k + 1]
        for m in range(n_pts):
            m_next = (m + 1) % n_pts
            bm.faces.new((r1[m], r1[m_next], r2[m_next], r2[m]))

    # End caps
    cap_bot_center = bm.verts.new(sum((v.co for v in rings[0]), Vector((0, 0, 0))) / n_pts)
    for m in range(n_pts):
        m_next = (m + 1) % n_pts
        bm.faces.new((cap_bot_center, rings[0][m_next], rings[0][m]))

    cap_top_center = bm.verts.new(sum((v.co for v in rings[-1]), Vector((0, 0, 0))) / n_pts)
    for m in range(n_pts):
        m_next = (m + 1) % n_pts
        bm.faces.new((cap_top_center, rings[-1][m], rings[-1][m_next]))

def generate_spiral_staircase():
    clear_scene()

    NUM_STEPS = 32
    TOTAL_TURNS = 1.6
    POST_RADIUS = 0.12
    OUTER_RADIUS = 1.35
    RAIL_RADIUS = 1.25
    STEP_RISE = 0.17
    TREAD_THICKNESS = 0.04
    RAIL_HEIGHT = 0.95
    TOTAL_HEIGHT = NUM_STEPS * STEP_RISE
    ANGLE_PER_STEP = (TOTAL_TURNS * 2.0 * math.pi) / NUM_STEPS
    TREAD_ANGLE_SPAN = ANGLE_PER_STEP * 1.18

    bm = bmesh.new()

    # 1. Central Support Pole
    build_central_column(bm, POST_RADIUS, TOTAL_HEIGHT, NUM_STEPS, STEP_RISE)

    # 2. Wedge Treads and Spindle Balusters
    for i in range(NUM_STEPS):
        step_angle = i * ANGLE_PER_STEP
        step_z = (i + 1) * STEP_RISE

        rot_mat = Matrix.Rotation(step_angle, 4, 'Z')
        trans_mat = Matrix.Translation((0, 0, step_z))
        step_matrix = trans_mat @ rot_mat

        # Build Wedge Tread
        build_tread(bm, POST_RADIUS, OUTER_RADIUS, TREAD_ANGLE_SPAN, TREAD_THICKNESS, step_matrix)

        # Build 2 turned balusters per step along the handrail line
        baluster_offsets = [0.30, 0.75]
        for frac in baluster_offsets:
            b_angle = step_angle + frac * ANGLE_PER_STEP
            b_x = RAIL_RADIUS * math.cos(b_angle)
            b_y = RAIL_RADIUS * math.sin(b_angle)
            b_z_start = step_z
            b_z_top = (i + frac + 1.0) * STEP_RISE + RAIL_HEIGHT
            b_height = b_z_top - b_z_start

            b_mat = Matrix.Translation((b_x, b_y, b_z_start))
            build_turned_baluster(bm, b_mat, b_height)

    # 3. Swept Helical Handrail
    build_helical_handrail(bm, RAIL_RADIUS, NUM_STEPS, STEP_RISE, ANGLE_PER_STEP, RAIL_HEIGHT)

    # Finalize BMesh into Mesh Object
    mesh = bpy.data.meshes.new("SpiralStaircaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("SpiralStaircase", mesh)
    bpy.context.collection.objects.link(obj)

    # Add Smooth by Angle modifier (Blender 4.1+ / 5.0 standard replacement for auto_smooth)
    try:
        smooth_mod = obj.modifiers.new(name="SmoothByAngle", type='SMOOTH_BY_ANGLE')
        smooth_mod.angle = math.radians(35)
    except Exception:
        pass

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

generate_spiral_staircase()