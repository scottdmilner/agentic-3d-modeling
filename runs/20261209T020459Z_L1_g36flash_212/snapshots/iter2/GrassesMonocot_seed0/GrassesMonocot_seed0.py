import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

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
stem_top_radius = 0.0009    # Top stem radius
stem_subdivs = 96          # Vertical subdivisions along stem
stem_sides = 12            # Circular resolution of stem cross section

# Trajectory of central stem with gentle natural sway
def get_stem_point(t):
    """Returns center position of the main stem at normalized height t (0 to 1)."""
    z = stem_height * t
    x = 0.12 * (t ** 1.8) + 0.02 * math.sin(t * math.pi * 2.5)
    y = 0.05 * (t ** 1.4) + 0.015 * math.cos(t * math.pi * 2.0)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Calculates local coordinate frame (position, tangent, normal, binormal) at t."""
    eps = 0.001
    p0 = get_stem_point(max(0.0, t - eps))
    p1 = get_stem_point(min(1.0, t + eps))
    tangent = (p1 - p0).normalized()
    
    up = Vector((0, 0, 1))
    binormal = tangent.cross(up).normalized()
    if binormal.length == 0:
        binormal = Vector((1, 0, 0))
    normal = binormal.cross(tangent).normalized()
    
    return get_stem_point(t), tangent, normal, binormal

# -----------------------------------------------------------------------------
# 1. Build Stem & Culm Nodes
# -----------------------------------------------------------------------------
node_ts = [0.10, 0.24, 0.38, 0.52, 0.66, 0.78]  # Positions of leaf nodes along stalk

stem_ring_verts = []  # Vertices for each height ring

for i in range(stem_subdivs + 1):
    t = i / stem_subdivs
    pos, tangent, normal, binormal = get_stem_frame(t)
    
    # Radius taper from base to top
    r = stem_base_radius * (1.0 - 0.82 * (t ** 0.85))
    
    # Swelling at node joints
    node_factor = 1.0
    for nt in node_ts:
        dist = abs(t - nt)
        if dist < 0.018:
            node_factor = 1.0 + 0.35 * math.cos(dist / 0.018 * (math.pi / 2))
    r *= node_factor
    
    # Generate stem ring vertices
    ring = []
    for s in range(stem_sides):
        angle = (2.0 * math.pi * s) / stem_sides
        offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
        v = bm.verts.new(pos + offset)
        ring.append(v)
    stem_ring_verts.append(ring)

# Connect stem rings into quad faces
for i in range(stem_subdivs):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i + 1]
    for s in range(stem_sides):
        s_next = (s + 1) % stem_sides
        f = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
        f.smooth = True

# Bottom end cap
bm.faces.new(reversed(stem_ring_verts[0])).smooth = True

# -----------------------------------------------------------------------------
# 2. Build Flattened Leaf Blades (Directly Attached to Stem Mesh)
# -----------------------------------------------------------------------------
base_angle = random.uniform(0, math.pi * 2)

for k, nt in enumerate(node_ts):
    node_pos, tangent, normal, binormal = get_stem_frame(nt)
    stem_r = stem_base_radius * (1.0 - 0.82 * (nt ** 0.85)) * 1.35
    
    # Alternate leaf placement around stalk (distichous arrangement)
    angle = base_angle + k * math.pi + random.uniform(-0.12, 0.12)
    out_dir = (math.cos(angle) * normal + math.sin(angle) * binormal).normalized()
    side_dir = out_dir.cross(Vector((0, 0, 1))).normalized()
    if side_dir.length == 0:
        side_dir = Vector((1, 0, 0))
    
    # Leaf dimensions: broad, flattened blades
    leaf_len = 0.42 * (1.0 - 0.35 * abs(nt - 0.45))
    leaf_max_width = 0.024 * (1.0 - 0.25 * nt)  # 2.4 cm max blade width
    
    leaf_subdivs = 24
    profile_res = 7  # 7 vertices across blade width for flat cross section with edge loops
    
    leaf_grid = []
    
    for step in range(leaf_subdivs + 1):
        s = step / leaf_subdivs  # 0 at stem attachment, 1 at tip
        
        # Arching trajectory curve for natural wild grass droop
        arch_out = leaf_len * (0.12 * s + 0.88 * (1.0 - math.cos(s * math.pi * 0.55)))
        arch_up = leaf_len * (0.45 * s - 0.70 * (s ** 2.1))
        sway = 0.015 * leaf_len * math.sin(s * math.pi * 1.2)
        
        # Base starts exactly on the surface of the stem wall
        start_offset = out_dir * (stem_r * (1.0 - s)) if s < 0.05 else out_dir * 0.0
        spine_pt = node_pos + start_offset + out_dir * arch_out + Vector((0, 0, arch_up)) + side_dir * sway
        
        # Width tapering profile (broad along middle, tapering to tip and base)
        if s < 0.1:
            w = leaf_max_width * (0.4 + 0.6 * (s / 0.1))
        else:
            w = leaf_max_width * math.sin(math.pi * ((1.0 - s) ** 0.65))
            
        # Calculate local spine orientation frame
        if step == 0:
            spine_dir = (out_dir + Vector((0, 0, 0.4))).normalized()
        else:
            prev_spine = leaf_grid[-1][profile_res // 2].co
            spine_dir = (spine_pt - prev_spine).normalized()
            
        leaf_binormal = spine_dir.cross(Vector((0, 0, 1))).normalized()
        if leaf_binormal.length == 0:
            leaf_binormal = side_dir
        leaf_normal = leaf_binormal.cross(spine_dir).normalized()
        
        # Flattened blade cross-section layout with edge loops near margins
        # u coordinates across blade width [-1 to +1]
        u_offsets = [-1.0, -0.88, -0.45, 0.0, 0.45, 0.88, 1.0]
        
        # Shallow flat midrib profile offset (keeps leaf blade flat, not cylindrical)
        v_fold = 0.04 * w
        h_offsets = [0.0, v_fold * 0.3, v_fold * 0.7, 0.0, v_fold * 0.7, v_fold * 0.3, 0.0]
        
        row = []
        for p_idx in range(profile_res):
            u = u_offsets[p_idx]
            h = h_offsets[p_idx]
            offset_vec = leaf_binormal * (u * w * 0.5) + leaf_normal * h
            v = bm.verts.new(spine_pt + offset_vec)
            row.append(v)
        leaf_grid.append(row)
        
    # Generate quad faces for blade surface
    for step in range(leaf_subdivs):
        r1 = leaf_grid[step]
        r2 = leaf_grid[step + 1]
        for p_idx in range(profile_res - 1):
            f = bm.faces.new([r1[p_idx], r1[p_idx + 1], r2[p_idx + 1], r2[p_idx]])
            f.smooth = True

    # -------------------------------------------------------------------------
    # Sheath wrapping around stem below node (connecting leaf base to stem)
    # -------------------------------------------------------------------------
    sheath_height = 0.05
    sheath_subdivs = 5
    sheath_verts = []
    
    for s_idx in range(sheath_subdivs + 1):
        s_t = nt - (s_idx / sheath_subdivs) * (sheath_height / stem_height)
        s_t = max(0.001, s_t)
        spos, stang, snorm, sbinorm = get_stem_frame(s_t)
        sr = stem_base_radius * (1.0 - 0.82 * (s_t ** 0.85)) * 1.06
        
        s_ring = []
        for s in range(stem_sides):
            angle_s = (2.0 * math.pi * s) / stem_sides
            offset = (math.cos(angle_s) * snorm + math.sin(angle_s) * sbinorm) * sr
            v = bm.verts.new(spos + offset)
            s_ring.append(v)
        sheath_verts.append(s_ring)
        
    for s_idx in range(sheath_subdivs):
        sr1 = sheath_verts[s_idx]
        sr2 = sheath_verts[s_idx + 1]
        for s in range(stem_sides):
            s_next = (s + 1) % stem_sides
            f = bm.faces.new([sr1[s], sr1[s_next], sr2[s_next], sr2[s]])
            f.smooth = True

# -----------------------------------------------------------------------------
# 3. Build Terminal Seed Head (Inflorescence & Awns Connected to Stem)
# -----------------------------------------------------------------------------
seed_zone_start = 0.76
num_spikelets = 40
golden_ratio_angle = 137.5 * (math.pi / 180.0)

for i in range(num_spikelets):
    frac = i / float(num_spikelets)
    t = seed_zone_start + frac * (0.98 - seed_zone_start)
    
    sp_pos, sp_tangent, sp_normal, sp_binormal = get_stem_frame(t)
    r_stem_top = stem_base_radius * (1.0 - 0.82 * (t ** 0.85))
    
    # Spiral arrangement around central stem
    sp_angle = i * golden_ratio_angle
    sp_dir = (math.cos(sp_angle) * sp_normal + math.sin(sp_angle) * sp_binormal).normalized()
    
    # Pedicel: 3D tubular extension touching stem surface
    pedicel_len = 0.006 + 0.008 * (1.0 - frac)
    sp_base = sp_pos + sp_dir * (r_stem_top * 0.8)
    sp_tip = sp_base + sp_dir * pedicel_len + Vector((0, 0, 0.005))
    
    # Create pedicel tube geometry
    ped_sides = 4
    ped_base_verts = []
    ped_tip_verts = []
    ped_up = Vector((0, 0, 1))
    ped_side = sp_dir.cross(ped_up).normalized()
    
    for ps in range(ped_sides):
        p_a = (2.0 * math.pi * ps) / ped_sides
        p_off = (math.cos(p_a) * ped_side + math.sin(p_a) * ped_up) * 0.0006
        ped_base_verts.append(bm.verts.new(sp_base + p_off))
        ped_tip_verts.append(bm.verts.new(sp_tip + p_off))
        
    for ps in range(ped_sides):
        ps_next = (ps + 1) % ped_sides
        f = bm.faces.new([ped_base_verts[ps], ped_base_verts[ps_next], ped_tip_verts[ps_next], ped_tip_verts[ps]])
        f.smooth = True
        
    # Grain seed pod geometry (flattened tapered ellipsoid)
    grain_len = 0.008 + random.uniform(0.0, 0.002)
    grain_width = 0.0024
    grain_thickness = 0.0015
    
    grain_dir = (sp_dir + Vector((0, 0, 0.7))).normalized()
    grain_side = grain_dir.cross(Vector((0, 0, 1))).normalized()
    if grain_side.length == 0:
        grain_side = Vector((1, 0, 0))
    grain_up = grain_side.cross(grain_dir).normalized()
    
    g_center = sp_tip + grain_dir * (grain_len * 0.5)
    v_top = bm.verts.new(sp_tip + grain_dir * grain_len)
    
    mid_ring = []
    num_grain_sides = 5
    for gs in range(num_grain_sides):
        g_a = (2.0 * math.pi * gs) / num_grain_sides
        g_off = (math.cos(g_a) * grain_side * grain_width + math.sin(g_a) * grain_up * grain_thickness)
        mid_ring.append(bm.verts.new(g_center + g_off))
        
    for gs in range(num_grain_sides):
        gs_next = (gs + 1) % num_grain_sides
        f1 = bm.faces.new([ped_tip_verts[gs % ped_sides], mid_ring[gs], mid_ring[gs_next]])
        f2 = bm.faces.new([mid_ring[gs_next], mid_ring[gs], v_top])
        f1.smooth = True
        f2.smooth = True
        
    # Awn (long bristle extending from grain tip modeled as 3D quad ribbon)
    awn_len = 0.024 + random.uniform(0.0, 0.010)
    awn_subdivs = 4
    awn_dir = (grain_dir + Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.35))).normalized()
    awn_width_vec = grain_side * 0.0004
    
    prev_v1 = bm.verts.new(v_top.co - awn_width_vec)
    prev_v2 = bm.verts.new(v_top.co + awn_width_vec)
    
    for aw_i in range(1, awn_subdivs + 1):
        aw_t = aw_i / awn_subdivs
        awn_pos = v_top.co + (awn_dir + Vector((0, 0, 0.08 * aw_t))) * (awn_len * aw_t)
        w_factor = 1.0 - 0.7 * aw_t
        
        curr_v1 = bm.verts.new(awn_pos - awn_width_vec * w_factor)
        curr_v2 = bm.verts.new(awn_pos + awn_width_vec * w_factor)
        
        f_awn = bm.faces.new([prev_v1, prev_v2, curr_v2, curr_v1])
        f_awn.smooth = True
        
        prev_v1, prev_v2 = curr_v1, curr_v2

# -----------------------------------------------------------------------------
# 4. Weld Geometry into 1 Continuous Connected Mesh Island
# -----------------------------------------------------------------------------
# Merge all touching base vertices (leaves, sheaths, pedicels) to stem vertices
bmesh.ops.find_doubles(bm, verts=bm.verts, dist=0.0025)

# Transfer BMesh to Mesh data
bm.to_mesh(mesh)
bm.free()

# -----------------------------------------------------------------------------
# Modifiers
# -----------------------------------------------------------------------------
# Give realistic blade thickness to leaf surfaces
solid_mod = obj.modifiers.new(name="LeafThickness", type='SOLIDIFY')
solid_mod.thickness = 0.00045
solid_mod.use_even_offset = True

# Smooth organic subdivision surface
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# Position object at origin and select
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
