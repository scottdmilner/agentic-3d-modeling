import bpy
import math

# Clear existing objects and meshes in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

parts = []

def create_cube(name, size, location):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    parts.append(obj)
    return obj

# Cabinet dimensions (meters) - Tall and narrow silhouette
total_w = 0.50
total_d = 0.42
total_h = 1.95

# 1. Base / Plinth Frame
plinth_h = 0.07
plinth_inset = 0.025
plinth_w = total_w - 2 * plinth_inset
plinth_d = total_d - plinth_inset
create_cube("Plinth", (plinth_w, plinth_d, plinth_h), (0.0, -plinth_inset / 2.0, plinth_h / 2.0))

# Small corner feet under plinth
foot_w = 0.03
foot_d = 0.03
foot_h = 0.008
for x_sign in (-1, 1):
    for y_sign in (-1, 1):
        fx = x_sign * (plinth_w / 2.0 - foot_w / 2.0 - 0.005)
        fy = y_sign * (plinth_d / 2.0 - foot_d / 2.0 - 0.005) - plinth_inset / 2.0
        create_cube(f"Foot_{x_sign}_{y_sign}", (foot_w, foot_d, foot_h), (fx, fy, foot_h / 2.0))

# 2. Main Cabinet Carcass
carcass_h = total_h - plinth_h
carcass_center_z = plinth_h + carcass_h / 2.0
wall_t = 0.02

# Side Panels
create_cube("Side_Left", (wall_t, total_d, carcass_h), (-(total_w / 2.0 - wall_t / 2.0), 0.0, carcass_center_z))
create_cube("Side_Right", (wall_t, total_d, carcass_h), ((total_w / 2.0 - wall_t / 2.0), 0.0, carcass_center_z))

# Top and Bottom Panels
inner_w = total_w - 2 * wall_t
create_cube("Top_Panel", (inner_w, total_d, wall_t), (0.0, 0.0, total_h - wall_t / 2.0))
create_cube("Bottom_Panel", (inner_w, total_d, wall_t), (0.0, 0.0, plinth_h + wall_t / 2.0))

# Recessed Back Panel
create_cube("Back_Panel", (inner_w, wall_t / 2.0, carcass_h - 2 * wall_t), (0.0, -(total_d / 2.0 - wall_t / 4.0), carcass_center_z))

# 3. Smooth Flush Front Door Panels
gap = 0.0015
door_w = (total_w - 2 * gap) / 2.0 - gap / 2.0
door_h = carcass_h - 2 * gap - 0.005
door_d = wall_t
door_y = total_d / 2.0 - door_d / 2.0
door_z = plinth_h + gap + door_h / 2.0

create_cube("Door_Left", (door_w, door_d, door_h), (-(door_w / 2.0 + gap / 2.0), door_y, door_z))
create_cube("Door_Right", (door_w, door_d, door_h), ((door_w / 2.0 + gap / 2.0), door_y, door_z))

# Subtle integrated vertical channel reveal handles along inner door edges
handle_w = 0.006
handle_d = 0.008
handle_h = 0.25
handle_z = door_z

create_cube("Handle_Left", (handle_w, handle_d, handle_h), (-gap / 2.0 - handle_w / 2.0, door_y + door_d / 2.0 - handle_d / 2.0, handle_z))
create_cube("Handle_Right", (handle_w, handle_d, handle_h), (gap / 2.0 + handle_w / 2.0, door_y + door_d / 2.0 - handle_d / 2.0, handle_z))

# 4. Internal Shelving Structure
num_shelves = 4
usable_h = carcass_h - 2 * wall_t
shelf_spacing = usable_h / (num_shelves + 1)
for i in range(1, num_shelves + 1):
    sz = plinth_h + wall_t + i * shelf_spacing
    create_cube(f"Shelf_{i}", (inner_w - 0.002, total_d - wall_t * 1.5, wall_t * 0.75), (0.0, -wall_t / 2.0, sz))

# 5. Join Geometry into Single Coherent Cabinet Object
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()

cabinet = bpy.context.active_object
cabinet.name = "Tall_Storage_Cabinet"

# Bevel modifier for clean highlights along panel edges
bevel = cabinet.modifiers.new(name="Bevel", type='BEVEL')
bevel.width = 0.0015
bevel.segments = 3
bevel.limit_method = 'ANGLE'
bevel.angle_limit = math.radians(35)

# Weighted normal modifier for crisp smooth panel shading
wn = cabinet.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn.keep_sharp = True

bpy.ops.object.shade_smooth()