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

# Mesh Helpers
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
    return add_box("Glass_Clamp", loc, (0.04, 0.04, 0.05), mat=mat)

# Main Geometry Parameters
stair_w = 1.1        # Stair width
run_d = 0.28         # Step run depth
rise_h = 0.175       # Step riser height
tread_th = 0.04      # Tread thickness
n_steps_1 = 6        # Steps in first flight (6 treads, 7 risers to landing)
n_steps_2 = 6        # Steps in second flight

landing_dim = 1.1    # Square landing platform matching stair width
post_size = 0.05     # Square section of steel posts
rail_h = 0.95        # Railing height above tread/landing level
stringer_w, stringer_h = 0.06, 0.18
col_size = 0.08      # Structural ground support column size

# Flight 1 Geometry (+X direction)
f1_length = n_steps_1 * run_d
land_z = (n_steps_1 + 1) * rise_h    # Landing top surface height (1.225m)

# 1. Flight 1 Treads & Casing
for i in range(n_steps_1):
    x = (i + 0.5) * run_d
    z = (i + 1) * rise_h
    y = stair_w / 2.0
    
    # Tread top slab
    add_box(f"F1_Tread_{i}", (x, y, z - tread_th/2.0), (run_d + 0.02, stair_w, tread_th), mat=tread_mat)
    # Steel support plate under tread
    add_box(f"F1_TreadFrame_{i}", (x, y, z - tread_th - 0.01), (run_d - 0.02, stair_w - 0.08, 0.02), mat=navy_mat)

# 2. Flight 1 Stringers (Navy Steel)
add_beam_between("F1_Stringer_Outer", (0, 0.04, 0.08), (f1_length, 0.04, land_z - 0.08), stringer_w, stringer_h, navy_mat)
add_beam_between("F1_Stringer_Inner", (0, stair_w - 0.04, 0.08), (f1_length, stair_w - 0.04, land_z - 0.08), stringer_w, stringer_h, navy_mat)

# 3. Landing Platform Construction
land_x_min = f1_length
land_x_max = f1_length + landing_dim
land_y_min = 0.0
land_y_max = landing_dim

# Landing Slab
add_box("Landing_Slab", 
        ((land_x_min + land_x_max)/2.0, (land_y_min + land_y_max)/2.0, land_z - tread_th/2.0), 
        (landing_dim, landing_dim, tread_th), mat=tread_mat)

# Landing Navy Steel Perimeter Beam Framing
beam_d = 0.14
frame_z = land_z - tread_th - beam_d/2.0
add_box("Landing_Frame_X1", ((land_x_min + land_x_max)/2.0, land_y_min + 0.03, frame_z), (landing_dim, 0.06, beam_d), mat=navy_mat)
add_box("Landing_Frame_X2", ((land_x_min + land_x_max)/2.0, land_y_max - 0.03, frame_z), (landing_dim, 0.06, beam_d), mat=navy_mat)
add_box("Landing_Frame_Y1", (land_x_min + 0.03, (land_y_min + land_y_max)/2.0, frame_z), (0.06, landing_dim, beam_d), mat=navy_mat)
add_box("Landing_Frame_Y2", (land_x_max - 0.03, (land_y_min + land_y_max)/2.0, frame_z), (0.06, landing_dim, beam_d), mat=navy_mat)

# Structural Navy Support Columns Under Landing (4 corners extending fully down to Z = 0)
col_h = land_z - tread_th
add_box("Landing_Column_1", (land_x_min + col_size/2.0, land_y_min + col_size/2.0, col_h/2.0), (col_size, col_size, col_h), mat=navy_mat)
add_box("Landing_Column_2", (land_x_max - col_size/2.0, land_y_min + col_size/2.0, col_h/2.0), (col_size, col_size, col_h), mat=navy_mat)
add_box("Landing_Column_3", (land_x_max - col_size/2.0, land_y_max - col_size/2.0, col_h/2.0), (col_size, col_size, col_h), mat=navy_mat)
add_box("Landing_Column_4", (land_x_min + col_size/2.0, land_y_max - col_size/2.0, col_h/2.0), (col_size, col_size, col_h), mat=navy_mat)

# 4. Flight 2 Geometry (+Y direction)
f2_x_min = land_x_min
f2_x_max = land_x_max
f2_y_start = land_y_max
f2_y_end = land_y_max + n_steps_2 * run_d
f2_top_z = land_z + (n_steps_2 + 1) * rise_h

for j in range(n_steps_2):
    y = f2_y_start + (j + 0.5) * run_d
    z = land_z + (j + 1) * rise_h
    x = (f2_x_min + f2_x_max) / 2.0
    
    # Tread top slab
    add_box(f"F2_Tread_{j}", (x, y, z - tread_th/2.0), (stair_w, run_d + 0.02, tread_th), mat=tread_mat)
    # Steel support plate under tread
    add_box(f"F2_TreadFrame_{j}", (x, y, z - tread_th - 0.01), (stair_w - 0.08, run_d - 0.02, 0.02), mat=navy_mat)

# Flight 2 Stringers
add_beam_between("F2_Stringer_Inner", (f2_x_min + 0.04, f2_y_start, land_z + 0.08), (f2_x_min + 0.04, f2_y_end, f2_top_z - 0.08), stringer_w, stringer_h, navy_mat)
add_beam_between("F2_Stringer_Outer", (f2_x_max - 0.04, f2_y_start, land_z + 0.08), (f2_x_max - 0.04, f2_y_end, f2_top_z - 0.08), stringer_w, stringer_h, navy_mat)

# Upper Structural Support Columns (holding upper end of Flight 2 down to Z = 0)
f2_col_h = f2_top_z - tread_th
add_box("Upper_Flight_Column_1", (f2_x_min + col_size/2.0, f2_y_end - col_size/2.0, f2_col_h/2.0), (col_size, col_size, f2_col_h), mat=navy_mat)
add_box("Upper_Flight_Column_2", (f2_x_max - col_size/2.0, f2_y_end - col_size/2.0, f2_col_h/2.0), (col_size, col_size, f2_col_h), mat=navy_mat)

# 5. Framing & Glass Panel Railings

def add_post(name, loc_xy, z_base, height, mat):
    return add_box(name, (loc_xy[0], loc_xy[1], z_base + height/2.0), (post_size, post_size, height), mat=mat)

def add_handrail(name, p1, p2, mat):
    return add_beam_between(name, p1, p2, 0.04, 0.05, mat)

# Offsets for railing alignment
off = 0.02

# Railing Post Base Coordinates & Elevations
# Outer perimeter path: Post A -> Post B -> Post C -> Post D -> Post E
P_A = (0, -off, 0)
P_B = (f1_length, -off, land_z)
P_C = (land_x_max + off, -off, land_z)
P_D = (land_x_max + off, land_y_max, land_z)
P_E = (land_x_max + off, f2_y_end, f2_top_z)

# Inner perimeter path: Post F -> Post G -> Post H
P_F = (0, stair_w + off, 0)
P_G = (f1_length - off, stair_w + off, land_z)
P_H = (f1_length - off, f2_y_end, f2_top_z)

# Create Navy Steel Railing Posts
posts_data = [
    ("Post_A_F1_Outer_Start", (P_A[0], P_A[1]), P_A[2]),
    ("Post_B_F1_Outer_End", (P_B[0], P_B[1]), P_B[2]),
    ("Post_C_Land_Corner", (P_C[0], P_C[1]), P_C[2]),
    ("Post_D_Land_Turn", (P_D[0], P_D[1]), P_D[2]),
    ("Post_E_F2_Outer_Top", (P_E[0], P_E[1]), P_E[2]),
    ("Post_F_F1_Inner_Start", (P_F[0], P_F[1]), P_F[2]),
    ("Post_G_Inner_Corner", (P_G[0], P_G[1]), P_G[2]),
    ("Post_H_F2_Inner_Top", (P_H[0], P_H[1]), P_H[2]),
]

for name, xy, z in posts_data:
    add_post(name, xy, z, rail_h, navy_mat)

# Handrail Beams along tops of posts
handrails_data = [
    ("Handrail_F1_Outer", (P_A[0], P_A[1], P_A[2] + rail_h), (P_B[0], P_B[1], P_B[2] + rail_h)),
    ("Handrail_Land_Outer1", (P_B[0], P_B[1], P_B[2] + rail_h), (P_C[0], P_C[1], P_C[2] + rail_h)),
    ("Handrail_Land_Outer2", (P_C[0], P_C[1], P_C[2] + rail_h), (P_D[0], P_D[1], P_D[2] + rail_h)),
    ("Handrail_F2_Outer", (P_D[0], P_D[1], P_D[2] + rail_h), (P_E[0], P_E[1], P_E[2] + rail_h)),
    ("Handrail_F1_Inner", (P_F[0], P_F[1], P_F[2] + rail_h), (P_G[0], P_G[1], P_G[2] + rail_h)),
    ("Handrail_F2_Inner", (P_G[0], P_G[1], P_G[2] + rail_h), (P_H[0], P_H[1], P_H[2] + rail_h)),
]

for name, p1, p2 in handrails_data:
    add_handrail(name, p1, p2, navy_mat)

# Glass Panel Generator function aligned precisely between post endpoints
def create_glass_between_posts(name, p1_pos, p2_pos, mat):
    gap_post = 0.04
    gap_bottom = 0.10
    gap_top = 0.06

    p1_v = Vector(p1_pos)
    p2_v = Vector(p2_pos)
    vec = p2_v - p1_v
    dir_vec = vec.normalized() if vec.length > 0 else Vector((1, 0, 0))

    # Base and Top reference lines
    b1 = Vector((p1_pos[0], p1_pos[1], p1_pos[2] + gap_bottom))
    b2 = Vector((p2_pos[0], p2_pos[1], p2_pos[2] + gap_bottom))
    t1 = Vector((p1_pos[0], p1_pos[1], p1_pos[2] + rail_h - gap_top))
    t2 = Vector((p2_pos[0], p2_pos[1], p2_pos[2] + rail_h - gap_top))

    # Inset corners along panel edge direction
    p0 = b1 + dir_vec * gap_post
    p1 = b2 - dir_vec * gap_post
    p2 = t2 - dir_vec * gap_post
    p3 = t1 + dir_vec * gap_post

    panel_obj = add_glass_panel_4pts(name, p0, p1, p2, p3, thickness=0.012, mat=mat)

    # Attach 4 hardware mounting clamps near corners
    clamp_offset = 0.14
    add_glass_clamp(p0 + dir_vec * clamp_offset, accent_mat)
    add_glass_clamp(p3 + dir_vec * clamp_offset, accent_mat)
    add_glass_clamp(p1 - dir_vec * clamp_offset, accent_mat)
    add_glass_clamp(p2 - dir_vec * clamp_offset, accent_mat)

    return panel_obj

# Create all 6 Glass Railing Panels (fully connected and framed)
create_glass_between_posts("Glass_F1_Outer", P_A, P_B, glass_mat)
create_glass_between_posts("Glass_Land_Outer1", P_B, P_C, glass_mat)
create_glass_between_posts("Glass_Land_Outer2", P_C, P_D, glass_mat)
create_glass_between_posts("Glass_F2_Outer", P_D, P_E, glass_mat)
create_glass_between_posts("Glass_F1_Inner", P_F, P_G, glass_mat)
create_glass_between_posts("Glass_F2_Inner", P_G, P_H, glass_mat)

# Select all generated objects to ensure active state
bpy.ops.object.select_all(action='SELECT')