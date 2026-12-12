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

def create_beveled_box_mesh(name, size, r=0.0015):
    """Creates a box with rounded bevel edges and 100% pure quad topology (54 quads, max valence 4)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    sx, sy, sz = abs(size[0]), abs(size[1]), abs(size[2])
    r = min(r, sx * 0.25, sy * 0.25, sz * 0.25)

    x_inner = max(0.0, sx / 2.0 - r)
    y_inner = max(0.0, sy / 2.0 - r)
    z_inner = max(0.0, sz / 2.0 - r)

    vert_grid = {}

    for i in range(4):
        for j in range(4):
            for k in range(4):
                if i in (0, 3) or j in (0, 3) or k in (0, 3):
                    px = -x_inner if i < 2 else x_inner
                    py = -y_inner if j < 2 else y_inner
                    pz = -z_inner if k < 2 else z_inner

                    dx = -1.0 if i == 0 else (1.0 if i == 3 else 0.0)
                    dy = -1.0 if j == 0 else (1.0 if j == 3 else 0.0)
                    dz = -1.0 if k == 0 else (1.0 if k == 3 else 0.0)

                    length = math.sqrt(dx * dx + dy * dy + dz * dz)
                    if length > 0:
                        ox = (dx / length) * r
                        oy = (dy / length) * r
                        oz = (dz / length) * r
                    else:
                        ox, oy, oz = 0.0, 0.0, 0.0

                    vx = px + ox
                    vy = py + oy
                    vz = pz + oz

                    vert_grid[(i, j, k)] = bm.verts.new((vx, vy, vz))

    # 1. -X face
    for j in range(3):
        for k in range(3):
            v00 = vert_grid[(0, j, k)]
            v01 = vert_grid[(0, j, k + 1)]
            v11 = vert_grid[(0, j + 1, k + 1)]
            v10 = vert_grid[(0, j + 1, k)]
            bm.faces.new((v00, v01, v11, v10))

    # 2. +X face
    for j in range(3):
        for k in range(3):
            v00 = vert_grid[(3, j, k)]
            v10 = vert_grid[(3, j + 1, k)]
            v11 = vert_grid[(3, j + 1, k + 1)]
            v01 = vert_grid[(3, j, k + 1)]
            bm.faces.new((v00, v10, v11, v01))

    # 3. -Y face
    for i in range(3):
        for k in range(3):
            v00 = vert_grid[(i, 0, k)]
            v10 = vert_grid[(i + 1, 0, k)]
            v11 = vert_grid[(i + 1, 0, k + 1)]
            v01 = vert_grid[(i, 0, k + 1)]
            bm.faces.new((v00, v10, v11, v01))

    # 4. +Y face
    for i in range(3):
        for k in range(3):
            v00 = vert_grid[(i, 3, k)]
            v01 = vert_grid[(i, 3, k + 1)]
            v11 = vert_grid[(i + 1, 3, k + 1)]
            v10 = vert_grid[(i + 1, 3, k)]
            bm.faces.new((v00, v01, v11, v10))

    # 5. -Z face
    for i in range(3):
        for j in range(3):
            v00 = vert_grid[(i, j, 0)]
            v01 = vert_grid[(i, j + 1, 0)]
            v11 = vert_grid[(i + 1, j + 1, 0)]
            v10 = vert_grid[(i + 1, j, 0)]
            bm.faces.new((v00, v01, v11, v10))

    # 6. +Z face
    for i in range(3):
        for j in range(3):
            v00 = vert_grid[(i, j, 3)]
            v10 = vert_grid[(i + 1, j, 3)]
            v11 = vert_grid[(i + 1, j + 1, 3)]
            v01 = vert_grid[(i, j + 1, 3)]
            bm.faces.new((v00, v10, v11, v01))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def add_box(name, loc, size, rot=(0,0,0)):
    min_dim = min(abs(size[0]), abs(size[1]), abs(size[2]))
    bevel_w = min(0.0015, min_dim * 0.12)
    mesh = create_beveled_box_mesh(name + "_mesh", size, r=bevel_w)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    return obj

def create_quad_cylinder_mesh(name, radius, depth, N=4):
    """Creates a cylinder with 100% quad topology (quad grid caps, no n-gons or triangle fans)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    grid_verts_bottom = {}
    grid_verts_top = {}
    
    z_bot = -depth / 2.0
    z_top = depth / 2.0
    
    for j in range(N + 1):
        for i in range(N + 1):
            x_raw = -1.0 + 2.0 * i / N
            y_raw = -1.0 + 2.0 * j / N
            
            # Squircular mapping: square [-1,1]^2 to unit circle
            if abs(x_raw) < 1e-7 and abs(y_raw) < 1e-7:
                u, v = 0.0, 0.0
            else:
                u = x_raw * math.sqrt(max(0.0, 1.0 - (y_raw**2) / 2.0))
                v = y_raw * math.sqrt(max(0.0, 1.0 - (x_raw**2) / 2.0))
            
            px = u * radius
            py = v * radius
            
            v_bot = bm.verts.new((px, py, z_bot))
            v_top = bm.verts.new((px, py, z_top))
            
            grid_verts_bottom[(i, j)] = v_bot
            grid_verts_top[(i, j)] = v_top
            
    # Bottom cap (looking from below, -Z normal)
    for j in range(N):
        for i in range(N):
            v00 = grid_verts_bottom[(i, j)]
            v10 = grid_verts_bottom[(i + 1, j)]
            v11 = grid_verts_bottom[(i + 1, j + 1)]
            v01 = grid_verts_bottom[(i, j + 1)]
            bm.faces.new((v00, v01, v11, v10))
            
    # Top cap (looking from above, +Z normal)
    for j in range(N):
        for i in range(N):
            v00 = grid_verts_top[(i, j)]
            v10 = grid_verts_top[(i + 1, j)]
            v11 = grid_verts_top[(i + 1, j + 1)]
            v01 = grid_verts_top[(i, j + 1)]
            bm.faces.new((v00, v10, v11, v01))

    # Side faces
    boundary_coords = []
    for i in range(N):
        boundary_coords.append((i, 0))
    for j in range(N):
        boundary_coords.append((N, j))
    for i in range(N, 0, -1):
        boundary_coords.append((i, N))
    for j in range(N, 0, -1):
        boundary_coords.append((0, j))
        
    num_b = len(boundary_coords)
    for idx in range(num_b):
        c1 = boundary_coords[idx]
        c2 = boundary_coords[(idx + 1) % num_b]
        
        b1 = grid_verts_bottom[c1]
        b2 = grid_verts_bottom[c2]
        t2 = grid_verts_top[c2]
        t1 = grid_verts_top[c1]
        
        bm.faces.new((b1, b2, t2, t1))
        
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    return mesh

def add_cylinder(name, loc, radius, depth, rot=(0,0,0), N=4):
    mesh = create_quad_cylinder_mesh(name + "_mesh", radius, depth, N=N)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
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

# Sleek Minimalist Vertical Bar Handles
h_radius = 0.005
h_len = 0.22
h_y = door_y + T/2 + 0.012
add_cylinder("Handle_B0_L", (cx0 - 0.02, h_y, -0.05), h_radius, h_len)
add_cylinder("Handle_B0_R", (cx0 + 0.02, h_y, -0.05), h_radius, h_len)

# Handle Standoff Mounts
for hx in [cx0 - 0.02, cx0 + 0.02]:
    for hz in [-0.05 - h_len/2 + 0.02, -0.05 + h_len/2 - 0.02]:
        add_cylinder("HandleMount", (hx, door_y + T/2 + 0.006, hz), 0.004, 0.012, rot=(math.pi/2, 0, 0))

# ---------------------------------------------------------
# BAY 1: OPEN SHELVING & DISPLAY (CENTER LEFT)
# ---------------------------------------------------------
cx1 = bay_x_centers[1]
for s in range(2):
    sz = -h_inner/2 + (s + 1) * (h_inner / 3)
    add_box(f"Shelf_B1_{s+1}", (cx1, shelf_y, sz), (W_BAY - 0.002, shelf_d, T))
    # Metal shelf pin accents
    for px in [-W_BAY/2 + 0.04, W_BAY/2 - 0.04]:
        for py in [-shelf_d/2 + 0.04, shelf_d/2 - 0.04]:
            add_cylinder("ShelfPin", (cx1 + px, shelf_y + py, sz - T/2 - 0.003), 0.003, 0.008)

# Lower Shelf Display Props: Storage Canisters
sz0 = -h_inner/2 + (0 + 1) * (h_inner / 3)
for c_idx, c_x_off in enumerate([-0.13, 0.0, 0.13]):
    c_h = 0.11 + (c_idx % 2) * 0.03
    c_r = 0.042
    add_cylinder(f"Canister_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h/2), c_r, c_h)
    add_cylinder(f"CanisterLid_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h + 0.006), c_r + 0.002, 0.012)
    add_cylinder(f"CanisterKnob_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h + 0.016), 0.008, 0.01)

# Middle Shelf Display Props: Stacked Ceramics
sz1 = -h_inner/2 + (1 + 1) * (h_inner / 3)
for p in range(5):
    add_cylinder(f"Plate_{p}", (cx1 - 0.1, shelf_y, sz1 + T/2 + p * 0.009 + 0.0045), 0.075, 0.009)

add_cylinder("Mug_1", (cx1 + 0.08, shelf_y - 0.04, sz1 + T/2 + 0.045), 0.035, 0.09)
add_cylinder("Mug_2", (cx1 + 0.08, shelf_y + 0.05, sz1 + T/2 + 0.045), 0.035, 0.09)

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

# Wine Bottle Props in Cubbies
for b_i, cubby_idx in enumerate([0, 2]):
    bx = cx3 - W_BAY/2 + v_div_w + cubby_idx * (cubby_w + v_div_w) + cubby_w/2
    by = shelf_y
    bz = -h_inner/4 + 0.025
    add_cylinder(f"BottleBody_{b_i}", (bx, by - 0.02, bz), 0.033, 0.19, rot=(math.pi/2, 0, 0))
    add_cylinder(f"BottleNeck_{b_i}", (bx, by + 0.11, bz), 0.013, 0.07, rot=(math.pi/2, 0, 0))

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
for obj in list(bpy.data.objects):
    if obj != root and obj.parent is None:
        obj.parent = root
