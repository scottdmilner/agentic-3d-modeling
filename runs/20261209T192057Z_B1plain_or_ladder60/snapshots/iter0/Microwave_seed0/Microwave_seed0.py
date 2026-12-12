import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)

def create_microwave_model():
    clear_scene()

    # Materials setup
    mat_brown = bpy.data.materials.new(name="DarkBrown_Body")
    mat_brown.use_nodes = True
    bsdf = mat_brown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.11, 0.06, 0.035, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35

    mat_navy = bpy.data.materials.new(name="DarkNavy_Top")
    mat_navy.use_nodes = True
    bsdf = mat_navy.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.015, 0.04, 0.12, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.18

    mat_black = bpy.data.materials.new(name="Black_Plastic")
    mat_black.use_nodes = True
    bsdf = mat_black.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.03, 0.03, 0.03, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.45

    mat_glass = bpy.data.materials.new(name="Dark_Glass")
    mat_glass.use_nodes = True
    bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.025, 0.03, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.05
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = 0.65
        elif 'Transmission' in bsdf.inputs:
            bsdf.inputs['Transmission'].default_value = 0.65

    mat_chrome = bpy.data.materials.new(name="Chrome_Metal")
    mat_chrome.use_nodes = True
    bsdf = mat_chrome.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.75, 0.75, 0.78, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.92
        bsdf.inputs['Roughness'].default_value = 0.2

    mat_display = bpy.data.materials.new(name="LED_Display")
    mat_display.use_nodes = True
    bsdf = mat_display.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.20, 0.15, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.1
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (0.05, 0.35, 0.25, 1.0)
            bsdf.inputs['Emission Strength'].default_value = 2.0

    def set_active(obj):
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)

    def create_box(name, loc, size, bevel=0.01, segments=3, mat=None):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = Vector(size)
        set_active(obj)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if bevel > 0:
            mod = obj.modifiers.new(name="Bevel", type='BEVEL')
            mod.width = bevel
            mod.segments = segments
            bpy.ops.object.modifier_apply(modifier=mod.name)
        if mat:
            obj.data.materials.append(mat)
        return obj

    # Root empty container
    root = bpy.data.objects.new("Microwave_Oven", None)
    bpy.context.scene.collection.objects.link(root)

    # 1. Main Wide Low-Profile Body (Dark Brown with Rounded Corners)
    main_body = create_box("Main_Body", (0, 0, 0), (0.54, 0.38, 0.26), bevel=0.02, segments=5, mat=mat_brown)
    main_body.parent = root

    # 2. Smooth Dark Navy Blue Top Surface Panel
    top_panel = create_box("Top_Navy_Surface", (0, 0.005, 0.131), (0.526, 0.366, 0.008), bevel=0.004, segments=3, mat=mat_navy)
    top_panel.parent = root

    # 3. Front Lower Ventilation Slots Array
    apron = create_box("Front_Lower_Apron", (0, -0.186, -0.108), (0.52, 0.012, 0.036), bevel=0.002, segments=2, mat=mat_black)
    apron.parent = root

    num_slots = 18
    slot_start_x = -0.21
    slot_end_x = 0.21
    slot_step = (slot_end_x - slot_start_x) / (num_slots - 1)
    for i in range(num_slots):
        sx = slot_start_x + i * slot_step
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -0.191, -0.108))
        slot_obj = bpy.context.active_object
        slot_obj.name = f"Vent_Slot_{i}"
        slot_obj.scale = Vector((0.016, 0.004, 0.018))
        slot_obj.rotation_euler = Euler((math.radians(-25), 0, 0), 'XYZ')
        set_active(slot_obj)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        slot_obj.data.materials.append(mat_black)
        slot_obj.parent = root

    # 4. Front Inner Frame Accent
    front_frame = create_box("Front_Frame", (0, -0.182, 0.018), (0.52, 0.01, 0.21), bevel=0.002, segments=2, mat=mat_black)
    front_frame.parent = root

    # 5. Door Assembly (Left Front Face)
    door_main = create_box("Door_Outer", (-0.082, -0.192, 0.018), (0.345, 0.016, 0.205), bevel=0.008, segments=4, mat=mat_brown)
    door_main.parent = root

    door_border = create_box("Door_Border", (-0.082, -0.198, 0.018), (0.335, 0.006, 0.195), bevel=0.003, segments=3, mat=mat_black)
    door_border.parent = root

    glass_window = create_box("Door_Glass_Window", (-0.105, -0.200, 0.018), (0.26, 0.004, 0.155), bevel=0.002, segments=2, mat=mat_glass)
    glass_window.parent = root

    # Door Handle
    handle_bar = create_box("Door_Handle_Bar", (0.072, -0.218, 0.018), (0.014, 0.016, 0.14), bevel=0.003, segments=3, mat=mat_chrome)
    handle_bar.parent = root

    mount_top = create_box("Handle_Mount_Top", (0.072, -0.206, 0.075), (0.014, 0.016, 0.012), bevel=0.001, segments=2, mat=mat_black)
    mount_top.parent = root
    mount_bot = create_box("Handle_Mount_Bottom", (0.072, -0.206, -0.039), (0.014, 0.016, 0.012), bevel=0.001, segments=2, mat=mat_black)
    mount_bot.parent = root

    # 6. Door Latch Detail (Right side of door / frame interface)
    latch_base = create_box("Door_Latch_Housing", (0.092, -0.186, 0.018), (0.012, 0.016, 0.11), bevel=0.002, segments=2, mat=mat_black)
    latch_base.parent = root

    hook_top = create_box("Latch_Hook_Upper", (0.093, -0.180, 0.05), (0.008, 0.018, 0.014), bevel=0.001, segments=2, mat=mat_chrome)
    hook_top.parent = root

    hook_bot = create_box("Latch_Hook_Lower", (0.093, -0.180, -0.014), (0.008, 0.018, 0.014), bevel=0.001, segments=2, mat=mat_chrome)
    hook_bot.parent = root

    catch_top = create_box("Latch_Catch_Upper", (0.100, -0.184, 0.05), (0.006, 0.012, 0.018), bevel=0.001, segments=2, mat=mat_black)
    catch_top.parent = root

    catch_bot = create_box("Latch_Catch_Lower", (0.100, -0.184, -0.014), (0.006, 0.012, 0.018), bevel=0.001, segments=2, mat=mat_black)
    catch_bot.parent = root

    latch_btn = create_box("Latch_Release_Button", (0.094, -0.201, -0.065), (0.012, 0.006, 0.022), bevel=0.001, segments=2, mat=mat_chrome)
    latch_btn.parent = root

    # 7. Control Panel Assembly (Right Front Face)
    cp_face = create_box("Control_Panel_Face", (0.185, -0.192, 0.018), (0.14, 0.016, 0.205), bevel=0.006, segments=3, mat=mat_black)
    cp_face.parent = root

    screen_bezel = create_box("Display_Bezel", (0.185, -0.200, 0.08), (0.11, 0.004, 0.048), bevel=0.002, segments=2, mat=mat_black)
    screen_bezel.parent = root

    screen_glass = create_box("Display_Screen", (0.185, -0.201, 0.08), (0.095, 0.003, 0.036), bevel=0.001, segments=2, mat=mat_display)
    screen_glass.parent = root

    btn_x_centers = [0.145, 0.185, 0.225]
    btn_z_centers = [0.03, 0.00, -0.03]
    for r, zc in enumerate(btn_z_centers):
        for c, xc in enumerate(btn_x_centers):
            btn = create_box(f"Keypad_Btn_{r}_{c}", (xc, -0.201, zc), (0.024, 0.004, 0.018), bevel=0.001, segments=2, mat=mat_black)
            btn.parent = root

    bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.012, location=(0.185, -0.202, -0.062))
    knob = bpy.context.active_object
    knob.name = "Control_Dial_Knob"
    knob.rotation_euler = Euler((math.radians(90), 0, 0), 'XYZ')
    set_active(knob)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    knob.data.materials.append(mat_chrome)
    knob.parent = root

    bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.004, location=(0.185, -0.207, -0.062))
    knob_cap = bpy.context.active_object
    knob_cap.name = "Control_Dial_Cap"
    knob_cap.rotation_euler = Euler((math.radians(90), 0, 0), 'XYZ')
    set_active(knob_cap)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    knob_cap.data.materials.append(mat_black)
    knob_cap.parent = root

    # 8. Side Ventilation Louvers (Right Side Panel)
    for v in range(7):
        vz = 0.04 - v * 0.015
        side_vent = create_box(f"Side_Vent_{v}", (0.271, 0.04, vz), (0.005, 0.08, 0.006), bevel=0.001, segments=1, mat=mat_black)
        side_vent.parent = root

    # 9. Base Rubber Feet
    feet_coords = [
        (-0.22, 0.14, -0.138),
        (0.22, 0.14, -0.138),
        (-0.22, -0.13, -0.138),
        (0.22, -0.13, -0.138)
    ]
    for idx, (fx, fy, fz) in enumerate(feet_coords):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.016, location=(fx, fy, fz))
        foot = bpy.context.active_object
        foot.name = f"Foot_{idx}"
        set_active(foot)
        foot.data.materials.append(mat_black)
        foot.parent = root

    # 10. Camera Setup for Three-Quarter Top-Down View
    cam_data = bpy.data.cameras.new("ThreeQuarter_TopDown_Camera")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("ThreeQuarter_TopDown_Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    
    cam_obj.location = Vector((0.72, -0.85, 0.60))
    target = Vector((0.0, -0.04, 0.0))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj

create_microwave_model()
