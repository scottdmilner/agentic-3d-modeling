import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    """Clear default scene objects and reset cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    # Remove orphaned data
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
            
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)

def create_block(name, location, size, bevel_radius=0.0):
    """Creates a basic box object with optional bevel modifier."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale vertices to dimensions
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    
    if bevel_radius > 0.0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_radius
        mod.segments = 3
        mod.limit_method = 'ANGLE'
        
    return obj

def create_shaker_panel(name, location, size, frame_width=0.05, recess_depth=0.012, bevel_radius=0.002):
    """Creates a shaker-style cabinet door or drawer panel with recessed center."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale to dimensions
    sx, sy, sz = size[0], size[1], size[2]
    for v in bm.verts:
        v.co.x *= sx / 2.0
        v.co.y *= sy / 2.0
        v.co.z *= sz / 2.0
        
    # Find front face (+Y direction)
    front_face = None
    for f in bm.faces:
        if f.normal.y > 0.9:
            front_face = f
            break
            
    if front_face:
        # Calculate inset thickness relative to smallest face dimension
        rel_inset_x = frame_width / sx
        rel_inset_z = frame_width / sz
        
        # Inset front face
        res = bmesh.ops.inset_individual(
            bm, 
            faces=[front_face], 
            thickness=min(frame_width, min(sx, sz) * 0.4), 
            depth=0.0
        )
        
        inset_face = res['faces'][0]
        # Move the inset face inward along -Y
        bmesh.ops.translate(bm, vec=(0.0, -recess_depth, 0.0), verts=inset_face.verts)
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    
    if bevel_radius > 0.0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_radius
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        
    return obj

def create_bar_handle(name, location, length, orientation='VERT'):
    """Creates a modern tubular bar handle with mounting posts."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    bar_radius = 0.006
    post_radius = 0.005
    standoff = 0.035
    
    # Main bar
    bar_segments = 16
    if orientation == 'VERT':
        # Vertical bar along Z
        z_half = length / 2.0
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=bar_segments,
            radius1=bar_radius,
            radius2=bar_radius,
            depth=length,
            matrix=Euler((0, 0, 0)).to_matrix().to_4x4()
        )
        # Shift bar forward in Y by standoff
        for v in bm.verts:
            v.co.y += standoff
            
        # Add 2 mounting posts connecting door surface (Y=0) to bar (Y=standoff)
        post_offsets = [-z_half * 0.7, z_half * 0.7]
        for pz in post_offsets:
            post_bm = bmesh.new()
            bmesh.ops.create_cone(
                post_bm,
                cap_ends=True,
                cap_tris=False,
                segments=12,
                radius1=post_radius,
                radius2=post_radius,
                depth=standoff,
                matrix=Euler((math.pi / 2.0, 0, 0)).to_matrix().to_4x4()
            )
            for v in post_bm.verts:
                v.co.y += standoff / 2.0
                v.co.z += pz
            # Merge into main bm
            post_bm.to_mesh(mesh)
            bmesh.ops.insert_mesh(bm, mesh=mesh)
            post_bm.free()

    else:  # HORIZ
        # Horizontal bar along X
        x_half = length / 2.0
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=bar_segments,
            radius1=bar_radius,
            radius2=bar_radius,
            depth=length,
            matrix=Euler((0, math.pi / 2.0, 0)).to_matrix().to_4x4()
        )
        for v in bm.verts:
            v.co.y += standoff
            
        post_offsets = [-x_half * 0.7, x_half * 0.7]
        for px in post_offsets:
            post_bm = bmesh.new()
            bmesh.ops.create_cone(
                post_bm,
                cap_ends=True,
                cap_tris=False,
                segments=12,
                radius1=post_radius,
                radius2=post_radius,
                depth=standoff,
                matrix=Euler((math.pi / 2.0, 0, 0)).to_matrix().to_4x4()
            )
            for v in post_bm.verts:
                v.co.y += standoff / 2.0
                v.co.x += px
            post_bm.to_mesh(mesh)
            bmesh.ops.insert_mesh(bm, mesh=mesh)
            post_bm.free()

    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    return obj

def build_kitchen_cabinet_set():
    clear_scene()
    
    # Global Dimensions & Layout Parameters
    total_width = 2.40      # 2.4 meters wide cabinet run
    base_depth = 0.58       # Base cabinet carcase depth
    base_height = 0.86      # Base cabinet body height (excluding countertop)
    plinth_height = 0.10    # Toe kick height
    counter_depth = 0.62    # Countertop overhangs front
    counter_thickness = 0.04# Countertop slab thickness
    
    backsplash_height = 0.55# Clearance height between counter and upper cabinets
    
    upper_depth = 0.35      # Wall cabinet depth
    upper_height = 0.82     # Wall cabinet height
    upper_start_z = plinth_height + base_height + counter_thickness + backsplash_height
    
    gap = 0.003             # Door/drawer reveal gap
    
    # ----------------------------------------------------
    # 1. BASE CABINET RUN
    # ----------------------------------------------------
    # Plinth / Toe-kick (recessed under front)
    plinth_depth = base_depth - 0.06
    create_block(
        "Base_Plinth",
        location=(0.0, -0.03, plinth_height / 2.0),
        size=(total_width - 0.04, plinth_depth, plinth_height)
    )
    
    # Main Base Carcase
    carcase_z = plinth_height + (base_height / 2.0)
    create_block(
        "Base_Carcase",
        location=(0.0, 0.0, carcase_z),
        size=(total_width, base_depth, base_height),
        bevel_radius=0.002
    )
    
    # Divide Base into 4 modules (60cm each)
    num_modules = 4
    module_width = total_width / num_modules
    start_x = -total_width / 2.0 + module_width / 2.0
    
    door_y = base_depth / 2.0 + 0.01
    
    for i in range(num_modules):
        mod_x = start_x + i * module_width
        
        if i == 0:
            # Module 0: Stack of 3 Drawers
            drawer_h = (base_height - 4 * gap) / 3.0
            for d in range(3):
                dz = plinth_height + gap + drawer_h / 2.0 + d * (drawer_h + gap)
                panel_w = module_width - gap * 2
                create_shaker_panel(
                    f"Base_Drawer_{i}_{d}",
                    location=(mod_x, door_y, dz),
                    size=(panel_w, 0.02, drawer_h),
                    frame_width=0.045
                )
                # Drawer horizontal bar handle
                create_bar_handle(
                    f"Handle_Drawer_{i}_{d}",
                    location=(mod_x, door_y + 0.01, dz),
                    length=panel_w * 0.45,
                    orientation='HORIZ'
                )
                
        elif i in (1, 2):
            # Modules 1 & 2: Pair of Full-Height Cabinet Doors
            door_w = module_width - gap * 2
            door_h = base_height - gap * 2
            dz = plinth_height + base_height / 2.0
            
            create_shaker_panel(
                f"Base_Door_{i}",
                location=(mod_x, door_y, dz),
                size=(door_w, 0.02, door_h),
                frame_width=0.05
            )
            
            # Handles placed near center meeting edges
            handle_x = mod_x + (door_w / 2.0 - 0.04) if i == 1 else mod_x - (door_w / 2.0 - 0.04)
            handle_z = dz + door_h * 0.25
            create_bar_handle(
                f"Handle_Base_Door_{i}",
                location=(handle_x, door_y + 0.01, handle_z),
                length=0.18,
                orientation='VERT'
            )
            
        else:
            # Module 3: Top Drawer + Lower Door
            top_drawer_h = 0.18
            lower_door_h = base_height - top_drawer_h - gap * 3
            
            # Lower door
            dz_door = plinth_height + gap + lower_door_h / 2.0
            panel_w = module_width - gap * 2
            create_shaker_panel(
                f"Base_Door_{i}",
                location=(mod_x, door_y, dz_door),
                size=(panel_w, 0.02, lower_door_h),
                frame_width=0.05
            )
            create_bar_handle(
                f"Handle_Base_Door_{i}",
                location=(mod_x + panel_w / 2.0 - 0.04, door_y + 0.01, dz_door + lower_door_h * 0.25),
                length=0.18,
                orientation='VERT'
            )
            
            # Top drawer
            dz_drawer = plinth_height + lower_door_h + gap * 2 + top_drawer_h / 2.0
            create_shaker_panel(
                f"Base_TopDrawer_{i}",
                location=(mod_x, door_y, dz_drawer),
                size=(panel_w, 0.02, top_drawer_h),
                frame_width=0.04
            )
            create_bar_handle(
                f"Handle_Base_TopDrawer_{i}",
                location=(mod_x, door_y + 0.01, dz_drawer),
                length=panel_w * 0.45,
                orientation='HORIZ'
            )

    # ----------------------------------------------------
    # 2. COUNTERTOP
    # ----------------------------------------------------
    counter_z = plinth_height + base_height + counter_thickness / 2.0
    counter_y = (counter_depth - base_depth) / 2.0  # Slightly overhangs front
    
    counter_obj = create_block(
        "Countertop",
        location=(0.0, counter_y, counter_z),
        size=(total_width + 0.04, counter_depth, counter_thickness),
        bevel_radius=0.006
    )
    
    # Add subtle backsplash trim slab at rear edge of countertop
    create_block(
        "Counter_BackTrim",
        location=(0.0, -base_depth / 2.0 + 0.01, counter_z + counter_thickness / 2.0 + 0.02),
        size=(total_width + 0.04, 0.02, 0.04),
        bevel_radius=0.002
    )

    # ----------------------------------------------------
    # 3. BACKSPLASH AREA
    # ----------------------------------------------------
    backsplash_z = counter_z + counter_thickness / 2.0 + backsplash_height / 2.0
    backsplash_y = -base_depth / 2.0 + 0.005
    
    # Backsplash wall panel
    create_block(
        "Backsplash_Panel",
        location=(0.0, backsplash_y, backsplash_z),
        size=(total_width, 0.015, backsplash_height)
    )
    
    # Horizontal tile/panel groove detail lines on backsplash
    num_grooves = 5
    for g in range(1, num_grooves):
        gz = backsplash_z - backsplash_height / 2.0 + (backsplash_height / num_grooves) * g
        create_block(
            f"Backsplash_Groove_{g}",
            location=(0.0, backsplash_y + 0.008, gz),
            size=(total_width - 0.02, 0.004, 0.003)
        )

    # ----------------------------------------------------
    # 4. UPPER WALL CABINET UNIT
    # ----------------------------------------------------
    upper_carcase_z = upper_start_z + upper_height / 2.0
    upper_carcase_y = -base_depth / 2.0 + upper_depth / 2.0
    
    # Under-cabinet Light Rail / Valance molding
    valance_h = 0.04
    create_block(
        "Upper_LightValance",
        location=(0.0, upper_carcase_y + 0.01, upper_start_z - valance_h / 2.0),
        size=(total_width + 0.01, upper_depth + 0.02, valance_h),
        bevel_radius=0.003
    )

    # Main Upper Carcase Frame
    create_block(
        "Upper_Carcase",
        location=(0.0, upper_carcase_y, upper_carcase_z),
        size=(total_width, upper_depth, upper_height),
        bevel_radius=0.002
    )
    
    # Crown Molding at top of upper cabinets
    crown_h = 0.06
    crown_z = upper_start_z + upper_height + crown_h / 2.0
    create_block(
        "Upper_CrownMolding",
        location=(0.0, upper_carcase_y + 0.01, crown_z),
        size=(total_width + 0.04, upper_depth + 0.04, crown_h),
        bevel_radius=0.005
    )

    # Layout of Upper Unit:
    # - Left (0.60m): Closed Double-Door section
    # - Center (1.20m): Open Compartments with Shelves & Cubbies
    # - Right (0.60m): Open Wine/Display Cubbies + Single Door
    
    upper_door_y = upper_carcase_y + upper_depth / 2.0 + 0.01
    
    # --- Left Section: Closed Shaker Doors ---
    left_sec_width = 0.60
    left_center_x = -total_width / 2.0 + left_sec_width / 2.0
    u_door_w = left_sec_width / 2.0 - gap * 1.5
    u_door_h = upper_height - gap * 2
    
    for d_idx in range(2):
        ud_x = left_center_x - left_sec_width / 4.0 + (d_idx * left_sec_width / 2.0)
        create_shaker_panel(
            f"Upper_Door_L_{d_idx}",
            location=(ud_x, upper_door_y, upper_carcase_z),
            size=(u_door_w, 0.018, u_door_h),
            frame_width=0.04
        )
        # Handle near bottom edge of wall cabinet door
        h_x = ud_x + (u_door_w / 2.0 - 0.035) if d_idx == 0 else ud_x - (u_door_w / 2.0 - 0.035)
        create_bar_handle(
            f"Handle_Upper_L_{d_idx}",
            location=(h_x, upper_door_y + 0.01, upper_start_z + 0.15),
            length=0.14,
            orientation='VERT'
        )

    # --- Center Section: Open Compartments with Shelves ---
    center_sec_width = 1.20
    center_x = 0.0
    shelf_thickness = 0.02
    interior_depth = upper_depth - 0.04
    
    # Central vertical divider in open section
    create_block(
        "Upper_Open_VertDivider",
        location=(center_x, upper_carcase_y, upper_carcase_z),
        size=(shelf_thickness, interior_depth, upper_height - 0.04),
        bevel_radius=0.001
    )
    
    # 2 Horizontal shelves spanning left and right sides of the center section
    shelf_w = (center_sec_width / 2.0) - 0.03
    for side in [-1, 1]:
        sub_center_x = center_x + side * (center_sec_width / 4.0)
        for s in range(2):
            shelf_z = upper_start_z + (upper_height / 3.0) * (s + 1)
            create_block(
                f"Upper_Shelf_{side}_{s}",
                location=(sub_center_x, upper_carcase_y + 0.01, shelf_z),
                size=(shelf_w, interior_depth, shelf_thickness),
                bevel_radius=0.002
            )
            
            # Add decorative ceramic mugs / bowls inside open compartments
            dec_x = sub_center_x + (0.08 if s % 2 == 0 else -0.08)
            dec_z = shelf_z + shelf_thickness / 2.0 + 0.05
            dec_mesh = bpy.data.meshes.new(f"Display_Item_{side}_{s}")
            dec_obj = bpy.data.objects.new(f"Display_Item_{side}_{s}", dec_mesh)
            bpy.context.collection.objects.link(dec_obj)
            
            bm_dec = bmesh.new()
            bmesh.ops.create_cone(
                bm_dec,
                cap_ends=True,
                cap_tris=False,
                segments=16,
                radius1=0.04,
                radius2=0.05,
                depth=0.10,
                matrix=Euler((0, 0, 0)).to_matrix().to_4x4()
            )
            bm_dec.to_mesh(dec_mesh)
            bm_dec.free()
            dec_obj.location = (dec_x, upper_carcase_y + 0.05, dec_z)

    # --- Right Section: Vertical Wine/Display Rack Cubbies ---
    right_sec_width = 0.60
    right_center_x = total_width / 2.0 - right_sec_width / 2.0
    
    # Outer vertical divider separating center open section from right section
    create_block(
        "Upper_Right_VertDivider",
        location=(right_center_x - right_sec_width / 2.0, upper_carcase_y, upper_carcase_z),
        size=(shelf_thickness, interior_depth, upper_height - 0.04),
        bevel_radius=0.001
    )
    
    # Left part of right section: Wine cubby rack (4 small square compartments)
    wine_rack_w = 0.22
    wine_center_x = right_center_x - (right_sec_width / 2.0) + (wine_rack_w / 2.0) + 0.01
    
    create_block(
        "Wine_Rack_Divider",
        location=(wine_center_x + wine_rack_w / 2.0, upper_carcase_y, upper_carcase_z),
        size=(shelf_thickness, interior_depth, upper_height - 0.04),
        bevel_radius=0.001
    )
    
    num_cubbies = 4
    for c in range(1, num_cubbies):
        cubby_z = upper_start_z + (upper_height / num_cubbies) * c
        create_block(
            f"Wine_Shelf_{c}",
            location=(wine_center_x, upper_carcase_y + 0.01, cubby_z),
            size=(wine_rack_w - 0.01, interior_depth, shelf_thickness),
            bevel_radius=0.001
        )
        
    # Right part of right section: Single Closed Door Cabinet
    r_door_w = right_sec_width - wine_rack_w - 0.03
    r_door_x = right_center_x + (right_sec_width / 2.0) - (r_door_w / 2.0) - 0.005
    
    create_shaker_panel(
        "Upper_Door_R",
        location=(r_door_x, upper_door_y, upper_carcase_z),
        size=(r_door_w, 0.018, u_door_h),
        frame_width=0.04
    )
    create_bar_handle(
        "Handle_Upper_R",
        location=(r_door_x - r_door_w / 2.0 + 0.035, upper_door_y + 0.01, upper_start_z + 0.15),
        length=0.14,
        orientation='VERT'
    )

    # ----------------------------------------------------
    # 5. SMOOTH SHADING & FINAL ASSEMBLY ADJUSTMENTS
    # ----------------------------------------------------
    for obj in bpy.context.collection.objects:
        if obj.type == 'MESH':
            # Set shade auto smooth on all cabinet objects
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.shade_auto_smooth()
            obj.select_set(False)

    # Clean selection
    bpy.ops.object.select_all(action='DESELECT')

# Run script
if __name__ == "__main__":
    build_kitchen_cabinet_set()
