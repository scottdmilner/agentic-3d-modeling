import bpy
import math

def clear_scene():
    """Clear existing objects from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    """Create PBR materials for frame, glass, treads, and hardware."""
    # 1. Dark Maroon / Purple Metallic Frame Material
    mat_frame = bpy.data.materials.new(name="Mat_DarkMaroonFrame")
    mat_frame.use_nodes = True
    nodes_f = mat_frame.node_tree.nodes
    bsdf_f = nodes_f.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs["Base Color"].default_value = (0.15, 0.018, 0.045, 1.0)
        bsdf_f.inputs["Metallic"].default_value = 0.85
        bsdf_f.inputs["Roughness"].default_value = 0.22

    # 2. Semi-transparent Brownish-Grey Glass Railing Material
    mat_glass = bpy.data.materials.new(name="Mat_BrownishGreyGlass")
    mat_glass.use_nodes = True
    nodes_g = mat_glass.node_tree.nodes
    bsdf_g = nodes_g.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs["Base Color"].default_value = (0.32, 0.26, 0.22, 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.04
        if "IOR" in bsdf_g.inputs:
            bsdf_g.inputs["IOR"].default_value = 1.52
        if "Transmission Weight" in bsdf_g.inputs:
            bsdf_g.inputs["Transmission Weight"].default_value = 0.85
        elif "Transmission" in bsdf_g.inputs:
            bsdf_g.inputs["Transmission"].default_value = 0.85
        if "Alpha" in bsdf_g.inputs:
            bsdf_g.inputs["Alpha"].default_value = 0.65

    # 3. Dark Architectural Tread Material
    mat_tread = bpy.data.materials.new(name="Mat_DarkTread")
    mat_tread.use_nodes = True
    nodes_t = mat_tread.node_tree.nodes
    bsdf_t = nodes_t.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.05, 0.03, 0.04, 1.0)
        bsdf_t.inputs["Metallic"].default_value = 0.1
        bsdf_t.inputs["Roughness"].default_value = 0.35

    # 4. Metallic Hardware / Clamps Material
    mat_hardware = bpy.data.materials.new(name="Mat_Hardware")
    mat_hardware.use_nodes = True
    nodes_h = mat_hardware.node_tree.nodes
    bsdf_h = nodes_h.get("Principled BSDF")
    if bsdf_h:
        bsdf_h.inputs["Base Color"].default_value = (0.22, 0.03, 0.06, 1.0)
        bsdf_h.inputs["Metallic"].default_value = 0.92
        bsdf_h.inputs["Roughness"].default_value = 0.18

    return mat_frame, mat_glass, mat_tread, mat_hardware

def add_bevel_modifier(obj, width=0.003, segments=2):
    """Apply bevel modifier for smooth bevelled edges."""
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'

def add_cube(name, location, scale, rotation=(0, 0, 0), material=None, bevel_width=0.003):
    """Helper to create transformed box geometry."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if material:
        obj.data.materials.append(material)
    if bevel_width > 0:
        add_bevel_modifier(obj, width=bevel_width)
    return obj

def add_cylinder(name, location, radius, depth, rotation=(0, 0, 0), material=None, bevel_width=0.001):
    """Helper to create transformed cylinder geometry."""
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location, rotation=rotation, vertices=32)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    if bevel_width > 0:
        add_bevel_modifier(obj, width=bevel_width)
    return obj

def create_glass_panel(name, p_start_x, p_end_x, p_start_z, p_end_z, glass_height, thickness, y_pos, material):
    """Create angled extruded glass panel with precise thickness."""
    verts = [
        (p_start_x, y_pos - thickness / 2.0, p_start_z),
        (p_end_x,   y_pos - thickness / 2.0, p_end_z),
        (p_end_x,   y_pos - thickness / 2.0, p_end_z + glass_height),
        (p_start_x, y_pos - thickness / 2.0, p_start_z + glass_height),
        (p_start_x, y_pos + thickness / 2.0, p_start_z),
        (p_end_x,   y_pos + thickness / 2.0, p_end_z),
        (p_end_x,   y_pos + thickness / 2.0, p_end_z + glass_height),
        (p_start_x, y_pos + thickness / 2.0, p_start_z + glass_height),
    ]
    faces = [
        (0, 1, 2, 3),  # Front
        (7, 6, 5, 4),  # Back
        (0, 4, 5, 1),  # Bottom
        (1, 5, 6, 2),  # Right
        (2, 6, 7, 3),  # Top
        (3, 7, 4, 0)   # Left
    ]
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    add_bevel_modifier(obj, width=0.002, segments=2)
    return obj

def build_staircase():
    clear_scene()
    mat_frame, mat_glass, mat_tread, mat_hardware = create_materials()

    # Parametric Dimensions
    num_steps = 14
    step_width = 1.2        # Width of treads (Y axis)
    step_depth = 0.28       # Depth of each tread (X axis)
    step_height = 0.175     # Height of each riser (Z axis)
    tread_thickness = 0.045
    
    stringer_width = 0.06
    stringer_depth = 0.24
    
    total_run = num_steps * step_depth
    total_rise = num_steps * step_height
    slope_angle = math.atan2(total_rise, total_run)

    # 1. TREADS AND FRAME MOUNTING BRACKETS
    for i in range(num_steps):
        x_center = i * step_depth + (step_depth / 2.0)
        z_tread = i * step_height + step_height - (tread_thickness / 2.0)
        
        # Main Tread Step
        add_cube(
            name=f"Stair_Tread_{i+1:02d}",
            location=(x_center, 0, z_tread),
            scale=(step_depth + 0.015, step_width, tread_thickness),
            material=mat_tread,
            bevel_width=0.004
        )
        
        # Metal Support Plate Under Tread (Dark Maroon Structural Steel Frame)
        add_cube(
            name=f"Tread_Support_{i+1:02d}",
            location=(x_center, 0, z_tread - (tread_thickness / 2.0) - 0.008),
            scale=(step_depth * 0.72, step_width - 0.08, 0.016),
            material=mat_frame,
            bevel_width=0.002
        )

    # 2. STRUCTURAL SIDE STRINGERS (DARK MAROON FRAME)
    stringer_length = math.sqrt(total_run**2 + total_rise**2) + (step_depth * 1.1)
    
    for side in [-1, 1]:
        side_name = 'L' if side < 0 else 'R'
        y_pos = side * (step_width / 2.0 + stringer_width / 2.0)
        
        center_x = total_run / 2.0
        center_z = (total_rise / 2.0) - 0.07

        # Main Slanted Beam Stringer
        add_cube(
            name=f"Stringer_{side_name}",
            location=(center_x, y_pos, center_z),
            scale=(stringer_length, stringer_width, stringer_depth),
            rotation=(0, -slope_angle, 0),
            material=mat_frame,
            bevel_width=0.006
        )

        # Bottom Frame Anchor Plate
        add_cube(
            name=f"Anchor_Bottom_{side_name}",
            location=(0.02, y_pos, 0.05),
            scale=(0.20, stringer_width * 1.4, 0.10),
            material=mat_frame,
            bevel_width=0.003
        )

        # Top Frame Anchor Plate
        add_cube(
            name=f"Anchor_Top_{side_name}",
            location=(total_run - 0.02, y_pos, total_rise + 0.05),
            scale=(0.20, stringer_width * 1.4, 0.10),
            material=mat_frame,
            bevel_width=0.003
        )

    # 3. BROWNISH-GREY GLASS PANEL RAILINGS
    glass_height = 0.95
    glass_thickness = 0.012
    glass_offset_y = (step_width / 2.0) + stringer_width + 0.02

    panel_count = 3
    run_per_panel = total_run / panel_count
    rise_per_panel = total_rise / panel_count

    for side in [-1, 1]:
        side_name = 'L' if side < 0 else 'R'
        y_pos = side * glass_offset_y
        
        for p in range(panel_count):
            p_start_x = p * run_per_panel - 0.015
            p_end_x = (p + 1) * run_per_panel + 0.015
            
            p_start_z = p * rise_per_panel + 0.12
            p_end_z = (p + 1) * rise_per_panel + 0.12

            create_glass_panel(
                name=f"GlassRailing_{side_name}_{p}",
                p_start_x=p_start_x,
                p_end_x=p_end_x,
                p_start_z=p_start_z,
                p_end_z=p_end_z,
                glass_height=glass_height,
                thickness=glass_thickness,
                y_pos=y_pos,
                material=mat_glass
            )

    # 4. GLASS MOUNTING HARDWARE (STANDOFF PINS / CLAMPS)
    clamp_steps = [1, 4, 7, 10, 13]
    for step_idx in clamp_steps:
        cx = step_idx * step_depth
        cz = step_idx * step_height + 0.08

        for side in [-1, 1]:
            side_name = 'L' if side < 0 else 'R'
            y_inner = side * (step_width / 2.0 + stringer_width / 2.0)
            y_outer = side * (glass_offset_y + (glass_thickness / 2.0))
            cy = (y_inner + y_outer) / 2.0
            pin_length = abs(y_outer - y_inner) + 0.02

            # Standoff Barrel Pin
            add_cylinder(
                name=f"Standoff_Barrel_{step_idx}_{side_name}",
                location=(cx, cy, cz),
                radius=0.018,
                depth=pin_length,
                rotation=(math.pi / 2.0, 0, 0),
                material=mat_hardware,
                bevel_width=0.001
            )

            # Outer Circular Mounting Cap on Exterior Glass Surface
            cap_y = side * (glass_offset_y + (glass_thickness * 0.9))
            add_cylinder(
                name=f"Standoff_Cap_{step_idx}_{side_name}",
                location=(cx, cap_y, cz),
                radius=0.026,
                depth=0.012,
                rotation=(math.pi / 2.0, 0, 0),
                material=mat_frame,
                bevel_width=0.001
            )

    # 5. HANDRAILS (TOP CAP CHANNEL ON GLASS PANELS)
    handrail_width = 0.038
    handrail_height = 0.045
    rail_len = math.sqrt(total_run**2 + total_rise**2) + 0.12

    for side in [-1, 1]:
        side_name = 'L' if side < 0 else 'R'
        y_pos = side * glass_offset_y

        center_x = total_run / 2.0
        center_z = (total_rise / 2.0) + glass_height + 0.11

        add_cube(
            name=f"Handrail_{side_name}",
            location=(center_x, y_pos, center_z),
            scale=(rail_len, handrail_width, handrail_height),
            rotation=(0, -slope_angle, 0),
            material=mat_frame,
            bevel_width=0.004
        )

build_staircase()