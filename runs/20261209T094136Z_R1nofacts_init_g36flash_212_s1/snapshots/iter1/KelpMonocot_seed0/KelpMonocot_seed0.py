import bpy
import bmesh
from mathutils import Vector, Quaternion, Matrix
import math
import random

# Clear existing scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def get_stipe_point(t, total_height=7.5):
    """Calculates a smooth organic 3D curve point for the stipe."""
    z = t * total_height
    x = 0.35 * math.sin(t * math.pi * 2.2) + 0.12 * math.sin(t * math.pi * 4.5)
    y = 0.25 * math.cos(t * math.pi * 1.8) + 0.10 * math.cos(t * math.pi * 3.6)
    return Vector((x, y, z))

def get_stipe_radius(t):
    """Radius tapering from base to apex."""
    r_base = 0.11
    r_top = 0.022
    return r_base * (1.0 - 0.80 * (t ** 0.85))

def compute_stipe_frames(total_height=7.5, num_samples=120):
    """Computes smooth reference frames (Tangent, Normal, Binormal) along stipe."""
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
    """Interpolates frame position and orientation at parameter t."""
    t_clamped = max(0.0, min(1.0, t))
    idx_f = t_clamped / dt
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

def add_stipe_to_bmesh(bm, frames, dt, num_rings=100, ring_verts=12):
    """Generates the main central stipe cylinder with tapered profile."""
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
    
    # Apex cap to point
    top_pos = frames[-1][0] + frames[-1][1] * 0.08
    top_v = bm.verts.new(top_pos)
    top_ring = ring_grids[-1]
    for j in range(ring_verts):
        jn = (j + 1) % ring_verts
        f = bm.faces.new([top_ring[j], top_ring[jn], top_v])
        f.smooth = True

def add_holdfast_to_bmesh(bm, base_pos, base_r):
    """Adds small root-like tendrils (haptera) at the stipe base."""
    num_roots = 7
    for i in range(num_roots):
        angle = (i / num_roots) * 2.0 * math.pi + random.uniform(-0.12, 0.12)
        dir_vec = Vector((math.cos(angle), math.sin(angle), -0.2)).normalized()
        
        num_seg = 6
        prev_ring = None
        for s in range(num_seg + 1):
            st = s / num_seg
            r_dist = base_r * 0.6 + st * 0.38
            z_offset = - st * 0.22 - 0.04 * (st**2)
            p_center = base_pos + Vector((dir_vec.x * r_dist, dir_vec.y * r_dist, z_offset))
            rad = (base_r * 0.42) * (1.0 - 0.75 * st)
            
            ring = []
            for k in range(8):
                ra = (k / 8) * 2.0 * math.pi
                up = Vector((0, 0, 1))
                side = dir_vec.cross(up).normalized()
                norm = side.cross(dir_vec).normalized()
                offset = (math.cos(ra) * side + math.sin(ra) * norm) * rad
                ring.append(bm.verts.new(p_center + offset))
                
            if prev_ring:
                for k in range(8):
                    kn = (k + 1) % 8
                    f = bm.faces.new([prev_ring[k], prev_ring[kn], ring[kn], ring[k]])
                    f.smooth = True
            prev_ring = ring
            
        # Root tip
        tip_v = bm.verts.new(p_center + dir_vec * 0.03)
        for k in range(8):
            kn = (k + 1) % 8
            f = bm.faces.new([prev_ring[k], prev_ring[kn], tip_v])
            f.smooth = True

def add_blade_to_bmesh(bm, origin, mat_rot, L, W, ripple_amp, ripple_freq, phase, droop):
    """Generates a slender, wavy blade-like leaf with a float bulb at its base."""
    v_segments = 14
    u_segments = 4
    leaf_verts_grid = []
    
    for vi in range(v_segments):
        v = vi / v_segments
        
        # Width and float bulb (pneumatocyst) profile
        if v < 0.05:
            w_curr = W * (0.15 + 0.85 * (v / 0.05))
            bulb_z = 0.0
        elif v < 0.16:
            bv = (v - 0.05) / 0.11
            bulb_shape = math.sin(math.pi * bv)
            w_curr = W * (1.0 + 0.65 * bulb_shape)
            bulb_z = W * 0.55 * bulb_shape
        else:
            v_body = (v - 0.16) / 0.84
            w_curr = W * math.sin(math.pi * (v_body ** 0.55)) * ((1.0 - v_body) ** 0.35)
            bulb_z = 0.0
            
        w_curr = max(w_curr, W * 0.04)
        
        # Downward droop curvature along length
        angle = (v ** 1.25) * droop
        y_local = v * L * math.cos(angle)
        z_droop = - v * L * math.sin(angle)
        
        row_verts = []
        for ui in range(u_segments + 1):
            u = -1.0 + 2.0 * (ui / u_segments)
            x_local = u * (w_curr / 2.0)
            
            # Central midrib ridge
            z_mid = (1.0 - abs(u)**1.4) * (w_curr * 0.11)
            
            # Undulating frill margin on outer edges
            margin = (abs(u)) ** 1.6
            z_wave = margin * ripple_amp * math.sin(2.0 * math.pi * ripple_freq * v + phase)
            
            # Bulb 3D thickness
            z_bulb = bulb_z * math.sqrt(max(0.0, 1.0 - u**2))
            
            z_local = z_droop + z_mid + z_wave + z_bulb
            p_world = origin + mat_rot @ Vector((x_local, y_local, z_local))
            row_verts.append(bm.verts.new(p_world))
            
        leaf_verts_grid.append(row_verts)
        
    # Blade tip vertex
    v_tip_val = 1.0
    angle_tip = (v_tip_val ** 1.25) * droop
    y_tip = v_tip_val * L * math.cos(angle_tip)
    z_tip = - v_tip_val * L * math.sin(angle_tip)
    p_tip_world = origin + mat_rot @ Vector((0.0, y_tip, z_tip))
    v_tip = bm.verts.new(p_tip_world)
    
    # Quads for body
    for vi in range(v_segments - 1):
        r1 = leaf_verts_grid[vi]
        r2 = leaf_verts_grid[vi + 1]
        for ui in range(u_segments):
            f = bm.faces.new([r1[ui], r1[ui+1], r2[ui+1], r2[ui]])
            f.smooth = True
            
    # Triangles connecting last row to sharp tip
    r_last = leaf_verts_grid[-1]
    for ui in range(u_segments):
        f = bm.faces.new([r_last[ui], r_last[ui+1], v_tip])
        f.smooth = True

def build_kelp_frond():
    """Main routine building complete kelp plant geometry."""
    bm = bmesh.new()
    random.seed(42)  # Deterministic organic variation
    
    stipe_height = 7.5
    frames, dt = compute_stipe_frames(stipe_height, num_samples=130)
    
    # Create central stipe and holdfast base
    add_stipe_to_bmesh(bm, frames, dt, num_rings=110, ring_verts=12)
    add_holdfast_to_bmesh(bm, frames[0][0], get_stipe_radius(0.0))
    
    # Dense leaf population radiating along entire length
    num_blades = 220
    golden_angle = 137.507764 * (math.pi / 180.0)
    
    for k in range(num_blades):
        # Normalized distribution along height
        t_base = k / (num_blades - 1)
        t = 0.035 + t_base * 0.945
        t_jittered = max(0.02, min(0.99, t + random.uniform(-0.002, 0.002)))
        
        P, T, N, B = sample_frame(frames, dt, t_jittered)
        r_stipe = get_stipe_radius(t_jittered)
        
        # Radiating spiral direction around stipe axis
        theta = k * golden_angle + random.uniform(-0.10, 0.10)
        R_out = (math.cos(theta) * N + math.sin(theta) * B).normalized()
        
        # Attachment point slightly inside stipe surface
        P_attach = P + R_out * (r_stipe * 0.82)
        
        # Blade sizing envelope (small at base, large mid-section, tapering at apex)
        if t < 0.15:
            size_factor = 0.4 + 0.6 * (t / 0.15)
        elif t <= 0.80:
            size_factor = 1.0 + 0.22 * math.sin(math.pi * ((t - 0.15) / 0.65))
        else:
            size_factor = 0.25 + 0.75 * ((1.0 - t) / 0.20)
            
        L = (1.05 * size_factor) * random.uniform(0.88, 1.12)
        W = (L * 0.092) * random.uniform(0.90, 1.10)
        
        # Orientation: upward angle from stipe + random twist
        phi_up = math.radians(random.uniform(32.0, 52.0))
        roll = math.radians(random.uniform(-16.0, 16.0))
        
        # Construct orientation matrix
        tilt_axis = R_out.cross(T).normalized()
        q_tilt = Quaternion(tilt_axis, phi_up)
        Y_leaf = (q_tilt @ R_out).normalized()
        
        X_base = Y_leaf.cross(q_tilt @ T).normalized()
        if X_base.length < 0.001:
            X_base = R_out.cross(T).normalized()
            
        q_roll = Quaternion(Y_leaf, roll)
        X_leaf = (q_roll @ X_base).normalized()
        Z_leaf = X_leaf.cross(Y_leaf).normalized()
        
        mat_rot = Matrix((X_leaf, Y_leaf, Z_leaf)).transposed()
        
        # Blade wave and droop properties
        ripple_amp = L * random.uniform(0.028, 0.048)
        ripple_freq = random.uniform(2.6, 4.0)
        phase = random.uniform(0.0, 2.0 * math.pi)
        droop = random.uniform(0.32, 0.62)
        
        add_blade_to_bmesh(bm, P_attach, mat_rot, L, W, ripple_amp, ripple_freq, phase, droop)

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new("KelpFrondMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("KelpFrond", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Select object and make active
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Add Subdivision Surface modifier for smooth aquatic geometry
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

build_kelp_frond()
