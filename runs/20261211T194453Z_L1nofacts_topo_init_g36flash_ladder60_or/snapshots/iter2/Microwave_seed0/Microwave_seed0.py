import bpy
import math

def clear_scene():
    """Clear all existing objects, meshes, and materials in the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_material(name, color, roughness=0.3, metallic=0.0):
    """Utility to create a standard Principled BSDF material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

def create_box(name, location, scale, material=None, bevel_width=0.0, bevel_segments=2):
    """Helper function to create a scaled box with optional bevel and material."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    
    if material:
        obj.data.materials.append(material)
        
    if bevel_width > 0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_width
        mod.segments = bevel_segments
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(30)
        
    return obj

def create_cylinder(name, location, radius, depth, material=None, bevel_width=0.0):
    """Helper function to create a cylinder with optional bevel and material."""
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=radius,
        depth=depth,
        location=location
    )
    obj = bpy.context.active_object
    obj.name = name
    
    if material:
        obj.data.materials.append(material)
        
    if bevel_width > 0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_width
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(30)
        
    return obj

def build_microwave():
    clear_scene()

    # Materials Setup
    mat_brown_body = create_material("DarkBrown_Body", (0.12, 0.06, 0.035, 1.0), roughness=0.35, metallic=0.05)
    mat_navy_top = create_material("DarkNavy_Top", (0.01, 0.025, 0.07, 1.0), roughness=0.2, metallic=0.1)
    mat_dark_trim = create_material("Dark_Trim", (0.02, 0.02, 0.025, 1.0), roughness=0.4, metallic=0.1)
    mat_glass = create_material("Door_Glass", (0.01, 0.012, 0.018, 1.0), roughness=0.05, metallic=0.7)
    mat_metallic = create_material("Latch_Metal", (0.6, 0.62, 0.65, 1.0), roughness=0.25, metallic=0.9)
    mat_display = create_material("Digital_Display", (0.005, 0.02, 0.01, 1.0), roughness=0.1, metallic=0.8)
    mat_feet = create_material("Rubber_Feet", (0.02, 0.02, 0.02, 1.0), roughness=0.8, metallic=0.0)

    # 1. Main Cabinet (Wide & Low-Profile Dark Brown Body)
    main_body = create_box(
        name="Microwave_MainBody",
        location=(0, 0, 0.12),
        scale=(0.58, 0.38, 0.24),
        material=mat_brown_body,
        bevel_width=0.016,
        bevel_segments=4
    )
    
    bpy.ops.object.select_all(action='DESELECT')
    main_body.select_set(True)
    bpy.context.view_layer.objects.active = main_body
    bpy.ops.object.shade_smooth()

    # 2. Top Surface Panel (Smooth Dark Navy Blue)
    create_box(
        name="Top_Panel_Navy",
        location=(0, 0.001, 0.242),
        scale=(0.565, 0.365, 0.008),
        material=mat_navy_top,
        bevel_width=0.003,
        bevel_segments=2
    )

    # 3. Front Face Recess / Inner Frame
    create_box(
        name="Front_Plate",
        location=(0, -0.186, 0.118),
        scale=(0.55, 0.015, 0.215),
        material=mat_dark_trim,
        bevel_width=0.002,
        bevel_segments=2
    )

    # 4. Front Lower Edge Ventilation Slots
    create_box(
        name="Vent_Housing",
        location=(0, -0.191, 0.028),
        scale=(0.53, 0.01, 0.032),
        material=mat_brown_body,
        bevel_width=0.001,
        bevel_segments=2
    )

    num_slots = 18
    slot_w = 0.022
    slot_h = 0.004
    slot_d = 0.012
    start_x = -0.235
    step_x = 0.0275

    for i in range(num_slots):
        sx = start_x + i * step_x
        create_box(
            name=f"Vent_Slot_{i}",
            location=(sx, -0.194, 0.028),
            scale=(slot_w, slot_d, slot_h),
            material=mat_dark_trim,
            bevel_width=0.0008,
            bevel_segments=2
        )

    # 5. Microwave Door (Left & Center Portion)
    create_box(
        name="Door_Frame",
        location=(-0.088, -0.192, 0.136),
        scale=(0.355, 0.018, 0.172),
        material=mat_brown_body,
        bevel_width=0.005,
        bevel_segments=2
    )

    # Outer Glass Window Frame Trim
    create_box(
        name="Door_Glass_Trim",
        location=(-0.088, -0.194, 0.136),
        scale=(0.305, 0.014, 0.14),
        material=mat_dark_trim,
        bevel_width=0.001,
        bevel_segments=2
    )

    # Glass Window Center
    create_box(
        name="Door_Glass_Window",
        location=(-0.088, -0.196, 0.136),
        scale=(0.29, 0.012, 0.125),
        material=mat_glass,
        bevel_width=0.002,
        bevel_segments=2
    )

    # 6. Control Panel (Right Side)
    create_box(
        name="Control_Panel",
        location=(0.185, -0.192, 0.136),
        scale=(0.16, 0.018, 0.172),
        material=mat_brown_body,
        bevel_width=0.004,
        bevel_segments=2
    )

    # Digital Display Screen
    create_box(
        name="Digital_Display",
        location=(0.185, -0.197, 0.186),
        scale=(0.11, 0.01, 0.04),
        material=mat_display,
        bevel_width=0.0015,
        bevel_segments=2
    )

    # Control Buttons Grid
    for r in range(3):
        for c in range(2):
            bx = 0.155 + c * 0.06
            bz = 0.136 - r * 0.026
            create_box(
                name=f"Button_{r}_{c}",
                location=(bx, -0.197, bz),
                scale=(0.042, 0.008, 0.016),
                material=mat_dark_trim,
                bevel_width=0.001,
                bevel_segments=2
            )

    # 7. Door Latch Detail (Right Side Latch & Release Mechanism)
    latch_x = 0.094

    create_box(
        name="Latch_Pocket",
        location=(latch_x, -0.195, 0.136),
        scale=(0.012, 0.012, 0.06),
        material=mat_dark_trim
    )

    create_box(
        name="Latch_Hook_Upper",
        location=(latch_x, -0.198, 0.148),
        scale=(0.008, 0.01, 0.014),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )

    create_box(
        name="Latch_Hook_Lower",
        location=(latch_x, -0.198, 0.124),
        scale=(0.008, 0.01, 0.014),
        material=mat_metallic,
        bevel_width=0.001,
        bevel_segments=2
    )

    create_box(
        name="Door_Release_Latch_Button",
        location=(0.22, -0.197, 0.068),
        scale=(0.048, 0.01, 0.022),
        material=mat_metallic,
        bevel_width=0.0015,
        bevel_segments=2
    )

    # 8. Bottom Rubber Feet
    foot_positions = [
        (-0.25, -0.14, 0.008),
        (0.25, -0.14, 0.008),
        (-0.25, 0.14, 0.008),
        (0.25, 0.14, 0.008)
    ]

    for idx, pos in enumerate(foot_positions):
        foot = create_cylinder(
            name=f"Rubber_Foot_{idx}",
            location=pos,
            radius=0.022,
            depth=0.016,
            material=mat_feet,
            bevel_width=0.002
        )
        bpy.ops.object.select_all(action='DESELECT')
        foot.select_set(True)
        bpy.context.view_layer.objects.active = foot
        bpy.ops.object.shade_smooth()

    # Reset active object back to main cabinet
    bpy.ops.object.select_all(action='DESELECT')
    main_body.select_set(True)
    bpy.context.view_layer.objects.active = main_body

build_microwave()