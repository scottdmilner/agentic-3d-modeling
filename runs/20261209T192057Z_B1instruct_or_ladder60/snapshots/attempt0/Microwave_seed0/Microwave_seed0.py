import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector, Euler

# ------------------------------------------------------------------------------
# Scene Cleanup
# ------------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ------------------------------------------------------------------------------
# Material Setup
# ------------------------------------------------------------------------------
def create_material(name, color, roughness=0.3, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

mat_dark_brown = create_material("DarkBrownBody", (0.12, 0.07, 0.05, 1.0), roughness=0.35)
mat_navy_blue  = create_material("NavyBlueTop",   (0.02, 0.05, 0.12, 1.0), roughness=0.15)
mat_bezel      = create_material("DarkBezel",     (0.04, 0.04, 0.04, 1.0), roughness=0.4)
mat_glass      = create_material("DoorGlass",     (0.01, 0.02, 0.03, 1.0), roughness=0.05, metallic=0.2)
mat_display    = create_material("DisplayScreen", (0.01, 0.08, 0.06, 1.0), roughness=0.1)
mat_chrome     = create_material("ChromeLatch",   (0.75, 0.75, 0.78, 1.0), roughness=0.15, metallic=0.95)
mat_rubber     = create_material("RubberFeet",    (0.02, 0.02, 0.02, 1.0), roughness=0.8)
mat_accent     = create_material("ButtonAccent",  (0.2, 0.2, 0.22, 1.0),   roughness=0.3)

# ------------------------------------------------------------------------------
# Geometry Helpers (Pure Quads)
# ------------------------------------------------------------------------------
def add_bevel(obj, width=0.008, segments=3):
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = width
    bev.segments = segments
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

def set_smooth(obj):
    if hasattr(obj.data, "use_auto_smooth"):
        obj.data.use_auto_smooth = True
    for polygon in obj.data.polygons:
        polygon.use_smooth = True

def create_quad_box(mesh_name, x_min, x_max, y_min, y_max, z_min, z_max, material=None):
    mesh = bpy.data.meshes.new(mesh_name)
    bm = bmesh.new()
    
    v0 = bm.verts.new((x_min, y_min, z_min))
    v1 = bm.verts.new((x_max, y_min, z_min))
    v2 = bm.verts.new((x_max, y_max, z_min))
    v3 = bm.verts.new((x_min, y_max, z_min))
    v4 = bm.verts.new((x_min, y_min, z_max))
    v5 = bm.verts.new((x_max, y_min, z_max))
    v6 = bm.verts.new((x_max, y_max, z_max))
    v7 = bm.verts.new((x_min, y_max, z_max))
    
    bm.faces.new((v0, v3, v2, v1)) # Bottom (-Z)
    bm.faces.new((v4, v5, v6, v7)) # Top (+Z)
    bm.faces.new((v0, v1, v5, v4)) # Front (-Y)
    bm.faces.new((v2, v3, v7, v6)) # Back (+Y)
    bm.faces.new((v0, v4, v7, v3)) # Left (-X)
    bm.faces.new((v1, v2, v6, v5)) # Right (+X)
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(mesh_name, mesh)
    bpy.context.collection.objects.link(obj)
    
    if material:
        obj.data.materials.append(material)
    
    set_smooth(obj)
    return obj

def create_quad_cylinder(name, radius, height, material=None):
    """Creates a cylinder with 100% quad topology (no n-gons or triangles)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    xs = np.linspace(-1, 1, 4)
    zs = np.linspace(-1, 1, 4)
    
    bottom_verts = {}
    top_verts = {}
    
    for ix, x in enumerate(xs):
        for iz, z in enumerate(zs):
            u = x * math.sqrt(max(0, 1 - (z**2)/2)) * radius
            v = z * math.sqrt(max(0, 1 - (x**2)/2)) * radius
            bottom_verts[(ix, iz)] = bm.verts.new((u, -height/2, v))
            top_verts[(ix, iz)] = bm.verts.new((u, height/2, v))
            
    for ix in range(3):
        for iz in range(3):
            bm.faces.new((
                bottom_verts[(ix, iz)],
                bottom_verts[(ix+1, iz)],
                bottom_verts[(ix+1, iz+1)],
                bottom_verts[(ix, iz+1)]
            ))
            bm.faces.new((
                top_verts[(ix, iz)],
                top_verts[(ix, iz+1)],
                top_verts[(ix+1, iz+1)],
                top_verts[(ix+1, iz)]
            ))
            
    perim = [
        (0,0), (1,0), (2,0), (3,0),
        (3,1), (3,2), (3,3),
        (2,3), (1,3), (0,3),
        (0,2), (0,1)
    ]
    
    for i in range(len(perim)):
        p1 = perim[i]
        p2 = perim[(i+1)%len(perim)]
        bm.faces.new((
            bottom_verts[p1],
            bottom_verts[p2],
            top_verts[p2],
            top_verts[p1]
        ))
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    set_smooth(obj)
    return obj

# Root Object
root_obj = bpy.data.objects.new("Microwave_Oven", None)
bpy.context.collection.objects.link(root_obj)

# ------------------------------------------------------------------------------
# 1. Main Outer Casing (Dark Brown, Low-Profile)
# Dimensions: W=0.54, D=0.38, H=0.28
# ------------------------------------------------------------------------------
body_obj = create_quad_box(
    "Main_Body_Shell",
    x_min=-0.27, x_max=0.27,
    y_min=-0.18, y_max=0.19,
    z_min=-0.14, z_max=0.14,
    material=mat_dark_brown
)
add_bevel(body_obj, width=0.022, segments=4)
body_obj.parent = root_obj

# ------------------------------------------------------------------------------
# 2. Smooth Dark Navy Blue Top Surface
# ------------------------------------------------------------------------------
top_panel = create_quad_box(
    "Navy_Blue_Top_Surface",
    x_min=-0.262, x_max=0.262,
    y_min=-0.175, y_max=0.185,
    z_min=0.138,  z_max=0.145,
    material=mat_navy_blue
)
add_bevel(top_panel, width=0.006, segments=3)
top_panel.parent = root_obj

# ------------------------------------------------------------------------------
# 3. Front Lower Vent Slots (Procedural Ventilation Louvre Array)
# ------------------------------------------------------------------------------
vent_frame = create_quad_box(
    "Vent_Panel_Base",
    x_min=-0.255, x_max=0.255,
    y_min=-0.185, y_max=-0.180,
    z_min=-0.135, z_max=-0.095,
    material=mat_bezel
)
vent_frame.parent = root_obj

# Generate 14 ventilation slots along front lower edge
num_slots = 14
slot_w = 0.022
slot_h = 0.006
slot_d = 0.008
x_start = -0.215
x_step = 0.033

for i in range(num_slots):
    x_c = x_start + i * x_step
    slot = create_quad_box(
        f"Vent_Slot_{i}",
        x_min=x_c - slot_w/2, x_max=x_c + slot_w/2,
        y_min=-0.188,         y_max=-0.188 + slot_d,
        z_min=-0.118 - slot_h/2, z_max=-0.118 + slot_h/2,
        material=mat_bezel
    )
    add_bevel(slot, width=0.001, segments=2)
    slot.parent = root_obj

# ------------------------------------------------------------------------------
# 4. Microwave Door Assembly
# ------------------------------------------------------------------------------
# Door Outer Frame
door_obj = create_quad_box(
    "Door_Frame",
    x_min=-0.255, x_max=0.075,
    y_min=-0.192, y_max=-0.180,
    z_min=-0.088, z_max=0.130,
    material=mat_dark_brown
)
add_bevel(door_obj, width=0.008, segments=3)
door_obj.parent = root_obj

# Dark Glass Window Pane
window_obj = create_quad_box(
    "Door_Glass_Window",
    x_min=-0.235, x_max=0.045,
    y_min=-0.194, y_max=-0.182,
    z_min=-0.055, z_max=0.105,
    material=mat_glass
)
add_bevel(window_obj, width=0.003, segments=2)
window_obj.parent = root_obj

# Door Recessed Handle Bar
handle_obj = create_quad_box(
    "Door_Handle_Grip",
    x_min=-0.210, x_max=0.020,
    y_min=-0.198, y_max=-0.190,
    z_min=-0.076, z_max=-0.064,
    material=mat_accent
)
add_bevel(handle_obj, width=0.002, segments=2)
handle_obj.parent = root_obj

# ------------------------------------------------------------------------------
# 5. Door Latch Detail (Right Side Latch Mechanism)
# Prompt: "and a small door latch detail on the right side"
# ------------------------------------------------------------------------------
# Latch Base Plate on right edge of door
latch_base = create_quad_box(
    "Door_Latch_Base",
    x_min=0.074, x_max=0.078,
    y_min=-0.186, y_max=-0.180,
    z_min=-0.040, z_max=0.080,
    material=mat_bezel
)
latch_base.parent = root_obj

# Upper Latch Hook Tongue
latch_hook_top = create_quad_box(
    "Door_Latch_Hook_Upper",
    x_min=0.076, x_max=0.089,
    y_min=-0.184, y_max=-0.180,
    z_min=0.052,  z_max=0.068,
    material=mat_chrome
)
add_bevel(latch_hook_top, width=0.001, segments=2)
latch_hook_top.parent = root_obj

# Lower Latch Hook Tongue
latch_hook_bot = create_quad_box(
    "Door_Latch_Hook_Lower",
    x_min=0.076, x_max=0.089,
    y_min=-0.184, y_max=-0.180,
    z_min=-0.028, z_max=-0.012,
    material=mat_chrome
)
add_bevel(latch_hook_bot, width=0.001, segments=2)
latch_hook_bot.parent = root_obj

# Latch Receiver Sockets on Main Frame (at X ~ 0.088)
latch_socket_top = create_quad_box(
    "Latch_Receiver_Socket_Upper",
    x_min=0.087, x_max=0.092,
    y_min=-0.185, y_max=-0.181,
    z_min=0.048,  z_max=0.072,
    material=mat_chrome
)
add_bevel(latch_socket_top, width=0.001, segments=2)
latch_socket_top.parent = root_obj

latch_socket_bot = create_quad_box(
    "Latch_Receiver_Socket_Lower",
    x_min=0.087, x_max=0.092,
    y_min=-0.185, y_max=-0.181,
    z_min=-0.032, z_max=-0.008,
    material=mat_chrome
)
add_bevel(latch_socket_bot, width=0.001, segments=2)
latch_socket_bot.parent = root_obj

# ------------------------------------------------------------------------------
# 6. Control Panel (Right Side Face)
# ------------------------------------------------------------------------------
panel_base = create_quad_box(
    "Control_Panel_Base",
    x_min=0.088, x_max=0.255,
    y_min=-0.188, y_max=-0.180,
    z_min=-0.088, z_max=0.130,
    material=mat_dark_brown
)
add_bevel(panel_base, width=0.005, segments=2)
panel_base.parent = root_obj

# Digital Display Screen
display_screen = create_quad_box(
    "Digital_Display_Screen",
    x_min=0.115, x_max=0.228,
    y_min=-0.190, y_max=-0.182,
    z_min=0.065,  z_max=0.112,
    material=mat_display
)
add_bevel(display_screen, width=0.002, segments=2)
display_screen.parent = root_obj

# Rotary Control Dial Knob
dial_knob = create_pure_quad_cylinder(
    "Control_Dial_Knob",
    radius=0.022, height=0.012,
    material=mat_accent
)
dial_knob.rotation_euler = (math.radians(90), 0, 0)
dial_knob.location = (0.171, -0.192, 0.012)
add_bevel(dial_knob, width=0.001, segments=2)
dial_knob.parent = root_obj

# Dial Chrome Trim Ring
dial_ring = create_pure_quad_cylinder(
    "Control_Dial_Chrome_Ring",
    radius=0.024, height=0.003,
    material=mat_chrome
)
dial_ring.rotation_euler = (math.radians(90), 0, 0)
dial_ring.location = (0.171, -0.1885, 0.012)
dial_ring.parent = root_obj

# Grid of Push Buttons (2 columns x 3 rows)
btn_x_centers = [0.138, 0.204]
btn_z_centers = [-0.012, -0.032, -0.052]

for r_idx, z_c in enumerate(btn_z_centers):
    for c_idx, x_c in enumerate(btn_x_centers):
        btn = create_quad_box(
            f"Button_R{r_idx}_C{c_idx}",
            x_min=x_c - 0.022, x_max=x_c + 0.022,
            y_min=-0.190,       y_max=-0.184,
            z_min=z_c - 0.007, z_max=z_c + 0.007,
            material=mat_accent
        )
        add_bevel(btn, width=0.001, segments=2)
        btn.parent = root_obj

# Large Door Release / Quick Start Bar at bottom right
push_bar = create_quad_box(
    "Door_Release_Push_Bar",
    x_min=0.115, x_max=0.228,
    y_min=-0.191, y_max=-0.183,
    z_min=-0.082, z_max=-0.068,
    material=mat_bezel
)
add_bevel(push_bar, width=0.0015, segments=2)
push_bar.parent = root_obj

# ------------------------------------------------------------------------------
# 7. Rubber Feet
# ------------------------------------------------------------------------------
feet_coords = [
    (-0.21, -0.13),
    ( 0.21, -0.13),
    (-0.21,  0.14),
    ( 0.21,  0.14),
]

for idx, (fx, fy) in enumerate(feet_coords):
    foot = create_pure_quad_cylinder(
        f"Rubber_Foot_{idx}",
        radius=0.018, height=0.015,
        material=mat_rubber
    )
    foot.location = (fx, fy, -0.1475)
    foot.parent = root_obj

# ------------------------------------------------------------------------------
# Camera Setup (Three-Quarter Top-Down Perspective View)
# ------------------------------------------------------------------------------
cam_data = bpy.data.cameras.new("ThreeQuarter_Camera")
cam_obj = bpy.data.objects.new("ThreeQuarter_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)

# Position for 3/4 top-down perspective view
cam_obj.location = (0.78, -0.88, 0.58)

# Point camera toward center of microwave
target_pos = Vector((0.0, -0.05, 0.0))
cam_dir = target_pos - cam_obj.location
rot_quat = cam_dir.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

bpy.context.scene.camera = cam_obj

# ------------------------------------------------------------------------------
# Lighting Setup (Key, Fill, Rim)
# ------------------------------------------------------------------------------
key_light_data = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light_data.energy = 160
key_light_data.size = 1.2
key_light = bpy.data.objects.new("Key_Light", key_light_data)
key_light.location = (0.9, -1.0, 1.1)
key_light.rotation_euler = (math.radians(45), math.radians(20), math.radians(35))
bpy.context.collection.objects.link(key_light)

fill_light_data = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light_data.energy = 60
fill_light_data.size = 1.5
fill_light = bpy.data.objects.new("Fill_Light", fill_light_data)
fill_light.location = (-1.0, -0.7, 0.8)
fill_light.rotation_euler = (math.radians(50), math.radians(-30), math.radians(-40))
bpy.context.collection.objects.link(fill_light)
