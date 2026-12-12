import bpy
import math

# Clear existing scene objects completely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

def create_materials():
    materials = {}
    
    # 1. Dark Brown Body Cabinet Material
    mat_brown = bpy.data.materials.new(name="DarkBrownBody")
    mat_brown.use_nodes = True
    nodes = mat_brown.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.09, 0.045, 0.03, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.32
        bsdf.inputs['Metallic'].default_value = 0.02
    materials['brown'] = mat_brown
    
    # 2. Smooth Dark Glass Top Surface
    mat_glass_top = bpy.data.materials.new(name="DarkGlassTop")
    mat_glass_top.use_nodes = True
    nodes = mat_glass_top.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.015, 0.015, 0.02, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.04
        bsdf.inputs['Metallic'].default_value = 0.1
    materials['glass_top'] = mat_glass_top

    # 3. Front Door Tinted Dark Glass Panel
    mat_door_glass = bpy.data.materials.new(name="DoorDarkGlass")
    mat_door_glass.use_nodes = True
    nodes = mat_door_glass.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.012, 0.012, 0.015, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.06
        bsdf.inputs['Metallic'].default_value = 0.12
    materials['door_glass'] = mat_door_glass

    # 4. Metallic Chrome / Stainless Steel Handle & Accents
    mat_metal = bpy.data.materials.new(name="MetallicChrome")
    mat_metal.use_nodes = True
    nodes = mat_metal.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.87, 0.9, 1.0)
        bsdf.inputs['Metallic'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = 0.18
    materials['metal'] = mat_metal

    # 5. Black Rubber / Gasket / Feet
    mat_black = bpy.data.materials.new(name="BlackRubber")
    mat_black.use_nodes = True
    nodes = mat_black.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.55
    materials['black'] = mat_black

    return materials


def build_mini_fridge():
    mats = create_materials()

    def setup_obj(obj, mat):
        if mat:
            obj.data.materials.append(mat)
        return obj

    # ---------------------------------------------------------
    # 1. Main Cabinet Body (Dark Brown)
    # ---------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, 0.25))
    cabinet = bpy.context.active_object
    cabinet.name = "Fridge_Cabinet"
    cabinet.scale = (0.48, 0.46, 0.46)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(cabinet, mats['brown'])

    bevel_cab = cabinet.modifiers.new(name="Bevel", type='BEVEL')
    bevel_cab.width = 0.012
    bevel_cab.segments = 4
    bevel_cab.limit_method = 'ANGLE'
    bevel_cab.angle_limit = math.radians(60)

    # ---------------------------------------------------------
    # 2. Smooth Dark Glass Top Surface with Metallic Bezel Frame
    # ---------------------------------------------------------
    bezel_z = 0.485
    bezel_h = 0.014
    bezel_mat = mats['metal']
    
    # Left & Right bezel frame rim
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 0.233, 0.01, bezel_z))
        b_side = bpy.context.active_object
        b_side.name = "Top_Bezel_Side"
        b_side.scale = (0.014, 0.46, bezel_h)
        bpy.ops.object.transform_apply(scale=True)
        setup_obj(b_side, bezel_mat)
        bev = b_side.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2

    # Front & Rear bezel frame rim
    for y_pos in [-0.213, 0.233]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, bezel_z))
        b_end = bpy.context.active_object
        b_end.name = "Top_Bezel_End"
        b_end.scale = (0.452, 0.014, bezel_h)
        bpy.ops.object.transform_apply(scale=True)
        setup_obj(b_end, bezel_mat)
        bev = b_end.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2

    # Recessed Dark Glass Top Panel (inset cleanly inside bezel frame)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, bezel_z - 0.002))
    glass_top = bpy.context.active_object
    glass_top.name = "Glass_Top_Surface"
    glass_top.scale = (0.452, 0.432, 0.010)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(glass_top, mats['glass_top'])

    bevel_top = glass_top.modifiers.new(name="Bevel", type='BEVEL')
    bevel_top.width = 0.002
    bevel_top.segments = 2

    # ---------------------------------------------------------
    # 3. Front Door Assembly
    # ---------------------------------------------------------
    # Main door frame/base
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.228, 0.245))
    door_frame = bpy.context.active_object
    door_frame.name = "Door_Frame"
    door_frame.scale = (0.476, 0.026, 0.45)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(door_frame, mats['brown'])

    bevel_door = door_frame.modifiers.new(name="Bevel", type='BEVEL')
    bevel_door.width = 0.006
    bevel_door.segments = 3

    # Front glass panel overlay
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.2425, 0.245))
    door_glass_panel = bpy.context.active_object
    door_glass_panel.name = "Door_Front_Glass"
    door_glass_panel.scale = (0.472, 0.005, 0.446)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(door_glass_panel, mats['door_glass'])

    bevel_dg = door_glass_panel.modifiers.new(name="Bevel", type='BEVEL')
    bevel_dg.width = 0.002
    bevel_dg.segments = 2

    # Gasket seal behind door
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.213, 0.245))
    gasket = bpy.context.active_object
    gasket.name = "Door_Gasket"
    gasket.scale = (0.45, 0.008, 0.42)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(gasket, mats['black'])

    # ---------------------------------------------------------
    # 4. Vertical Metallic Door Handle (Right Side)
    # ---------------------------------------------------------
    handle_x = 0.195
    handle_y = -0.272
    handle_z = 0.245
    handle_height = 0.27
    handle_radius = 0.009

    # Vertical handle bar
    bpy.ops.mesh.primitive_cylinder_add(
        radius=handle_radius, 
        depth=handle_height, 
        vertices=24, 
        location=(handle_x, handle_y, handle_z)
    )
    handle_bar = bpy.context.active_object
    handle_bar.name = "Door_Handle_Bar"
    setup_obj(handle_bar, mats['metal'])

    # Handle end caps
    for cap_z in [handle_z + handle_height/2, handle_z - handle_height/2]:
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=handle_radius, 
            segments=16, 
            ring_count=8, 
            location=(handle_x, handle_y, cap_z)
        )
        cap = bpy.context.active_object
        cap.name = "Door_Handle_Cap"
        setup_obj(cap, mats['metal'])

    # Mounting brackets connecting handle bar to front door panel
    bracket_offsets = [0.085, -0.085]
    for z_off in bracket_offsets:
        # Extended bracket cylinder penetrating from inside door structure to handle center
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.007, 
            depth=0.036, 
            vertices=16, 
            location=(handle_x, -0.256, handle_z + z_off)
        )
        bracket = bpy.context.active_object
        bracket.name = "Door_Handle_Bracket"
        bracket.rotation_euler = (math.radians(90), 0, 0)
        setup_obj(bracket, mats['metal'])

        # Base mounting plate flush on front door panel
        bpy.ops.mesh.primitive_cube_add(
            size=1.0, 
            location=(handle_x, -0.244, handle_z + z_off)
        )
        m_base = bpy.context.active_object
        m_base.name = "Handle_Mount_Base"
        m_base.scale = (0.02, 0.004, 0.026)
        bpy.ops.object.transform_apply(scale=True)
        setup_obj(m_base, mats['metal'])

    # ---------------------------------------------------------
    # 5. Door Hinges (Left side)
    # ---------------------------------------------------------
    hinge_x = -0.22
    hinge_y = -0.225
    for hz in [0.462, 0.032]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hinge_x, hinge_y, hz))
        hinge_plate = bpy.context.active_object
        hinge_plate.name = "Door_Hinge_Plate"
        hinge_plate.scale = (0.024, 0.035, 0.008)
        bpy.ops.object.transform_apply(scale=True)
        setup_obj(hinge_plate, mats['metal'])

        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, 
            depth=0.014, 
            vertices=16, 
            location=(hinge_x + 0.005, hinge_y - 0.01, hz)
        )
        hinge_pin = bpy.context.active_object
        hinge_pin.name = "Door_Hinge_Pin"
        setup_obj(hinge_pin, mats['black'])

    # ---------------------------------------------------------
    # 6. Bottom Leveling Feet
    # ---------------------------------------------------------
    foot_positions = [
        ( 0.20, -0.19),
        (-0.20, -0.19),
        ( 0.20,  0.20),
        (-0.20,  0.20)
    ]
    for fx, fy in foot_positions:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.022, 
            depth=0.008, 
            vertices=20, 
            location=(fx, fy, 0.016)
        )
        f_base = bpy.context.active_object
        f_base.name = "Foot_Base"
        setup_obj(f_base, mats['metal'])

        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.018, 
            depth=0.012, 
            vertices=20, 
            location=(fx, fy, 0.006)
        )
        f_pad = bpy.context.active_object
        f_pad.name = "Foot_Pad"
        setup_obj(f_pad, mats['black'])

    # ---------------------------------------------------------
    # 7. Rear Ventilation Grill & Details
    # ---------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.236, 0.25))
    back_panel = bpy.context.active_object
    back_panel.name = "Back_Panel"
    back_panel.scale = (0.44, 0.006, 0.42)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(back_panel, mats['black'])

    # Rear ventilation louvers
    for i in range(7):
        rz = 0.07 + i * 0.016
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.24, rz))
        rib = bpy.context.active_object
        rib.name = "Vent_Rib"
        rib.scale = (0.36, 0.005, 0.005)
        bpy.ops.object.transform_apply(scale=True)
        setup_obj(rib, mats['black'])

    # Brand emblem on front glass top center
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.2455, 0.445))
    badge = bpy.context.active_object
    badge.name = "Brand_Badge"
    badge.scale = (0.05, 0.002, 0.008)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(badge, mats['metal'])

    # Set smooth shading on curved geometries
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            if any(k in obj.name for k in ["Handle", "Foot", "Pin", "Cap", "Bracket"]):
                for poly in obj.data.polygons:
                    poly.use_smooth = True

build_mini_fridge()