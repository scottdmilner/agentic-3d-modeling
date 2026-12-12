import bpy
import bmesh
import math
from mathutils import Vector, noise

# Clear existing objects, meshes, and textures safely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for tex in list(bpy.data.textures):
    bpy.data.textures.remove(tex)

def get_noise(v_vec, scale=1.0):
    """Fast spatial noise wrapper using mathutils.noise."""
    return noise.noise(v_vec * scale)

def fbm(v_vec, octaves=3, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion for multi-scale displacement."""
    total = 0.0
    amp = 1.0
    freq = 1.0
    max_amp = 0.0
    for i in range(octaves):
        offset = Vector((i * 17.1, i * 29.3, i * 43.7))
        total += get_noise(v_vec + offset, freq) * amp
        max_amp += amp
        freq *= lacunarity
        amp *= gain
    return total / max_amp if max_amp > 0 else 0.0

# Initialize bmesh for fast base shape sculpting
bm = bmesh.new()

# Create base icosphere (subdivision 4 yields 2,562 vertices for fast, smooth base deformation)
bmesh.ops.create_icosphere(bm, subdivisions=4)

# Pass 1: Global macro shape deformation (broad, flat-topped, low-profile silhouette)
for v in bm.verts:
    p = v.co.copy()
    
    # Low-profile boulder proportions (wide X/Y, compressed height Z)
    x = p.x * 2.6
    y = p.y * 1.9
    z = p.z * 0.75
    
    # Asymmetric macro mass warp
    w_vec = Vector((x * 0.4, y * 0.4, z * 0.4))
    macro_warp_x = fbm(w_vec, octaves=3) * 0.4
    macro_warp_y = fbm(w_vec + Vector((10.0, 0.0, 0.0)), octaves=3) * 0.35
    x += macro_warp_x
    y += macro_warp_y
    
    # Grounded base flare at the bottom
    if z < 0.0:
        flare = 1.0 + (abs(z) ** 1.3) * 0.35
        x *= flare
        y *= flare
    
    # Broad flat-topped tableland profile
    if z > 0.05:
        h_factor = min(1.0, (z - 0.05) / 0.55)
        top_noise = fbm(Vector((x * 0.5, y * 0.5, 0.0)), octaves=2) * 0.1
        target_z = 0.48 + top_noise
        z = z * (1.0 - h_factor * 0.78) + target_z * (h_factor * 0.78)
        
        rim_expand = 1.0 + h_factor * 0.14
        x *= rim_expand
        y *= rim_expand

    v.co = Vector((x, y, z))

bm.normal_update()

# Pass 2: Terraced sedimentary strata, pitting cavities, and erosion ridges
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Horizontal sedimentary strata terracing
    z_warped = p.z * 3.5 + fbm(p, octaves=3) * 0.4
    strata_wave = math.sin(z_warped * math.pi)
    strata_disp = math.tanh(strata_wave * 2.2) * 0.06
    
    # Pitting / honeycomb cavities
    pit_n = fbm(p * 2.0, octaves=3)
    pit_disp = 0.0
    if pit_n > 0.5:
        pit_disp = -((pit_n - 0.5) ** 1.8) * 0.3
        
    # Erosion ridges
    ridge_n = abs(fbm(p * 1.2, octaves=3) - 0.5)
    ridge_disp = (0.25 - ridge_n) * 0.07
    
    # Apply cumulative normal displacement
    total_disp = strata_disp + pit_disp + ridge_disp
    v.co = p + n * total_disp

# Set smooth face shading
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# Convert bmesh to Blender mesh object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link object to current scene collection
scene = bpy.context.scene
scene.collection.objects.link(boulder_obj)

# Make object active and selected
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

# Add Subdivision modifier for high-resolution geometric detail (~40k faces)
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 3

# Add Displace modifier with procedural Voronoi texture for fine pitting and granular sandstone texture
texture = bpy.data.textures.new(name="SandstoneGrain", type='VORONOI')
texture.noise_scale = 0.06
texture.intensity = 0.35

displace = boulder_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
displace.texture = texture
displace.strength = 0.02
displace.mid_level = 0.5

mesh.update()