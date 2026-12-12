import bpy
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

def add_cube(name, location, size):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    obj.location = location
    bpy.ops.object.transform_apply(scale=True, location=False, rotation=True)
    return obj

def add_cylinder(name, location, radius, depth, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, vertices=16, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.location = location
    obj.rotation_euler = rotation
    bpy.ops.object.transform_apply(scale=True, location=False, rotation=True)
    return obj

created_objects = []

# Main proportions (meters)
total_width = 2.40
depth = 0.36
height = 0.72
wall_thick = 0.02
door_thick = 0.018
back_thick = 0.01

# Outer Carcass Plates
top = add_cube("Carcass_Top", (0, 0, height/2 - wall_thick/2), (total_width, depth, wall_thick))
bottom = add_cube("Carcass_Bottom", (0, 0, -height/2 + wall_thick/2), (total_width, depth, wall_thick))

side_h = height - 2 * wall_thick
left = add_cube("Carcass_Left", (-total_width/2 + wall_thick/2, 0, 0), (wall_thick, depth, side_h))
right = add_cube("Carcass_Right", (total_width/2 - wall_thick/2, 0, 0), (wall_thick, depth, side_h))

inner_w = total_width - 2 * wall_thick
back = add_cube("Carcass_Back", (0, depth/2 - back_thick/2, 0), (inner_w, back_thick, side_h))

created_objects.extend([top, bottom, left, right, back])

# Internal Dividers & Bay Calculation
num_bays = 4
bay_w = (inner_w - (num_bays - 1) * wall_thick) / num_bays

bay_centers = []
for i in range(num_bays):
    x_c = -inner_w/2 + i * (bay_w + wall_thick) + bay_w/2
    bay_centers.append(x_c)

for i in range(1, num_bays):
    x_pos = -inner_w/2 + i * bay_w + (i - 0.5) * wall_thick
    div = add_cube(f"Carcass_Divider_{i}", (x_pos, back_thick/2, 0), (wall_thick, depth - back_thick, side_h))
    created_objects.append(div)

# Door positioning variables
door_w = bay_w - 0.004
door_h = side_h - 0.004
door_y = -depth/2 - door_thick/2

# Bay 0: Single Solid Closed Door with Vertical Bar Handle
door0 = add_cube("Door_Bay0", (bay_centers[0], door_y, 0), (door_w, door_thick, door_h))
created_objects.append(door0)

handle0_x = bay_centers[0] + door_w/2 - 0.035
handle0_y = door_y - door_thick/2 - 0.012
handle0_bar = add_cube("Handle_Bay0", (handle0_x, handle0_y, 0), (0.012, 0.012, 0.32))
mount0_top = add_cube("Handle_Mount0_Top", (handle0_x, handle0_y + 0.008, 0.12), (0.01, 0.016, 0.01))
mount0_bot = add_cube("Handle_Mount0_Bot", (handle0_x, handle0_y + 0.008, -0.12), (0.01, 0.016, 0.01))
created_objects.extend([handle0_bar, mount0_top, mount0_bot])

# Bay 1: Open Shelf Compartment with 2 Interior Shelves and Pins
shelf_w = bay_w - 0.002
shelf_d = depth - back_thick - 0.02
shelf_y = back_thick/2 + 0.01
shelf_thick = 0.018

shelf1_lower = add_cube("Shelf_Bay1_Lower", (bay_centers[1], shelf_y, -side_h/6), (shelf_w, shelf_d, shelf_thick))
shelf1_upper = add_cube("Shelf_Bay1_Upper", (bay_centers[1], shelf_y, side_h/6), (shelf_w, shelf_d, shelf_thick))
created_objects.extend([shelf1_lower, shelf1_upper])

for z_pos in [-side_h/6 - 0.012, side_h/6 - 0.012]:
    for x_offset in [-shelf_w/2 + 0.015, shelf_w/2 - 0.015]:
        for y_offset in [-shelf_d/3, shelf_d/3]:
            pin = add_cylinder("Pin", (bay_centers[1] + x_offset, shelf_y + y_offset, z_pos), 0.004, 0.012, (0, math.pi/2, 0))
            created_objects.append(pin)

# Bay 2: Closed Double Doors with Slim Modern Finger Pull Handles
d_double_w = (bay_w - 0.006) / 2
door2_l = add_cube("Door_Bay2_L", (bay_centers[2] - d_double_w/2 - 0.0015, door_y, 0), (d_double_w, door_thick, door_h))
door2_r = add_cube("Door_Bay2_R", (bay_centers[2] + d_double_w/2 + 0.0015, door_y, 0), (d_double_w, door_thick, door_h))

handle2_l = add_cube("Handle_Bay2_L", (bay_centers[2] - 0.008, door_y - door_thick/2 - 0.006, 0), (0.008, 0.008, 0.26))
handle2_r = add_cube("Handle_Bay2_R", (bay_centers[2] + 0.008, door_y - door_thick/2 - 0.006, 0), (0.008, 0.008, 0.26))
created_objects.extend([door2_l, door2_r, handle2_l, handle2_r])

# Bay 3: Open Compartment with Vertical Organizer Slots + Glass Shelf
sub_div_x = bay_centers[3] - bay_w/6
sub_div = add_cube("Sub_Divider_Bay3", (sub_div_x, shelf_y, 0), (0.015, shelf_d, side_h - 0.01))
created_objects.append(sub_div)

# Vertical plate/board slots
num_slots = 4
left_sub_w = sub_div_x - (bay_centers[3] - bay_w/2)
slot_spacing = left_sub_w / (num_slots + 1)
slot_start_x = bay_centers[3] - bay_w/2

for s in range(1, num_slots + 1):
    sx = slot_start_x + s * slot_spacing
    v_divider = add_cube(f"Vertical_Slot_{s}", (sx, shelf_y, -side_h/4 + 0.05), (0.006, shelf_d - 0.04, side_h/2))
    created_objects.append(v_divider)

# Floating glass shelf on the right side of Bay 3
right_sub_w = (bay_centers[3] + bay_w/2) - sub_div_x
right_sub_center_x = sub_div_x + right_sub_w/2
glass_shelf = add_cube("Glass_Shelf_Bay3", (right_sub_center_x, shelf_y, 0), (right_sub_w - 0.01, shelf_d - 0.02, 0.008))
created_objects.append(glass_shelf)

# Overhang Top Trim Molding
top_lip = add_cube("Top_Trim", (0, -0.005, height/2 + 0.008), (total_width + 0.02, depth + 0.01, 0.016))
created_objects.append(top_lip)

# Under-Cabinet LED Light Fixture Strip
led_channel = add_cube("LED_Channel", (0, -depth/4, -height/2 - 0.006), (total_width - 0.08, 0.06, 0.012))
led_strip = add_cube("LED_Strip", (0, -depth/4, -height/2 - 0.013), (total_width - 0.12, 0.02, 0.004))
created_objects.extend([led_channel, led_strip])

# Combine all elements into one clean assembly mesh
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

cabinet = bpy.context.active_object
cabinet.name = "Kitchen_Wall_Cabinet"

# Subtle bevel modifier for polished realistic edges
bevel_mod = cabinet.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.002
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(60)

bpy.ops.object.shade_smooth()
cabinet.select_set(True)
bpy.context.view_layer.objects.active = cabinet
