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

# Create base icosphere with high resolution for fine pitting and facets
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# Pass 1: Macro shape — Substantial solid rock mass with broad flat top plateau
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to broad, tall, blocky proportions (width ~3.2m, depth ~2.4m, height ~1.6m)
    p.x *= 1.60
    p.y *= 1.20
    p.z *= 0.80
    
    # Asymmetric angular silhouette (blocky rock contours instead of smooth oval)
    angle = math.atan2(p.y, p.x)
    macro_shape = 1.0 + 0.12 * math.sin(angle * 3.0 + 0.4) + 0.08 * math.cos(angle * 5.0 - 0.8)
    p.x *= macro_shape
    p.y *= macro_shape
    
    # Base flare out for a grounded posture (eliminates inward bottom taper)
    if p.z < 0.0:
        flare = 1.0 + abs(p.z) * 0.35
        p.x *= flare
        p.y *= flare
        # Flatten the base bottom slightly so it sits firmly on ground
        p.z *= 0.85

    # Broad, slightly irregular flat top plateau (gentle blending to preserve vertical sides)
    if p.z > 0.25:
        top_factor = min(1.0, (p.z - 0.25) / 0.45)
        top_factor = top_factor * top_factor * (3.0 - 2.0 * top_factor)  # Smoothstep
        plateau_z = 0.65 + (fbm(Vector((p.x * 0.6, p.y * 0.6, 0.5)), octaves=3) - 0.5) * 0.14
        p.z = p.z * (1.0 - top_factor * 0.6) + plateau_z * (top_factor * 0.6)

    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

# Pass 2: Vertical rugged facets, slanted strata, pitting, granular detail
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Identify vertical/steep side walls versus top horizontal surfaces
    side_mask = 1.0 - max(0.0, n.z) ** 2
    
    # 1. Rugged angular cliff facets on side walls (prevents smooth continuous rings)
    facet_3d = fbm(p * 0.75 + Vector((4.0, 1.0, 2.0)), octaves=3)
    facet_disp = (facet_3d - 0.48) * 0.32 * (0.3 + 0.7 * side_mask)
    
    # 2. Slanted, broken sedimentary strata (tilted vector prevents horizontal wrapping rings)
    tilted_z = p.z * 3.5 + p.x * 0.4 + p.y * 0.25
    strata = math.sin(tilted_z * math.pi) * 0.025 * side_mask
    
    # 3. Honeycombed erosion pitting & weathering pockets
    pit_sample = noise(p * 6.5 + Vector((1.7, 3.1, 4.8)))
    pitting = -((max(0.0, pit_sample - 0.44) * 2.2) ** 2) * 0.12
    
    # 4. Granular sandstone surface grain texture
    grain = (fbm(p * 15.0, octaves=2) - 0.5) * 0.02
    
    # 5. Weathered vertical ridges and fractures
    ridges = ridge_noise(p * 1.1, octaves=3) * 0.07 * side_mask
    
    # Combine displacements along surface normal
    disp = facet_disp + strata + pitting + grain + ridges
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

# Center mesh around origin (0, 0, 0)
center = sum((v.co for v in mesh.vertices), Vector()) / len(mesh.vertices)
for v in mesh.vertices:
    v.co -= center

mesh.update()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.scene.collection.objects.link(boulder_obj)

# Set active object and selection
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)
