import math
import bpy

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# --- Material Definition ---
mat_wood = bpy.data.materials.new(name="PalePeachBlondWood")
mat_wood.use_nodes = True
nodes = mat_wood.node_tree.nodes
links = mat_wood.node_tree.links
nodes.clear()

output = nodes.new(type='ShaderNodeOutputMaterial')
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Base parameters for pale peach-blond finish
bsdf.inputs['Base Color'].default_value = (0.91, 0.78, 0.68, 1.0)
bsdf.inputs['Roughness'].default_value = 0.35

# Subtle procedural wood grain
tex_coord = nodes.new(type='ShaderNodeTexCoord')
mapping = nodes.new(type='ShaderNodeMapping')
mapping.inputs['Scale'].default_value = (1.0, 8.0, 1.0)

noise = nodes.new(type='ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 12.0
noise.inputs['Detail'].default_value = 3.0
noise.inputs['Roughness'].default_value = 0.5
noise.inputs['Distortion'].default_value = 0.3

color_ramp = nodes.new(type='ShaderNodeValToRGB')
color_ramp.color_ramp.elements[0].position = 0.30
color_ramp.color_ramp.elements[0].color = (0.93, 0.81, 0.71, 1.0)
color_ramp.color_ramp.elements[1].position = 0.70
color_ramp.color_ramp.elements[1].color = (0.84, 0.69, 0.58, 1.0)

links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])


def create_panel(name, size, location, rotation=(0, 0, 0), mat=mat_wood):
    """Creates a flat-shaded rectangular panel to prevent smooth-shading distortion."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    obj.location = location
    obj.rotation_euler = rotation

    if mat:
        obj.data.materials.append(mat)

    for p in obj.data.polygons:
        p.use_smooth = False

    return obj


def create_tapered_leg(name, location, tilt_x, tilt_y, length=0.12, r_top=0.02, r_bot=0.012, mat=mat_wood):
    """Creates a smooth tapered leg with top surface aligned at origin."""
    bpy.ops.mesh.primitive_cone_add(
        radius1=r_bot,
        radius2=r_top,
        depth=length,
        location=(0, 0, -length / 2.0),
        vertices=24
    )
    leg = bpy.context.active_object
    leg.name = name
    bpy.ops.object.transform_apply(location=True)

    leg.location = location
    leg.rotation_euler = (math.radians(tilt_x), math.radians(tilt_y), 0)

    if mat:
        leg.data.materials.append(mat)

    for p in leg.data.polygons:
        p.use_smooth = True

    return leg


# --- Stand Dimensions ---
W = 2.1          # Total width
D = 0.40         # Total depth
H_body = 0.32    # Height of cabinet body
H_leg = 0.12     # Height of legs
T_outer = 0.022  # Thickness of frame panels
T_inner = 0.016  # Thickness of inner dividers
Back_T = 0.010   # Thickness of back panel

Z_leg_top = H_leg
Z_body_center = H_leg + H_body / 2.0
Z_body_top = H_leg + H_body

parts = []

# Top and Bottom horizontal panels
parts.append(create_panel("TopPanel", (W, D, T_outer), (0, 0, Z_body_top - T_outer / 2.0)))
parts.append(create_panel("BottomPanel", (W, D, T_outer), (0, 0, Z_leg_top + T_outer / 2.0)))

# Outer left and right side panels
inner_h = H_body - 2 * T_outer
parts.append(create_panel("LeftPanel", (T_outer, D, inner_h), (-W / 2.0 + T_outer / 2.0, 0, Z_body_center)))
parts.append(create_panel("RightPanel", (T_outer, D, inner_h), (W / 2.0 - T_outer / 2.0, 0, Z_body_center)))

# 3 Vertical Partitions forming 4 equal compartments
inner_w = W - 2 * T_outer
num_compartments = 4
num_divs = num_compartments - 1
compartment_w = (inner_w - num_divs * T_inner) / num_compartments

start_x = -inner_w / 2.0
bay_centers = []

curr_x = start_x
for i in range(num_compartments):
    bay_centers.append(curr_x + compartment_w / 2.0)
    curr_x += compartment_w
    if i < num_divs:
        div_x = curr_x + T_inner / 2.0
        parts.append(create_panel(f"Partition_{i+1}", (T_inner, D - Back_T - 0.005, inner_h), (div_x, Back_T / 2.0, Z_body_center)))
        curr_x += T_inner

# Back Panel with clean cable pass-through holes
back_y = -D / 2.0 + Back_T / 2.0
back_panel = create_panel("BackPanel", (inner_w, Back_T, inner_h), (0, back_y, Z_body_center))

cutters = []
hole_r = 0.03
for i, cx in enumerate(bay_centers):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=hole_r,
        depth=Back_T * 4.0,
        location=(cx, back_y, Z_body_center),
        rotation=(math.radians(90), 0, 0),
        vertices=32
    )
    cutter = bpy.context.active_object
    cutters.append(cutter)
    mod = back_panel.modifiers.new(name=f"Hole_{i}", type='BOOLEAN')
    mod.object = cutter
    mod.operation = 'DIFFERENCE'

bpy.context.view_layer.objects.active = back_panel
for mod in list(back_panel.modifiers):
    bpy.ops.object.modifier_apply(modifier=mod.name)

for c in cutters:
    bpy.data.objects.remove(c, do_unlink=True)

# Re-enforce flat face shading on back panel to avoid boolean triangulated distortion
for p in back_panel.data.polygons:
    p.use_smooth = False

parts.append(back_panel)

# Angled Tapered Legs at corners
leg_x = W / 2.0 - 0.12
leg_y = D / 2.0 - 0.08

legs_info = [
    ("Leg_FL", (-leg_x, -leg_y, Z_leg_top), -7.0, -7.0),
    ("Leg_FR", ( leg_x, -leg_y, Z_leg_top), -7.0,  7.0),
    ("Leg_BL", (-leg_x,  leg_y, Z_leg_top),  7.0, -7.0),
    ("Leg_BR", ( leg_x,  leg_y, Z_leg_top),  7.0,  7.0),
]

for name, pos, tx, ty in legs_info:
    parts.append(create_tapered_leg(name, pos, tx, ty, length=H_leg, mat=mat_wood))

# Center support leg
parts.append(create_tapered_leg("Leg_Center", (0, 0, Z_leg_top), 0, 0, length=H_leg, r_top=0.018, r_bot=0.014, mat=mat_wood))

# Join all parts into one single final mesh object
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()

tv_stand = bpy.context.active_object
tv_stand.name = "TV_Stand"

# Align origin exactly at bottom ground level (Z = 0)
min_z = min((tv_stand.matrix_world @ v.co).z for v in tv_stand.data.vertices)
tv_stand.location.z -= min_z
bpy.ops.object.transform_apply(location=True)