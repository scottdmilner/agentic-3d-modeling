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
    
    # Consistent outward face winding order for clean quad topology
    faces_indices = [
        (0, 3, 2, 1), # Bottom (-Z)
        (4, 5, 6, 7), # Top (+Z)
        (0, 1, 5, 4), # Front (-Y)
        (2, 3, 7, 6), # Back (+Y)
        (0, 4, 7, 3), # Left (-X)
        (1, 2, 6, 5)  # Right (+X)
    ]
    new_faces = []
    for fi in faces_indices:
        f = bm.faces.new([bm_verts[i] for i in fi])
        new_faces.append(f)
    return new_faces

def build_cell_shelf_unit():
    clear_scene()
    wood_mat = create_light_wood_material()
    
    # Shelf Unit Overall Dimensions (meters)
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
    DIAG_SETBACK = 0.015# Front setback for diagonal cross dividers
    
    body_h = H - PLINTH_H
    inner_w = W - 2.0 * FRAME_THICK
    inner_h = body_h - 2.0 * FRAME_THICK
    
    cell_w = (inner_w - (COLS - 1) * GRID_THICK) / COLS
    cell_h = (inner_h - (ROWS - 1) * GRID_THICK) / ROWS
    
    bm = bmesh.new()

    # 1. Base Plinth
    plinth_size = (W - 2.0 * PLINTH_INSET, D - 2.0 * PLINTH_INSET, PLINTH_H)
    plinth_loc = (0.0, 0.0, PLINTH_H / 2.0)
    add_box_to_bm(bm, plinth_size, plinth_loc)

    # 2. Outer Frame
    # Top Panel
    add_box_to_bm(
        bm,
        (W, D, FRAME_THICK),
        (0.0, 0.0, PLINTH_H + body_h - FRAME_THICK / 2.0)
    )
    # Bottom Panel
    add_box_to_bm(
        bm,
        (W, D, FRAME_THICK),
        (0.0, 0.0, PLINTH_H + FRAME_THICK / 2.0)
    )
    # Left Side Panel
    add_box_to_bm(
        bm,
        (FRAME_THICK, D, inner_h),
        (-W / 2.0 + FRAME_THICK / 2.0, 0.0, PLINTH_H + FRAME_THICK + inner_h / 2.0)
    )
    # Right Side Panel
    add_box_to_bm(
        bm,
        (FRAME_THICK, D, inner_h),
        (+W / 2.0 - FRAME_THICK / 2.0, 0.0, PLINTH_H + FRAME_THICK + inner_h / 2.0)
    )

    # 3. Back Panel
    add_box_to_bm(
        bm,
        (inner_w, BACK_THICK, inner_h),
        (0.0, D / 2.0 - BACK_THICK / 2.0, PLINTH_H + FRAME_THICK + inner_h / 2.0)
    )

    # Depth for inner shelves and dividers
    shelf_depth = D - BACK_THICK
    shelf_y = -BACK_THICK / 2.0

    # 4. Continuous Horizontal Inner Shelves
    for r in range(1, ROWS):
        shelf_z = PLINTH_H + FRAME_THICK + r * cell_h + (r - 0.5) * GRID_THICK
        add_box_to_bm(
            bm,
            (inner_w, shelf_depth, GRID_THICK),
            (0.0, shelf_y, shelf_z)
        )

    # 5. Vertical Inner Partitions (fitted per row)
    for r in range(ROWS):
        part_z = PLINTH_H + FRAME_THICK + r * (cell_h + GRID_THICK) + cell_h / 2.0
        for c in range(1, COLS):
            part_x = -inner_w / 2.0 + c * cell_w + (c - 0.5) * GRID_THICK
            add_box_to_bm(
                bm,
                (GRID_THICK, shelf_depth, cell_h),
                (part_x, shelf_y, part_z)
            )

    # 6. Diagonal Cross-Dividers inside EACH Cell Compartment
    diag_depth = D - BACK_THICK - DIAG_SETBACK
    diag_y = -BACK_THICK / 2.0 - DIAG_SETBACK / 2.0
    theta = math.atan2(cell_h, cell_w)
    diag_len = math.hypot(cell_w, cell_h)
    half_len = (diag_len - DIAG_THICK) / 2.0
    dist = (diag_len + DIAG_THICK) / 4.0

    for r in range(ROWS):
        cell_z = PLINTH_H + FRAME_THICK + r * (cell_h + GRID_THICK) + cell_h / 2.0
        for c in range(COLS):
            cell_x = -inner_w / 2.0 + c * (cell_w + GRID_THICK) + cell_w / 2.0

            # Main diagonal board (Bottom-Left to Top-Right)
            add_box_to_bm(
                bm,
                (diag_len, diag_depth, DIAG_THICK),
                (cell_x, diag_y, cell_z),
                (0.0, -theta, 0.0)
            )

            # Top-Left half diagonal segment
            tl_x = cell_x - dist * math.cos(theta)
            tl_z = cell_z + dist * math.sin(theta)
            add_box_to_bm(
                bm,
                (half_len, diag_depth, DIAG_THICK),
                (tl_x, diag_y, tl_z),
                (0.0, theta, 0.0)
            )

            # Bottom-Right half diagonal segment
            br_x = cell_x + dist * math.cos(theta)
            br_z = cell_z - dist * math.sin(theta)
            add_box_to_bm(
                bm,
                (half_len, diag_depth, DIAG_THICK),
                (br_x, diag_y, br_z),
                (0.0, theta, 0.0)
            )

    # Finalize Mesh and Object
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    mesh = bpy.data.meshes.new(name="Cell_Shelf_Unit_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    final_unit = bpy.data.objects.new("Cell_Shelf_Unit", mesh)
    bpy.context.collection.objects.link(final_unit)
    bpy.context.view_layer.objects.active = final_unit
    final_unit.select_set(True)

    final_unit.data.materials.append(wood_mat)

    # Bevel Modifier for subtle corner rounding
    bevel_mod = final_unit.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    for poly in final_unit.data.polygons:
        poly.use_smooth = True

build_cell_shelf_unit()