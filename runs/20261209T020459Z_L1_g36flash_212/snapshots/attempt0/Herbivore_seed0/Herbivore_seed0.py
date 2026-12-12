import bpy
import mathutils
import math

# Clear default scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Helper function to create scaled primitive meshes
def add_component(shape_type, name, loc, scale, rot=(0, 0, 0)):
    if shape_type == 'SPHERE':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=loc)
    elif shape_type == 'CYLINDER':
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1.0, depth=2.0, location=loc)
    elif shape_type == 'CUBE':
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc)
    
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj

# List to hold all object components
parts = []

# Torso & Core Body (Broad, stocky, rounded)
parts.append(add_component('SPHERE', 'Body_Main', (0.0, 0.0, 1.25), (1.15, 1.6, 1.0)))
parts.append(add_component('SPHERE', 'Body_BackHump', (0.0, -0.4, 1.45), (1.2, 1.2, 0.95)))
parts.append(add_component('SPHERE', 'Body_Chest', (0.0, 0.7, 1.3), (1.1, 0.9, 0.95)))
parts.append(add_component('SPHERE', 'Body_Rump', (0.0, -1.2, 1.3), (1.1, 0.85, 0.9)))

# Neck & Head (Short neck, small head)
parts.append(add_component('CYLINDER', 'Neck', (0.0, 1.35, 1.4), (0.6, 0.6, 0.5), (math.radians(35), 0, 0)))
parts.append(add_component('SPHERE', 'Head', (0.0, 1.85, 1.6), (0.48, 0.52, 0.45)))
parts.append(add_component('SPHERE', 'Muzzle', (0.0, 2.25, 1.45), (0.32, 0.4, 0.3)))
parts.append(add_component('SPHERE', 'Chin', (0.0, 2.15, 1.32), (0.28, 0.32, 0.22)))

# Ears (Small rounded bear-like ears)
parts.append(add_component('SPHERE', 'Ear_L', (0.38, 1.8, 1.98), (0.12, 0.08, 0.18), (math.radians(-15), math.radians(20), math.radians(10))))
parts.append(add_component('SPHERE', 'Ear_R', (-0.38, 1.8, 1.98), (0.12, 0.08, 0.18), (math.radians(-15), math.radians(-20), math.radians(-10))))

# Short Stubby Tail
parts.append(add_component('SPHERE', 'Tail', (0.0, -1.95, 1.25), (0.2, 0.28, 0.2), (math.radians(-35), 0, 0)))

# Front Legs & Shoulders (Thick columnar limbs)
for side, x in [('L', 0.8), ('R', -0.8)]:
    parts.append(add_component('SPHERE', f'FrontShoulder_{side}', (x, 0.85, 1.15), (0.42, 0.48, 0.55)))
    parts.append(add_component('CYLINDER', f'FrontLeg_{side}', (x, 0.9, 0.6), (0.34, 0.34, 0.45)))
    # Large rounded paw
    parts.append(add_component('SPHERE', f'FrontPaw_{side}', (x, 0.98, 0.2), (0.44, 0.52, 0.22)))
    # Toes
    for t, tx in enumerate([-0.18, 0.0, 0.18]):
        parts.append(add_component('SPHERE', f'FrontToe_{side}_{t}', (x + tx, 1.38, 0.14), (0.14, 0.16, 0.12)))

# Hind Legs & Thighs
for side, x in [('L', 0.85), ('R', -0.85)]:
    parts.append(add_component('SPHERE', f'HindThigh_{side}', (x, -0.8, 1.15), (0.48, 0.58, 0.6)))
    parts.append(add_component('CYLINDER', f'HindLeg_{side}', (x, -0.85, 0.6), (0.36, 0.36, 0.45)))
    # Large rounded paw
    parts.append(add_component('SPHERE', f'HindPaw_{side}', (x, -0.82, 0.2), (0.46, 0.54, 0.22)))
    # Toes
    for t, tx in enumerate([-0.18, 0.0, 0.18]):
        parts.append(add_component('SPHERE', f'HindToe_{side}_{t}', (x + tx, -0.42, 0.14), (0.14, 0.16, 0.12)))

# Select all parts and join into one single mesh
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()

creature = bpy.context.active_object
creature.name = "Shaggy_Quadruped"

# Voxel Remesh to fuse all shapes seamlessly into an organic sculpt
remesh_mod = creature.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.04
bpy.ops.object.modifier_apply(modifier="VoxelRemesh")

# Smooth Subdivision Modifier
subdiv_mod = creature.modifiers.new(name="Subdivision", type='SUBSURF')
subdiv_mod.levels = 2
subdiv_mod.render_levels = 2

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Create Material with Procedural Stripes Texture
mat = bpy.data.materials.new(name="BeigePink_BrownStripes_FurMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Material Nodes
node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_principled = nodes.new(type='ShaderNodeBsdfPrincipled')
node_mix_rgb = nodes.new(type='ShaderNodeMix')
node_mix_rgb.data_type = 'RGBA'

node_wave = nodes.new(type='ShaderNodeTexWave')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_mapping = nodes.new(type='ShaderNodeMapping')
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')

# Wave Texture setup for dark brownish-gray flank stripes
node_wave.wave_type = 'RINGS'
node_wave.rings_direction = 'Y'
node_wave.inputs['Scale'].default_value = 1.8
node_wave.inputs['Distortion'].default_value = 4.0
node_wave.inputs['Detail'].default_value = 2.0
node_wave.inputs['Detail Scale'].default_value = 1.0

# Noise Texture for woolly blending
node_noise.inputs['Scale'].default_value = 4.0
node_noise.inputs['Detail'].default_value = 3.0

# Colors: Light sandy beige-pink & Dark brownish-gray
sandy_beige_pink = (0.86, 0.74, 0.68, 1.0)
dark_brown_gray = (0.28, 0.22, 0.20, 1.0)

node_mix_rgb.inputs[6].default_value = sandy_beige_pink
node_mix_rgb.inputs[7].default_value = dark_brown_gray

# Connect procedural texture nodes
links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
links.new(node_mapping.outputs['Vector'], node_wave.inputs['Vector'])
links.new(node_wave.outputs['Color'], node_mix_rgb.inputs['Factor'])
links.new(node_mix_rgb.outputs['Color'], node_principled.inputs['Base Color'])

# Set fur roughness
node_principled.inputs['Roughness'].default_value = 0.85

# Assign material to body mesh
creature.data.materials.append(mat)

# Add Fluffy Hair Particle System
psys_mod = creature.modifiers.new(name="FluffyFur", type='PARTICLE_SYSTEM')
psys = creature.particle_systems[0]
pset = psys.settings

pset.type = 'HAIR'
pset.count = 14000
pset.hair_length = 0.24
pset.display_step = 4

# Interpolated children for high-density fluffy shaggy look
pset.child_type = 'INTERPOLATED'
pset.rendered_children = 35
pset.child_nbr = 10

# Clumping & Roughness for woolly / shaggy texture
pset.clump_factor = 0.25
pset.clump_shape = 0.4
pset.rough_uniform = 0.05
pset.rough_endpoint = 0.12
pset.rough_random = 0.04

# Use creature base material for hair strands
pset.material = 1

# Ensure creature is centered at origin
creature.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
creature.select_set(True)
bpy.context.view_layer.objects.active = creature
