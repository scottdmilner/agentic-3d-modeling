import math
import bmesh
import bpy

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Create mesh and object
mesh = bpy.data.meshes.new("DiningForkMesh")
obj = bpy.data.objects.new("DiningFork", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Normalized X boundaries for 4 tines and 3 gaps
u_coords = [0.0, 0.19, 0.27, 0.46, 0.54, 0.73, 0.81, 1.0]

# Body rings definition: (Y, Total Width, Thickness, Z Center, Dish Dip)
# Handle arch is flattened for an ergonomic resting profile
body_rings_data = [
    (-0.110, 0.0130, 0.0024, -0.0020, 0.0000),
    (-0.095, 0.0150, 0.0028, -0.0010, 0.0000),
    (-0.070, 0.0120, 0.0033,  0.0015, 0.0000),
    (-0.040, 0.0090, 0.0038,  0.0030, 0.0000),
    (-0.015, 0.0065, 0.0042,  0.0020, 0.0000),
    ( 0.010, 0.0090, 0.0035,  0.0005, 0.0005),
    ( 0.030, 0.0170, 0.0026, -0.0025, 0.0018),
    ( 0.045, 0.0220, 0.0021, -0.0045, 0.0025),
    ( 0.055, 0.0240, 0.0018, -0.0040, 0.0020),
]

top_grid = []
bot_grid = []

# Build vertex grid for body
for y, w, h, z_mid, dip in body_rings_data:
    r_top = []
    r_bot = []
    for u in u_coords:
        x = (u - 0.5) * w
        norm_x = (u - 0.5) * 2.0
        z_dip = -dip * (1.0 - norm_x * norm_x)
        zc = z_mid + z_dip
        
        v_top = bm.verts.new((x, y, zc + h * 0.5))
        v_bot = bm.verts.new((x, y, zc - h * 0.5))
        r_top.append(v_top)
        r_bot.append(v_bot)
        
    top_grid.append(r_top)
    bot_grid.append(r_bot)

num_body_rings = len(body_rings_data)

# Connect body quad faces
for r in range(num_body_rings - 1):
    for c in range(7):
        # Top face
        bm.faces.new((top_grid[r][c], top_grid[r][c+1], 
                      top_grid[r+1][c+1], top_grid[r+1][c]))
        # Bottom face
        bm.faces.new((bot_grid[r][c], bot_grid[r+1][c], 
                      bot_grid[r+1][c+1], bot_grid[r][c+1]))

    # Outer left side
    bm.faces.new((top_grid[r][0], top_grid[r+1][0], 
                  bot_grid[r+1][0], bot_grid[r][0]))
    # Outer right side
    bm.faces.new((top_grid[r][7], bot_grid[r][7], 
                  bot_grid[r+1][7], top_grid[r+1][7]))

# Tail end cap (y = -0.110)
for c in range(7):
    bm.faces.new((top_grid[0][c], top_grid[0][c+1], 
                  bot_grid[0][c+1], bot_grid[0][c]))

# Cap gaps at slot base (y = 0.055) between tines
r_last = num_body_rings - 1
for c in (1, 3, 5):
    bm.faces.new((top_grid[r_last][c], bot_grid[r_last][c], 
                  bot_grid[r_last][c+1], top_grid[r_last][c+1]))

# Tine extension stages with smooth upward sweep/concave bend
# 4 tines corresponding to column pairs: (0,1), (2,3), (4,5), (6,7)
tine_col_pairs = [(0, 1), (2, 3), (4, 5), (6, 7)]

tine_stages = [
    # (Y, Z_center, Thickness, Width_scale)
    (0.068, -0.0035, 0.0016, 0.96),
    (0.082, -0.0025, 0.0014, 0.91),
    (0.098, -0.0005, 0.0013, 0.84),
    (0.115,  0.0030, 0.0011, 0.74),
    (0.130,  0.0080, 0.0009, 0.60),
    (0.142,  0.0135, 0.0007, 0.44),
    (0.150,  0.0180, 0.0005, 0.30),
]

for k, (c_l, c_r) in enumerate(tine_col_pairs):
    v_tl = top_grid[r_last][c_l]
    v_tr = top_grid[r_last][c_r]
    v_br = bot_grid[r_last][c_r]
    v_bl = bot_grid[r_last][c_l]

    x_center_base = (v_tl.co.x + v_tr.co.x) * 0.5
    w_base = abs(v_tr.co.x - v_tl.co.x)

    for y, z_mid, h, width_mult in tine_stages:
        w_curr = w_base * width_mult

        # Gentle lateral curve for outer tines
        x_shift = 0.0
        if k == 0:
            x_shift = -0.0008 * ((y - 0.055) / 0.095)
        elif k == 3:
            x_shift = 0.0008 * ((y - 0.055) / 0.095)

        x_center = x_center_base + x_shift
        x_left = x_center - w_curr * 0.5
        x_right = x_center + w_curr * 0.5
        zt = z_mid + h * 0.5
        zb = z_mid - h * 0.5

        n_tl = bm.verts.new((x_left, y, zt))
        n_tr = bm.verts.new((x_right, y, zt))
        n_br = bm.verts.new((x_right, y, zb))
        n_bl = bm.verts.new((x_left, y, zb))

        # Quad faces connecting segment
        bm.faces.new((v_tl, v_tr, n_tr, n_tl))
        bm.faces.new((v_tr, v_br, n_br, n_tr))
        bm.faces.new((v_br, v_bl, n_bl, n_br))
        bm.faces.new((v_bl, v_tl, n_tl, n_bl))

        v_tl, v_tr, v_br, v_bl = n_tl, n_tr, n_br, n_bl

    # Cap tine tip
    bm.faces.new((v_tl, v_bl, v_br, v_tr))

# Update mesh normals and write to mesh
bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# Add Subdivision Surface modifier for smooth aesthetic
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 3
subsurf.render_levels = 3

# Apply smooth shading
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()

# Uniform dark blue-gray metallic material
mat = bpy.data.materials.new(name="DarkBlueGrayUtensil")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    principled.inputs["Base Color"].default_value = (0.03, 0.05, 0.08, 1.0)
    principled.inputs["Metallic"].default_value = 0.90
    principled.inputs["Roughness"].default_value = 0.22

obj.data.materials.append(mat)