import bpy
import bmesh
import math
from mathutils import Vector

# ==========================================
# Scene Cleanup
# ==========================================
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ==========================================
# Helper Functions & Trajectory
# ==========================================
def organic_noise(x, y, z):
    """Multi-frequency noise for organic surface roughness."""
    n1 = math.sin(x * 11.0 + y * 7.0 + z * 5.0) * 0.5
    n2 = math.sin(y * 19.0 - z * 13.0 + x * 9.0) * 0.3
    n3 = math.cos(z * 29.0 + x * 21.0) * 0.18
    n4 = math.sin(x * 47.0 + y * 41.0 + z * 37.0) * 0.08
    return n1 + n2 + n3 + n4

# Stem trajectory: Tilted base sloping upward into an organic curve meeting the cap top center
P0 = Vector((0.95, -0.45, 0.02))   # Strongly tilted base
P1 = Vector((0.65, -0.30, 0.50))   # Lower curve sweep
P2 = Vector((0.22, -0.08, 1.30))   # Mid-upper curve correction
P3 = Vector((0.00,  0.00, 2.05))   # Upper stem meeting cap

def bezier_pt(t):
    return (1-t)**3 * P0 + 3*(1-t)**2 * t * P1 + 3*(1-t) * t**2 * P2 + t**3 * P3

def bezier_tangent(t):
    d = 3*(1-t)**2 * (P1 - P0) + 6*(1-t)*t * (P2 - P1) + 3*t**2 * (P3 - P2)
    return d.normalized()

def get_stem_radius(t):
    """Bulbous tilted base, slender mid-stem, small flare at upper attachment."""
    bulb = 0.22 * math.exp(-4.5 * t)
    mid = 0.16
    flare = 0.09 * (t ** 3.5)
    return mid + bulb + flare

def cap_rim_radius(angle):
    """Undulating rim radius."""
    wave1 = 0.07 * math.sin(5.0 * angle + 0.4)
    wave2 = 0.035 * math.cos(9.0 * angle + 1.2)
    wave3 = 0.02 * math.sin(13.0 * angle)
    return 1.40 + wave1 + wave2 + wave3

def cap_rim_z(angle):
    """Height variations along the cap rim."""
    return 1.85 + 0.04 * math.sin(5.0 * angle + 0.4)

# ==========================================
# Material Setup
# ==========================================
def create_materials():
    mat_cap = bpy.data.materials.new(name="Mushroom_Cap_Mat")
    mat_cap.use_nodes = True
    bsdf = mat_cap.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.50, 0.33, 0.18, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.62

    mat_stem = bpy.data.materials.new(name="Mushroom_Stem_Mat")
    mat_stem.use_nodes = True
    bsdf = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.87, 0.83, 0.74, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.88

    mat_gills = bpy.data.materials.new(name="Mushroom_Gills_Mat")
    mat_gills.use_nodes = True
    bsdf = mat_gills.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.76, 0.66, 0.55, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.75

    return mat_cap, mat_stem, mat_gills

# ==========================================
# Procedural Mesh Generation
# ==========================================
bm = bmesh.new()

# Material mapping: 0 = Cap, 1 = Stem, 2 = Gills

# ------------------------------------------
# 1. BUILD STEM WITH CURVE & TILTED BASE
# ------------------------------------------
num_stem_rings = 70
ring_verts_count = 32

ts = [i / (num_stem_rings - 1) for i in range(num_stem_rings)]
pts = [bezier_pt(t) for t in ts]
tangents = [bezier_tangent(t) for t in ts]

# Parallel transport frames for curve cross-sections
T0 = tangents[0]
ref = Vector((0, 0, 1)) if abs(T0.z) < 0.9 else Vector((1, 0, 0))
N0 = T0.cross(ref).normalized()
B0 = T0.cross(N0).normalized()

frames = [(pts[0], N0, B0, T0)]
curr_N, curr_B = N0, B0
for i in range(1, num_stem_rings):
    prev_T = tangents[i-1]
    curr_T = tangents[i]
    rot = prev_T.rotation_difference(curr_T)
    curr_N = rot @ curr_N
    curr_B = rot @ curr_B
    curr_N = (curr_N - curr_T * curr_T.dot(curr_N)).normalized()
    curr_B = curr_T.cross(curr_N).normalized()
    frames.append((pts[i], curr_N, curr_B, curr_T))

stem_ring_verts = []

for r_idx, t in enumerate(ts):
    center, N, B, T = frames[r_idx]
    r_base = get_stem_radius(t)
    
    current_ring = []
    for v_idx in range(ring_verts_count):
        angle = (v_idx / ring_verts_count) * 2.0 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        radial_dir = cos_a * N + sin_a * B
        pos_unscaled = center + radial_dir * r_base
        
        # Bumpy, fibrous organic texture
        disp = organic_noise(pos_unscaled.x, pos_unscaled.y, pos_unscaled.z) * 0.022
        fibers = math.sin(angle * 12.0 + t * 8.0) * 0.008
        scales = math.sin(angle * 6.0 + t * 24.0) * 0.025 * math.exp(-3.0 * t)
        
        r_total = r_base + disp + fibers + scales
        vert_pos = center + radial_dir * r_total
        
        # Base ring flattening/ground alignment
        if t == 0:
            vert_pos.z = max(0.0, vert_pos.z - 0.02)
            
        v = bm.verts.new(vert_pos)
        current_ring.append(v)
        
    stem_ring_verts.append(current_ring)

# Stem quad faces
for i in range(num_stem_rings - 1):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i+1]
    for j in range(ring_verts_count):
        j_next = (j + 1) % ring_verts_count
        f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
        f.material_index = 1

# Bottom root face
bottom_center = pts[0] - tangents[0] * 0.05
bottom_center.z = 0.0
v_bot_center = bm.verts.new(bottom_center)
for j in range(ring_verts_count):
    j_next = (j + 1) % ring_verts_count
    f = bm.faces.new([v_bot_center, stem_ring_verts[0][j_next], stem_ring_verts[0][j]])
    f.material_index = 1

# ------------------------------------------
# 2. ANNULUS (VEIL SKIRT ON UPPER STEM)
# ------------------------------------------
num_skirt_rings = 10
skirt_verts_count = 32
skirt_t = 0.78
skirt_origin, N_s, B_s, T_skirt = frames[int(skirt_t * (num_stem_rings - 1))]
r_skirt_attach = get_stem_radius(skirt_t)

skirt_grid = []
for i in range(num_skirt_rings):
    v_frac = i / (num_skirt_rings - 1)
    radial_expand = r_skirt_attach + 0.20 * math.pow(v_frac, 0.7)
    droop = -0.16 * v_frac
    
    ring = []
    for j in range(skirt_verts_count):
        angle = (j / skirt_verts_count) * 2.0 * math.pi
        pleats = 0.012 * math.sin(angle * 20.0) * v_frac
        r_curr = radial_expand + pleats
        offset = math.cos(angle) * N_s * r_curr + math.sin(angle) * B_s * r_curr + T_skirt * droop
        v = bm.verts.new(skirt_origin + offset)
        ring.append(v)
    skirt_grid.append(ring)

for i in range(num_skirt_rings - 1):
    r1 = skirt_grid[i]
    r2 = skirt_grid[i+1]
    for j in range(skirt_verts_count):
        j_next = (j + 1) % skirt_verts_count
        f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
        f.material_index = 1

# ------------------------------------------
# 3. BUILD CAP (DOME & UNDERSIDE CAVITY)
# ------------------------------------------
num_u_top = 22
num_u_bot = 18
num_theta = 96

Z_stem_top = P3.z
R_stem_top = get_stem_radius(1.0)
Z_cap_apex = Z_stem_top + 0.42  # Apex of cap dome

# Cap Top Dome Grid
top_grid = []
for iu in range(1, num_u_top):
    u = iu / (num_u_top - 1)
    ring = []
    for it in range(num_theta):
        angle = (it / num_theta) * 2.0 * math.pi
        r_max = cap_rim_radius(angle)
        z_edge = cap_rim_z(angle)
        
        r = u * r_max
        # Dome profile from apex down to rim edge
        z_top = (1.0 - (u ** 1.8)) * Z_cap_apex + (u ** 1.8) * z_edge
        
        x_tmp = r * math.cos(angle)
        y_tmp = r * math.sin(angle)
        n_val = organic_noise(x_tmp, y_tmp, z_top)
        grooves = 0.012 * math.sin(angle * 24.0) * math.pow(u, 2.5)
        bump = n_val * 0.02 + grooves
        
        ring.append(bm.verts.new(Vector((x_tmp, y_tmp, z_top + bump))))
    top_grid.append(ring)

# Cap Underside Grid (creating hollow dome for gills)
bot_grid = []
for iu in range(num_u_bot):
    u_under = (iu + 1) / num_u_bot  # 0 at stem, 1 at rim
    ring = []
    for it in range(num_theta):
        angle = (it / num_theta) * 2.0 * math.pi
        r_max = cap_rim_radius(angle)
        z_edge = cap_rim_z(angle)
        
        r = (1.0 - u_under) * R_stem_top + u_under * r_max
        # Arching inside cap cavity
        z_under = (1.0 - u_under) * (Z_stem_top + 0.02) + u_under * (z_edge - 0.05) + 0.20 * math.sin(math.pi * u_under)
        
        x_tmp = r * math.cos(angle)
        y_tmp = r * math.sin(angle)
        ring.append(bm.verts.new(Vector((x_tmp, y_tmp, z_under))))
    bot_grid.append(ring)

# Apex vertex
v_apex = bm.verts.new(Vector((0.0, 0.0, Z_cap_apex + organic_noise(0, 0, Z_cap_apex) * 0.02)))

# Cap Apex Triangles
for it in range(num_theta):
    it_next = (it + 1) % num_theta
    f = bm.faces.new([v_apex, top_grid[0][it], top_grid[0][it_next]])
    f.material_index = 0

# Cap Top Quads
for iu in range(len(top_grid) - 1):
    r1 = top_grid[iu]
    r2 = top_grid[iu + 1]
    for it in range(num_theta):
        it_next = (it + 1) % num_theta
        f = bm.faces.new([r1[it], r1[it_next], r2[it_next], r2[it]])
        f.material_index = 0

# Cap Underside Quads
for iu in range(len(bot_grid) - 1):
    r1 = bot_grid[iu]
    r2 = bot_grid[iu + 1]
    for it in range(num_theta):
        it_next = (it + 1) % num_theta
        f = bm.faces.new([r1[it], r2[it], r2[it_next], r1[it_next]])
        f.material_index = 0

# Rim Connection Quads (closing cap margin)
r_top_last = top_grid[-1]
r_bot_last = bot_grid[-1]
for it in range(num_theta):
    it_next = (it + 1) % num_theta
    f = bm.faces.new([r_top_last[it], r_top_last[it_next], r_bot_last[it_next], r_bot_last[it]])
    f.material_index = 0

# ------------------------------------------
# 4. GILLS (LAMELLAE UNDER CAP DOME)
# ------------------------------------------
num_primary = 56
num_secondary = 56
num_tertiary = 112

gills_spec = []
for k in range(num_primary):
    gills_spec.append(((k / num_primary) * 2.0 * math.pi, 0.03, 0.92))
for k in range(num_secondary):
    gills_spec.append((((k + 0.5) / num_secondary) * 2.0 * math.pi, 0.35, 0.92))
for k in range(num_tertiary):
    if k % 2 != 0:
        gills_spec.append((((k + 0.25) / num_tertiary) * 2.0 * math.pi, 0.65, 0.92))

gill_samples = 12
gill_thickness = 0.004

for angle, u_start, u_end in gills_spec:
    r_max = cap_rim_radius(angle)
    z_edge = cap_rim_z(angle)
    
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    nx = -sin_a * (gill_thickness * 0.5)
    ny = cos_a * (gill_thickness * 0.5)
    
    top_l, top_r, bot_l, bot_r = [], [], [], []
    
    for s in range(gill_samples):
        s_frac = s / (gill_samples - 1)
        u_under = u_start + s_frac * (u_end - u_start)
        
        r = (1.0 - u_under) * R_stem_top + u_under * r_max
        # Attach directly to underside dome contour
        z_attach = (1.0 - u_under) * (Z_stem_top + 0.02) + u_under * (z_edge - 0.05) + 0.20 * math.sin(math.pi * u_under)
        
        # Blade depth hanging straight down into cavity
        depth = 0.16 * math.sin(math.pi * u_under)**0.7
        z_bottom = z_attach - depth + 0.002 * math.sin(s_frac * 24.0)
        
        cx, cy = r * cos_a, r * sin_a
        
        top_l.append(bm.verts.new(Vector((cx + nx, cy + ny, z_attach))))
        top_r.append(bm.verts.new(Vector((cx - nx, cy - ny, z_attach))))
        bot_l.append(bm.verts.new(Vector((cx + nx, cy + ny, z_bottom))))
        bot_r.append(bm.verts.new(Vector((cx - nx, cy - ny, z_bottom))))
        
    for s in range(gill_samples - 1):
        f1 = bm.faces.new([bot_l[s], bot_l[s+1], top_l[s+1], top_l[s]])
        f2 = bm.faces.new([top_r[s], top_r[s+1], bot_r[s+1], bot_r[s]])
        f3 = bm.faces.new([bot_r[s], bot_r[s+1], bot_l[s+1], bot_l[s]])
        f1.material_index = 2
        f2.material_index = 2
        f3.material_index = 2
        
    f_in = bm.faces.new([top_l[0], top_r[0], bot_r[0], bot_l[0]])
    f_out = bm.faces.new([top_r[-1], top_l[-1], bot_l[-1], bot_r[-1]])
    f_in.material_index = 2
    f_out.material_index = 2

# ==========================================
# Finalizing Object & Mesh Data
# ==========================================
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bm.normal_update()

mesh_data = bpy.data.meshes.new("MushroomMesh")
bm.to_mesh(mesh_data)
bm.free()

mesh_data.update()

# Set all faces to smooth shading
for poly in mesh_data.polygons:
    poly.use_smooth = True

mushroom_object = bpy.data.objects.new("Mushroom", mesh_data)
bpy.context.collection.objects.link(mushroom_object)

# Attach Materials
mat_cap, mat_stem, mat_gills = create_materials()
mushroom_object.data.materials.append(mat_cap)
mushroom_object.data.materials.append(mat_stem)
mushroom_object.data.materials.append(mat_gills)

# Select and activate object
bpy.context.view_layer.objects.active = mushroom_object
mushroom_object.select_set(True)