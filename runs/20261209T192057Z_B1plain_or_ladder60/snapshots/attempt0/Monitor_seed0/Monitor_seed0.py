import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# 1. Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# 2. Create Procedural Materials
mat_bezel = bpy.data.materials.new(name="Mat_Bezel")
mat_bezel.use_nodes = True
bsdf = mat_bezel.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.76, 0.73, 0.68, 1.0) # Light tan-and-silver
    bsdf.inputs['Metallic'].default_value = 0.82
    bsdf.inputs['Roughness'].default_value = 0.25

mat_screen = bpy.data.materials.new(name="Mat_Screen")
mat_screen.use_nodes = True
nodes = mat_screen.node_tree.nodes
links = mat_screen.node_tree.links
bsdf = nodes.get("Principled BSDF")

# Procedural Gray Cloud Display Surface Shader
tex_noise = nodes.new(type='ShaderNodeTexNoise')
tex_noise.inputs['Scale'].default_value = 14.0
tex_noise.inputs['Detail'].default_value = 4.0
tex_noise.inputs['Roughness'].default_value = 0.65

color_ramp = nodes.new(type='ShaderNodeValToRGB')
color_ramp.color_ramp.elements[0].position = 0.25
color_ramp.color_ramp.elements[0].color = (0.16, 0.17, 0.20, 1.0) # Dark gray cloud
color_ramp.color_ramp.elements[1].position = 0.75
color_ramp.color_ramp.elements[1].color = (0.36, 0.38, 0.42, 1.0) # Light gray cloud

links.new(tex_noise.outputs['Factor'], color_ramp.inputs[0])
if bsdf:
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.18
    if 'Specular' in bsdf.inputs:
        bsdf.inputs['Specular'].default_value = 0.5
    elif 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.5

mat_base = bpy.data.materials.new(name="Mat_DarkBase")
mat_base.use_nodes = True
bsdf = mat_base.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.07, 0.07, 0.08, 1.0) # Wide dark base
    bsdf.inputs['Metallic'].default_value = 0.35
    bsdf.inputs['Roughness'].default_value = 0.35

mat_rear = bpy.data.materials.new(name="Mat_RearHousing")
mat_rear.use_nodes = True
bsdf = mat_rear.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.12, 0.12, 0.13, 1.0) # Matte dark plastic
    bsdf.inputs['Metallic'].default_value = 0.1
    bsdf.inputs['Roughness'].default_value = 0.5

mat_silver = bpy.data.materials.new(name="Mat_Silver")
mat_silver.use_nodes = True
bsdf = mat_silver.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.85, 0.85, 0.88, 1.0) # Bright metallic silver
    bsdf.inputs['Metallic'].default_value = 0.95
    bsdf.inputs['Roughness'].default_value = 0.20

mat_rubber = bpy.data.materials.new(name="Mat_Rubber")
mat_rubber.use_nodes = True
bsdf = mat_rubber.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.85

materials_list = [mat_bezel, mat_screen, mat_base, mat_rear, mat_silver, mat_rubber]

M_BEZEL = 0
M_SCREEN = 1
M_BASE = 2
M_REAR = 3
M_SILVER = 4
M_RUBBER = 5

# 3. Geometry Construction Helpers
def create_box(bm, center, size, mat_idx):
    cx, cy, cz = center
    sx, sy, sz = size[0]/2.0, size[1]/2.0, size[2]/2.0
    
    v0 = bm.verts.new((cx - sx, cy - sy, cz - sz))
    v1 = bm.verts.new((cx + sx, cy - sy, cz - sz))
    v2 = bm.verts.new((cx + sx, cy + sy, cz - sz))
    v3 = bm.verts.new((cx - sx, cy + sy, cz - sz))
    
    v4 = bm.verts.new((cx - sx, cy - sy, cz + sz))
    v5 = bm.verts.new((cx + sx, cy - sy, cz + sz))
    v6 = bm.verts.new((cx + sx, cy + sy, cz + sz))
    v7 = bm.verts.new((cx - sx, cy + sy, cz + sz))
    
    faces = [
        bm.faces.new((v0, v3, v2, v1)), # -Z
        bm.faces.new((v4, v5, v6, v7)), # +Z
        bm.faces.new((v0, v1, v5, v4)), # -Y
        bm.faces.new((v1, v2, v6, v5)), # +X
        bm.faces.new((v2, v3, v7, v6)), # +Y
        bm.faces.new((v3, v0, v4, v7)), # -X
    ]
    for f in faces:
        f.material_index = mat_idx
    return faces

def create_cylinder(bm, center, radius, height, segments=16, axis='Z', mat_idx=0, smooth=True):
    cx, cy, cz = center
    hh = height / 2.0
    
    bot_verts = []
    top_verts = []
    
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a) * radius, math.sin(a) * radius
        
        if axis == 'Z':
            p_bot = (cx + ca, cy + sa, cz - hh)
            p_top = (cx + ca, cy + sa, cz + hh)
        elif axis == 'Y':
            p_bot = (cx + ca, cy - hh, cz + sa)
            p_top = (cx + ca, cy + hh, cz + sa)
        else: # X
            p_bot = (cx - hh, cy + ca, cz + sa)
            p_top = (cx + hh, cy + ca, cz + sa)
            
        bot_verts.append(bm.verts.new(p_bot))
        top_verts.append(bm.verts.new(p_top))
        
    faces = []
    for i in range(segments):
        i_nxt = (i + 1) % segments
        f = bm.faces.new((bot_verts[i], bot_verts[i_nxt], top_verts[i_nxt], top_verts[i]))
        f.material_index = mat_idx
        f.smooth = smooth
        faces.append(f)
        
    f_b = bm.faces.new(reversed(bot_verts))
    f_t = bm.faces.new(top_verts)
    f_b.material_index = mat_idx
    f_t.material_index = False
    faces.extend([f_b, f_t])
    return faces

# 4. Build Complete Computer Monitor Assembly in BMesh
mesh_data = bpy.data.meshes.new("Computer_Monitor_Mesh")
obj_monitor = bpy.data.objects.new("Computer_Monitor", mesh_data)
bpy.context.collection.objects.link(obj_monitor)

for mat in materials_list:
    obj_monitor.data.materials.append(mat)

bm = bmesh.new()

# Dimensions & Coordinates Setup
# Monitor Head Dimensions
w, h, d = 0.60, 0.35, 0.016
z_center = 0.35
front_y = 0.0

# -------------------------------------------------------------
# A. MONITOR SCREEN & FRONT BEZEL
# -------------------------------------------------------------
# Outer Frame Vertices
v_f_bl = bm.verts.new((-w/2, front_y, z_center - h/2))
v_f_br = bm.verts.new(( w/2, front_y, z_center - h/2))
v_f_tr = bm.verts.new(( w/2, front_y, z_center + h/2))
v_f_tl = bm.verts.new((-w/2, front_y, z_center + h/2))

v_b_bl = bm.verts.new((-w/2, front_y - d, z_center - h/2))
v_b_br = bm.verts.new(( w/2, front_y - d, z_center - h/2))
v_b_tr = bm.verts.new(( w/2, front_y - d, z_center + h/2))
v_b_tl = bm.verts.new((-w/2, front_y - d, z_center + h/2))

# Outer Side Faces (Tan/Silver Bezel Outer Rim)
f_bot = bm.faces.new((v_b_bl, v_b_br, v_f_br, v_f_bl))
f_r   = bm.faces.new((v_b_br, v_b_tr, v_f_tr, v_f_br))
f_top = bm.faces.new((v_b_tr, v_b_tl, v_f_tl, v_f_tr))
f_l   = bm.faces.new((v_b_tl, v_b_bl, v_f_bl, v_f_tl))
for f in (f_bot, f_r, f_top, f_l):
    f.material_index = M_BEZEL

# Front Bezel Inset Margins (thin top/sides, slightly thicker chin)
bw_side = 0.007
bw_top  = 0.007
bw_bot  = 0.016

sv_bl = bm.verts.new((-w/2 + bw_side, front_y, z_center - h/2 + bw_bot))
sv_br = bm.verts.new(( w/2 - bw_side, front_y, z_center - h/2 + bw_bot))
sv_tr = bm.verts.new(( w/2 - bw_side, front_y, z_center + h/2 - bw_top))
sv_tl = bm.verts.new((-w/2 + bw_side, front_y, z_center + h/2 - bw_top))

# Front Bezel Faces
f_b_bot = bm.faces.new((v_f_bl, v_f_br, sv_br, sv_bl))
f_b_r   = bm.faces.new((v_f_br, v_f_tr, sv_tr, sv_br))
f_b_top = bm.faces.new((v_f_tr, v_f_tl, sv_tl, sv_tr))
f_b_l   = bm.faces.new((v_f_tl, v_f_bl, sv_bl, sv_tl))
for f in (f_b_bot, f_b_r, f_b_top, f_b_l):
    f.material_index = M_BEZEL

# Recessed Screen Surface
disp_y = front_y - 0.0025
dv_bl = bm.verts.new((-w/2 + bw_side, disp_y, z_center - h/2 + bw_bot))
dv_br = bm.verts.new(( w/2 - bw_side, disp_y, z_center - h/2 + bw_bot))
dv_tr = bm.verts.new(( w/2 - bw_side, disp_y, z_center + h/2 - bw_top))
dv_tl = bm.verts.new((-w/2 + bw_side, disp_y, z_center + h/2 - bw_top))

# Inner Bezel Chamfer Steps
f_i_b = bm.faces.new((sv_bl, sv_br, dv_br, dv_bl))
f_i_r = bm.faces.new((sv_br, sv_tr, dv_tr, dv_br))
f_i_t = bm.faces.new((sv_tr, sv_tl, dv_tl, dv_tr))
f_i_l = bm.faces.new((sv_tl, sv_bl, dv_bl, dv_tl))
for f in (f_i_b, f_i_r, f_i_t, f_i_l):
    f.material_index = M_BEZEL

# Display Panel Face (Gray Cloud-Textured)
f_display = bm.faces.new((dv_bl, dv_br, dv_tr, dv_tl))
f_display.material_index = M_SCREEN

# Perimeter Metallic Silver Trim Accent Loop
create_box(bm, (0, front_y - 0.001, z_center), (w + 0.002, 0.0015, h + 0.002), M_SILVER)

# -------------------------------------------------------------
# B. REAR HOUSING ENCLOSURE & BACK DETAILS
# -------------------------------------------------------------
# Flat Outer Back Panel
f_rear_flat = bm.faces.new((v_b_bl, v_b_tl, v_b_tr, v_b_br))
f_rear_flat.material_index = M_REAR

# Central Rear Bulge Enclosure
rw, rh, rd = 0.34, 0.22, 0.026
r_zcenter = z_center - 0.010
rb_y = front_y - d - rd

rv_bl = bm.verts.new((-rw/2, rb_y, r_zcenter - rh/2))
rv_br = bm.verts.new(( rw/2, rb_y, r_zcenter - rh/2))
rv_tr = bm.verts.new(( rw/2, rb_y, r_zcenter + rh/2))
rv_tl = bm.verts.new((-rw/2, rb_y, r_zcenter + rh/2))

# Transition base on flat back panel
rb_base_margin = 0.02
rb_bl = bm.verts.new((-rw/2 - rb_base_margin, front_y - d, r_zcenter - rh/2 - rb_base_margin))
rb_br = bm.verts.new(( rw/2 + rb_base_margin, front_y - d, r_zcenter - rh/2 - rb_base_margin))
rb_tr = bm.verts.new(( rw/2 + rb_base_margin, front_y - d, r_zcenter + rh/2 + rb_base_margin))
rb_tl = bm.verts.new((-rw/2 + rb_base_margin, front_y - d, r_zcenter + rh/2 + rb_base_margin))

f_rb_back = bm.faces.new((rv_bl, rv_tl, rv_tr, rv_br))
f_rb_back.material_index = M_REAR

f_rb_b = bm.faces.new((rb_bl, rb_br, rv_br, rv_bl))
f_rb_r = bm.faces.new((rb_br, rb_tr, rv_tr, rv_br))
f_rb_t = bm.faces.new((rb_tr, rb_tl, rv_tl, rv_tr))
f_rb_l = bm.faces.new((rb_tl, rb_bl, rv_bl, rv_tl))
for f in (f_rb_b, f_rb_r, f_rb_t, f_rb_l):
    f.material_index = M_REAR

# Rear Ventilation Grille Slats
num_vents = 14
vent_w = 0.014
vent_gap = 0.006
start_x = -((num_vents * vent_w) + (num_vents - 1) * vent_gap) / 2.0 + vent_w / 2.0
vent_y = rb_y + 0.010
vent_z = r_zcenter + rh/2 + 0.008

for i in range(num_vents):
    vx = start_x + i * (vent_w + vent_gap)
    create_box(bm, (vx, vent_y, vent_z), (vent_w, 0.012, 0.003), M_RUBBER)

# Recessed I/O Port Bay
create_box(bm, (-0.06, rb_y + 0.01, r_zcenter - rh/2 + 0.025), (0.11, 0.016, 0.028), M_RUBBER)
# Port Detail Connectors
create_box(bm, (-0.09, rb_y + 0.006, r_zcenter - rh/2 + 0.025), (0.015, 0.010, 0.008), M_SILVER) # HDMI
create_box(bm, (-0.06, rb_y + 0.006, r_zcenter - rh/2 + 0.025), (0.016, 0.010, 0.009), M_SILVER) # DisplayPort
create_cylinder(bm, (-0.02, rb_y + 0.006, r_zcenter - rh/2 + 0.025), 0.007, 0.008, 12, 'Y', M_RUBBER) # AC Power Socket

# Power / OSD Joystick Control Button
create_cylinder(bm, (rw/2 - 0.03, rb_y - 0.004, r_zcenter - rh/2 + 0.03), 0.007, 0.008, 12, 'Y', M_RUBBER)

# VESA Mount Plate & Screws
vesa_y = rb_y - 0.003
create_box(bm, (0, vesa_y, r_zcenter), (0.108, 0.005, 0.108), M_REAR)
for sx in (-0.038, 0.038):
    for sz in (-0.038, 0.038):
        create_cylinder(bm, (sx, vesa_y - 0.003, r_zcenter + sz), 0.0035, 0.004, 10, 'Y', M_SILVER)

# -------------------------------------------------------------
# C. TILT JOINT & SLIM PEDESTAL ARM
# -------------------------------------------------------------
joint_y = vesa_y - 0.015
# Swivel Hinge Joint Cylinder
create_cylinder(bm, (0, joint_y, r_zcenter), 0.014, 0.046, 16, 'X', M_SILVER)
# Hinge Bracket Casing
create_box(bm, (0, joint_y - 0.004, r_zcenter), (0.052, 0.022, 0.032), M_REAR)

# Pedestal Arm Column Geometry
# Lower Base Connection at Z = 0.016, Y = -0.020
# Upper Hinge Connection at Z = r_zcenter (0.34), Y = joint_y (-0.061)
arm_z_bot = 0.016
arm_z_top = r_zcenter - 0.012
arm_y_bot = -0.020
arm_y_top = joint_y - 0.002
arm_w = 0.036
arm_d = 0.044

# Cable Hole Division Z-bounds
hole_z_min = 0.10
hole_z_max = 0.165

# 1. Lower Arm Section (Solid)
z_mid_low = (arm_z_bot + hole_z_min) / 2.0
y_mid_low = arm_y_bot + (arm_y_top - arm_y_bot) * ((z_mid_low - arm_z_bot) / (arm_z_top - arm_z_bot))
h_low = hole_z_min - arm_z_bot
create_box(bm, (0, y_mid_low, z_mid_low), (arm_w, arm_d, h_low), M_BEZEL)

# 2. Upper Arm Section (Solid)
z_mid_up = (hole_z_max + arm_z_top) / 2.0
y_mid_up = arm_y_bot + (arm_y_top - arm_y_bot) * ((z_mid_up - arm_z_bot) / (arm_z_top - arm_z_bot))
h_up = arm_z_top - hole_z_max
create_box(bm, (0, y_mid_up, z_mid_up), (arm_w, arm_d, h_up), M_BEZEL)

# 3. Middle Cable Pass-Through Hole Section (Split Left & Right Pillars)
hole_h = hole_z_max - hole_z_min
z_mid_hole = (hole_z_min + hole_z_max) / 2.0
y_mid_hole = arm_y_bot + (arm_y_top - arm_y_bot) * ((z_mid_hole - arm_z_bot) / (arm_z_top - arm_z_bot))

pillar_w = 0.008
pillar_offset_x = (arm_w - pillar_w) / 2.0

create_box(bm, (-pillar_offset_x, y_mid_hole, z_mid_hole), (pillar_w, arm_d, hole_h), M_BEZEL)
create_box(bm, ( pillar_offset_x, y_mid_hole, z_mid_hole), (pillar_w, arm_d, hole_h), M_BEZEL)

# Inner Cable Hole Lining Accents
hole_inner_w = arm_w - 2.0 * pillar_w
create_box(bm, (0, y_mid_hole, hole_z_min + 0.003), (hole_inner_w + 0.001, arm_d - 0.004, 0.005), M_RUBBER)
create_box(bm, (0, y_mid_hole, hole_z_max - 0.003), (hole_inner_w + 0.001, arm_d - 0.004, 0.005), M_RUBBER)

# Pedestal Arm Metallic Side Trim Strips
for sx in (-arm_w/2 - 0.001, arm_w/2 + 0.001):
    z_full_mid = (arm_z_bot + arm_z_top) / 2.0
    y_full_mid = (arm_y_bot + arm_y_top) / 2.0
    create_box(bm, (sx, y_full_mid, z_full_mid), (0.002, arm_d - 0.006, arm_z_top - arm_z_bot), M_SILVER)

# -------------------------------------------------------------
# D. WIDE RECTANGULAR DARK BASE STAND
# -------------------------------------------------------------
base_w = 0.28
base_d = 0.20
base_y = -0.020

# Bottom Rubber Feet Pads
foot_r = 0.012
foot_h = 0.002
foot_z = foot_h / 2.0
for fx in (-base_w/2 + 0.025, base_w/2 - 0.025):
    for fy in (base_y - base_d/2 + 0.025, base_y + base_d/2 - 0.025):
        create_cylinder(bm, (fx, fy, foot_z), foot_r, foot_h, 16, 'Z', M_RUBBER)

# Main Wide Dark Base Slab
slab_h1 = 0.008
slab_z1 = foot_h + slab_h1 / 2.0
create_box(bm, (0, base_y, slab_z1), (base_w, base_d, slab_h1), M_BASE)

# Top Chamfered Step of Base Stand
slab_h2 = 0.004
slab_z2 = foot_h + slab_h1 + slab_h2 / 2.0
create_box(bm, (0, base_y, slab_z2), (base_w - 0.008, base_d - 0.008, slab_h2), M_BASE)

# Top Brushed Metallic Accent Pad Inset
pad_h = 0.0015
pad_z = foot_h + slab_h1 + slab_h2 + pad_h / 2.0
create_box(bm, (0, base_y, pad_z), (base_w - 0.035, base_d - 0.035, pad_h), M_SILVER)
create_box(bm, (0, base_y, pad_z + 0.0005), (base_w - 0.040, base_d - 0.040, pad_h), M_BASE)

# Pedestal Attachment Collar
collar_h = 0.008
collar_z = pad_z + collar_h / 2.0
create_box(bm, (0, arm_y_bot, collar_z), (arm_w + 0.016, arm_d + 0.016, collar_h), M_SILVER)
create_box(bm, (0, arm_y_bot, collar_z + 0.001), (arm_w + 0.010, arm_d + 0.010, collar_h), M_BEZEL)

# 5. Finalize BMesh and Mesh Object
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh_data)
bm.free()

# Set object transform and context state
obj_monitor.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj_monitor
obj_monitor.select_set(True)
