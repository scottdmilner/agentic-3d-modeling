import bpy
import math

# Clear existing objects and data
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
        bsdf.inputs['Base Color'].default_value = (0.85, 0.65, 0.28, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_dark_metal_mat():
    mat = bpy.data.materials.new(name="DarkMetal")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.06, 0.06, 0.07, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.85
        bsdf.inputs['Roughness'].default_value = 0.3
    return mat

def create_abstract_screen_mat():
    mat = bpy.data.materials.new(name="AbstractScreenArtwork")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (2.2, 1.2, 1.0)

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.2
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.55

    ramp = nodes.new('ShaderNodeValToRGB')
    elements = ramp.color_ramp.elements
    
    # 0: Deep Plum / Mauve
    elements[0].position = 0.05
    elements[0].color = (0.22, 0.02, 0.18, 1.0)
    
    # 1: Rich Magenta / Mauve
    e1 = elements.new(0.35)
    e1.color = (0.72, 0.10, 0.48, 1.0)
    
    # 2: Vibrant Hot Pink
    e2 = elements.new(0.68)
    e2.color = (0.98, 0.28, 0.62, 1.0)
    
    # 3: Soft Pale Pink
    elements[-1].position = 0.95
    elements[-1].color = (0.98, 0.80, 0.88, 1.0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.08

    output = nodes.new('ShaderNodeOutputMaterial')

    links.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    if 'Emission Color' in bsdf.inputs:
        links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 0.25

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

gold_mat = create_gold_bezel_mat()
dark_metal_mat = create_dark_metal_mat()
screen_mat = create_abstract_screen_mat()

# ---------------------------------------------------------
# ASSEMBLY PARAMETERS (Centered around Z=0 for clean camera framing)
# ---------------------------------------------------------
screen_w = 1.20
screen_h = 0.675
panel_thick = 0.012
chin_h = 0.028
bezel_w = 0.005
feet_h = 0.045

screen_z_center = 0.035
chin_z_center = screen_z_center - (screen_h / 2.0) - (chin_h / 2.0)
feet_bottom_z = chin_z_center - (chin_h / 2.0) - feet_h

tv_root = bpy.data.objects.new("TV_Assembly", None)
bpy.context.scene.collection.objects.link(tv_root)

def add_part(name, loc, scale, mat, parent=tv_root, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel
        mod.segments = 3
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

# ---------------------------------------------------------
# 1. SCREEN DISPLAY PANEL
# ---------------------------------------------------------
screen_obj = add_part("TV_Screen", (0, 0, screen_z_center), (screen_w, panel_thick, screen_h), None)
screen_mesh = screen_obj.data
screen_mesh.materials.append(screen_mat)
screen_mesh.materials.append(dark_metal_mat)

for poly in screen_mesh.polygons:
    if poly.normal.y < -0.5:
        poly.material_index = 0
    else:
        poly.material_index = 1

# ---------------------------------------------------------
# 2. SLIM METALLIC GOLD BEZEL
# ---------------------------------------------------------
top_z = screen_z_center + (screen_h / 2.0) + (bezel_w / 2.0)
add_part("Bezel_Top", (0, 0, top_z), (screen_w + bezel_w * 2, panel_thick + 0.002, bezel_w), gold_mat)

left_x = -(screen_w / 2.0) - (bezel_w / 2.0)
add_part("Bezel_Left", (left_x, 0, screen_z_center), (bezel_w, panel_thick + 0.002, screen_h), gold_mat)

right_x = (screen_w / 2.0) + (bezel_w / 2.0)
add_part("Bezel_Right", (right_x, 0, screen_z_center), (bezel_w, panel_thick + 0.002, screen_h), gold_mat)

# Fine gold bezel lip overlay on front edge
add_part("Bezel_Lip_Top", (0, -panel_thick / 2.0 - 0.0005, top_z), (screen_w + bezel_w * 2, 0.002, bezel_w), gold_mat)

# ---------------------------------------------------------
# 3. DARK METALLIC CHIN & GOLD LOGO
# ---------------------------------------------------------
add_part("TV_Chin", (0, 0, chin_z_center), (screen_w + bezel_w * 2, panel_thick + 0.004, chin_h), dark_metal_mat, bevel=0.002)
add_part("TV_LogoBadge", (0, -panel_thick / 2.0 - 0.003, chin_z_center), (0.03, 0.002, 0.005), gold_mat)

# ---------------------------------------------------------
# 4. REAR HOUSING & VESA DETAILS
# ---------------------------------------------------------
bump_w = screen_w * 0.65
bump_h = screen_h * 0.50
bump_d = 0.028
bump_z = screen_z_center - 0.03
bump_y = (panel_thick / 2.0) + (bump_d / 2.0)

add_part("TV_RearHousing", (0, bump_y, bump_z), (bump_w, bump_d, bump_h), dark_metal_mat, bevel=0.004)

# VESA Mount holes
vesa_spacing = 0.15
for vx in [-vesa_spacing, vesa_spacing]:
    for vz in [bump_z - vesa_spacing, bump_z + vesa_spacing]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.005, depth=0.004,
            location=(vx, bump_y + (bump_d / 2.0) + 0.001, vz),
            rotation=(math.radians(90), 0, 0)
        )
        vesa = bpy.context.active_object
        vesa.data.materials.append(gold_mat)
        vesa.parent = tv_root

# ---------------------------------------------------------
# 5. T-SHAPED METALLIC FEET
# ---------------------------------------------------------
foot_x = screen_w * 0.40
bar_thick = 0.008
bar_depth = 0.12
cross_width = 0.07

for side in [-1, 1]:
    fx = side * foot_x
    
    # Longitudinal base bar
    base_z = feet_bottom_z + (bar_thick / 2.0)
    add_part(f"Foot_Base_{side}", (fx, 0, base_z), (0.014, bar_depth, bar_thick), dark_metal_mat, bevel=0.001)
    
    # Front T-Crossbar
    front_y = -bar_depth / 2.0 + 0.01
    add_part(f"Foot_Cross_{side}", (fx, front_y, base_z), (cross_width, 0.014, bar_thick), dark_metal_mat, bevel=0.001)
    
    # Vertical connecting stem
    stem_h = feet_h - bar_thick
    stem_z = feet_bottom_z + bar_thick + (stem_h / 2.0)
    add_part(f"Foot_Stem_{side}", (fx, 0, stem_z), (0.014, 0.024, stem_h), dark_metal_mat, bevel=0.001)
    
    # Gold accent collar at stem connection to chin
    collar_z = chin_z_center - (chin_h / 2.0) - 0.002
    add_part(f"Foot_Collar_{side}", (fx, 0, collar_z), (0.018, 0.028, 0.004), gold_mat)

tv_root.location = (0, 0, 0)
tv_root.rotation_euler = (0, 0, 0)