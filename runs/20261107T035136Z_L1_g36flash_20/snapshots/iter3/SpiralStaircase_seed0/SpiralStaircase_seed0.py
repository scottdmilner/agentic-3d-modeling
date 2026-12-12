import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_tread_geometry(bm, mat_step, r_in, r_out, angle_span, thickness, step_height):
    n_arc = 8
    half_ang = angle_span / 2.0
    
    top_verts = []
    bot_verts = []
    
    for k in range(n_arc):
        t = k / (n_arc - 1)
        ang = -half_ang + t * angle_span
        ca, sa = math.cos(ang), math.sin(ang)
        
        p_top_in = mat_step @ Vector((r_in * ca, r_in * sa, thickness))
        p_bot_in = mat_step @ Vector((r_in * ca, r_in * sa, 0.0))
        p_top_out = mat_step @ Vector((r_out * ca, r_out * sa, thickness))
        p_bot_out = mat_step @ Vector((r_out * ca, r_out * sa, 0.0))
        
        v_ti = bm.verts.new(p_top_in)
        v_bi = bm.verts.new(p_bot_in)
        v_to = bm.verts.new(p_top_out)
        v_bo = bm.verts.new(p_bot_out)
        
        top_verts.append((v_ti, v_to))
        bot_verts.append((v_bi, v_bo))
        
    for k in range(n_arc - 1):
        v_ti1, v_to1 = top_verts[k]
        v_ti2, v_to2 = top_verts[k+1]
        bm.faces.new([v_ti1, v_to1, v_to2, v_ti2])
        
        v_bi1, v_bo1 = bot_verts[k]
        v_bi2, v_bo2 = bot_verts[k+1]
        bm.faces.new([v_bi1, v_bi2, v_bo2, v_bo1])
        
        bm.faces.new([v_to1, v_bo1, v_bo2, v_to2])
        bm.faces.new([v_ti1, v_ti2, v_bi2, v_bi1])
        
    v_ti0, v_to0 = top_verts[0]
    v_bi0, v_bo0 = bot_verts[0]
    bm.faces.new([v_ti0, v_bi0, v_bo0, v_to0])
    
    v_tiE, v_toE = top_verts[-1]
    v_biE, v_boE = bot_verts[-1]
    bm.faces.new([v_tiE, v_toE, v_boE, v_tiE])

    sleeve_r = r_in * 1.06
    sleeve_h = step_height * 1.02
    mat_sleeve = mat_step @ Matrix.Translation((0, 0, thickness - sleeve_h / 2.0))
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=24,
        radius1=sleeve_r, radius2=sleeve_r, depth=sleeve_h,
        matrix=mat_sleeve
    )

    bw = 0.02
    br1 = r_in * 1.05
    br2 = r_out * 0.72
    zt = 0.0
    zb = -step_height * 0.65
    
    lp = [
        Vector((br1, -bw, zt)),
        Vector((br2, -bw, zt)),
        Vector((br1, -bw, zb)),
        Vector((br1, bw, zt)),
        Vector((br2, bw, zt)),
        Vector((br1, bw, zb)),
    ]
    wp = [mat_step @ p for p in lp]
    bv = [bm.verts.new(p) for p in wp]
    
    bm.faces.new([bv[0], bv[1], bv[2]])
    bm.faces.new([bv[3], bv[5], bv[4]])
    bm.faces.new([bv[0], bv[3], bv[4], bv[1]])
    bm.faces.new([bv[1], bv[4], bv[5], bv[2]])
    bm.faces.new([bv[0], bv[2], bv[5], bv[3]])

def create_baluster(bm, x, y, z_bottom, z_top):
    height = z_top - z_bottom
    if height < 0.1:
        return
    
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12,
        radius1=0.022, radius2=0.018, depth=0.04,
        matrix=Matrix.Translation((x, y, z_bottom + 0.02))
    )
    h_shaft = (height - 0.10) * 0.45
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12,
        radius1=0.014, radius2=0.009, depth=h_shaft,
        matrix=Matrix.Translation((x, y, z_bottom + 0.04 + h_shaft / 2.0))
    )
    bmesh.ops.create_uvsphere(
        bm, u_segments=12, v_segments=8, radius=0.016,
        matrix=Matrix.Translation((x, y, z_bottom + 0.04 + h_shaft))
    )
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12,
        radius1=0.009, radius2=0.014, depth=h_shaft,
        matrix=Matrix.Translation((x, y, z_bottom + 0.04 + h_shaft * 1.5))
    )
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12,
        radius1=0.018, radius2=0.022, depth=0.04,
        matrix=Matrix.Translation((x, y, z_top - 0.02))
    )

def add_helical_profile(bm, radius, z_offset, profile_pts, num_steps, total_angle, total_height):
    samples = num_steps * 10
    rings = []

    for k in range(samples + 1):
        t = k / samples
        ang = t * total_angle
        z = t * total_height + z_offset

        pos = Vector((radius * math.cos(ang), radius * math.sin(ang), z))
        
        dx = -radius * math.sin(ang) * total_angle
        dy = radius * math.cos(ang) * total_angle
        dz = total_height
        tangent = Vector((dx, dy, dz)).normalized()
        
        normal = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
        binormal = normal.cross(tangent).normalized()

        ring_verts = []
        for u, v in profile_pts:
            v_pos = pos + normal * u + binormal * v
            ring_verts.append(bm.verts.new(v_pos))
        rings.append(ring_verts)

    n_p = len(profile_pts)
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(n_p):
            j_next = (j + 1) % n_p
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

def build_spiral_staircase():
    clear_scene()

    NUM_STEPS = 34
    TURNS = 1.6
    TOTAL_HEIGHT = 4.2
    R_POST = 0.12
    R_OUTER = 1.32
    R_RAIL = 1.22
    TREAD_THICKNESS = 0.045
    STEP_HEIGHT = TOTAL_HEIGHT / NUM_STEPS
    TOTAL_ANGLE = TURNS * 2 * math.pi
    ANGLE_PER_STEP = TOTAL_ANGLE / NUM_STEPS
    TREAD_ANGLE = ANGLE_PER_STEP * 1.16
    RAIL_HEIGHT = 0.92

    main_bm = bmesh.new()

    # 1. Central Column & Decorative Base / Top Finial
    bmesh.ops.create_cone(
        main_bm, cap_ends=True, segments=32,
        radius1=R_POST * 2.2, radius2=R_POST * 1.2, depth=0.16,
        matrix=Matrix.Translation((0, 0, 0.08))
    )
    h_shaft = TOTAL_HEIGHT + 0.4
    bmesh.ops.create_cone(
        main_bm, cap_ends=True, segments=32,
        radius1=R_POST, radius2=R_POST, depth=h_shaft,
        matrix=Matrix.Translation((0, 0, h_shaft / 2))
    )
    z_top = h_shaft
    bmesh.ops.create_cone(
        main_bm, cap_ends=True, segments=32,
        radius1=R_POST * 1.3, radius2=R_POST * 1.4, depth=0.08,
        matrix=Matrix.Translation((0, 0, z_top + 0.04))
    )
    bmesh.ops.create_uvsphere(
        main_bm, u_segments=24, v_segments=16, radius=R_POST * 1.25,
        matrix=Matrix.Translation((0, 0, z_top + 0.18))
    )
    bmesh.ops.create_cone(
        main_bm, cap_ends=True, segments=16,
        radius1=R_POST * 0.7, radius2=0.001, depth=0.22,
        matrix=Matrix.Translation((0, 0, z_top + 0.38))
    )

    # 2. Triangular Wedge Treads
    for i in range(NUM_STEPS):
        angle = i * ANGLE_PER_STEP
        z_pos = i * STEP_HEIGHT + TREAD_THICKNESS
        mat_rot = Matrix.Rotation(angle, 4, 'Z')
        mat_trans = Matrix.Translation((0, 0, z_pos))
        mat_step = mat_trans @ mat_rot
        
        create_tread_geometry(main_bm, mat_step, R_POST * 1.02, R_OUTER, TREAD_ANGLE, TREAD_THICKNESS, STEP_HEIGHT)

    # 3. Turned Spindles / Balusters
    for i in range(NUM_STEPS):
        a_center = i * ANGLE_PER_STEP
        z_step = i * STEP_HEIGHT + TREAD_THICKNESS

        for offset in [-0.22, 0.22]:
            sub_angle = a_center + offset * ANGLE_PER_STEP
            x_pos = R_RAIL * math.cos(sub_angle)
            y_pos = R_RAIL * math.sin(sub_angle)
            z_top_bal = (sub_angle / TOTAL_ANGLE) * TOTAL_HEIGHT + RAIL_HEIGHT
            
            create_baluster(main_bm, x_pos, y_pos, z_step, z_top_bal)

    # 4. Helical Handrail & Outer Stringer Ribbon
    hr_profile = []
    n_hr = 12
    for m in range(n_hr):
        a = m * 2 * math.pi / n_hr
        hr_profile.append((0.035 * math.cos(a), 0.025 * math.sin(a)))

    add_helical_profile(main_bm, R_RAIL, RAIL_HEIGHT, hr_profile, NUM_STEPS, TOTAL_ANGLE, TOTAL_HEIGHT)

    st_profile = [
        (-0.015, -0.12),
        ( 0.015, -0.12),
        ( 0.015,  0.12),
        (-0.015,  0.12)
    ]
    add_helical_profile(main_bm, R_OUTER - 0.02, -0.05, st_profile, NUM_STEPS, TOTAL_ANGLE, TOTAL_HEIGHT)

    # 5. Terminal Newel Posts
    for is_top in [False, True]:
        ang = TOTAL_ANGLE if is_top else 0.0
        z_b = (TOTAL_HEIGHT if is_top else 0.0) + TREAD_THICKNESS
        xp = R_RAIL * math.cos(ang)
        yp = R_RAIL * math.sin(ang)

        bmesh.ops.create_cone(
            main_bm, cap_ends=True, segments=16,
            radius1=0.045, radius2=0.040, depth=RAIL_HEIGHT,
            matrix=Matrix.Translation((xp, yp, z_b + RAIL_HEIGHT / 2))
        )
        bmesh.ops.create_cone(
            main_bm, cap_ends=True, segments=16,
            radius1=0.058, radius2=0.045, depth=0.06,
            matrix=Matrix.Translation((xp, yp, z_b + 0.03))
        )
        bmesh.ops.create_uvsphere(
            main_bm, u_segments=16, v_segments=12, radius=0.052,
            matrix=Matrix.Translation((xp, yp, z_b + RAIL_HEIGHT + 0.04))
        )

    # Convert to mesh
    main_bm.normal_update()
    me = bpy.data.meshes.new("SpiralStaircaseMesh")
    main_bm.to_mesh(me)
    main_bm.free()

    for poly in me.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("SpiralStaircase", me)
    bpy.context.scene.collection.objects.link(obj)

build_spiral_staircase()
