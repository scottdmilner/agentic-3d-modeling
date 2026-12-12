import math
import bpy

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_light_wood_material():
    mat = bpy.data.materials.new(name="LightWoodMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Warm light wood tone (Scandinavian oak / pine look)
        bsdf.inputs['Base Color'].default_value = (0.84, 0.72, 0.58, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    return mat

def create_box(name, size, location, rotation=(0, 0, 0), material=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = name
    box.scale = size
    box.location = location
    box.rotation_euler = rotation
    
    # Apply scale so bevel modifiers evaluate uniformly
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    
    if material:
        box.data.materials.append(material)
    return box

def build_cell_shelf_unit():
    clear_scene()
    wood_mat = create_light_wood_material()
    
    # Unit Overall Dimensions (in meters)
    W = 2.30            # Total width
    H = 1.38            # Total height
    D = 0.36            # Total depth
    
    ROWS = 3            # Number of grid rows
    COLS = 5            # Number of grid columns
    
    FRAME_THICK = 0.025 # Outer frame thickness (2.5 cm)
    GRID_THICK = 0.020  # Main vertical/horizontal shelf thickness (2.0 cm)
    DIAG_THICK = 0.012  # Diagonal divider thickness (1.2 cm)
    PLINTH_H = 0.070    # Base plinth height (7.0 cm)
    PLINTH_INSET = 0.025# Base plinth setback
    BACK_THICK = 0.008  # Back panel thickness (0.8 cm)
    DIAG_SETBACK = 0.018# Front setback for diagonal cross dividers
    
    all_parts = []
    
    # 1. Base Plinth
    plinth_size = (W - 2 * PLINTH_INSET, D - 2 * PLINTH_INSET, PLINTH_H)
    plinth_loc = (0.0, 0.0, PLINTH_H / 2.0)
    all_parts.append(create_box("Plinth", plinth_size, plinth_loc, material=wood_mat))
    
    # Main Unit Bounds (above plinth)
    body_z_bottom = PLINTH_H
    body_h = H - PLINTH_H
    
    # 2. Outer Frame
    # Bottom board
    b_size = (W, D, FRAME_THICK)
    b_loc = (0.0, 0.0, body_z_bottom + FRAME_THICK / 2.0)
    all_parts.append(create_box("Frame_Bottom", b_size, b_loc, material=wood_mat))
    
    # Top board
    t_size = (W, D, FRAME_THICK)
    t_loc = (0.0, 0.0, H - FRAME_THICK / 2.0)
    all_parts.append(create_box("Frame_Top", t_size, t_loc, material=wood_mat))
    
    # Side boards (Left & Right)
    side_h = body_h - 2 * FRAME_THICK
    side_z = body_z_bottom + FRAME_THICK + side_h / 2.0
    
    l_size = (FRAME_THICK, D, side_h)
    l_loc = (-W / 2.0 + FRAME_THICK / 2.0, 0.0, side_z)
    all_parts.append(create_box("Frame_Left", l_size, l_loc, material=wood_mat))
    
    r_size = (FRAME_THICK, D, side_h)
    r_loc = (W / 2.0 - FRAME_THICK / 2.0, 0.0, side_z)
    all_parts.append(create_box("Frame_Right", r_size, r_loc, material=wood_mat))
    
    # 3. Back Panel (recessed backboard)
    inner_w = W - 2 * FRAME_THICK
    inner_h = side_h
    back_loc_y = D / 2.0 - BACK_THICK / 2.0 - 0.004
    back_size = (inner_w, BACK_THICK, inner_h)
    back_loc = (0.0, back_loc_y, side_z)
    all_parts.append(create_box("Back_Panel", back_size, back_loc, material=wood_mat))
    
    # 4. Main Grid Dividers
    cell_w = (inner_w - (COLS - 1) * GRID_THICK) / COLS
    cell_h = (inner_h - (ROWS - 1) * GRID_THICK) / ROWS
    grid_depth = D - BACK_THICK - 0.008
    grid_y_loc = -BACK_THICK / 2.0
    
    # Horizontal Shelves
    for r in range(1, ROWS):
        z_pos = body_z_bottom + FRAME_THICK + r * cell_h + (r - 0.5) * GRID_THICK
        h_size = (inner_w, grid_depth, GRID_THICK)
        h_loc = (0.0, grid_y_loc, z_pos)
        all_parts.append(create_box(f"Shelf_H_{r}", h_size, h_loc, material=wood_mat))
        
    # Vertical Partitions
    for c in range(1, COLS):
        x_pos = -W / 2.0 + FRAME_THICK + c * cell_w + (c - 0.5) * GRID_THICK
        v_size = (GRID_THICK, grid_depth, inner_h)
        v_loc = (x_pos, grid_y_loc, side_z)
        all_parts.append(create_box(f"Shelf_V_{c}", v_size, v_loc, material=wood_mat))
        
    # 5. Diagonal Cross-Dividers (X-shape inside each cell)
    diag_depth = D - BACK_THICK - DIAG_SETBACK
    diag_y_loc = -DIAG_SETBACK / 2.0
    theta = math.atan2(cell_h, cell_w)
    diag_len = math.hypot(cell_w, cell_h)
    
    for r in range(ROWS):
        cell_z = body_z_bottom + FRAME_THICK + r * (cell_h + GRID_THICK) + cell_h / 2.0
        for c in range(COLS):
            cell_x = -W / 2.0 + FRAME_THICK + c * (cell_w + GRID_THICK) + cell_w / 2.0
            
            # Board 1: Continuous diagonal (Bottom-Left to Top-Right)
            d1_size = (diag_len, diag_depth, DIAG_THICK)
            d1_loc = (cell_x, diag_y_loc, cell_z)
            d1_rot = (0.0, -theta, 0.0)
            all_parts.append(create_box(f"Diag1_{r}_{c}", d1_size, d1_loc, d1_rot, material=wood_mat))
            
            # Board 2 & 3: Split diagonals (Top-Left to Bottom-Right, meeting central board)
            half_len = (diag_len - DIAG_THICK) / 2.0
            dist = (diag_len / 4.0) + (DIAG_THICK / 4.0)
            
            # Top-Left Segment
            tl_x = cell_x - dist * math.cos(theta)
            tl_z = cell_z + dist * math.sin(theta)
            d2_size = (half_len, diag_depth, DIAG_THICK)
            d2_loc = (tl_x, diag_y_loc, tl_z)
            d2_rot = (0.0, theta, 0.0)
            all_parts.append(create_box(f"Diag2_TL_{r}_{c}", d2_size, d2_loc, d2_rot, material=wood_mat))
            
            # Bottom-Right Segment
            br_x = cell_x + dist * math.cos(theta)
            br_z = cell_z - dist * math.sin(theta)
            d3_size = (half_len, diag_depth, DIAG_THICK)
            d3_loc = (br_x, diag_y_loc, br_z)
            d3_rot = (0.0, theta, 0.0)
            all_parts.append(create_box(f"Diag3_BR_{r}_{c}", d3_size, d3_loc, d3_rot, material=wood_mat))

    # 6. Join into a single unified object & apply refined beveling
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_parts:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = all_parts[0]
    bpy.ops.object.join()
    
    final_unit = bpy.context.active_object
    final_unit.name = "Cell_Shelf_Unit"
    
    # Add subtle edge bevel for realism
    bevel_mod = final_unit.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0025
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)
    
    # Shade Smooth with clean edges
    bpy.ops.object.shade_smooth()

build_cell_shelf_unit()