import math
import random
import bmesh
import bpy
from mathutils import Noise, Vector

# Clean default scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# PARAMETERS & HELPER FUNCTIONS
# ---------------------------------------------------------
R_0 = 1.85        # Base radius of mushroom cap
H_0 = 1.15        # Base height of cap dome
U_STEM = 0.22     # Normalized inner radius for stem attachment
N_ANGULAR = 160   # Angular resolution around cap
N_RADIAL_TOP = 48 # Radial resolution for cap top
N_RADIAL_UND = 32 # Radial resolution for cap underside

def get_rim_radius(angle):
    """Generates an organic, irregular non-circular rim outline."""
    var1 = 0.11 * math.sin(3.0 * angle + 0.45)
    var2 = 0.06 * math.sin(5.0 * angle - 1.20)
    var3 = 0.03 * math.cos(8.0 * angle + 2.10)
    var4 = 0.015 * math.sin(13.0 * angle)
    return R_0 * (1.0 + var1 + var2 + var3 + var4)

def get_top_z(u, angle, x, y):
    """Calculates top surface height with organic wavy line patterns."""
    # Base rounded dome (parabolic with soft crown)
    z_base = H_0 * math.pow(max(0.0, 1.0 - u**2.15), 0.55)
    
    # Slight margin curvature droop near edge
    z_edge = -0.12 * (u**4.0) * H_0

    # Organic 3D procedural noise for wavy surface striations/grooves
    pos = Vector((x, y, z_base))
    n1 = Noise.noise(pos * 2.6 + Vector((1.2, 3.4, 5.6)))
    n2 = Noise.noise(pos * 5.8 + Vector((7.8, 0.1, 2.3)))

    # Wavy concentric/radial line patterns
    wave1 = math.sin(u * 42.0 + n1 * 7.5)
    wave2 = math.cos(angle * 14.0 + n2 * 5.5)

    # Combine into distinct organic ridges
    ridge = (wave1 * 0.65 + wave2 * 0.35) * (0.018 + 0.032 * u)
    fine_texture = Noise.noise(pos * 15.0) * 0.008

    return z_base + z_edge + ridge + fine_texture

def get_under_z(u, angle, x, y):
    """Calculates underside surface height (concave ceiling above gills)."""
    u_norm = (u - U_STEM) / (1.0 - U_STEM)
    u_norm = max(0.0, min(1.0, u_norm))

    z_rim = get_top_z(1.0, angle, x, y) - 0.045
    z_center = H_0 * 0.32

    # Concave curve bowing upwards into the cap interior
    concavity = 0.24 * math.sin(u_norm * math.pi)
    z_base = z_center + (z_rim - z_center) * (u_norm**0.75) + concavity

    pos = Vector((x, y, z_base))
    under_noise = Noise.noise(pos * 4.2) * 0.01
    return z_base + under_noise

def get_gill_depth(u, u_start, u_end):
    """Returns depth profile of a gill blade tapering at both ends."""
    if u <= u_start or u >= u_end:
        return 0.005
    t = (u - u_start) / (u_end - u_start)
    return 0.22 * math.pow(math.sin(t * math.pi), 0.70) + 0.015

# ---------------------------------------------------------
# BMESH CREATION
# ---------------------------------------------------------
bm = bmesh.new()

MAT_CAP = 0
MAT_GILL = 1
MAT_STEM = 2

# 1. BUILD CAP SKIN MESH (Top Dome + Underside Cavity)
top_grid = [] # [radial_idx][angular_idx] -> BMVert
und_grid = [] # [radial_idx][angular_idx] -> BMVert

# Center vertex on apex of top cap
v_top_apex = bm.verts.new((0.0, 0.0, get_top_z(0.0, 0.0, 0.0, 0.0)))

# Top surface rings
for r_idx in range(1, N_RADIAL_TOP + 1):
    u = r_idx / N_RADIAL_TOP
    ring = []
    for a_idx in range(N_ANGULAR):
        ang = (2.0 * math.pi * a_idx) / N_ANGULAR
        r_rim = get_rim_radius(ang)
        r = u * r_rim
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        z = get_top_z(u, ang, x, y)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    top_grid.append(ring)

# Apex fan faces
for a_idx in range(N_ANGULAR):
    a_next = (a_idx + 1) % N_ANGULAR
    f = bm.faces.new([v_top_apex, top_grid[0][a_idx], top_grid[0][a_next]])
    f.material_index = MAT_CAP

# Top quad rings faces
for r_idx in range(N_RADIAL_TOP - 1):
    r_curr = top_grid[r_idx]
    r_next = top_grid[r_idx + 1]
    for a_idx in range(N_ANGULAR):
        a_next = (a_idx + 1) % N_ANGULAR
        f = bm.faces.new([r_curr[a_idx], r_next[a_idx], r_next[a_next], r_curr[a_next]])
        f.material_index = MAT_CAP

# Underside surface rings (from rim u=1.0 down to stem socket u=U_STEM)
for r_idx in range(N_RADIAL_UND + 1):
    u_under = r_idx / N_RADIAL_UND
    u = 1.0 - u_under * (1.0 - U_STEM)
    ring = []
    for a_idx in range(N_ANGULAR):
        ang = (2.0 * math.pi * a_idx) / N_ANGULAR
        r_rim = get_rim_radius(ang)
        r = u * r_rim
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        z = get_under_z(u, ang, x, y)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    und_grid.append(ring)

# Connect rim edge (Top outer ring to Underside first ring)
top_rim = top_grid[-1]
und_rim = und_grid[0]
for a_idx in range(N_ANGULAR):
    a_next = (a_idx + 1) % N_ANGULAR
    f = bm.faces.new([top_rim[a_idx], und_rim[a_idx], und_rim[a_next], top_rim[a_next]])
    f.material_index = MAT_CAP

# Underside quad rings faces
for r_idx in range(N_RADIAL_UND):
    r_curr = und_grid[r_idx]
    r_next = und_grid[r_idx + 1]
    for a_idx in range(N_ANGULAR):
        a_next = (a_idx + 1) % N_ANGULAR
        f = bm.faces.new([r_curr[a_idx], r_next[a_idx], r_next[a_next], r_curr[a_next]])
        f.material_index = MAT_GILL

# 2. STEM STUB ATTACHMENT
stem_socket_ring = und_grid[-1]
N_STEM_RINGS = 10
stem_grid = []

for r_idx in range(N_STEM_RINGS):
    t = (r_idx + 1) / N_STEM_RINGS
    z_height = get_under_z(U_STEM, 0.0, 0.0, 0.0) - t * 0.45
    ring = []
    for a_idx in range(N_ANGULAR):
        ang = (2.0 * math.pi * a_idx) / N_ANGULAR
        r_base = U_STEM * get_rim_radius(ang) * (1.0 - 0.15 * t)
        
        # Fibrous stem striations
        fibers = 0.015 * math.sin(16.0 * ang) + 0.008 * math.cos(32.0 * ang)
        r = r_base + fibers
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        v = bm.verts.new((x, y, z_height))
        ring.append(v)
    stem_grid.append(ring)

# Connect stem socket ring to stem body
r_prev = stem_socket_ring
for r_idx in range(N_STEM_RINGS):
    r_curr = stem_grid[r_idx]
    for a_idx in range(N_ANGULAR):
        a_next = (a_idx + 1) % N_ANGULAR
        f = bm.faces.new([r_prev[a_idx], r_curr[a_idx], r_curr[a_next], r_prev[a_next]])
        f.material_index = MAT_STEM
    r_prev = r_curr

# Stem bottom cap (flat cut stem base)
v_stem_bottom_center = bm.verts.new((0.0, 0.0, get_under_z(U_STEM, 0.0, 0.0, 0.0) - 0.45))
bottom_stem_ring = stem_grid[-1]
for a_idx in range(N_ANGULAR):
    a_next = (a_idx + 1) % N_ANGULAR
    f = bm.faces.new([v_stem_bottom_center, bottom_stem_ring[a_next], bottom_stem_ring[a_idx]])
    f.material_index = MAT_STEM

# 3. MUSHROOM GILLS (LAMELLAE) GENERATION
def add_gill_blade(ang_base, u_start, u_end, thickness, gill_seed):
    num_pts = 7
    pts_lt = [] # Left Top
    pts_lb = [] # Left Bottom
    pts_rt = [] # Right Top
    pts_rb = [] # Right Bottom

    for i in range(num_pts):
        t = i / (num_pts - 1)
        u = u_start + (u_end - u_start) * t

        # Wavy organic wiggle along radial path
        wiggle = 0.012 * math.sin(t * 12.0 + gill_seed * 1.8)
        ang = ang_base + wiggle

        r_rim = get_rim_radius(ang)
        r = u * r_rim
        x = r * math.cos(ang)
        y = r * math.sin(ang)

        z_top = get_under_z(u, ang, x, y)
        depth = get_gill_depth(u, u_start, u_end)
        z_bot = z_top - depth

        # Tangent vector perpendicular to radial direction for width offset
        rad_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        tang_dir = Vector((-rad_dir.y, rad_dir.x, 0.0))
        offset = tang_dir * (thickness * 0.5)

        pos_top = Vector((x, y, z_top))
        pos_bot = Vector((x, y, z_bot))

        v_lt = bm.verts.new(pos_top + offset)
        v_lb = bm.verts.new(pos_bot + offset)
        v_rt = bm.verts.new(pos_top - offset)
        v_rb = bm.verts.new(pos_bot - offset)

        pts_lt.append(v_lt)
        pts_lb.append(v_lb)
        pts_rt.append(v_rt)
        pts_rb.append(v_rb)

    for i in range(num_pts - 1):
        # Left wall
        f1 = bm.faces.new([pts_lt[i], pts_lt[i + 1], pts_lb[i + 1], pts_lb[i]])
        f1.material_index = MAT_GILL
        # Right wall
        f2 = bm.faces.new([pts_rt[i], pts_rb[i], pts_rb[i + 1], pts_rt[i + 1]])
        f2.material_index = MAT_GILL
        # Bottom edge
        f3 = bm.faces.new([pts_lb[i], pts_lb[i + 1], pts_rb[i + 1], pts_rb[i]])
        f3.material_index = MAT_GILL

    # Inner & Outer End Caps
    f_in = bm.faces.new([pts_lt[0], pts_lb[0], pts_rb[0], pts_rt[0]])
    f_in.material_index = MAT_GILL
    f_out = bm.faces.new([pts_lt[-1], pts_rt[-1], pts_rb[-1], pts_lb[-1]])
    f_out.material_index = MAT_GILL

# Generate tiered density of radial gills
TOTAL_ANGULAR_STEPS = 160
gill_count = 0

for a_idx in range(TOTAL_ANGULAR_STEPS):
    ang = (2.0 * math.pi * a_idx) / TOTAL_ANGULAR_STEPS

    # Tier 1: Primary Full-Length Gills
    add_gill_blade(ang, u_start=0.23, u_end=0.96, thickness=0.011, gill_seed=gill_count)
    gill_count += 1

    # Tier 2: Secondary Half-Length Gills
    ang_sec = ang + (math.pi / TOTAL_ANGULAR_STEPS)
    add_gill_blade(ang_sec, u_start=0.45, u_end=0.96, thickness=0.010, gill_seed=gill_count)
    gill_count += 1

    # Tier 3: Tertiary Short Outer Gills
    ang_tert1 = ang + (math.pi / (2.0 * TOTAL_ANGULAR_STEPS))
    ang_tert2 = ang + (3.0 * math.pi / (2.0 * TOTAL_ANGULAR_STEPS))
    add_gill_blade(ang_tert1, u_start=0.68, u_end=0.96, thickness=0.009, gill_seed=gill_count)
    gill_count += 1
    add_gill_blade(ang_tert2, u_start=0.68, u_end=0.96, thickness=0.009, gill_seed=gill_count)
    gill_count += 1

# ---------------------------------------------------------
# MESH FINALIZE & OBJECT CREATION
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh = bpy.data.meshes.new("MushroomCapMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("MushroomCap", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Smooth shading across all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# ---------------------------------------------------------
# MATERIAL ASSIGNMENTS
# ---------------------------------------------------------
mat_cap = bpy.data.materials.new(name="Cap_BeigeTan")
mat_cap.use_nodes = True
bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
if bsdf_cap:
    bsdf_cap.inputs["Base Color"].default_value = (0.72, 0.56, 0.38, 1.0)
    bsdf_cap.inputs["Roughness"].default_value = 0.65

mat_gill = bpy.data.materials.new(name="Gills_DarkBrown")
mat_gill.use_nodes = True
bsdf_gill = mat_gill.node_tree.nodes.get("Principled BSDF")
if bsdf_gill:
    bsdf_gill.inputs["Base Color"].default_value = (0.15, 0.08, 0.05, 1.0)
    bsdf_gill.inputs["Roughness"].default_value = 0.85

mat_stem = bpy.data.materials.new(name="Stem_Cream")
mat_stem.use_nodes = True
bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
if bsdf_stem:
    bsdf_stem.inputs["Base Color"].default_value = (0.85, 0.80, 0.72, 1.0)
    bsdf_stem.inputs["Roughness"].default_value = 0.70

obj.data.materials.append(mat_cap)
obj.data.materials.append(mat_gill)
obj.data.materials.append(mat_stem)
