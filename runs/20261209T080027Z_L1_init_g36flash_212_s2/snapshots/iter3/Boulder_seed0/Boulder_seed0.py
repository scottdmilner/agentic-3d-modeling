import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects, meshes, and textures safely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for tex in list(bpy.data.textures):
    bpy.data.textures.remove(tex)

def organic_noise(p):
    """Deterministic 3D organic noise using layered spatial trig functions."""
    x, y, z = p.x, p.y, p.z
    
    # Low frequency macro displacement
    f1 = math.sin(x * 1.2 + y * 0.8 + 0.5) * math.cos(z * 1.5 + x * 0.6) * math.sin(y * 1.1 - z * 0.9)
    
    # Medium frequency rock facets
    f2 = math.sin(x * 2.7 - z * 2.1 + 1.2) * math.cos(y * 2.5 + x * 1.8) * math.sin(z * 2.9 + y * 1.4) * 0.5
    
    # High frequency micro detail
    f3 = math.sin(x * 5.3 + y * 6.1 + z * 4.7) * math.cos(x * 4.9 - z * 5.8) * 0.25
    
    # Fine pitting / granular detail
    f4 = math.sin(x * 12.1 - y * 11.3) * math.cos(y * 13.7 + z * 10.5) * math.sin(z * 14.2 + x * 9.8) * 0.12
    
    return f1 + f2 + f3 + f4

# Initialize bmesh for base shape sculpting
bm = bmesh.new()

# Create base icosphere (subdivision 4 yields 2,562 vertices for smooth base deformation)
bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)

# Pass 1: Global macro shape deformation (broad, flat-topped, low-profile boulder ~2.6m x 2.2m x 1.1m)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to realistic boulder dimensions
    x = p.x * 1.3
    y = p.y * 1.1
    z = p.z * 0.55
    
    # Low-frequency organic shape warping
    n_macro = organic_noise(Vector((x, y, z)))
    warp_factor = 1.0 + n_macro * 0.22
    x *= warp_factor
    y *= warp_factor
    z *= (1.0 + n_macro * 0.15)
    
    # Broad flat-topped tableland profile for sandstone mesa shape
    if z > 0.05:
        h = min(1.0, (z - 0.05) / 0.45)
        top_flat_z = 0.52 + math.sin(x * 1.8 + y * 1.5) * 0.04
        z = z * (1.0 - h * 0.68) + top_flat_z * (h * 0.68)
        rim = 1.0 + h * 0.12
        x *= rim
        y *= rim
        
    # Grounded flare near the bottom
    if z < 0.0:
        flare = 1.0 + (abs(z) ** 1.2) * 0.28
        x *= flare
        y *= flare
        
    v.co = Vector((x, y, z))

bm.normal_update()

# Pass 2: Terraced sedimentary strata, pitting cavities, and erosion detail
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Horizontal strata lines (terraced ridges along height)
    z_warped = p.z * 4.5 + organic_noise(p * 0.8) * 0.6
    strata_wave = math.sin(z_warped * math.pi)
    strata_disp = math.tanh(strata_wave * 2.5) * 0.045
    
    # Erosion cavities / pits
    pit_val = organic_noise(p * 2.2)
    pit_disp = 0.0
    if pit_val > 0.3:
        pit_disp = -((pit_val - 0.3) ** 1.5) * 0.14
        
    # Micro granular texture
    grain_disp = organic_noise(p * 5.0) * 0.02
    
    total_disp = strata_disp + pit_disp + grain_disp
    v.co = p + n * total_disp

# Offset mesh vertically so bottom sits on Z = 0 ground level
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z

# Set smooth face shading
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# Convert bmesh to Blender mesh object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link object to scene collection
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Make object active and selected
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

# Add Subdivision modifier for smooth detailed surface geometry
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Add Displace modifier for fine granular sandstone surface texture
texture = bpy.data.textures.new(name="SandstoneGrain", type='CLOUDS')
texture.noise_scale = 0.08
texture.intensity = 0.45

displace = boulder_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
displace.texture = texture
displace.strength = 0.025
displace.mid_level = 0.5

mesh.update()
