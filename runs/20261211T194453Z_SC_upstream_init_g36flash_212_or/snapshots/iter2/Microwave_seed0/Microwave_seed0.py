import bpy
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

def create_material(name, color, roughness=0.5, metallic=0.0, specular=0.1):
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

    # Materials tuned for dark values under Blender AgX tone mapping
    mat_brown_body = create_material("DarkBrown_Body", (0.005, 0.002, 0.001, 1.0), roughness=0.55, specular=0.08)
    mat_navy_top = create_material("DarkNavy_Top", (0.0005, 0.0018, 0.008, 1.0), roughness=0.45, specular=0.1)
    mat_dark_trim = create_material("Dark_Trim", (0.001, 0.001, 0.001, 1.0), roughness=0.6, specular=0.05)
    mat_glass = create_material("Door_Glass", (0.001, 0.002, 0.004, 1.0), roughness=0.1, metallic=0.2, specular=0.6)
    mat_metallic = create_material("Latch_Metal", (0.35, 0.35, 0.38, 1.0), roughness=0.25, metallic=0.85)
    mat_display = create_material("Digital_Display", (0.001, 0.008, 0.003, 1.0), roughness=0.2, metallic=0.3)
    mat_black_slot = create_material("Black_Slot", (0.0002, 0.0002, 0.0002, 1.0), roughness=0.9, specular=0.02)
    mat_feet = create_material("Rubber_Feet", (0.001, 0.001, 0.001, 1.0), roughness=0.8, specular=0.05)

    # 1. Main Cabinet Body (Wide, Low-Profile Dark Brown Rectangular Body with Rounded Corners)
    main_body = create_box(
        name="Microwave_MainBody",
        location=(0, 0, 0.11),
        scale=(0.60, 0.38, 0.21),
        material=mat_brown_body,
        bevel_width=0.016,
        bevel_segments=4
    )

    # 2. Smooth Dark Navy Blue Top Surface
    top_panel = create_box(
        name="Top_Panel_Navy",
        location=(0, 0, 0.216),
        scale=(0.592, 0.372, 0.006),
        material=mat_navy_top,
        bevel_width=0.003,
        bevel_segments=3
    )
    top_panel.parent = main_body

    # 3. Front Face Frame
    front_frame = create_box(
        name="Front_Frame",
        location=(0, -0.186, 0.108),
        scale=(0.57, 0.01, 0.19),
        material=mat_brown_body,
        bevel_width=0.002,
        bevel_segments=2
    )
    front_frame.parent = main_body

    # 4. Microwave Door Frame & Glass
    door_frame = create_box(
        name="Door_Frame",
        location=(-0.085, -0.191, 0.122),
        scale=(0.37, 0.012, 0.15),
        material=mat_brown_body,
        bevel_width=0.003,
        bevel_segments=3
    )
    door_frame.parent = main_body

    glass_window = create_box(
        name="Door_Glass_Window",
        location=(-0.085, -0.195, 0.122),
        scale=(0.32, 0.006, 0.12),
        material=mat_glass,
        bevel_width=0.002,
        bevel_segments=2
    )
    glass_window.parent = door_frame

    # 5. Control Panel
    ctrl_panel = create_box(
        name="Control_Panel",
        location=(0.185, -0.191, 0.122),
        scale=(0.15, 0.012, 0.15),
        material=mat_brown_body,
        bevel_width=0.003,
        bevel_segments=3
    )
    ctrl_panel.parent = main_body

    display_screen = create_box(
        name="Digital_Display",
        location=(0.185, -0.195, 0.165),
        scale=(0.11, 0.006, 0.032),
        material=mat_display,
        bevel_width=0.001,
        bevel_segments=2
    )
    display_screen.parent = ctrl_panel

    for r in range(3):
        for c in range(2):
            bx = 0.162 + c * 0.046
            bz = 0.122 - r * 0.022
            btn = create_box(
                name=f"Button_{r}_{c}",
                location=(bx, -0.195, bz),
                scale=(0.036, 0.006, 0.014),
                material=mat_dark_trim,
                bevel_width=0.001,
                bevel_segments=2
            )
            btn.parent = ctrl_panel

    # 6. Door Latch Detail (Right Side of Door)
    latch_base = create_box(
        name="Latch_Base",
        location=(0.102, -0.192, 0.122),
        scale=(0.006, 0.008, 0.05),
        material=mat_dark_trim
    )
    latch_base.parent = main_body

    latch_pin_top = create_box(
        name="Latch_Pin_Top",
        location=(0.102, -0.194, 0.136),
        scale=(0.005, 0.006, 0.01),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )
    latch_pin_top.parent = latch_base

    latch_pin_bot = create_box(
        name="Latch_Pin_Bot",
        location=(0.102, -0.194, 0.108),
        scale=(0.005, 0.006, 0.01),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )
    latch_pin_bot.parent = latch_base

    # 7. Front Lower Edge Recessed Ventilation Slots
    vent_recess = create_box(
        name="Vent_Recess_Panel",
        location=(0, -0.188, 0.028),
        scale=(0.54, 0.006, 0.02),
        material=mat_dark_trim
    )
    vent_recess.parent = main_body

    num_slots = 22
    start_x = -0.245
    step_x = 0.0233
    for i in range(num_slots):
        sx = start_x + i * step_x
        slot = create_box(
            name=f"Vent_Slot_{i}",
            location=(sx, -0.190, 0.028),
            scale=(0.008, 0.003, 0.014),
            material=mat_black_slot
        )
        slot.parent = vent_recess

    # 8. Bottom Rubber Feet
    foot_positions = [
        (-0.25, -0.14, 0.0),
        (0.25, -0.14, 0.0),
        (-0.25, 0.14, 0.0),
        (0.25, 0.14, 0.0)
    ]
    for idx, pos in enumerate(foot_positions):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.018,
            depth=0.01,
            location=(pos[0], pos[1], pos[2] + 0.005)
        )
        foot = bpy.context.active_object
        foot.name = f"Rubber_Foot_{idx}"
        foot.data.materials.append(mat_feet)
        foot.parent = main_body

    bpy.ops.object.select_all(action='DESELECT')
    main_body.select_set(True)
    bpy.context.view_layer.objects.active = main_body

build_microwave()