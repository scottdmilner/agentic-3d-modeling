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

def create_box(name, location, size, material=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    if material:
        obj.data.materials.append(material)
    return obj

def add_x_divider_to_bmesh(bm, cell_w, cell_h, cx, cz, y_front, y_back, t):
    theta = math.atan2(cell_h, cell_w)
    sin_t = math.sin(theta)
    cos_t = math.cos(theta)
    
    half_w = cell_w / 2.0
    half_h = cell_h / 2.0
    
    dt_sin = t / (2.0 * sin_t)
    dt_cos = t / (2.0 * cos_t)
    
    # 12 2D vertex positions (x, z) relative to cell center (cx, cz)
    p_C0  = (cx - dt_sin,          cz)
    p_C1  = (cx,                   cz + dt_cos)
    p_C2  = (cx + dt_sin,          cz)
    p_C3  = (cx,                   cz - dt_cos)
    
    p_TR1 = (cx + half_w,          cz + half_h - dt_cos)
    p_TR2 = (cx + half_w - dt_sin, cz + half_h)
    
    p_TL1 = (cx - half_w + dt_sin, cz + half_h)
    p_TL2 = (cx - half_w,          cz + half_h - dt_cos)
    
    p_BL1 = (cx - half_w,          cz - half_h + dt_cos)
    p_BL2 = (cx - half_w + dt_sin, cz - half_h)
    
    p_BR1 = (cx + half_w - dt_sin, cz - half_h)
    p_BR2 = (cx + half_w,          cz - half_h + dt_cos)
    
    coords_2d = [
        p_C0, p_C1, p_C2, p_C3,
        p_TR1, p_TR2, p_TL1, p_TL2,
        p_BL1, p_BL2, p_BR1, p_BR2
    ]
    
    v_front = [bm.verts.new((x, y_front, z)) for x, z in coords_2d]
    v_back  = [bm.verts.new((x, y_back,  z)) for x, z in coords_2d]
    
    # 5 quad regions forming the continuous X-divider
    quads_2d = [
        (0, 3, 2, 1),    # Center rhombus
        (2, 4, 5, 1),    # Top-Right arm
        (1, 6, 7, 0),    # Top-Left arm
        (0, 8, 9, 3),    # Bottom-Left arm
        (3, 10, 11, 2)   # Bottom-Right arm
    ]
    
    # Front faces (-Y side)
    for q in quads_2d:
        bm.faces.new((v_front[q[3]], v_front[q[2]], v_front[q[1]], v_front[q[0]]))
        
    # Back faces (+Y side)
    for q in quads_2d:
        bm.faces.new((v_back[q[0]], v_back[q[1]], v_back[q[2]], v_back[q[3]]))
        
    # 12 outer boundary side faces connecting front to back
    boundary_ring = [
        (4, 5),   # TR cut
        (5, 1),   # TR top
        (1, 6),   # TL top
        (6, 7),   # TL cut
        (7, 0),   # TL left
        (0, 8),   # BL left
        (8, 9),   # BL cut
        (9, 3),   # BL bot
        (3, 10),  # BR bot
        (10, 11), # BR cut
        (11, 2),  # BR right
        (2, 4)    # TR right
    ]
    
    for i1, i2 in boundary_ring:
        bm.faces.new((v_front[i1], v_front[i2], v_back[i2], v_back[i1]))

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
    
    all_objects = []
    
    # 1. Base Plinth
    plinth_size = (W - 2 * PLINTH_INSET_X, D - 2 * PLINTH_INSET_Y, PLINTH_H)
    plinth_loc = (0.0, 0.0, PLINTH_H / 2.0)
    all_objects.append(create_box("Plinth", plinth_loc, plinth_size, material=wood_mat))
    
    # Frame & Grid vertical Z boundaries
    z_frame_bottom = PLINTH_H
    z_frame_top = H
    
    # 2. Outer Frame
    # Bottom board
    all_objects.append(create_box(
        "Frame_Bottom",
        (0.0, 0.0, z_frame_bottom + FRAME_THICK / 2.0),
        (W, D, FRAME_THICK),
        material=wood_mat
    ))
    # Top board
    all_objects.append(create_box(
        "Frame_Top",
        (0.0, 0.0, z_frame_top - FRAME_THICK / 2.0),
        (W, D, FRAME_THICK),
        material=wood_mat
    ))
    # Left side board
    side_h = z_frame_top - z_frame_bottom
    all_objects.append(create_box(
        "Frame_Left",
        (-W / 2.0 + FRAME_THICK / 2.0, 0.0, z_frame_bottom + side_h / 2.0),
        (FRAME_THICK, D, side_h),
        material=wood_mat
    ))
    # Right side board
    all_objects.append(create_box(
        "Frame_Right",
        (W / 2.0 - FRAME_THICK / 2.0, 0.0, z_frame_bottom + side_h / 2.0),
        (FRAME_THICK, D, side_h),
        material=wood_mat
    ))
    
    # 3. Back Panel
    inner_z_start = z_frame_bottom + FRAME_THICK
    back_y = D / 2.0 - BACK_THICK / 2.0
    grid_depth = D - BACK_THICK
    grid_y_center = -BACK_THICK / 2.0
    
    all_objects.append(create_box(
        "Back_Panel",
        (0.0, back_y, inner_z_start + H_inner / 2.0),
        (W_inner, BACK_THICK, H_inner),
        material=wood_mat
    ))
    
    # 4. Horizontal Shelves
    for r in range(1, ROWS):
        z_shelf = inner_z_start + r * cell_h + (r - 0.5) * GRID_THICK
        all_objects.append(create_box(
            f"Shelf_{r}",
            (0.0, grid_y_center, z_shelf),
            (W_inner, grid_depth, GRID_THICK),
            material=wood_mat
        ))
        
    # 5. Vertical Dividers
    for r in range(ROWS):
        z_cell_bot = inner_z_start + r * (cell_h + GRID_THICK)
        z_cell_center = z_cell_bot + cell_h / 2.0
        
        for c in range(1, COLS):
            x_div = -W_inner / 2.0 + c * cell_w + (c - 0.5) * GRID_THICK
            all_objects.append(create_box(
                f"Vert_Divider_{r}_{c}",
                (x_div, grid_y_center, z_cell_center),
                (GRID_THICK, grid_depth, cell_h),
                material=wood_mat
            ))
            
    # 6. Diagonal Cross Dividers inside cells (Manifold pure quad mesh)
    diag_bm = bmesh.new()
    diag_y_front = -D / 2.0 + DIAG_SETBACK
    diag_y_back = D / 2.0 - BACK_THICK
    
    for r in range(ROWS):
        z_cell_bot = inner_z_start + r * (cell_h + GRID_THICK)
        cz = z_cell_bot + cell_h / 2.0
        
        for c in range(COLS):
            x_cell_left = -W_inner / 2.0 + c * (cell_w + GRID_THICK)
            cx = x_cell_left + cell_w / 2.0
            
            add_x_divider_to_bmesh(
                diag_bm, cell_w, cell_h, cx, cz,
                diag_y_front, diag_y_back, DIAG_THICK
            )
            
    diag_bm.normal_update()
    diag_mesh = bpy.data.meshes.new("Diagonal_Dividers_Mesh")
    diag_bm.to_mesh(diag_mesh)
    diag_bm.free()
    
    diag_obj = bpy.data.objects.new("Diagonal_Dividers", diag_mesh)
    bpy.context.collection.objects.link(diag_obj)
    if wood_mat:
        diag_obj.data.materials.append(wood_mat)
    all_objects.append(diag_obj)
    
    # 7. Join all geometry into single cohesive object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = all_objects[0]
    bpy.ops.object.join()
    
    final_unit = bpy.context.active_object
    final_unit.name = "Cell_Shelf_Unit"
    
    # Edge bevel modifier for smooth crisp wooden edges
    bevel_mod = final_unit.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(30)

build_cell_shelf_unit()