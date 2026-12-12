import bpy
import bmesh
import math
from mathutils import Vector

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if hasattr(bpy.context.scene, "cursor"):
        bpy.context.scene.cursor.location = (0, 0, 0)

created_objects = []

def create_box(name, location, size):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    created_objects.append(obj)
    return obj

def create_cylinder(name, location, radius, height, axis='Z'):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_subdiv=1,
        segments=16,
        radius1=radius,
        radius2=radius,
        depth=height
    )
    for v in bm.verts:
        if axis == 'X':
            v.co = Vector((v.co.z, v.co.y, -v.co.x))
        elif axis == 'Y':
            v.co = Vector((v.co.x, v.co.z, -v.co.y))
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    created_objects.append(obj)
    return obj

def create_shaker_panel(name, center, width, height, depth=0.02, frame_w=0.045):
    cx, cy, cz = center
    d_half = depth * 0.5
    
    # Backing recessed panel
    create_box(
        f"{name}_back",
        (cx, cy - d_half * 0.5, cz),
        (width - 0.004, d_half, height - 0.004)
    )
    
    # Front frame pieces
    fy = cy + d_half * 0.5
    f_depth = d_half
    
    # Top rail
    create_box(
        f"{name}_top_rail",
        (cx, fy, cz + height * 0.5 - frame_w * 0.5),
        (width, f_depth, frame_w)
    )
    # Bottom rail
    create_box(
        f"{name}_bot_rail",
        (cx, fy, cz - height * 0.5 + frame_w * 0.5),
        (width, f_depth, frame_w)
    )
    # Left stile
    stile_h = max(0.01, height - 2 * frame_w)
    create_box(
        f"{name}_left_stile",
        (cx - width * 0.5 + frame_w * 0.5, fy, cz),
        (frame_w, f_depth, stile_h)
    )
    # Right stile
    create_box(
        f"{name}_right_stile",
        (cx + width * 0.5 - frame_w * 0.5, fy, cz),
        (frame_w, f_depth, stile_h)
    )

def create_handle(name, center, length, orientation='HORIZONTAL', standoff_dist=0.035, bar_rad=0.006):
    cx, cy, cz = center
    
    if orientation == 'HORIZONTAL':
        # Main bar
        create_cylinder(f"{name}_bar", (cx, cy - standoff_dist, cz), bar_rad, length, axis='X')
        # Standoffs
        off_x = length * 0.35
        create_cylinder(f"{name}_so1", (cx - off_x, cy - standoff_dist * 0.5, cz), bar_rad * 0.75, standoff_dist, axis='Y')
        create_cylinder(f"{name}_so2", (cx + off_x, cy - standoff_dist * 0.5, cz), bar_rad * 0.75, standoff_dist, axis='Y')
    else:
        # Main bar
        create_cylinder(f"{name}_bar", (cx, cy - standoff_dist, cz), bar_rad, length, axis='Z')
        # Standoffs
        off_z = length * 0.35
        create_cylinder(f"{name}_so1", (cx, cy - standoff_dist * 0.5, cz - off_z), bar_rad * 0.75, standoff_dist, axis='Y')
        create_cylinder(f"{name}_so2", (cx, cy - standoff_dist * 0.5, cz + off_z), bar_rad * 0.75, standoff_dist, axis='Y')

def build_kitchen_island():
    reset_scene()
    
    # -------------------------------------------------------------
    # Main Dimensions
    # Total Island: Length X = 2.40m, Depth Y = 1.05m, Height Z = 0.90m
    # -------------------------------------------------------------
    
    # 1. Plinth / Toe Kick Base
    create_box("Toe_Kick", (0.0, -0.08, 0.05), (2.20, 0.64, 0.10))
    
    # 2. Cabinet Main Carcass Box
    create_box("Carcass_Body", (0.0, -0.08, 0.48), (2.28, 0.70, 0.76))
    
    # 3. Side End Panels (Waterfall End Supports)
    end_panel_w = 0.05
    end_panel_d = 0.98
    end_panel_h = 0.86
    create_box("End_Panel_Left", (-1.165, -0.01, 0.43), (end_panel_w, end_panel_d, end_panel_h))
    create_box("End_Panel_Right", (1.165, -0.01, 0.43), (end_panel_w, end_panel_d, end_panel_h))
    
    # 4. Countertop (Thick Solid Top Slab + Bevel Sub-slab)
    top_w = 2.44
    top_d = 1.04
    top_thick = 0.04
    top_z = 0.88
    create_box("Countertop_Main", (0.0, -0.01, top_z), (top_w, top_d, top_thick))
    create_box("Countertop_Subtrim", (0.0, -0.01, top_z - 0.025), (top_w - 0.02, top_d - 0.02, 0.01))
    
    # 5. Front Cabinet Doors and Drawers
    # Front Face Y plane at Y = -0.44
    front_y = -0.44
    
    # Bay Divisions along X (4 Sections)
    # Bay 1: X = -0.84 (3 Stacked Drawers)
    # Bay 2: X = -0.28 (Double Cabinet Doors)
    # Bay 3: X = +0.28 (2 Deep Pan Drawers)
    # Bay 4: X = +0.84 (Double Cabinet Doors)
    
    # --- BAY 1: 3 Drawers ---
    b1_x = -0.84
    b1_w = 0.52
    
    # Top Drawer
    d1_h = 0.17
    d1_z = 0.755
    create_shaker_panel("Bay1_D1", (b1_x, front_y, d1_z), b1_w, d1_h, frame_w=0.035)
    create_handle("Bay1_H1", (b1_x, front_y - 0.01, d1_z), 0.18, 'HORIZONTAL')
    
    # Middle Drawer
    d2_h = 0.24
    d2_z = 0.53
    create_shaker_panel("Bay1_D2", (b1_x, front_y, d2_z), b1_w, d2_h)
    create_handle("Bay1_H2", (b1_x, front_y - 0.01, d2_z), 0.22, 'HORIZONTAL')
    
    # Bottom Drawer
    d3_h = 0.31
    d3_z = 0.235
    create_shaker_panel("Bay1_D3", (b1_x, front_y, d3_z), b1_w, d3_h)
    create_handle("Bay1_H3", (b1_x, front_y - 0.01, d3_z), 0.22, 'HORIZONTAL')
    
    # --- BAY 2: Double Doors ---
    door_w = 0.255
    door_h = 0.71
    door_z = 0.485
    b2_left_x = -0.41
    b2_right_x = -0.15
    
    create_shaker_panel("Bay2_DoorL", (b2_left_x, front_y, door_z), door_w, door_h)
    create_handle("Bay2_HL", (b2_left_x + 0.08, front_y - 0.01, 0.65), 0.16, 'VERTICAL')
    
    create_shaker_panel("Bay2_DoorR", (b2_right_x, front_y, door_z), door_w, door_h)
    create_handle("Bay2_HR", (b2_right_x - 0.08, front_y - 0.01, 0.65), 0.16, 'VERTICAL')
    
    # --- BAY 3: 2 Deep Pan Drawers ---
    b3_x = 0.28
    b3_w = 0.52
    
    d31_h = 0.34
    d31_z = 0.66
    create_shaker_panel("Bay3_D1", (b3_x, front_y, d31_z), b3_w, d31_h)
    create_handle("Bay3_H1", (b3_x, front_y - 0.01, d31_z), 0.26, 'HORIZONTAL')
    
    d32_h = 0.34
    d32_z = 0.29
    create_shaker_panel("Bay3_D2", (b3_x, front_y, d32_z), b3_w, d32_h)
    create_handle("Bay3_H2", (b3_x, front_y - 0.01, d32_z), 0.26, 'HORIZONTAL')
    
    # --- BAY 4: Double Doors ---
    b4_left_x = 0.15 + 0.56
    b4_right_x = 0.41 + 0.56
    
    create_shaker_panel("Bay4_DoorL", (b4_left_x, front_y, door_z), door_w, door_h)
    create_handle("Bay4_HL", (b4_left_x + 0.08, front_y - 0.01, 0.65), 0.16, 'VERTICAL')
    
    create_shaker_panel("Bay4_DoorR", (b4_right_x, front_y, door_z), door_w, door_h)
    create_handle("Bay4_HR", (b4_right_x - 0.08, front_y - 0.01, 0.65), 0.16, 'VERTICAL')
    
    # 6. Back Seating Area Details (Overhang & Decorative Vertical Slat Paneling)
    back_wall_y = 0.26
    create_box("Back_Knee_Wall", (0.0, back_wall_y, 0.48), (2.28, 0.02, 0.76))
    
    # Decorative Wood Slats across the back wall overhang niche
    slat_count = 32
    slat_w = 0.035
    slat_d = 0.016
    slat_h = 0.74
    slat_span = 2.16
    start_x = -slat_span * 0.5 + slat_w * 0.5
    step_x = (slat_span - slat_w) / (slat_count - 1)
    
    for i in range(slat_count):
        sx = start_x + i * step_x
        create_box(f"Back_Slat_{i}", (sx, back_wall_y + 0.016, 0.48), (slat_w, slat_d, slat_h))
        
    # Metal Footrest Bar along the back seating niche
    footrest_y = 0.38
    footrest_z = 0.22
    footrest_len = 2.10
    create_cylinder("Footrest_Bar", (0.0, footrest_y, footrest_z), 0.016, footrest_len, axis='X')
    
    # Footrest Mount Brackets
    for bx in [-0.85, 0.0, 0.85]:
        create_cylinder(f"Footrest_Bracket_{bx}", (bx, (back_wall_y + footrest_y) * 0.5, footrest_z), 0.01, footrest_y - back_wall_y, axis='Y')
        create_box(f"Footrest_MountPlate_{bx}", (bx, back_wall_y + 0.01, footrest_z), (0.05, 0.01, 0.08))

    # -------------------------------------------------------------
    # Join into Single Object and Apply Smoothness & Bevel
    # -------------------------------------------------------------
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()
    
    main_obj = bpy.context.view_layer.objects.active
    main_obj.name = "Kitchen_Island"
    
    # Shade Smooth
    bpy.ops.object.shade_smooth()
    
    # Bevel Modifier for clean render highlights
    bevel_mod = main_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0025
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)

build_kitchen_island()
