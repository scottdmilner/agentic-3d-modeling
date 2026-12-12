import bpy
import bmesh
from mathutils import Vector, Matrix
import math

def clear_scene():
    """Removes standard initial scene objects."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def clamp(val, min_val, max_val):
    return max(min_val, min(max_val, val))

def create_grid_cap(bm, edge_loop):
    """Fills a closed circular edge loop with a clean quad grid."""
    res = bmesh.ops.edgeloop_fill(bm, edges=edge_loop)
    return res.get('faces', [])

def get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset):
    """
    Computes (inner_pos, outer_pos, angle) at parameter t in [0, 1].
    Includes dramatic outward bowing flare and side sweep at the bottom (t -> 0).
    """
    # Flare decays smoothly from bottom (t=0) to top (t=1)
    flare = flare_amount * ((1.0 - t) ** 2.8)
    side_sweep = sweep_offset * ((1.0 - t) ** 2.2)
    
    angle = t * total_angle + side_sweep
    z = t * total_height
    
    r_in = r_inner_base + flare * 0.3
    r_out = r_outer_base + flare
    
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    p_in = Vector((r_in * cos_a, r_in * sin_a, z))
    p_out = Vector((r_out * cos_a, r_out * sin_a, z))
    
    return p_in, p_out, angle

def build_profile_mesh(name, profile_2d, path_points, close_caps=True):
    """
    Sweeps a 2D profile (list of 2D coordinates) along 3D path points with local frames.
    """
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    num_path = len(path_points)
    num_prof = len(profile_2d)
    
    ring_verts = []
    
    for i in range(num_path):
        p = path_points[i]
        
        # Determine tangent vector
        if i == 0:
            tangent = (path_points[1] - path_points[0]).normalized()
        elif i == num_path - 1:
            tangent = (path_points[-1] - path_points[-2]).normalized()
        else:
            tangent = (path_points[i+1] - path_points[i-1]).normalized()
            
        # Local coordinate frame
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
    
    # Create quad faces between rings
    for i in range(num_path - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(num_prof - 1):
            bm.faces.new([r1[j], r1[j+1], r2[j+1], r2[j]])
            
    # Cap ends if profile is closed
    if close_caps and num_prof > 2:
        bm.faces.new(ring_verts[0])
        bm.faces.new(list(reversed(ring_verts[-1])))
        
    bm.to_mesh(mesh)
    bm.free()
    
    return obj

def create_baluster_mesh(height, base_radius=0.035):
    """Creates a lathe-styled ornate quad baluster."""
    bm = bmesh.new()
    
    # Profile definition (r, z)
    profile = [
        (base_radius * 1.2, 0.0),
        (base_radius * 1.2, 0.08),
        (base_radius * 0.8, 0.12),
        (base_radius * 0.9, 0.16),
        (base_radius * 0.5, 0.35),
        (base_radius * 1.1, 0.45),
        (base_radius * 1.2, 0.50),
        (base_radius * 0.5, 0.60),
        (base_radius * 0.7, 0.85),
        (base_radius * 0.9, 0.92),
        (base_radius * 0.9, height)
    ]
    
    segments = 12
    rings_verts = []
    
    for r, z in profile:
        ring = []
        for s in range(segments):
            angle = (2.0 * math.pi * s) / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        rings_verts.append(ring)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(len(profile) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i+1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    # Top and bottom caps
    bm.faces.new(list(reversed(rings_verts[0])))
    bm.faces.new(rings_verts[-1])
    
    mesh = bpy.data.meshes.new("baluster_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_newel_post(location, scale=1.0, height=1.15):
    """Creates a grand ornate newel post at the stair entrance."""
    mesh = bpy.data.meshes.new("newel_post_mesh")
    obj = bpy.data.objects.new("NewelPost", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    w = 0.09 * scale
    # Base block
    profile = [
        (w * 1.2, 0.0), (w * 1.2, 0.25), (w * 1.0, 0.28), (w * 1.1, 0.32),
        (w * 0.7, 0.45), (w * 0.85, 0.75), (w * 0.65, 0.85), (w * 1.15, 0.95),
        (w * 1.25, 1.0), (w * 0.9, 1.05), (0.0, height)
    ]
    
    segments = 16
    rings_verts = []
    for r, z in profile:
        ring = []
        if r <= 1e-4:
            v = bm.verts.new(Vector((0, 0, z)))
            rings_verts.append([v])
            continue
        for s in range(segments):
            angle = (2.0 * math.pi * s) / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        rings_verts.append(ring)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(len(profile) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i+1]
        if len(r2) == 1:
            top_v = r2[0]
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([r1[s], r1[s_next], top_v])
        else:
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
                
    bm.faces.new(list(reversed(rings_verts[0])))
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    return obj

def build_curved_staircase():
    clear_scene()
    
    # Core Parameters
    num_steps = 22
    total_height = 3.8
    total_angle = math.radians(140)
    
    r_inner_base = 1.3
    r_outer_base = 2.6
    
    flare_amount = 1.6   # Dramatic outward flare at bottom
    sweep_offset = math.radians(-30) # Dramatic outward side-sweep at bottom
    
    tread_thickness = 0.05
    nosing_overlap = 0.04
    
    # Create main container collection
    stair_obj_list = []
    
    # -------------------------------------------------------------------------
    # 1. BUILD STEPS / TREADS & RISERS
    # -------------------------------------------------------------------------
    step_mesh = bpy.data.meshes.new("stair_steps_mesh")
    step_obj = bpy.data.objects.new("StairSteps", step_mesh)
    bpy.context.scene.collection.objects.link(step_obj)
    bm_steps = bmesh.new()
    
    baluster_attach_inner = []
    baluster_attach_outer = []
    
    for i in range(num_steps):
        t0 = i / num_steps
        t1 = (i + 1) / num_steps
        
        p_in_0, p_out_0, a0 = get_stair_path_point(t0, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        p_in_1, p_out_1, a1 = get_stair_path_point(t1, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        
        z_tread_top = p_in_1.z
        z_tread_bot = z_tread_top - tread_thickness
        z_riser_bot = p_in_0.z
        
        # Nosing outward extension vector along radial direction
        dir_0 = Vector((math.cos(a0), math.sin(a0), 0))
        dir_1 = Vector((math.cos(a1), math.sin(a1), 0))
        
        # Front edge extended for nosing
        p_in_front = p_in_0 - dir_0 * nosing_overlap
        p_out_front = p_out_0 + dir_0 * nosing_overlap
        
        # Vertices for individual step (quad box structure)
        # Riser bottom
        v_rb_in = bm_steps.verts.new(Vector((p_in_0.x, p_in_0.y, z_riser_bot)))
        v_rb_out = bm_steps.verts.new(Vector((p_out_0.x, p_out_0.y, z_riser_bot)))
        
        # Riser top / Tread back bottom
        v_rt_in = bm_steps.verts.new(Vector((p_in_0.x, p_in_0.y, z_tread_bot)))
        v_rt_out = bm_steps.verts.new(Vector((p_out_0.x, p_out_0.y, z_tread_bot)))
        
        # Tread front bottom (with nosing)
        v_tfb_in = bm_steps.verts.new(Vector((p_in_front.x, p_in_front.y, z_tread_bot)))
        v_tfb_out = bm_steps.verts.new(Vector((p_out_front.x, p_out_front.y, z_tread_bot)))
        
        # Tread front top (with nosing)
        v_tft_in = bm_steps.verts.new(Vector((p_in_front.x, p_in_front.y, z_tread_top)))
        v_tft_out = bm_steps.verts.new(Vector((p_out_front.x, p_out_front.y, z_tread_top)))
        
        # Tread back top
        v_tbt_in = bm_steps.verts.new(Vector((p_in_1.x, p_in_1.y, z_tread_top)))
        v_tbt_out = bm_steps.verts.new(Vector((p_out_1.x, p_out_1.y, z_tread_top)))
        
        # Create faces for the step
        # Riser front face
        bm_steps.faces.new([v_rb_in, v_rb_out, v_rt_out, v_rt_in])
        # Nosing underside face
        bm_steps.faces.new([v_rt_in, v_rt_out, v_tfb_out, v_tfb_in])
        # Nosing front face
        bm_steps.faces.new([v_tfb_in, v_tfb_out, v_tft_out, v_tft_in])
        # Tread top face
        bm_steps.faces.new([v_tft_in, v_tft_out, v_tbt_out, v_tbt_in])
        # Left side faces (Inner)
        bm_steps.faces.new([v_rb_in, v_rt_in, v_tfb_in])
        bm_steps.faces.new([v_rt_in, v_tft_in, v_tfb_in])
        bm_steps.faces.new([v_rt_in, v_tbt_in, v_tft_in])
        # Right side faces (Outer)
        bm_steps.faces.new([v_rb_out, v_tfb_out, v_rt_out])
        bm_steps.faces.new([v_rt_out, v_tfb_out, v_tft_out])
        bm_steps.faces.new([v_rt_out, v_tft_out, v_tbt_out])
        
        # Save attachment positions for balusters
        baluster_attach_inner.append(v_tbt_in.co + Vector((0.08, 0, 0)))
        baluster_attach_outer.append(v_tbt_out - Vector((0.08, 0, 0)))
        
    bm_steps.to_mesh(step_mesh)
    bm_steps.free()
    
    # Add subtle bevel to steps for realism
    bevel_mod = step_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.006
    bevel_mod.segments = 2
    
    # -------------------------------------------------------------------------
    # 2. OUTER & INNER STRINGERS / CURVED BASE PANELS
    # -------------------------------------------------------------------------
    # Swept stringer profiles supporting the bottom of the steps down to the floor
    num_stringer_pts = 60
    path_outer_top = []
    path_outer_bot = []
    path_inner_top = []
    path_inner_bot = []
    
    for k in range(num_stringer_pts + 1):
        t = k / num_stringer_pts
        p_in, p_out, _ = get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        
        path_outer_top.append(p_out + Vector((0, 0, 0.05)))
        path_outer_bot.append(Vector((p_out.x, p_out.y, 0.0)))
        
        path_inner_top.append(p_in + Vector((0, 0, 0.05)))
        path_inner_bot.append(Vector((p_in.x, p_in.y, 0.0)))
        
    # Build sweeping outer stringer (Skirt Board)
    stringer_mesh = bpy.data.meshes.new("outer_stringer_mesh")
    stringer_obj = bpy.data.objects.new("OuterStringer", stringer_mesh)
    bpy.context.scene.collection.objects.link(stringer_obj)
    
    bm_str = bmesh.new()
    thickness = 0.06
    
    verts_out_ext = []
    verts_out_int = []
    
    for i in range(num_stringer_pts + 1):
        pt_top = path_outer_top[i]
        pt_bot = path_outer_bot[i]
        
        # Compute normal outward vector
        t_val = i / num_stringer_pts
        _, _, ang = get_stair_path_point(t_val, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        norm = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
        
        v_top_e = bm_str.verts.new(pt_top + norm * thickness)
        v_bot_e = bm_str.verts.new(pt_bot + norm * thickness)
        v_top_i = bm_str.verts.new(pt_top)
        v_bot_i = bm_str.verts.new(pt_bot)
        
        verts_out_ext.append((v_top_e, v_bot_e))
        verts_out_int.append((v_top_i, v_bot_i))
        
    bm_str.verts.ensure_lookup_table()
    
    for i in range(num_stringer_pts):
        # Outer face
        bm_str.faces.new([verts_out_ext[i][0], verts_out_ext[i+1][0], verts_out_ext[i+1][1], verts_out_ext[i][1]])
        # Inner face
        bm_str.faces.new([verts_out_int[i][1], verts_out_int[i+1][1], verts_out_int[i+1][0], verts_out_int[i][0]])
        # Top face
        bm_str.faces.new([verts_out_int[i][0], verts_out_int[i+1][0], verts_out_ext[i+1][0], verts_out_ext[i][0]])
        # Bottom face
        bm_str.faces.new([verts_out_ext[i][1], verts_out_ext[i+1][1], verts_out_int[i+1][1], verts_out_int[i][1]])
        
    # Cap start and end
    bm_str.faces.new([verts_out_ext[0][0], verts_out_int[0][0], verts_out_int[0][1], verts_out_ext[0][1]])
    bm_str.faces.new([verts_out_ext[-1][1], verts_out_int[-1][1], verts_out_int[-1][0], verts_out_ext[-1][0]])
    
    bm_str.to_mesh(stringer_mesh)
    bm_str.free()
    
    # -------------------------------------------------------------------------
    # 3. HANDRAILS
    # -------------------------------------------------------------------------
    # Molded handrail profile (2D)
    rail_profile = [
        (-0.035, -0.02),
        (-0.045, 0.00),
        (-0.035, 0.03),
        (0.000, 0.045),
        (0.035, 0.03),
        (0.045, 0.00),
        (0.035, -0.02),
        (0.020, -0.025),
        (-0.020, -0.025)
    ]
    
    rail_height = 0.92
    
    handrail_pts_outer = []
    handrail_pts_inner = []
    
    num_rail_pts = 80
    for k in range(num_rail_pts + 1):
        t = k / num_rail_pts
        p_in, p_out, _ = get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        handrail_pts_outer.append(p_out + Vector((0, 0, rail_height)))
        handrail_pts_inner.append(p_in + Vector((0, 0, rail_height)))
        
    outer_handrail_obj = build_profile_mesh("OuterHandrail", rail_profile, handrail_pts_outer, close_caps=True)
    inner_handrail_obj = build_profile_mesh("InnerHandrail", rail_profile, handrail_pts_inner, close_caps=True)
    
    # Smooth handrails
    for h_obj in [outer_handrail_obj, inner_handrail_obj]:
        subd = h_obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subd.levels = 1
        subd.render_levels = 2
        
    # -------------------------------------------------------------------------
    # 4. BALUSTERS & NEWEL POSTS
    # -------------------------------------------------------------------------
    baluster_mesh = create_baluster_mesh(height=rail_height - 0.05, base_radius=0.03)
    
    # Place balusters along outer and inner step curves
    for i in range(num_steps):
        t0 = i / num_steps
        t1 = (i + 0.5) / num_steps
        
        for t_curr in [t0, t1]:
            p_in, p_out, _ = get_stair_path_point(t_curr, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
            
            # Outer baluster
            b_out = bpy.data.objects.new(f"Baluster_Out_{i}", baluster_mesh)
            b_out.location = p_out + Vector((0, 0, 0.02))
            bpy.context.scene.collection.objects.link(b_out)
            
            # Inner baluster
            b_in = bpy.data.objects.new(f"Baluster_In_{i}", baluster_mesh)
            b_in.location = p_in + Vector((0, 0, 0.02))
            bpy.context.scene.collection.objects.link(b_in)
            
    # Grand Starting Newel Posts at bottom base (t=0)
    p_in_start, p_out_start, _ = get_stair_path_point(0.0, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
    p_in_end, p_out_end, _ = get_stair_path_point(1.0, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
    
    newel_outer_start = create_newel_post(p_out_start, scale=1.3, height=1.1)
    newel_inner_start = create_newel_post(p_in_start, scale=1.1, height=1.1)
    
    newel_outer_end = create_newel_post(p_out_end + Vector((0,0,0.02)), scale=1.0, height=1.05)
    newel_inner_end = create_newel_post(p_in_end + Vector((0,0,0.02)), scale=1.0, height=1.05)
    
    # -------------------------------------------------------------------------
    # 5. DRAMATIC BOWED PLINTH BASE (Extends sweeping curved base to floor)
    # -------------------------------------------------------------------------
    plinth_mesh = bpy.data.meshes.new("plinth_base_mesh")
    plinth_obj = bpy.data.objects.new("PlinthBase", plinth_mesh)
    bpy.context.scene.collection.objects.link(plinth_obj)
    
    bm_plinth = bmesh.new()
    num_plinth_pts = 40
    plinth_height = 0.18
    plinth_flare_extra = 0.12
    
    plinth_ring_top = []
    plinth_ring_bot = []
    
    for k in range(num_plinth_pts + 1):
        t = (k / num_plinth_pts) * 0.45 # Covers bottom flared section
        p_in, p_out, ang = get_stair_path_point(t, total_angle, total_height, r_inner_base, r_outer_base, flare_amount, sweep_offset)
        
        dir_out = Vector((math.cos(ang), math.sin(ang), 0)).normalized()
        
        pt_outer_top = p_out + dir_out * 0.05
        pt_outer_bot = p_out + dir_out * (0.05 + plinth_flare_extra)
        pt_outer_bot.z = 0.0
        pt_outer_top.z = plinth_height
        
        v_t = bm_plinth.verts.new(pt_outer_top)
        v_b = bm_plinth.verts.new(pt_outer_bot)
        
        plinth_ring_top.append(v_t)
        plinth_ring_bot.append(v_b)
        
    bm_plinth.verts.ensure_lookup_table()
    for k in range(num_plinth_pts):
        bm_plinth.faces.new([plinth_ring_top[k], plinth_ring_top[k+1], plinth_ring_bot[k+1], plinth_ring_bot[k]])
        
    bm_plinth.to_mesh(plinth_mesh)
    bm_plinth.free()

build_curved_staircase()
