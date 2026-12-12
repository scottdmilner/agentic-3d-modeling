import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear all existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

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

# ---------------------------------------------------------
# 1. CREATE GEOMETRY IN BMESH
# ---------------------------------------------------------
bm = bmesh.new()

# Create high resolution base icosphere (level 6 provides ~40,000 verts for detailed pitting)
bmesh.ops.create_icosphere(bm, subdivisions=6)

bm.normal_update()

# First Pass: Base proportions (broad, low-profile, asymmetrical silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to low-profile boulder dimensions (wide X/Y, low Z height)
    p.x *= 2.4
    p.y *= 1.8
    p.z *= 0.75
    
    # Asymmetric mass distortion
    p.x += math.sin(p.y * 0.9) * 0.25
    p.y += math.cos(p.x * 0.8) * 0.20
    
    # Grounded base flare out
    if p.z < 0.0:
        p.x *= 1.12
        p.y *= 1.10
        
    v.co = p

bm.normal_update()

# Second Pass: Flat-topped profile, sedimentary strata, pitting, and erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro structural undulations
    macro = (fbm(p * 0.35, octaves=3) - 0.5) * 0.40
    
    # 2. Broad flat-topped table profile
    if p.z > 0.05:
        height_factor = min(1.0, (p.z - 0.05) / 0.45)
        target_z = 0.55 + (fbm(Vector((p.x * 0.6, p.y * 0.6, 0.0)), octaves=2) - 0.5) * 0.10
        p.z = p.z * (1.0 - height_factor * 0.70) + target_z * (height_factor * 0.70)
    
    # 3. Weathered horizontal sedimentary strata
    z_warped = p.z * 4.5 + (fbm(p * 0.7, octaves=3) - 0.5) * 0.5
    strata_wave = math.sin(z_warped * math.pi)
    strata = math.tanh(strata_wave * 2.5) * 0.07
    shelf_lip = max(0.0, math.sin(z_warped * math.pi + 0.3)) ** 3 * 0.05
    
    # 4. Honeycombed erosion pitting detail
    pit_sample = noise(p * 9.0)
    pitting = -((max(0.0, pit_sample - 0.42) * 2.2) ** 2) * 0.14
    
    # 5. Granular sandstone surface grit
    grain = (fbm(p * 22.0, octaves=2) - 0.5) * 0.025
    
    # 6. Fractures and weathered ridges
    ridges = ridge_noise(p * 1.4, octaves=3) * 0.06
    
    # Apply total normal vector displacement
    disp = macro + strata + shelf_lip + pitting + grain + ridges
    v.co = p + n * disp

# Set smooth face shading
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.collection.objects.link(boulder_obj)

# Recalculate mesh updates
mesh.update()