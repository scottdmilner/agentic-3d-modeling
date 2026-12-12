import bpy
import math

# Clear all existing objects and materials
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

def create_materials():
    mats = {}

    # 1. Dark Espresso / Dark Brown Body
    m_brown = bpy.data.materials.new(name="DarkBrownBody")
    m_brown.use_nodes = True
    bsdf = m_brown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        # Rich deep dark espresso brown
        bsdf.inputs['Base Color'].default_value = (0.015, 0.005, 0.002, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.3
    mats['brown'] = m_brown

    # 2. Smooth Dark Glass Top (Obsidian Glass)
    m_glass = bpy.data.materials.new(name="DarkGlassTop")
    m_glass.use_nodes = True
    bsdf = m_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.002, 0.002, 0.003, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.03
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.5
    mats['glass_top'] = m_glass

    # 3. Front Door Dark Tinted Glass
    m_door_glass = bpy.data.materials.new(name="DoorDarkGlass")
    m_door_glass.use_nodes = True
    bsdf = m_door_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.003, 0.003, 0.004, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.05
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.4
    mats['door_glass'] = m_door_glass

    # 4. Chrome Metallic Handle & Accents
    m_chrome = bpy.data.materials.new(name="ChromeMetal")
    m_chrome.use_nodes = True
    bsdf = m_chrome.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.85, 0.88, 1.0)
        bsdf.inputs['Metallic'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = 0.1
    mats['chrome'] = m_chrome

    # 5. Matte Black Plastic / Rubber
    m_black = bpy.data.materials.new(name="MatteBlack")
    m_black.use_nodes = True
    bsdf = m_black.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.5
    mats['black'] = m_black

    return mats

def build_mini_fridge():
    mats = create_materials()

    def assign_mat(obj, mat):
        if mat:
            if obj.data.materials:
                obj.data.materials[0] = mat
            else:
                obj.data.materials.append(mat)

    # Main Dimensions
    width = 0.48   # X
    depth = 0.46   # Y
    height = 0.48  # Z

    # 1. Main Cabinet (Dark Espresso Brown)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, height/2 + 0.015))
    cabinet = bpy.context.active_object
    cabinet.name = "Fridge_Cabinet"
    cabinet.scale = (width, depth, height)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(cabinet, mats['brown'])

    bev_cab = cabinet.modifiers.new(name="Bevel", type='BEVEL')
    bev_cab.width = 0.008
    bev_cab.segments = 3

    # 2. Smooth Dark Glass Top Surface
    glass_h = 0.012
    glass_z = height + 0.015 + glass_h/2
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, glass_z))
    glass_top = bpy.context.active_object
    glass_top.name = "Dark_Glass_Top"
    glass_top.scale = (width - 0.004, depth - 0.004, glass_h)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(glass_top, mats['glass_top'])

    bev_top = glass_top.modifiers.new(name="Bevel", type='BEVEL')
    bev_top.width = 0.002
    bev_top.segments = 2

    # Chrome metallic perimeter trim surrounding glass top
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, glass_z - 0.004))
    top_trim = bpy.context.active_object
    top_trim.name = "Glass_Top_Trim"
    top_trim.scale = (width + 0.002, depth + 0.002, 0.004)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(top_trim, mats['chrome'])

    # 3. Front Door Assembly
    door_thick = 0.025
    door_y = -depth/2 - door_thick/2
    door_z = height/2 + 0.01

    # Outer Frame (Matching Dark Brown Body)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, door_y, door_z))
    door_frame = bpy.context.active_object
    door_frame.name = "Door_Frame"
    door_frame.scale = (width, door_thick, height - 0.01)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(door_frame, mats['brown'])

    bev_door = door_frame.modifiers.new(name="Bevel", type='BEVEL')
    bev_door.width = 0.006
    bev_door.segments = 3

    # Inset Glass Panel on Front Door
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, door_y - 0.002, door_z))
    door_glass = bpy.context.active_object
    door_glass.name = "Door_Glass_Panel"
    door_glass.scale = (width - 0.04, 0.008, height - 0.05)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(door_glass, mats['door_glass'])

    bev_dg = door_glass.modifiers.new(name="Bevel", type='BEVEL')
    bev_dg.width = 0.002
    bev_dg.segments = 2

    # 4. Vertical Metallic Door Handle (Right Side)
    handle_x = width/2 - 0.04
    handle_y = door_y - 0.035
    handle_z_center = door_z
    handle_len = 0.24
    handle_r = 0.007

    # Main Vertical Bar
    bpy.ops.mesh.primitive_cylinder_add(
        radius=handle_r, depth=handle_len, vertices=24,
        location=(handle_x, handle_y, handle_z_center)
    )
    handle_bar = bpy.context.active_object
    handle_bar.name = "Handle_Bar"
    assign_mat(handle_bar, mats['chrome'])

    # Rounded Caps on Bar ends
    for cap_sign in [1, -1]:
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=handle_r, segments=16, ring_count=8,
            location=(handle_x, handle_y, handle_z_center + cap_sign * (handle_len/2))
        )
        cap = bpy.context.active_object
        cap.name = "Handle_Cap"
        assign_mat(cap, mats['chrome'])

    # Mounting Stubs
    for stub_sign in [1, -1]:
        stub_z = handle_z_center + stub_sign * 0.08
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.005, depth=0.025, vertices=16,
            location=(handle_x, door_y - 0.015, stub_z)
        )
        stub = bpy.context.active_object
        stub.name = "Handle_Stub"
        stub.rotation_euler = (math.radians(90), 0, 0)
        assign_mat(stub, mats['chrome'])

    # 5. Small Metallic Brand Badge (Top Center of Door)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, door_y - 0.007, door_z + height/2 - 0.035))
    badge = bpy.context.active_object
    badge.name = "Brand_Badge"
    badge.scale = (0.05, 0.002, 0.01)
    bpy.ops.object.transform_apply(scale=True)
    assign_mat(badge, mats['chrome'])

    # 6. Rubber Feet (Bottom Corners)
    foot_r = 0.018
    foot_h = 0.015
    foot_offset_x = width/2 - 0.04
    foot_offset_y = depth/2 - 0.04
    for fx in [foot_offset_x, -foot_offset_x]:
        for fy in [foot_offset_y, -foot_offset_y]:
            bpy.ops.mesh.primitive_cylinder_add(
                radius=foot_r, depth=foot_h, vertices=20,
                location=(fx, fy, foot_h/2)
            )
            foot = bpy.context.active_object
            foot.name = "Fridge_Foot"
            assign_mat(foot, mats['black'])

    # 7. Rear Grill Ventilation Slats
    back_y = depth/2 + 0.001
    for i in range(7):
        slat_z = 0.06 + i * 0.02
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, back_y, slat_z))
        slat = bpy.context.active_object
        slat.name = "Rear_Vent_Slat"
        slat.scale = (width - 0.1, 0.004, 0.006)
        bpy.ops.object.transform_apply(scale=True)
        assign_mat(slat, mats['black'])

    # Apply Smooth Shading to rounded geometry
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            if any(k in obj.name for k in ["Bar", "Cap", "Stub", "Foot"]):
                for poly in obj.data.polygons:
                    poly.use_smooth = True

build_mini_fridge()