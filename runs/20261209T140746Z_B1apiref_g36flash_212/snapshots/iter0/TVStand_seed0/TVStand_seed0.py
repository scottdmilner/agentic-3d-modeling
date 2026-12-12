import bpy
import bmesh
import math
from mathutils import Vector, Euler

# Clear scene and reset 3D cursor
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)
bpy.context.scene.cursor.location = (0, 0, 0)

# Setup materials
mat_wood = bpy.data.materials.new(name="PalePeachBlondWood")
nodes_w = mat_wood.node_tree.nodes
bsdf_w = nodes_w.get("Principled BSDF")
if bsdf_w:
    bsdf_w.inputs['Base Color'].default_value = (0.92, 0.77, 0.65, 1.0)
    bsdf_w.inputs['Roughness'].default_value = 0.38

mat_metal = bpy.data.materials.new(name="BrassAccents")
nodes_m = mat_metal.node_tree.nodes
bsdf_m = nodes_m.get("Principled BSDF")
if bsdf_m:
    bsdf_m.inputs['Base Color'].default_value = (0.78, 0.64, 0.38, 1.0)
    bsdf_m.inputs['Metallic'].default_value = 0.9
    bsdf_m.inputs['Roughness'].default_value = 0.25

mat_dark = bpy.data.materials.new(name="DarkGrommet")
nodes_d = mat_dark.node_tree.nodes
bsdf_d = nodes_d.get("Principled BSDF")
if bsdf_d:
    bsdf_d.inputs['Base Color'].default_value = (0.12, 0.12, 0.14, 1.0)
    bsdf_d.inputs['Roughness'].default_value = 0.5

# Helper to create bevelled cuboids
def create_board(name, size, location, bevel_radius=0.002, material=mat_wood):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    obj.location = location
    
    if bevel_radius > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_radius
        bev.segments = 3
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)
        bpy.ops.object.modifier_apply(modifier=bev.name)
        
    if material:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(material)
        else:
            obj.data.materials[0] = material
            
    return obj

# Key Dimensions (meters)
W = 1.90      # Total width
D = 0.42      # Depth
H = 0.36      # Cabinet height
leg_h = 0.16  # Leg height
t = 0.022     # Wood panel thickness (22mm)

z_bottom = leg_h
z_top = leg_h + H
z_center = leg_h + H / 2.0

# 1. Main Cabinet Outer Frame
top_board = create_board("Top_Board", (W, D, t), (0, 0, z_top - t/2))
bot_board = create_board("Bottom_Board", (W, D, t), (0, 0, z_bottom + t/2))

side_h = H - 2 * t
side_l = create_board("Side_Left", (t, D, side_h), (-W/2 + t/2, 0, z_center))
side_r = create_board("Side_Right", (t, D, side_h), (W/2 - t/2, 0, z_center))

# 2. Four open shelf compartments side-by-side (3 vertical partitions)
inner_w = W - 2 * t
w_bay = (inner_w - 3 * t) / 4.0
div_depth = D - 0.01

div_x_positions = [
    -W/2 + t + w_bay + t/2,
    0.0,
    W/2 - t - w_bay - t/2
]

dividers = []
for i, x in enumerate(div_x_positions):
    div = create_board(f"Divider_{i+1}", (t, div_depth, side_h), (x, -0.005, z_center), bevel_radius=0.0015)
    dividers.append(div)

# 3. Mid-level shelf inserts in center compartments
shelf_w = w_bay - 0.004
shelf_d = D - 0.03
shelf_thick = 0.016
shelf_x_positions = [-w_bay/2 - t/2, w_bay/2 + t/2]

shelves = []
pins = []
for i, x in enumerate(shelf_x_positions):
    sh = create_board(f"Shelf_{i+1}", (shelf_w, shelf_d, shelf_thick), (x, -0.01, z_center), bevel_radius=0.0015)
    shelves.append(sh)
    
    # Metal shelf support pins underneath
    pin_offsets = [
        (-shelf_w/2 + 0.02, -shelf_d/2 + 0.04),
        (shelf_w/2 - 0.02, -shelf_d/2 + 0.04),
        (-shelf_w/2 + 0.02, shelf_d/2 - 0.04),
        (shelf_w/2 - 0.02, shelf_d/2 - 0.04)
    ]
    for px, py in pin_offsets:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.004, depth=0.014,
            location=(x + px, -0.01 + py, z_center - shelf_thick/2 - 0.007),
            rotation=(0, math.radians(90), 0)
        )
        p = bpy.context.active_object
        p.name = "Shelf_Pin"
        p.data.materials.append(mat_metal)
        pins.append(p)

# 4. Back Panel with Cable Pass-Through Holes
back_w = inner_w
back_h = side_h
back_t = 0.008
back_y = -D/2 + back_t/2 + 0.006

back_panel = create_board("Back_Panel", (back_w, back_t, back_h), (0, back_y, z_center), bevel_radius=0.0)

comp_centers_x = [
    -W/2 + t + w_bay/2,
    -w_bay/2 - t/2,
    w_bay/2 + t/2,
    W/2 - t - w_bay/2
]

cutters = []
for cx in comp_centers_x:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.03, depth=0.06,
        location=(cx, back_y, z_center),
        rotation=(math.radians(90), 0, 0)
    )
    cutters.append(bpy.context.active_object)

bpy.ops.object.select_all(action='DESELECT')
for c in cutters:
    c.select_set(True)
bpy.context.view_layer.objects.active = cutters[0]
bpy.ops.object.join()
cutter_main = cutters[0]

mod = back_panel.modifiers.new(name="CutHoles", type='BOOLEAN')
mod.operation = 'DIFFERENCE'
mod.solver = 'FLOAT'
mod.object = cutter_main
bpy.context.view_layer.objects.active = back_panel
back_panel.select_set(True)
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(cutter_main, do_unlink=True)

# Cable grommet rings
grommets = []
for cx in comp_centers_x:
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.031, minor_radius=0.004,
        location=(cx, back_y, z_center),
        rotation=(math.radians(90), 0, 0)
    )
    g = bpy.context.active_object
    g.name = "Cable_Grommet"
    g.data.materials.append(mat_dark)
    grommets.append(g)

# 5. Splayed Tapered Wooden Legs with Metal Feet Caps
def build_leg(name, top_pos, bot_pos, r_top=0.020, r_bot=0.011, cap_h=0.025):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    axis = bot_pos - top_pos
    length = axis.length
    dir_vec = axis.normalized()
    
    up = Vector((0, 0, 1))
    if abs(dir_vec.dot(up)) > 0.99:
        up = Vector((1, 0, 0))
    side1 = dir_vec.cross(up).normalized()
    side2 = dir_vec.cross(side1).normalized()
    
    t_cap = cap_h / length
    mid_cap_center = bot_pos - dir_vec * cap_h
    r_cap_top = r_bot + (r_top - r_bot) * t_cap
    
    segments = 24
    top_v, cap_t_v, cap_b_v = [], [], []
    
    for i in range(segments):
        a = 2 * math.pi * i / segments
        rad = side1 * math.cos(a) + side2 * math.sin(a)
        top_v.append(bm.verts.new(top_pos + rad * r_top))
        cap_t_v.append(bm.verts.new(mid_cap_center + rad * r_cap_top))
        cap_b_v.append(bm.verts.new(bot_pos + rad * r_bot))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([top_v[i], top_v[ni], cap_t_v[ni], cap_t_v[i]])
        bm.faces.new([cap_t_v[i], cap_t_v[ni], cap_b_v[ni], cap_b_v[i]])
        
    bm.faces.new(reversed(top_v))
    bm.faces.new(cap_b_v)
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat_wood)
    obj.data.materials.append(mat_metal)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        center_z = sum((mesh.vertices[v].co.z for v in poly.vertices)) / len(poly.vertices)
        if center_z < cap_h:
            poly.material_index = 1
        else:
            poly.material_index = 0
            
    return obj

leg_x_off = W/2 - 0.14
leg_y_off = D/2 - 0.08
splay_x = 0.03
splay_y = 0.025

leg_configs = [
    (Vector((-leg_x_off, leg_y_off, z_bottom)), Vector((-leg_x_off - splay_x, leg_y_off + splay_y, 0))),
    (Vector((leg_x_off, leg_y_off, z_bottom)), Vector((leg_x_off + splay_x, leg_y_off + splay_y, 0))),
    (Vector((-leg_x_off, -leg_y_off, z_bottom)), Vector((-leg_x_off - splay_x, -leg_y_off - splay_y, 0))),
    (Vector((leg_x_off, -leg_y_off, z_bottom)), Vector((leg_x_off + splay_x, -leg_y_off - splay_y, 0))),
]

legs = []
plates = []
for i, (top_p, bot_p) in enumerate(leg_configs):
    leg_obj = build_leg(f"Leg_{i+1}", top_p, bot_p)
    legs.append(leg_obj)
    
    plt = create_board(f"Leg_Plate_{i+1}", (0.065, 0.065, 0.004), (top_p.x, top_p.y, z_bottom - 0.002), bevel_radius=0.0005, material=mat_metal)
    plates.append(plt)

# Central support leg
center_top = Vector((0, 0, z_bottom))
center_bot = Vector((0, 0, 0))
c_leg = build_leg("Leg_Center", center_top, center_bot, r_top=0.016, r_bot=0.014, cap_h=0.02)
legs.append(c_leg)
c_plt = create_board("Leg_Plate_Center", (0.05, 0.05, 0.004), (0, 0, z_bottom - 0.002), bevel_radius=0.0005, material=mat_metal)
plates.append(c_plt)

# 6. Join into one unified TV Stand object
all_objects = [top_board, bot_board, side_l, side_r, back_panel] + dividers + shelves + pins + grommets + legs + plates

bpy.ops.object.select_all(action='DESELECT')
for o in all_objects:
    o.select_set(True)

bpy.context.view_layer.objects.active = top_board
bpy.ops.object.join()
tv_stand = bpy.context.active_object
tv_stand.name = "TV_Stand"

# 7. Setup Camera for Three-Quarter Perspective Framing
cam_data = bpy.data.cameras.new(name="Camera")
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (2.2, -2.8, 1.3)

target_co = Vector((0, 0, 0.28))
dir_vec = target_co - cam_obj.location
cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()
bpy.context.scene.camera = cam_obj