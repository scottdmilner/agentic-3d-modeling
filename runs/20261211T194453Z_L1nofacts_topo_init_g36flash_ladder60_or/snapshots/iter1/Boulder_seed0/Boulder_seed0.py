import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear existing objects safely without breaking context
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

# Create base icosphere (subdivision level 5 provides ~10k verts for high detail)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# First Pass: Base proportions (broad, low-profile, asymmetrical silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to wide, low-profile boulder dimensions (~3.5m x 2.6m x 1.2m)
    p.x *= 2.0
    p.y *= 1.5
    p.z *= 0.75
    
    # Organic asymmetric mass distortion
    p.x += math.sin(p.y * 1.2) * 0.22
    p.y += math.cos(p.x * 1.1) * 0.18
    
    # Grounded base flare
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
    macro = (fbm(p * 0.4, octaves=3) - 0.5) * 0.35
    
    # 2. Broad flat-topped table profile
    if p.z > 0.0:
        height_factor = min(1.0, p.z / 0.45)
        target_z = 0.40 + (fbm(Vector((p.x * 0.5, p.y * 0.5, 0.0)), octaves=2) - 0.5) * 0.10
        p.z = p.z * (1.0 - height_factor * 0.65) + target_z * (height_factor * 0.65)
    
    # 3. Weathered horizontal sedimentary strata
    z_warped = p.z * 4.0 + (fbm(p * 0.8, octaves=3) - 0.5) * 0.4
    strata_wave = math.sin(z_warped * math.pi)
    strata = math.tanh(strata_wave * 2.0) * 0.06
    shelf_lip = (max(0.0, math.sin(z_warped * math.pi + 0.2)) ** 3) * 0.04
    
    # 4. Honeycombed erosion pitting detail
    pit_sample = noise(p * 8.0)
    pitting = -((max(0.0, pit_sample - 0.44) * 2.0) ** 2) * 0.12
    
    # 5. Granular sandstone surface texture
    grain = (fbm(p * 20.0, octaves=2) - 0.5) * 0.02
    
    # 6. Fractures and weathered ridges
    ridges = ridge_noise(p * 1.5, octaves=3) * 0.05
    
    # Apply total normal vector displacement
    disp = macro + strata + shelf_lip + pitting + grain + ridges
    v.co = p + n * disp

# Recalculate normals and center geometry perfectly at origin
bm.normal_update()

min_x = min(v.co.x for v in bm.verts)
max_x = max(v.co.x for v in bm.verts)
min_y = min(v.co.y for v in bm.verts)
max_y = max(v.co.y for v in bm.verts)
min_z = min(v.co.z for v in bm.verts)
max_z = max(v.co.z for v in bm.verts)

center = Vector(((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5))

for v in bm.verts:
    v.co -= center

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

# Explicitly link object to scene root collection
bpy.context.scene.collection.objects.link(boulder_obj)

# Set as active and selected object
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

# Update mesh data
mesh.update()