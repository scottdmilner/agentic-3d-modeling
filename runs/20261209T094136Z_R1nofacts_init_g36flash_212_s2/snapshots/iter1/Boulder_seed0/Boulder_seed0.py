import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear all existing objects in the scene safely without removing scene context
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

def fbm(p, octaves=3, lacunarity=2.0, gain=0.5):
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

# Create high-resolution base icosphere (~10,000 verts for detailed pitting and erosion)
bmesh.ops.create_icosphere(bm, subdivisions=5)

# First Pass: Base proportions (broad, low-profile, asymmetrical silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to broad low-profile boulder dimensions
    p.x *= 2.5
    p.y *= 1.8
    p.z *= 0.75
    
    # Asymmetric mass distortion
    p.x += math.sin(p.y * 0.8) * 0.30
    p.y += math.cos(p.x * 0.7) * 0.25
    
    # Grounded base flare out
    if p.z < 0.0:
        flare = 1.0 - p.z * 0.35
        p.x *= flare
        p.y *= flare
        
    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Second Pass: Flat-topped profile, sedimentary strata, pitting, and erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro structural undulations
    macro = (fbm(p * 0.4, octaves=3) - 0.5) * 0.45
    
    # 2. Broad flat-topped table profile
    if p.z > 0.05:
        height_factor = min(1.0, (p.z - 0.05) / 0.40)
        target_z = 0.55 + (fbm(Vector((p.x * 0.5, p.y * 0.5, 1.2)), octaves=2) - 0.5) * 0.12
        p.z = p.z * (1.0 - height_factor * 0.75) + target_z * (height_factor * 0.75)
    
    # 3. Weathered horizontal sedimentary strata
    z_warped = p.z * 5.0 + (fbm(p * 0.6, octaves=3) - 0.5) * 0.6
    strata_wave = math.sin(z_warped * math.pi)
    strata = math.tanh(strata_wave * 2.0) * 0.08
    shelf_lip = max(0.0, math.sin(z_warped * math.pi + 0.2)) ** 3 * 0.06
    
    # 4. Honeycombed erosion pitting detail
    pit_sample = noise(p * 8.5)
    pitting = -((max(0.0, pit_sample - 0.44) * 2.0) ** 2) * 0.15
    
    # 5. Granular sandstone surface grit
    grain = (fbm(p * 20.0, octaves=2) - 0.5) * 0.025
    
    # 6. Fractures and weathered ridges
    ridges = ridge_noise(p * 1.5, octaves=3) * 0.07
    
    # Apply total normal vector displacement
    disp = macro + strata + shelf_lip + pitting + grain + ridges
    v.co = p + n * disp

# Recalculate normals and set smooth shading
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link object explicitly to the current scene collection
scene_collection = bpy.context.scene.collection
scene_collection.objects.link(boulder_obj)

# Ensure object is active and selected in the viewport
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

# Update mesh geometry structure
mesh.update(calc_edges=True)
