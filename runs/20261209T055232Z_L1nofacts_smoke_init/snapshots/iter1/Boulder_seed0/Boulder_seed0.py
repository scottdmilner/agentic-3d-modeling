import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# ---------------------------------------------------------
# CLEAR SCENE OBJECTS
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

# ---------------------------------------------------------
# NOISE UTILITY FUNCTIONS
# ---------------------------------------------------------
def snoise(p):
    """Wrapper for 3D Perlin noise."""
    return noise(p)

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion for organic fractal surfaces."""
    val = 0.0
    amp = 1.0
    tot = 0.0
    cp = p.copy()
    for _ in range(octaves):
        val += snoise(cp) * amp
        tot += amp
        amp *= gain
        cp = cp * lacunarity
    return val / tot if tot > 0 else 0.0

def ridge_fbm(p, octaves=3):
    """Ridged noise for sharp erosion cuts and fracture lines."""
    val = 0.0
    amp = 1.0
    tot = 0.0
    cp = p.copy()
    for _ in range(octaves):
        n = abs(snoise(cp) - 0.5) * 2.0
        n = 1.0 - n
        val += n * n * amp
        tot += amp
        amp *= 0.5
        cp = cp * 2.0
    return val / tot if tot > 0 else 0.0

# ---------------------------------------------------------
# 1. CREATE GEOMETRY IN BMESH
# ---------------------------------------------------------
bm = bmesh.new()

# Create base icosphere (subdivision 5 provides ~10,242 vertices for detailed deformation)
bmesh.ops.create_icosphere(bm, subdivisions=5)
bm.normal_update()

# --- Pass 1: Overall Proportions & Broad Mesa / Table Top Shape ---
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to wide low-profile boulder dimensions
    p.x *= 2.6
    p.y *= 1.9
    p.z *= 0.95
    
    # Macro shape distortion & asymmetry
    p.x += fbm(p * 0.35 + Vector((1.2, 3.4, 5.6)), octaves=3) * 0.45
    p.y += fbm(p * 0.35 + Vector((7.8, 9.0, 2.1)), octaves=3) * 0.35
    
    # Flatten top into broad irregular table / mesa top
    if p.z > 0.1:
        top_factor = min(1.0, (p.z - 0.1) / 0.55)
        flat_z = 0.60 + (fbm(Vector((p.x * 0.5, p.y * 0.5, 1.5)), octaves=2) - 0.5) * 0.12
        p.z = p.z * (1.0 - top_factor * 0.70) + flat_z * (top_factor * 0.70)
        
    # Flared grounded base
    if p.z < 0.0:
        base_factor = min(1.0, abs(p.z) / 0.6)
        p.x *= (1.0 + base_factor * 0.15)
        p.y *= (1.0 + base_factor * 0.15)
        p.z *= 0.6
        
    v.co = p

bm.normal_update()

# --- Pass 2: Sedimentary Strata, Erosion, Pitting & Granular Grit ---
for v in bm.verts:
    p = v.co.copy()
    norm = v.normal.copy()
    
    # 1. Horizontal sedimentary strata terraces (sandstone layering)
    z_warped = p.z * 4.8 + (fbm(p * 0.7, octaves=2) - 0.5) * 0.6
    strata_wave = math.sin(z_warped * math.pi)
    strata_disp = math.tanh(strata_wave * 2.5) * 0.075
    
    # 2. Weathered blocky erosion fractures
    erosion = (ridge_fbm(p * 1.3, octaves=3) - 0.35) * 0.09
    
    # 3. Fine pitting detail (wind/water pitting)
    pit_sample = fbm(p * 6.5, octaves=3)
    pitting = -pow(max(0.0, pit_sample - 0.52) * 2.1, 2) * 0.14
    
    # 4. Granular sandstone surface grit
    grit = (fbm(p * 16.0, octaves=2) - 0.5) * 0.02
    
    # Total displacement along vertex normal
    total_disp = strata_disp + erosion + pitting + grit
    v.co = p + norm * total_disp

# Recalculate normals after displacement
bm.normal_update()

# --- Pass 3: Ground Alignment ---
# Ensure bottom of boulder sits exactly on ground plane Z = 0
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z

# Smooth shading on all faces
for f in bm.faces:
    f.smooth = True

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.collection.objects.link(boulder_obj)

# Add Subdivision Surface Modifier for smooth render curves
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Set active object
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

mesh.update()
