import bpy
import bmesh
import math
import random

def reset_scene():
    """Clear default scene objects, meshes, textures, and materials."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for tex in list(bpy.data.textures):
        bpy.data.textures.remove(tex, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

reset_scene()
random.seed(42)

def stem_center_path(t):
    """Calculates the central axis curve of the stem (gentle organic curve)."""
    # t ranges from 0.0 (base) to 1.0 (top)
    x = math.sin(t * math.pi * 1.1) * 0.32 + math.sin(t * math.pi * 2.3) * 0.05
    y = (1.0 - math.cos(t * math.pi * 0.85)) * 0.22 + math.sin(t * math.pi * 1.6) * 0.03
    z = t * 5.5
    return x, y, z

def stem_base_radius(t):
    """Calculates overall radius profile along height t (widening at base, tapering smoothly toward top)."""
    # Swollen flared bulbous base
    r_bulb = 0.42 * math.exp(-t * 8.5) + 0.18 * math.exp(-math.pow(t - 0.02, 2) / 0.005)
    # Main continuously tapering shaft
    r_main = 0.32 * (1.0 - 0.45 * t)
    # Subtle ring-wise organic modulation
    r_wave = 0.008 * math.sin(t * math.pi * 8.0)
    
    return r_bulb + r_main + r_wave

def organic_3d_noise(x, y, z):
    """Synthesizes deterministic multi-frequency 3D organic noise."""
    n1 = math.sin(x * 4.3 + z * 2.9) * math.cos(y * 4.1 - z * 2.2)
    n2 = math.sin(y * 10.1 + x * 7.7) * math.cos(z * 11.3) * 0.45
    n3 = math.sin(z * 22.4 + x * 16.1) * math.cos(y * 19.2) * 0.22
    n4 = math.sin(x * 45.0 + y * 41.0 + z * 33.0) * 0.10
    return n1 + n2 + n3 + n4

def surface_displacement(angle, t, x, y, z):
    """Computes fine organic fibrous ridges and surface bumps."""
    # Longitudinal fibrous striations running vertically along the stem
    fibers = 0.018 * math.sin(angle * 16.0 + math.sin(t * 7.0) * 1.5)
    fibers += 0.009 * math.cos(angle * 32.0 - z * 3.0)
    fibers += 0.004 * math.sin(angle * 64.0 + z * 8.0)
    
    # Bumpy organic nodes/warts
    noise_val = organic_3d_noise(x, y, z)
    bumps = noise_val * 0.025
    
    # Coarse roughness around the bulbous base
    base_roughness = 0.0
    if t < 0.25:
        factor = (0.25 - t) / 0.25
        base_roughness = (math.sin(angle * 7.0) * math.cos(z * 12.0) + organic_3d_noise(x * 2.5, y * 2.5, z * 2.5)) * 0.035 * factor

    return fibers + bumps + base_roughness

# Create BMesh for the complete stem assembly
bm = bmesh.new()

num_rings = 140
radial_verts = 56
grid = []

# --- 1. BUILD MAIN STEM CYLINDER ---
for i in range(num_rings):
    t = i / (num_rings - 1)
    cx, cy, cz = stem_center_path(t)
    r_base = stem_base_radius(t)
    
    ring = []
    for j in range(radial_verts):
        angle = 2.0 * math.pi * j / radial_verts
        
        # Base vertex position on smooth cylinder
        vx0 = cx + r_base * math.cos(angle)
        vy0 = cy + r_base * math.sin(angle)
        vz0 = cz
        
        # Surface displacement vector along radial direction
        disp = surface_displacement(angle, t, vx0, vy0, vz0)
        r = max(0.03, r_base + disp)
        
        vx = cx + r * math.cos(angle)
        vy = cy + r * math.sin(angle)
        vz = cz + math.sin(angle * 4.0) * 0.006 * (1.0 - t)
        
        vert = bm.verts.new((vx, vy, vz))
        ring.append(vert)
    grid.append(ring)

# Connect stem grid rings with quad faces
for i in range(num_rings - 1):
    for j in range(radial_verts):
        j_next = (j + 1) % radial_verts
        v1 = grid[i][j]
        v2 = grid[i + 1][j]
        v3 = grid[i + 1][j_next]
        v4 = grid[i][j_next]
        bm.faces.new([v1, v2, v3, v4])

# --- 2. TOP CAP ATTACHMENT SCAR ---
top_ring = grid[-1]
cx_top, cy_top, cz_top = stem_center_path(1.0)
top_center = bm.verts.new((cx_top, cy_top, cz_top - 0.05))

inner_top_ring = []
for j in range(radial_verts):
    angle = 2.0 * math.pi * j / radial_verts
    r_in = stem_base_radius(1.0) * 0.5
    ridge = 0.008 * math.sin(angle * 24.0)
    vx = cx_top + (r_in + ridge) * math.cos(angle)
    vy = cy_top + (r_in + ridge) * math.sin(angle)
    vz = cz_top - 0.03
    v = bm.verts.new((vx, vy, vz))
    inner_top_ring.append(v)

for j in range(radial_verts):
    j_next = (j + 1) % radial_verts
    bm.faces.new([top_ring[j], inner_top_ring[j], inner_top_ring[j_next], top_ring[j_next]])
    bm.faces.new([inner_top_ring[j], top_center, inner_top_ring[j_next]])

# --- 3. BOTTOM BULB CLOSURE ---
bottom_ring = grid[0]
cx_bot, cy_bot, cz_bot = stem_center_path(0.0)
bot_center = bm.verts.new((cx_bot, cy_bot, cz_bot - 0.20))

inner_bot_ring = []
for j in range(radial_verts):
    angle = 2.0 * math.pi * j / radial_verts
    r_in = stem_base_radius(0.0) * 0.55
    vx = cx_bot + r_in * math.cos(angle)
    vy = cy_bot + r_in * math.sin(angle)
    vz = cz_bot - 0.10
    v = bm.verts.new((vx, vy, vz))
    inner_bot_ring.append(v)

for j in range(radial_verts):
    j_next = (j + 1) % radial_verts
    bm.faces.new([bottom_ring[j_next], inner_bot_ring[j_next], inner_bot_ring[j], bottom_ring[j]])
    bm.faces.new([inner_bot_ring[j_next], bot_center, inner_bot_ring[j]])

# --- 4. MYCELIAL ROOTLETS (RHIZOMORPHS) AT BASE ---
num_roots = 9
for k in range(num_roots):
    base_angle = (2.0 * math.pi * k / num_roots) + random.uniform(-0.15, 0.15)
    root_segs = 10
    root_verts_ring = []
    
    for s in range(root_segs + 1):
        s_frac = s / root_segs
        dist = 0.5 + s_frac * (0.5 + random.uniform(0.0, 0.25))
        ang = base_angle + math.sin(s_frac * 3.0) * 0.20
        
        rx = cx_bot + dist * math.cos(ang)
        ry = cy_bot + dist * math.sin(ang)
        rz = cz_bot - 0.04 - math.pow(s_frac, 1.4) * 0.15 + math.sin(s_frac * 5.0) * 0.015
        
        r_tube = max(0.005, 0.038 * (1.0 - 0.85 * s_frac))
        
        tube_ring = []
        for c in range(4):
            c_ang = 2.0 * math.pi * c / 4.0
            tx = rx + r_tube * math.cos(c_ang)
            ty = ry + r_tube * math.sin(c_ang)
            tz = rz + r_tube * math.sin(c_ang) * 0.5
            v = bm.verts.new((tx, ty, tz))
            tube_ring.append(v)
        root_verts_ring.append(tube_ring)
        
    for s in range(root_segs):
        for c in range(4):
            c_next = (c + 1) % 4
            v1 = root_verts_ring[s][c]
            v2 = root_verts_ring[s + 1][c]
            v3 = root_verts_ring[s + 1][c_next]
            v4 = root_verts_ring[s][c_next]
            bm.faces.new([v1, v2, v3, v4])

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Convert BMesh to Mesh object
mesh = bpy.data.meshes.new("MushroomStemMesh")
bm.to_mesh(mesh)
bm.free()

stem_obj = bpy.data.objects.new("MushroomStem", mesh)
bpy.context.collection.objects.link(stem_obj)

# Align lowest point of geometry to Z = 0
min_z = min((stem_obj.matrix_world @ v.co).z for v in stem_obj.data.vertices)
for v in stem_obj.data.vertices:
    v.co.z -= min_z

# Activate object and set smooth shading
bpy.context.view_layer.objects.active = stem_obj
stem_obj.select_set(True)
bpy.ops.object.shade_smooth()

# --- MODIFIERS FOR HIGH DETAIL ORGANIC GEOMETRY ---
subsurf = stem_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

disp_mod = stem_obj.modifiers.new(name="OrganicBumps", type='DISPLACE')
bump_tex = bpy.data.textures.new("MushroomSkinTexture", type='CLOUDS')
bump_tex.noise_scale = 0.10
bump_tex.noise_depth = 4
disp_mod.texture = bump_tex
disp_mod.strength = 0.018
disp_mod.mid_level = 0.5

stem_obj.location = (0, 0, 0)
