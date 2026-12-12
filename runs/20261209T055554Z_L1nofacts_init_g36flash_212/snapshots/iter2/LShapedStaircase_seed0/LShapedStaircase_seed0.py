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

    # Center thickness on the plane defined by vertices
    half_t = normal * (thickness / 2.0)
    
    verts = [
        p0 - half_t, p1 - half_t, p2 - half_t, p3 - half_t,
        p0 + half_t, p1 + half_t, p2 + half_t, p3 + half_t
    ]
    
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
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

def add_glass_clamp(name, loc, size=(0.04, 0.05, 0.04), mat=None):
    return add_box(name, loc, size, mat=mat)

# Main Structural Parameters
stair_w = 1.1        # Stair flight width
run_d = 0.28         # Step run depth
rise_h = 0.175       # Step riser height
tread_th = 0.04      # Tread thickness
n_steps_1 = 7        # Steps in first flight
n_steps_2 = 7        # Steps in second flight

landing_dim = 1.25   # Landing platform size (1.25 x 1.25)
post_size = 0.05     # Railing post size
rail_h = 0.95        # Railing height

# Derived Geometry Dimensions
f1_length = n_steps_1 * run_d
f1_height = n_steps_1 * rise_h
z_land = f1_height

land_x_min = f1_length
land_x_max = f1_length + landing_dim
land_y_min = 0.0
land_y_max = landing_dim

f2_x_min = land_x_max - stair_w
f2_x_max = land_x_max
f2_y_start = land_y_max
f2_y_end = f2_y_start + n_steps_2 * run_d
f2_height = n_steps_2 * rise_h
z_top = z_land + f2_height

stringer_w, stringer_h = 0.06, 0.18

# ---------------------------------------------------------
# 1. FLIGHT 1 GEOMETRY (+X direction)
# ---------------------------------------------------------
for i in range(n_steps_1):
    x = (i + 0.5) * run_d
    z = (i + 1) * rise_h - tread_th / 2.0
    y = stair_w / 2.0
    
    # Tread top slab
    add_box(f"F1_Tread_{i}", (x, y, z), (run_d + 0.02, stair_w, tread_th), mat=tread_mat)
    # Steel support casing under tread
    add_box(f"F1_TreadFrame_{i}", (x, y, z - tread_th/2 - 0.01), (run_d, stair_w - 0.04, 0.02), mat=navy_mat)

# Flight 1 Stringers (Aligned directly along flight outer and inner edges)
add_beam_between("F1_Stringer_Outer", (0, 0.0, rise_h / 2.0), (f1_length, 0.0, z_land - tread_th), stringer_w, stringer_h, navy_mat)
add_beam_between("F1_Stringer_Inner", (0, stair_w, rise_h / 2.0), (f1_length, stair_w, z_land - tread_th), stringer_w, stringer_h, navy_mat)

# Ground Support Footers for Flight 1 Base
add_box("F1_Base_Anchor_Outer", (0.05, 0.0, rise_h / 4.0), (0.12, 0.12, rise_h / 2.0), mat=navy_mat)
add_box("F1_Base_Anchor_Inner", (0.05, stair_w, rise_h / 4.0), (0.12, 0.12, rise_h / 2.0), mat=navy_mat)


# ---------------------------------------------------------
# 2. MID-LEVEL LANDING PLATFORM & GROUND SUPPORT COLUMNS
# ---------------------------------------------------------
# Landing Surface Slab
add_box("Landing_Slab", 
        ((land_x_min + land_x_max)/2, (land_y_min + land_y_max)/2, z_land - tread_th/2), 
        (landing_dim, landing_dim, tread_th), mat=tread_mat)

# Landing Structural Steel Framing (Under Landing Slab)
beam_d = 0.15
add_box("Landing_Frame_X1", ((land_x_min + land_x_max)/2, land_y_min + 0.03, z_land - tread_th - beam_d/2), (landing_dim, 0.06, beam_d), mat=navy_mat)
add_box("Landing_Frame_X2", ((land_x_min + land_x_max)/2, land_y_max - 0.03, z_land - tread_th - beam_d/2), (landing_dim, 0.06, beam_d), mat=navy_mat)
add_box("Landing_Frame_Y1", (land_x_min + 0.03, (land_y_min + land_y_max)/2, z_land - tread_th - beam_d/2), (0.06, landing_dim, beam_d), mat=navy_mat)
add_box("Landing_Frame_Y2", (land_x_max - 0.03, (land_y_min + land_y_max)/2, z_land - tread_th - beam_d/2), (0.06, landing_dim, beam_d), mat=navy_mat)

# Landing Structural Columns extending down to Z=0
col_w = 0.10
col_h_land = z_land - tread_th - beam_d
add_box("Landing_Column_1", (land_x_min + col_w/2, land_y_min + col_w/2, col_h_land/2), (col_w, col_w, col_h_land), mat=navy_mat)
add_box("Landing_Column_2", (land_x_max - col_w/2, land_y_min + col_w/2, col_h_land/2), (col_w, col_w, col_h_land), mat=navy_mat)
add_box("Landing_Column_3", (land_x_min + col_w/2, land_y_max - col_w/2, col_h_land/2), (col_w, col_w, col_h_land), mat=navy_mat)
add_box("Landing_Column_4", (land_x_max - col_w/2, land_y_max - col_w/2, col_h_land/2), (col_w, col_w, col_h_land), mat=navy_mat)


# ---------------------------------------------------------
# 3. FLIGHT 2 GEOMETRY (+Y direction) & TOP LANDING SUPPORT
# ---------------------------------------------------------
for j in range(n_steps_2):
    y = f2_y_start + (j + 0.5) * run_d
    z = z_land + (j + 1) * rise_h - tread_th / 2.0
    x = (f2_x_min + f2_x_max) / 2.0
    
    # Tread top slab
    add_box(f"F2_Tread_{j}", (x, y, z), (stair_w, run_d + 0.02, tread_th), mat=tread_mat)
    # Frame casing
    add_box(f"F2_TreadFrame_{j}", (x, y, z - tread_th/2 - 0.01), (stair_w - 0.04, run_d, 0.02), mat=navy_mat)

# Flight 2 Stringers
add_beam_between("F2_Stringer_Outer", (f2_x_max, f2_y_start, z_land), (f2_x_max, f2_y_end, z_top - tread_th), stringer_w, stringer_h, navy_mat)
add_beam_between("F2_Stringer_Inner", (f2_x_min, f2_y_start, z_land), (f2_x_min, f2_y_end, z_top - tread_th), stringer_w, stringer_h, navy_mat)

# Upper Stair Flight Structural Support (Top Exit Landing Anchor & Ground Columns)
top_land_d = 0.60
top_land_y_mid = f2_y_end + top_land_d / 2.0

# Top exit platform slab
add_box("Top_Landing_Slab", 
        ((f2_x_min + f2_x_max)/2, top_land_y_mid, z_top - tread_th/2), 
        (stair_w, top_land_d, tread_th), mat=tread_mat)

# Top exit steel frame beams
add_box("Top_Landing_Frame_Y1", (f2_x_min + 0.03, top_land_y_mid, z_top - tread_th - beam_d/2), (0.06, top_land_d, beam_d), mat=navy_mat)
add_box("Top_Landing_Frame_Y2", (f2_x_max - 0.03, top_land_y_mid, z_top - tread_th - beam_d/2), (0.06, top_land_d, beam_d), mat=navy_mat)
add_box("Top_Landing_Frame_X", ((f2_x_min + f2_x_max)/2, f2_y_end + top_land_d - 0.03, z_top - tread_th - beam_d/2), (stair_w, 0.06, beam_d), mat=navy_mat)

# Top Vertical Support Columns (Extending from Z=0 up to top platform height Z_top)
col_h_top = z_top - tread_th - beam_d
add_box("Top_Support_Column_Outer", (f2_x_max - col_w/2, f2_y_end + top_land_d - col_w/2, col_h_top/2), (col_w, col_w, col_h_top), mat=navy_mat)
add_box("Top_Support_Column_Inner", (f2_x_min + col_w/2, f2_y_end + top_land_d - col_w/2, col_h_top/2), (col_w, col_w, col_h_top), mat=navy_mat)
add_box("Mid_Support_Column_Outer", (f2_x_max - col_w/2, f2_y_end - col_w/2, col_h_top/2), (col_w, col_w, col_h_top), mat=navy_mat)
add_box("Mid_Support_Column_Inner", (f2_x_min + col_w/2, f2_y_end - col_w/2, col_h_top/2), (col_w, col_w, col_h_top), mat=navy_mat)


# ---------------------------------------------------------
# 4. POSTS, HANDRAILS & PRECISELY ALIGNED GLASS PANELS
# ---------------------------------------------------------
def add_handrail(name, p1, p2, mat):
    return add_beam_between(name, p1, p2, 0.04, 0.05, mat)

def add_post(name, loc_xy, z_base, height, mat):
    return add_box(name, (loc_xy[0], loc_xy[1], z_base + height/2.0), (post_size, post_size, height), mat=mat)

# --- Outer Railing Nodes ---
p_f1_start = (0.0, 0.0)
p_f1_end = (f1_length, 0.0)
p_land_corner = (land_x_max, 0.0)
p_land_turn = (land_x_max, land_y_max)
p_f2_end = (land_x_max, f2_y_end)

# Outer Steel Railing Posts
add_post("Post_F1_Start_Outer", p_f1_start, rise_h, rail_h, navy_mat)
add_post("Post_F1_End_Outer", p_f1_end, z_land, rail_h, navy_mat)
add_post("Post_Land_Corner_Outer", p_land_corner, z_land, rail_h, navy_mat)
add_post("Post_Land_Turn_Outer", p_land_turn, z_land, rail_h, navy_mat)
add_post("Post_F2_End_Outer", p_f2_end, z_top, rail_h, navy_mat)

# Outer Steel Handrails
add_handrail("Handrail_F1_Outer", (0.0, 0.0, rise_h + rail_h), (f1_length, 0.0, z_land + rail_h), navy_mat)
add_handrail("Handrail_Land_Outer1", (f1_length, 0.0, z_land + rail_h), (land_x_max, 0.0, z_land + rail_h), navy_mat)
add_handrail("Handrail_Land_Outer2", (land_x_max, 0.0, z_land + rail_h), (land_x_max, land_y_max, z_land + rail_h), navy_mat)
add_handrail("Handrail_F2_Outer", (land_x_max, land_y_max, z_land + rail_h), (land_x_max, f2_y_end, z_top + rail_h), navy_mat)

# --- Inner Well Railing Nodes ---
p_f1_in_start = (0.0, stair_w)
p_f1_in_end = (f1_length, stair_w)
p_f2_in_start = (f2_x_min, land_y_max)
p_f2_in_end = (f2_x_min, f2_y_end)

# Inner Steel Railing Posts
add_post("Post_F1_Start_Inner", p_f1_in_start, rise_h, rail_h, navy_mat)
add_post("Post_F1_End_Inner", p_f1_in_end, z_land, rail_h, navy_mat)
add_post("Post_F2_Start_Inner", p_f2_in_start, z_land, rail_h, navy_mat)
add_post("Post_F2_End_Inner", p_f2_in_end, z_top, rail_h, navy_mat)

# Inner Steel Handrails
add_handrail("Handrail_F1_Inner", (0.0, stair_w, rise_h + rail_h), (f1_length, stair_w, z_land + rail_h), navy_mat)
add_handrail("Handrail_Land_Inner_Turn", (f1_length, stair_w, z_land + rail_h), (f2_x_min, land_y_max, z_land + rail_h), navy_mat)
add_handrail("Handrail_F2_Inner", (f2_x_min, land_y_max, z_land + rail_h), (f2_x_min, f2_y_end, z_top + rail_h), navy_mat)


# --- Brown-Tinted Glass Railing Panels (Aligned precisely with Stringers & Outer Framing) ---
g_gap_b = 0.03  # Flush 3cm bottom gap above stringer top profile
g_gap_t = 0.05  # 5cm gap under handrail top bar

# 1. Glass Panel: Flight 1 Outer
add_glass_panel_4pts(
    "Glass_F1_Outer",
    (0.05, 0.0, rise_h + g_gap_b),
    (f1_length - 0.05, 0.0, z_land + g_gap_b),
    (f1_length - 0.05, 0.0, z_land + rail_h - g_gap_t),
    (0.05, 0.0, rise_h + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)

# 2. Glass Panel: Landing Edge 1 (Along X)
add_glass_panel_4pts(
    "Glass_Landing_Outer1",
    (f1_length + 0.05, 0.0, z_land + g_gap_b),
    (land_x_max - 0.05, 0.0, z_land + g_gap_b),
    (land_x_max - 0.05, 0.0, z_land + rail_h - g_gap_t),
    (f1_length + 0.05, 0.0, z_land + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)

# 3. Glass Panel: Landing Edge 2 (Along Y)
add_glass_panel_4pts(
    "Glass_Landing_Outer2",
    (land_x_max, 0.05, z_land + g_gap_b),
    (land_x_max, land_y_max - 0.05, z_land + g_gap_b),
    (land_x_max, land_y_max - 0.05, z_land + rail_h - g_gap_t),
    (land_x_max, 0.05, z_land + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)

# 4. Glass Panel: Flight 2 Outer (Directly along Upper Flight Outer Stringer)
add_glass_panel_4pts(
    "Glass_F2_Outer",
    (land_x_max, land_y_max + 0.05, z_land + g_gap_b),
    (land_x_max, f2_y_end - 0.05, z_top + g_gap_b),
    (land_x_max, f2_y_end - 0.05, z_top + rail_h - g_gap_t),
    (land_x_max, land_y_max + 0.05, z_land + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)

# 5. Glass Panel: Flight 1 Inner
add_glass_panel_4pts(
    "Glass_F1_Inner",
    (0.05, stair_w, rise_h + g_gap_b),
    (f1_length - 0.05, stair_w, z_land + g_gap_b),
    (f1_length - 0.05, stair_w, z_land + rail_h - g_gap_t),
    (0.05, stair_w, rise_h + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)

# 6. Glass Panel: Landing Inner Corner Turn
add_glass_panel_4pts(
    "Glass_Landing_Inner_Turn",
    (f1_length + 0.02, stair_w + 0.02, z_land + g_gap_b),
    (f2_x_min - 0.02, land_y_max - 0.02, z_land + g_gap_b),
    (f2_x_min - 0.02, land_y_max - 0.02, z_land + rail_h - g_gap_t),
    (f1_length + 0.02, stair_w + 0.02, z_land + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)

# 7. Glass Panel: Flight 2 Inner (Directly along Upper Flight Inner Stringer)
add_glass_panel_4pts(
    "Glass_F2_Inner",
    (f2_x_min, land_y_max + 0.05, z_land + g_gap_b),
    (f2_x_min, f2_y_end - 0.05, z_top + g_gap_b),
    (f2_x_min, f2_y_end - 0.05, z_top + rail_h - g_gap_t),
    (f2_x_min, land_y_max + 0.05, z_land + rail_h - g_gap_t),
    thickness=0.012, mat=glass_mat
)


# ---------------------------------------------------------
# 5. MOUNTING CLAMPS / HARDWARE DETAILS (Stringer & Frame Anchors)
# ---------------------------------------------------------
clamp_specs = [
    # Flight 1 Outer Clamps
    ((0.45, 0.0, rise_h + 0.45 * (z_land - rise_h)/f1_length + g_gap_b), (0.04, 0.05, 0.04)),
    ((1.0, 0.0, rise_h + 1.0 * (z_land - rise_h)/f1_length + g_gap_b), (0.04, 0.05, 0.04)),
    ((1.55, 0.0, rise_h + 1.55 * (z_land - rise_h)/f1_length + g_gap_b), (0.04, 0.05, 0.04)),
    
    # Landing Outer Edge 1 Clamps
    ((f1_length + 0.35, 0.0, z_land + g_gap_b), (0.04, 0.05, 0.04)),
    ((land_x_max - 0.35, 0.0, z_land + g_gap_b), (0.04, 0.05, 0.04)),
    
    # Landing Outer Edge 2 Clamps
    ((land_x_max, 0.35, z_land + g_gap_b), (0.05, 0.04, 0.04)),
    ((land_x_max, land_y_max - 0.35, z_land + g_gap_b), (0.05, 0.04, 0.04)),
    
    # Flight 2 Outer Clamps
    ((land_x_max, land_y_max + 0.45, z_land + 0.45 * (z_top - z_land)/(n_steps_2 * run_d) + g_gap_b), (0.05, 0.04, 0.04)),
    ((land_x_max, land_y_max + 1.0, z_land + 1.0 * (z_top - z_land)/(n_steps_2 * run_d) + g_gap_b), (0.05, 0.04, 0.04)),
    ((land_x_max, land_y_max + 1.55, z_land + 1.55 * (z_top - z_land)/(n_steps_2 * run_d) + g_gap_b), (0.05, 0.04, 0.04)),
    
    # Flight 1 Inner Clamps
    ((0.45, stair_w, rise_h + 0.45 * (z_land - rise_h)/f1_length + g_gap_b), (0.04, 0.05, 0.04)),
    ((1.0, stair_w, rise_h + 1.0 * (z_land - rise_h)/f1_length + g_gap_b), (0.04, 0.05, 0.04)),
    ((1.55, stair_w, rise_h + 1.55 * (z_land - rise_h)/f1_length + g_gap_b), (0.04, 0.05, 0.04)),
    
    # Flight 2 Inner Clamps
    ((f2_x_min, land_y_max + 0.45, z_land + 0.45 * (z_top - z_land)/(n_steps_2 * run_d) + g_gap_b), (0.05, 0.04, 0.04)),
    ((f2_x_min, land_y_max + 1.0, z_land + 1.0 * (z_top - z_land)/(n_steps_2 * run_d) + g_gap_b), (0.05, 0.04, 0.04)),
    ((f2_x_min, land_y_max + 1.55, z_land + 1.55 * (z_top - z_land)/(n_steps_2 * run_d) + g_gap_b), (0.05, 0.04, 0.04)),
]

for idx, (pos, size) in enumerate(clamp_specs):
    add_glass_clamp(f"Glass_Clamp_{idx}", pos, size=size, mat=accent_mat)

# Select all objects to ensure active selection in scene
bpy.ops.object.select_all(action='SELECT')