import bpy
import bmesh
import math

def clear_scene():
    """Clear all existing objects, meshes, and materials in the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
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

def add_bevel_modifier(obj, width=0.002, segments=2, limit_angle=30.0):
    """Safely adds a bevel modifier to an object."""
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(limit_angle)

def build_microwave():
    clear_scene()

    # Materials setup
    mat_brown_body = create_material("DarkBrown_Body", (0.12, 0.06, 0.035, 1.0), roughness=0.35, metallic=0.05)
    mat_navy_top   = create_material("DarkNavy_Top", (0.01, 0.025, 0.08, 1.0), roughness=0.20, metallic=0.10)
    mat_dark_trim  = create_material("Dark_Trim", (0.02, 0.02, 0.025, 1.0), roughness=0.40, metallic=0.10)
    mat_glass      = create_material("Door_Glass", (0.01, 0.012, 0.018, 1.0), roughness=0.08, metallic=0.70)
    mat_metallic   = create_material("Latch_Metal", (0.60, 0.62, 0.65, 1.0), roughness=0.25, metallic=0.90)
    mat_display    = create_material("Digital_Display", (0.005, 0.02, 0.01, 1.0), roughness=0.10, metallic=0.80)
    mat_feet       = create_material("Rubber_Feet", (0.02, 0.02, 0.02, 1.0), roughness=0.80, metallic=0.00)

    # Base parameters for wide, low-profile microwave
    body_w, body_d, body_h = 0.58, 0.38, 0.22

    # 1. Main Outer Cabinet (Dark Brown Body with Rounded Corners)
    bm_body = bmesh.new()
    bmesh.ops.create_cube(bm_body, size=1.0)
    for v in bm_body.verts:
        v.co.x *= body_w
        v.co.y *= body_d
        v.co.z *= body_h
        v.co.z += body_h / 2.0

    mesh_body = bpy.data.meshes.new("Microwave_Body_Mesh")
    bm_body.to_mesh(mesh_body)
    bm_body.free()

    obj_body = bpy.data.objects.new("Microwave_MainBody", mesh_body)
    bpy.context.collection.objects.link(obj_body)
    obj_body.data.materials.append(mat_brown_body)
    add_bevel_modifier(obj_body, width=0.018, segments=3, limit_angle=35.0)

    # 2. Smooth Dark Navy Blue Top Surface Panel
    bm_top = bmesh.new()
    bmesh.ops.create_cube(bm_top, size=1.0)
    top_w, top_d, top_h = body_w - 0.01, body_d - 0.01, 0.01
    for v in bm_top.verts:
        v.co.x *= top_w
        v.co.y *= top_d
        v.co.z *= top_h
        v.co.z += body_h + top_h / 2.0

    mesh_top = bpy.data.meshes.new("Navy_Top_Mesh")
    bm_top.to_mesh(mesh_top)
    bm_top.free()

    obj_top = bpy.data.objects.new("Top_Panel_Navy", mesh_top)
    bpy.context.collection.objects.link(obj_top)
    obj_top.data.materials.append(mat_navy_top)
    add_bevel_modifier(obj_top, width=0.003, segments=2, limit_angle=30.0)

    # 3. Front Base Bezel / Inset Frame
    bm_front = bmesh.new()
    bmesh.ops.create_cube(bm_front, size=1.0)
    front_w, front_d, front_h = body_w - 0.02, 0.012, body_h - 0.02
    for v in bm_front.verts:
        v.co.x *= front_w
        v.co.y *= front_d
        v.co.z *= front_h
        v.co.y -= (body_d / 2.0 + front_d / 2.0 - 0.002)
        v.co.z += body_h / 2.0

    mesh_front = bpy.data.meshes.new("Front_Plate_Mesh")
    bm_front.to_mesh(mesh_front)
    bm_front.free()

    obj_front = bpy.data.objects.new("Front_Plate", mesh_front)
    bpy.context.collection.objects.link(obj_front)
    obj_front.data.materials.append(mat_dark_trim)
    add_bevel_modifier(obj_front, width=0.002, segments=2, limit_angle=30.0)

    # 4. Front Lower Ventilation Slots Assembly
    bm_vent = bmesh.new()
    num_slots = 18
    slot_w, slot_d, slot_h = 0.018, 0.008, 0.006
    step_x = 0.025
    start_x = -((num_slots - 1) * step_x) / 2.0
    vent_y = -(body_d / 2.0 + 0.005)
    vent_z = 0.022

    for i in range(num_slots):
        sx = start_x + i * step_x
        res = bmesh.ops.create_cube(bm_vent, size=1.0)
        for v in res['verts']:
            v.co.x *= slot_w
            v.co.y *= slot_d
            v.co.z *= slot_h
            v.co.x += sx
            v.co.y += vent_y
            v.co.z += vent_z

    mesh_vent = bpy.data.meshes.new("Vent_Slots_Mesh")
    bm_vent.to_mesh(mesh_vent)
    bm_vent.free()

    obj_vent = bpy.data.objects.new("Ventilation_Slots", mesh_vent)
    bpy.context.collection.objects.link(obj_vent)
    obj_vent.data.materials.append(mat_dark_trim)
    add_bevel_modifier(obj_vent, width=0.001, segments=2, limit_angle=30.0)

    # 5. Microwave Door (Left & Center)
    door_w = 0.36
    door_d = 0.016
    door_h = 0.165
    door_x = -0.08
    door_y = -(body_d / 2.0 + door_d / 2.0 + 0.002)
    door_z = 0.125

    bm_door = bmesh.new()
    bmesh.ops.create_cube(bm_door, size=1.0)
    for v in bm_door.verts:
        v.co.x *= door_w
        v.co.y *= door_d
        v.co.z *= door_h
        v.co.x += door_x
        v.co.y += door_y
        v.co.z += door_z

    mesh_door = bpy.data.meshes.new("Door_Frame_Mesh")
    bm_door.to_mesh(mesh_door)
    bm_door.free()

    obj_door = bpy.data.objects.new("Door_Frame", mesh_door)
    bpy.context.collection.objects.link(obj_door)
    obj_door.data.materials.append(mat_brown_body)
    add_bevel_modifier(obj_door, width=0.004, segments=2, limit_angle=30.0)

    # Glass Window Panel embedded on door
    glass_w, glass_d, glass_h = 0.29, 0.010, 0.120
    glass_y = door_y - 0.004

    bm_glass = bmesh.new()
    bmesh.ops.create_cube(bm_glass, size=1.0)
    for v in bm_glass.verts:
        v.co.x *= glass_w
        v.co.y *= glass_d
        v.co.z *= glass_h
        v.co.x += door_x
        v.co.y += glass_y
        v.co.z += door_z

    mesh_glass = bpy.data.meshes.new("Door_Glass_Mesh")
    bm_glass.to_mesh(mesh_glass)
    bm_glass.free()

    obj_glass = bpy.data.objects.new("Door_Glass", mesh_glass)
    bpy.context.collection.objects.link(obj_glass)
    obj_glass.data.materials.append(mat_glass)
    add_bevel_modifier(obj_glass, width=0.002, segments=2, limit_angle=30.0)

    # 6. Control Panel (Right Side Face)
    panel_w = 0.16
    panel_d = 0.016
    panel_h = 0.165
    panel_x = 0.19
    panel_y = door_y
    panel_z = door_z

    bm_panel = bmesh.new()
    bmesh.ops.create_cube(bm_panel, size=1.0)
    for v in bm_panel.verts:
        v.co.x *= panel_w
        v.co.y *= panel_d
        v.co.z *= panel_h
        v.co.x += panel_x
        v.co.y += panel_y
        v.co.z += panel_z

    mesh_panel = bpy.data.meshes.new("Control_Panel_Mesh")
    bm_panel.to_mesh(mesh_panel)
    bm_panel.free()

    obj_panel = bpy.data.objects.new("Control_Panel", mesh_panel)
    bpy.context.collection.objects.link(obj_panel)
    obj_panel.data.materials.append(mat_brown_body)
    add_bevel_modifier(obj_panel, width=0.004, segments=2, limit_angle=30.0)

    # Digital Display Screen
    disp_w, disp_d, disp_h = 0.11, 0.008, 0.038
    disp_y = panel_y - 0.005
    disp_z = panel_z + 0.045

    bm_disp = bmesh.new()
    bmesh.ops.create_cube(bm_disp, size=1.0)
    for v in bm_disp.verts:
        v.co.x *= disp_w
        v.co.y *= disp_d
        v.co.z *= disp_h
        v.co.x += panel_x
        v.co.y += disp_y
        v.co.z += disp_z

    mesh_disp = bpy.data.meshes.new("Digital_Display_Mesh")
    bm_disp.to_mesh(mesh_disp)
    bm_disp.free()

    obj_disp = bpy.data.objects.new("Digital_Display", mesh_disp)
    bpy.context.collection.objects.link(obj_disp)
    obj_disp.data.materials.append(mat_display)
    add_bevel_modifier(obj_disp, width=0.0015, segments=2, limit_angle=30.0)

    # Keypad Buttons Grid
    bm_btn = bmesh.new()
    btn_w, btn_d, btn_h = 0.038, 0.006, 0.016
    for r in range(3):
        for c in range(2):
            bx = panel_x - 0.028 + c * 0.056
            bz = panel_z + 0.005 - r * 0.024
            res = bmesh.ops.create_cube(bm_btn, size=1.0)
            for v in res['verts']:
                v.co.x *= btn_w
                v.co.y *= btn_d
                v.co.z *= btn_h
                v.co.x += bx
                v.co.y += disp_y
                v.co.z += bz

    mesh_btn = bpy.data.meshes.new("Control_Buttons_Mesh")
    bm_btn.to_mesh(mesh_btn)
    bm_btn.free()

    obj_btn = bpy.data.objects.new("Control_Buttons", mesh_btn)
    bpy.context.collection.objects.link(obj_btn)
    obj_btn.data.materials.append(mat_dark_trim)
    add_bevel_modifier(obj_btn, width=0.001, segments=2, limit_angle=30.0)

    # 7. Door Latch Detail (Right Side of Door / Left of Control Panel)
    latch_x = door_x + door_w / 2.0 + 0.004
    latch_y = door_y - 0.002
    latch_z = door_z

    bm_latch = bmesh.new()

    # Vertical Latch Pocket Plate
    res_p = bmesh.ops.create_cube(bm_latch, size=1.0)
    for v in res_p['verts']:
        v.co.x *= 0.012
        v.co.y *= 0.010
        v.co.z *= 0.065
        v.co.x += latch_x
        v.co.y += latch_y
        v.co.z += latch_z

    # Upper Latch Metallic Hook
    res_hu = bmesh.ops.create_cube(bm_latch, size=1.0)
    for v in res_hu['verts']:
        v.co.x *= 0.008
        v.co.y *= 0.012
        v.co.z *= 0.012
        v.co.x += latch_x
        v.co.y += latch_y - 0.003
        v.co.z += latch_z + 0.018

    # Lower Latch Metallic Hook
    res_hl = bmesh.ops.create_cube(bm_latch, size=1.0)
    for v in res_hl['verts']:
        v.co.x *= 0.008
        v.co.y *= 0.012
        v.co.z *= 0.012
        v.co.x += latch_x
        v.co.y += latch_y - 0.003
        v.co.z += latch_z - 0.018

    # Door Release Push Button (Lower right of control panel)
    res_pb = bmesh.ops.create_cube(bm_latch, size=1.0)
    for v in res_pb['verts']:
        v.co.x *= 0.052
        v.co.y *= 0.008
        v.co.z *= 0.024
        v.co.x += panel_x
        v.co.y += disp_y
        v.co.z += panel_z - 0.052

    mesh_latch = bpy.data.meshes.new("Door_Latch_Mesh")
    bm_latch.to_mesh(mesh_latch)
    bm_latch.free()

    obj_latch = bpy.data.objects.new("Door_Latch_Detail", mesh_latch)
    bpy.context.collection.objects.link(obj_latch)
    obj_latch.data.materials.append(mat_metallic)
    add_bevel_modifier(obj_latch, width=0.001, segments=2, limit_angle=30.0)

    # 8. Bottom Rubber Feet
    bm_feet = bmesh.new()
    foot_positions = [
        (-body_w / 2.0 + 0.04, -body_d / 2.0 + 0.05),
        ( body_w / 2.0 - 0.04, -body_d / 2.0 + 0.05),
        (-body_w / 2.0 + 0.04,  body_d / 2.0 - 0.05),
        ( body_w / 2.0 - 0.04,  body_d / 2.0 - 0.05)
    ]
    foot_r = 0.022
    foot_h = 0.016

    for fx, fy in foot_positions:
        res = bmesh.ops.create_cube(bm_feet, size=1.0)
        for v in res['verts']:
            # Round box into cylinder profile
            r = math.hypot(v.co.x, v.co.y)
            if r > 0.0001:
                v.co.x = (v.co.x / r) * foot_r
                v.co.y = (v.co.y / r) * foot_r
            v.co.z = (v.co.z + 0.5) * foot_h - foot_h
            v.co.x += fx
            v.co.y += fy

    mesh_feet = bpy.data.meshes.new("Rubber_Feet_Mesh")
    bm_feet.to_mesh(mesh_feet)
    bm_feet.free()

    obj_feet = bpy.data.objects.new("Rubber_Feet", mesh_feet)
    bpy.context.collection.objects.link(obj_feet)
    obj_feet.data.materials.append(mat_feet)

    # Smooth shading setup for all created polygon faces
    for obj in bpy.context.collection.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

    # Activate main body object
    bpy.ops.object.select_all(action='DESELECT')
    obj_body.select_set(True)
    bpy.context.view_layer.objects.active = obj_body

build_microwave()