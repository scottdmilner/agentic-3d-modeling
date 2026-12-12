import bpy
import bmesh
import math

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Clear existing materials
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ---------------------------------------------------------
# Material Creation (Procedural Pastel Patchwork)
# ---------------------------------------------------------

def create_solid_material(name, color, roughness=0.85):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def create_polka_dot_material(name, bg_color, dot_color, scale=35.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.85
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    voronoi = nodes.new('ShaderNodeTexVoronoi')
    voronoi.feature = 'F1'
    voronoi.inputs['Scale'].default_value = scale
    
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = dot_color
    ramp.color_ramp.elements[1].position = 0.25
    ramp.color_ramp.elements[1].color = bg_color
    
    links.new(tex_coord.outputs['UV'], voronoi.inputs['Vector'])
    links.new(voronoi.outputs['Distance'], ramp.inputs['Factor'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    return mat

# Create the 6 materials specified in the prompt description
mat_peach    = create_solid_material("Mat_PeachPinkDominant", (0.95, 0.72, 0.68, 1.0), roughness=0.85)
mat_lavender = create_polka_dot_material("Mat_LavenderPolka", (0.78, 0.70, 0.88, 1.0), (0.96, 0.94, 0.90, 1.0), scale=40.0)
mat_blue     = create_polka_dot_material("Mat_BlueDotted", (0.66, 0.78, 0.88, 1.0), (0.95, 0.95, 0.98, 1.0), scale=32.0)
mat_cream    = create_solid_material("Mat_CreamSquare", (0.96, 0.93, 0.85, 1.0), roughness=0.80)
mat_pink     = create_solid_material("Mat_PalePinkSolid", (0.94, 0.78, 0.82, 1.0), roughness=0.85)
mat_border   = create_solid_material("Mat_FoldedBorderStrip", (0.93, 0.88, 0.84, 1.0), roughness=0.75)

materials_list = [mat_peach, mat_lavender, mat_blue, mat_cream, mat_pink, mat_border]

# ---------------------------------------------------------
# Mesh Generation: Quilted Comforter with Folded End
# ---------------------------------------------------------

mesh = bpy.data.meshes.new("ComforterMesh")
obj = bpy.data.objects.new("Comforter", mesh)
bpy.context.scene.collection.objects.link(obj)

for mat in materials_list:
    obj.data.materials.append(mat)

bm = bmesh.new()

# Quilt Grid dimensions
COLS = 6
ROWS = 8
SUB_X = 8
SUB_Y = 8

NX = COLS * SUB_X + 1  # 49 vertices across
NY = ROWS * SUB_Y + 1  # 65 vertices along length

width = 1.7
x_min = -width / 2.0  # -0.85 to +0.85

top_verts = [[None for _ in range(NY)] for _ in range(NX)]
bot_verts = [[None for _ in range(NY)] for _ in range(NX)]

# Parametric path for folded duvet loop
def get_spine(s):
    # s in [0, 1]
    if s <= 0.72:
        t = s / 0.72
        y = -1.05 + t * 1.65  # -1.05 to 0.60
        z = 0.035
        ny, nz = 0.0, 1.0
    elif s <= 0.86:
        t = (s - 0.72) / 0.14
        angle = t * math.pi
        R = 0.075
        y = 0.60 + R * math.sin(angle)
        z = 0.035 + R * (1.0 - math.cos(angle))
        ny = math.sin(angle)
        nz = -math.cos(angle)
    else:
        t = (s - 0.86) / 0.14
        y = 0.60 - t * 0.28  # Fold flap extends back to Y = 0.32
        z = 0.190 - t * 0.02
        ny, nz = 0.0, -1.0
    return y, z, ny, nz

# 6x8 Patchwork pattern layout map (0: Peach dominant)
patch_map = [
    [1, 0, 2, 0, 3, 0],
    [0, 4, 0, 1, 0, 2],
    [2, 0, 3, 0, 4, 0],
    [0, 1, 0, 2, 0, 3],
    [3, 0, 4, 0, 1, 0],
    [0, 2, 0, 3, 0, 4],
    [4, 0, 1, 0, 2, 0],
    [0, 3, 0, 4, 0, 1],
]

# Generate grid vertices with puffy quilting and wrinkles
for i in range(NX):
    u = i / (NX - 1)
    x = x_min + u * width
    col = min(int(u * COLS), COLS - 1)
    u_cell = (u * COLS) - col
    
    # Natural edge droop along sides
    droop = -0.032 * ((abs(x) / (width / 2.0)) ** 4)

    for j in range(NY):
        v = j / (NY - 1)
        row = min(int(v * ROWS), ROWS - 1)
        v_cell = (v * ROWS) - row
        
        # Puffy quilted cushion profile
        P = (math.sin(math.pi * u_cell) * math.sin(math.pi * v_cell)) ** 0.75
        T = 0.040 + 0.028 * P  # Base thickness + puff bulge
        
        # Pinched stitching seams
        if u_cell < 0.06 or u_cell > 0.94 or v_cell < 0.06 or v_cell > 0.94:
            T *= 0.70
            
        # Micro cloth wrinkles
        w = 0.003 * math.sin(22 * x + 16 * v) + 0.002 * math.cos(34 * x - 26 * v)
        if 0.70 <= v <= 0.88:
            w += 0.004 * math.sin(50 * v) * (1.0 - abs(u - 0.5))
            
        y_mid, z_mid, ny, nz = get_spine(v)
        z_mid += droop
        
        # Top surface vertex
        top_pos = (
            x,
            y_mid + ny * (T / 2.0 + w),
            z_mid + nz * (T / 2.0 + w)
        )
        top_verts[i][j] = bm.verts.new(top_pos)
        
        # Bottom surface vertex
        bot_pos = (
            x,
            y_mid - ny * (T / 2.0 - w),
            z_mid - nz * (T / 2.0 - w)
        )
        bot_verts[i][j] = bm.verts.new(bot_pos)

# Create Top and Bottom Faces with Patchwork Material Assignments
for i in range(NX - 1):
    u_mid = (i + 0.5) / (NX - 1)
    col = min(int(u_mid * COLS), COLS - 1)
    
    for j in range(NY - 1):
        v_mid = (j + 0.5) / (NY - 1)
        row = min(int(v_mid * ROWS), ROWS - 1)
        
        # Assign border material strip along the folded cuff end
        if v_mid > 0.945:
            mat_idx = 5  # Border Strip
        else:
            mat_idx = patch_map[row][col]
            
        # Top face
        f_top = bm.faces.new([
            top_verts[i][j],
            top_verts[i+1][j],
            top_verts[i+1][j+1],
            top_verts[i][j+1]
        ])
        f_top.material_index = mat_idx
        
        # Bottom face
        f_bot = bm.faces.new([
            bot_verts[i][j+1],
            bot_verts[i+1][j+1],
            bot_verts[i+1][j],
            bot_verts[i][j]
        ])
        f_bot.material_index = mat_idx

# Create Perimeter Side Faces to seal 3D volume
for j in range(NY - 1):
    # Left side
    f_l = bm.faces.new([top_verts[0][j], top_verts[0][j+1], bot_verts[0][j+1], bot_verts[0][j]])
    f_l.material_index = 5
    # Right side
    f_r = bm.faces.new([top_verts[NX-1][j], bot_verts[NX-1][j], bot_verts[NX-1][j+1], top_verts[NX-1][j+1]])
    f_r.material_index = 5

for i in range(NX - 1):
    # Bottom edge
    f_b = bm.faces.new([top_verts[i][0], bot_verts[i][0], bot_verts[i+1][0], top_verts[i+1][0]])
    f_b.material_index = 5
    # Top edge (cuff end)
    f_t = bm.faces.new([top_verts[i][NY-1], top_verts[i+1][NY-1], bot_verts[i+1][NY-1], bot_verts[i][NY-1]])
    f_t.material_index = 5

# Recalculate face normals for consistent outward orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Add UV Coordinates for procedural pattern mapping
uv_layer = bm.loops.layers.uv.new("UVMap")
for face in bm.faces:
    for loop in face.loops:
        v_pos = loop.vert.co
        u_uv = (v_pos.x - x_min) / width
        v_uv = (v_pos.y + 1.05) / 1.70
        loop[uv_layer].uv = (u_uv * COLS, v_uv * ROWS)

bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for smooth cloth volume
subd_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subd_mod.levels = 2
subd_mod.render_levels = 2

# Position object centered in scene
obj.location = (0.0, 0.0, 0.0)
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
