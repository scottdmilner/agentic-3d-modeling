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
stem_height = 1.1          # Total height in meters
stem_base_radius = 0.0045   # Base stem radius
stem_top_radius = 0.0008    # Top stem radius
stem_subdivs = 90          # Vertical subdivisions along stem
stem_sides = 10            # Circular resolution of stem cross section

# Curve profile parameters for natural sway
def get_stem_point(t):
    """Returns center position of the main stem at normalized height t (0 to 1)."""
    # Arch and gentle S-curve formula
    z = stem_height * t
    x = 0.14 * (t ** 1.8) + 0.02 * math.sin(t * math.pi * 2.5)
    y = 0.06 * (t ** 1.4) + 0.015 * math.cos(t * math.pi * 2.0)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Calculates local coordinate frame (position, tangent, normal, binormal) at t."""
    eps = 0.001
    p0 = get_stem_point(max(0.0, t - eps))
    p1 = get_stem_point(min(1.0, t + eps))
    tangent = (p1 - p0).normalized()
    
    # Coordinate orientation vectors
    up = Vector((0, 0, 1))
    binormal = tangent.cross(up).normalized()
    if binormal.length == 0:
        binormal = Vector((1, 0, 0))
    normal = binormal.cross(tangent).normalized()
    
    return get_stem_point(t), tangent, normal, binormal

# -----------------------------------------------------------------------------
# 1. Build Stem & Nodes
# -----------------------------------------------------------------------------
node_ts = [0.12, 0.26, 0.40, 0.54, 0.68, 0.80]  # Heights for culm nodes (leaf joints)

stem_ring_verts = []  # List of list of vertices per ring

for i in range(stem_subdivs + 1):
    t = i / stem_subdivs
    pos, tangent, normal, binormal = get_stem_frame(t)
    
    # Smooth radius interpolation with tapering
    r = stem_base_radius * (1.0 - 0.82 * (t ** 0.85))
    
    # Check node proximity to create bulging joint nodes
    node_factor = 1.0
    for nt in node_ts:
        dist = abs(t - nt)
        if dist < 0.018:
            node_factor = 1.0 + 0.35 * math.cos(dist / 0.018 * (math.pi / 2))
    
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

# Bottom cap
bm.faces.new(reversed(stem_ring_verts[0])).smooth = True

# -----------------------------------------------------------------------------
# 2. Build Leaf Blades
# -----------------------------------------------------------------------------
# Alternating leaf parameters
leaf_count = len(node_ts)
base_angle = random.uniform(0, math.pi * 2)

for k, nt in enumerate(node_ts):
    node_pos, tangent, normal, binormal = get_stem_frame(nt)
    
    # Distichous (alternate) leaf placement around stem with small random rotation
    angle = base_angle + k * math.pi + random.uniform(-0.25, 0.25)
    out_dir = (math.cos(angle) * normal + math.sin(angle) * binormal).normalized()
    side_dir = Vector((-out_dir.y, out_dir.x, 0.0)).normalized()
    
    # Leaf physical properties depending on height along stalk
    leaf_len = 0.38 * (1.0 - 0.45 * abs(nt - 0.4))
    leaf_max_width = 0.009 * (1.0 - 0.3 * nt)
    
    leaf_subdivs = 22
    profile_res = 5  # 5 verts across width for V-shaped midrib cross-section
    
    leaf_grid = []
    
    # Generate spine curve and profile along blade length
    for step in range(leaf_subdivs + 1):
        s = step / leaf_subdivs  # 0 at stem, 1 at tip
        
        # Arching trajectory curve: starts growing upwards, arches outward, droops down
        arch_out = leaf_len * (0.15 * s + 0.85 * (1.0 - math.cos(s * math.pi * 0.5)))
        arch_up = leaf_len * (0.5 * s - 0.75 * (s ** 2.2))
        sway = 0.02 * leaf_len * math.sin(s * math.pi)
        
        spine_pt = node_pos + out_dir * arch_out + Vector((0, 0, arch_up)) + side_dir * sway
        
        # Width tapering profile (tapers at tip and sheath base)
        w = leaf_max_width * math.sin(math.pi * (s ** 0.55)) * ((1.0 - s) ** 0.5)
        if s < 0.08:
            w *= (s / 0.08)  # Smooth transition at attachment point
            
        # Leaf surface orientation (facing slightly upward and outward)
        # Midrib V-crease depth
        v_fold = 0.35 * w
        
        # Tangent vector along leaf spine for vertex frame calculation
        if step == 0:
            next_arch_out = leaf_len * (0.15 * 0.05 + 0.85 * (1.0 - math.cos(0.05 * math.pi * 0.5)))
            next_arch_up = leaf_len * (0.5 * 0.05 - 0.75 * (0.05 ** 2.2))
            spine_next = node_pos + out_dir * next_arch_out + Vector((0, 0, next_arch_up))
            spine_dir = (spine_next - spine_pt).normalized()
        else:
            prev_spine = leaf_grid[-1][2].co
            spine_dir = (spine_pt - prev_spine).normalized()
            
        leaf_binormal = spine_dir.cross(Vector((0, 0, 1))).normalized()
        if leaf_binormal.length == 0:
            leaf_binormal = side_dir
        leaf_normal = leaf_binormal.cross(spine_dir).normalized()
        
        # Cross-section profile across leaf width (V-shape)
        # Verts layout: [Left Edge, Left Mid, Midrib/Center, Right Mid, Right Edge]
        u_offsets = [-1.0, -0.5, 0.0, 0.5, 1.0]
        h_offsets = [0.0, v_fold * 0.6, -v_fold * 0.3, v_fold * 0.6, 0.0]
        
        row = []
        for p_idx in range(profile_res):
            u = u_offsets[p_idx]
            h = h_offsets[p_idx]
            offset_vec = leaf_binormal * (u * w * 0.5) + leaf_normal * h
            v = bm.verts.new(spine_pt + offset_vec)
            row.append(v)
        leaf_grid.append(row)
        
    # Create quad faces for leaf blade surface
    for step in range(leaf_subdivs):
        r1 = leaf_grid[step]
        r2 = leaf_grid[step + 1]
        for p_idx in range(profile_res - 1):
            f = bm.faces.new([r1[p_idx], r1[p_idx + 1], r2[p_idx + 1], r2[p_idx]])
            f.smooth = True

    # Build Leaf Sheath (wrapping around stem below node)
    sheath_height = 0.045
    sheath_subdivs = 6
    sheath_verts = []
    
    for s_idx in range(sheath_subdivs + 1):
        s_t = nt - (s_idx / sheath_subdivs) * (sheath_height / stem_height)
        s_t = max(0.001, s_t)
        spos, stang, snorm, sbinorm = get_stem_frame(s_t)
        sr = stem_base_radius * (1.0 - 0.82 * (s_t ** 0.85)) * 1.08
        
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
# 3. Build Terminal Seed Head (Inflorescence / Wild Spikelets)
# -----------------------------------------------------------------------------
seed_zone_start = 0.78
num_spikelets = 42
golden_ratio_angle = 137.5 * (math.pi / 180.0)

for i in range(num_spikelets):
    frac = i / float(num_spikelets)
    t = seed_zone_start + frac * (0.99 - seed_zone_start)
    
    sp_pos, sp_tangent, sp_normal, sp_binormal = get_stem_frame(t)
    
    # Spiral arrangement around stem
    sp_angle = i * golden_ratio_angle
    sp_dir = (math.cos(sp_angle) * sp_normal + math.sin(sp_angle) * sp_binormal).normalized()
    
    # Pedicel (small stem attachment)
    pedicel_len = 0.005 + 0.008 * (1.0 - frac)
    sp_base = sp_pos + sp_dir * (stem_top_radius * 1.2)
    sp_tip = sp_base + sp_dir * pedicel_len + Vector((0, 0, 0.004))
    
    # Spikelet grain husk geometry (flattened tapered ellipsoid)
    grain_len = 0.007 + random.uniform(0.0, 0.002)
    grain_width = 0.0022
    grain_thickness = 0.0014
    
    grain_dir = (sp_dir + Vector((0, 0, 0.8))).normalized()
    grain_side = grain_dir.cross(Vector((0, 0, 1))).normalized()
    if grain_side.length == 0:
        grain_side = Vector((1, 0, 0))
    grain_up = grain_side.cross(grain_dir).normalized()
    
    g_center = sp_tip + grain_dir * (grain_len * 0.5)
    
    # Vertices for 3D seed grain pod
    v_bottom = bm.verts.new(sp_tip)
    v_top = bm.verts.new(sp_tip + grain_dir * grain_len)
    
    mid_ring = []
    num_grain_sides = 5
    for gs in range(num_grain_sides):
        g_a = (2.0 * math.pi * gs) / num_grain_sides
        g_off = (math.cos(g_a) * grain_side * grain_width + math.sin(g_a) * grain_up * grain_thickness)
        mid_ring.append(bm.verts.new(g_center + g_off))
        
    for gs in range(num_grain_sides):
        gs_next = (gs + 1) % num_grain_sides
        f1 = bm.faces.new([v_bottom, mid_ring[gs], mid_ring[gs_next]])
        f2 = bm.faces.new([mid_ring[gs_next], mid_ring[gs], v_top])
        f1.smooth = True
        f2.smooth = True
        
    # Long thin awn (bristle extending from seed tip)
    awn_len = 0.022 + random.uniform(0.0, 0.012) * (1.0 - frac * 0.5)
    awn_subdivs = 4
    awn_curr = v_top.co
    awn_dir = (grain_dir + Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), 0.4))).normalized()
    
    awn_verts = [v_top]
    for aw_i in range(1, awn_subdivs + 1):
        aw_t = aw_i / awn_subdivs
        awn_next_pos = awn_curr + (awn_dir + Vector((0, 0, 0.1 * aw_t))) * (awn_len / awn_subdivs)
        v_awn = bm.verts.new(awn_next_pos)
        awn_verts.append(v_awn)
        awn_curr = awn_next_pos
        
    # Connect awn as thin extruded tube segment chain
    for aw_i in range(awn_subdivs):
        v1 = awn_verts[aw_i]
        v2 = awn_verts[aw_i + 1]
        bm.edges.new([v1, v2])

# -----------------------------------------------------------------------------
# Finalize Mesh and Object
# -----------------------------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

# Add Solidify modifier to give realistic paper-thin thickness to the leaf blades
solid_mod = obj.modifiers.new(name="LeafThickness", type='SOLIDIFY')
solid_mod.thickness = 0.00035
solid_mod.use_even_offset = True

# Add smooth subdivision surface for organic fluidity
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# Ensure origin is at base (0,0,0) and object is selected/active
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
