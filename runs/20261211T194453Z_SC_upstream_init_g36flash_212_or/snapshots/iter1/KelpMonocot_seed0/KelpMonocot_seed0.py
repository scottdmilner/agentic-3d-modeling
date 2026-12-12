import bpy
import bmesh
from mathutils import Vector, Quaternion, Matrix
import math
import random

# Clear existing scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def get_stipe_point(t, total_height=7.0):
    """Calculates a gentle organic curve point for the stipe."""
    z = (t - 0.5) * total_height
    x = 0.25 * math.sin(t * math.pi * 2.0) + 0.10 * math.sin(t * math.pi * 4.0)
    y = 0.20 * math.cos(t * math.pi * 1.5) + 0.08 * math.cos(t * math.pi * 3.0)
    return Vector((x, y, z))

def get_stipe_radius(t):
    """Radius tapering smoothly from base to apex."""
    r_base = 0.09
    r_top = 0.025
    return r_base * (1.0 - 0.72 * (t ** 0.8))

def compute_stipe_frames(total_height=7.0, num_samples=100):
    """Computes reference frames along stipe curve."""
    dt = 1.0 / (num_samples - 1)
    pts = [get_stipe_point(i * dt, total_height) for i in range(num_samples)]
    
    frames = []
    T0 = (pts[1] - pts[0]).normalized()
    up = Vector((0, 0, 1)) if abs(T0.z) < 0.9 else Vector((1, 0, 0))
    N0 = T0.cross(up).normalized()
    B0 = T0.cross(N0).normalized()
    frames.append((pts[0], T0, N0, B0))
    
    for i in range(1, num_samples):
        P = pts[i]
        T = (pts[i+1] - pts[i-1]).normalized() if i < num_samples - 1 else (pts[i] - pts[i-1]).normalized()
        _, prev_T, prev_N, _ = frames[-1]
        
        v_rot = prev_T.cross(T)
        if v_rot.length > 1e-6:
            angle = math.atan2(v_rot.length, prev_T.dot(T))
            q = Quaternion(v_rot.normalized(), angle)
            N = (q @ prev_N).normalized()
        else:
            N = prev_N.copy()
            
        B = T.cross(N).normalized()
        frames.append((P, T, N, B))
        
    return frames, dt

def sample_frame(frames, dt, t):
    """Interpolates frame along stipe at t in [0, 1]."""
    t_c = max(0.0, min(1.0, t))
    idx_f = t_c / dt
    idx = int(idx_f)
    idx_next = min(idx + 1, len(frames) - 1)
    factor = idx_f - idx
    
    P1, T1, N1, B1 = frames[idx]
    P2, T2, N2, B2 = frames[idx_next]
    
    P = P1.lerp(P2, factor)
    T = T1.lerp(T2, factor).normalized()
    N = N1.lerp(N2, factor).normalized()
    B = T.cross(N).normalized()
    
    return P, T, N, B

def add_stipe_to_bmesh(bm, frames, dt, num_rings=80, ring_verts=10):
    """Generates the main central stipe shaft."""
    ring_grids = []
    
    for i in range(num_rings):
        t = i / (num_rings - 1)
        P, T, N, B = sample_frame(frames, dt, t)
        r = get_stipe_radius(t)
        
        verts = []
        for j in range(ring_verts):
            angle = (j / ring_verts) * 2.0 * math.pi
            offset = (math.cos(angle) * N + math.sin(angle) * B) * r
            v = bm.verts.new(P + offset)
            verts.append(v)
        ring_grids.append(verts)
        
    for i in range(num_rings - 1):
        r1 = ring_grids[i]
        r2 = ring_grids[i+1]
        for j in range(ring_verts):
            jn = (j + 1) % ring_verts
            f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            f.smooth = True

    # Base cap
    b_cap = bm.faces.new(ring_grids[0][::-1])
    b_cap.smooth = True

    # Top apex point
    top_pos = frames[-1][0] + frames[-1][1] * 0.05
    top_v = bm.verts.new(top_pos)
    top_ring = ring_grids[-1]
    for j in range(ring_verts):
        jn = (j + 1) % ring_verts
        f = bm.faces.new([top_ring[j], top_ring[jn], top_v])
        f.smooth = True

def add_holdfast_to_bmesh(bm, base_pos, base_r):
    """Adds a branched aquatic holdfast root structure at the base."""
    num_roots = 8
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.1, 0.1)
        dir_vec = Vector((math.cos(angle), math.sin(angle), -0.3)).normalized()
        
        num_seg = 5
        prev_ring = None
        for s in range(num_seg + 1):
            st = s / num_seg
            r_dist = base_r * 0.5 + st * 0.35
            z_offset = - st * 0.25
            p_center = base_pos + Vector((dir_vec.x * r_dist, dir_vec.y * r_dist, z_offset))
            rad = (base_r * 0.35) * (1.0 - 0.7 * st)
            
            ring = []
            for k in range(6):
                ra = (k / 6) * 2.0 * math.pi
                up = Vector((0, 0, 1))
                side = dir_vec.cross(up).normalized()
                norm = side.cross(dir_vec).normalized()
                offset = (math.cos(ra) * side + math.sin(ra) * norm) * rad
                ring.append(bm.verts.new(p_center + offset))
                
            if prev_ring:
                for k in range(6):
                    kn = (k + 1) % 6
                    f = bm.faces.new([prev_ring[k], prev_ring[kn], ring[kn], ring[k]])
                    f.smooth = True
            prev_ring = ring
            
        tip_v = bm.verts.new(p_center + dir_vec * 0.04)
        for k in range(6):
            kn = (k + 1) % 6
            f = bm.faces.new([prev_ring[k], prev_ring[kn], tip_v])
            f.smooth = True

def add_blade_to_bmesh(bm, origin, mat_rot, L, W, wave_amp, wave_freq, phase, arch):
    """Generates a flat, narrow, pointed blade leaf with organic curvature."""
    v_segments = 10
    
    # 2D cross section grid: 3 vertices per row to create flat ribbon blade (left edge, center, right edge)
    grid = []
    
    for vi in range(v_segments):
        v = vi / (v_segments - 1)
        
        # Blade width profile: narrow base, wider mid section, tapering to sharp point
        if v < 0.1:
            w = W * (0.3 + 0.7 * (v / 0.1))
        else:
            w = W * math.sin(math.pi * ((v - 0.1) / 0.9) ** 0.6)
        w = max(w, W * 0.05)
        
        # Arch / droop along length
        y_loc = v * L * math.cos(v * arch)
        z_loc = - v * L * math.sin(v * arch) * 0.4
        
        # Transverse undulating wave (edge rippling)
        wave = wave_amp * math.sin(2.0 * math.pi * wave_freq * v + phase) * (v ** 0.5)
        
        # Build left, center, right vertices across blade width
        # Center has slight midrib offset in Z for structure
        p_left  = origin + mat_rot @ Vector((-w * 0.5, y_loc, z_loc + wave))
        p_mid   = origin + mat_rot @ Vector(( 0.0,     y_loc, z_loc + wave * 0.5 + w * 0.08))
        p_right = origin + mat_rot @ Vector(( w * 0.5, y_loc, z_loc - wave))
        
        v_l = bm.verts.new(p_left)
        v_m = bm.verts.new(p_mid)
        v_r = bm.verts.new(p_right)
        
        grid.append((v_l, v_m, v_r))
        
    # Apex tip vertex
    y_tip = L * math.cos(arch)
    z_tip = - L * math.sin(arch) * 0.4
    p_tip = origin + mat_rot @ Vector((0.0, y_tip, z_tip))
    v_tip = bm.verts.new(p_tip)
    
    # Connect grid into quad faces
    for vi in range(v_segments - 1):
        l1, m1, r1 = grid[vi]
        l2, m2, r2 = grid[vi + 1]
        
        f1 = bm.faces.new([l1, m1, m2, l2])
        f2 = bm.faces.new([m1, r1, r2, m2])
        f1.smooth = True
        f2.smooth = True
        
    # Cap to pointed tip
    l_last, m_last, r_last = grid[-1]
    f_tip1 = bm.faces.new([l_last, m_last, v_tip])
    f_tip2 = bm.faces.new([m_last, r_last, v_tip])
    f_tip1.smooth = True
    f_tip2.smooth = True

def build_kelp_frond():
    bm = bmesh.new()
    random.seed(101)
    
    stipe_height = 7.0
    frames, dt = compute_stipe_frames(stipe_height, num_samples=110)
    
    # Main stipe & holdfast
    add_stipe_to_bmesh(bm, frames, dt, num_rings=90, ring_verts=10)
    add_holdfast_to_bmesh(bm, frames[0][0], get_stipe_radius(0.0))
    
    # Densely populate blades radiating in all directions along stipe
    num_blades = 260
    golden_angle = 137.507764 * (math.pi / 180.0)
    
    for k in range(num_blades):
        t_raw = k / (num_blades - 1)
        t = 0.03 + t_raw * 0.95
        
        P, T, N, B = sample_frame(frames, dt, t)
        r_stipe = get_stipe_radius(t)
        
        # Spiral distribution around stipe axis
        theta = k * golden_angle + random.uniform(-0.15, 0.15)
        R_out = (math.cos(theta) * N + math.sin(theta) * B).normalized()
        
        P_attach = P + R_out * (r_stipe * 0.85)
        
        # Envelope profile for leaf length and width along stipe
        if t < 0.12:
            size_env = 0.35 + 0.65 * (t / 0.12)
        elif t <= 0.82:
            size_env = 1.0 + 0.2 * math.sin(math.pi * ((t - 0.12) / 0.70))
        else:
            size_env = 0.25 + 0.75 * ((1.0 - t) / 0.18)
            
        L = (0.75 * size_env) * random.uniform(0.85, 1.15)
        W = (0.16 * size_env) * random.uniform(0.85, 1.15)
        
        # Angle blade outward & upward (feathery aquatic sweep)
        up_tilt = math.radians(random.uniform(25.0, 55.0))
        roll = math.radians(random.uniform(-25.0, 25.0))
        
        tilt_axis = R_out.cross(T).normalized()
        q_tilt = Quaternion(tilt_axis, up_tilt)
        Y_leaf = (q_tilt @ R_out).normalized()
        
        X_base = Y_leaf.cross(q_tilt @ T).normalized()
        if X_base.length < 0.001:
            X_base = R_out.cross(T).normalized()
            
        q_roll = Quaternion(Y_leaf, roll)
        X_leaf = (q_roll @ X_base).normalized()
        Z_leaf = X_leaf.cross(Y_leaf).normalized()
        
        mat_rot = Matrix((X_leaf, Y_leaf, Z_leaf)).transposed()
        
        wave_amp = W * random.uniform(0.12, 0.25)
        wave_freq = random.uniform(1.8, 3.2)
        phase = random.uniform(0.0, 2.0 * math.pi)
        arch = random.uniform(0.25, 0.65)
        
        add_blade_to_bmesh(bm, P_attach, mat_rot, L, W, wave_amp, wave_freq, phase, arch)

    # Mesh creation
    mesh = bpy.data.meshes.new("KelpFrondMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("KelpFrond", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Mild subdivision surface for smooth organic blades
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

build_kelp_frond()