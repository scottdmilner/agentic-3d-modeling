import bpy
import bmesh
from mathutils import Vector, Euler
import math

def clear_scene():
    """Clear all existing objects and materials in the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(no_unlink=True)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_material(name, color, roughness=0.3, metallic=0.0):
    """Utility to create a simple Principled BSDF material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

def apply_bevel(obj, width=0.005, segments=3):
    """Apply a bevel modifier to an object for realistic soft edges."""
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)

def build_microwave():
    clear_scene()

    # Define Materials
    mat_brown_body = create_material("DarkBrown_Body", (0.10, 0.05, 0.03, 1.0), roughness=0.35, metallic=0.05)
    mat_navy_top = create_material("DarkNavy_Top", (0.015, 0.03, 0.08, 1.0), roughness=0.2, metallic=0.1)
    mat_dark_trim = create_material("Dark_Trim", (0.02, 0.02, 0.02, 1.0), roughness=0.4, metallic=0.1)
    mat_glass = create_material("Door_Glass", (0.01, 0.01, 0.015, 1.0), roughness=0.05, metallic=0.6)
    mat_metallic = create_material("Latch_Metal", (0.6, 0.62, 0.65, 1.0), roughness=0.25, metallic=0.9)
    mat_display = create_material("Digital_Display", (0.005, 0.015, 0.01, 1.0), roughness=0.1, metallic=0.8)
    mat_feet = create_material("Rubber_Feet", (0.02, 0.02, 0.02, 1.0), roughness=0.8, metallic=0.0)

    # -------------------------------------------------------------
    # 1. Main Cabinet (Dark Brown Body) - Wide & Low Profile
    # -------------------------------------------------------------
    # Dimensions: X=0.56m (wide), Y=0.38m (depth), Z=0.26m (low profile)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.13))
    main_body = bpy.context.active_object
    main_body.name = "Microwave_MainBody"
    main_body.scale = (0.56, 0.38, 0.26)
    bpy.ops.object.transform_apply(scale=True)
    main_body.data.materials.append(mat_brown_body)

    # Bevel cabinet edges
    apply_bevel(main_body, width=0.018, segments=5)
    bpy.ops.object.shade_smooth()

    # -------------------------------------------------------------
    # 2. Top Surface Panel (Smooth Dark Navy Blue)
    # -------------------------------------------------------------
    # Inset sheet on top of the cabinet
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.005, 0.261))
    top_panel = bpy.context.active_object
    top_panel.name = "Top_Panel_Navy"
    top_panel.scale = (0.545, 0.365, 0.006)
    bpy.ops.object.transform_apply(scale=True)
    top_panel.data.materials.append(mat_navy_top)
    apply_bevel(top_panel, width=0.003, segments=3)
    top_panel.parent = main_body

    # -------------------------------------------------------------
    # 3. Front Face Recess / Inner Frame
    # -------------------------------------------------------------
    # Front plate inset into the brown body
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.186, 0.128))
    front_plate = bpy.context.active_object
    front_plate.name = "Front_Plate"
    front_plate.scale = (0.53, 0.015, 0.235)
    bpy.ops.object.transform_apply(scale=True)
    front_plate.data.materials.append(mat_dark_trim)
    apply_bevel(front_plate, width=0.002, segments=2)
    front_plate.parent = main_body

    # -------------------------------------------------------------
    # 4. Front Lower Ventilation Slots
    # -------------------------------------------------------------
    # Vent Bar Housing along front lower edge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.191, 0.032))
    vent_housing = bpy.context.active_object
    vent_housing.name = "Vent_Housing"
    vent_housing.scale = (0.51, 0.01, 0.036)
    bpy.ops.object.transform_apply(scale=True)
    vent_housing.data.materials.append(mat_brown_body)
    vent_housing.parent = main_body

    # Generate procedural horizontal ventilation slots along lower edge
    num_slots = 16
    slot_width = 0.024
    slot_height = 0.005
    slot_depth = 0.012
    start_x = -0.22
    step_x = 0.0295

    for i in range(num_slots):
        sx = start_x + i * step_x
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -0.194, 0.032))
        slot = bpy.context.active_object
        slot.name = f"Vent_Slot_{i}"
        slot.scale = (slot_width, slot_depth, slot_height)
        bpy.ops.object.transform_apply(scale=True)
        slot.data.materials.append(mat_dark_trim)
        apply_bevel(slot, width=0.001, segments=2)
        slot.parent = vent_housing

    # -------------------------------------------------------------
    # 5. Microwave Door (Left/Center Portion)
    # -------------------------------------------------------------
    # Door outer frame
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.085, -0.192, 0.148))
    door_frame = bpy.context.active_object
    door_frame.name = "Door_Frame"
    door_frame.scale = (0.345, 0.018, 0.185)
    bpy.ops.object.transform_apply(scale=True)
    door_frame.data.materials.append(mat_brown_body)
    apply_bevel(door_frame, width=0.006, segments=3)
    door_frame.parent = main_body

    # Glass Window Center panel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.085, -0.196, 0.148))
    glass_window = bpy.context.active_object
    glass_window.name = "Door_Glass_Window"
    glass_window.scale = (0.28, 0.012, 0.135)
    bpy.ops.object.transform_apply(scale=True)
    glass_window.data.materials.append(mat_glass)
    apply_bevel(glass_window, width=0.002, segments=2)
    glass_window.parent = door_frame

    # Inner Glass Border / Trim
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.085, -0.194, 0.148))
    glass_trim = bpy.context.active_object
    glass_trim.name = "Door_Glass_Trim"
    glass_trim.scale = (0.295, 0.014, 0.15)
    bpy.ops.object.transform_apply(scale=True)
    glass_trim.data.materials.append(mat_dark_trim)
    glass_trim.parent = door_frame

    # -------------------------------------------------------------
    # 6. Control Panel (Right Portion)
    # -------------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.178, -0.192, 0.148))
    ctrl_panel = bpy.context.active_object
    ctrl_panel.name = "Control_Panel"
    ctrl_panel.scale = (0.15, 0.018, 0.185)
    bpy.ops.object.transform_apply(scale=True)
    ctrl_panel.data.materials.append(mat_brown_body)
    apply_bevel(ctrl_panel, width=0.004, segments=3)
    ctrl_panel.parent = main_body

    # Digital LED Screen
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.178, -0.197, 0.202))
    display_screen = bpy.context.active_object
    display_screen.name = "Digital_Display"
    display_screen.scale = (0.10, 0.01, 0.045)
    bpy.ops.object.transform_apply(scale=True)
    display_screen.data.materials.append(mat_display)
    apply_bevel(display_screen, width=0.0015, segments=2)
    display_screen.parent = ctrl_panel

    # Control Buttons Grid
    btn_rows = 3
    btn_cols = 2
    for r in range(btn_rows):
        for c in range(btn_cols):
            bx = 0.15 + c * 0.055
            bz = 0.145 - r * 0.028
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, -0.197, bz))
            btn = bpy.context.active_object
            btn.name = f"Button_{r}_{c}"
            btn.scale = (0.038, 0.008, 0.018)
            bpy.ops.object.transform_apply(scale=True)
            btn.data.materials.append(mat_dark_trim)
            apply_bevel(btn, width=0.001, segments=2)
            btn.parent = ctrl_panel

    # -------------------------------------------------------------
    # 7. Door Latch Detail (Right Side)
    # -------------------------------------------------------------
    # Mechanical Latch Housing on right side of the door/control interface
    latch_x = 0.092  # At seam between door and control panel
    
    # Latch Recess / Pocket Frame
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(latch_x + 0.005, -0.195, 0.148))
    latch_pocket = bpy.context.active_object
    latch_pocket.name = "Latch_Pocket"
    latch_pocket.scale = (0.014, 0.012, 0.065)
    bpy.ops.object.transform_apply(scale=True)
    latch_pocket.data.materials.append(mat_dark_trim)
    latch_pocket.parent = ctrl_panel

    # Metallic Latch Hook / Catch Mechanism
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(latch_x + 0.005, -0.198, 0.158))
    latch_hook = bpy.context.active_object
    latch_hook.name = "Latch_Hook_Upper"
    latch_hook.scale = (0.008, 0.01, 0.016)
    bpy.ops.object.transform_apply(scale=True)
    latch_hook.data.materials.append(mat_metallic)
    apply_bevel(latch_hook, width=0.001, segments=2)
    latch_hook.parent = latch_pocket

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(latch_x + 0.005, -0.198, 0.138))
    latch_hook_lower = bpy.context.active_object
    latch_hook_lower.name = "Latch_Hook_Lower"
    latch_hook_lower.scale = (0.008, 0.01, 0.016)
    bpy.ops.object.transform_apply(scale=True)
    latch_hook_lower.data.materials.append(mat_metallic)
    apply_bevel(latch_hook_lower, width=0.001, segments=2)
    latch_hook_lower.parent = latch_pocket

    # Door Release Button / Lever on Far Right Frame Edge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.246, -0.196, 0.078))
    release_btn = bpy.context.active_object
    release_btn.name = "Door_Release_Latch_Button"
    release_btn.scale = (0.016, 0.01, 0.045)
    bpy.ops.object.transform_apply(scale=True)
    release_btn.data.materials.append(mat_metallic)
    apply_bevel(release_btn, width=0.002, segments=2)
    release_btn.parent = ctrl_panel

    # -------------------------------------------------------------
    # 8. Bottom Feet
    # -------------------------------------------------------------
    foot_positions = [
        (-0.24, -0.14, 0.0),
        (0.24, -0.14, 0.0),
        (-0.24, 0.14, 0.0),
        (0.24, 0.14, 0.0)
    ]

    for idx, pos in enumerate(foot_positions):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.02,
            depth=0.016,
            location=(pos[0], pos[1], pos[2] + 0.008)
        )
        foot = bpy.context.active_object
        foot.name = f"Rubber_Foot_{idx}"
        foot.data.materials.append(mat_feet)
        apply_bevel(foot, width=0.002, segments=2)
        bpy.ops.object.shade_smooth()
        foot.parent = main_body

    # -------------------------------------------------------------
    # 9. Rear Ventilation & Power Cord Stub (Detailing)
    # -------------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.1, 0.193, 0.15))
    rear_vent = bpy.context.active_object
    rear_vent.name = "Rear_Vent_Bump"
    rear_vent.scale = (0.22, 0.012, 0.14)
    bpy.ops.object.transform_apply(scale=True)
    rear_vent.data.materials.append(mat_dark_trim)
    apply_bevel(rear_vent, width=0.002, segments=2)
    rear_vent.parent = main_body

    # Select main body to finish
    bpy.ops.object.select_all(action='DESELECT')
    main_body.select_set(True)
    bpy.context.view_layer.objects.active = main_body

build_microwave()
