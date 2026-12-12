import bpy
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

# Materials
dark_mat = bpy.data.materials.new(name="DarkCabinetMat")
dark_mat.use_nodes = True
if dark_mat.node_tree and dark_mat.node_tree.nodes.get("Principled BSDF"):
    dark_mat.node_tree.nodes["Principled BSDF"].inputs['Base Color'].default_value = (0.08, 0.09, 0.10, 1.0)
    dark_mat.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.4
dark_mat.diffuse_color = (0.08, 0.09, 0.10, 1.0)

dark_wood_mat = bpy.data.materials.new(name="DarkInteriorMat")
dark_wood_mat.use_nodes = True
if dark_wood_mat.node_tree and dark_wood_mat.node_tree.nodes.get("Principled BSDF"):
    dark_wood_mat.node_tree.nodes["Principled BSDF"].inputs['Base Color'].default_value = (0.14, 0.13, 0.12, 1.0)
    dark_wood_mat.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.5
dark_wood_mat.diffuse_color = (0.14, 0.13, 0.12, 1.0)

brass_mat = bpy.data.materials.new(name="BrassMat")
brass_mat.use_nodes = True
if brass_mat.node_tree and brass_mat.node_tree.nodes.get("Principled BSDF"):
    brass_mat.node_tree.nodes["Principled BSDF"].inputs['Base Color'].default_value = (0.7, 0.52, 0.25, 1.0)
    brass_mat.node_tree.nodes["Principled BSDF"].inputs['Metallic'].default_value = 0.85
    brass_mat.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.25
brass_mat.diffuse_color = (0.7, 0.52, 0.25, 1.0)

ceramic_mat = bpy.data.materials.new(name="CeramicMat")
ceramic_mat.use_nodes = True
if ceramic_mat.node_tree and ceramic_mat.node_tree.nodes.get("Principled BSDF"):
    ceramic_mat.node_tree.nodes["Principled BSDF"].inputs['Base Color'].default_value = (0.75, 0.72, 0.68, 1.0)
    ceramic_mat.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.3
ceramic_mat.diffuse_color = (0.75, 0.72, 0.68, 1.0)

glass_mat = bpy.data.materials.new(name="DarkGlassMat")
glass_mat.use_nodes = True
if glass_mat.node_tree and glass_mat.node_tree.nodes.get("Principled BSDF"):
    glass_mat.node_tree.nodes["Principled BSDF"].inputs['Base Color'].default_value = (0.05, 0.12, 0.08, 1.0)
    glass_mat.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.15
glass_mat.diffuse_color = (0.05, 0.12, 0.08, 1.0)

def apply_bevel(obj, width=0.0015, segments=3):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)

def add_box(name, loc, size, rot=(0,0,0), mat=dark_mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    apply_bevel(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj

def add_cylinder(name, loc, radius, depth, rot=(0,0,0), mat=dark_mat):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        obj.data.materials.append(mat)
    return obj

# Root Object
root = bpy.data.objects.new("KitchenCabinet_Root", None)
bpy.context.scene.collection.objects.link(root)

# Carcass Outer Structure
top_panel = add_box("Carcass_Top", (0, 0, H/2 - T/2), (W, D, T), mat=dark_mat)
bot_panel = add_box("Carcass_Bottom", (0, 0, -H/2 + T/2), (W, D, T), mat=dark_mat)
left_panel = add_box("Carcass_Left", (-W/2 + T/2, 0, 0), (T, D, H - 2*T), mat=dark_mat)
right_panel = add_box("Carcass_Right", (W/2 - T/2, 0, 0), (T, D, H - 2*T), mat=dark_mat)
back_panel = add_box("Carcass_Back", (0, -D/2 + T_BACK/2 + 0.005, 0), (W - 2*T, T_BACK, H - 2*T), mat=dark_wood_mat)

bay_x_centers = []
for i in range(NUM_BAYS):
    cx = -W/2 + T + W_BAY/2 + i * (W_BAY + T)
    bay_x_centers.append(cx)
    if i < NUM_BAYS - 1:
        div_x = -W/2 + T + (i + 1) * W_BAY + i * T + T/2
        add_box(f"Carcass_Divider_{i+1}", (div_x, 0, 0), (T, D - 0.01, H - 2*T), mat=dark_wood_mat)

shelf_d = D - T_BACK - 0.03
shelf_y = (-D/2 + T_BACK + 0.005) + shelf_d/2 + 0.01
door_y = D/2 + T/2
h_inner = H - 2*T

# BAY 0: DOUBLE CLOSED DOORS (FAR LEFT)
cx0 = bay_x_centers[0]
door_w0 = (W_BAY - 0.004) / 2
door_h0 = H - 2*T - 0.004

add_box("Door_B0_Left", (cx0 - door_w0/2 - 0.001, door_y, 0), (door_w0, T, door_h0), mat=dark_mat)
add_box("Door_B0_Right", (cx0 + door_w0/2 + 0.001, door_y, 0), (door_w0, T, door_h0), mat=dark_mat)

# Brass Handles
h_radius = 0.005
h_len = 0.22
h_y = door_y + T/2 + 0.012
add_cylinder("Handle_B0_L", (cx0 - 0.02, h_y, -0.05), h_radius, h_len, mat=brass_mat)
add_cylinder("Handle_B0_R", (cx0 + 0.02, h_y, -0.05), h_radius, h_len, mat=brass_mat)

for hx in [cx0 - 0.02, cx0 + 0.02]:
    for hz in [-0.05 - h_len/2 + 0.02, -0.05 + h_len/2 - 0.02]:
        add_cylinder("HandleMount", (hx, door_y + T/2 + 0.006, hz), 0.004, 0.012, rot=(math.pi/2, 0, 0), mat=brass_mat)

# BAY 1: OPEN SHELVING & DISPLAY (CENTER LEFT)
cx1 = bay_x_centers[1]
for s in range(2):
    sz = -h_inner/2 + (s + 1) * (h_inner / 3)
    add_box(f"Shelf_B1_{s+1}", (cx1, shelf_y, sz), (W_BAY - 0.002, shelf_d, T), mat=dark_wood_mat)

# Canister Props
sz0 = -h_inner/2 + (0 + 1) * (h_inner / 3)
for c_idx, c_x_off in enumerate([-0.13, 0.0, 0.13]):
    c_h = 0.11 + (c_idx % 2) * 0.03
    c_r = 0.042
    add_cylinder(f"Canister_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h/2), c_r, c_h, mat=ceramic_mat)
    add_cylinder(f"CanisterLid_{c_idx}", (cx1 + c_x_off, shelf_y, sz0 + T/2 + c_h + 0.006), c_r + 0.002, 0.012, mat=brass_mat)

# Plate & Mug Props
sz1 = -h_inner/2 + (1 + 1) * (h_inner / 3)
for p in range(5):
    add_cylinder(f"Plate_{p}", (cx1 - 0.1, shelf_y, sz1 + T/2 + p * 0.009 + 0.0045), 0.075, 0.009, mat=ceramic_mat)

add_cylinder("Mug_1", (cx1 + 0.08, shelf_y - 0.04, sz1 + T/2 + 0.045), 0.035, 0.09, mat=ceramic_mat)
add_cylinder("Mug_2", (cx1 + 0.08, shelf_y + 0.05, sz1 + T/2 + 0.045), 0.035, 0.09, mat=ceramic_mat)

# BAY 2: FLUTED ACCENT DOOR (CENTER RIGHT)
cx2 = bay_x_centers[2]
door_b2_w = W_BAY - 0.003
add_box("Door_B2_Base", (cx2, door_y, 0), (door_b2_w, T, door_h0), mat=dark_mat)

num_slats = 24
slat_w = 0.007
slat_d = 0.006
slat_spacing = (door_b2_w - slat_w) / (num_slats - 1)
slat_start_x = cx2 - door_b2_w/2 + slat_w/2

for i in range(num_slats):
    sx = slat_start_x + i * slat_spacing
    add_box(f"Slat_{i}", (sx, door_y + T/2 + slat_d/2, 0), (slat_w, slat_d, door_h0 - 0.004), mat=dark_mat)

add_box("PullHandle_B2", (cx2, door_y + T/2 + 0.006, -door_h0/2 + 0.018), (0.16, 0.014, 0.005), mat=brass_mat)

# BAY 3: CUBBY GRID & WINE RACK (FAR RIGHT)
cx3 = bay_x_centers[3]

add_box("Divider_B3_Horiz", (cx3, shelf_y, 0), (W_BAY - 0.002, shelf_d, T), mat=dark_wood_mat)
add_box("Shelf_B3_Top", (cx3, shelf_y, h_inner/4), (W_BAY - 0.002, shelf_d, T), mat=dark_wood_mat)

num_cubbies = 4
v_div_w = T
cubby_w = (W_BAY - (num_cubbies + 1) * v_div_w) / num_cubbies
sub_h = (h_inner / 2) - T

for i in range(1, num_cubbies):
    vx = cx3 - W_BAY/2 + v_div_w + i * (cubby_w + v_div_w) - v_div_w/2
    add_box(f"Cubby_VDiv_{i}", (vx, shelf_y, -h_inner/4), (v_div_w, shelf_d, sub_h), mat=dark_wood_mat)

# Wine Bottles (Connected Geometry)
for b_i, cubby_idx in enumerate([0, 2]):
    bx = cx3 - W_BAY/2 + v_div_w + cubby_idx * (cubby_w + v_div_w) + cubby_w/2
    by = shelf_y - 0.03
    bz = -h_inner/4 + 0.035
    
    body_len = 0.18
    neck_len = 0.07
    add_cylinder(f"BottleBody_{b_i}", (bx, by - body_len/2, bz), 0.033, body_len, rot=(math.pi/2, 0, 0), mat=glass_mat)
    add_cylinder(f"BottleNeck_{b_i}", (bx, by + neck_len/2, bz), 0.013, neck_len, rot=(math.pi/2, 0, 0), mat=glass_mat)

# Lighting Profile & Mount
add_box("LED_Channel", (0, D/2 - 0.04, -H/2 - 0.006), (W - 0.04, 0.02, 0.01), mat=brass_mat)
add_box("MountingCleat", (0, -D/2 + 0.008, H/2 - 0.04), (W * 0.88, 0.012, 0.03), mat=dark_wood_mat)

# Parent all objects to root
for obj in bpy.data.objects:
    if obj != root and obj.parent is None:
        obj.parent = root