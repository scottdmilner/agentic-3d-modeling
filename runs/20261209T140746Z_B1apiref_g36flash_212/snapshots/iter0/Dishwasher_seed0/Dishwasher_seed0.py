import bpy
import bmesh
import math
import mathutils

# -------------------------------------------------------------------------
# 1. SCENE CLEANUP & INITIAL SETUP
# -------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# -------------------------------------------------------------------------
# 2. MATERIALS CREATION
# -------------------------------------------------------------------------
def create_material(name, base_color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = base_color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_black_gloss = create_material("DarkGlossyBlack", (0.015, 0.015, 0.015, 1.0), metallic=0.0, roughness=0.08)
mat_purple_counter = create_material("MattePurpleCounter", (0.28, 0.08, 0.38, 1.0), metallic=0.0, roughness=0.70)
mat_tub_metal = create_material("DarkMetallicTub", (0.12, 0.13, 0.15, 1.0), metallic=0.85, roughness=0.25)
mat_wire_rack = create_material("BlackWireRack", (0.02, 0.02, 0.02, 1.0), metallic=0.1, roughness=0.30)
mat_chrome_trim = create_material("ChromeTrim", (0.80, 0.80, 0.82, 1.0), metallic=0.95, roughness=0.15)
mat_dark_plastic = create_material("DarkPlastic", (0.04, 0.04, 0.04, 1.0), metallic=0.0, roughness=0.40)
mat_ceramic_plate = create_material("CeramicWhite", (0.85, 0.85, 0.82, 1.0), metallic=0.0, roughness=0.15)

# -------------------------------------------------------------------------
# 3. HELPER FUNCTIONS FOR OBJECT & WIRE CREATION
# -------------------------------------------------------------------------
def create_box(name, location, scale, material=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if material:
        obj.data.materials.append(material)
    return obj

def create_cylinder(name, location, rotation, radius, depth, material=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    return obj

def add_wire_cylinder(bm, p1, p2, radius=0.003, segments=6):
    """Adds a tube segment between p1 and p2 into a BMesh."""
    p1 = mathutils.Vector(p1)
    p2 = mathutils.Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    axis = vec.normalized()
    up = mathutils.Vector((0, 0, 1))
    if abs(axis.dot(up)) > 0.99:
        up = mathutils.Vector((1, 0, 0))
    rot_axis = up.cross(axis).normalized()
    angle = math.acos(max(-1.0, min(1.0, up.dot(axis))))
    rot_mat = mathutils.Matrix.Rotation(angle, 4, rot_axis)
    trans_mat = mathutils.Matrix.Translation(p1 + vec * 0.5)
    transform = trans_mat @ rot_mat

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=transform
    )

def create_wire_rack_mesh(width, depth, height, x_count=9, y_count=10, tine_rows=3):
    """Generates a wire dish rack using procedural BMesh operations."""
    bm = bmesh.new()
    hw, hd = width / 2.0, depth / 2.0
    r_frame = 0.004
    r_grid = 0.0025
    r_tine = 0.002

    # Bottom perimeter frame
    add_wire_cylinder(bm, (-hw, -hd, 0), (hw, -hd, 0), r_frame)
    add_wire_cylinder(bm, (hw, -hd, 0), (hw, hd, 0), r_frame)
    add_wire_cylinder(bm, (hw, hd, 0), (-hw, hd, 0), r_frame)
    add_wire_cylinder(bm, (-hw, hd, 0), (-hw, -hd, 0), r_frame)

    # Top perimeter frame
    add_wire_cylinder(bm, (-hw, -hd, height), (hw, -hd, height), r_frame)
    add_wire_cylinder(bm, (hw, -hd, height), (hw, hd, height), r_frame)
    add_wire_cylinder(bm, (hw, hd, height), (-hw, hd, height), r_frame)
    add_wire_cylinder(bm, (-hw, hd, height), (-hw, -hd, height), r_frame)

    # Corner vertical posts
    add_wire_cylinder(bm, (-hw, -hd, 0), (-hw, -hd, height), r_frame)
    add_wire_cylinder(bm, (hw, -hd, 0), (hw, -hd, height), r_frame)
    add_wire_cylinder(bm, (hw, hd, 0), (hw, hd, height), r_frame)
    add_wire_cylinder(bm, (-hw, hd, 0), (-hw, hd, height), r_frame)

    # Grid floor wires (X direction)
    for i in range(x_count + 1):
        x = -hw + (i / float(x_count)) * width
        add_wire_cylinder(bm, (x, -hd, 0.002), (x, hd, 0.002), r_grid)

    # Grid floor wires (Y direction)
    for j in range(y_count + 1):
        y = -hd + (j / float(y_count)) * depth
        add_wire_cylinder(bm, (-hw, y, 0), (hw, y, 0), r_grid)

    # Plate holding tines
    tine_h = height * 1.35
    for r in range(tine_rows):
        y_pos = -hd + 0.12 + r * (depth * 0.65 / max(1, tine_rows))
        for i in range(1, x_count):
            x_pos = -hw + (i / float(x_count)) * width
            tilt = 0.012 if (i % 2 == 0) else -0.012
            add_wire_cylinder(bm, (x_pos, y_pos, 0), (x_pos, y_pos + tilt, tine_h), r_tine)

    return bm

# -------------------------------------------------------------------------
# 4. MAIN CABINET & INTERIOR TUB CONSTRUCTION
# -------------------------------------------------------------------------
# Toe Kick Base
create_box("Toe_Kick", (0, 0.02, 0.05), (0.58, 0.52, 0.10), mat_black_gloss)

# Outer Body Shell Panels (Dark Glossy Black)
create_box("Outer_Side_L", (-0.295, 0.0, 0.46), (0.01, 0.58, 0.72), mat_black_gloss)
create_box("Outer_Side_R", (0.295, 0.0, 0.46), (0.01, 0.58, 0.72), mat_black_gloss)
create_box("Outer_Back", (0.0, 0.285, 0.46), (0.58, 0.01, 0.72), mat_black_gloss)
create_box("Outer_Bottom", (0.0, 0.0, 0.105), (0.58, 0.56, 0.01), mat_black_gloss)

# Interior Tub Panels (Dark Metallic Interior)
create_box("Tub_Side_L", (-0.285, 0.01, 0.46), (0.008, 0.54, 0.70), mat_tub_metal)
create_box("Tub_Side_R", (0.285, 0.01, 0.46), (0.008, 0.54, 0.70), mat_tub_metal)
create_box("Tub_Back", (0.0, 0.275, 0.46), (0.56, 0.008, 0.70), mat_tub_metal)
create_box("Tub_Top", (0.0, 0.01, 0.805), (0.56, 0.54, 0.008), mat_tub_metal)
create_box("Tub_Bottom", (0.0, 0.01, 0.115), (0.56, 0.54, 0.008), mat_tub_metal)

# Top Counter Panel (Matte Violet-Purple)
counter = create_box("Top_Counter_Panel", (0, -0.005, 0.835), (0.62, 0.62, 0.04), mat_purple_counter)
mod_bevel = counter.modifiers.new(name="Bevel", type='BEVEL')
mod_bevel.width = 0.005
mod_bevel.segments = 3

# Interior Spray Arm & Guide Rails
create_cylinder("LowerSprayHub", (0, 0.02, 0.13), (0, 0, 0), 0.035, 0.02, mat_chrome_trim)
create_box("LowerSprayArm", (0, 0.02, 0.13), (0.42, 0.03, 0.012), mat_chrome_trim)

for z_rail in [0.22, 0.52]:
    for x_rail in [-0.27, 0.27]:
        create_cylinder("RackRail", (x_rail, 0.01, z_rail), (math.radians(90), 0, 0), 0.006, 0.50, mat_chrome_trim)

# -------------------------------------------------------------------------
# 5. OPEN DOOR ASSEMBLY
# -------------------------------------------------------------------------
hinge_y = -0.27
hinge_z = 0.12
door_angle = math.radians(72)

door_pivot = bpy.data.objects.new("Door_Hinge_Pivot", None)
door_pivot.location = (0, hinge_y, hinge_z)
door_pivot.rotation_euler = (door_angle, 0, 0)
bpy.context.collection.objects.link(door_pivot)

# Main Door Outer Panel (Black Gloss)
door_h, door_w, door_t = 0.68, 0.596, 0.045
door_panel = create_box("Door_Panel", (0, -door_t / 2.0, door_h / 2.0), (door_w, door_t, door_h), mat_black_gloss)
door_panel.parent = door_pivot

# Door Control Panel Strip (Top Edge)
ctrl_strip = create_box("Control_Strip", (0, -door_t / 2.0, door_h - 0.015), (door_w - 0.01, door_t + 0.002, 0.028), mat_dark_plastic)
ctrl_strip.parent = door_pivot

# Control Buttons
for i in range(5):
    bx = -0.18 + i * 0.09
    btn = create_box(f"Button_{i}", (bx, -door_t - 0.001, door_h - 0.015), (0.04, 0.005, 0.012), mat_chrome_trim)
    btn.parent = door_pivot

# Door Handle
handle_bar = create_cylinder("Door_Handle_Bar", (0, -door_t - 0.035, door_h - 0.08), (0, math.radians(90), 0), 0.009, 0.44, mat_chrome_trim)
handle_bar.parent = door_pivot

for hx in [-0.18, 0.18]:
    mount = create_cylinder(f"Handle_Mount_{hx}", (hx, -door_t - 0.017, door_h - 0.08), (math.radians(90), 0, 0), 0.007, 0.035, mat_chrome_trim)
    mount.parent = door_pivot

# Door Inner Metal Liner & Detergent Dispenser
door_liner = create_box("Door_Inner_Liner", (0, 0.002, door_h / 2.0), (door_w - 0.02, 0.005, door_h - 0.04), mat_tub_metal)
door_liner.parent = door_pivot

dispenser = create_box("Detergent_Dispenser", (0.10, 0.012, 0.38), (0.14, 0.016, 0.10), mat_dark_plastic)
dispenser.parent = door_pivot

# -------------------------------------------------------------------------
# 6. BLACK WIRE DISH RACKS & DISHES
# -------------------------------------------------------------------------
# LOWER DISH RACK (Extended out onto open door tracks)
bm_lower = create_wire_rack_mesh(width=0.48, depth=0.46, height=0.12, x_count=9, y_count=10, tine_rows=4)
mesh_lower = bpy.data.meshes.new("LowerRackMesh")
bm_lower.to_mesh(mesh_lower)
bm_lower.free()

obj_lower_rack = bpy.data.objects.new("Lower_Dish_Rack", mesh_lower)
obj_lower_rack.data.materials.append(mat_wire_rack)
bpy.context.collection.objects.link(obj_lower_rack)
obj_lower_rack.parent = door_pivot
obj_lower_rack.location = (0, 0.07, 0.30)

# Cutlery Basket inside Lower Rack
basket = create_box("Cutlery_Basket", (0.14, 0.07, 0.35), (0.12, 0.14, 0.09), mat_dark_plastic)
basket.parent = door_pivot

# Lower Rack Wheels
for wx in [-0.25, 0.25]:
    for wz in [0.12, 0.42]:
        wheel = create_cylinder(f"Wheel_{wx}_{wz}", (wx, 0.015, wz), (0, math.radians(90), 0), 0.014, 0.01, mat_dark_plastic)
        wheel.parent = door_pivot

# Dish Plates in Lower Rack
for p in range(5):
    plate = create_cylinder(f"Plate_{p}", (-0.08, 0.07, 0.22 + p * 0.045), (math.radians(10), math.radians(90), 0), 0.095, 0.008, mat_ceramic_plate)
    plate.scale = (1.0, 1.0, 0.6)
    plate.parent = door_pivot

# UPPER DISH RACK (Inside Cabinet Cavity)
bm_upper = create_wire_rack_mesh(width=0.48, depth=0.44, height=0.09, x_count=9, y_count=9, tine_rows=3)
mesh_upper = bpy.data.meshes.new("UpperRackMesh")
bm_upper.to_mesh(mesh_upper)
bm_upper.free()

obj_upper_rack = bpy.data.objects.new("Upper_Dish_Rack", mesh_upper)
obj_upper_rack.data.materials.append(mat_wire_rack)
obj_upper_rack.location = (0, -0.01, 0.52)
bpy.context.collection.objects.link(obj_upper_rack)

# -------------------------------------------------------------------------
# 7. SHADING & FINAL SELECTION
# -------------------------------------------------------------------------
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True

bpy.ops.object.select_all(action='DESELECT')
counter.select_set(True)
bpy.context.view_layer.objects.active = counter
