import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear existing objects while retaining scene/rendering settings
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh_data in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh_data, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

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

# Create base icosphere (subdivision 5 provides ~10,000 verts for detailed pitting)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# Pass 1: Scale and macro proportioning (broad, low-profile shape)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to wide, low-profile proportions (width ~3.6m, depth ~2.8m, height ~1.3m)
    p.x *= 1.85
    p.y *= 1.40
    p.z *= 0.65
    
    # Asymmetric macro distortion for organic rock silhouette
    p.x += math.sin(p.y * 1.2 + 0.5) * 0.25
    p.y += math.cos(p.x * 1.1) * 0.20
    
    # Base flare out for a grounded posture
    if p.z < 0.0:
        flare = 1.0 + abs(p.z) * 0.35
        p.x *= flare
        p.y *= flare
        
    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

# Pass 2: Surface details, flat top plateau, sedimentary strata, pitting
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Broad flat top table plateau
    if p.z > 0.0:
        flat_factor = min(1.0, (p.z / 0.45) ** 1.5)
        target_z = 0.42 + (fbm(Vector((p.x * 0.8, p.y * 0.8, 0.0)), octaves=3) - 0.5) * 0.12
        p.z = p.z * (1.0 - flat_factor * 0.75) + target_z * (flat_factor * 0.75)
    
    # 2. Macro undulation
    macro = (fbm(p * 0.4, octaves=3) - 0.5) * 0.35
    
    # 3. Horizontal sedimentary strata terraces
    z_strata = p.z * 5.0 + (fbm(p * 0.8, octaves=3) - 0.5) * 0.4
    strata_wave = math.sin(z_strata * math.pi)
    strata = math.tanh(strata_wave * 3.0) * 0.08
    shelf_lip = max(0.0, math.sin(z_strata * math.pi + 0.4)) ** 3 * 0.06
    
    # 4. Honeycombed erosion pitting & pockets
    pit_sample = noise(p * 7.5 + Vector((1.2, 3.4, 5.6)))
    pitting = -((max(0.0, pit_sample - 0.42) * 2.5) ** 2) * 0.15
    
    # 5. Granular sandstone grain detail
    grain = (fbm(p * 18.0, octaves=2) - 0.5) * 0.025
    
    # 6. Fractures and sharp weathered ridges
    ridges = ridge_noise(p * 1.3, octaves=3) * 0.07
    
    # Combine total normal displacement
    disp = macro + strata + shelf_lip + pitting + grain + ridges
    v.co = p + n * disp

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Set smooth face shading
for f in bm.faces:
    f.smooth = True

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT & CENTER AT ORIGIN
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

# Center mesh vertices around origin (0, 0, 0)
center = sum((v.co for v in mesh.vertices), Vector()) / len(mesh.vertices)
for v in mesh.vertices:
    v.co -= center

mesh.update()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.scene.collection.objects.link(boulder_obj)

# Set active object and selection
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)