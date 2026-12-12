import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear existing objects in the scene safely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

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

# Level 5 icosphere provides ~10,000 verts for detailed procedural deformation
bmesh.ops.create_icosphere(bm, subdivisions=5)
bm.normal_update()

# First Pass: Base proportions (broad, low-profile, asymmetrical silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to low-profile boulder dimensions (wide X/Y, low Z height)
    p.x *= 2.5
    p.y *= 1.8
    p.z *= 0.75
    
    # Asymmetric mass distortion
    p.x += math.sin(p.y * 0.8) * 0.35
    p.y += math.cos(p.x * 0.7) * 0.25
    
    # Grounded base flare out
    if p.z < 0.0:
        factor = 1.0 - (p.z / 0.75) * 0.25
        p.x *= factor
        p.y *= factor
        
    v.co = p

bm.normal_update()

# Second Pass: Flat-topped profile, sedimentary strata, pitting, and erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro structural undulations
    macro = (fbm(p * 0.35, octaves=3) - 0.5) * 0.35
    
    # 2. Broad flat-topped table profile
    if p.z > 0.05:
        top_blend = min(1.0, (p.z - 0.05) / 0.40)
        flat_z = 0.50 + (fbm(Vector((p.x * 0.5, p.y * 0.5, 0.0)), octaves=2) - 0.5) * 0.12
        p.z = p.z * (1.0 - top_blend * 0.75) + flat_z * (top_blend * 0.75)
    
    # 3. Weathered horizontal sedimentary strata
    z_strata = p.z * 4.5 + (fbm(p * 0.6, octaves=2) - 0.5) * 0.4
    strata_wave = math.sin(z_strata * math.pi)
    strata = math.tanh(strata_wave * 3.0) * 0.08
    
    # Horizontal shelf overhangs
    shelf = max(0.0, math.sin(z_strata * math.pi + 0.2)) ** 3 * 0.04
    
    # 4. Honeycombed erosion pitting detail
    pit_sample = noise(p * 8.5)
    pitting = -((max(0.0, pit_sample - 0.42) * 2.2) ** 2) * 0.12
    
    # 5. Granular sandstone surface grit
    grain = (noise(p * 22.0) - 0.5) * 0.025
    
    # 6. Weathered fractures and ridges
    ridges = ridge_noise(p * 1.5, octaves=3) * 0.05
    
    # Apply total normal vector displacement
    disp = macro + strata + shelf + pitting + grain + ridges
    v.co = p + n * disp

# Align base of boulder precisely to Z = 0
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z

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

# Ensure object is active and selected in context
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

# Add Subdivision Surface modifier for smooth erosion curves
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

mesh.update()