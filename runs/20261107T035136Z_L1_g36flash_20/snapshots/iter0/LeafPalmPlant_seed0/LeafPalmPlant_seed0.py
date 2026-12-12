import math
import bmesh
import mathutils
import bpy

# Clear existing scene geometry and objects completely
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create bmesh container for the complete fan palm leaf assembly
bm = bmesh.new()

# ==========================================
# 1. PALM LEAF BLADE GENERATION
# ==========================================

N = 36  # Number of radiating palmate segments
M = 20  # Subdivisions along radial length
angle_span = math.radians(215)  # 215-degree total fan spread
theta_max = angle_span / 2.0
hastula_radius = 0.075  # Base radius where segments originate
max_length = 1.05  # Maximum radial length (central segments)
split_t = 0.36  # Distance fraction where segments split into free tips
bifid_t = 0.88  # Distance fraction where tips split into forked apexes

grid_left = [[None for _ in range(M + 1)] for _ in range(N)]
grid_ridge_l = [[None for _ in range(M + 1)] for _ in range(N)]
grid_ridge_r = [[None for _ in range(M + 1)] for _ in range(N)]
grid_right = [[None for _ in range(M + 1)] for _ in range(N)]

for i in range(N):
    # Normalized angle across fan arc [-1, 1]
    angle_frac = (i + 0.5) / N * 2.0 - 1.0
    theta_i = angle_frac * theta_max
    delta_theta = (2.0 * theta_max) / N

    # Natural leaf blade outline: longer central segments, shorter outer segments
    len_factor = 0.52 + 0.48 * math.pow(math.cos(angle_frac * math.pi * 0.48), 0.75)
    L_i = hastula_radius + (max_length - hastula_radius) * len_factor

    for j in range(M + 1):
        t = j / M
        r = hastula_radius + (L_i - hastula_radius) * t

        # Radial profile curve: gentle initial arch rising then drooping downward
        arch = 0.14 * math.sin(t * math.pi * 0.65)
        droop = 0.30 * math.pow(t, 1.8) * (1.0 + 0.45 * angle_frac * angle_frac)
        z_base = arch - droop

        # Accordion plication fold height (V-shaped cross section)
        fold_h = 0.036 * math.sin(t * math.pi * 0.85) * (1.0 - 0.18 * t)

        # Gap logic after split threshold
        if t < split_t:
            gap_factor = 1.0
        else:
            s = (t - split_t) / (1.0 - split_t)
            gap_factor = 1.0 - 0.32 * s  # Narrows individual segment width

        half_w = 0.5 * delta_theta * gap_factor
        theta_L = theta_i - half_w
        theta_R = theta_i + half_w

        # Bifid tip fork logic near end of segment
        if t >= bifid_t:
            s_b = (t - bifid_t) / (1.0 - bifid_t)
            bifid_sep = 0.20 * delta_theta * s_b
        else:
            bifid_sep = 0.0

        theta_ridge_l = theta_i - bifid_sep
        theta_ridge_r = theta_i + bifid_sep

        # 3D Coordinates for segment profile points
        pos_left = mathutils.Vector((
            r * math.sin(theta_L),
            r * math.cos(theta_L),
            z_base - fold_h
        ))

        pos_right = mathutils.Vector((
            r * math.sin(theta_R),
            r * math.cos(theta_R),
            z_base - fold_h
        ))

        pos_ridge_l = mathutils.Vector((
            r * math.sin(theta_ridge_l),
            r * math.cos(theta_ridge_l),
            z_base + fold_h
        ))

        pos_ridge_r = mathutils.Vector((
            r * math.sin(theta_ridge_r),
            r * math.cos(theta_ridge_r),
            z_base + fold_h
        ))

        # Vertex allocation with shared boundary before splitting point
        if i > 0 and t < split_t:
            grid_left[i][j] = grid_right[i - 1][j]
        else:
            grid_left[i][j] = bm.verts.new(pos_left)

        grid_right[i][j] = bm.verts.new(pos_right)

        if t < bifid_t:
            v_r = bm.verts.new(pos_ridge_l)
            grid_ridge_l[i][j] = v_r
            grid_ridge_r[i][j] = v_r
        else:
            grid_ridge_l[i][j] = bm.verts.new(pos_ridge_l)
            grid_ridge_r[i][j] = bm.verts.new(pos_ridge_r)

# Helper function to construct valid mesh faces
def add_quad_safe(bm_target, v1, v2, v3, v4):
    verts = [v1, v2, v3, v4]
    unique = []
    for v in verts:
        if v not in unique:
            unique.append(v)
    if len(unique) == 4:
        bm_target.faces.new(verts)
    elif len(unique) == 3:
        bm_target.faces.new(unique)

# Construct Blade Mesh Faces
for i in range(N):
    for j in range(M):
        # Left Flank Quad
        add_quad_safe(
            bm,
            grid_left[i][j],
            grid_ridge_l[i][j],
            grid_ridge_l[i][j + 1],
            grid_left[i][j + 1]
        )
        # Right Flank Quad
        add_quad_safe(
            bm,
            grid_ridge_r[i][j],
            grid_right[i][j],
            grid_right[i][j + 1],
            grid_ridge_r[i][j + 1]
        )


# ==========================================
# 2. PETIOLE STEM & LATERAL SPINES
# ==========================================

petiole_steps = 28
P_start = mathutils.Vector((0.0, -0.85, -0.50))
P_mid = mathutils.Vector((0.0, -0.40, -0.28))
P_end = mathutils.Vector((0.0, -0.02, -0.01))

# Crescent / grooved channel profile for petiole cross-section
profile_offsets = [
    (1.0, 0.0),      # Right sharp edge
    (0.6, 0.22),     # Top right channel
    (0.0, 0.10),     # Top channel groove center
    (-0.6, 0.22),    # Top left channel
    (-1.0, 0.0),     # Left sharp edge
    (-0.82, -0.45),  # Bottom left
    (-0.48, -0.78),  # Bottom mid left
    (0.0, -0.90),    # Bottom center
    (0.48, -0.78),   # Bottom mid right
    (0.82, -0.45),   # Bottom right
]
num_prof = len(profile_offsets)

petiole_rings = []

for k in range(petiole_steps + 1):
    u = k / petiole_steps
    # Quadratic Bezier trajectory for natural stem curve
    P_curr = (1.0 - u)**2 * P_start + 2.0 * (1.0 - u) * u * P_mid + u**2 * P_end

    Tangent = 2.0 * (1.0 - u) * (P_mid - P_start) + 2.0 * u * (P_end - P_mid)
    Tangent.normalize()

    Up_ref = mathutils.Vector((0.0, 0.0, 1.0))
    Right_vec = Tangent.cross(Up_ref)
    if Right_vec.length < 1e-4:
        Right_vec = mathutils.Vector((1.0, 0.0, 0.0))
    else:
        Right_vec.normalize()
    Up_vec = Right_vec.cross(Tangent).normalized()

    # Stem radius tapering towards hastula junction
    R_curr = 0.020 * (1.0 - 0.42 * u)

    ring_verts = []
    for dx_rel, dz_rel in profile_offsets:
        pos = P_curr + R_curr * (dx_rel * Right_vec + dz_rel * Up_vec)
        v = bm.verts.new(pos)
        ring_verts.append(v)
    petiole_rings.append(ring_verts)

    # Generate small triangular spines along lateral petiole edges
    if 2 <= k <= petiole_steps - 3 and k % 2 == 0:
        spine_len = 0.012 * (1.0 - 0.3 * u)
        slant = Tangent * (spine_len * 0.4)

        # Right edge spine
        pos_r_tip = ring_verts[0].co + Right_vec * spine_len + slant
        v_r_tip = bm.verts.new(pos_r_tip)
        if k > 0:
            bm.faces.new([ring_verts[0], v_r_tip, petiole_rings[k - 1][0]])

        # Left edge spine
        pos_l_tip = ring_verts[4].co - Right_vec * spine_len + slant
        v_l_tip = bm.verts.new(pos_l_tip)
        if k > 0:
            bm.faces.new([ring_verts[4], petiole_rings[k - 1][4], v_l_tip])

# Connect Petiole Ring Segments
for k in range(petiole_steps):
    r1 = petiole_rings[k]
    r2 = petiole_rings[k + 1]
    for p in range(num_prof):
        p_next = (p + 1) % num_prof
        bm.faces.new([r1[p], r2[p], r2[p_next], r1[p_next]])

# Cap petiole base
bm.faces.new(list(reversed(petiole_rings[0])))


# ==========================================
# 3. HASTULA JUNCTION COLLAR
# ==========================================

top_ring = petiole_rings[-1]
hastula_peak_pos = P_end + mathutils.Vector((0.0, 0.02, 0.025))
v_hastula_peak = bm.verts.new(hastula_peak_pos)

# Connect top petiole channel to hastula central peak
for p in range(1, 4):
    bm.faces.new([top_ring[p], top_ring[p + 1], v_hastula_peak])

# Connect hastula peak to inner ring of leaf segments
blade_base_verts = []
for i in range(N):
    v_b = grid_left[i][0]
    if v_b not in blade_base_verts:
        blade_base_verts.append(v_b)
v_b_last = grid_right[N - 1][0]
if v_b_last not in blade_base_verts:
    blade_base_verts.append(v_b_last)

for b_idx in range(len(blade_base_verts) - 1):
    add_quad_safe(bm, blade_base_verts[b_idx], blade_base_verts[b_idx + 1], v_hastula_peak, v_hastula_peak)


# ==========================================
# 4. MESH FINALIZATION & MODIFIERS
# ==========================================

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
bm.normal_update()

for f in bm.faces:
    f.smooth = True

mesh_data = bpy.data.meshes.new("FanPalmLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("FanPalmLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Solidify modifier for realistic leaf thickness
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.002
mod_solid.offset = 0.0
mod_solid.use_even_offset = True

# Subdivision surface modifier for smooth organic curvature
mod_sub = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2

# Set active object
bpy.context.view_layer.objects.active = leaf_obj
leaf_obj.select_set(True)
