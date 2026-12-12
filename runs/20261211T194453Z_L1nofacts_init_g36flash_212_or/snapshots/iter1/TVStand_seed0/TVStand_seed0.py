import math
import bpy
import bmesh

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# --- Material Setup ---

wood_mat = bpy.data.materials.new(name="PalePeachBlondWood")
wood_mat.use_nodes = True
nodes = wood_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.88, 0.72, 0.58, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35

accent_mat = bpy.data.materials.new(name="DarkAccent")
accent_mat.use_nodes = True
bsdf_acc = accent_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_acc:
    bsdf_acc.inputs['Base Color'].default_value = (0.1, 0.1, 0.1, 1.0)
    bsdf_acc.inputs['Roughness'].default_value = 0.6

# --- Geometry Helper Functions ---

def create_box(name, size, location, bevel_radius=0.003, mat=wood_mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    obj.location = location
    
    if mat:
        obj.data.materials.append(mat)
        
    if bevel_radius > 0:
        bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel.width = bevel_radius
        bevel.segments = 2
        bevel.limit_method = 'ANGLE'
        bevel.angle_limit = math.radians(40)
        
    return obj

def create_tapered_leg(name, top_location, rx_deg, ry_deg, length=0.14, r_top=0.02, r_bot=0.012, wood_m=wood_mat, dark_m=accent_mat):
    bm = bmesh.new()
    segments = 32
    top_verts = []
    bot_verts = []
    
    # Main leg shaft (origin at top face center)
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        top_verts.append(bm.verts.new((r_top * cos_a, r_top * sin_a, 0.0)))
        bot_verts.append(bm.verts.new((r_bot * cos_a, r_bot * sin_a, -length)))
        
    bm.verts.ensure_lookup_table()
    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new([top_verts[i], top_verts[i_next], bot_verts[i_next], bot_verts[i]])
        f.smooth = True
    f_top = bm.faces.new(reversed(top_verts))
    f_top.smooth = False
    
    # Bottom foot pad
    pad_h = 0.008
    pad_r = r_bot * 1.08
    pad_top_verts = []
    pad_bot_verts = []
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        pad_top_verts.append(bm.verts.new((pad_r * cos_a, pad_r * sin_a, -length)))
        pad_bot_verts.append(bm.verts.new((pad_r * cos_a, pad_r * sin_a, -length - pad_h)))
        
    bm.verts.ensure_lookup_table()
    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new([pad_top_verts[i], pad_top_verts[i_next], pad_bot_verts[i_next], pad_bot_verts[i]])
        f.smooth = True
    f_bot = bm.faces.new(pad_bot_verts)
    f_bot.smooth = False
    
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    
    if wood_m:
        obj.data.materials.append(wood_m)
        
    obj.rotation_euler = (math.radians(rx_deg), math.radians(ry_deg), 0)
    obj.location = top_location
    return obj

# --- Main Parameters ---

W = 2.2         # Total width
D = 0.42        # Total depth
H = 0.35        # Cabinet box height
L_H = 0.14      # Leg height
T_outer = 0.024 # Outer frame thickness
T_inner = 0.018 # Partition thickness
T_back = 0.008  # Back panel thickness

Z_leg_top = L_H
Z_bottom_panel = L_H + T_outer / 2.0
Z_top_panel = L_H + H - T_outer / 2.0
Z_center = L_H + H / 2.0
H_interior = H - 2 * T_outer

all_parts = []

# 1. Main Cabinet Shell
top_panel = create_box("TopPanel", (W, D, T_outer), (0, 0, Z_top_panel))
bottom_panel = create_box("BottomPanel", (W, D, T_outer), (0, 0, Z_bottom_panel))
left_panel = create_box("LeftPanel", (T_outer, D, H_interior), (-W/2.0 + T_outer/2.0, 0, Z_center))
right_panel = create_box("RightPanel", (T_outer, D, H_interior), (W/2.0 - T_outer/2.0, 0, Z_center))

all_parts.extend([top_panel, bottom_panel, left_panel, right_panel])

# 2. Partitions for 4 Open Compartments
interior_w = W - 2 * T_outer
num_compartments = 4
num_partitions = num_compartments - 1
compartment_w = (interior_w - num_partitions * T_inner) / num_compartments

partition_d = D - 0.025 # Slight inset from front and back
p_x_start = -interior_w / 2.0 + compartment_w

for i in range(num_partitions):
    p_x = p_x_start + i * (compartment_w + T_inner) + T_inner / 2.0
    part = create_box(f"Partition_{i+1}", (T_inner, partition_d, H_interior), (p_x, 0.005, Z_center), bevel_radius=0.002)
    all_parts.append(part)

# 3. Recessed Back Panel with Cable Pass-Through Holes
back_y = -D/2.0 + 0.015 + T_back/2.0
back_panel = create_box("BackPanel", (interior_w, T_back, H_interior), (0, back_y, Z_center), bevel_radius=0.001)

# Add cable holes in back panel for each compartment
comp_centers_x = []
for i in range(num_compartments):
    cx = -interior_w / 2.0 + i * (compartment_w + T_inner) + compartment_w / 2.0
    comp_centers_x.append(cx)

for i, cx in enumerate(comp_centers_x):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.028,
        depth=T_back * 4.0,
        location=(cx, back_y, Z_center),
        rotation=(math.radians(90), 0, 0)
    )
    cutter = bpy.context.active_object
    
    bool_mod = back_panel.modifiers.new(name=f"Hole_{i+1}", type='BOOLEAN')
    bool_mod.object = cutter
    bool_mod.operation = 'DIFFERENCE'
    
    bpy.context.view_layer.objects.active = back_panel
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

all_parts.append(back_panel)

# 4. Angled Tapered Legs
leg_x = W / 2.0 - 0.16
leg_y = D / 2.0 - 0.08

leg_configs = [
    ("Leg_FL", (-leg_x,  leg_y, Z_leg_top),  5.0, -5.0),
    ("Leg_FR", ( leg_x,  leg_y, Z_leg_top),  5.0,  5.0),
    ("Leg_BL", (-leg_x, -leg_y, Z_leg_top), -5.0, -5.0),
    ("Leg_BR", ( leg_x, -leg_y, Z_leg_top), -5.0,  5.0),
]

for name, pos, rx, ry in leg_configs:
    leg = create_tapered_leg(name, pos, rx, ry, length=L_H, r_top=0.022, r_bot=0.013)
    all_parts.append(leg)

# Center support leg
center_leg = create_tapered_leg("Leg_Center", (0, 0, Z_leg_top), 0.0, 0.0, length=L_H, r_top=0.018, r_bot=0.015)
all_parts.append(center_leg)

# --- Final Assembly ---

# Apply modifiers on all objects
for obj in all_parts:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

# Select and join all parts into a single TV Stand object
bpy.ops.object.select_all(action='DESELECT')
for obj in all_parts:
    obj.select_set(True)

bpy.context.view_layer.objects.active = all_parts[0]
bpy.ops.object.join()

tv_stand = bpy.context.active_object
tv_stand.name = "TV_Stand"

# Apply smooth_by_angle operator for Blender 4.1+ / 5.0
bpy.ops.object.select_all(action='DESELECT')
tv_stand.select_set(True)
bpy.context.view_layer.objects.active = tv_stand

try:
    bpy.ops.object.smooth_by_angle(angle=math.radians(40))
except Exception:
    pass

# Align origin to bottom center (Z = 0)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
min_z = min((tv_stand.matrix_world @ v.co).z for v in tv_stand.data.vertices)
tv_stand.location.z -= min_z
bpy.ops.object.transform_apply(location=True)