import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear all existing scene objects reliably
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

def safe_noise(p):
    """Safe noise evaluation wrapper."""
    try:
        return noise(p)
    except Exception:
        return 0.5

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion noise generator."""
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        val += safe_noise(p_curr) * amp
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
        n = abs((safe_noise(p_curr) - 0.5) * 2.0)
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

# Create base icosphere (subdivision 5 provides ~10,242 verts for detailed erosion and pitting)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# First Pass: Broad, low-profile, asymmetric boulder proportioning
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to low-profile silhouette (wide X/Y, compressed Z)
    p.x *= 2.5
    p.y *= 1.8
    p.z *= 0.75
    
    # Asymmetric mass warping
    p.x += math.sin(p.y * 1.1) * 0.30
    p.y += math.cos(p.x * 0.9) * 0.25
    
    # Broad flat-topped table plateau profile
    if p.z > 0.05:
        height_factor = min(1.0, (p.z - 0.05) / 0.45)
        p.z = p.z * (1.0 - height_factor * 0.65) + 0.40 * (height_factor * 0.65)
        
    v.co = p

bm.normal_update()

# Second Pass: Sedimentary strata, honeycombed pitting, and surface erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro structural undulations
    macro = (fbm(p * 0.40, octaves=3) - 0.5) * 0.35
    
    # 2. Weathered horizontal sedimentary strata layers
    z_warped = p.z * 4.2 + (fbm(p * 0.7, octaves=3) - 0.5) * 0.45
    strata_wave = math.sin(z_warped * math.pi * 2.0)
    strata = math.tanh(strata_wave * 2.5) * 0.065
    
    # 3. Honeycombed erosion pitting (sandstone pitting detail)
    pit_sample = safe_noise(p * 8.5)
    pitting = 0.0
    if pit_sample > 0.42:
        pitting = -((pit_sample - 0.42) * 2.0) ** 2 * 0.13
    
    # 4. Granular sandstone surface grit
    grain = (fbm(p * 18.0, octaves=2) - 0.5) * 0.022
    
    # 5. Fractures and sharp weathered ridges
    ridges = ridge_noise(p * 1.3, octaves=3) * 0.055
    
    # Total displacement along normal
    disp = macro + strata + pitting + grain + ridges
    v.co = p + n * disp

bm.normal_update()

# ---------------------------------------------------------
# 2. CENTER AND GROUND THE MESH AT ORIGIN
# ---------------------------------------------------------
min_z = min(v.co.z for v in bm.verts)
min_x = min(v.co.x for v in bm.verts)
max_x = max(v.co.x for v in bm.verts)
min_y = min(v.co.y for v in bm.verts)
max_y = max(v.co.y for v in bm.verts)

center_x = (min_x + max_x) / 2.0
center_y = (min_y + max_y) / 2.0

for v in bm.verts:
    v.co.x -= center_x
    v.co.y -= center_y
    v.co.z -= min_z  # Base sits cleanly on Z=0

# Set smooth face shading
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# ---------------------------------------------------------
# 3. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link directly to active scene collection so object is rendered reliably
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Set active object
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

mesh.update()
