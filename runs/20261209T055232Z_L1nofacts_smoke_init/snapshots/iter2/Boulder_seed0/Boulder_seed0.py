import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# ---------------------------------------------------------
# CLEAR SCENE OBJECTS & DATA
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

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

# Create base icosphere (subdivision level 4 gives 2,562 verts / 5,120 faces)
bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
bm.normal_update()

# --- Pass 1: Overall Proportions & Broad Mesa / Table Top Shape ---
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to wide low-profile boulder dimensions
    p.x *= 1.35
    p.y *= 1.00
    p.z *= 0.52
    
    # Asymmetric macro shape distortion
    d_x = (fbm(p * 0.8 + Vector((1.2, 3.4, 5.6)), octaves=3) - 0.5) * 0.40
    d_y = (fbm(p * 0.8 + Vector((7.8, 9.0, 2.1)), octaves=3) - 0.5) * 0.35
    p.x += d_x
    p.y += d_y
    
    # Flatten top into broad irregular mesa / table top
    if p.z > 0.05:
        top_factor = min(1.0, (p.z - 0.05) / 0.35)
        flat_z = 0.32 + (fbm(Vector((p.x * 0.9, p.y * 0.9, 1.5)), octaves=2) - 0.5) * 0.06
        p.z = p.z * (1.0 - top_factor * 0.75) + flat_z * (top_factor * 0.75)
        
    # Flared grounded base
    if p.z < 0.0:
        base_factor = min(1.0, abs(p.z) / 0.35)
        p.x *= (1.0 + base_factor * 0.18)
        p.y *= (1.0 + base_factor * 0.18)
        
    v.co = p

bm.normal_update()

# --- Pass 2: Sedimentary Strata, Erosion, Pitting & Granular Grit ---
for v in bm.verts:
    p = v.co.copy()
    norm = v.normal.copy()
    if norm.length < 1e-5:
        norm = Vector((0.0, 0.0, 1.0))
    else:
        norm.normalize()
    
    # 1. Horizontal sedimentary strata terraces (sandstone layering)
    z_warped = p.z * 7.0 + (fbm(p * 1.2, octaves=2) - 0.5) * 0.8
    strata_wave = math.sin(z_warped * math.pi)
    strata_disp = math.tanh(strata_wave * 2.0) * 0.035
    
    # 2. Weathered blocky erosion fractures
    erosion = (ridge_fbm(p * 2.2, octaves=3) - 0.4) * 0.04
    
    # 3. Fine pitting detail (wind/water pitting)
    pit_sample = fbm(p * 9.0, octaves=3)
    pitting = -pow(max(0.0, pit_sample - 0.5) * 2.0, 2) * 0.05
    
    # 4. Granular sandstone surface grit
    grit = (fbm(p * 20.0, octaves=2) - 0.5) * 0.012
    
    # Total displacement along vertex normal
    total_disp = strata_disp + erosion + pitting + grit
    v.co = p + norm * total_disp

bm.normal_update()

# --- Pass 3: Center & Fit Bounding Dimensions ---
min_x = min(v.co.x for v in bm.verts)
max_x = max(v.co.x for v in bm.verts)
min_y = min(v.co.y for v in bm.verts)
max_y = max(v.co.y for v in bm.verts)
min_z = min(v.co.z for v in bm.verts)
max_z = max(v.co.z for v in bm.verts)

# Position center of bounding box directly at (0, 0, 0)
center = Vector(((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5))
for v in bm.verts:
    v.co -= center

# Scale bounding box so max dimension fits within standard framing camera (~2.2 units wide)
max_dim = max(max_x - min_x, max_y - min_y, max_z - min_z)
if max_dim > 0:
    target_scale = 2.2 / max_dim
    for v in bm.verts:
        v.co *= target_scale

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

# Add Subdivision Surface Modifier for high detail smooth curves
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Set active and selected object
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

mesh.update()