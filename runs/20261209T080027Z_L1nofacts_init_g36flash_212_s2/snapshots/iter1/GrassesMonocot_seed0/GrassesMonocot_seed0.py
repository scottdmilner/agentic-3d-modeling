import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene
if bpy.context.object:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

# Set random seed for natural reproducibility
random.seed(42)

# Create mesh and object
mesh = bpy.data.meshes.new("GrassStalkMesh")
obj = bpy.data.objects.new("GrassStalk", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# -----------------------------------------------------------------------------
# Parameters
# -----------------------------------------------------------------------------
stem_height = 1.15         # Total height in meters
stem_base_radius = 0.0050  # Base stem radius (5mm)
stem_top_radius = 0.0009   # Top stem radius (0.9mm)
stem_subdivs = 90         # Vertical subdivisions along stem
stem_sides = 10           # Circular resolution of stem cross section

def get_stem_point(t):
    """Returns center position of the main stem at normalized height t (0 to 1)."""
    z = stem_height * t
    # Natural Arch and gentle sway curve
    x = 0.11 * (t ** 1.6) + 0.016 * math.sin(t * math.pi * 2.2)
    y = 0.035 * (t ** 1.3) + 0.010 * (math.cos(t * math.pi * 1.8) - 1.0)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Calculates local coordinate frame (position, tangent, normal, binormal) at t."""
    eps = 0.001
    p0 = get_stem_point(max(0.0, t - eps))
    p1 = get_stem_point(min(1.0, t + eps))
    tangent = (p1 - p0).normalized()
    
    up = Vector((0, 0, 1))
    binormal = tangent.cross(up)
    if binormal.length < 1e-4:
        binormal = Vector((1, 0, 0))
    else:
        binormal = binormal.normalized()
    normal = binormal.cross(tangent).normalized()
    
    return get_stem_point(t), tangent, normal, binormal

# -----------------------------------------------------------------------------
# 1. Build Central Culm Stem & Swollen Nodes
# -----------------------------------------------------------------------------
# Node heights along stem (all well above ground level z >= 0.18m)
node_ts = [0.16, 0.30, 0.44, 0.58, 0.70]

stem_ring_verts = []

for i in range(stem_subdivs + 1):
    t = i / stem_subdivs
    pos, tangent, normal, binormal = get_stem_frame(t)
    
    # Tapered radius interpolation
    r = stem_base_radius * (1.0 - 0.82 * (t ** 0.85))
    
    # Swollen joint nodes
    node_factor = 1.0
    for nt in node_ts:
        dist = abs(t - nt)
        if dist < 0.016:
            node_factor = 1.0 + 0.32 * math.cos(dist / 0.016 * (math.pi / 2.0))
    r *= node_factor
    
    # Generate ring vertices
    ring = []
    for s in range(stem_sides):
        angle = (2.0 * math.pi * s) / stem_sides
        offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
        v = bm.verts.new(pos + offset)
        ring.append(v)
    stem_ring_verts.append(ring)

# Connect stem rings with faces
for i in range(stem_subdivs):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i + 1]
    for s in range(stem_sides):
        s_next = (s + 1) % stem_sides
        f = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
        f.smooth = True

# Bottom cap at ground level
bm.faces.new(reversed(stem_ring_verts[0])).smooth = True

# -----------------------------------------------------------------------------
# 2. Build 3D Ribbon Leaf Blades & Sheaths
# -----------------------------------------------------------------------------
base_angle = random.uniform(0, math.pi * 2)

for k, nt in enumerate(node_ts):
    node_pos, tangent, normal, binormal = get_stem_frame(nt)
    
    # Alternate leaf placement around stem
    angle = base_angle + k * math.pi + random.uniform(-0.18, 0.18)
    out_dir = (math.cos(angle) * normal + math.sin(angle) * binormal).normalized()
    side_dir = tangent.cross(out_dir).normalized()
    
    # --- A. Sheath wrapping stem below node ---
    sheath_subdivs = 5
    sheath_height_t = 0.035
    sheath_rings = []
    
    for s_i in range(sheath_subdivs + 1):
        st = max(0.001, nt - (s_i / sheath_subdivs) * sheath_height_t)
        spos, stang, snorm, sbinorm = get_stem_frame(st)
        sr = stem_base_radius * (1.0 - 0.82 * (st ** 0.85)) * 1.08
        
        s_ring = []
        for s in range(stem_sides):
            angle_s = (2.0 * math.pi * s) / stem_sides
            offset = (math.cos(angle_s) * snorm + math.sin(angle_s) * sbinorm) * sr
            v = bm.verts.new(spos + offset)
            s_ring.append(v)
        sheath_rings.append(s_ring)
        
    for s_i in range(sheath_subdivs):
        sr1 = sheath_rings[s_i]
        sr2 = sheath_rings[s_i + 1]
        for s in range(stem_sides):
            s_next = (s + 1) % stem_sides
            f = bm.faces.new([sr1[s], sr1[s_next], sr2[s_next], sr2[s]])
            f.smooth = True

    # --- B. Flat, Tapered 3D Ribbon Leaf Blade ---
    leaf_len = 0.38 * (1.0 - 0.35 * abs(nt - 0.45))
    leaf_max_width = 0.013 * (1.0 - 0.25 * nt)
    leaf_subdivs = 24
    num_prof = 5  # 5 vertices across blade width for V-shaped midrib
    
    # Spine trajectory calculation
    spine_pts = []
    for step in range(leaf_subdivs + 1):
        s = step / leaf_subdivs
        
        # Blade arches upward, outward, and gently droops
        arch_out = leaf_len * (0.68 * (s ** 1.1))
        arch_up = leaf_len * (0.55 * s - 0.32 * (s ** 1.8))
        sway = leaf_len * 0.05 * math.sin(s * math.pi)
        
        pt = node_pos + out_dir * arch_out + Vector((0, 0, arch_up)) + side_dir * sway
        spine_pts.append(pt)

    top_grid = []
    bot_grid = []
    
    for step in range(leaf_subdivs + 1):
        s = step / leaf_subdivs
        pt = spine_pts[step]
        
        # Local spine orientation frame
        if step < leaf_subdivs:
            t_dir = (spine_pts[step + 1] - pt).normalized()
        else:
            t_dir = (pt - spine_pts[step - 1]).normalized()
            
        b_dir = t_dir.cross(Vector((0, 0, 1)))
        if b_dir.length < 1e-4:
            b_dir = side_dir
        else:
            b_dir = b_dir.normalized()
        n_dir = b_dir.cross(t_dir).normalized()
        
        # Width tapering profile (narrow at base, widens, tapers to tip)
        w = leaf_max_width * (math.sin(s * (math.pi ** 0.6)) ** 0.75) * ((1.0 - 0.85 * s) ** 0.35) + 0.0025 * (1.0 - s)
        if s > 0.92:
            w *= (1.0 - s) / 0.08
            
        v_fold = -0.22 * w  # V-shaped midrib crease depth
        thickness = 0.00045 * (1.0 - 0.5 * s)  # Real 3D blade thickness
        
        u_factors = [-1.0, -0.5, 0.0, 0.5, 1.0]
        h_factors = [0.0, 0.5, 1.0, 0.5, 0.0]  # Midrib fold intensity across width
        
        top_row = []
        bot_row = []
        
        for p_idx in range(num_prof):
            u = u_factors[p_idx]
            h = v_fold * h_factors[p_idx]
            
            offset = b_dir * (u * w * 0.5) + n_dir * h
            v_top = bm.verts.new(pt + offset + n_dir * (thickness * 0.5))
            v_bot = bm.verts.new(pt + offset - n_dir * (thickness * 0.5))
            top_row.append(v_top)
            bot_row.append(v_bot)
            
        top_grid.append(top_row)
        bot_grid.append(bot_row)

    # Build 3D leaf blade quads (Top surface, Bottom surface, and Side edges)
    for step in range(leaf_subdivs):
        t1, t2 = top_grid[step], top_grid[step + 1]
        b1, b2 = bot_grid[step], bot_grid[step + 1]
        
        for p in range(num_prof - 1):
            # Top surface
            f_top = bm.faces.new([t1[p], t1[p + 1], t2[p + 1], t2[p]])
            f_top.smooth = True
            
            # Bottom surface
            f_bot = bm.faces.new([b1[p], b2[p], b2[p + 1], b1[p + 1]])
            f_bot.smooth = True
            
        # Left edge
        f_left = bm.faces.new([t1[0], t2[0], b2[0], b1[0]])
        f_left.smooth = True
        
        # Right edge
        p_last = num_prof - 1
        f_right = bm.faces.new([t1[p_last], b1[p_last], b2[p_last], t2[p_last]])
        f_right.smooth = True

    # Base cap at leaf attachment
    base_top, base_bot = top_grid[0], bot_grid[0]
    for p in range(num_prof - 1):
        f_cap = bm.faces.new([base_top[p], base_bot[p], base_bot[p + 1], base_top[p + 1]])
        f_cap.smooth = True

    # Tip cap at leaf end
    tip_top, tip_bot = top_grid[leaf_subdivs], bot_grid[leaf_subdivs]
    for p in range(num_prof - 1):
        f_cap = bm.faces.new([tip_top[p], tip_top[p + 1], tip_bot[p + 1], tip_bot[p]])
        f_cap.smooth = True

# -----------------------------------------------------------------------------
# 3. Build Connected Terminal Inflorescence (Pedicels + Grains + Awns)
# -----------------------------------------------------------------------------
seed_zone_start = 0.68
seed_zone_end = 0.98
num_seed_levels = 14

for level in range(num_seed_levels):
    t_level = seed_zone_start + (level / float(num_seed_levels - 1)) * (seed_zone_end - seed_zone_start)
    stem_pos, stem_tangent, stem_normal, stem_binormal = get_stem_frame(t_level)
    r_stem_at_t = stem_base_radius * (1.0 - 0.82 * (t_level ** 0.85))
    
    num_branches = 3 + (level % 2)  # 3 or 4 branchlets per whorl level
    
    for b in range(num_branches):
        b_angle = (level * 137.5 * math.pi / 180.0) + (b * 2.0 * math.pi / num_branches)
        out_v = (math.cos(b_angle) * stem_normal + math.sin(b_angle) * stem_binormal).normalized()
        
        # Base point connected directly to main stem surface
        p_start = stem_pos + out_v * r_stem_at_t
        
        ped_len = 0.014 + 0.016 * (1.0 - level / num_seed_levels) + random.uniform(-0.002, 0.002)
        grain_len = 0.008 + random.uniform(0.0, 0.002)
        awn_len = 0.024 + 0.012 * (1.0 - level / num_seed_levels) + random.uniform(-0.003, 0.003)
        
        # Growth direction vectors
        dir_ped = (out_v * 0.6 + stem_tangent * 0.8).normalized()
        dir_grain = (dir_ped * 0.7 + Vector((0, 0, 0.5))).normalized()
        dir_awn = (dir_grain + Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), 0.35))).normalized()
        
        # Key positions along continuous branch assembly
        p0 = p_start                                          # Pedicel Base (on stem)
        p1 = p0 + dir_ped * (ped_len * 0.5)                  # Pedicel Mid
        p2 = p0 + dir_ped * ped_len                          # Pedicel Tip / Grain Base
        p3 = p2 + dir_grain * (grain_len * 0.45)             # Grain Mid Belly
        p4 = p2 + dir_grain * grain_len                      # Grain Tip / Awn Base
        p5 = p4 + dir_awn * (awn_len * 0.5)                  # Awn Mid
        p6 = p4 + dir_awn * awn_len                          # Awn Tip
        
        # Profile nodes definition: (position, radius, flattening_factor)
        branch_nodes = [
            (p0, 0.00060, 1.0),
            (p1, 0.00045, 1.0),
            (p2, 0.00040, 1.0),
            (p3, 0.00160, 0.55),  # Flattened grain husk belly
            (p4, 0.00045, 0.80),
            (p5, 0.00025, 1.0),
            (p6, 0.00008, 1.0)   # Fine awn tip
        ]
        
        # Build 4-sided tubular rings along entire connected spikelet branch
        branch_rings = []
        for node_idx, (pos, rad, flat_f) in enumerate(branch_nodes):
            if node_idx < len(branch_nodes) - 1:
                t_vec = (branch_nodes[node_idx + 1][0] - pos).normalized()
            else:
                t_vec = (pos - branch_nodes[node_idx - 1][0]).normalized()
                
            b_vec = t_vec.cross(Vector((0, 0, 1)))
            if b_vec.length < 1e-4:
                b_vec = out_v
            else:
                b_vec = b_vec.normalized()
            n_vec = b_vec.cross(t_vec).normalized()
            
            # 4 vertices per ring
            v0 = bm.verts.new(pos + b_vec * (rad * flat_f))
            v1 = bm.verts.new(pos + n_vec * rad)
            v2 = bm.verts.new(pos - b_vec * (rad * flat_f))
            v3 = bm.verts.new(pos - n_vec * rad)
            branch_rings.append([v0, v1, v2, v3])
            
        # Bridge rings to form continuous 3D solid geometry (Pedicel -> Grain -> Awn)
        for r_i in range(len(branch_nodes) - 1):
            ringA = branch_rings[r_i]
            ringB = branch_rings[r_i + 1]
            for v_k in range(4):
                v_k_next = (v_k + 1) % 4
                f = bm.faces.new([ringA[v_k], ringA[v_k_next], ringB[v_k_next], ringB[v_k]])
                f.smooth = True
                
        # Caps for base attachment and awn tip
        bm.faces.new(branch_rings[0]).smooth = True
        bm.faces.new(reversed(branch_rings[-1])).smooth = True

# -----------------------------------------------------------------------------
# Finalize Mesh and Object Modifiers
# -----------------------------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

# Add smooth subdivision surface for organic fluidity
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# Ensure origin is at base (0,0,0) and object is active
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)