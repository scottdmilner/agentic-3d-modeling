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
random.seed(101)

# --- 1. MUSHROOM STEM GEOMETRY GENERATION ---
bm = bmesh.new()

num_rings = 160
radial_verts = 64

def curve_path(t):
    """Gentle natural curve bowed in 3D space."""
    # t from 0 (base) to 1 (top)
    x = math.sin(t * math.pi * 0.85) * 0.35 + math.sin(t * math.pi * 2.1) * 0.05
    y = (1.0 - math.cos(t * math.pi * 0.7)) * 0.20
    z = t * 5.2
    return x, y, z

def stem_radius(t):
    """Radius tapering continuously from wide swollen base to narrower top."""
    # Swollen bulb base fading smoothly into main shaft
    r_bulb = 0.55 * math.exp(-t * 6.0)
    # Continuous taper along stem length (widening at base, tapering toward top)
    r_shaft = 0.32 * (1.0 - 0.42 * t)
    # Very slight flare at top rim connection
    r_top_flare = 0.04 * math.pow(max(0.0, t - 0.85) / 0.15, 2.0)
    return r_bulb + r_shaft + r_top_flare

def organic_noise(x, y, z):
    """Multi-scale deterministic organic noise for natural bumpy skin."""
    n1 = math.sin(x * 5.2 + z * 3.7) * math.cos(y * 4.8 - z * 2.9)
    n2 = math.sin(y * 12.3 + x * 9.1) * math.cos(z * 14.2) * 0.4
    n3 = math.sin(z * 28.0 + x * 21.0) * math.cos(y * 24.0) * 0.2
    return n1 + n2 + n3

# Build stem rings
grid = []
for i in range(num_rings):
    t = i / (num_rings - 1)
    cx, cy, cz = curve_path(t)
    r_base = stem_radius(t)
    
    ring = []
    for j in range(radial_verts):
        angle = 2.0 * math.pi * j / radial_verts
        
        # Base circular position
        px = cx + r_base * math.cos(angle)
        py = cy + r_base * math.sin(angle)
        pz = cz
        
        # Organic surface bumps and subtle vertical fibrous texture
        n_val = organic_noise(px, py, pz)
        fiber = math.sin(angle * 14.0 + math.sin(t * 6.0) * 2.0) * 0.012
        bump = n_val * 0.025
        
        # Extra rough texture at the base
        base_extra = 0.0
        if t < 0.2:
            base_extra = organic_noise(px * 2.0, py * 2.0, pz * 2.0) * 0.035 * (1.0 - t / 0.2)
            
        r_displaced = max(0.03, r_base + fiber + bump + base_extra)
        
        vx = cx + r_displaced * math.cos(angle)
        vy = cy + r_displaced * math.sin(angle)
        vz = cz
        
        v = bm.verts.new((vx, vy, vz))
        ring.append(v)
    grid.append(ring)

# Connect main stem quad faces
for i in range(num_rings - 1):
    for j in range(radial_verts):
        j_next = (j + 1) % radial_verts
        bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j_next], grid[i][j_next]])

# --- 2. SOFT ORGANIC ANNULAR SKIRT (RING) ---
# Soft, drooping, organic ring integrated seamlessly onto upper stem (t ~ 0.72)
t_skirt_attach = 0.72
idx_attach = int(t_skirt_attach * (num_rings - 1))
cx_s, cy_s, cz_s = curve_path(t_skirt_attach)
r_skirt_stem = stem_radius(t_skirt_attach)

skirt_rings = 5
skirt_verts_grid = []

for sr in range(skirt_rings):
    s_frac = sr / (skirt_rings - 1)  # 0 inside stem, 1 outer rim
    ring_layer = []
    
    for j in range(radial_verts):
        angle = 2.0 * math.pi * j / radial_verts
        
        # Ruffled undulating edge
        ruffle = math.sin(angle * 9.0) * 0.03 + math.cos(angle * 13.0) * 0.015
        r_layer = r_skirt_stem + s_frac * (0.22 + ruffle)
        
        # Droop downwards softly clinging to the stem shape
        droop = -math.pow(s_frac, 1.4) * 0.28 + math.sin(angle * 6.0) * 0.015
        
        vx = cx_s + r_layer * math.cos(angle)
        vy = cy_s + r_layer * math.sin(angle)
        vz = cz_s + droop
        
        v = bm.verts.new((vx, vy, vz))
        ring_layer.append(v)
    skirt_verts_grid.append(ring_layer)

for sr in range(skirt_rings - 1):
    for j in range(radial_verts):
        j_next = (j + 1) % radial_verts
        bm.faces.new([
            skirt_verts_grid[sr][j],
            skirt_verts_grid[sr + 1][j],
            skirt_verts_grid[sr + 1][j_next],
            skirt_verts_grid[sr][j_next]
        ])

# --- 3. TOP AND BOTTOM CLOSURES ---
# Top cap scar recess
cx_top, cy_top, cz_top = curve_path(1.0)
v_top_center = bm.verts.new((cx_top, cy_top, cz_top - 0.08))
for j in range(radial_verts):
    j_next = (j + 1) % radial_verts
    bm.faces.new([grid[-1][j], v_top_center, grid[-1][j_next]])

# Rounded bottom base cap
cx_bot, cy_bot, cz_bot = curve_path(0.0)
v_bot_center = bm.verts.new((cx_bot, cy_bot, cz_bot - 0.15))
for j in range(radial_verts):
    j_next = (j + 1) % radial_verts
    bm.faces.new([grid[0][j_next], v_bot_center, grid[0][j]])

# Finalize BMesh geometry
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("MushroomStemMesh")
bm.to_mesh(mesh)
bm.free()

stem_obj = bpy.data.objects.new("MushroomStem", mesh)
bpy.context.collection.objects.link(stem_obj)

# Align base to ground Z=0
min_z = min((stem_obj.matrix_world @ v.co).z for v in stem_obj.data.vertices)
for v in stem_obj.data.vertices:
    v.co.z -= min_z

# Set smooth shading
bpy.context.view_layer.objects.active = stem_obj
stem_obj.select_set(True)
bpy.ops.object.shade_smooth()

# --- MODIFIERS FOR NATURAL ORGANIC SURFACE ---
# 1. Subdivision Surface
subsurf = stem_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# 2. Organic Bump Displacement
disp_mod = stem_obj.modifiers.new(name="OrganicBumps", type='DISPLACE')
bump_tex = bpy.data.textures.new("MushroomSkinTexture", type='VORONOI')
bump_tex.noise_scale = 0.08
bump_tex.distance_metric = 'DISTANCE'
disp_mod.texture = bump_tex
disp_mod.strength = 0.018
disp_mod.mid_level = 0.5

# --- PALE ORGANIC MATERIAL ---
mat = bpy.data.materials.new(name="PaleMushroomSkin")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Off-white / pale ivory natural color
    bsdf.inputs["Base Color"].default_value = (0.91, 0.88, 0.82, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.65
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.2
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.95, 0.90, 0.82, 1.0)

stem_obj.data.materials.append(mat)
stem_obj.location = (0, 0, 0)