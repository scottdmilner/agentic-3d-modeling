import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion
import random

# Fix random seed for consistent organic generation
random.seed(42)

# Clear existing objects in the scene
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

clear_scene()

# -------------------------------------------------------------
# PARAMETERS
# -------------------------------------------------------------
HEIGHT = 0.85                  # Total height in meters (~85cm)
STEM_BASE_RADIUS = 0.0035      # Base stem radius (~3.5mm)
STEM_TOP_RADIUS = 0.0008       # Top stem radius (~0.8mm)
NUM_STEM_SEGMENTS = 90
NUM_STEM_CIRCUMFERENCE = 10

# Fractional height positions for nodes (joints) along stem
NODE_POSITIONS = [0.08, 0.22, 0.38, 0.54, 0.69]

def get_stem_point_and_frame(t):
    """Calculates position, tangent, normal, and binormal at normalized height t [0..1]."""
    z = t * HEIGHT
    # Gentle natural curve and subtle wind sway
    x = 0.08 * (t ** 1.8) + 0.015 * math.sin(t * math.pi * 1.5)
    y = 0.035 * (t ** 2.0) + 0.01 * math.sin(t * math.pi * 2.0)
    pos = Vector((x, y, z))
    
    # Tangent via finite differences
    dt = 0.001
    t1 = max(0.0, t - dt)
    t2 = min(1.0, t + dt)
    
    z1, z2 = t1 * HEIGHT, t2 * HEIGHT
    x1 = 0.08 * (t1 ** 1.8) + 0.015 * math.sin(t1 * math.pi * 1.5)
    x2 = 0.08 * (t2 ** 1.8) + 0.015 * math.sin(t2 * math.pi * 1.5)
    y1 = 0.035 * (t1 ** 2.0) + 0.01 * math.sin(t1 * math.pi * 2.0)
    y2 = 0.035 * (t2 ** 2.0) + 0.01 * math.sin(t2 * math.pi * 2.0)
    
    tangent = Vector((x2 - x1, y2 - y1, z2 - z1)).normalized()
    
    # Coordinate frame perpendicular to tangent
    ref = Vector((0, 1, 0)) if abs(tangent.y) < 0.9 else Vector((1, 0, 0))
    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()
    
    return pos, tangent, normal, binormal

def get_stem_radius(t):
    """Calculates stem radius with slight swelling at nodes."""
    base_r = STEM_BASE_RADIUS * (1.0 - t) + STEM_TOP_RADIUS * t
    node_factor = 0.0
    for np in NODE_POSITIONS:
        dist = abs(t - np)
        if dist < 0.025:
            node_factor += math.exp(- (dist / 0.008) ** 2) * 0.4
    return base_r * (1.0 + node_factor)

# Create object and bmesh container
mesh = bpy.data.meshes.new("GrassStalkMesh")
obj = bpy.data.objects.new("GrassStalk", mesh)
bpy.context.scene.collection.objects.link(obj)

bm = bmesh.new()

# -------------------------------------------------------------
# 1. BUILD MAIN STEM
# -------------------------------------------------------------
stem_rings = []
for i in range(NUM_STEM_SEGMENTS + 1):
    t = i / NUM_STEM_SEGMENTS
    pos, tangent, normal, binormal = get_stem_point_and_frame(t)
    r = get_stem_radius(t)
    
    ring_verts = []
    for j in range(NUM_STEM_CIRCUMFERENCE):
        angle = 2.0 * math.pi * j / NUM_STEM_CIRCUMFERENCE
        offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
        v = bm.verts.new(pos + offset)
        ring_verts.append(v)
    stem_rings.append(ring_verts)

# Bridge stem rings with quad faces
for i in range(NUM_STEM_SEGMENTS):
    r1 = stem_rings[i]
    r2 = stem_rings[i + 1]
    for j in range(NUM_STEM_CIRCUMFERENCE):
        j_next = (j + 1) % NUM_STEM_CIRCUMFERENCE
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# Cap bottom of stem
bm.faces.new(stem_rings[0])

# -------------------------------------------------------------
# 2. BUILD ALTERNATING LEAF SHEATHS AND ARCHING BLADES
# -------------------------------------------------------------
for node_idx, t_node in enumerate(NODE_POSITIONS):
    # Alternating direction around stem (180 deg apart + natural jitter)
    base_angle = node_idx * math.pi + (random.random() - 0.5) * 0.35
    
    pos_node, tangent_node, normal_node, binormal_node = get_stem_point_and_frame(t_node)
    dir_out = (math.cos(base_angle) * normal_node + math.sin(base_angle) * binormal_node).normalized()
    
    # --- LEAF SHEATH (Clasping base around stem) ---
    sheath_len_t = 0.045
    sheath_segments = 6
    sheath_rings = []
    
    for s_step in range(sheath_segments + 1):
        st = t_node + (s_step / sheath_segments) * sheath_len_t
        if st > 0.98:
            break
        spos, stang, snorm, sbin = get_stem_point_and_frame(st)
        sr = get_stem_radius(st) * 1.08  # Slips tightly around stem
        
        # Sheath wraps ~270 degrees around the stem cylinder
        s_verts = []
        num_s_pts = 7
        for p in range(num_s_pts):
            frac = (p / (num_s_pts - 1)) - 0.5
            p_angle = base_angle + frac * (math.pi * 1.5)
            offset = (math.cos(p_angle) * snorm + math.sin(p_angle) * sbin) * sr
            v = bm.verts.new(spos + offset)
            s_verts.append(v)
        sheath_rings.append(s_verts)
        
    for i in range(len(sheath_rings) - 1):
        r1 = sheath_rings[i]
        r2 = sheath_rings[i + 1]
        for j in range(len(r1) - 1):
            bm.faces.new([r1[j], r1[j+1], r2[j+1], r2[j]])
            
    # --- ELONGATED LEAF BLADE ---
    t_blade_start = t_node + sheath_len_t
    blade_pos, blade_tang, blade_norm, blade_bin = get_stem_point_and_frame(t_blade_start)
    
    blade_len = 0.24 * (1.0 - 0.35 * t_node)   # Lower blades are longer (~24cm)
    max_width = 0.0075 * (1.0 - 0.3 * t_node)  # Blade width tapering slightly up stem
    
    blade_steps = 24
    cross_pts = 5  # 5 points across width for V-shaped midrib crease
    
    # Spine path sampling with droop physics
    spine_points = []
    spine_normals = []
    spine_binormals = []
    
    curr_p = blade_pos + dir_out * (get_stem_radius(t_blade_start) * 1.15)
    grow_dir = (tangent_node * 0.45 + dir_out * 0.75).normalized()
    step_ds = blade_len / blade_steps
    
    for b in range(blade_steps + 1):
        frac = b / blade_steps
        spine_points.append(Vector(curr_p))
        
        # Arc physics: starts reaching upward/outward, then sags under gravity
        gravity_weight = (frac ** 1.7) * 2.0
        out_weight = math.sin(frac * math.pi * 0.55)
        
        current_dir = (grow_dir * (1.0 - frac * 0.45) + Vector((0, 0, -1)) * gravity_weight + dir_out * 0.25 * out_weight).normalized()
        
        # Local orientation vectors along blade
        leaf_side = current_dir.cross(Vector((0, 0, 1)))
        if leaf_side.length < 0.001:
            leaf_side = current_dir.cross(dir_out)
        leaf_side.normalize()
        leaf_up = leaf_side.cross(current_dir).normalized()
        
        spine_normals.append(leaf_side)
        spine_binormals.append(leaf_up)
        
        curr_p += current_dir * step_ds
        
    # Build leaf surface geometry
    blade_rows = []
    for b in range(blade_steps + 1):
        frac = b / blade_steps
        center_p = spine_points[b]
        side_v = spine_normals[b]
        up_v = spine_binormals[b]
        
        # Width profile (narrow base -> max width -> smooth taper to tip point)
        if frac < 0.08:
            w_factor = math.sin((frac / 0.08) * (math.pi / 2))
        else:
            w_factor = math.cos(((frac - 0.08) / 0.92) * (math.pi / 2)) ** 0.85
            
        w = max_width * w_factor
        v_depth = w * 0.28  # Midrib V-groove depth
        
        row_verts = []
        offsets = [-1.0, -0.5, 0.0, 0.5, 1.0]
        for opt in offsets:
            dist_from_center = abs(opt)
            height_offset = (dist_from_center - 1.0) * v_depth
            p_pos = center_p + side_v * (opt * w * 0.5) + up_v * height_offset
            v = bm.verts.new(p_pos)
            row_verts.append(v)
            
        blade_rows.append(row_verts)
        
    # Bridge blade quad strip
    for b in range(blade_steps):
        r1 = blade_rows[b]
        r2 = blade_rows[b + 1]
        for p in range(cross_pts - 1):
            bm.faces.new([r1[p], r1[p+1], r2[p+1], r2[p]])

# -------------------------------------------------------------
# 3. BUILD SEED HEAD / INFLORESCENCE AT TOP
# -------------------------------------------------------------
seed_head_start_t = 0.75
num_spikelets = 32

for i in range(num_spikelets):
    t_sp = seed_head_start_t + (i / num_spikelets) * (0.98 - seed_head_start_t)
    pos_sp, tang_sp, norm_sp, binorm_sp = get_stem_point_and_frame(t_sp)
    
    # Golden spiral distribution around top stem
    angle = i * 2.39996
    sp_dir = (math.cos(angle) * norm_sp + math.sin(angle) * binorm_sp).normalized()
    
    # Tiny stalklet (pedicel)
    pedicel_len = 0.007 + random.random() * 0.010
    pedicel_dir = (sp_dir * 0.7 + tang_sp * 0.4).normalized()
    
    p_start = pos_sp + sp_dir * get_stem_radius(t_sp)
    p_end = p_start + pedicel_dir * pedicel_len
    
    # Thin pedicel quad ribbon
    ped_v1 = bm.verts.new(p_start + norm_sp * 0.0003)
    ped_v2 = bm.verts.new(p_start - norm_sp * 0.0003)
    ped_v3 = bm.verts.new(p_end - norm_sp * 0.0002)
    ped_v4 = bm.verts.new(p_end + norm_sp * 0.0002)
    bm.faces.new([ped_v1, ped_v2, ped_v3, ped_v4])
    
    # Spikelet seed capsule
    grain_len = 0.006 + random.random() * 0.003
    grain_rad = 0.0012
    grain_dir = (pedicel_dir + tang_sp * 0.25).normalized()
    grain_side = grain_dir.cross(norm_sp).normalized()
    grain_up = grain_side.cross(grain_dir).normalized()
    
    g_steps = 4
    g_circ = 6
    g_rings = []
    
    for gs in range(g_steps + 1):
        g_frac = gs / g_steps
        g_pos = p_end + grain_dir * (g_frac * grain_len)
        g_r = grain_rad * math.sin(g_frac * math.pi) ** 0.65
        
        g_ring = []
        for gc in range(g_circ):
            ca = 2.0 * math.pi * gc / g_circ
            offset = (math.cos(ca) * grain_side + math.sin(ca) * grain_up) * g_r
            v = bm.verts.new(g_pos + offset)
            g_ring.append(v)
        g_rings.append(g_ring)
        
    for gs in range(g_steps):
        gr1 = g_rings[gs]
        gr2 = g_rings[gs + 1]
        for gc in range(g_circ):
            gc_next = (gc + 1) % g_circ
            bm.faces.new([gr1[gc], gr1[gc_next], gr2[gc_next], gr2[gc]])
            
    # Fine bristle (awn) extending from top of seed
    awn_len = 0.010 + random.random() * 0.014
    awn_start = p_end + grain_dir * grain_len
    awn_dir = (grain_dir + Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), 0.25))).normalized()
    awn_end = awn_start + awn_dir * awn_len
    
    awn_v1 = bm.verts.new(awn_start + grain_side * 0.00015)
    awn_v2 = bm.verts.new(awn_start - grain_side * 0.00015)
    awn_v3 = bm.verts.new(awn_end - grain_side * 0.00004)
    awn_v4 = bm.verts.new(awn_end + grain_side * 0.00004)
    bm.faces.new([awn_v1, awn_v2, awn_v3, awn_v4])

# Finalize bmesh mesh data
bm.to_mesh(mesh)
bm.free()

# -------------------------------------------------------------
# 4. MODIFIERS AND SHADING
# -------------------------------------------------------------
# Solidify modifier for thin leaf volume
solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.00025
solid_mod.use_rim = True

# Subdivision surface modifier for smooth organic curvature
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# Enable smooth shading across faces
for poly in mesh.polygons:
    poly.use_smooth = True

obj.location = (0, 0, 0)