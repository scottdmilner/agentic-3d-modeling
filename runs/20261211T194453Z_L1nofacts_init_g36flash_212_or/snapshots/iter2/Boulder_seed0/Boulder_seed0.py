import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# ---------------------------------------------------------
# SCENE CLEANUP
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)

# ---------------------------------------------------------
# NOISE & FACETING HELPER FUNCTIONS
# ---------------------------------------------------------
def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion noise generator."""
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        val += noise(p_curr) * amp
        total_amp += amp
        amp *= gain
        p_curr = p_curr * lacunarity
    return val / total_amp if total_amp > 0 else 0.0

def ridge_noise(p, octaves=3):
    """Ridged multifractal noise for erosion cracks and sharp rock ridges."""
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        n = abs((noise(p_curr) - 0.5) * 2.0)
        n = 1.0 - n
        val += n * n * amp
        total_amp += amp
        amp *= 0.5
        p_curr = p_curr * 2.0
    return val / total_amp if total_amp > 0 else 0.0

def facet_noise(p, scale=1.1):
    """Generates angular, planar rock facets via domain-warped stepped noise."""
    p_s = p * scale
    wx = fbm(p_s + Vector((1.7, 9.2, 0.4)), octaves=2) * 0.75
    wy = fbm(p_s + Vector((8.3, 2.8, 1.5)), octaves=2) * 0.75
    wz = fbm(p_s + Vector((4.1, 5.6, 7.2)), octaves=2) * 0.75
    p_w = p_s + Vector((wx, wy, wz))
    
    n_val = noise(p_w)
    steps = 6.0
    stepped = math.floor(n_val * steps) / steps
    return (n_val - stepped) * 0.35 + stepped

# ---------------------------------------------------------
# GEOMETRY GENERATION
# ---------------------------------------------------------
bm = bmesh.new()

# Create high-resolution base icosphere (~40,960 faces for rich detail)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# Pass 1: Proportions & Volumetric Silhouette (Massive boulder, not a flat slab)
for v in bm.verts:
    p = v.co.copy()
    
    # Substantial 3D volumetric boulder proportions
    p.x *= 1.85
    p.y *= 1.45
    p.z *= 1.35  # Increased height significantly for heavy boulder profile

    # Asymmetrical organic blockiness around perimeter
    angle = math.atan2(p.y, p.x)
    rad_mod = 1.0 + 0.16 * math.sin(angle * 3.0 + 0.4) + 0.10 * math.cos(angle * 2.0 - 0.7)
    p.x *= rad_mod
    p.y *= rad_mod

    # Uneven tapered base to sit naturally in ground
    if p.z < 0.2:
        z_factor = max(0.0, (0.2 - p.z) / 1.3)
        taper = 1.0 - z_factor * 0.30 + 0.08 * math.sin(angle * 4.0)
        p.x *= taper
        p.y *= taper

    v.co = p

bm.normal_update()

# Pass 2: Surface Features (Angular facets, sharp erosion cracks, strata, pitting)
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro undulating surface displacement
    macro = (fbm(p * 0.45, octaves=3) - 0.5) * 0.50
    
    # 2. Angular rock facets (chiseled planar faces & sharp rim edges)
    facets = (facet_noise(p, scale=1.05) - 0.4) * 0.28
    
    # 3. Weathered flat-topped plateau on upper region
    top_mask = max(0.0, min(1.0, (p.z - 0.4) / 0.8))
    plateau_disp = 0.0
    if top_mask > 0.0:
        plateau_noise = (fbm(Vector((p.x * 0.5, p.y * 0.5, 2.0)), octaves=3) - 0.5) * 0.16
        plateau_disp = plateau_noise * top_mask
        n.z = n.z * (1.0 - top_mask * 0.35) + top_mask * 0.35
        n.normalize()
    
    # 4. Horizontal sedimentary rock strata lines with shelf lips
    z_warped = p.z * 3.6 + (fbm(p * 0.7, octaves=2) - 0.5) * 0.5
    strata_wave = math.sin(z_warped * math.pi)
    strata = math.tanh(strata_wave * 2.4) * 0.07
    shelf_lip = max(0.0, math.sin(z_warped * math.pi + 0.25)) ** 4 * 0.06
    
    # 5. Deep sharp erosion crevices & cracks
    cracks_val = ridge_noise(p * 1.7, octaves=3)
    crack_depth = -max(0.0, (cracks_val - 0.52)) * 0.32
    
    # 6. Deep pitting and fine sandstone surface grain
    pit_sample = noise(p * 7.5)
    pitting = -((max(0.0, pit_sample - 0.42) * 2.2) ** 2) * 0.12
    grain = (fbm(p * 18.0, octaves=2) - 0.5) * 0.022
    
    # Combine total displacements along vertex normal
    total_disp = macro + facets + plateau_disp + strata + shelf_lip + crack_depth + pitting + grain
    v.co = p + n * total_disp

# Set smooth shading across faces
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# Align base to rest cleanly on Z = 0
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z

bm.normal_update()

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link object to current scene collection
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Set active object
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

mesh.update()