import bpy
import bmesh
from mathutils import Vector, Matrix
import math

def clear_scene():
    """Removes standard initial scene objects."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset):
    """
    Computes (inner_pos, outer_pos, angle) at parameter t in [0, 1].
    Includes dramatic outward bowing flare and side sweep at the bottom (t -> 0).
    """
    flare = flare_amount * ((1.0 - t) ** 2.4)
    side_sweep = sweep_offset * ((1.0 - t) ** 2.0)
    
    angle = t * total_angle + side_sweep
    z = t * total_height
    
    r_in = r_inner_base + flare * 0.25
    r_out = r_outer_base + flare
    
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    p_in = Vector((r_in * cos_a, r_in * sin_a, z))
    p_out = Vector((r_out * cos_a, r_out * sin_a, z))
    
    return p_in, p_out, angle

def cap_12_ring(bm, ring, center_z=None, scale=0.35, reverse=False):
    """Caps a 12-vertex circular/quad ring cleanly with 9 pure quad faces."""
    if len(ring) != 12:
        return
    if center_z is None:
        c = sum((v.co for v in ring), Vector((0, 0, 0))) / 12.0
    else:
        c_xy = sum((Vector((v.co.x, v.co.y, 0)) for v in ring), Vector((0, 0, 0))) / 12.0
        c = Vector((c_xy.x, c_xy.y, center_z))
        
    q_coords = [
        c + (ring[1].co - c) * scale,
        c + (ring[4].co - c) * scale,
        c + (ring[7].co - c) * scale,
        c + (ring[10].co - c) * scale,
    ]
    q = [bm.verts.new(pt) for pt in q_coords]
    
    v = ring
    faces_indices = [
        [v[0], v[1], q[0], v[11]],
        [v[1], v[2], q[1], q[0]],
        [v[2], v[3], v[4], q[1]],
        [v[4], v[5], q[2], q[1]],
        [v[5], v[6], v[7], q[2]],
        [v[7], v[8], q[3], q[2]],
        [v[8], v[9], v[10], q[3]],
        [v[10], v[11], q[0], q[3]],
        [q[0], q[1], q[2], q[3]]
    ]
    
    for f in faces_indices:
        if reverse:
            bm.faces.new(list(reversed(f)))
        else:
            bm.faces.new(f)

def make_12_ring_coords(r_or_w, z, is_square=False):
    """Generates 12 evenly-structured boundary 3D vertex coordinates for a ring or square."""
    coords = []
    if not is_square:
        r = r_or_w
        for i in range(12):
            ang = (2.0 * math.pi * i) / 12.0
            coords.append(Vector((r * math.cos(ang), r * math.sin(ang), z)))
    else:
        w = r_or_w
        side0 = [Vector((-w, -w, z)), Vector((-w/3.0, -w, z)), Vector((w/3.0, -w, z))]
        side1 = [Vector((w, -w, z)), Vector((w, -w/3.0, z)), Vector((w, w/3.0, z))]
        side2 = [Vector((w, w, z)), Vector((w/3.0, w, z)), Vector((-w/3.0, w, z))]
        side3 = [Vector((-w, w, z)), Vector((-w, w/3.0, z)), Vector((-w, -w/3.0, z))]
        coords = side0 + side1 + side2 + side3
    return coords

def build_profile_mesh(name, profile_2d, path_points, close_caps=True):
    """Sweeps a 12-vert closed profile along path points with aligned frames."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    num_path = len(path_points)
    num_prof = len(profile_2d)
    
    ring_verts = []
    for i in range(num_path):
        p = path_points[i]
        if i == 0:
            tangent = (path_points[1] - path_points[0]).normalized()
        elif i == num_path - 1:
            tangent = (path_points[-1] - path_points[-2]).normalized()
        else:
            tangent = (path_points[i+1] - path_points[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        right = tangent.cross(up).normalized()
        if right.length < 1e-4:
            right = Vector((1, 0, 0))
        actual_up = right.cross(tangent).normalized()
        
        rot_matrix = Matrix([
            [right.x, actual_up.x, tangent.x],
            [right.y, actual_up.y, tangent.y],
            [right.z, actual_up.z, tangent.z]
        ])
        
        current_ring = []
        for (px, py) in profile_2d:
            local_v = Vector((px, py, 0))
            world_v = p + rot_matrix @ local_v
            v = bm.verts.new(world_v)
            current_ring.append(v)
            
        ring_verts.append(current_ring)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(num_path - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(num_prof):
            j_next = (j + 1) % num_prof
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = True
            
    if close_caps and num_prof == 12:
        cap_12_ring(bm, ring_verts[0], reverse=True)
        cap_12_ring(bm, ring_verts[-1], reverse=False)
        
    bm.to_mesh(mesh)
    bm.free()
    return obj

def create_baluster_mesh(height=0.9, base_w=0.035):
    """Creates a lathe-styled ornate quad baluster with zero triangles."""
    bm = bmesh.new()
    
    specs = [
        (base_w,       0.00, True),
        (base_w,       0.12, True),
        (base_w * 0.9, 0.15, False),
        (base_w * 1.2, 0.25, False),
        (base_w * 0.6, 0.35, False),
        (base_w * 0.5, 0.65, False),
        (base_w * 0.85,0.75, False),
        (base_w * 0.9, 0.82, False),
        (base_w * 0.8, 0.85, True),
        (base_w * 0.8, 1.00, True),
    ]
    
    rings_verts = []
    for val, z_rat, is_sq in specs:
        z = z_rat * height
        coords = make_12_ring_coords(val, z, is_square=is_sq)
        ring = [bm.verts.new(c) for c in coords]
        rings_verts.append(ring)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(len(specs) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i+1]
        for s in range(12):
            s_next = (s + 1) % 12
            f = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            f.smooth = True
            
    cap_12_ring(bm, rings_verts[0], reverse=True)
    cap_12_ring(bm, rings_verts[-1], reverse=False)
    
    mesh = bpy.data.meshes.new("baluster_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_newel_post(location, scale=1.0, height=1.15):
    """Creates a grand ornate newel post built entirely from quad rings."""
    mesh = bpy.data.meshes.new("newel_post_mesh")
    obj = bpy.data.objects.new("NewelPost", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    w = 0.085 * scale
    
    specs = [
        (w * 1.25, 0.00, True),
        (w * 1.25, 0.22, True),
        (w * 1.05, 0.26, False),
        (w * 1.15, 0.35, False),
        (w * 0.75, 0.45, False),
        (w * 0.65, 0.75, False),
        (w * 0.95, 0.83, False),
        (w * 1.15, 0.88, True),
        (w * 1.15, 0.96, True),
        (w * 0.60, 0.98, False),  # Ball finial neck
        (w * 0.90, 1.04, False),  # Ball mid
        (w * 0.40, 1.09, False),  # Ball top
    ]
    
    rings_verts = []
    for val, z_val, is_sq in specs:
        z = z_val * height
        coords = make_12_ring_coords(val, z, is_square=is_sq)
        ring = [bm.verts.new(c) for c in coords]
        rings_verts.append(ring)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(len(specs) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i+1]
        for s in range(12):
            s_next = (s + 1) % 12
            f = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            f.smooth = True
            
    cap_12_ring(bm, rings_verts[0], reverse=True)
    cap_12_ring(bm, rings_verts[-1], reverse=False)
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    return obj

def build_curved_staircase():
    clear_scene()
    
    # Core Parameters
    num_steps = 22
    total_height = 3.6
    total_angle = math.radians(145)
    
    r_inner_base = 1.4
    r_outer_base = 2.7
    
    flare_amount = 1.5    # Outward bowing flare at bottom
    sweep_offset = math.radians(-32) # Side-sweep at bottom
    
    tread_thickness = 0.05
    nosing_overlap = 0.04
    handrail_height = 0.95
    
    # -------------------------------------------------------------------------
    # 1. BUILD STEPS / TREADS & RISERS (PURE QUAD TOPOLOGY)
    # -------------------------------------------------------------------------
    step_mesh = bpy.data.meshes.new("stair_steps_mesh")
    step_obj = bpy.data.objects.new("StairSteps", step_mesh)
    bpy.context.scene.collection.objects.link(step_obj)
    bm_steps = bmesh.new()
    
    for i in range(num_steps):
        t0 = i / num_steps
        t1 = (i + 1) / num_steps
        
        p_in_0, p_out_0, a0 = get_stair_path_point(t0, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        p_in_1, p_out_1, a1 = get_stair_path_point(t1, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        
        z_tread_top = p_in_1.z
        z_tread_bot = z_tread_top - tread_thickness
        z_riser_bot = p_in_0.z
        
        dir_0 = Vector((math.cos(a0), math.sin(a0), 0))
        dir_1 = Vector((math.cos(a1), math.sin(a1), 0))
        
        p_in_front = p_in_0 - dir_0 * nosing_overlap
        p_out_front = p_out_0 + dir_0 * nosing_overlap
        
        p_in_mid = (p_in_front + p_in_1) * 0.5
        p_out_mid = (p_out_front + p_out_1) * 0.5
        
        # Inner vertices
        v_rb_in  = bm_steps.verts.new(Vector((p_in_0.x, p_in_0.y, z_riser_bot)))
        v_rt_in  = bm_steps.verts.new(Vector((p_in_0.x, p_in_0.y, z_tread_bot)))
        v_nfb_in = bm_steps.verts.new(Vector((p_in_front.x, p_in_front.y, z_tread_bot)))
        v_nft_in = bm_steps.verts.new(Vector((p_in_front.x, p_in_front.y, z_tread_top)))
        v_tmid_in= bm_steps.verts.new(Vector((p_in_mid.x, p_in_mid.y, z_tread_top)))
        v_trt_in = bm_steps.verts.new(Vector((p_in_1.x, p_in_1.y, z_tread_top)))
        
        # Outer vertices
        v_rb_out  = bm_steps.verts.new(Vector((p_out_0.x, p_out_0.y, z_riser_bot)))
        v_rt_out  = bm_steps.verts.new(Vector((p_out_0.x, p_out_0.y, z_tread_bot)))
        v_nfb_out = bm_steps.verts.new(Vector((p_out_front.x, p_out_front.y, z_tread_bot)))
        v_nft_out = bm_steps.verts.new(Vector((p_out_front.x, p_out_front.y, z_tread_top)))
        v_tmid_out= bm_steps.verts.new(Vector((p_out_mid.x, p_out_mid.y, z_tread_top)))
        v_trt_out = bm_steps.verts.new(Vector((p_out_1.x, p_out_1.y, z_tread_top)))
        
        # 10 Quad Faces per step
        bm_steps.faces.new([v_rb_in, v_rb_out, v_rt_out, v_rt_in])
        bm_steps.faces.new([v_rt_in, v_rt_out, v_nfb_out, v_nfb_in])
        bm_steps.faces.new([v_nfb_in, v_nfb_out, v_nft_out, v_nft_in])
        bm_steps.faces.new([v_nft_in, v_nft_out, v_tmid_out, v_tmid_in])
        bm_steps.faces.new([v_tmid_in, v_tmid_out, v_trt_out, v_trt_in])
        bm_steps.faces.new([v_trt_in, v_trt_out, v_rb_out, v_rb_in])
        
        # Sides
        bm_steps.faces.new([v_rt_in, v_nfb_in, v_nft_in, v_tmid_in])
        bm_steps.faces.new([v_rb_in, v_rt_in, v_tmid_in, v_trt_in])
        bm_steps.faces.new([v_rt_out, v_tmid_out, v_nft_out, v_nfb_out])
        bm_steps.faces.new([v_rb_out, v_trt_out, v_tmid_out, v_rt_out])
        
    bm_steps.to_mesh(step_mesh)
    bm_steps.free()
    
    bevel_mod = step_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.005
    bevel_mod.segments = 2

    # -------------------------------------------------------------------------
    # 2. DRAMATIC BOWED OUTER BASE WALL & PLINTH MOULDING
    # -------------------------------------------------------------------------
    num_base_pts = 60
    base_mesh = bpy.data.meshes.new("curved_base_mesh")
    base_obj = bpy.data.objects.new("CurvedBase", base_mesh)
    bpy.context.scene.collection.objects.link(base_obj)
    
    bm_base = bmesh.new()
    wall_thickness = 0.08
    
    outer_wall_rings = []
    for k in range(num_base_pts + 1):
        t = k / num_base_pts
        p_in, p_out, ang = get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        
        norm = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
        
        pt_top_ext = p_out + norm * wall_thickness + Vector((0, 0, 0.04))
        pt_top_int = p_out + Vector((0, 0, 0.04))
        pt_bot_ext = Vector((pt_top_ext.x, pt_top_ext.y, 0.0))
        pt_bot_int = Vector((pt_top_int.x, pt_top_int.y, 0.0))
        
        v_te = bm_base.verts.new(pt_top_ext)
        v_ti = bm_base.verts.new(pt_top_int)
        v_be = bm_base.verts.new(pt_bot_ext)
        v_bi = bm_base.verts.new(pt_bot_int)
        
        outer_wall_rings.append((v_te, v_ti, v_be, v_bi))
        
    bm_base.verts.ensure_lookup_table()
    for k in range(num_base_pts):
        rA = outer_wall_rings[k]
        rB = outer_wall_rings[k+1]
        
        # Outer surface
        f1 = bm_base.faces.new([rA[0], rB[0], rB[2], rA[2]])
        # Inner surface
        f2 = bm_base.faces.new([rA[1], rA[3], rB[3], rB[1]])
        # Top cap
        f3 = bm_base.faces.new([rA[1], rB[1], rB[0], rA[0]])
        # Bottom cap
        f4 = bm_base.faces.new([rA[2], rB[2], rB[3], rA[3]])
        
        for f in [f1, f2, f3, f4]:
            f.smooth = True
            
    # Cap start and end
    r_start = outer_wall_rings[0]
    r_end = outer_wall_rings[-1]
    bm_base.faces.new([r_start[0], r_start[1], r_start[3], r_start[2]])
    bm_base.faces.new([r_end[2], r_end[3], r_end[1], r_end[0]])
    
    bm_base.to_mesh(base_mesh)
    bm_base.free()

    # Base Plinth Moulding (Ground Skirt)
    plinth_mesh = bpy.data.meshes.new("plinth_moulding_mesh")
    plinth_obj = bpy.data.objects.new("PlinthMoulding", plinth_mesh)
    bpy.context.scene.collection.objects.link(plinth_obj)
    
    bm_plinth = bmesh.new()
    plinth_rings = []
    for k in range(num_base_pts + 1):
        t = k / num_base_pts
        p_in, p_out, ang = get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        norm = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
        
        base_p = p_out + norm * wall_thickness
        p0 = base_p + Vector((0, 0, 0.00))
        p1 = base_p + norm * 0.05 + Vector((0, 0, 0.02))
        p2 = base_p + norm * 0.03 + Vector((0, 0, 0.14))
        p3 = base_p + Vector((0, 0, 0.16))
        
        v0 = bm_plinth.verts.new(p0)
        v1 = bm_plinth.verts.new(p1)
        v2 = bm_plinth.verts.new(p2)
        v3 = bm_plinth.verts.new(p3)
        plinth_rings.append((v0, v1, v2, v3))
        
    bm_plinth.verts.ensure_lookup_table()
    for k in range(num_base_pts):
        rA = plinth_rings[k]
        rB = plinth_rings[k+1]
        for m in range(3):
            f = bm_plinth.faces.new([rA[m], rB[m], rB[m+1], rA[m+1]])
            f.smooth = True
            
    bm_plinth.to_mesh(plinth_mesh)
    bm_plinth.free()

    # -------------------------------------------------------------------------
    # 3. ELEGANT MOLDED HANDRAILS
    # -------------------------------------------------------------------------
    rail_profile_12 = [
        (-0.040, -0.025),
        (-0.045, -0.010),
        (-0.045,  0.010),
        (-0.035,  0.030),
        (-0.020,  0.040),
        ( 0.000,  0.045),
        ( 0.020,  0.040),
        ( 0.035,  0.030),
        ( 0.045,  0.010),
        ( 0.045, -0.010),
        ( 0.040, -0.025),
        ( 0.000, -0.030)
    ]
    
    num_rail_pts = 80
    handrail_pts_outer = []
    handrail_pts_inner = []
    
    for k in range(num_rail_pts + 1):
        t = k / num_rail_pts
        p_in, p_out, _ = get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        handrail_pts_outer.append(p_out + Vector((0, 0, handrail_height)))
        handrail_pts_inner.append(p_in + Vector((0, 0, handrail_height)))
        
    build_profile_mesh("OuterHandrail", rail_profile_12, handrail_pts_outer, close_caps=True)
    build_profile_mesh("InnerHandrail", rail_profile_12, handrail_pts_inner, close_caps=True)

    # -------------------------------------------------------------------------
    # 4. BALUSTERS & NEWEL POSTS
    # -------------------------------------------------------------------------
    baluster_mesh = create_baluster_mesh(height=handrail_height - 0.05, base_w=0.032)
    
    for i in range(num_steps):
        t0 = i / num_steps
        t1 = (i + 0.5) / num_steps
        
        for t_curr in [t0, t1]:
            p_in, p_out, ang = get_stair_path_point(t_curr, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
            norm = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
            
            # Outer baluster
            b_out = bpy.data.objects.new(f"Baluster_Out_{i}_{t_curr:.2f}", baluster_mesh)
            b_out.location = p_out - norm * 0.10 + Vector((0, 0, 0.02))
            bpy.context.scene.collection.objects.link(b_out)
            
            # Inner baluster
            b_in = bpy.data.objects.new(f"Baluster_In_{i}_{t_curr:.2f}", baluster_mesh)
            b_in.location = p_in + norm * 0.10 + Vector((0, 0, 0.02))
            bpy.context.scene.collection.objects.link(b_in)

    # Grand Starting & Ending Newel Posts
    p_in_start, p_out_start, _ = get_stair_path_point(0.0, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
    p_in_end, p_out_end, _ = get_stair_path_point(1.0, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
    
    create_newel_post(p_out_start, scale=1.35, height=1.12)
    create_newel_post(p_in_start, scale=1.15, height=1.12)
    create_newel_post(p_out_end + Vector((0, 0, 0.02)), scale=1.0, height=1.08)
    create_newel_post(p_in_end + Vector((0, 0, 0.02)), scale=1.0, height=1.08)

build_curved_staircase()
