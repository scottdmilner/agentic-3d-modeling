import bpy
import math

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Clear existing materials
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Material Creation: Dark Espresso Wood
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="EspressoWalnut")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_mapping = nodes.new(type='ShaderNodeMapping')
node_noise = nodes.new(type='ShaderNodeNoiseTexture')
node_ramp = nodes.new(type='ShaderNodeValToRGB')
node_bump = nodes.new(type='ShaderNodeBump')

# Stretch texture vertically for fine natural wood grain
node_mapping.inputs['Scale'].default_value = (1.5, 1.5, 14.0)

# Noise settings
node_noise.inputs['Scale'].default_value = 20.0
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.55

# Color ramp for rich espresso to dark walnut palette
node_ramp.color_ramp.elements[0].position = 0.0
node_ramp.color_ramp.elements[0].color = (0.02, 0.012, 0.007, 1.0)
node_ramp.color_ramp.elements[1].position = 1.0
node_ramp.color_ramp.elements[1].color = (0.055, 0.035, 0.022, 1.0)

# BSDF settings
node_bsdf.inputs['Roughness'].default_value = 0.32

# Micro bump for wood surface texture
node_bump.inputs['Strength'].default_value = 0.015

# Connect nodes
links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
links.new(node_mapping.outputs['Vector'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Fac'], node_ramp.inputs['Fac'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_noise.outputs['Fac'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# ---------------------------------------------------------
# Geometry Construction: Tall Narrow Cabinet
# ---------------------------------------------------------
# Dimensions (meters)
width = 0.50       # X dimension (narrow)
depth = 0.42       # Y dimension
height = 1.90      # Z dimension (tall)
plinth_h = 0.06    # Recessed base height
carcass_h = height - plinth_h
wall_t = 0.02      # Panel thickness
gap = 0.0015       # Minimalist reveal seam (1.5 mm)

parts = []

def create_box(name, size, location):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    box = bpy.context.active_object
    box.name = name
    box.scale = size
    bpy.ops.object.transform_apply(scale=True)
    parts.append(box)
    return box

# 1. Recessed Plinth (Base Frame)
plinth_w = width - 0.04
plinth_d = depth - 0.04
create_box(
    "Plinth",
    (plinth_w, plinth_d, plinth_h),
    (0.0, 0.0, plinth_h / 2.0)
)

# 2. Main Carcass Outer Structure
carcass_bottom_z = plinth_h
carcass_center_z = carcass_bottom_z + (carcass_h / 2.0)

# Left Side Panel
create_box(
    "Side_Left",
    (wall_t, depth, carcass_h),
    (-(width/2.0 - wall_t/2.0), 0.0, carcass_center_z)
)

# Right Side Panel
create_box(
    "Side_Right",
    (wall_t, depth, carcass_h),
    ((width/2.0 - wall_t/2.0), 0.0, carcass_center_z)
)

# Bottom Panel
inner_w = width - 2 * wall_t
create_box(
    "Panel_Bottom",
    (inner_w, depth, wall_t),
    (0.0, 0.0, carcass_bottom_z + wall_t/2.0)
)

# Top Panel
create_box(
    "Panel_Top",
    (inner_w, depth, wall_t),
    (0.0, 0.0, height - wall_t/2.0)
)

# Back Panel (Recessed)
create_box(
    "Panel_Back",
    (inner_w, wall_t / 2.0, carcass_h - 2 * wall_t),
    (0.0, -(depth/2.0 - wall_t/4.0), carcass_center_z)
)

# 3. Smooth Flush Front Door Panels (Minimalist Push-to-Open Design)
door_w = (width - 2 * gap) / 2.0 - gap
door_h = carcass_h - 2 * gap
door_d = wall_t
door_y = depth/2.0 - door_d/2.0

# Left Door
create_box(
    "Door_Left",
    (door_w, door_d, door_h),
    (-(door_w/2.0 + gap/2.0), door_y, carcass_bottom_z + gap + door_h/2.0)
)

# Right Door
create_box(
    "Door_Right",
    (door_w, door_d, door_h),
    ((door_w/2.0 + gap/2.0), door_y, carcass_bottom_z + gap + door_h/2.0)
)

# 4. Internal Shelving Structure
num_shelves = 4
usable_h = carcass_h - 2 * wall_t
shelf_spacing = usable_h / (num_shelves + 1)
shelf_d = depth - wall_t * 1.5

for i in range(1, num_shelves + 1):
    sz = carcass_bottom_z + wall_t + i * shelf_spacing
    create_box(
        f"Shelf_{i}",
        (inner_w, shelf_d, wall_t * 0.8),
        (0.0, -wall_t/4.0, sz)
    )

# ---------------------------------------------------------
# Combine Geometry and Finish Setup
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()

cabinet = bpy.context.active_object
cabinet.name = "Tall_Storage_Cabinet"

# Assign dark wood material
cabinet.data.materials.append(mat)

# Add fine bevel modifier to model soft highlights on corners
bevel_mod = cabinet.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0018
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(40)

# Set smooth shading
bpy.ops.object.select_all(action='DESELECT')
cabinet.select_set(True)
bpy.context.view_layer.objects.active = cabinet
bpy.ops.object.shade_smooth()

if hasattr(cabinet.data, "use_auto_smooth"):
    cabinet.data.use_auto_smooth = True
    cabinet.data.auto_smooth_angle = math.radians(35)
