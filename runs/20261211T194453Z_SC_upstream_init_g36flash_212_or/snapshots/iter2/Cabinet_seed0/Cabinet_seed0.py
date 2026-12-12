import bpy

# Clear existing objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Cabinet overall dimensions (tall, narrow silhouette)
total_w = 0.48
total_d = 0.42
total_h = 1.92
plinth_h = 0.08
plinth_inset = 0.03

# 1. Main Cabinet Body (Smooth closed box)
body_h = total_h - plinth_h
body_center_z = plinth_h + body_h / 2.0

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, body_center_z))
body = bpy.context.active_object
body.name = "Cabinet_Body"
body.scale = (total_w, total_d, body_h)
bpy.ops.object.transform_apply(scale=True)

# 2. Recessed Plinth Base
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, plinth_h / 2.0))
plinth = bpy.context.active_object
plinth.name = "Cabinet_Plinth"
plinth.scale = (total_w - 2 * plinth_inset, total_d - 2 * plinth_inset, plinth_h)
bpy.ops.object.transform_apply(scale=True)

# Join body and base into single object
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
plinth.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()

cabinet = bpy.context.active_object
cabinet.name = "Tall_Storage_Cabinet"

# Bevel for crisp highlights along edges
bevel = cabinet.modifiers.new(name="Bevel", type='BEVEL')
bevel.width = 0.003
bevel.segments = 3

# Weighted normal modifier for clean flat shading
wn = cabinet.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn.keep_sharp = True

bpy.ops.object.shade_smooth()

# Create Dark Espresso / Walnut Wood Grain Material
mat = bpy.data.materials.new(name="Espresso_Walnut_Wood")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_coord = nodes.new(type='ShaderNodeTexCoord')
node_mapping = nodes.new(type='ShaderNodeMapping')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_ramp = nodes.new(type='ShaderNodeValToRGB')

# Scale coordinates to stretch grain vertically along Z
node_mapping.inputs['Scale'].default_value[0] = 6.0
node_mapping.inputs['Scale'].default_value[1] = 6.0
node_mapping.inputs['Scale'].default_value[2] = 0.25

# Noise texture for grain detail
node_noise.inputs['Scale'].default_value = 6.0
node_noise.inputs['Detail'].default_value = 5.0
node_noise.inputs['Roughness'].default_value = 0.65

# Color ramp: dark espresso to deep rich walnut tones
ramp_elems = node_ramp.color_ramp.elements
ramp_elems[0].position = 0.15
ramp_elems[0].color = (0.010, 0.005, 0.002, 1.0)  # Dark espresso
ramp_elems[1].position = 0.85
ramp_elems[1].color = (0.035, 0.018, 0.008, 1.0)  # Deep rich walnut

# Connect nodes
links.new(node_coord.outputs['Object'], node_mapping.inputs['Vector'])
links.new(node_mapping.outputs['Vector'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Fac'], node_ramp.inputs['Fac'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

# Material surface finish
node_bsdf.inputs['Roughness'].default_value = 0.35

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# Assign material to cabinet
if cabinet.data.materials:
    cabinet.data.materials[0] = mat
else:
    cabinet.data.materials.append(mat)