import math
import bpy
import bmesh
import mathutils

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
        bsdf.inputs['Base Color'].default_value = (0.84, 0.72, 0.58, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    return mat

def add_box_to_bm(bm, size, loc, rot=(0.0, 0.0, 0.0)):
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    rot_m = mathutils.Euler(rot).to_matrix().to_4x4()
    trans_m = mathutils.Matrix.Translation(loc)
    mat = trans_m @ rot_m
    
    local_verts = [
        (-sx, -sy, -sz), (+sx, -sy, -sz), (+sx, +sy, -sz), (-sx, +sy, -sz),
        (-sx, -sy, +sz), (+sx, -sy, +sz), (+sx, +sy, +sz), (-sx, +sy, +sz)
    ]
    bm_verts = [bm.verts.new(mat @ mathutils.Vector(v)) for v in local_verts]
    
    faces_indices = [
        (0, 1, 2, 3), # Bottom
        (4, 7, 6, 5), # Top
        (0, 3, 7, 4), # Front
        (1, 5, 6, 2), # Right
        (2, 6, 7, 3), # Back
        (0, 4, 5, 1)  # Left
    ]
    new_faces = []
    for fi in faces_indices:
        f = bm.faces.new([bm_verts[i] for i in fi])
        new_faces.append(f)
    return new_faces

def build_cell_shelf_unit():
    clear_scene()
    wood_mat = create_light_wood_material()
    
    # Dimensions (meters)
    W = 2.30            # Total width
    H = 1.38            # Total height
    D = 0.36            # Total depth
    
    ROWS = 3            # Grid rows
    COLS = 5            # Grid columns
    
    FRAME_THICK = 0.025 # Outer frame thickness (2.5 cm)
    GRID_THICK = 0.020  # Internal shelf/partition thickness (2.0 cm)
    DIAG_THICK = 0.012  # Diagonal divider thickness (1.2 cm)
    PLINTH_H = 0.070    # Base plinth height (7 cm)
    PLINTH_INSET = 0.025# Base plinth setback
    BACK_THICK = 0.008  # Back panel thickness (0.8 cm)
    DIAG_SETBACK = 0.018# Front setback for diagonal cross dividers
    
    body_h = H - PLINTH_H
    inner_w = W - 2 * FRAME_THICK
    inner_h = body_h - 2 * FRAME_THICK
    
    cell_w = (inner_w - (COLS - 1) * GRID_THICK) / COLS
    cell_h = (inner_h - (ROWS - 1) * GRID_THICK) / ROWS
    
    # Grid coordinates for procedural extraction of connected cabinet body
    x_coords = [-W / 2.0, -W / 2.0 + FRAME_THICK]
    x = -W / 2.0 + FRAME_THICK
    for c in range(COLS):
        x += cell_w
        x_coords.append(x)
        if c < COLS - 1:
            x += GRID_THICK
            x_coords.append(x)
            
    z_coords = [PLINTH_H, PLINTH_H + FRAME_THICK]
    z = PLINTH_H + FRAME_THICK
    for r in range(ROWS):
        z += cell_h
        z_coords.append(z)
        if r < ROWS - 1:
            z += GRID_THICK
            z_coords.append(z)
            
    y_coords = [-D / 2.0, D / 2.0 - BACK_THICK, D / 2.0]
    
    nx = len(x_coords) - 1
    ny = len(y_coords) - 1
    nz = len(z_coords) - 1
    
    def is_solid(ix, iy, iz):
        if ix < 0 or ix >= nx or iy < 0 or iy >= ny or iz < 0 or iz >= nz:
            return False
        if iy == 1: # Back panel layer
            return True
        # iy == 0 (front shelf/cell layer)
        is_cell_x = (ix % 2 == 1)
        is_cell_z = (iz % 2 == 1)
        if is_cell_x and is_cell_z:
            return False # Hollow cell compartment
        return True

    bm = bmesh.new()
    vert_dict = {}
    
    def get_vert(i, j, k):
        key = (i, j, k)
        if key not in vert_dict:
            vert_dict[key] = bm.verts.new((x_coords[i], y_coords[j], z_coords[k]))
        return vert_dict[key]
        
    def add_quad(v0_key, v1_key, v2_key, v3_key):
        v0 = get_vert(*v0_key)
        v1 = get_vert(*v1_key)
        v2 = get_vert(*v2_key)
        v3 = get_vert(*v3_key)
        try:
            bm.faces.new((v0, v1, v2, v3))
        except ValueError:
            pass

    # Extrude main cabinet body as connected 3D manifold grid
    # 1. X-directional boundary faces
    for i in range(nx + 1):
        for j in range(ny):
            for k in range(nz):
                s_left = is_solid(i - 1, j, k)
                s_right = is_solid(i, j, k)
                if s_left != s_right:
                    if s_left:
                        add_quad((i, j, k), (i, j+1, k), (i, j+1, k+1), (i, j, k+1))
                    else:
                        add_quad((i, j, k), (i, j, k+1), (i, j+1, k+1), (i, j+1, k))

    # 2. Y-directional boundary faces
    for i in range(nx):
        for j in range(ny + 1):
            for k in range(nz):
                s_back = is_solid(i, j - 1, k)
                s_front = is_solid(i, j, k)
                if s_back != s_front:
                    if s_back:
                        add_quad((i, j, k), (i, j, k+1), (i+1, j, k+1), (i+1, j, k))
                    else:
                        add_quad((i, j, k), (i+1, j, k), (i+1, j, k+1), (i, j, k+1))

    # 3. Z-directional boundary faces
    for i in range(nx):
        for j in range(ny):
            for k in range(nz + 1):
                s_below = is_solid(i, j, k - 1)
                s_above = is_solid(i, j, k)
                if s_below != s_above:
                    if s_below:
                        add_quad((i, j, k), (i+1, j, k), (i+1, j+1, k), (i, j+1, k))
                    else:
                        add_quad((i, j, k), (i, j+1, k), (i+1, j+1, k), (i+1, j, k))

    # Add Plinth
    plinth_size = (W - 2 * PLINTH_INSET, D - 2 * PLINTH_INSET, PLINTH_H)
    plinth_loc = (0.0, 0.0, PLINTH_H / 2.0)
    add_box_to_bm(bm, plinth_size, plinth_loc)

    # Add Diagonal Cross-Dividers inside cells
    diag_depth = D - BACK_THICK - DIAG_SETBACK
    diag_y_loc = -DIAG_SETBACK / 2.0
    theta = math.atan2(cell_h, cell_w)
    diag_len = math.hypot(cell_w, cell_h)
    half_len = (diag_len - DIAG_THICK) / 2.0
    dist = (diag_len / 4.0) + (DIAG_THICK / 4.0)

    for r in range(ROWS):
        cell_z = z_coords[1 + 2 * r] + cell_h / 2.0
        for c in range(COLS):
            cell_x = x_coords[1 + 2 * c] + cell_w / 2.0

            # Main continuous diagonal board (BL to TR)
            d1_size = (diag_len, diag_depth, DIAG_THICK)
            d1_loc = (cell_x, diag_y_loc, cell_z)
            d1_rot = (0.0, -theta, 0.0)
            add_box_to_bm(bm, d1_size, d1_loc, d1_rot)

            # Top-Left half diagonal segment
            tl_x = cell_x - dist * math.cos(theta)
            tl_z = cell_z + dist * math.sin(theta)
            d2_size = (half_len, diag_depth, DIAG_THICK)
            d2_loc = (tl_x, diag_y_loc, tl_z)
            d2_rot = (0.0, theta, 0.0)
            add_box_to_bm(bm, d2_size, d2_loc, d2_rot)

            # Bottom-Right half diagonal segment
            br_x = cell_x + dist * math.cos(theta)
            br_z = cell_z - dist * math.sin(theta)
            d3_size = (half_len, diag_depth, DIAG_THICK)
            d3_loc = (br_x, diag_y_loc, br_z)
            d3_rot = (0.0, theta, 0.0)
            add_box_to_bm(bm, d3_size, d3_loc, d3_rot)

    # Recalculate face normals for clean outward orientation
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new(name="Cell_Shelf_Unit_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    final_unit = bpy.data.objects.new("Cell_Shelf_Unit", mesh)
    bpy.context.collection.objects.link(final_unit)
    bpy.context.view_layer.objects.active = final_unit
    final_unit.select_set(True)

    final_unit.data.materials.append(wood_mat)

    # Subtle bevel for edge realism
    bevel_mod = final_unit.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)
    bevel_mod.miter_outer = 'MITER_ARC'

    for poly in final_unit.data.polygons:
        poly.use_smooth = True

build_cell_shelf_unit()
