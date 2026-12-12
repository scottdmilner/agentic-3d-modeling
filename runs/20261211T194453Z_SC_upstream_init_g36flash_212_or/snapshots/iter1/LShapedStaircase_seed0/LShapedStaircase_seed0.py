import bpy
import bmesh
import math
from mathutils import Vector, Quaternion

# Clear existing objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Clear materials
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ---------------------------------------------------------
# Materials Setup
# ---------------------------------------------------------
def create_materials():
    # Dark Navy Steel
    navy_mat = bpy.data.materials.new(name="Navy_Steel")
    navy_mat.use_nodes = True
    bsdf = navy_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.01, 0.025, 0.07, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.85
    bsdf.inputs['Roughness'].default_value = 0.25

    # Tread Surface (Dark Metallic Navy)
    tread_mat = bpy.data.materials.new(name="Navy_Tread")
    tread_mat.use_nodes = True
    bsdf = tread_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.015, 0.035, 0.09, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.6
    bsdf.inputs['Roughness'].default_value = 0.3

    # Semi-transparent Brown-Tinted Glass
    glass_mat = bpy.data.materials.new(name="Brown_Tinted_Glass")
    glass_mat.use_nodes = True
    bsdf = glass_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.45, 0.22, 0.08, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.05
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.75
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.75
    if 'Alpha' in bsdf.inputs:
        bsdf.inputs['Alpha'].default_value = 0.65

    # Glass Clamps Accent
    clamp_mat = bpy.data.materials.new(name="Hardware_Accent")
    clamp_mat.use_nodes = True
    bsdf = clamp_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.02, 0.04, 0.1, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.95
    bsdf.inputs['Roughness'].default_value = 0.15

    return navy_mat, tread_mat, glass_mat, clamp_mat

navy_mat, tread_mat, glass_mat, clamp_mat = create_materials()

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------
def create_box(name, center, size, rot=(0,0,0), mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        obj.data.materials.append(mat)
    return obj

def create_beam(name, p1, p2, width, thickness, mat=None):
    p1, p2 = Vector(p1), Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-5:
        length = 1e-5
    mid = (p1 + p2) / 2.0
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=mid)
    obj = bpy.context.active_object
    obj.name = name
    
    rot_q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_q
    obj.scale = (width, thickness, length)
    bpy.ops.object.transform_apply(scale=True, rotation=False)
    if mat:
        obj.data.materials.append(mat)
    return obj

def create_glass_panel(name, p0, p1, p2, p3, thickness=0.012, mat=None):
    # p0: bot-start, p1: bot-end, p2: top-end, p3: top-start
    p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    vx = (p1 - p0).normalized()
    vz = (p3 - p0).normalized()
    norm = vx.cross(vz)
    if norm.length < 1e-4:
        norm = Vector((0, 1, 0))
    else:
        norm = norm.normalized()
    
    t_vec = norm * (thickness / 2.0)
    verts = [
        p0 - t_vec, p1 - t_vec, p2 - t_vec, p3 - t_vec,
        p0 + t_vec, p1 + t_vec, p2 + t_vec, p3 + t_vec
    ]
    faces = [
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0)
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj

# ---------------------------------------------------------
# Dimensions & Layout Setup
# ---------------------------------------------------------
W = 1.1             # Staircase flight width
run_d = 0.28        # Step depth
rise_h = 0.17       # Step height
tread_th = 0.04     # Tread thickness
n_steps = 7         # Steps per flight

post_sz = 0.06      # Square post width
rail_h = 0.95       # Railing height above tread line
gap = 0.03          # Railing offset gap

f1_len = n_steps * run_d
land_w = W
land_z = n_steps * rise_h

# ---------------------------------------------------------
# 1. Flight 1 Steps & Stringers (goes along +X)
# ---------------------------------------------------------
for i in range(n_steps):
    x = (i + 0.5) * run_d
    z = (i + 1) * rise_h - tread_th / 2.0
    y = W / 2.0
    create_box(f"F1_Tread_{i}", (x, y, z), (run_d + 0.01, W, tread_th), mat=tread_mat)
    create_box(f"F1_TreadSupport_{i}", (x, y, z - tread_th/2 - 0.015), (run_d - 0.04, W - 0.06, 0.03), mat=navy_mat)

# Flight 1 Diagonal Stringers
st_w, st_h = 0.06, 0.20
create_beam("F1_Stringer_Outer", (0, 0.03, 0.05), (f1_len, 0.03, land_z - 0.05), st_w, st_h, navy_mat)
create_beam("F1_Stringer_Inner", (0, W - 0.03, 0.05), (f1_len, W - 0.03, land_z - 0.05), st_w, st_h, navy_mat)

# ---------------------------------------------------------
# 2. Mid-Level Landing Platform
# ---------------------------------------------------------
land_center_x = f1_len + land_w / 2.0
land_center_y = land_w / 2.0
create_box("Landing_Slab", (land_center_x, land_center_y, land_z - tread_th/2.0), (land_w, land_w, tread_th), mat=tread_mat)

# Landing Support Beams
beam_h = 0.18
create_box("Landing_Frame_X1", (land_center_x, 0.03, land_z - tread_th - beam_h/2), (land_w, 0.06, beam_h), mat=navy_mat)
create_box("Landing_Frame_X2", (land_center_x, land_w - 0.03, land_z - tread_th - beam_h/2), (land_w, 0.06, beam_h), mat=navy_mat)
create_box("Landing_Frame_Y1", (f1_len + 0.03, land_center_y, land_z - tread_th - beam_h/2), (0.06, land_w, beam_h), mat=navy_mat)
create_box("Landing_Frame_Y2", (f1_len + land_w - 0.03, land_center_y, land_z - tread_th - beam_h/2), (0.06, land_w, beam_h), mat=navy_mat)

# Support Columns under Landing Corners
col_w = 0.08
col_h = land_z - tread_th - beam_h
create_box("Landing_Col_1", (f1_len + land_w - col_w/2, col_w/2, col_h/2), (col_w, col_w, col_h), mat=navy_mat)
create_box("Landing_Col_2", (f1_len + land_w - col_w/2, land_w - col_w/2, col_h/2), (col_w, col_w, col_h), mat=navy_mat)

# ---------------------------------------------------------
# 3. Flight 2 Steps & Stringers (goes along +Y)
# ---------------------------------------------------------
f2_x = f1_len + W / 2.0
f2_y_start = land_w
f2_z_start = land_z

for j in range(n_steps):
    y = f2_y_start + (j + 0.5) * run_d
    z = f2_z_start + (j + 1) * rise_h - tread_th / 2.0
    create_box(f"F2_Tread_{j}", (f2_x, y, z), (W, run_d + 0.01, tread_th), mat=tread_mat)
    create_box(f"F2_TreadSupport_{j}", (f2_x, y, z - tread_th/2 - 0.015), (W - 0.06, run_d - 0.04, 0.03), mat=navy_mat)

f2_y_end = f2_y_start + n_steps * run_d
f2_z_end = f2_z_start + n_steps * rise_h

create_beam("F2_Stringer_Outer", (f1_len + land_w - 0.03, f2_y_start, f2_z_start - 0.05), (f1_len + land_w - 0.03, f2_y_end, f2_z_end - 0.05), st_w, st_h, navy_mat)
create_beam("F2_Stringer_Inner", (f1_len + 0.03, f2_y_start, f2_z_start - 0.05), (f1_len + 0.03, f2_y_end, f2_z_end - 0.05), st_w, st_h, navy_mat)

# ---------------------------------------------------------
# 4. Railings & Glass Panels Assembly
# ---------------------------------------------------------
# Key Node Locations (X, Y, Z_base)
p_f1_start_out = (0, -gap, rise_h)
p_f1_end_out   = (f1_len, -gap, land_z)
p_land_crn_out = (f1_len + land_w + gap, -gap, land_z)
p_land_trn_out = (f1_len + land_w + gap, land_w, land_z)
p_f2_end_out   = (f1_len + land_w + gap, f2_y_end, f2_z_end)

p_f1_start_in  = (0, W + gap, rise_h)
p_inner_corner = (f1_len - gap, W + gap, land_z)
p_f2_end_in    = (f1_len - gap, f2_y_end, f2_z_end)

def add_post(name, pt, height=rail_h):
    create_box(name, (pt[0], pt[1], pt[2] + height/2.0), (post_sz, post_sz, height), mat=navy_mat)

def add_handrail(name, p1, p2):
    p1_top = (p1[0], p1[1], p1[2] + rail_h)
    p2_top = (p2[0], p2[1], p2[2] + rail_h)
    create_beam(name, p1_top, p2_top, 0.05, 0.07, navy_mat)

# Posts
add_post("Post_F1_Start_Out", p_f1_start_out)
add_post("Post_F1_End_Out", p_f1_end_out)
add_post("Post_Land_Corner", p_land_crn_out)
add_post("Post_Land_Turn", p_land_trn_out)
add_post("Post_F2_End_Out", p_f2_end_out)

add_post("Post_F1_Start_In", p_f1_start_in)
add_post("Post_Inner_Corner", p_inner_corner)
add_post("Post_F2_End_In", p_f2_end_in)

# Handrails
add_handrail("Rail_F1_Out", p_f1_start_out, p_f1_end_out)
add_handrail("Rail_Land_Out1", p_f1_end_out, p_land_crn_out)
add_handrail("Rail_Land_Out2", p_land_crn_out, p_land_trn_out)
add_handrail("Rail_F2_Out", p_land_trn_out, p_f2_end_out)

add_handrail("Rail_F1_In", p_f1_start_in, p_inner_corner)
add_handrail("Rail_F2_In", p_inner_corner, p_f2_end_in)

# Glass Panels
g_bot = 0.10
g_top = rail_h - 0.05
margin = 0.04

def add_panel_seg(name, p1, p2):
    # Determine direction vector
    p1_v, p2_v = Vector(p1), Vector(p2)
    dir_v = (p2_v - p1_v)
    dir_v.z = 0
    if dir_v.length > 0:
        dir_v = dir_v.normalized()
    
    m_vec = dir_v * margin
    
    b1 = Vector(p1) + m_vec + Vector((0,0,g_bot))
    b2 = Vector(p2) - m_vec + Vector((0,0,g_bot))
    t2 = Vector(p2) - m_vec + Vector((0,0,g_top))
    t1 = Vector(p1) + m_vec + Vector((0,0,g_top))
    
    panel = create_glass_panel(name, b1, b2, t2, t1, thickness=0.014, mat=glass_mat)
    
    # Add Clamps along panel
    for frac in [0.2, 0.8]:
        pos_b = b1.lerp(b2, frac)
        pos_t = t1.lerp(t2, frac)
        create_box(f"{name}_Clamp_B", pos_b, (0.04, 0.04, 0.05), mat=clamp_mat)
        create_box(f"{name}_Clamp_T", pos_t, (0.04, 0.04, 0.05), mat=clamp_mat)

add_panel_seg("Glass_F1_Out", p_f1_start_out, p_f1_end_out)
add_panel_seg("Glass_Land_Out1", p_f1_end_out, p_land_crn_out)
add_panel_seg("Glass_Land_Out2", p_land_crn_out, p_land_trn_out)
add_panel_seg("Glass_F2_Out", p_land_trn_out, p_f2_end_out)

add_panel_seg("Glass_F1_In", p_f1_start_in, p_inner_corner)
add_panel_seg("Glass_F2_In", p_inner_corner, p_f2_end_in)

# ---------------------------------------------------------
# Center Entire Assembly at Origin
# ---------------------------------------------------------
all_objs = [o for o in bpy.data.objects if o.type == 'MESH']
if all_objs:
    min_c = Vector((float('inf'), float('inf'), float('inf')))
    max_c = Vector((float('-inf'), float('-inf'), float('-inf')))
    for obj in all_objs:
        for corner in obj.bound_box:
            w_corner = obj.matrix_world @ Vector(corner)
            min_c.x = min(min_c.x, w_corner.x)
            min_c.y = min(min_c.y, w_corner.y)
            min_c.z = min(min_c.z, w_corner.z)
            max_c.x = max(max_c.x, w_corner.x)
            max_c.y = max(max_c.y, w_corner.y)
            max_c.z = max(max_c.z, w_corner.z)
    
    center = (min_c + max_c) / 2.0
    for obj in all_objs:
        obj.location -= center

bpy.ops.object.select_all(action='SELECT')