import bpy
import bmesh
import math
from mathutils import Vector

# Clear scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def create_materials():
    mats = {}

    # 1. PeachPink (Dominant Background)
    mat_peach = bpy.data.materials.new(name="PeachPink")
    mat_peach.use_nodes = True
    bsdf_p = mat_peach.node_tree.nodes.get("Principled BSDF")
    bsdf_p.inputs["Base Color"].default_value = (0.95, 0.64, 0.58, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.8
    mats["PeachPink"] = mat_peach

    # 2. LavenderDots (Lavender background with white procedural polka dots)
    mat_lav = bpy.data.materials.new(name="LavenderDots")
    mat_lav.use_nodes = True
    tree = mat_lav.node_tree
    nodes = tree.nodes
    links = tree.links
    bsdf_lav = nodes.get("Principled BSDF")
    bsdf_lav.inputs["Roughness"].default_value = 0.8

    tex_coord = nodes.new('ShaderNodeTexCoord')
    voronoi = nodes.new('ShaderNodeTexVoronoi')
    voronoi.inputs['Scale'].default_value = 36.0

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.98, 0.96, 0.98, 1.0)  # White dot
    ramp.color_ramp.elements[1].position = 0.24
    ramp.color_ramp.elements[1].color = (0.70, 0.62, 0.82, 1.0)  # Lavender

    links.new(tex_coord.outputs['UV'], voronoi.inputs['Vector'])
    links.new(voronoi.outputs['Distance'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf_lav.inputs['Base Color'])
    mats["LavenderDots"] = mat_lav

    # 3. BlueDots (Soft pastel blue with white polka dots)
    mat_blue = bpy.data.materials.new(name="BlueDots")
    mat_blue.use_nodes = True
    tree = mat_blue.node_tree
    nodes = tree.nodes
    links = tree.links
    bsdf_blue = nodes.get("Principled BSDF")
    bsdf_blue.inputs["Roughness"].default_value = 0.8

    tex_coord_b = nodes.new('ShaderNodeTexCoord')
    voronoi_b = nodes.new('ShaderNodeTexVoronoi')
    voronoi_b.inputs['Scale'].default_value = 28.0

    ramp_b = nodes.new('ShaderNodeValToRGB')
    ramp_b.color_ramp.elements[0].position = 0.20
    ramp_b.color_ramp.elements[0].color = (0.95, 0.97, 1.0, 1.0)  # White dot
    ramp_b.color_ramp.elements[1].position = 0.22
    ramp_b.color_ramp.elements[1].color = (0.54, 0.72, 0.84, 1.0)  # Pastel blue

    links.new(tex_coord_b.outputs['UV'], voronoi_b.inputs['Vector'])
    links.new(voronoi_b.outputs['Distance'], ramp_b.inputs['Fac'])
    links.new(ramp_b.outputs['Color'], bsdf_blue.inputs['Base Color'])
    mats["BlueDots"] = mat_blue

    # 4. Cream (Solid cream square)
    mat_cream = bpy.data.materials.new(name="Cream")
    mat_cream.use_nodes = True
    bsdf_c = mat_cream.node_tree.nodes.get("Principled BSDF")
    bsdf_c.inputs["Base Color"].default_value = (0.95, 0.92, 0.82, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.8
    mats["Cream"] = mat_cream

    # 5. PalePink (Solid pale soft pink square)
    mat_ppink = bpy.data.materials.new(name="PalePink")
    mat_ppink.use_nodes = True
    bsdf_pp = mat_ppink.node_tree.nodes.get("Principled BSDF")
    bsdf_pp.inputs["Base Color"].default_value = (0.95, 0.78, 0.80, 1.0)
    bsdf_pp.inputs["Roughness"].default_value = 0.8
    mats["PalePink"] = mat_ppink

    # 6. Border / Trim Binding
    mat_trim = bpy.data.materials.new(name="Trim")
    mat_trim.use_nodes = True
    bsdf_t = mat_trim.node_tree.nodes.get("Principled BSDF")
    bsdf_t.inputs["Base Color"].default_value = (0.94, 0.89, 0.82, 1.0)
    bsdf_t.inputs["Roughness"].default_value = 0.7
    mats["Trim"] = mat_trim

    # 7. Stitch Thread
    mat_stitch = bpy.data.materials.new(name="StitchThread")
    mat_stitch.use_nodes = True
    bsdf_st = mat_stitch.node_tree.nodes.get("Principled BSDF")
    bsdf_st.inputs["Base Color"].default_value = (0.98, 0.96, 0.90, 1.0)
    bsdf_st.inputs["Roughness"].default_value = 0.5
    mats["StitchThread"] = mat_stitch

    return mats

mats = create_materials()

# Patchwork grid layout: 6 columns x 8 rows
patchwork_map = [
    ["PeachPink", "LavenderDots", "PeachPink", "Cream",        "PeachPink", "BlueDots"],
    ["BlueDots",  "PeachPink",    "PalePink",  "PeachPink",    "LavenderDots", "PeachPink"],
    ["PeachPink", "Cream",        "PeachPink", "BlueDots",     "PeachPink", "PalePink"],
    ["LavenderDots", "PeachPink", "BlueDots",  "PeachPink",    "Cream",     "PeachPink"],
    ["PeachPink", "PalePink",     "PeachPink", "LavenderDots", "PeachPink", "BlueDots"],
    ["Cream",     "PeachPink",    "LavenderDots", "PeachPink", "PalePink",  "PeachPink"],
    ["PeachPink", "BlueDots",     "PeachPink", "Cream",        "PeachPink", "LavenderDots"],
    ["PalePink",  "PeachPink",    "Cream",     "PeachPink",    "BlueDots",  "PeachPink"],
]

mat_order = ["PeachPink", "LavenderDots", "BlueDots", "Cream", "PalePink", "Trim", "StitchThread"]
mat_index_map = {name: idx for idx, name in enumerate(mat_order)}

num_cols = 6
num_rows = 8
sub_x = 10
sub_y = 10

x_min, x_max = -0.90, 0.90
y_min, y_max = -1.10, 0.95

total_verts_x = num_cols * sub_x + 1
total_verts_y = num_rows * sub_y + 1

def compute_position(x, y_param, u_cell, v_cell):
    fold_start = 0.55
    R = 0.045

    if y_param <= fold_start:
        y_pos = y_param
        z_pos = 0.0
        ny = 0.0
        nz = 1.0
    elif y_param <= fold_start + math.pi * R:
        theta = (y_param - fold_start) / R
        y_pos = fold_start + R * math.sin(theta)
        z_pos = R * (1.0 - math.cos(theta))
        ny = math.sin(theta)
        nz = abs(math.cos(theta))
    else:
        dist = y_param - (fold_start + math.pi * R)
        y_pos = fold_start - dist * 0.85
        z_pos = 2.0 * R + 0.006
        ny = 0.0
        nz = 1.0

    # Organic bed sagging curve
    z_drape = -0.02 * (1.0 - (x / 0.90)**2) * (1.0 - (y_param / 1.1)**2)

    # Soft edge droop
    edge_droop = 0.0
    if abs(x) > 0.70:
        edge_droop = -0.035 * ((abs(x) - 0.70) / 0.20)**2

    # Quilted cell puff (pillow bulge)
    puff_shape = (1.0 - u_cell**4) * (1.0 - v_cell**4)
    h_puff = 0.026
    z_puff = h_puff * max(0.0, puff_shape)

    # Seam line indentation
    dist_u = 1.0 - abs(u_cell)
    dist_v = 1.0 - abs(v_cell)
    seam_groove = -0.007 * (math.exp(-12.0 * dist_u) + math.exp(-12.0 * dist_v))

    # Fabric micro wrinkles
    wrinkle = 0.002 * math.sin(14.0 * u_cell) * math.sin(14.0 * v_cell) * puff_shape
    wrinkle += 0.0015 * math.sin(30.0 * x + 22.0 * y_param)

    disp = z_puff + seam_groove + wrinkle

    vx = x
    vy = y_pos + ny * disp
    vz = z_pos + z_drape + edge_droop + nz * disp

    return Vector((vx, vy, vz))

# Pre-compute coordinates grid
coord_grid = []
for j in range(total_verts_y):
    row_co = []
    v_frac = j / (total_verts_y - 1)
    y_param = y_min + v_frac * (y_max - y_min)
    
    j_cell = min(int(v_frac * num_rows), num_rows - 1)
    cell_v_frac = (v_frac * num_rows) - j_cell
    v_cell = cell_v_frac * 2.0 - 1.0

    for i in range(total_verts_x):
        u_frac = i / (total_verts_x - 1)
        x_pos = x_min + u_frac * (x_max - x_min)
        
        i_cell = min(int(u_frac * num_cols), num_cols - 1)
        cell_u_frac = (u_frac * num_cols) - i_cell
        u_cell = cell_u_frac * 2.0 - 1.0

        pos = compute_position(x_pos, y_param, u_cell, v_cell)
        row_co.append(pos)
    coord_grid.append(row_co)

# Build main duvet mesh
bm = bmesh.new()
vert_grid = []

for j in range(total_verts_y):
    row_v = []
    for i in range(total_verts_x):
        v = bm.verts.new(coord_grid[j][i])
        row_v.append(v)
    vert_grid.append(row_v)

bm.verts.ensure_lookup_table()

# Face creation & UV mapping
uv_layer = bm.loops.layers.uv.new("UVMap")

for j in range(num_rows * sub_y):
    j_cell = min(j // sub_y, num_rows - 1)
    v_local_0 = (j % sub_y) / sub_y
    v_local_1 = ((j + 1) % sub_y) / sub_y
    if (j + 1) % sub_y == 0 and j + 1 == num_rows * sub_y:
        v_local_1 = 1.0

    for i in range(num_cols * sub_x):
        i_cell = min(i // sub_x, num_cols - 1)
        u_local_0 = (i % sub_x) / sub_x
        u_local_1 = ((i + 1) % sub_x) / sub_x
        if (i + 1) % sub_x == 0 and i + 1 == num_cols * sub_x:
            u_local_1 = 1.0

        v0 = vert_grid[j][i]
        v1 = vert_grid[j][i+1]
        v2 = vert_grid[j+1][i+1]
        v3 = vert_grid[j+1][i]

        face = bm.faces.new((v0, v1, v2, v3))
        face.smooth = True
        
        mat_name = patchwork_map[j_cell][i_cell]
        face.material_index = mat_index_map[mat_name]

        for loop in face.loops:
            if loop.vert == v0:
                loop[uv_layer].uv = (u_local_0, v_local_0)
            elif loop.vert == v1:
                loop[uv_layer].uv = (u_local_1, v_local_0)
            elif loop.vert == v2:
                loop[uv_layer].uv = (u_local_1, v_local_1)
            elif loop.vert == v3:
                loop[uv_layer].uv = (u_local_0, v_local_1)

mesh_duvet = bpy.data.meshes.new("ComforterMesh")
bm.to_mesh(mesh_duvet)
bm.free()

obj_duvet = bpy.data.objects.new("Comforter", mesh_duvet)
bpy.context.collection.objects.link(obj_duvet)

for mat_name in mat_order:
    obj_duvet.data.materials.append(mats[mat_name])

# Solidify & Subsurf Modifiers
mod_sol = obj_duvet.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.024
mod_sol.offset = -1.0
mod_sol.use_rim = True
mod_sol.material_offset = mat_index_map["Trim"]

mod_sub = obj_duvet.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2

# Generate detailed Stitch dashes along quilted seams using coord_grid
bm_stitches = bmesh.new()

dash_len = 0.014
gap_len = 0.008
stitch_r = 0.0014

def add_thread_segment(bm, p0, p1, radius):
    vec = p1 - p0
    length = vec.length
    if length < 1e-6:
        return
    dir_z = vec.normalized()
    ref = Vector((0, 0, 1)) if abs(dir_z.z) < 0.9 else Vector((1, 0, 0))
    dir_x = dir_z.cross(ref).normalized()
    dir_y = dir_z.cross(dir_x).normalized()

    lift = Vector((0, 0, 0.0018))
    c0 = p0 + lift
    c1 = p1 + lift

    v_coords = [
        c0 + dir_x * radius, c0 + dir_y * radius, c0 - dir_x * radius, c0 - dir_y * radius,
        c1 + dir_x * radius, c1 + dir_y * radius, c1 - dir_x * radius, c1 - dir_y * radius
    ]

    verts = [bm.verts.new(co) for co in v_coords]
    f1 = bm.faces.new((verts[0], verts[1], verts[5], verts[4]))
    f2 = bm.faces.new((verts[1], verts[2], verts[6], verts[5]))
    f3 = bm.faces.new((verts[2], verts[3], verts[7], verts[6]))
    f4 = bm.faces.new((verts[3], verts[0], verts[4], verts[7]))
    for f in (f1, f2, f3, f4):
        f.smooth = True

# Horizontal seam stitches
for j_idx in range(1, num_rows):
    j_grid = j_idx * sub_y
    for i in range(total_verts_x - 1):
        v0_co = coord_grid[j_grid][i]
        v1_co = coord_grid[j_grid][i+1]
        seg_vec = v1_co - v0_co
        seg_len = seg_vec.length
        if seg_len < 1e-5:
            continue
        num_dashes = int(seg_len / (dash_len + gap_len))
        for k in range(num_dashes):
            t0 = (k * (dash_len + gap_len)) / seg_len
            t1 = t0 + (dash_len / seg_len)
            if t1 > 1.0:
                break
            add_thread_segment(bm_stitches, v0_co + seg_vec * t0, v0_co + seg_vec * t1, stitch_r)

# Vertical seam stitches
for i_idx in range(1, num_cols):
    i_grid = i_idx * sub_x
    for j in range(total_verts_y - 1):
        v0_co = coord_grid[j][i_grid]
        v1_co = coord_grid[j+1][i_grid]
        seg_vec = v1_co - v0_co
        seg_len = seg_vec.length
        if seg_len < 1e-5:
            continue
        num_dashes = int(seg_len / (dash_len + gap_len))
        for k in range(num_dashes):
            t0 = (k * (dash_len + gap_len)) / seg_len
            t1 = t0 + (dash_len / seg_len)
            if t1 > 1.0:
                break
            add_thread_segment(bm_stitches, v0_co + seg_vec * t0, v0_co + seg_vec * t1, stitch_r)

mesh_stitches = bpy.data.meshes.new("StitchesMesh")
bm_stitches.to_mesh(mesh_stitches)
bm_stitches.free()

obj_stitches = bpy.data.objects.new("ComforterStitches", mesh_stitches)
bpy.context.collection.objects.link(obj_stitches)
obj_stitches.data.materials.append(mats["StitchThread"])
obj_stitches.parent = obj_duvet