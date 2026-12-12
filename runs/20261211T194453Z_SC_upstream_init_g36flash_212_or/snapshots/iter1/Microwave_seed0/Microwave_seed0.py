import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_material(name, color, roughness=0.4, metallic=0.0, specular=0.2):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = specular
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = specular
    return mat

def create_box(name, location, scale, material=None, bevel_width=0.0, bevel_segments=3):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    
    if material:
        obj.data.materials.append(material)
        
    if bevel_width > 0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_width
        mod.segments = bevel_segments
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(30)
        
    return obj

def build_microwave():
    clear_scene()

    # Materials adjusted with low linear RGB values for accurate dark brown & dark navy look
    mat_brown_body = create_material("DarkBrown_Body", (0.025, 0.012, 0.005, 1.0), roughness=0.45, specular=0.15)
    mat_navy_top = create_material("DarkNavy_Top", (0.003, 0.008, 0.035, 1.0), roughness=0.3, specular=0.25)
    mat_dark_trim = create_material("Dark_Trim", (0.008, 0.008, 0.008, 1.0), roughness=0.5, specular=0.1)
    mat_glass = create_material("Door_Glass", (0.004, 0.006, 0.01, 1.0), roughness=0.1, metallic=0.2, specular=0.8)
    mat_metallic = create_material("Latch_Metal", (0.5, 0.5, 0.52, 1.0), roughness=0.2, metallic=0.9)
    mat_display = create_material("Digital_Display", (0.002, 0.015, 0.005, 1.0), roughness=0.2, metallic=0.5)
    mat_black_slot = create_material("Black_Slot", (0.001, 0.001, 0.001, 1.0), roughness=0.9, specular=0.05)
    mat_feet = create_material("Rubber_Feet", (0.008, 0.008, 0.008, 1.0), roughness=0.8, specular=0.1)

    # 1. Main Cabinet Body (Wide & Low-Profile Dark Brown Body)
    main_body = create_box(
        name="Microwave_MainBody",
        location=(0, 0, 0.11),
        scale=(0.60, 0.38, 0.22),
        material=mat_brown_body,
        bevel_width=0.018,
        bevel_segments=5
    )
    
    bpy.ops.object.select_all(action='DESELECT')
    main_body.select_set(True)
    bpy.context.view_layer.objects.active = main_body
    bpy.ops.object.shade_smooth()

    # 2. Top Surface Panel (Smooth Dark Navy Blue)
    top_panel = create_box(
        name="Top_Panel_Navy",
        location=(0, 0, 0.222),
        scale=(0.585, 0.365, 0.008),
        material=mat_navy_top,
        bevel_width=0.003,
        bevel_segments=3
    )
    top_panel.parent = main_body

    # 3. Front Face Frame
    front_plate = create_box(
        name="Front_Plate",
        location=(0, -0.186, 0.108),
        scale=(0.57, 0.012, 0.195),
        material=mat_brown_body,
        bevel_width=0.003,
        bevel_segments=2
    )
    front_plate.parent = main_body

    # 4. Front Lower Edge Ventilation Slots
    num_slots = 20
    slot_w = 0.018
    slot_h = 0.005
    slot_d = 0.015
    start_x = -0.24
    step_x = 0.025

    for i in range(num_slots):
        sx = start_x + i * step_x
        slot = create_box(
            name=f"Vent_Slot_{i}",
            location=(sx, -0.191, 0.022),
            scale=(slot_w, slot_d, slot_h),
            material=mat_black_slot,
            bevel_width=0.0005,
            bevel_segments=2
        )
        slot.parent = main_body

    # 5. Microwave Door (Left & Center Portion)
    door_frame = create_box(
        name="Door_Frame",
        location=(-0.08, -0.192, 0.125),
        scale=(0.38, 0.016, 0.155),
        material=mat_brown_body,
        bevel_width=0.004,
        bevel_segments=3
    )
    door_frame.parent = main_body

    glass_trim = create_box(
        name="Door_Glass_Trim",
        location=(-0.08, -0.195, 0.125),
        scale=(0.34, 0.012, 0.13),
        material=mat_dark_trim,
        bevel_width=0.001,
        bevel_segments=2
    )
    glass_trim.parent = door_frame

    glass_window = create_box(
        name="Door_Glass_Window",
        location=(-0.08, -0.197, 0.125),
        scale=(0.32, 0.010, 0.115),
        material=mat_glass,
        bevel_width=0.002,
        bevel_segments=2
    )
    glass_window.parent = door_frame

    # 6. Control Panel (Right Side)
    ctrl_panel = create_box(
        name="Control_Panel",
        location=(0.19, -0.192, 0.125),
        scale=(0.15, 0.016, 0.155),
        material=mat_brown_body,
        bevel_width=0.004,
        bevel_segments=3
    )
    ctrl_panel.parent = main_body

    display_screen = create_box(
        name="Digital_Display",
        location=(0.19, -0.197, 0.17),
        scale=(0.11, 0.008, 0.035),
        material=mat_display,
        bevel_width=0.001,
        bevel_segments=2
    )
    display_screen.parent = ctrl_panel

    for r in range(3):
        for c in range(2):
            bx = 0.165 + c * 0.05
            bz = 0.125 - r * 0.022
            btn = create_box(
                name=f"Button_{r}_{c}",
                location=(bx, -0.197, bz),
                scale=(0.038, 0.008, 0.014),
                material=mat_dark_trim,
                bevel_width=0.001,
                bevel_segments=2
            )
            btn.parent = ctrl_panel

    # 7. Door Latch Detail (Right Side Latch Mechanism)
    latch_x = 0.108
    latch_pocket = create_box(
        name="Latch_Pocket",
        location=(latch_x, -0.194, 0.125),
        scale=(0.012, 0.010, 0.06),
        material=mat_dark_trim
    )
    latch_pocket.parent = main_body

    latch_hook_top = create_box(
        name="Latch_Hook_Upper",
        location=(latch_x, -0.197, 0.138),
        scale=(0.008, 0.008, 0.012),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )
    latch_hook_top.parent = latch_pocket

    latch_hook_bot = create_box(
        name="Latch_Hook_Lower",
        location=(latch_x, -0.197, 0.112),
        scale=(0.008, 0.008, 0.012),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )
    latch_hook_bot.parent = latch_pocket

    release_btn = create_box(
        name="Door_Release_Latch_Button",
        location=(0.19, -0.197, 0.062),
        scale=(0.11, 0.008, 0.02),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )
    release_btn.parent = ctrl_panel

    # 8. Bottom Rubber Feet
    foot_positions = [
        (-0.25, -0.14, 0.0),
        (0.25, -0.14, 0.0),
        (-0.25, 0.14, 0.0),
        (0.25, 0.14, 0.0)
    ]

    for idx, pos in enumerate(foot_positions):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.02,
            depth=0.012,
            location=(pos[0], pos[1], pos[2] + 0.006)
        )
        foot = bpy.context.active_object
        foot.name = f"Rubber_Foot_{idx}"
        foot.data.materials.append(mat_feet)
        foot.parent = main_body

    bpy.ops.object.select_all(action='DESELECT')
    main_body.select_set(True)
    bpy.context.view_layer.objects.active = main_body

build_microwave()