import bpy
import bmesh
import math
import numpy as np

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Parameters
# ---------------------------------------------------------
W = 1.50      # Mattress Width (X axis)
L = 2.00      # Mattress Length (Y axis)
H = 0.27      # Mattress Core Height (Z axis)
R = 0.12      # Corner Radius

GRID_X = 51   # Resolution across width
GRID_Y = 71   # Resolution across length

# ---------------------------------------------------------
# Material Construction
# ---------------------------------------------------------
def create_mint_material(name, color_rgba, roughness=0.55, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color_rgba
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

mat_main   = create_mint_material("Mint_Fabric_Main",   (0.58, 0.86, 0.76, 1.0), roughness=0.60)
mat_piping = create_mint_material("Mint_Fabric_Piping", (0.68, 0.92, 0.82, 1.0), roughness=0.45)
mat_button = create_mint_material("Mint_Fabric_Button", (0.50, 0.80, 0.70, 1.0), roughness=0.50)
mat_metal  = create_mint_material("Rivet_Metal",        (0.85, 0.88, 0.85, 1.0), roughness=0.20, metallic=0.90)

# ---------------------------------------------------------
# Tufting Grid Points Setup (Diamond Layout)
# ---------------------------------------------------------
tuft_points = []
y_rows = np.linspace(-0.72, 0.72, 7)
for idx, ty in enumerate(y_rows):
    if idx % 2 == 0:
        x_cols = np.linspace(-0.50, 0.50, 5)
    else:
        x_cols = np.linspace(-0.375, 0.375, 4)
    for tx in x_cols:
        tuft_points.append((float(tx), float(ty)))

# ---------------------------------------------------------
# Geometry Helpers
# ---------------------------------------------------------
def map_to_rounded_rect(x, y, W, L, R):
    """Maps a standard grid coordinate to a rounded rectangular boundary."""
    hw, hl = W / 2.0, L / 2.0
    ix, iy = hw - R, hl - R
    abs_x, abs_y = abs(x), abs(y)
    
    if abs_x <= ix or abs_y <= iy:
        return x, y
        
    sign_x = 1.0 if x >= 0 else -1.0
    sign_y = 1.0 if y >= 0 else -1.0
    
    uc = (abs_x - ix) / R
    vc = (abs_y - iy) / R
    uc = min(1.0, max(0.0, uc))
    vc = min(1.0, max(0.0, vc))
    
    unew = uc * math.sqrt(max(0.0, 1.0 - 0.5 * vc * vc))
    vnew = vc * math.sqrt(max(0.0, 1.0 - 0.5 * uc * uc))
    
    return sign_x * (ix + unew * R), sign_y * (iy + vnew * R)

def get_outward_normal(x, y, W, L, R):
    """Computes normalized 2D outward normal for perimeter points."""
    hw, hl = W / 2.0, L / 2.0
    ix, iy = hw - R, hl - R
    abs_x, abs_y = abs(x), abs(y)
    
    if abs_x > ix and abs_y > iy:
        sign_x = 1.0 if x >= 0 else -1.0
        sign_y = 1.0 if y >= 0 else -1.0
        nx = (abs_x - ix) * sign_x
        ny = (abs_y - iy) * sign_y
    elif abs_x > ix:
        nx = 1.0 if x >= 0 else -1.0
        ny = 0.0
    else:
        nx = 0.0
        ny = 1.0 if y >= 0 else -1.0
        
    length = math.sqrt(nx*nx + ny*ny)
    if length > 1e-6:
        nx /= length
        ny /= length
    return nx, ny

def get_top_z(x, y, tuft_points, H, W, L):
    """Calculates quilted top surface height with tuft depressions and cell bulging."""
    hw, hl = W / 2.0, L / 2.0
    dx_edge = hw - abs(x)
    dy_edge = hl - abs(y)
    d_edge = min(dx_edge, dy_edge)
    
    # Border smoothing factor
    e_raw = max(0.0, min(1.0, d_edge / 0.12))
    edge_fac = e_raw * e_raw * (3.0 - 2.0 * e_raw)
    
    min_d = 1e6
    tuft_disp = 0.0
    for tx, ty in tuft_points:
        dist = math.sqrt((x - tx)**2 + (y - ty)**2)
        if dist < min_d:
            min_d = dist
        tuft_disp += 0.026 * math.exp(- (dist / 0.055)**2)
        
    d_norm = min(1.0, min_d / 0.09)
    puff = 0.015 * (math.sin(d_norm * math.pi * 0.5)**2)
    
    return H + edge_fac * (puff - tuft_disp)

def get_bottom_z(x, y, W, L):
    """Calculates subtle curved bottom height."""
    hw, hl = W / 2.0, L / 2.0
    dx_edge = hw - abs(x)
    dy_edge = hl - abs(y)
    d_edge = min(dx_edge, dy_edge)
    e_raw = max(0.0, min(1.0, d_edge / 0.12))
    edge_fac = e_raw * e_raw * (3.0 - 2.0 * e_raw)
    return -0.004 * edge_fac

# ---------------------------------------------------------
# Build Main Mattress Mesh Body
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("Mattress_Mesh")
obj = bpy.data.objects.new("Mattress_Body", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

x_coords = np.linspace(-W/2.0, W/2.0, GRID_X)
y_coords = np.linspace(-L/2.0, L/2.0, GRID_Y)

# Generate 2D grid coordinates
grid_pts = []
for j in range(GRID_Y):
    row = []
    for i in range(GRID_X):
        rx, ry = map_to_rounded_rect(x_coords[i], y_coords[j], W, L, R)
        row.append((rx, ry))
    grid_pts.append(row)

# Instantiate Top and Bottom Vertices
top_bm_verts = []
bot_bm_verts = []

for j in range(GRID_Y):
    top_row = []
    bot_row = []
    for i in range(GRID_X):
        rx, ry = grid_pts[j][i]
        tz = get_top_z(rx, ry, tuft_points, H, W, L)
        bz = get_bottom_z(rx, ry, W, L)
        
        v_top = bm.verts.new((rx, ry, tz))
        v_bot = bm.verts.new((rx, ry, bz))
        
        top_row.append(v_top)
        bot_row.append(v_bot)
    top_bm_verts.append(top_row)
    bot_bm_verts.append(bot_row)

# Construct Top Faces
for j in range(GRID_Y - 1):
    for i in range(GRID_X - 1):
        v1 = top_bm_verts[j][i]
        v2 = top_bm_verts[j][i+1]
        v3 = top_bm_verts[j+1][i+1]
        v4 = top_bm_verts[j+1][i]
        bm.faces.new((v1, v2, v3, v4))

# Construct Bottom Faces
for j in range(GRID_Y - 1):
    for i in range(GRID_X - 1):
        v1 = bot_bm_verts[j][i]
        v2 = bot_bm_verts[j+1][i]
        v3 = bot_bm_verts[j+1][i+1]
        v4 = bot_bm_verts[j][i+1]
        bm.faces.new((v1, v2, v3, v4))

# Extract ordered perimeter vertices
perim_data = []

# Bottom edge
for i in range(GRID_X):
    perim_data.append((top_bm_verts[0][i], bot_bm_verts[0][i], grid_pts[0][i][0], grid_pts[0][i][1]))
# Right edge
for j in range(1, GRID_Y):
    perim_data.append((top_bm_verts[j][GRID_X-1], bot_bm_verts[j][GRID_X-1], grid_pts[j][GRID_X-1][0], grid_pts[j][GRID_X-1][1]))
# Top edge
for i in range(GRID_X-2, -1, -1):
    perim_data.append((top_bm_verts[GRID_Y-1][i], bot_bm_verts[GRID_Y-1][i], grid_pts[GRID_Y-1][i][0], grid_pts[GRID_Y-1][i][1]))
# Left edge
for j in range(GRID_Y-2, 0, -1):
    perim_data.append((top_bm_verts[j][0], bot_bm_verts[j][0], grid_pts[j][0][0], grid_pts[j][0][1]))

# Create intermediate side loops for fabric side bulge and pillow-top inset
mid_verts_1 = []
mid_verts_2 = []
mid_verts_3 = []

for v_top, v_bot, rx, ry in perim_data:
    nx, ny = get_outward_normal(rx, ry, W, L, R)
    
    v1 = bm.verts.new((rx + nx * 0.006, ry + ny * 0.006, 0.07))
    v2 = bm.verts.new((rx + nx * 0.006, ry + ny * 0.006, 0.17))
    v3 = bm.verts.new((rx + nx * (-0.003), ry + ny * (-0.003), 0.22))
    
    mid_verts_1.append(v1)
    mid_verts_2.append(v2)
    mid_verts_3.append(v3)

# Connect Side Quads
N_p = len(perim_data)
for k in range(N_p):
    k_next = (k + 1) % N_p
    
    b_k = perim_data[k][1]
    b_nk = perim_data[k_next][1]
    
    m1_k = mid_verts_1[k]
    m1_nk = mid_verts_1[k_next]
    
    m2_k = mid_verts_2[k]
    m2_nk = mid_verts_2[k_next]
    
    m3_k = mid_verts_3[k]
    m3_nk = mid_verts_3[k_next]
    
    t_k = perim_data[k][0]
    t_nk = perim_data[k_next][0]
    
    bm.faces.new((b_k, b_nk, m1_nk, m1_k))
    bm.faces.new((m1_k, m1_nk, m2_nk, m2_k))
    bm.faces.new((m2_k, m2_nk, m3_nk, m3_k))
    bm.faces.new((m3_k, m3_nk, t_nk, t_k))

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

for poly in mesh.polygons:
    poly.use_smooth = True
mesh.update()

obj.data.materials.append(mat_main)

# Subdivision Surface Modifier
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# ---------------------------------------------------------
# Build Perimeter Piping Cords
# ---------------------------------------------------------
def create_piping_cord(name, points_3d, radius=0.0075, material=None):
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = True
    
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(points_3d) - 1)
    for idx, (px, py, pz) in enumerate(points_3d):
        spline.points[idx].co = (px, py, pz, 1.0)
    spline.use_cyclic_u = True
    
    piping_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(piping_obj)
    if material:
        piping_obj.data.materials.append(material)
    return piping_obj

top_pipe_pts = []
mid_pipe_pts = []
bot_pipe_pts = []

for v_top, v_bot, rx, ry in perim_data:
    nx, ny = get_outward_normal(rx, ry, W, L, R)
    tz = get_top_z(rx, ry, tuft_points, H, W, L)
    bz = get_bottom_z(rx, ry, W, L)
    
    top_pipe_pts.append((rx + nx * 0.002, ry + ny * 0.002, tz))
    mid_pipe_pts.append((rx + nx * (-0.003), ry + ny * (-0.003), 0.22))
    bot_pipe_pts.append((rx + nx * 0.002, ry + ny * 0.002, bz))

create_piping_cord("Top_Piping", top_pipe_pts, radius=0.0075, material=mat_piping)
create_piping_cord("PillowTop_Piping", mid_pipe_pts, radius=0.006, material=mat_piping)
create_piping_cord("Bottom_Piping", bot_pipe_pts, radius=0.0075, material=mat_piping)

# ---------------------------------------------------------
# Build Tufting Buttons
# ---------------------------------------------------------
button_mesh = bpy.data.meshes.new("Button_Mesh")
bm_btn = bmesh.new()
bmesh.ops.create_cone(
    bm_btn,
    cap_ends=True,
    cap_triangles=False,
    segments=12,
    radius1=0.011,
    radius2=0.009,
    depth=0.006
)
bm_btn.to_mesh(button_mesh)
bm_btn.free()

for poly in button_mesh.polygons:
    poly.use_smooth = True

for idx, (tx, ty) in enumerate(tuft_points):
    tz = get_top_z(tx, ty, tuft_points, H, W, L)
    btn_obj = bpy.data.objects.new(f"Tuft_Button_{idx}", button_mesh)
    btn_obj.location = (tx, ty, tz + 0.001)
    bpy.context.collection.objects.link(btn_obj)
    btn_obj.data.materials.append(mat_button)

# ---------------------------------------------------------
# Build Side Fabric Handles
# ---------------------------------------------------------
def create_side_handle(name, center_pos, is_right_side):
    cx, cy, cz = center_pos
    side_dir = 1.0 if is_right_side else -1.0
    
    y_offsets = np.linspace(-0.09, 0.09, 12)
    strap_mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm_s = bmesh.new()
    
    v_pairs = []
    for yo in y_offsets:
        arch = 0.022 * math.cos((yo / 0.09) * math.pi * 0.5)
        x_pos = cx + side_dir * arch
        z_top = cz + 0.014
        z_bot = cz - 0.014
        
        v1 = bm_s.verts.new((x_pos, cy + yo, z_top))
        v2 = bm_s.verts.new((x_pos, cy + yo, z_bot))
        v_pairs.append((v1, v2))
        
    for k in range(len(v_pairs) - 1):
        v1, v2 = v_pairs[k]
        v3, v4 = v_pairs[k+1]
        bm_s.faces.new((v1, v3, v4, v2))
        
    bm_s.normal_update()
    bm_s.to_mesh(strap_mesh)
    bm_s.free()
    
    handle_obj = bpy.data.objects.new(name, strap_mesh)
    bpy.context.collection.objects.link(handle_obj)
    handle_obj.data.materials.append(mat_piping)
    
    sol = handle_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.003
    
    # Metal Grommets/Rivets at ends
    for yo in [-0.075, 0.075]:
        rivet_mesh = bpy.data.meshes.new("Rivet_Mesh")
        bm_r = bmesh.new()
        bmesh.ops.create_uvsphere(bm_r, u_segments=10, v_segments=6, radius=0.006)
        bm_r.to_mesh(rivet_mesh)
        bm_r.free()
        
        rivet_obj = bpy.data.objects.new(f"{name}_Rivet", rivet_mesh)
        rivet_obj.location = (cx + side_dir * 0.003, cy + yo, cz)
        rivet_obj.scale = (0.5, 1.0, 1.0)
        bpy.context.collection.objects.link(rivet_obj)
        rivet_obj.data.materials.append(mat_metal)

# Place handles on left and right sides
for y_pos in [-0.45, 0.45]:
    create_side_handle(f"Handle_Right_{y_pos}", (W/2.0 + 0.004, y_pos, 0.12), is_right_side=True)
    create_side_handle(f"Handle_Left_{y_pos}", (-W/2.0 - 0.004, y_pos, 0.12), is_right_side=False)

# ---------------------------------------------------------
# Camera & Lighting (Elevated Three-Quarter View)
# ---------------------------------------------------------
cam_data = bpy.data.cameras.new("Elevated_34_Camera")
cam_obj = bpy.data.objects.new("Elevated_34_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (2.5, -2.5, 1.7)

track = cam_obj.constraints.new(type='TRACK_TO')
track.target = obj
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'

bpy.context.scene.camera = cam_obj

# Key Light
key_light_data = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light_data.energy = 250
key_light_data.size = 3.5
key_light_obj = bpy.data.objects.new("Key_Light", key_light_data)
key_light_obj.location = (2.8, -2.2, 3.8)
bpy.context.collection.objects.link(key_light_obj)

# Soft Fill Light
fill_light_data = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light_data.energy = 100
fill_light_data.size = 4.5
fill_light_obj = bpy.data.objects.new("Fill_Light", fill_light_data)
fill_light_obj.location = (-3.0, 2.0, 2.8)
bpy.context.collection.objects.link(fill_light_obj)

# Select main object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
