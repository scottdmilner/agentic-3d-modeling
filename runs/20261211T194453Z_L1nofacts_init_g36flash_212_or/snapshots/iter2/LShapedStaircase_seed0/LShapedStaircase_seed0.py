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

# Helper Primitive Builders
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

def add_glass_panel(name, p_start_base, p_end_base, height, thickness=0.012, mat=None):
    """
    Creates a solid vertical glass railing panel standing UP (+Z direction) 
    from a base baseline defined by p_start_base to p_end_base.
    Guarantees panel geometry sits strictly above step framing / landing floor.
    """
    p0 = Vector(p_start_base)
    p1 = Vector(p_end_base)
    p2 = Vector((p1.x, p1.y, p1.z + height))
    p3 = Vector((p0.x, p0.y, p0.z + height))
    
    v_h = p1 - p0
    if v_h.length < 1e-6:
        return None
    v_h_dir = v_h.normalized()
    
    # Perpendicular horizontal vector for panel thickness
    normal = Vector((-v_h_dir.y, v_h_dir.x, 0)).normalized()
    t_vec = normal * thickness
    
    verts = [
        p0, p1, p2, p3,
        p0 + t_vec, p1 + t_vec, p2 + t_vec, p3 + t_vec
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

def add_glass_clamp(loc, mat):
    return add_box("Glass_Clamp", loc, (0.04, 0.05, 0.04), mat=mat)

# Main Assembly Parameters
stair_w = 1.10       # Width of staircase flights
run_d = 0.28        # Step run depth
rise_h = 0.18       # Step riser height
tread_th = 0.04     # Tread slab thickness
n_steps = 6         # Steps per flight

landing_dim = 1.10  # Square landing platform size matching stair width
post_size = 0.05    # Railing post square width
rail_h = 0.95       # Height of handrails above tread/landing base line

# Key Dimensions
f1_length = n_steps * run_d                  # 1.68m
z_land = n_steps * rise_h                    # 1.08m (landing height)
f2_length = n_steps * run_d                  # 1.68m
z_top = z_land + n_steps * rise_h            # 2.16m (top height)

# Landing Coordinates
x_land_min = f1_length
x_land_max = f1_length + landing_dim
y_land_min = 0.0
y_land_max = landing_dim

# ---------------------------------------------------------
# 1. FLIGHT 1 (+X direction ascending)
# ---------------------------------------------------------
for i in range(n_steps):
    x = (i + 0.5) * run_d
    z = (i + 1) * rise_h - tread_th / 2.0
    y = stair_w / 2.0
    
    # Tread surface slab
    add_box(f"F1_Tread_{i}", (x, y, z), (run_d + 0.02, stair_w, tread_th), mat=tread_mat)
    # Under-tread navy steel support casing
    add_box(f"F1_TreadFrame_{i}", (x, y, z - tread_th/2.0 - 0.01), (run_d, stair_w - 0.04, 0.02), mat=navy_mat)

# Flight 1 Steel Stringers
stringer_w, stringer_h = 0.06, 0.18
add_beam_between("F1_Stringer_Outer", (0, 0.04, 0.08), (f1_length, 0.04, z_land - 0.08), stringer_w, stringer_h, navy_mat)
add_beam_between("F1_Stringer_Inner", (0, stair_w - 0.04, 0.08), (f1_length, stair_w - 0.04, z_land - 0.08), stringer_w, stringer_h, navy_mat)

# ---------------------------------------------------------
# 2. LANDING PLATFORM (Mid-level)
# ---------------------------------------------------------
land_center_x = (x_land_min + x_land_max) / 2.0
land_center_y = (y_land_min + y_land_max) / 2.0

# Landing top tread platform slab
add_box("Landing_Slab", (land_center_x, land_center_y, z_land - tread_th/2.0), (landing_dim, landing_dim, tread_th), mat=tread_mat)

# Steel framing underneath landing slab
beam_depth = 0.14
add_box("Landing_Frame_X1", (land_center_x, y_land_min + 0.03, z_land - tread_th - beam_depth/2.0), (landing_dim, 0.06, beam_depth), mat=navy_mat)
add_box("Landing_Frame_X2", (land_center_x, y_land_max - 0.03, z_land - tread_th - beam_depth/2.0), (landing_dim, 0.06, beam_depth), mat=navy_mat)
add_box("Landing_Frame_Y1", (x_land_min + 0.03, land_center_y, z_land - tread_th - beam_depth/2.0), (0.06, landing_dim, beam_depth), mat=navy_mat)
add_box("Landing_Frame_Y2", (x_land_max - 0.03, land_center_y, z_land - tread_th - beam_depth/2.0), (0.06, landing_dim, beam_depth), mat=navy_mat)

# Structural Navy Support Columns Under Landing
col_w = 0.09
col_h = z_land - tread_th - beam_depth
add_box("Landing_Column_1", (x_land_max - col_w/2.0, y_land_min + col_w/2.0, col_h/2.0), (col_w, col_w, col_h), mat=navy_mat)
add_box("Landing_Column_2", (x_land_max - col_w/2.0, y_land_max - col_w/2.0, col_h/2.0), (col_w, col_w, col_h), mat=navy_mat)
add_box("Landing_Column_3", (x_land_min + col_w/2.0, y_land_max - col_w/2.0, col_h/2.0), (col_w, col_w, col_h), mat=navy_mat)

# ---------------------------------------------------------
# 3. FLIGHT 2 (+Y direction ascending from landing)
# ---------------------------------------------------------
f2_x_center = (x_land_min + x_land_max) / 2.0

for j in range(n_steps):
    y = y_land_max + (j + 0.5) * run_d
    z = z_land + (j + 1) * rise_h - tread_th / 2.0
    x = f2_x_center
    
    # Tread surface slab
    add_box(f"F2_Tread_{j}", (x, y, z), (stair_w, run_d + 0.02, tread_th), mat=tread_mat)
    # Frame casing
    add_box(f"F2_TreadFrame_{j}", (x, y, z - tread_th/2.0 - 0.01), (stair_w - 0.04, run_d, 0.02), mat=navy_mat)

# Flight 2 Steel Stringers
y_f2_end = y_land_max + f2_length
add_beam_between("F2_Stringer_Outer", (x_land_max - 0.04, y_land_max, z_land + 0.08), (x_land_max - 0.04, y_f2_end, z_top - 0.08), stringer_w, stringer_h, navy_mat)
add_beam_between("F2_Stringer_Inner", (x_land_min + 0.04, y_land_max, z_land + 0.08), (x_land_min + 0.04, y_f2_end, z_top - 0.08), stringer_w, stringer_h, navy_mat)

# ---------------------------------------------------------
# 4. RAILINGS & GLASS PANELS (All open sides)
# ---------------------------------------------------------
def add_post(name, loc_xy, z_base, height, mat):
    return add_box(name, (loc_xy[0], loc_xy[1], z_base + height/2.0), (post_size, post_size, height), mat=mat)

def add_handrail(name, p1, p2, mat):
    return add_beam_between(name, p1, p2, 0.04, 0.06, mat)

# Structural Railing Posts
posts_def = [
    # Flight 1 Outer
    ("Post_F1_Start_Out", (0.0, 0.0), rise_h),
    ("Post_Land_SouthWest", (f1_length, 0.0), z_land),
    # Landing Outer Edge
    ("Post_Land_SouthEast", (x_land_max, 0.0), z_land),
    ("Post_Land_EastMid", (x_land_max, y_land_max), z_land),
    # Flight 2 Outer
    ("Post_F2_Top_Out", (x_land_max, y_f2_end), z_top),
    # Flight 1 Inner
    ("Post_F1_Start_In", (0.0, stair_w), rise_h),
    ("Post_Land_InnerCorner", (f1_length, stair_w), z_land),
    # Flight 2 Inner
    ("Post_F2_Top_In", (x_land_min, y_f2_end), z_top)
]

for name, xy, z_b in posts_def:
    add_post(name, xy, z_b, rail_h, navy_mat)

# Top Steel Handrails
handrails_def = [
    ("Handrail_F1_Out", (0.0, 0.0, rise_h + rail_h), (f1_length, 0.0, z_land + rail_h)),
    ("Handrail_Land_South", (f1_length, 0.0, z_land + rail_h), (x_land_max, 0.0, z_land + rail_h)),
    ("Handrail_Land_East", (x_land_max, 0.0, z_land + rail_h), (x_land_max, y_land_max, z_land + rail_h)),
    ("Handrail_F2_Out", (x_land_max, y_land_max, z_land + rail_h), (x_land_max, y_f2_end, z_top + rail_h)),
    ("Handrail_F1_In", (0.0, stair_w, rise_h + rail_h), (f1_length, stair_w, z_land + rail_h)),
    ("Handrail_F2_In", (x_land_min, y_land_max, z_land + rail_h), (x_land_min, y_f2_end, z_top + rail_h))
]

for name, p1, p2 in handrails_def:
    add_handrail(name, p1, p2, navy_mat)

# Semi-Transparent Brown Tinted Glass Panels (Positioned strictly above step/floor framing)
glass_clearance = 0.10   # Bottom gap above step line
panel_h = 0.76          # Glass sheet vertical height

glass_panels_def = [
    # Flight 1 Outer Glass
    ("Glass_F1_Outer", (0.05, 0.0, rise_h + glass_clearance), (f1_length - 0.05, 0.0, z_land + glass_clearance)),
    # Landing South Glass
    ("Glass_Land_South", (f1_length + 0.05, 0.0, z_land + glass_clearance), (x_land_max - 0.05, 0.0, z_land + glass_clearance)),
    # Landing East Glass
    ("Glass_Land_East", (x_land_max, 0.05, z_land + glass_clearance), (x_land_max, y_land_max - 0.05, z_land + glass_clearance)),
    # Flight 2 Outer Glass
    ("Glass_F2_Outer", (x_land_max, y_land_max + 0.05, z_land + glass_clearance), (x_land_max, y_f2_end - 0.05, z_top + glass_clearance)),
    # Flight 1 Inner Glass
    ("Glass_F1_Inner", (0.05, stair_w, rise_h + glass_clearance), (f1_length - 0.05, stair_w, z_land + glass_clearance)),
    # Flight 2 Inner Glass
    ("Glass_F2_Inner", (x_land_min, y_land_max + 0.05, z_land + glass_clearance), (x_land_min, y_f2_end - 0.05, z_top + glass_clearance))
]

for name, p_start, p_end in glass_panels_def:
    add_glass_panel(name, p_start, p_end, height=panel_h, thickness=0.012, mat=glass_mat)

# ---------------------------------------------------------
# 5. HARDWARE CLAMPS (Accent Details)
# ---------------------------------------------------------
clamp_locs = [
    # Flight 1 Outer
    (0.15, 0.0, rise_h + 0.22),
    (f1_length - 0.15, 0.0, z_land + 0.22),
    # Landing South
    (f1_length + 0.15, 0.0, z_land + 0.22),
    (x_land_max - 0.15, 0.0, z_land + 0.22),
    # Landing East
    (x_land_max, 0.15, z_land + 0.22),
    (x_land_max, y_land_max - 0.15, z_land + 0.22),
    # Flight 2 Outer
    (x_land_max, y_land_max + 0.15, z_land + 0.22),
    (x_land_max, y_f2_end - 0.15, z_top + 0.22),
    # Flight 1 Inner
    (0.15, stair_w, rise_h + 0.22),
    (f1_length - 0.15, stair_w, z_land + 0.22),
    # Flight 2 Inner
    (x_land_min, y_land_max + 0.15, z_land + 0.22),
    (x_land_min, y_f2_end - 0.15, z_top + 0.22)
]

for loc in clamp_locs:
    add_glass_clamp(loc, accent_mat)

# Ensure final selection state of generated objects
bpy.ops.object.select_all(action='SELECT')