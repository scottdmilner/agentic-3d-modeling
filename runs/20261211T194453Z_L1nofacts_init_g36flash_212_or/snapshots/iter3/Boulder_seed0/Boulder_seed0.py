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

def facet_noise(p, scale=1.1):
    """Generates angular planar rock facets via domain-warped noise."""
    p_s = p * scale
    wx = fbm(p_s + Vector((1.7, 9.2, 0.4)), octaves=2) * 0.6
    wy = fbm(p_s + Vector((8.3, 2.8, 1.5)), octaves=2) * 0.6
    wz = fbm(p_s + Vector((4.1, 5.6, 7.2)), octaves=2) * 0.6
    p_w = p_s + Vector((wx, wy, wz))
    
    n_val = noise(p_w)
    steps = 5.0
    stepped = math.floor(n_val * steps) / steps
    return (n_val - stepped) * 0.3 + stepped

# ---------------------------------------------------------
# GEOMETRY GENERATION
# ---------------------------------------------------------
bm = bmesh.new()

# Create high-resolution base icosphere
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# Pass 1: Proportions & Volumetric Silhouette (Wide, grounded, low-profile boulder)
for v in bm.verts:
    p = v.co.copy()
    
    # Low-profile wide proportion
    p.x *= 2.3
    p.y *= 1.7
    p.z *= 0.75  # Reduced height for wide low-profile silhouette

    # Asymmetrical organic perimeter variation
    angle = math.atan2(p.y, p.x)
    rad_mod = 1.0 + 0.14 * math.sin(angle * 3.0 + 0.4) + 0.08 * math.cos(angle * 2.0 - 0.7)
    p.x *= rad_mod
    p.y *= rad_mod

    # Base flaring for solid ground contact (eliminates undercut tapering)
    if p.z < 0.1:
        flare_factor = 1.0 + 0.22 * math.pow(max(0.0, (0.1 - p.z) / 0.85), 1.2)
        p.x *= flare_factor
        p.y *= flare_factor
        p.z *= 0.7  # Flatten base region to sit naturally on ground plane

    # Broad top plateau shaping
    if p.z > 0.1:
        top_t = min(1.0, (p.z - 0.1) / 0.65)
        # Soft compression toward flat top plateau ceiling
        p.z = 0.1 + 0.40 * (1.0 - math.pow(1.0 - top_t, 1.8))

    v.co = p

bm.normal_update()

# Pass 2: Surface Features (Gentle plateau top, structured sedimentary sides)
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Compute height mask (0 = sides/base, 1 = top plateau)
    top_mask = max(0.0, min(1.0, (p.z - 0.22) / 0.22))
    side_mask = 1.0 - top_mask

    # --- SIDE DISPLACEMENTS ---
    macro_side = (fbm(p * 0.4, octaves=3) - 0.5) * 0.18
    facet_side = (facet_noise(p, scale=0.9) - 0.4) * 0.12
    
    # Horizontal sedimentary rock strata lines
    z_warped = p.z * 4.5 + (fbm(p * 0.6, octaves=2) - 0.5) * 0.4
    strata = math.tanh(math.sin(z_warped * math.pi) * 2.0) * 0.05
    
    # Erosion crevices and sharp cracks
    crack_val = ridge_noise(p * 1.5, octaves=3)
    crack_depth = -max(0.0, crack_val - 0.55) * 0.18
    
    disp_side = macro_side + facet_side + strata + crack_depth

    # --- TOP PLATEAU DISPLACEMENTS (Flat, broad, gentle undulation, micro-pitting) ---
    macro_top = (fbm(Vector((p.x * 0.5, p.y * 0.5, 1.0)), octaves=3) - 0.5) * 0.04
    shallow_pits = -math.pow(max(0.0, noise(p * 6.0) - 0.45), 2.0) * 0.05
    
    disp_top = macro_top + shallow_pits

    # Blend top and side displacements smoothly
    combined_disp = disp_side * side_mask + disp_top * top_mask

    # High-frequency sandstone grain applied uniformly
    grain = (fbm(p * 16.0, octaves=2) - 0.5) * 0.018
    total_disp = combined_disp + grain

    # Orient normal straight up on top to prevent deep inward folds or crumpling
    if top_mask > 0.0:
        n.z = n.z * (1.0 - top_mask) + 1.0 * top_mask
        n.normalize()

    v.co = p + n * total_disp

# Set smooth shading
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# Align base firmly on Z = 0
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z

bm.normal_update()

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link object to current collection
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Set active object
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

mesh.update()