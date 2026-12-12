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
stem_base_radius = 0.0050   # Base stem radius
stem_top_radius = 0.0010    # Top stem radius
stem_subdivs = 100          # Vertical subdivisions along stem
stem_sides = 12             # Circular resolution of stem cross section

# Trajectory for natural central stem sway
def get_stem_point(t):
    """Returns center position of the main stem at normalized height t (0 to 1)."""
    z = stem_height * t
    x = 0.12 * (t ** 1.7) + 0.025 * math.sin(t * math.pi * 2.2)
    y = 0.05 * (t ** 1.3) + 0.015 * math.cos(t * math.pi * 1.8)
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

# Heights along stem for culm nodes (leaf attachment joints)
node_ts = [0.10, 0.22, 0.35, 0.48, 0.61, 0.73]

# -----------------------------------------------------------------------------
# 1. Build Main Stem & Bulging Nodes
# -----------------------------------------------------------------------------
stem_ring_verts = []

for i in range(stem_subdivs + 1):
    t = i / stem_subdivs
    pos, tangent, normal, binormal = get_stem_frame(t)
    
    # Smooth radius interpolation with tapering toward top
    r = stem_base_radius * (1.0 - 0.80 * (t ** 0.85))
    
    # Node bulges at joint heights
    node_factor = 1.0
    for nt in node_ts:
        dist = abs(t - nt)
        if dist < 0.015:
            node_factor = 1.0 + 0.32 * math.cos(dist / 0.015 * (math.pi / 2))
    r *= node_factor
    
    ring = []
    for s in range(stem_sides):
        angle = (2.0 * math.pi * s) / stem_sides
        offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
        v = bm.verts.new(pos + offset)
        ring.append(v)
    stem_ring_verts.append(ring)

# Connect stem rings with smooth quad faces
for i in range(stem_subdivs):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i + 1]
    for s in range(stem_sides):
        s_next = (s + 1) % stem_sides
        f = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
        f.smooth = True

# Bottom cap
bm.faces.new(reversed(stem_ring_verts[0])).smooth = True
# Top cap
bm.faces.new(stem_ring_verts[-1]).smooth = True

# -----------------------------------------------------------------------------
# 2. Build Sheaths & Flat Ribbon-Like Leaf Blades
# -----------------------------------------------------------------------------
base_angle = random.uniform(0, math.pi * 2)

for k, nt in enumerate(node_ts):
    node_pos, tangent, normal, binormal = get_stem_frame(nt)
    
    # Distichous (alternate) leaf direction around stem
    angle = base_angle + k * math.pi + random.uniform(-0.15, 0.15)
    out_dir = (math.cos(angle) * normal + math.sin(angle) * binormal).normalized()
    side_dir = tangent.cross(out_dir).normalized()
    
    # --- Sheath wrapping closely around the stem below node ---
    sheath_height = 0.040
    sheath_subdivs = 5
    sheath_rings = []
    for s_idx in range(sheath_subdivs + 1):
        s_t = nt - (s_idx / sheath_subdivs) * (sheath_height / stem_height)
        s_t = max(0.001, s_t)
        spos, stang, snorm, sbinorm = get_stem_frame(s_t)
        sr = stem_base_radius * (1.0 - 0.80 * (s_t ** 0.85)) * 1.12
        
        s_ring = []
        for s in range(stem_sides):
            angle_s = (2.0 * math.pi * s) / stem_sides
            offset = (math.cos(angle_s) * snorm + math.sin(angle_s) * sbinorm) * sr
            v = bm.verts.new(spos + offset)
            s_ring.append(v)
        sheath_rings.append(s_ring)
        
    for s_idx in range(sheath_subdivs):
        sr1 = sheath_rings[s_idx]
        sr2 = sheath_rings[s_idx + 1]
        for s in range(stem_sides):
            s_next = (s + 1) % stem_sides
            f = bm.faces.new([sr1[s], sr1[s_next], sr2[s_next], sr2[s]])
            f.smooth = True

    # --- Ribbon Leaf Blade ---
    height_factor = 1.0 - 0.35 * abs(nt - 0.35)
    leaf_length = 0.34 + 0.16 * height_factor   # 35 to 50 cm long leaves
    leaf_max_width = 0.022 * (1.0 - 0.25 * nt) # 1.6 to 2.2 cm wide ribbon blade
    
    blade_subdivs = 26
    profile_res = 5  # 5 cross-section points across blade width
    
    up_dir = Vector((0, 0, 1))
    growth_dir = (out_dir * 0.75 + tangent * 0.65).normalized()
    
    # Compute spine trajectory points with arch and droop
    spine_pts = []
    spine_normals = []
    spine_binormals = []
    
    curr_pt = node_pos + out_dir * (stem_base_radius * 1.1)
    curr_dir = growth_dir.copy()
    step_len = leaf_length / blade_subdivs
    
    for step in range(blade_subdivs + 1):
        s = step / blade_subdivs  # 0.0 at sheath attachment, 1.0 at tip
        
        if step > 0:
            # Gravity droop increases toward leaf tip
            droop_force = Vector((0, 0, -1.35 * (s ** 1.8)))
            curr_dir = (curr_dir + droop_force * (step_len * 1.5)).normalized()
            curr_pt = curr_pt + curr_dir * step_len
            
        spine_pts.append(curr_pt.copy())
        
        # Local orientation frame across blade surface
        b_norm = curr_dir.cross(up_dir)
        if b_norm.length < 1e-4:
            b_norm = side_dir.copy()
        else:
            b_norm = b_norm.normalized()
        n_norm = b_norm.cross(curr_dir).normalized()
        
        spine_binormals.append(b_norm)
        spine_normals.append(n_norm)
        
    # Build wide ribbon profile grid along blade spine
    blade_grid = []
    for step in range(blade_subdivs):
        s = step / blade_subdivs
        pt = spine_pts[step]
        b_norm = spine_binormals[step]
        n_norm = spine_normals[step]
        
        # Blade width profile: starts wide at sheath, reaches max width at 25%, tapers to tip
        if s < 0.25:
            w = leaf_max_width * (0.55 + 0.45 * (s / 0.25))
        else:
            w = leaf_max_width * math.cos(((s - 0.25) / 0.75) * (math.pi / 2.0))
        w = max(w, 0.0012)
        
        # V-shaped crease along midrib center
        v_depth = 0.18 * w
        
        row = []
        u_coords = [-1.0, -0.5, 0.0, 0.5, 1.0]
        for p_idx, u in enumerate(u_coords):
            v_offset = (1.0 - abs(u)) * v_depth
            v_pos = pt + b_norm * (u * w * 0.5) + n_norm * v_offset
            v = bm.verts.new(v_pos)
            row.append(v)
        blade_grid.append(row)
        
    # Single sharp tip vertex at blade end
    tip_pt = spine_pts[blade_subdivs]
    tip_vert = bm.verts.new(tip_pt)
    
    # Connect profile grid into flat ribbon quad surface
    for step in range(blade_subdivs - 1):
        r1 = blade_grid[step]
        r2 = blade_grid[step + 1]
        for p_idx in range(profile_res - 1):
            f = bm.faces.new([r1[p_idx], r1[p_idx + 1], r2[p_idx + 1], r2[p_idx]])
            f.smooth = True
            
    # Connect last profile row to tip vertex with clean triangles
    r_last = blade_grid[blade_subdivs - 1]
    for p_idx in range(profile_res - 1):
        f = bm.faces.new([r_last[p_idx], r_last[p_idx + 1], tip_vert])
        f.smooth = True

# -----------------------------------------------------------------------------
# 3. Build Terminal Seed Head (Inflorescence / Wild Spikelets)
# -----------------------------------------------------------------------------
seed_zone_start = 0.76
num_spikelets = 50
golden_angle = 137.5 * (math.pi / 180.0)

for i in range(num_spikelets):
    frac = i / float(num_spikelets)
    t = seed_zone_start + frac * (0.99 - seed_zone_start)
    
    sp_pos, sp_tangent, sp_normal, sp_binormal = get_stem_frame(t)
    
    # Spiral arrangement around stem
    sp_angle = i * golden_angle
    sp_dir = (math.cos(sp_angle) * sp_normal + math.sin(sp_angle) * sp_binormal).normalized()
    
    # Pedicel attachment
    pedicel_len = 0.006 + 0.008 * (1.0 - frac)
    sp_base = sp_pos + sp_dir * (stem_top_radius * 1.1)
    sp_tip = sp_base + (sp_dir * 0.7 + Vector((0, 0, 0.7))).normalized() * pedicel_len
    
    # Grain Husk (3D Swollen Pod)
    grain_len = 0.009 + random.uniform(0.0, 0.002)
    grain_w = 0.0028
    
    g_dir = (sp_dir * 0.4 + Vector((0, 0, 0.9))).normalized()
    g_side = g_dir.cross(Vector((0, 0, 1))).normalized()
    if g_side.length < 1e-4:
        g_side = Vector((1, 0, 0))
    g_up = g_side.cross(g_dir).normalized()
    
    g_base = sp_tip
    g_top = sp_tip + g_dir * grain_len
    g_mid = sp_tip + g_dir * (grain_len * 0.4)
    
    v_g_base = bm.verts.new(g_base)
    v_g_top = bm.verts.new(g_top)
    
    grain_sides = 6
    mid_ring = []
    for gs in range(grain_sides):
        ga = (2.0 * math.pi * gs) / grain_sides
        goff = (math.cos(ga) * g_side + math.sin(ga) * g_up) * grain_w
        mid_ring.append(bm.verts.new(g_mid + goff))
        
    for gs in range(grain_sides):
        gs_next = (gs + 1) % grain_sides
        f1 = bm.faces.new([v_g_base, mid_ring[gs], mid_ring[gs_next]])
        f2 = bm.faces.new([mid_ring[gs_next], mid_ring[gs], v_g_top])
        f1.smooth = True
        f2.smooth = True
        
    # Long thin 3D Awn extending from grain tip (watertight tapered spike)
    awn_len = 0.024 + 0.012 * (1.0 - frac)
    awn_dir = (g_dir + Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), 0.25))).normalized()
    awn_tip_pos = g_top + awn_dir * awn_len
    v_awn_tip = bm.verts.new(awn_tip_pos)
    
    awn_r = 0.0005
    awn_base_verts = []
    for ab_i in range(3):
        ab_angle = (2.0 * math.pi * ab_i) / 3.0
        ab_off = (math.cos(ab_angle) * g_side + math.sin(ab_angle) * g_up) * awn_r
        awn_base_verts.append(bm.verts.new(g_top + ab_off))
        
    for ab_i in range(3):
        ab_next = (ab_i + 1) % 3
        f_base = bm.faces.new([v_g_top, awn_base_verts[ab_i], awn_base_verts[ab_next]])
        f_tip = bm.faces.new([awn_base_verts[ab_i], awn_base_verts[ab_next], v_awn_tip])
        f_base.smooth = True
        f_tip.smooth = True

# -----------------------------------------------------------------------------
# Finalize Mesh and Apply Modifiers
# -----------------------------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

# Solidify modifier gives thin physical thickness to leaf ribbons
solid_mod = obj.modifiers.new(name="LeafThickness", type='SOLIDIFY')
solid_mod.thickness = 0.0005  # 0.5 mm paper-thin ribbon thickness
solid_mod.use_even_offset = True

# Subsurf modifier for organic smoothness
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
