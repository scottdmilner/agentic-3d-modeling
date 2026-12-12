import math
import bmesh
import bpy
from mathutils import Vector

# ---------------------------------------------------------
# Clear default scene completely
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Material Creation Helper (Blender 5.0 compatible)
# ---------------------------------------------------------
def create_pastel_material(name, color_rgba, roughness=0.88):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color_rgba
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
    return mat

# Materials palette
mat_peach_pink = create_pastel_material("Mat_PeachPink", (0.96, 0.71, 0.67, 1.0))
mat_lavender   = create_pastel_material("Mat_Lavender",  (0.77, 0.70, 0.86, 1.0))
mat_blue       = create_pastel_material("Mat_PastelBlue",(0.64, 0.77, 0.88, 1.0))
mat_cream      = create_pastel_material("Mat_Cream",     (0.96, 0.94, 0.86, 1.0))
mat_pale_pink  = create_pastel_material("Mat_PalePink",  (0.96, 0.82, 0.85, 1.0))
mat_dot_white  = create_pastel_material("Mat_DotWhite",  (0.98, 0.96, 0.93, 1.0))
mat_border     = create_pastel_material("Mat_Border",    (0.94, 0.89, 0.84, 1.0))

materials_list = [
    mat_peach_pink,  # 0
    mat_lavender,    # 1
    mat_blue,        # 2
    mat_cream,       # 3
    mat_pale_pink,   # 4
    mat_dot_white,   # 5
    mat_border       # 6
]

# ---------------------------------------------------------
# Patchwork Grid Definition (6 columns x 8 rows)
# Dominant background: Peach-Pink (0)
# ---------------------------------------------------------
PATCH_LAYOUT = [
    [0, 1, 0, 3, 0, 2],
    [4, 0, 2, 0, 4, 0],
    [1, 3, 0, 4, 1, 3],
    [0, 0, 1, 0, 3, 0],
    [3, 2, 0, 1, 0, 4],
    [0, 4, 3, 0, 2, 0],
    [2, 0, 0, 4, 0, 1],
    [0, 1, 4, 0, 3, 0]
]

# Grid Parameters
NX_PATCHES = 6
NY_PATCHES = 8
SUBDIV_PER_PATCH = 6

NX_CELLS = NX_PATCHES * SUBDIV_PER_PATCH  # 36
NY_CELLS = NY_PATCHES * SUBDIV_PER_PATCH  # 48

WIDTH = 1.60
LENGTH = 2.15

# ---------------------------------------------------------
# Position & Surface Offset Functions
# ---------------------------------------------------------
def get_point_position(ix, iy, is_top=True):
    u = ix / float(NX_CELLS)
    v = iy / float(NY_CELLS)

    # Base X span
    x_base = (u - 0.5) * WIDTH

    # Patch local coords for puffiness calculation
    px = min(int(u * NX_PATCHES), NX_PATCHES - 1)
    py = min(int(v * NY_PATCHES), NY_PATCHES - 1)
    u_loc = (u * NX_PATCHES) - px
    v_loc = (v * NY_PATCHES) - py

    # Puff dome profile inside each patch cell
    puff_u = math.sin(u_loc * math.pi)
    puff_v = math.sin(v_loc * math.pi)
    puff_val = math.pow(max(0.0, puff_u * puff_v), 0.75)

    # Soft organic fabric wrinkles
    wrinkle = (
        0.005 * math.sin(x_base * 14.0 + v * 35.0) +
        0.003 * math.cos(x_base * 28.0 - v * 20.0) +
        0.002 * math.sin(x_base * 42.0 + v * 45.0)
    )

    # Fold profile along Y axis
    # The top end (v > 0.74) smoothly loops around 180 deg to form a folded cuff resting on top
    v_fold_start = 0.74
    v_bend_end = 0.84

    if v <= v_fold_start:
        t_flat = v / v_fold_start
        y_c = -1.0 + t_flat * 1.52
        z_c = 0.0
        dir_y = 0.0
        dir_z = 1.0
    elif v <= v_bend_end:
        t_bend = (v - v_fold_start) / (v_bend_end - v_fold_start)
        angle = t_bend * math.pi
        R = 0.062
        y_c = 0.52 + R * math.sin(angle)
        z_c = R - R * math.cos(angle)
        dir_y = math.sin(angle)
        dir_z = -math.cos(angle)
    else:
        t_flap = (v - v_bend_end) / (1.0 - v_bend_end)
        y_c = 0.52 - t_flap * 0.36
        z_c = 0.124
        dir_y = 0.0
        dir_z = -1.0  # Inverted orientation for folded layer

    half_thickness = 0.018
    h_puff = 0.020 * puff_val
    total_disp = half_thickness + h_puff + wrinkle

    if is_top:
        pos_x = x_base
        pos_y = y_c + dir_y * total_disp
        pos_z = z_c + dir_z * total_disp
    else:
        pos_x = x_base
        pos_y = y_c - dir_y * total_disp
        pos_z = z_c - dir_z * total_disp

    return Vector((pos_x, pos_y, pos_z))


# ---------------------------------------------------------
# Mesh Generation with BMesh
# ---------------------------------------------------------
bm = bmesh.new()

# Create vertex grids for top and bottom surfaces
grid_top = []
grid_bottom = []

for iy in range(NY_CELLS + 1):
    row_top = []
    row_bottom = []
    for ix in range(NX_CELLS + 1):
        pt_top = get_point_position(ix, iy, is_top=True)
        pt_bottom = get_point_position(ix, iy, is_top=False)
        row_top.append(bm.verts.new(pt_top))
        row_bottom.append(bm.verts.new(pt_bottom))
    grid_top.append(row_top)
    grid_bottom.append(row_bottom)

bm.verts.ensure_lookup_table()

# Construct Top Surface Quad Faces & Assign Patchwork Materials
for iy in range(NY_CELLS):
    v_norm = (iy + 0.5) / float(NY_CELLS)
    is_folded_back = (v_norm > 0.84)

    for ix in range(NX_CELLS):
        v1 = grid_top[iy][ix]
        v2 = grid_top[iy][ix + 1]
        v3 = grid_top[iy + 1][ix + 1]
        v4 = grid_top[iy + 1][ix]

        # Winding orientation based on fold state so normals point outwards
        if is_folded_back:
            face = bm.faces.new((v1, v4, v3, v2))
        else:
            face = bm.faces.new((v1, v2, v3, v4))

        # Determine Patchwork Material Assignment
        px = min(int((ix / float(NX_CELLS)) * NX_PATCHES), NX_PATCHES - 1)
        py = min(int((iy / float(NY_CELLS)) * NY_PATCHES), NY_PATCHES - 1)
        patch_type = PATCH_LAYOUT[py][px]

        lx = ix % SUBDIV_PER_PATCH
        ly = iy % SUBDIV_PER_PATCH

        mat_id = patch_type
        if patch_type == 1:  # Lavender Polka-Dot
            if (lx, ly) in [(1, 1), (1, 4), (4, 1), (4, 4), (2, 2), (3, 3)]:
                mat_id = 5  # White dot
        elif patch_type == 2:  # Blue Dotted Blocks
            if (lx, ly) in [(1, 2), (1, 3), (2, 1), (2, 4), (3, 1), (3, 4), (4, 2), (4, 3)]:
                mat_id = 5  # White dot

        face.material_index = mat_id

# Construct Bottom Surface Quad Faces
for iy in range(NY_CELLS):
    v_norm = (iy + 0.5) / float(NY_CELLS)
    is_folded_back = (v_norm > 0.84)

    for ix in range(NX_CELLS):
        v1 = grid_bottom[iy][ix]
        v2 = grid_bottom[iy][ix + 1]
        v3 = grid_bottom[iy + 1][ix + 1]
        v4 = grid_bottom[iy + 1][ix]

        if is_folded_back:
            face = bm.faces.new((v1, v2, v3, v4))
        else:
            face = bm.faces.new((v1, v4, v3, v2))
        
        face.material_index = 0  # Peach pink backing

# Construct Rim / Side Border Quad Faces around perimeter
# Min X border
for iy in range(NY_CELLS):
    v1 = grid_top[iy][0]
    v2 = grid_top[iy + 1][0]
    v3 = grid_bottom[iy + 1][0]
    v4 = grid_bottom[iy][0]
    face = bm.faces.new((v1, v4, v3, v2))
    face.material_index = 6

# Max X border
for iy in range(NY_CELLS):
    v1 = grid_top[iy][NX_CELLS]
    v2 = grid_top[iy + 1][NX_CELLS]
    v3 = grid_bottom[iy + 1][NX_CELLS]
    v4 = grid_bottom[iy][NX_CELLS]
    face = bm.faces.new((v1, v2, v3, v4))
    face.material_index = 6

# Min Y border (Bottom short end)
for ix in range(NX_CELLS):
    v1 = grid_top[0][ix]
    v2 = grid_top[0][ix + 1]
    v3 = grid_bottom[0][ix + 1]
    v4 = grid_bottom[0][ix]
    face = bm.faces.new((v1, v4, v3, v2))
    face.material_index = 6

# Max Y border (End of folded border cuff strip)
for ix in range(NX_CELLS):
    v1 = grid_top[NY_CELLS][ix]
    v2 = grid_top[NY_CELLS][ix + 1]
    v3 = grid_bottom[NY_CELLS][ix + 1]
    v4 = grid_bottom[NY_CELLS][ix]
    face = bm.faces.new((v1, v2, v3, v4))
    face.material_index = 6

# Recalculate mesh normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# ---------------------------------------------------------
# Build Mesh Object and Apply Modifiers
# ---------------------------------------------------------
mesh_data = bpy.data.meshes.new("ComforterMesh")
bm.to_mesh(mesh_data)
bm.free()

# Assign materials to mesh
for mat in materials_list:
    mesh_data.materials.append(mat)

# Smooth shading across all polygons
mesh_data.polygons.foreach_set('use_smooth', [True] * len(mesh_data.polygons))

comforter_obj = bpy.data.objects.new("Comforter", mesh_data)
bpy.context.collection.objects.link(comforter_obj)

# Add Subdivision Surface Modifier for soft, plush appearance
subsurf = comforter_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Select and set as active object
bpy.ops.object.select_all(action='DESELECT')
comforter_obj.select_set(True)
bpy.context.view_layer.objects.active = comforter_obj
