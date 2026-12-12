import math
import bpy

# Reset scene to clean state
bpy.ops.wm.read_factory_settings(use_empty=True)

# --- Helper Functions ---

def create_box(name, size, location, rotation=(0, 0, 0), bevel_radius=0.003, use_smooth=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    
    obj.location = location
    obj.rotation_euler = rotation
    
    for poly in obj.data.polygons:
        poly.use_smooth = use_smooth

    if bevel_radius > 0:
        bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel.width = bevel_radius
        bevel.segments = 3
        bevel.limit_method = 'ANGLE'
        bevel.angle_limit = math.radians(40)
        
    return obj

def create_leg(name, top_pos, tilt_x_deg, tilt_y_deg, length=0.14, r_top=0.022, r_bot=0.013):
    # Cone centered at -length/2 so top face is initially at Z = 0 in local space
    bpy.ops.mesh.primitive_cone_add(
        radius1=r_bot, 
        radius2=r_top, 
        depth=length, 
        location=(0, 0, -length / 2.0),
        vertices=32
    )
    leg = bpy.context.active_object
    leg.name = name
    bpy.ops.object.transform_apply(location=True)
    
    for p in leg.data.polygons:
        p.use_smooth = True
        
    # Foot pad at bottom of leg
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r_bot * 1.08,
        depth=0.008,
        location=(0, 0, -length - 0.004),
        vertices=32
    )
    foot = bpy.context.active_object
    foot.name = name + "_Foot"
    bpy.ops.object.transform_apply(location=True)
    
    for p in foot.data.polygons:
        p.use_smooth = True
        
    # Join foot into leg
    bpy.ops.object.select_all(action='DESELECT')
    leg.select_set(True)
    foot.select_set(True)
    bpy.context.view_layer.objects.active = leg
    bpy.ops.object.join()
    
    # Rotate around top origin and position at target underside point
    leg.rotation_euler = (math.radians(tilt_x_deg), math.radians(tilt_y_deg), 0)
    leg.location = top_pos
    return leg

# --- Dimensions ---
W = 2.2         # Total width
D = 0.42        # Total depth
H = 0.34        # Main box height
L_H = 0.14      # Leg height
T_outer = 0.024 # Frame panel thickness
T_inner = 0.018 # Divider thickness
Back_T = 0.008  # Back panel thickness
Back_inset = 0.015

Z_bottom = L_H
Z_top = L_H + H
Z_center = L_H + H / 2.0

created_objects = []

# 1. Main Outer Box Panels
top_panel = create_box("TopPanel", (W, D, T_outer), (0, 0, Z_top - T_outer/2.0))
bottom_panel = create_box("BottomPanel", (W, D, T_outer), (0, 0, Z_bottom + T_outer/2.0))
left_panel = create_box("LeftPanel", (T_outer, D, H - 2*T_outer), (-W/2.0 + T_outer/2.0, 0, Z_center))
right_panel = create_box("RightPanel", (T_outer, D, H - 2*T_outer), (W/2.0 - T_outer/2.0, 0, Z_center))

created_objects.extend([top_panel, bottom_panel, left_panel, right_panel])

# 2. Vertical Partitions (4 Open Compartments)
interior_width = W - 2 * T_outer
div_count = 3
div_spacing = (interior_width - div_count * T_inner) / 4.0
div_depth = D - Back_inset - Back_T - 0.005

curr_x = -interior_width / 2.0
for i in range(4):
    curr_x += div_spacing
    if i < 3:
        div_x = curr_x + T_inner / 2.0
        partition = create_box(
            f"Partition_{i+1}", 
            (T_inner, div_depth, H - 2*T_outer), 
            (div_x, (Back_inset + Back_T)/2.0, Z_center), 
            bevel_radius=0.002
        )
        created_objects.append(partition)
        curr_x += T_inner

# 3. Back Panel (Clean flat rectangular prism)
back_y = -D/2.0 + Back_inset + Back_T/2.0
back_panel = create_box(
    "BackPanel", 
    (interior_width, Back_T, H - 2*T_outer), 
    (0, back_y, Z_center), 
    bevel_radius=0.001
)
created_objects.append(back_panel)

# 4. Base & Angled Tapered Legs
leg_x_off = W/2.0 - 0.14
leg_y_off = D/2.0 - 0.09
# Position leg top slightly below bottom panel lower face so tilted top rim stays flush without poking through
top_leg_z = Z_bottom - 0.002

leg_configs = [
    ("Leg_FL", (-leg_x_off,  leg_y_off, top_leg_z),  6.0, -6.0),
    ("Leg_FR", ( leg_x_off,  leg_y_off, top_leg_z),  6.0,  6.0),
    ("Leg_BL", (-leg_x_off, -leg_y_off, top_leg_z), -6.0, -6.0),
    ("Leg_BR", ( leg_x_off, -leg_y_off, top_leg_z), -6.0,  6.0),
]

for name, pos, rx, ry in leg_configs:
    leg_obj = create_leg(name, pos, rx, ry, length=L_H)
    created_objects.append(leg_obj)

# Central structural support leg
center_leg = create_leg("Leg_Center", (0, 0, top_leg_z), 0.0, 0.0, length=L_H, r_top=0.018, r_bot=0.016)
created_objects.append(center_leg)

# --- Final Assembly & Cleanup ---

# Apply all modifiers on all objects
for obj in created_objects:
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

# Select all objects and join into a single final mesh object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

tv_stand = bpy.context.active_object
tv_stand.name = "TV_Stand"

# Align origin to exact bottom center (Z = 0)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
min_z = min((tv_stand.matrix_world @ v.co).z for v in tv_stand.data.vertices)
tv_stand.location.z -= min_z
bpy.ops.object.transform_apply(location=True)
