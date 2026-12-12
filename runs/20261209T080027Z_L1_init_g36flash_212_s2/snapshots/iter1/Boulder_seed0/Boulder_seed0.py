import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects and meshes safely without resetting scene context
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

def noise3d(x, y, z):
    """Deterministic 3D trigonometric noise function for continuous spatial displacement."""
    val = (math.sin(x * 1.2 + y * 0.7) * math.cos(y * 1.5 - z * 0.9) +
           math.sin(z * 1.7 + x * 0.4) * math.cos(x * 1.1 + y * 1.3) +
           math.sin(x * 0.8 - z * 1.4) * math.cos(z * 1.2 + y * 0.6))
    return val / 3.0

def fbm3d(x, y, z, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion for multi-scale procedural detail."""
    total = 0.0
    amp = 1.0
    freq = 1.0
    max_amp = 0.0
    for i in range(octaves):
        px = x * freq + i * 17.13
        py = y * freq + i * 29.71
        pz = z * freq + i * 43.57
        total += noise3d(px, py, pz) * amp
        max_amp += amp
        amp *= gain
        freq *= lacunarity
    return total / max_amp

# Initialize bmesh for geometry creation
bm = bmesh.new()

# Create high-resolution base icosphere (subdivision 6 yields ~40,960 vertices for detailed displacement)
bmesh.ops.create_icosphere(bm, subdivisions=6)

# Pass 1: Global macro shape deformation (broad, flat-topped, low-profile silhouette)
for v in bm.verts:
    p = v.co.copy()
    x, y, z = p.x, p.y, p.z
    
    # Low-profile boulder proportions (wide X/Y, compressed height Z)
    x *= 2.6
    y *= 1.9
    z *= 0.80
    
    # Asymmetric mass distribution and overall warp
    macro_warp_x = fbm3d(x * 0.4, y * 0.4, z * 0.4, octaves=3) * 0.35
    macro_warp_y = fbm3d(y * 0.4 + 10.0, z * 0.4, x * 0.4, octaves=3) * 0.30
    x += macro_warp_x
    y += macro_warp_y
    
    # Grounded base flare at the bottom
    if z < 0.0:
        flare = 1.0 + (abs(z) ** 1.3) * 0.35
        x *= flare
        y *= flare
    
    # Broad flat-topped table profile
    if z > 0.10:
        h_factor = min(1.0, (z - 0.10) / 0.60)
        # Natural slight undulating top surface height
        target_z = 0.52 + fbm3d(x * 0.5, y * 0.5, 0.0, octaves=2) * 0.09
        z = z * (1.0 - h_factor * 0.75) + target_z * (h_factor * 0.75)
        # Broaden top rim slightly
        rim_expand = 1.0 + h_factor * 0.12
        x *= rim_expand
        y *= rim_expand

    v.co = Vector((x, y, z))

bm.normal_update()

# Pass 2: Secondary erosion features, sedimentary strata terraces, pitting, and grain
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Weathered sedimentary strata (horizontal terraced banding)
    z_warped = p.z * 3.8 + fbm3d(p.x * 0.7, p.y * 0.7, p.z * 0.7, octaves=3) * 0.45
    strata_wave = math.sin(z_warped * math.pi)
    strata_disp = math.tanh(strata_wave * 2.2) * 0.065
    
    # 2. Pitting and honeycomb weathering cavities
    pit_n = fbm3d(p.x * 10.0, p.y * 10.0, p.z * 10.0, octaves=3)
    pit_disp = 0.0
    if pit_n > 0.12:
        pit_disp = -((pit_n - 0.12) ** 1.8) * 0.28
        
    # 3. Fine sandstone granular surface texture
    grain_disp = fbm3d(p.x * 32.0, p.y * 32.0, p.z * 32.0, octaves=2) * 0.016
    
    # 4. Fractures and sharp erosion ridges
    ridge_n = abs(fbm3d(p.x * 1.6, p.y * 1.6, p.z * 1.6, octaves=3))
    ridge_disp = (0.45 - ridge_n) * 0.045
    
    # Apply cumulative normal displacement
    total_disp = strata_disp + pit_disp + grain_disp + ridge_disp
    v.co = p + n * total_disp

# Set smooth face shading across all faces
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# Convert bmesh to Blender mesh and attach to active scene collection
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Ensure reliable linkage to the scene collection
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Make object active and selected
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

mesh.update()
