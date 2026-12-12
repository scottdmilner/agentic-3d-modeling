import bpy
import mathutils
import math

# Clear default scene objects cleanly
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Helper function to create scaled primitive meshes
def add_component(shape_type, name, loc, scale, rot=(0, 0, 0)):
    if shape_type == 'SPHERE':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1.0, location=loc)
    elif shape_type == 'CYLINDER':
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1.0, depth=2.0, location=loc)
    elif shape_type == 'CUBE':
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc)
    
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj

# Safe property setter helper
def safe_set(target, attr, val):
    if hasattr(target, attr):
        try:
            setattr(target, attr, val)
        except Exception:
            pass

# List to hold all object components
parts = []

# Core Torso & Body (Stocky, broad, rounded herbivore shape)
parts.append(add_component('SPHERE', 'Body_Main', (0.0, 0.0, 1.25), (1.18, 1.65, 1.05)))
parts.append(add_component('SPHERE', 'Body_BackHump', (0.0, -0.25, 1.50), (1.22, 1.30, 0.98)))
parts.append(add_component('SPHERE', 'Body_Chest', (0.0, 0.75, 1.3), (1.12, 0.98, 0.98)))
parts.append(add_component('SPHERE', 'Body_Rump', (0.0, -1.25, 1.3), (1.12, 0.88, 0.92)))

# Neck & Head (Short neck, small rounded head)
parts.append(add_component('CYLINDER', 'Neck', (0.0, 1.35, 1.4), (0.62, 0.62, 0.52), (math.radians(35), 0, 0)))
parts.append(add_component('SPHERE', 'Head', (0.0, 1.85, 1.6), (0.48, 0.52, 0.45)))
parts.append(add_component('SPHERE', 'Muzzle', (0.0, 2.25, 1.45), (0.34, 0.42, 0.32)))
parts.append(add_component('SPHERE', 'Chin', (0.0, 2.15, 1.32), (0.28, 0.32, 0.22)))

# Bear-like small rounded ears
parts.append(add_component('SPHERE', 'Ear_L', (0.38, 1.8, 1.98), (0.13, 0.09, 0.19), (math.radians(-15), math.radians(20), math.radians(10))))
parts.append(add_component('SPHERE', 'Ear_R', (-0.38, 1.8, 1.98), (0.13, 0.09, 0.19), (math.radians(-15), math.radians(-20), math.radians(-10))))

# Short Stubby Tail
parts.append(add_component('SPHERE', 'Tail', (0.0, -1.95, 1.25), (0.22, 0.30, 0.22), (math.radians(-35), 0, 0)))

# Front Legs & Shoulders (Thick columnar limbs with broad paws)
for side, x in [('L', 0.82), ('R', -0.82)]:
    parts.append(add_component('SPHERE', f'FrontShoulder_{side}', (x, 0.85, 1.15), (0.44, 0.50, 0.58)))
    parts.append(add_component('CYLINDER', f'FrontLeg_{side}', (x, 0.9, 0.6), (0.35, 0.35, 0.45)))
    parts.append(add_component('SPHERE', f'FrontPaw_{side}', (x, 0.98, 0.2), (0.46, 0.54, 0.24)))
    for t, tx in enumerate([-0.18, 0.0, 0.18]):
        parts.append(add_component('SPHERE', f'FrontToe_{side}_{t}', (x + tx, 1.38, 0.14), (0.14, 0.16, 0.12)))

# Hind Legs & Thighs
for side, x in [('L', 0.87), ('R', -0.87)]:
    parts.append(add_component('SPHERE', f'HindThigh_{side}', (x, -0.8, 1.15), (0.50, 0.60, 0.62)))
    parts.append(add_component('CYLINDER', f'HindLeg_{side}', (x, -0.85, 0.6), (0.37, 0.37, 0.45)))
    parts.append(add_component('SPHERE', f'HindPaw_{side}', (x, -0.82, 0.2), (0.48, 0.56, 0.24)))
    for t, tx in enumerate([-0.18, 0.0, 0.18]):
        parts.append(add_component('SPHERE', f'HindToe_{side}_{t}', (x + tx, -0.42, 0.14), (0.14, 0.16, 0.12)))

# Join all parts into one mesh object
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()

creature = bpy.context.active_object
creature.name = "Shaggy_Quadruped"

# Voxel Remesh to fuse parts seamlessly into unified organic form
remesh_mod = creature.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.055

bpy.ops.object.select_all(action='DESELECT')
creature.select_set(True)
bpy.context.view_layer.objects.active = creature

try:
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)
except Exception:
    pass

# Smooth shading
bpy.ops.object.shade_smooth()

# High-frequency noise displacement modifier for woolly surface texture on mesh geometry
disp_mod = creature.modifiers.new(name="FurSurfaceNoise", type='DISPLACE')
tex = bpy.data.textures.new("FurNoiseTex", type='VORONOI')
tex.noise_scale = 0.06
disp_mod.texture = tex
disp_mod.strength = 0.035

# Subdivision surface modifier for smooth underlying geometry
subdiv_mod = creature.modifiers.new(name="Subdivision", type='SUBSURF')
subdiv_mod.levels = 1
subdiv_mod.render_levels = 1

# Material Creation with Procedural Flank Stripes Texture
mat = bpy.data.materials.new(name="BeigePink_BrownStripes_FurMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_principled = nodes.new(type='ShaderNodeBsdfPrincipled')
node_ramp = nodes.new(type='ShaderNodeValToRGB')
node_wave = nodes.new(type='ShaderNodeTexWave')
node_mapping = nodes.new(type='ShaderNodeMapping')
node_coord = nodes.new(type='ShaderNodeTexCoord')

# Wave Texture setup for dark brownish-gray flank stripes
node_wave.wave_type = 'RINGS'
node_wave.rings_direction = 'Y'
node_wave.inputs['Scale'].default_value = 1.6
node_wave.inputs['Distortion'].default_value = 3.8
node_wave.inputs['Detail'].default_value = 2.0
node_wave.inputs['Detail Scale'].default_value = 1.0

# Color Ramp for sandy beige-pink fur base and dark brownish-gray stripes
ramp = node_ramp.color_ramp
ramp.elements[0].position = 0.35
ramp.elements[0].color = (0.86, 0.74, 0.68, 1.0)  # Light sandy beige-pink
ramp.elements[1].position = 0.65
ramp.elements[1].color = (0.28, 0.22, 0.20, 1.0)  # Dark brownish-gray

# Fur material roughness
node_principled.inputs['Roughness'].default_value = 0.85

# Safe socket connector function
def safe_connect(from_node, from_name, to_node, to_name):
    out_sock = from_node.outputs.get(from_name, None)
    if out_sock is None:
        for s in from_node.outputs:
            if from_name.lower() in s.name.lower() or from_name.lower() in s.identifier.lower():
                out_sock = s
                break
    if out_sock is None:
        out_sock = from_node.outputs[0]

    in_sock = to_node.inputs.get(to_name, None)
    if in_sock is None:
        for s in to_node.inputs:
            if to_name.lower() in s.name.lower() or to_name.lower() in s.identifier.lower():
                in_sock = s
                break
    if in_sock is None:
        in_sock = to_node.inputs[0]

    links.new(out_sock, in_sock)

safe_connect(node_coord, 'Generated', node_mapping, 'Vector')
safe_connect(node_mapping, 'Vector', node_wave, 'Vector')
safe_connect(node_wave, 'Fac', node_ramp, 'Fac')
safe_connect(node_ramp, 'Color', node_principled, 'Base Color')
safe_connect(node_principled, 'BSDF', node_out, 'Surface')

# Assign material to creature
creature.data.materials.append(mat)

# Dense Fluffy Particle Hair System
psys_mod = creature.modifiers.new(name="FluffyFur", type='PARTICLE_SYSTEM')
psys = creature.particle_systems[0]
pset = psys.settings

pset.type = 'HAIR'
pset.count = 8000
pset.hair_length = 0.20

# Safely set attributes across Blender version variations
safe_set(pset, 'display_step', 4)
safe_set(pset, 'child_type', 'INTERPOLATED')
safe_set(pset, 'child_nbr', 10)
safe_set(pset, 'rendered_child_nbr', 25)
safe_set(pset, 'rendered_children', 25)
safe_set(pset, 'clump_factor', 0.3)
safe_set(pset, 'clump_shape', 0.4)
safe_set(pset, 'rough_uniform', 0.04)
safe_set(pset, 'rough_endpoint', 0.12)
safe_set(pset, 'rough_random', 0.03)
safe_set(pset, 'material', 1)

# Ensure creature is positioned at origin and properly active
creature.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
creature.select_set(True)
bpy.context.view_layer.objects.active = creature
