import math
import bpy
import bmesh

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)

def create_light_wood_material():
    mat = bpy.data.materials.new(name="LightWoodMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.82, 0.70, 0.54, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.38
    return mat

def add_box_to_bmesh(bm, location, size, angle_xz=0.0):
    """Adds a 6-quad manifold cuboid to bmesh with optional rotation in the X-Z plane."""
    dx, dy, dz = size
    half_x, half_y, half_z = dx / 2.0, dy / 2.0, dz / 2.0
    
    local_coords = [
        (-half_x, -half_y, -half_z),
        ( half_x, -half_y, -half_z),
        ( half_x,  half_y, -half_z),
        (-half_x,  half_y, -half_z),
        (-half_x, -half_y,  half_z),
        ( half_x, -half_y,  half_z),
        ( half_x,  half_y,  half_z),
        (-half_x,  half_y,  half_z),
    ]
    
    cos_a = math.cos(angle_xz)
    sin_a = math.sin(angle_xz)
    
    bm_verts = []
    for x, y, z in local_coords:
        rx = x * cos_a - z * sin_a
        ry = y
        rz = x * sin_a + z * cos_a
        
        wx = rx + location[0]
        wy = ry + location[1]
        wz = rz + location[2]
        
        bm_verts.append(bm.verts.new((wx, wy, wz)))
        
    faces_indices = [
        (0, 3, 2, 1), # Bottom (-Z)
        (4, 5, 6, 7), # Top (+Z)
        (0, 1, 5, 4), # Front (-Y)
        (2, 3, 7, 6), # Back (+Y)
        (0, 4, 7, 3), # Left (-X)
        (1, 2, 6, 5), # Right (+X)
    ]
    
    for f_ind in faces_indices:
        bm.faces.new([bm_verts[i] for i in f_ind])

def build_cell_shelf_unit():
    clear_scene()
    wood_mat = create_light_wood_material()
    
    # Overall Dimensions (meters)
    W = 2.40          # Overall Width
    H = 1.35          # Overall Height
    D = 0.36          # Overall Depth
    
    COLS = 5
    ROWS = 3
    
    PLINTH_H = 0.08
    PLINTH_INSET_X = 0.035
    PLINTH_INSET_Y = 0.025
    
    FRAME_THICK = 0.025
    GRID_THICK = 0.020
    DIAG_THICK = 0.012
    BACK_THICK = 0.008
    DIAG_SETBACK = 0.016
    
    W_inner = W - 2 * FRAME_THICK
    H_inner = (H - PLINTH_H) - 2 * FRAME_THICK
    
    cell_w = (W_inner - (COLS - 1) * GRID_THICK) / COLS
    cell_h = (H_inner - (ROWS - 1) * GRID_THICK) / ROWS
    
    bm = bmesh.new()
    
    # 1. Base Plinth
    plinth_size = (W - 2 * PLINTH_INSET_X, D - 2 * PLINTH_INSET_Y, PLINTH_H)
    plinth_loc = (0.0, 0.0, PLINTH_H / 2.0)
    add_box_to_bmesh(bm, plinth_loc, plinth_size)
    
    # Frame Z boundaries
    z_frame_bottom = PLINTH_H
    z_frame_top = H
    
    # 2. Outer Frame
    # Bottom board
    add_box_to_bmesh(bm, (0.0, 0.0, z_frame_bottom + FRAME_THICK / 2.0), (W, D, FRAME_THICK))
    # Top board
    add_box_to_bmesh(bm, (0.0, 0.0, z_frame_top - FRAME_THICK / 2.0), (W, D, FRAME_THICK))
    # Left side board
    side_h = z_frame_top - z_frame_bottom
    add_box_to_bmesh(bm, (-W / 2.0 + FRAME_THICK / 2.0, 0.0, z_frame_bottom + side_h / 2.0), (FRAME_THICK, D, side_h))
    # Right side board
    add_box_to_bmesh(bm, (W / 2.0 - FRAME_THICK / 2.0, 0.0, z_frame_bottom + side_h / 2.0), (FRAME_THICK, D, side_h))
    
    # 3. Back Panel
    inner_z_start = z_frame_bottom + FRAME_THICK
    back_y = D / 2.0 - BACK_THICK / 2.0
    add_box_to_bmesh(bm, (0.0, back_y, inner_z_start + H_inner / 2.0), (W_inner, BACK_THICK, H_inner))
    
    # 4. Horizontal Shelves
    grid_depth = D - BACK_THICK
    grid_y_center = -BACK_THICK / 2.0
    
    for r in range(1, ROWS):
        z_shelf = inner_z_start + r * cell_h + (r - 0.5) * GRID_THICK
        add_box_to_bmesh(bm, (0.0, grid_y_center, z_shelf), (W_inner, grid_depth, GRID_THICK))
        
    # 5. Vertical Dividers
    for r in range(ROWS):
        z_cell_bot = inner_z_start + r * (cell_h + GRID_THICK)
        z_cell_center = z_cell_bot + cell_h / 2.0
        
        for c in range(1, COLS):
            x_div = -W_inner / 2.0 + c * cell_w + (c - 0.5) * GRID_THICK
            add_box_to_bmesh(bm, (x_div, grid_y_center, z_cell_center), (GRID_THICK, grid_depth, cell_h))
            
    # 6. Diagonal Cross Dividers inside cells (Clean 6-quad rotated beam topology)
    diag_y_front = -D / 2.0 + DIAG_SETBACK
    diag_y_back = D / 2.0 - BACK_THICK
    diag_depth = diag_y_back - diag_y_front
    diag_y_center = (diag_y_front + diag_y_back) / 2.0
    
    diag_theta = math.atan2(cell_h, cell_w)
    diag_len = math.sqrt(cell_w**2 + cell_h**2)
    diag_size = (diag_len, diag_depth, DIAG_THICK)
    
    for r in range(ROWS):
        z_cell_bot = inner_z_start + r * (cell_h + GRID_THICK)
        cz = z_cell_bot + cell_h / 2.0
        
        for c in range(COLS):
            x_cell_left = -W_inner / 2.0 + c * (cell_w + GRID_THICK)
            cx = x_cell_left + cell_w / 2.0
            
            # Beam 1: Bottom-Left to Top-Right
            add_box_to_bmesh(bm, (cx, diag_y_center, cz), diag_size, angle_xz=diag_theta)
            # Beam 2: Top-Left to Bottom-Right
            add_box_to_bmesh(bm, (cx, diag_y_center, cz), diag_size, angle_xz=-diag_theta)

    bm.normal_update()
    
    mesh = bpy.data.meshes.new("Cell_Shelf_Unit_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    unit_obj = bpy.data.objects.new("Cell_Shelf_Unit", mesh)
    bpy.context.collection.objects.link(unit_obj)
    
    if wood_mat:
        unit_obj.data.materials.append(wood_mat)
        
    bpy.context.view_layer.objects.active = unit_obj
    unit_obj.select_set(True)
    
    # Edge bevel modifier for smooth crisp wooden edges
    bevel_mod = unit_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(30)

build_cell_shelf_unit()