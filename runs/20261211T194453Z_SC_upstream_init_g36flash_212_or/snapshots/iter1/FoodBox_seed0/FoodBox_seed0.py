import bpy
import bmesh
import math

# Clear existing scene objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 1. Geometry Construction: Food Packaging Box
# ---------------------------------------------------------
w, d, h = 0.16, 0.11, 0.22  # Boxy food packaging proportions

mesh = bpy.data.meshes.new("FoodBoxMesh")
obj = bpy.data.objects.new("FoodBox", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= w / 2.0
    v.co.y *= d / 2.0
    v.co.z *= h / 2.0

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# UV Unwrapping
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=66.0, island_margin=0.02)
bpy.ops.object.mode_set(mode='OBJECT')

# Bevel Modifier for realistic paperboard edges
bevel = obj.modifiers.new(name="PaperBevel", type='BEVEL')
bevel.width = 0.002
bevel.segments = 3
bevel.limit_method = 'ANGLE'
bevel.angle_limit = math.radians(40)

# ---------------------------------------------------------
# 2. Material & Procedural Printed Pattern Creation
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="VibrantPrintedPackaging")
mat.use_nodes = True
tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

out_node = nodes.new('ShaderNodeOutputMaterial')
bsdf = nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 0.32
links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

tex_coord = nodes.new('ShaderNodeTexCoord')

# Scaled mapping for object coordinates on ~0.2m box
mapping = nodes.new('ShaderNodeMapping')
mapping.inputs['Scale'].default_value = (10.0, 10.0, 10.0)
links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

# Color Definitions
c_magenta = (0.85, 0.05, 0.42, 1.0)
c_blue = (0.05, 0.30, 0.88, 1.0)
c_pink = (0.98, 0.45, 0.72, 1.0)
c_lavender = (0.65, 0.50, 0.92, 1.0)
c_green = (0.10, 0.85, 0.35, 1.0)
c_black = (0.02, 0.02, 0.03, 1.0)

# Robust helper for ShaderNodeMix in Blender 5.0
def mix_colors(fac_input, color_a, color_b):
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    
    fac_soc = mix.inputs[0]
    rgba_inputs = [i for i in mix.inputs if i.type == 'RGBA']
    a_soc, b_soc = rgba_inputs[0], rgba_inputs[1]
    
    if isinstance(fac_input, (int, float)):
        fac_soc.default_value = float(fac_input)
    else:
        links.new(fac_input, fac_soc)
        
    if isinstance(color_a, (tuple, list)):
        a_soc.default_value = color_a
    else:
        links.new(color_a, a_soc)
        
    if isinstance(color_b, (tuple, list)):
        b_soc.default_value = color_b
    else:
        links.new(color_b, b_soc)
        
    res_out = [o for o in mix.outputs if o.type == 'RGBA'][0]
    return res_out

# --- Layer 1: Blue Color Blocks ---
v_blocks = nodes.new('ShaderNodeTexVoronoi')
v_blocks.feature = 'F1'
v_blocks.distance = 'CHEBYCHEV'
v_blocks.inputs['Scale'].default_value = 1.2
links.new(mapping.outputs['Vector'], v_blocks.inputs['Vector'])

cr_blocks = nodes.new('ShaderNodeValToRGB')
cr_blocks.color_ramp.elements[0].position = 0.28
cr_blocks.color_ramp.elements[0].color = (0, 0, 0, 1)
cr_blocks.color_ramp.elements[1].position = 0.32
cr_blocks.color_ramp.elements[1].color = (1, 1, 1, 1)
links.new(v_blocks.outputs['Distance'], cr_blocks.inputs['Fac'])

layer1 = mix_colors(cr_blocks.outputs['Color'], c_magenta, c_blue)

# --- Layer 2: Pink Circles ---
map_pink = nodes.new('ShaderNodeMapping')
map_pink.inputs['Location'].default_value = (0.3, 0.2, 0.1)
map_pink.inputs['Scale'].default_value = (10.0, 10.0, 10.0)
links.new(tex_coord.outputs['Object'], map_pink.inputs['Vector'])

v_pink = nodes.new('ShaderNodeTexVoronoi')
v_pink.feature = 'F1'
v_pink.inputs['Scale'].default_value = 2.4
links.new(map_pink.outputs['Vector'], v_pink.inputs['Vector'])

cr_pink = nodes.new('ShaderNodeValToRGB')
cr_pink.color_ramp.elements[0].position = 0.22
cr_pink.color_ramp.elements[0].color = (1, 1, 1, 1)
cr_pink.color_ramp.elements[1].position = 0.25
cr_pink.color_ramp.elements[1].color = (0, 0, 0, 1)
links.new(v_pink.outputs['Distance'], cr_pink.inputs['Fac'])

layer2 = mix_colors(cr_pink.outputs['Color'], layer1, c_pink)

# --- Layer 3: Lavender Circles ---
map_lavender = nodes.new('ShaderNodeMapping')
map_lavender.inputs['Location'].default_value = (-0.4, 0.5, -0.3)
map_lavender.inputs['Scale'].default_value = (10.0, 10.0, 10.0)
links.new(tex_coord.outputs['Object'], map_lavender.inputs['Vector'])

v_lavender = nodes.new('ShaderNodeTexVoronoi')
v_lavender.feature = 'F1'
v_lavender.inputs['Scale'].default_value = 3.0
links.new(map_lavender.outputs['Vector'], v_lavender.inputs['Vector'])

cr_lavender = nodes.new('ShaderNodeValToRGB')
cr_lavender.color_ramp.elements[0].position = 0.18
cr_lavender.color_ramp.elements[0].color = (1, 1, 1, 1)
cr_lavender.color_ramp.elements[1].position = 0.21
cr_lavender.color_ramp.elements[1].color = (0, 0, 0, 1)
links.new(v_lavender.outputs['Distance'], cr_lavender.inputs['Fac'])

layer3 = mix_colors(cr_lavender.outputs['Color'], layer2, c_lavender)

# --- Layer 4: Green Dotted Clusters ---
v_dots = nodes.new('ShaderNodeTexVoronoi')
v_dots.feature = 'F1'
v_dots.inputs['Scale'].default_value = 18.0
links.new(mapping.outputs['Vector'], v_dots.inputs['Vector'])

cr_dots = nodes.new('ShaderNodeValToRGB')
cr_dots.color_ramp.elements[0].position = 0.20
cr_dots.color_ramp.elements[0].color = (1, 1, 1, 1)
cr_dots.color_ramp.elements[1].position = 0.25
cr_dots.color_ramp.elements[1].color = (0, 0, 0, 1)
links.new(v_dots.outputs['Distance'], cr_dots.inputs['Fac'])

noise_cluster = nodes.new('ShaderNodeTexNoise')
noise_cluster.inputs['Scale'].default_value = 2.2
links.new(mapping.outputs['Vector'], noise_cluster.inputs['Vector'])

cr_cluster = nodes.new('ShaderNodeValToRGB')
cr_cluster.color_ramp.elements[0].position = 0.45
cr_cluster.color_ramp.elements[0].color = (0, 0, 0, 1)
cr_cluster.color_ramp.elements[1].position = 0.55
cr_cluster.color_ramp.elements[1].color = (1, 1, 1, 1)
links.new(noise_cluster.outputs['Factor'], cr_cluster.inputs['Fac'])

math_dots = nodes.new('ShaderNodeMath')
math_dots.operation = 'MULTIPLY'
links.new(cr_dots.outputs['Color'], math_dots.inputs[0])
links.new(cr_cluster.outputs['Color'], math_dots.inputs[1])

layer4 = mix_colors(math_dots.outputs['Value'], layer3, c_green)

# --- Layer 5: Handwritten Scribbles on Top Face ---
sep_norm = nodes.new('ShaderNodeSeparateXYZ')
links.new(tex_coord.outputs['Normal'], sep_norm.inputs['Vector'])

top_mask = nodes.new('ShaderNodeMath')
top_mask.operation = 'GREATER_THAN'
top_mask.inputs[1].default_value = 0.7
links.new(sep_norm.outputs['Z'], top_mask.inputs[0])

wave_tex = nodes.new('ShaderNodeTexWave')
wave_tex.wave_type = 'RINGS'
wave_tex.rings_direction = 'SPHERICAL'
wave_tex.inputs['Scale'].default_value = 14.0
wave_tex.inputs['Distortion'].default_value = 16.0
wave_tex.inputs['Detail'].default_value = 3.0
links.new(mapping.outputs['Vector'], wave_tex.inputs['Vector'])

cr_scribble = nodes.new('ShaderNodeValToRGB')
cr_scribble.color_ramp.elements[0].position = 0.47
cr_scribble.color_ramp.elements[0].color = (1, 1, 1, 1)
cr_scribble.color_ramp.elements[1].position = 0.53
cr_scribble.color_ramp.elements[1].color = (0, 0, 0, 1)
links.new(wave_tex.outputs['Color'], cr_scribble.inputs['Fac'])

math_scribble = nodes.new('ShaderNodeMath')
math_scribble.operation = 'MULTIPLY'
links.new(top_mask.outputs['Value'], math_scribble.inputs[0])
links.new(cr_scribble.outputs['Color'], math_scribble.inputs[1])

final_color = mix_colors(math_scribble.outputs['Value'], layer4, c_black)

links.new(final_color, bsdf.inputs['Base Color'])

obj.data.materials.append(mat)