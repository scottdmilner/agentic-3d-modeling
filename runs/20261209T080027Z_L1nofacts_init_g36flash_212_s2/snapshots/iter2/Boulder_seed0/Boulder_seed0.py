import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Safely clear existing objects in the scene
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

# Icosphere with subdivision level 5 (~10,242 verts, 20,480 faces)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# First Pass: Base proportions (broad, low-profile, asymmetrical silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to low-profile boulder dimensions (wide X/Y, low Z height)
    p.x *= 1.4
    p.y *= 1.0
    p.z *= 0.45
    
    # Asymmetric mass distortion
    p.x += math.sin(p.y * 1.2) * 0.20
    p.y += math.cos(p.x * 1.1) * 0.15
    
    # Grounded base flare out
    if p.z < 0.0:
        factor = 1.0 - (p.z / 0.45) * 0.20
        p.x *= factor
        p.y *= factor
        
    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

# Second Pass: Flat-topped profile, sedimentary strata, pitting, and erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Macro structural undulations
    macro = (fbm(p * 0.7, octaves=3) - 0.5) * 0.20
    
    # Broad flat-topped table profile
    if p.z > 0.02:
        top_blend = min(1.0, (p.z - 0.02) / 0.25)
        flat_z = 0.28 + (fbm(Vector((p.x * 0.8, p.y * 0.8, 0.0)), octaves=2) - 0.5) * 0.08
        p.z = p.z * (1.0 - top_blend * 0.70) + flat_z * (top_blend * 0.70)
    
    # Weathered horizontal sedimentary strata
    z_strata = p.z * 7.0 + (fbm(p * 1.2, octaves=2) - 0.5) * 0.3
    strata_wave = math.sin(z_strata * math.pi)
    strata = math.tanh(strata_wave * 2.5) * 0.04
    
    # Horizontal shelf overhangs
    shelf = max(0.0, math.sin(z_strata * math.pi + 0.2)) ** 3 * 0.025
    
    # Honeycombed erosion pitting detail
    pit_sample = noise(p * 12.0)
    pitting = -((max(0.0, pit_sample - 0.40) * 2.0) ** 2) * 0.06
    
    # Granular sandstone surface grit
    grain = (noise(p * 30.0) - 0.5) * 0.015
    
    # Weathered fractures and ridges
    ridges = ridge_noise(p * 2.5, octaves=3) * 0.03
    
    # Apply displacement
    disp = macro + strata + shelf + pitting + grain + ridges
    v.co = p + n * disp

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

# Center bounding box precisely at origin (0, 0, 0)
min_co = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
max_co = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
center = (min_co + max_co) * 0.5

for v in bm.verts:
    v.co -= center

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

# Set smooth face shading on generated mesh
for poly in mesh.polygons:
    poly.use_smooth = True

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link explicitly to main scene collection to guarantee render visibility
bpy.context.scene.collection.objects.link(boulder_obj)

# Set active and selected
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

# Add Subdivision Surface modifier for refined smooth erosion details
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

mesh.update()