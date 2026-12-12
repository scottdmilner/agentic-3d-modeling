import bpy
import bmesh
import math
from mathutils import Vector, Quaternion

# Clear existing objects from scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Materials setup
def create_materials():
    # Dark Navy Blue Steel Framing
    navy_mat = bpy.data.materials.new(name="Navy_Steel_Framing")
    navy_mat.use_nodes = True
    nodes = navy_mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.012, 0.025, 0.065, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.85
    bsdf.inputs['Roughness'].default_value = 0.25

    # Dark Navy Treads Surface
    tread_mat = bpy.data.materials.new(name="Navy_Tread_Surface")
    tread_mat.use_nodes = True
    nodes = tread_mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.018, 0.032, 0.08, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.5
    bsdf.inputs['Roughness'].default_value = 0.35

    # Semi-transparent Brown-Tinted Glass
    glass_mat = bpy.data.materials.new(name="Brown_Tinted_Glass")
    glass_mat.use_nodes = True
    nodes = glass_mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.38, 0.20, 0.08, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.04
    
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.82
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.82

    if hasattr(glass_mat, "blend_method"):
        try:
            glass_mat.blend_method = 'BLEND'
        except Exception:
            pass

    # Metallic Hardware Accent (Clamps)
    accent_mat = bpy.data.materials.new(name="Navy_Hardware_Accent")
    accent_mat.use_nodes = True
    nodes = accent_mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.03, 0.05, 0.12, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.95
    bsdf.inputs['Roughness'].default_value = 0.15

    return navy_mat, tread_mat, glass_mat, accent_mat

navy_mat, tread_mat, glass_mat, accent_mat = create_materials()

# Helper Mesh Generators
def add_box(name, loc, size, rot=(0,0,0), mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        obj.data.materials.append(mat)
    return obj

def add_beam_between(name, p1, p2, width, thickness, mat=None):
    p1, p2 = Vector(p1), Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        length = 1e-6
    mid = (p1 + p2) / 2.0
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=mid)
    obj = bpy.context.active_object
    obj.name = name
    
    rot_quat = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    
    obj.scale = (width, thickness, length)
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        obj.data.materials.append(mat)
    return obj

def add_stringer_x(name, x_start, x_end, y_pos, z_start, z_end, width=0.06, height=0.18, mat=None):
    w2 = width / 2.0
    verts = [
        (x_start, y_pos - w2, z_start),
        (x_start, y_pos + w2, z_start),
        (x_start, y_pos + w2, z_start - height),
        (x_start, y_pos - w2, z_start - height),
        (x_end, y_pos - w2, z_end),
        (x_end, y_pos + w2, z_end),
        (x_end, y_pos + w2, z_end - height),
        (x_end, y_pos - w2, z_end - height)
    ]
    faces = [
        (0, 1, 2, 3), (7, 6, 5, 4),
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

def add_stringer_y(name, y_start, y_end, x_pos, z_start, z_end, width=0.06, height=0.18, mat=None):
    w2 = width / 2.0
    verts = [
        (x_pos - w2, y_start, z_start),
        (x_pos + w2, y_start, z_start),
        (x_pos + w2, y_start, z_start - height),
        (x_pos - w2, y_start, z_start - height),
        (x_pos - w2, y_end, z_end),
        (x_pos + w2, y_end, z_end),
        (x_pos + w2, y_end, z_end - height),
        (x_pos - w2, y_end, z_end - height)
    ]
    faces = [
        (0, 1, 2, 3), (7, 6, 5, 4),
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

def add_glass_panel_4pts(name, p0, p1, p2, p3, thickness=0.012, mat=None):
    p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    v_x = (p1 - p0)
    v_z = (p3 - p0)
    if v_x.length > 0:
        v_x = v_x.normalized()
    if v_z.length > 0:
        v_z = v_z.normalized()
    normal = v_x.cross(v_z)
    if normal.length < 1e-4:
        normal = Vector((0, 1, 0))
    else:
        normal = normal.normalized()

    t_vec = normal * thickness

    verts = [
        p0, p1, p2, p3,
        p0 + t_vec, p1 + t_vec, p2 + t_vec, p3 + t_vec
    ]
    
    faces = [
        (0, 1, 2, 3),
        (7, 6, 5, 4),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0)
    ]

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj

def add_glass_clamp(loc, mat):
    clamp = add_box("Glass_Clamp", loc, (0.04, 0.05, 0.04), mat=mat)
    return clamp

# Main Staircase Parameters
stair_w = 1.1        # Stair width
run_d = 0.28         # Step run depth
rise_h = 0.175       # Step riser height
tread_th = 0.04      # Tread thickness
n_steps_1 = 6        # Steps in first flight
n_steps_2 = 6        # Steps in second flight

landing_dim = 1.30   # Landing platform square dimension
post_size = 0.05     # Railing post square section
rail_h = 0.95        # Railing height above tread/landing plane

# Flight 1 Geometry (+X direction)
f1_length = n_steps_1 * run_d
f1_height = (n_steps_1 + 1) * rise_h

# 1. Flight 1 Treads & Base Frames
for i in range(n_steps_1):
    x = (i + 0.5) * run_d
    z = (i + 1) * rise_h - tread_th / 2.0
    y = stair_w / 2.0
    
    # Tread top slab
    add_box(f"F1_Tread_{i}", (x, y, z), (run_d + 0.02, stair_w, tread_th), mat=tread_mat)
    # Steel frame casing under tread
    add_box(f"F1_TreadFrame_{i}", (x, y, z - tread_th/2.0 - 0.01), (run_d, stair_w - 0.04, 0.02), mat=navy_mat)

# 2. Flight 1 Stringers (Flushed to ground and landing edge)
add_stringer_x("F1_Stringer_Outer", 0.0, f1_length, 0.03, rise_h, f1_height, width=0.06, height=0.18, mat=navy_mat)
add_stringer_x("F1_Stringer_Inner", 0.0, f1_length, stair_w - 0.03, rise_h, f1_height, width=0.06, height=0.18, mat=navy_mat)

# 3. Landing Platform Construction
land_x_min = f1_length
land_x_max = f1_length + landing_dim
land_y_min = 0.0
land_y_max = landing_dim
land_z = f1_height

# Landing Top Slab
add_box("Landing_Slab", 
        ((land_x_min + land_x_max)/2.0, (land_y_min + land_y_max)/2.0, land_z - tread_th/2.0), 
        (landing_dim, landing_dim, tread_th), mat=tread_mat)

# Landing Navy Perimeter Steel Beams
beam_d = 0.15
add_box("Landing_Frame_X1", ((land_x_min + land_x_max)/2.0, land_y_min + 0.03, land_z - tread_th - beam_d/2.0), (landing_dim, 0.06, beam_d), mat=navy_mat)
add_box("Landing_Frame_X2", ((land_x_min + land_x_max)/2.0, land_y_max - 0.03, land_z - tread_th - beam_d/2.0), (landing_dim, 0.06, beam_d), mat=navy_mat)
add_box("Landing_Frame_Y1", (land_x_min + 0.03, (land_y_min + land_y_max)/2.0, land_z - tread_th - beam_d/2.0), (0.06, landing_dim, beam_d), mat=navy_mat)
add_box("Landing_Frame_Y2", (land_x_max - 0.03, (land_y_min + land_y_max)/2.0, land_z - tread_th - beam_d/2.0), (0.06, landing_dim, beam_d), mat=navy_mat)

# Structural Navy Support Columns Under Landing
col_w = 0.10
col_h_land = land_z - tread_th - beam_d
add_box("Landing_Column_1", (land_x_min + col_w/2.0, land_y_min + col_w/2.0, col_h_land/2.0), (col_w, col_w, col_h_land), mat=navy_mat)
add_box("Landing_Column_2", (land_x_max - col_w/2.0, land_y_min + col_w/2.0, col_h_land/2.0), (col_w, col_w, col_h_land), mat=navy_mat)
add_box("Landing_Column_3", (land_x_max - col_w/2.0, land_y_max - col_w/2.0, col_h_land/2.0), (col_w, col_w, col_h_land), mat=navy_mat)
add_box("Landing_Column_4", (land_x_min + col_w/2.0, land_y_max - col_w/2.0, col_h_land/2.0), (col_w, col_w, col_h_land), mat=navy_mat)

# 4. Flight 2 Geometry (+Y direction)
f2_x_min = land_x_max - stair_w
f2_x_max = land_x_max
f2_y_start = land_y_max
f2_z_start = land_z

for j in range(n_steps_2):
    y = f2_y_start + (j + 0.5) * run_d
    z = f2_z_start + (j + 1) * rise_h - tread_th / 2.0
    x = (f2_x_min + f2_x_max) / 2.0
    
    # Tread top slab
    add_box(f"F2_Tread_{j}", (x, y, z), (stair_w, run_d + 0.02, tread_th), mat=tread_mat)
    # Steel frame casing
    add_box(f"F2_TreadFrame_{j}", (x, y, z - tread_th/2.0 - 0.01), (stair_w - 0.04, run_d, 0.02), mat=navy_mat)

# Flight 2 Stringers (Flushed to landing top edge and top floor)
f2_y_end = f2_y_start + n_steps_2 * run_d
f2_z_end = f2_z_start + (n_steps_2 + 1) * rise_h

add_stringer_y("F2_Stringer_Outer", f2_y_start, f2_y_end, f2_x_max - 0.03, f2_z_start, f2_z_end, width=0.06, height=0.18, mat=navy_mat)
add_stringer_y("F2_Stringer_Inner", f2_y_start, f2_y_end, f2_x_min + 0.03, f2_z_start, f2_z_end, width=0.06, height=0.18, mat=navy_mat)

# 5. Top Storey Landing Attachment & Structural Support Columns (Fixes Issue 2)
upper_depth = 0.30
top_x_mid = (f2_x_min + f2_x_max) / 2.0
top_y_mid = f2_y_end + upper_depth / 2.0

# Upper Floor Slab Interface Header
add_box("Upper_Floor_Header_Slab", (top_x_mid, top_y_mid, f2_z_end - tread_th / 2.0), 
        (stair_w, upper_depth, tread_th), mat=tread_mat)
add_box("Upper_Floor_Header_Beam", (top_x_mid, top_y_mid, f2_z_end - tread_th - beam_d / 2.0), 
        (stair_w, upper_depth, beam_d), mat=navy_mat)

# Vertical Support Columns for Top End of Flight 2
top_col_h = f2_z_end - tread_th - beam_d
add_box("Upper_Support_Column_1", (f2_x_min + col_w / 2.0, top_y_mid, top_col_h / 2.0), 
        (col_w, col_w, top_col_h), mat=navy_mat)
add_box("Upper_Support_Column_2", (f2_x_max - col_w / 2.0, top_y_mid, top_col_h / 2.0), 
        (col_w, col_w, top_col_h), mat=navy_mat)

# 6. Framing & Glass Panel Railings Construction

def add_handrail(name, p1, p2, mat):
    return add_beam_between(name, p1, p2, 0.04, 0.06, mat)

def add_post(name, loc_xy, z_base, height, mat):
    return add_box(name, (loc_xy[0], loc_xy[1], z_base + height/2.0), (post_size, post_size, height), mat=mat)

off = 0.03

# --- Outer Railing Route (Continuous around outside) ---
p_f1_start = (0.0, -off)
p_f1_land = (f1_length, -off)
p_land_corner = (land_x_max + off, -off)
p_land_turn = (land_x_max + off, land_y_max)
p_f2_top = (land_x_max + off, f2_y_end)

z_f1_start = rise_h
z_land = land_z
z_f2_end = f2_z_end

# Create Navy Outer Posts
add_post("Post_F1_Start", p_f1_start, z_f1_start, rail_h, navy_mat)
add_post("Post_F1_Land", p_f1_land, z_land, rail_h, navy_mat)
add_post("Post_Land_Corner", p_land_corner, z_land, rail_h, navy_mat)
add_post("Post_Land_Turn", p_land_turn, z_land, rail_h, navy_mat)
add_post("Post_F2_Top", p_f2_top, z_f2_end, rail_h, navy_mat)

# Outer Handrails
add_handrail("Handrail_F1_Outer", 
             (p_f1_start[0], p_f1_start[1], z_f1_start + rail_h), 
             (p_f1_land[0], p_f1_land[1], z_land + rail_h), navy_mat)

add_handrail("Handrail_Land_Outer1", 
             (p_f1_land[0], p_f1_land[1], z_land + rail_h), 
             (p_land_corner[0], p_land_corner[1], z_land + rail_h), navy_mat)

add_handrail("Handrail_Land_Outer2", 
             (p_land_corner[0], p_land_corner[1], z_land + rail_h), 
             (p_land_turn[0], p_land_turn[1], z_land + rail_h), navy_mat)

add_handrail("Handrail_F2_Outer", 
             (p_land_turn[0], p_land_turn[1], z_land + rail_h), 
             (p_f2_top[0], p_f2_top[1], z_f2_end + rail_h), navy_mat)

# Outer Glass Panels
gap_x = 0.05
gap_z_b = 0.10
gap_z_t = 0.06

# Outer Glass 1: Flight 1 Outer
add_glass_panel_4pts(
    "Glass_F1_Outer",
    (p_f1_start[0] + gap_x, p_f1_start[1], z_f1_start + gap_z_b),
    (p_f1_land[0] - gap_x, p_f1_land[1], z_land + gap_z_b),
    (p_f1_land[0] - gap_x, p_f1_land[1], z_land + rail_h - gap_z_t),
    (p_f1_start[0] + gap_x, p_f1_start[1], z_f1_start + rail_h - gap_z_t),
    thickness=0.012, mat=glass_mat
)

# Outer Glass 2: Landing Platform Side 1 (along X)
add_glass_panel_4pts(
    "Glass_Landing_Outer1",
    (p_f1_land[0] + gap_x, p_f1_land[1], z_land + gap_z_b),
    (p_land_corner[0] - gap_x, p_land_corner[1], z_land + gap_z_b),
    (p_land_corner[0] - gap_x, p_land_corner[1], z_land + rail_h - gap_z_t),
    (p_f1_land[0] + gap_x, p_f1_land[1], z_land + rail_h - gap_z_t),
    thickness=0.012, mat=glass_mat
)

# Outer Glass 3: Landing Platform Side 2 (along Y)
add_glass_panel_4pts(
    "Glass_Landing_Outer2",
    (p_land_corner[0], p_land_corner[1] + gap_x, z_land + gap_z_b),
    (p_land_turn[0], p_land_turn[1] - gap_x, z_land + gap_z_b),
    (p_land_turn[0], p_land_turn[1] - gap_x, z_land + rail_h - gap_z_t),
    (p_land_corner[0], p_land_corner[1] + gap_x, z_land + rail_h - gap_z_t),
    thickness=0.012, mat=glass_mat
)

# Outer Glass 4: Flight 2 Outer (Fixes Issue 1 - meeting flushed above landing edge)
add_glass_panel_4pts(
    "Glass_F2_Outer",
    (p_land_turn[0], p_land_turn[1] + gap_x, z_land + gap_z_b),
    (p_f2_top[0], p_f2_top[1] - gap_x, z_f2_end + gap_z_b),
    (p_f2_top[0], p_f2_top[1] - gap_x, z_f2_end + rail_h - gap_z_t),
    (p_land_turn[0], p_land_turn[1] + gap_x, z_land + rail_h - gap_z_t),
    thickness=0.012, mat=glass_mat
)

# --- Inner Well Railings (Fixes Issues 1 & 3 - keeping turn corner open) ---
p_f1_in_start = (0.0, stair_w + off)
p_f1_in_land = (f1_length, stair_w + off)

p_f2_in_land = (f2_x_min - off, f2_y_start)
p_f2_in_top = (f2_x_min - off, f2_y_end)

# Flight 1 Inner Railing
add_post("Post_F1_Inner_Start", p_f1_in_start, z_f1_start, rail_h, navy_mat)
add_post("Post_F1_Inner_Land", p_f1_in_land, z_land, rail_h, navy_mat)

add_handrail("Handrail_F1_Inner", 
             (p_f1_in_start[0], p_f1_in_start[1], z_f1_start + rail_h), 
             (p_f1_in_land[0], p_f1_in_land[1], z_land + rail_h), navy_mat)

add_glass_panel_4pts(
    "Glass_F1_Inner",
    (p_f1_in_start[0] + gap_x, p_f1_in_start[1], z_f1_start + gap_z_b),
    (p_f1_in_land[0] - gap_x, p_f1_in_land[1], z_land + gap_z_b),
    (p_f1_in_land[0] - gap_x, p_f1_in_land[1], z_land + rail_h - gap_z_t),
    (p_f1_in_start[0] + gap_x, p_f1_in_start[1], z_f1_start + rail_h - gap_z_t),
    thickness=0.012, mat=glass_mat
)

# Flight 2 Inner Railing (Starts cleanly at landing top edge `y = f2_y_start`, keeping corner clear)
add_post("Post_F2_Inner_Land", p_f2_in_land, z_land, rail_h, navy_mat)
add_post("Post_F2_Inner_Top", p_f2_in_top, z_f2_end, rail_h, navy_mat)

add_handrail("Handrail_F2_Inner", 
             (p_f2_in_land[0], p_f2_in_land[1], z_land + rail_h), 
             (p_f2_in_top[0], p_f2_in_top[1], z_f2_end + rail_h), navy_mat)

add_glass_panel_4pts(
    "Glass_F2_Inner",
    (p_f2_in_land[0], p_f2_in_land[1] + gap_x, z_land + gap_z_b),
    (p_f2_in_top[0], p_f2_in_top[1] - gap_x, z_f2_end + gap_z_b),
    (p_f2_in_top[0], p_f2_in_top[1] - gap_x, z_f2_end + rail_h - gap_z_t),
    (p_f2_in_land[0], p_f2_in_land[1] + gap_x, z_land + rail_h - gap_z_t),
    thickness=0.012, mat=glass_mat
)

# 7. Mounting Hardware Accents (Glass Clamps)
clamp_positions = [
    # Flight 1 Outer
    (0.12, p_f1_start[1], z_f1_start + 0.25),
    (0.12, p_f1_start[1], z_f1_start + rail_h - 0.15),
    (f1_length - 0.12, p_f1_land[1], z_land + 0.25),
    (f1_length - 0.12, p_f1_land[1], z_land + rail_h - 0.15),
    # Landing Outer
    (land_x_max - 0.12, p_land_corner[1], z_land + 0.25),
    (land_x_max - 0.12, p_land_corner[1], z_land + rail_h - 0.15),
    (p_land_turn[0], land_y_max - 0.12, z_land + 0.25),
    (p_land_turn[0], land_y_max - 0.12, z_land + rail_h - 0.15),
    # Flight 2 Outer
    (p_f2_top[0], f2_y_start + 0.15, z_land + 0.25),
    (p_f2_top[0], f2_y_start + 0.15, z_land + rail_h - 0.15),
    (p_f2_top[0], f2_y_end - 0.12, z_f2_end + 0.25),
    (p_f2_top[0], f2_y_end - 0.12, z_f2_end + rail_h - 0.15),
    # Flight 1 Inner
    (0.12, p_f1_in_start[1], z_f1_start + 0.25),
    (f1_length - 0.12, p_f1_in_land[1], z_land + 0.25),
    # Flight 2 Inner
    (p_f2_in_land[0], f2_y_start + 0.15, z_land + 0.25),
    (p_f2_in_top[0], f2_y_end - 0.12, z_f2_end + 0.25)
]

for pos in clamp_positions:
    add_glass_clamp(pos, accent_mat)

# Select all objects to ensure active state
bpy.ops.object.select_all(action='SELECT')