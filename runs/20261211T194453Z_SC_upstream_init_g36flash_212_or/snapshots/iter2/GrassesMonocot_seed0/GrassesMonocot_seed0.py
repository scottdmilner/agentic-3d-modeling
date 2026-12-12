import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
if bpy.context.object:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

random.seed(101)

# Create main mesh and object
mesh = bpy.data.meshes.new("GrassStalkMesh")
obj = bpy.data.objects.new("GrassStalk", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Parameters
stem_height = 1.0
stem_base_r = 0.006
stem_top_r = 0.0015
stem_subdivs = 60
stem_sides = 12

def get_stem_pos(t):
    """Calculates gentle organic curve of the stem."""
    z = t * stem_height
    x = 0.10 * (t ** 1.6) + 0.02 * math.sin(t * math.pi * 2.0)
    y = 0.04 * (t ** 1.3) + 0.01 * math.cos(t * math.pi * 1.5)
    return Vector((x, y, z))

def get_stem_frame(t):
    eps = 0.001
    p0 = get_stem_pos(max(0.0, t - eps))
    p1 = get_stem_pos(min(1.0, t + eps))
    tangent = (p1 - p0).normalized()
    
    up = Vector((0, 0, 1))
    binormal = tangent.cross(up)
    if binormal.length < 1e-4:
        binormal = Vector((1, 0, 0))
    else:
        binormal.normalize()
    normal = binormal.cross(tangent).normalized()
    return get_stem_pos(t), tangent, normal, binormal

# Nodes placement (height fractions along stem)
node_ts = [0.15, 0.30, 0.45, 0.60, 0.72]

# -----------------------------------------------------------------------------
# 1. Build Stem Mesh
# -----------------------------------------------------------------------------
stem_rings = []
for i in range(stem_subdivs + 1):
    t = i / stem_subdivs
    pos, tangent, normal, binormal = get_stem_frame(t)
    
    # Smooth stem tapering
    r = stem_base_r * (1.0 - 0.75 * t)
    
    # Slight node bulging
    for nt in node_ts:
        dist = abs(t - nt)
        if dist < 0.015:
            r *= 1.0 + 0.25 * math.cos(dist / 0.015 * (math.pi / 2))
            
    ring = []
    for s in range(stem_sides):
        angle = (2.0 * math.pi * s) / stem_sides
        off = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
        ring.append(bm.verts.new(pos + off))
    stem_rings.append(ring)

# Connect stem faces
for i in range(stem_subdivs):
    r1 = stem_rings[i]
    r2 = stem_rings[i + 1]
    for s in range(stem_sides):
        sn = (s + 1) % stem_sides
        f = bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
        f.smooth = True

# Cap stem bottom
bm.faces.new(reversed(stem_rings[0])).smooth = True

# -----------------------------------------------------------------------------
# 2. Build Alternating Leaf Blades
# -----------------------------------------------------------------------------
base_angle = random.uniform(0, math.pi * 2)

for idx, nt in enumerate(node_ts):
    node_pos, tangent, normal, binormal = get_stem_frame(nt)
    
    # Alternate directions (180 deg offset + slight variation)
    angle = base_angle + idx * math.pi + random.uniform(-0.15, 0.15)
    leaf_dir = (math.cos(angle) * normal + math.sin(angle) * binormal).normalized()
    leaf_side = leaf_dir.cross(Vector((0, 0, 1))).normalized()
    
    leaf_len = 0.32 * (1.0 - 0.3 * nt)
    leaf_max_w = 0.018 * (1.0 - 0.2 * nt)  # Substantial leaf blade width
    
    leaf_subdivs = 20
    leaf_grid = []
    
    for step in range(leaf_subdivs + 1):
        s = step / leaf_subdivs
        
        # Natural upward arch then outward gracefully drooping curve
        out_dist = leaf_len * (0.1 * s + 0.9 * (1.0 - math.cos(s * math.pi * 0.45)))
        up_dist = leaf_len * (0.6 * s - 0.7 * (s ** 2.2))
        
        # Keep leaf tips above ground
        pt = node_pos + leaf_dir * out_dist + Vector((0, 0, up_dist))
        
        # Blade width shape profile (tapered base, wide mid, sharp tip)
        if s < 0.1:
            w = leaf_max_w * (0.4 + 0.6 * (s / 0.1))
        else:
            w = leaf_max_w * math.sin((1.0 - (s - 0.1) / 0.9) * (math.pi / 2))
            
        # V-shape cross-section fold
        v_fold = 0.25 * w
        
        # 5 cross-section vertices across width
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]
        z_offsets = [0.0, v_fold * 0.5, -v_fold * 0.2, v_fold * 0.5, 0.0]
        
        row = []
        for u, z_off in zip(u_vals, z_offsets):
            vert_pos = pt + leaf_side * (u * w * 0.5) + Vector((0, 0, z_off))
            row.append(bm.verts.new(vert_pos))
        leaf_grid.append(row)
        
    # Create leaf faces
    for step in range(leaf_subdivs):
        r1 = leaf_grid[step]
        r2 = leaf_grid[step + 1]
        for p in range(4):
            f = bm.faces.new([r1[p], r1[p + 1], r2[p + 1], r2[p]])
            f.smooth = True

    # Build Sheath around stem node
    sheath_h = 0.035
    sheath_sub = 4
    sheath_rings = []
    for s_i in range(sheath_sub + 1):
        st = max(0.01, nt - (s_i / sheath_sub) * (sheath_h / stem_height))
        sp, stang, snorm, sbin = get_stem_frame(st)
        sr = stem_base_r * (1.0 - 0.75 * st) * 1.12
        
        sring = []
        for s in range(stem_sides):
            sa = (2.0 * math.pi * s) / stem_sides
            soff = (math.cos(sa) * snorm + math.sin(sa) * sbin) * sr
            sring.append(bm.verts.new(sp + soff))
        sheath_rings.append(sring)
        
    for s_i in range(sheath_sub):
        sr1 = sheath_rings[s_i]
        sr2 = sheath_rings[s_i + 1]
        for s in range(stem_sides):
            sn = (s + 1) % stem_sides
            f = bm.faces.new([sr1[s], sr1[sn], sr2[sn], sr2[s]])
            f.smooth = True

# -----------------------------------------------------------------------------
# 3. Build Inflorescence / Seed Spikelets at Stalk Top
# -----------------------------------------------------------------------------
seed_start_t = 0.76
num_spikelets = 36
golden_angle = 137.5 * (math.pi / 180.0)

for i in range(num_spikelets):
    frac = i / float(num_spikelets)
    st = seed_start_t + frac * (0.98 - seed_start_t)
    sp_pos, sp_tangent, sp_normal, sp_binormal = get_stem_frame(st)
    
    rot_a = i * golden_angle
    sp_dir = (math.cos(rot_a) * sp_normal + math.sin(rot_a) * sp_binormal).normalized()
    
    # Small stem branch (pedicel)
    pedicel_len = 0.008 + 0.006 * (1.0 - frac)
    g_base = sp_pos + sp_dir * (stem_top_r * 1.5)
    g_tip = g_base + sp_dir * pedicel_len + Vector((0, 0, 0.005))
    
    # Spikelet grain husk (plump elongated diamond/ellipsoid)
    g_len = 0.012 + random.uniform(0, 0.003)
    g_w = 0.0035
    g_dir = (sp_dir * 0.4 + Vector((0, 0, 0.9))).normalized()
    g_side = g_dir.cross(Vector((0, 0, 1))).normalized()
    if g_side.length < 1e-4:
        g_side = Vector((1, 0, 0))
    g_up = g_side.cross(g_dir).normalized()
    
    # Construct 3D grain shape
    v_b = bm.verts.new(g_tip)
    v_t = bm.verts.new(g_tip + g_dir * g_len)
    
    mid_ring = []
    g_sides = 6
    for gs in range(g_sides):
        ga = (2.0 * math.pi * gs) / g_sides
        goff = (math.cos(ga) * g_side + math.sin(ga) * g_up) * g_w
        mid_ring.append(bm.verts.new(g_tip + g_dir * (g_len * 0.4) + goff))
        
    for gs in range(g_sides):
        gsn = (gs + 1) % g_sides
        f1 = bm.faces.new([v_b, mid_ring[gs], mid_ring[gsn]])
        f2 = bm.faces.new([mid_ring[gsn], mid_ring[gs], v_t])
        f1.smooth = True
        f2.smooth = True

    # Awn bristle extending from top of grain
    awn_len = 0.025 + random.uniform(0.0, 0.01)
    awn_tip = v_t.co + (g_dir + Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.3))).normalized() * awn_len
    
    v_awn = bm.verts.new(awn_tip)
    bm.edges.new([v_t, v_awn])

# -----------------------------------------------------------------------------
# Finalize Mesh and Modifiers
# -----------------------------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

# Give leaves thickness
solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.0006
solid_mod.use_even_offset = True

# Organic smoothing
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# Position at origin and select
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)