import bpy
import bmesh
import math

# Reset scene: remove default objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Main Dimensions
W = 2.4          # Total width (X)
H = 0.70         # Total height (Z)
D = 0.36         # Total depth (Y)
T = 0.018        # Cabinet panel thickness (18mm)
T_BACK = 0.008   # Back panel thickness (8mm)

NUM_BAYS = 4
W_INNER = W - 2 * T
W_BAY = (W_INNER - (NUM_BAYS - 1) * T) / NUM_BAYS

def apply_bevel(obj, width=0.0015, segments=3):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)

def add_box(name, loc, size, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    apply_bevel(obj)
    return obj

def add_quad_cylinder(name, loc, radius, depth, rot=(0,0,0), grid_res=2, ring_cuts=0):
    """
    Creates a cylinder with 100% quad faces using a squircle grid-mapped cap.
    grid_res=2 produces a 4x4 quad grid per cap (16 boundary vertices).
    """
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    N = grid_res * 2
    half_d = depth / 2.0
    
    bot_grid = []
    top_grid = []
    
    for j in range(N + 1):
        yj = -1.0 + 2.0 * j / N
        bot_row = []
        top_row = []
        for i in range(N + 1):
            xi = -1.0 + 2.0 * i / N
            
            # Squircle mapping: smooth transformation from square grid to circular cap
            u = radius * xi * math.sqrt(max(0.0, 1.0 - yj * yj / 2.0))
            v = radius * yj * math.sqrt(max(0.0, 1.0 - xi * xi / 2.0))
            
            v_bot = bm.verts.new((u, v, -half_d))
            v_top = bm.verts.new((u, v, half_d))
            
            bot_row.append(v_bot)
            top_row.append(v_top)
            
        bot_grid.append(bot_row)
        top_grid.append(top_row)
        
    # Bottom cap faces (facing -Z)
    for j in range(N):
        for i in range(N):
            v0 = bot_grid[j][i]
            v1 = bot_grid[j+1][i]
            v2 = bot_grid[j+1][i+1]
            v3 = bot_grid[j][i+1]
            bm.faces.new((v0, v3, v2, v1))
            
    # Top cap faces (facing +Z)
    for j in range(N):
        for i in range(N):
            v0 = top_grid[j][i]
            v1 = top_grid[j+1][i]
            v2 = top_grid[j+1][i+1]
            v3 = top_grid[j][i+1]
            bm.faces.new((v0, v1, v2, v3))
            
    # Outer boundary ring vertices
    bot_bnd = []
    top_bnd = []
    
    for i in range(N):
        bot_bnd.append(bot_grid[0][i])
        top_bnd.append(top_grid[0][i])
    for j in range(N):
        bot_bnd.append(bot_grid[j][N])
        top_bnd.append(top_grid[j][N])
    for i in range(N, 0, -1):
        bot_bnd.append(bot_grid[N][i])
        top_bnd.append(top_grid[N][i])
    for j in range(N, 0, -1):
        bot_bnd.append(bot_grid[j][0])
        top_bnd.append(top_grid[j][0])
        
    num_bnd = len(bot_bnd)
    
    if ring_cuts > 0:
        prev_ring = bot_bnd
        for r in range(1, ring_cuts + 1):
            factor = r / (ring_cuts + 1)
            z = -half_d + depth * factor
            curr_ring = []
            for k in range(num_bnd):
                bv = bot_bnd[k]
                v_new = bm.verts.new((bv.co.x, bv.co.y, z))
                curr_ring.append(v_new)
            for k in range(num_bnd):
                k_next = (k + 1) % num_bnd
                bm.faces.new((prev_ring[k], prev_ring[k_next], curr_ring[k_next], curr_ring[k]))
            prev_ring = curr_ring
            
        for k in range(num_bnd):
            k_next = (k + 1) % num_bnd
            bm.faces.new((prev_ring[k], prev_ring[k_next], top_bnd[k_next], top_bnd[k]))
    else:
        for k in range(num_bnd):
            k_next = (k + 1) % num_bnd
            bm.faces.new((bot_bnd[k], bot_bnd[k_next], top_bnd[k_next], top_bnd[k]))
            
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = loc
    obj.rotation_euler = rot
    return obj

# Root Object
root = bpy.data.objects.new("KitchenCabinet_Root", None)
bpy.context.scene.collection.objects.link(root)

# ---------------------------------------------------------
# CARCASS STRUCTURE
# ---------------------------------------------------------
top_panel = add_box("Carcass_Top", (0, 0, H/2 - T/2), (W, D, T))
bot_panel = add_box("Carcass_Bottom", (0, 0, -H/2 + T/2), (W, D, T))
left_panel = add_box("Carcass_Left", (-W/2 + T/2, 0, 0), (T, D, H - 2*T))
right_panel = add_box("Carcass_Right", (W/2 - T/2, 0, 0), (T, D, H - 2*T))
back_panel = add_box("Carcass_Back", (0, -D/2 + T_BACK/2 + 0.005, 0), (W - 2*T, T_BACK, H - 2*T))

bay_x_centers = []
for i in range(NUM_BAYS):
    cx = -W/2 + T + W_BAY/2 + i * (W_BAY + T)
    bay_x_centers.append(cx)
    if i < NUM_BAYS - 1:
        div_x = -W/2 + T + (i + 1) * W_BAY + i * T + T/2
        add_box(f"Carcass_Divider_{i+1}", (div_x, 0, 0), (T, D - 0.01, H - 2*T))

# Common Y depth for inner shelves & door alignment
shelf_d = D - T_BACK - 0.03
shelf_y = (-D/2 + T_BACK + 0.005) + shelf_d/2 + 0.01
door_y = D/2 + T/2
h_inner = H - 2*T

# ---------------------------------------------------------
# BAY 0: DOUBLE CLOSED DOORS (FAR LEFT)
# ---------------------------------------------------------
cx0 = bay_x_centers[0]
door_w0 = (W_BAY - 0.004) / 2
door_h0 = H - 2*T - 0.004

add_box("Door_B0_Left", (cx0 - door_w0/2 - 0.001, door_y, 0), (door_w0, T, door_h0))
add_box("Door_B0_Right", (cx0 + door_w0/2 + 0.001, door_y, 0), (door_w0, T, door_h0))

# Sleek Minimalist Vertical Bar Handles (Quad Cylinders)
h_radius = 0.005
h_len = 0.22
h_y = door_y + T/2 + 0.012
add_quad_cylinder("Handle_B0_L", (cx0 - 0.02, h_y, -0.05), h_radius, h_len)
add_quad_cylinder("Handle_B0_R", (cx0 + 0.02, h_y, -0.05), h_radius, h_len)

# Handle Standoff Mounts (Quad Cylinders)
mount_idx = 0
for hx in [cx0 - 0.02, cx0 + 0.02]:
    for hz in [-0.05 - h_len/2 + 0.02, -0.05 + h_len/2 - 0.02]:
        mount_idx += 1
        add_quad_cylinder(f"HandleMount_{mount_idx}", (hx, door_y + T/2 + 0.006, hz), 0.004, 0.012, rot=(math.pi/2, 0, 0))

# ---------------------------------------------------------
# BAY 1: OPEN SHELVING & DISPLAY (CENTER LEFT)
# ---------------------------------------------------------
cx1 = bay_x_centers[1]
pin_idx = 0
for s in range(2):
    sz = -h_inner/2 + (s + 1) * (h_inner / 3)
    add_box(f"Shelf_B1_{s+1}", (cx1, shelf_y, sz), (W_BAY - 0.002, shelf_d, T))
    # Metal shelf pin accents (Quad Cylinders)
    for px in [-W_BAY/2 + 0.04, W_BAY/2 - 0.04]:
        for py in [-shelf_d/2 + 0.04, shelf_d/2 - 0.04]:
            pin_idx += 1
            add_quad_cylinder(f"ShelfPin_{pin_idx}", (cx1 + px, shelf_y + py, sz - T/2 - 0.003), 0.003, 0.008)

# Lower Shelf Display Props: Storage Canisters (Quad Cylinders)
sz0 = -h_inner/2 + (0 + 1) * (h_inner / 3)
for c_idx, c_x_off in enumerate([-0.13, 0.0, 0.13]):
    c_h = 0.11 + (c_idx % 2) * 0.03
    c_r = 0.042
    add_quad_cylinder(f"Canister_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h/2), c_r, c_h)
    add_quad_cylinder(f"CanisterLid_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h + 0.006), c_r + 0.002, 0.012)
    add_quad_cylinder(f"CanisterKnob_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h + 0.016), 0.008, 0.01)

# Middle Shelf Display Props: Stacked Ceramics & Mugs (Quad Cylinders)
sz1 = -h_inner/2 + (1 + 1) * (h_inner / 3)
for p in range(5):
    add_quad_cylinder(f"Plate_{p}", (cx1 - 0.1, shelf_y, sz1 + T/2 + p * 0.009 + 0.0045), 0.075, 0.009)

add_quad_cylinder("Mug_1", (cx1 + 0.08, shelf_y - 0.04, sz1 + T/2 + 0.045), 0.035, 0.09)
add_quad_cylinder("Mug_2", (cx1 + 0.08, shelf_y + 0.05, sz1 + T/2 + 0.045), 0.035, 0.09)

# ---------------------------------------------------------
# BAY 2: FLUTED / SLATTED ACCENT DOOR (CENTER RIGHT)
# ---------------------------------------------------------
cx2 = bay_x_centers[2]
door_b2_w = W_BAY - 0.003
add_box("Door_B2_Base", (cx2, door_y, 0), (door_b2_w, T, door_h0))

# Vertical Decorative Slats
num_slats = 24
slat_w = 0.007
slat_d = 0.006
slat_spacing = (door_b2_w - slat_w) / (num_slats - 1)
slat_start_x = cx2 - door_b2_w/2 + slat_w/2

for i in range(num_slats):
    sx = slat_start_x + i * slat_spacing
    add_box(f"Slat_{i}", (sx, door_y + T/2 + slat_d/2, 0), (slat_w, slat_d, door_h0 - 0.004))

# Recessed Edge Pull Handle
add_box("PullHandle_B2", (cx2, door_y + T/2 + 0.006, -door_h0/2 + 0.012), (0.16, 0.014, 0.005))

# ---------------------------------------------------------
# BAY 3: CUBBY GRID & WINE/TRAY RACK (FAR RIGHT)
# ---------------------------------------------------------
cx3 = bay_x_centers[3]

# Mid horizontal divider
add_box("Divider_B3_Horiz", (cx3, shelf_y, 0), (W_BAY - 0.002, shelf_d, T))

# Upper section shelf
add_box("Shelf_B3_Top", (cx3, shelf_y, h_inner/4), (W_BAY - 0.002, shelf_d, T))

# Lower section vertical cubby dividers
num_cubbies = 4
v_div_w = T
cubby_w = (W_BAY - (num_cubbies + 1) * v_div_w) / num_cubbies
sub_h = (h_inner / 2) - T

for i in range(1, num_cubbies):
    vx = cx3 - W_BAY/2 + v_div_w + i * (cubby_w + v_div_w) - v_div_w/2
    add_box(f"Cubby_VDiv_{i}", (vx, shelf_y, -h_inner/4), (v_div_w, shelf_d, sub_h))

# Wine Bottle Props in Cubbies (Quad Cylinders)
for b_i, cubby_idx in enumerate([0, 2]):
    bx = cx3 - W_BAY/2 + v_div_w + cubby_idx * (cubby_w + v_div_w) + cubby_w/2
    by = shelf_y
    bz = -h_inner/4 + 0.025
    add_quad_cylinder(f"BottleBody_{b_i}", (bx, by - 0.02, bz), 0.033, 0.19, rot=(math.pi/2, 0, 0))
    add_quad_cylinder(f"BottleNeck_{b_i}", (bx, by + 0.11, bz), 0.013, 0.07, rot=(math.pi/2, 0, 0))

# ---------------------------------------------------------
# UNDER-CABINET LIGHTING STRIP & REAR MOUNTING DETAIL
# ---------------------------------------------------------
# Bottom LED profile extrusion channel
add_box("LED_Channel", (0, D/2 - 0.04, -H/2 - 0.006), (W - 0.04, 0.02, 0.01))
add_box("LED_Diffuser", (0, D/2 - 0.04, -H/2 - 0.012), (W - 0.06, 0.016, 0.003))

# Wall Mounting Cleat (Back Panel)
add_box("MountingCleat", (0, -D/2 - 0.008, H/2 - 0.06), (W * 0.88, 0.016, 0.04))

# ---------------------------------------------------------
# PARENT ALL TO ROOT
# ---------------------------------------------------------
for obj in bpy.data.objects:
    if obj != root and obj.parent is None:
        obj.parent = root