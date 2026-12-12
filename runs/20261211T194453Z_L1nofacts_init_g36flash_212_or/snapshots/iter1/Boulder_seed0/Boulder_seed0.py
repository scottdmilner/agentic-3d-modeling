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
# NOISE HELPER FUNCTIONS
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

# ---------------------------------------------------------
# GEOMETRY GENERATION
# ---------------------------------------------------------
bm = bmesh.new()

# Create high resolution base icosphere (~40,960 faces for rich detail)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# Pass 1: Proportions & Macro Form (broad, low-profile silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Low profile sandstone table/boulder shape
    p.x *= 2.5
    p.y *= 1.8
    p.z *= 0.70

    # Asymmetrical organic distortion
    p.x += math.sin(p.y * 0.85 + 0.4) * 0.30
    p.y += math.cos(p.x * 0.75) * 0.22
    
    # Broad flared base
    if p.z < 0.0:
        flare = 1.0 - p.z * 0.35
        p.x *= flare
        p.y *= flare
        p.z *= 0.6  # Flatten bottom base
        
    v.co = p

bm.normal_update()

# Center bottom near ground plane
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z * 0.4

bm.normal_update()

# Pass 2: Surface Features (flat-top plateau, strata, pitting, erosion, grain)
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro undulating surface displacement
    macro = (fbm(p * 0.35, octaves=3) - 0.5) * 0.45
    
    # 2. Weathered flat top plateau
    if p.z > 0.30:
        top_factor = min(1.0, (p.z - 0.30) / 0.40)
        plateau_z = 0.65 + (fbm(Vector((p.x * 0.5, p.y * 0.5, 1.2)), octaves=2) - 0.5) * 0.12
        p.z = p.z * (1.0 - top_factor * 0.75) + plateau_z * (top_factor * 0.75)
    
    # 3. Horizontal sedimentary rock strata
    z_warped = p.z * 4.2 + (fbm(p * 0.6, octaves=3) - 0.5) * 0.6
    strata_wave = math.sin(z_warped * math.pi)
    strata = math.tanh(strata_wave * 2.2) * 0.08
    shelf_lip = max(0.0, math.sin(z_warped * math.pi + 0.25)) ** 3 * 0.06
    
    # 4. Deep pitting and honeycombed erosion pockets
    pit_sample = noise(p * 8.5)
    pitting = -((max(0.0, pit_sample - 0.40) * 2.0) ** 2) * 0.15
    
    # 5. Fine granular sandstone surface texture
    grain = (fbm(p * 20.0, octaves=2) - 0.5) * 0.025
    
    # 6. Fractures and sharp weathered ridges
    ridges = ridge_noise(p * 1.5, octaves=3) * 0.07
    
    # Combine displacements along normal
    disp = macro + strata + shelf_lip + pitting + grain + ridges
    v.co = p + n * disp

# Enable smooth shading for all faces
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Explicitly link object to scene collection
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Set as active and selected object
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

# Recalculate mesh normals and structure updates
mesh.update()