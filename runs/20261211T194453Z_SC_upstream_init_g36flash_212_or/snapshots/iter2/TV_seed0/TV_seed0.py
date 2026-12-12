import bpy
import math

# Clear existing objects and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# MATERIALS SETUP
# ---------------------------------------------------------

def create_gold_bezel_mat():
    mat = bpy.data.materials.new(name="GoldBezel")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.62, 0.22, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_dark_metal_mat():
    mat = bpy.data.materials.new(name="DarkMetal")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.07, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.9
        bsdf.inputs['Roughness'].default_value = 0.25
    return mat

def create_abstract_screen_mat():
    mat = bpy.data.materials.new(name="AbstractScreenArtwork")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.6, 1.0, 1.0)

    # Wave texture for dynamic fluid artwork shapes
    wave = nodes.new('ShaderNodeTexWave')
    wave.wave_type = 'RINGS'
    wave.rings_direction = 'SPHERICAL'
    wave.inputs['Scale'].default_value = 1.8
    wave.inputs['Distortion'].default_value = 5.0
    wave.inputs['Detail'].default_value = 3.0

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.0
    noise.inputs['Detail'].default_value = 2.0

    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'FLOAT'
    mix.inputs[0].default_value = 0.45

    ramp = nodes.new('ShaderNodeValToRGB')
    elements = ramp.color_ramp.elements
    
    # Rich high-contrast artwork palette: Plum -> Mauve -> Hot Pink -> Soft Blush
    elements[0].position = 0.05
    elements[0].color = (0.18, 0.01, 0.16, 1.0)
    
    e1 = elements.new(0.32)
    e1.color = (0.55, 0.08, 0.42, 1.0)
    
    e2 = elements.new(0.65)
    e2.color = (0.92, 0.15, 0.52, 1.0)
    
    elements[-1].position = 0.92
    elements[-1].color = (0.95, 0.68, 0.82, 1.0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.04

    output = nodes.new('ShaderNodeOutputMaterial')

    links.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], wave.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(wave.outputs['Color'], mix.inputs[1])
    links.new(noise.outputs['Fac'], mix.inputs[2])
    links.new(mix.outputs['Result'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    if 'Emission Color' in bsdf.inputs:
        links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 0.08

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

gold_mat = create_gold_bezel_mat()
dark_metal_mat = create_dark_metal_mat()
screen_mat = create_abstract_screen_mat()

# ---------------------------------------------------------
# TV MODEL ASSEMBLY
# ---------------------------------------------------------

screen_w = 1.32
screen_h = 0.74
panel_d = 0.014
chin_h = 0.032
bezel_w = 0.006

def create_box(name, loc, size, mat=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel
        mod.segments = 3
    if mat:
        obj.data.materials.append(mat)
    return obj

created_objs = []

# 1. Main Screen
screen_obj = create_box("TV_Screen", (0, 0, 0), (screen_w, panel_d, screen_h))
screen_mesh = screen_obj.data
screen_mesh.materials.append(screen_mat)
screen_mesh.materials.append(dark_metal_mat)

for poly in screen_mesh.polygons:
    if poly.normal.y < -0.5:
        poly.material_index = 0
    else:
        poly.material_index = 1
created_objs.append(screen_obj)

# 2. Gold Bezel (Top, Left, Right)
top_z = screen_h / 2.0 + bezel_w / 2.0
created_objs.append(create_box("Bezel_Top", (0, 0, top_z), (screen_w + bezel_w * 2, panel_d + 0.002, bezel_w), gold_mat, bevel=0.001))

left_x = -screen_w / 2.0 - bezel_w / 2.0
created_objs.append(create_box("Bezel_Left", (left_x, 0, 0), (bezel_w, panel_d + 0.002, screen_h), gold_mat, bevel=0.001))

right_x = screen_w / 2.0 + bezel_w / 2.0
created_objs.append(create_box("Bezel_Right", (right_x, 0, 0), (bezel_w, panel_d + 0.002, screen_h), gold_mat, bevel=0.001))

# Front trim lip
created_objs.append(create_box("Bezel_Lip", (0, -panel_d / 2.0 - 0.0005, top_z), (screen_w + bezel_w * 2, 0.002, bezel_w), gold_mat))

# 3. Dark Bottom Strip (Chin) & Gold Logo
chin_z = -screen_h / 2.0 - chin_h / 2.0
created_objs.append(create_box("TV_Chin", (0, 0, chin_z), (screen_w + bezel_w * 2, panel_d + 0.004, chin_h), dark_metal_mat, bevel=0.002))
created_objs.append(create_box("TV_Logo", (0, -panel_d / 2.0 - 0.003, chin_z), (0.04, 0.002, 0.006), gold_mat))

# 4. Rear Component Housing
bump_w = screen_w * 0.58
bump_h = screen_h * 0.52
bump_d = 0.028
bump_z = -0.02
created_objs.append(create_box("Rear_Housing", (0, panel_d / 2.0 + bump_d / 2.0, bump_z), (bump_w, bump_d, bump_h), dark_metal_mat, bevel=0.004))

# VESA Mount inserts
for vx in [-0.15, 0.15]:
    for vz in [bump_z - 0.15, bump_z + 0.15]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=0.004,
            location=(vx, panel_d / 2.0 + bump_d + 0.001, vz),
            rotation=(math.radians(90), 0, 0)
        )
        vesa = bpy.context.active_object
        vesa.data.materials.append(gold_mat)
        created_objs.append(vesa)

# 5. Clean T-shaped Metallic Stand Feet
foot_x = screen_w * 0.42
foot_h = 0.05
foot_depth = 0.16
foot_cross_w = 0.10
foot_thick = 0.012

for side in [-1, 1]:
    fx = side * foot_x
    
    # Vertical Stem
    stem_z = chin_z - chin_h / 2.0 - foot_h / 2.0
    created_objs.append(create_box(f"Foot_Stem_{side}", (fx, 0, stem_z), (foot_thick, 0.02, foot_h), dark_metal_mat, bevel=0.001))
    
    # Longitudinal Base Bar
    bar_z = chin_z - chin_h / 2.0 - foot_h + foot_thick / 2.0
    created_objs.append(create_box(f"Foot_Bar_{side}", (fx, 0, bar_z), (foot_thick, foot_depth, foot_thick), dark_metal_mat, bevel=0.001))
    
    # Front Cross Bar of T-Foot
    cross_y = -foot_depth / 2.0 + foot_thick / 2.0
    created_objs.append(create_box(f"Foot_Cross_{side}", (fx, cross_y, bar_z), (foot_cross_w, foot_thick, foot_thick), dark_metal_mat, bevel=0.001))
    
    # Gold accent bracket at chin mount
    created_objs.append(create_box(f"Foot_Joint_{side}", (fx, 0, chin_z - chin_h / 2.0 - 0.002), (foot_thick + 0.006, 0.026, 0.005), gold_mat))

# ---------------------------------------------------------
# JOIN ALL PARTS INTO SINGLE FINAL MESH
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objs:
    if obj.name in bpy.data.objects:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

bpy.context.view_layer.objects.active = created_objs[0]
bpy.ops.object.join()

final_tv = bpy.context.active_object
final_tv.name = "Modern_Widescreen_TV"