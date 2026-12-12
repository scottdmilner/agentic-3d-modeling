import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear all existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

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

# Create high resolution base icosphere for fine detail pitting
bmesh.ops.create_icosphere(bm, subdivisions=6)
bm.normal_update()

# Base shape transformation (broad, flat-topped, low profile)
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to low-profile boulder dimensions
    p.x *= 2.5
    p.y *= 1.8
    p.z *= 0.65
    
    # Asymmetric mass distortion
    p.x += math.sin(p.y * 1.1) * 0.30
    p.y += math.cos(p.x * 0.9) * 0.25
    
    # Flatten top surface to form broad table-top profile
    if p.z > 0.05:
        height_factor = min(1.0, (p.z - 0.05) / 0.40)
        target_z = 0.35 + (fbm(Vector((p.x * 0.5, p.y * 0.5, 0.0)), octaves=2) - 0.5) * 0.08
        p.z = p.z * (1.0 - height_factor * 0.75) + target_z * (height_factor * 0.75)
        
    v.co = p

bm.normal_update()

# Surface noise, sedimentary strata, pitting, and erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro structural undulations
    macro = (fbm(p * 0.4, octaves=3) - 0.5) * 0.35
    
    # 2. Weathered horizontal sedimentary strata
    z_warped = p.z * 5.0 + (fbm(p * 0.8, octaves=3) - 0.5) * 0.4
    strata = math.tanh(math.sin(z_warped * math.pi) * 2.5) * 0.06
    shelf_lip = max(0.0, math.sin(z_warped * math.pi + 0.3)) ** 3 * 0.04
    
    # 3. Granular erosion pitting detail
    pit_sample = noise(p * 8.5)
    pitting = -((max(0.0, pit_sample - 0.40) * 2.4) ** 2) * 0.12
    
    # 4. Sandstone surface grain
    grain = (fbm(p * 22.0, octaves=2) - 0.5) * 0.025
    
    # 5. Weathered ridges
    ridges = ridge_noise(p * 1.5, octaves=3) * 0.05
    
    disp = macro + strata + shelf_lip + pitting + grain + ridges
    v.co = p + n * disp

for f in bm.faces:
    f.smooth = True

bm.normal_update()

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.collection.objects.link(boulder_obj)

# ---------------------------------------------------------
# 3. MATERIAL & LIGHTING SETUP
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="SandstoneMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Warm reddish-brown earth tone
    principled.inputs['Base Color'].default_value = (0.42, 0.18, 0.09, 1.0)
    principled.inputs['Roughness'].default_value = 0.92

boulder_obj.data.materials.append(mat)

# World background light
if bpy.context.scene.world is None:
    bpy.context.scene.world = bpy.data.worlds.new("World")
bpy.context.scene.world.use_nodes = True
bg_node = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg_node:
    bg_node.inputs['Color'].default_value = (0.7, 0.75, 0.8, 1.0)
    bg_node.inputs['Strength'].default_value = 1.0

# Key sun light
light_data = bpy.data.lights.new(name="SunLight", type='SUN')
light_data.energy = 3.0
light_obj = bpy.data.objects.new(name="SunLight", object_data=light_data)
light_obj.location = (6.0, -5.0, 8.0)
light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.collection.objects.link(light_obj)

mesh.update()