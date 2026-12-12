import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# -----------------------------------------------------------------------------
# 1. Clear Default Scene
# -----------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# -----------------------------------------------------------------------------
# 2. Materials Setup
# -----------------------------------------------------------------------------
def build_materials():
    # Structural Metal: Dark Navy / Purple
    mat_frame = bpy.data.materials.new(name="Dark_Navy_Purple_Steel")
    mat_frame.use_nodes = True
    nodes_f = mat_frame.node_tree.nodes
    bsdf_f = nodes_f.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs['Base Color'].default_value = (0.05, 0.04, 0.14, 1.0)
        bsdf_f.inputs['Metallic'].default_value = 0.85
        bsdf_f.inputs['Roughness'].default_value = 0.25

    # Balustrade Glass: Semi-transparent Brownish-tinted
    mat_glass = bpy.data.materials.new(name="Brown_Tinted_Glass")
    mat_glass.use_nodes = True
    nodes_g = mat_glass.node_tree.nodes
    bsdf_g = nodes_g.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.42, 0.28, 0.16, 1.0)
        if 'Transmission Weight' in bsdf_g.inputs:
            bsdf_g.inputs['Transmission Weight'].default_value = 0.88
        elif 'Transmission' in bsdf_g.inputs:
            bsdf_g.inputs['Transmission'].default_value = 0.88
        bsdf_g.inputs['Roughness'].default_value = 0.04
        bsdf_g.inputs['IOR'].default_value = 1.52
        if 'Alpha' in bsdf_g.inputs:
            bsdf_g.inputs['Alpha'].default_value = 0.65

    # Stair Treads Material: Dark Architectural Composite / Hardwood
    mat_tread = bpy.data.materials.new(name="Stair_Tread_Dark")
    mat_tread.use_nodes = True
    nodes_t = mat_tread.node_tree.nodes
    bsdf_t = nodes_t.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.12, 0.10, 0.11, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.35

    return mat_frame, mat_glass, mat_tread

mat_frame, mat_glass, mat_tread = build_materials()

# Root Empty for Organization
root_obj = bpy.data.objects.new("U_Staircase_Assembly", None)
bpy.context.collection.objects.link(root_obj)

# -----------------------------------------------------------------------------
# 3. Geometry Construction Helpers
# -----------------------------------------------------------------------------
def create_box(name, size, location, rotation=(0, 0, 0), material=None, parent=root_obj):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(size[0], 4, (1, 0, 0)) @ \
                Matrix.Scale(size[1], 4, (0, 1, 0)) @ \
                Matrix.Scale(size[2], 4, (0, 0, 1))
    bm.transform(scale_mat)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    obj.rotation_euler = rotation
    if material:
        obj.data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj

def create_beam(name, p1, p2, width, height, material=None, parent=root_obj):
    p1, p2 = Vector(p1), Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return None
    mid = (p1 + p2) / 2.0
    direction = vec.normalized()
    rot_quat = Vector((0, 1, 0)).rotation_difference(direction)
    
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(width, 4, (1, 0, 0)) @ \
                Matrix.Scale(length, 4, (0, 1, 0)) @ \
                Matrix.Scale(height, 4, (0, 0, 1))
    bm.transform(scale_mat)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = mid
    obj.rotation_euler = rot_quat.to_euler()
    if material:
        obj.data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj

def create_panel_3d(name, p1_bot, p2_bot, height_vec, thickness, material=None, parent=root_obj):
    p1 = Vector(p1_bot)
    p2 = Vector(p2_bot)
    h_vec = Vector(height_vec)
    
    dir_vec = p2 - p1
    dir_horiz = Vector((dir_vec.x, dir_vec.y, 0.0))
    if dir_horiz.length < 1e-5:
        normal = Vector((1, 0, 0))
    else:
        normal = Vector((-dir_horiz.y, dir_horiz.x, 0.0)).normalized()
        
    half_t = thickness / 2.0
    p1_f, p1_b = p1 + normal * half_t, p1 - normal * half_t
    p2_f, p2_b = p2 + normal * half_t, p2 - normal * half_t
    
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()
    
    v1 = bm.verts.new(p1_f)
    v2 = bm.verts.new(p2_f)
    v3 = bm.verts.new(p2_f + h_vec)
    v4 = bm.verts.new(p1_f + h_vec)
    
    v5 = bm.verts.new(p1_b)
    v6 = bm.verts.new(p2_b)
    v7 = bm.verts.new(p2_b + h_vec)
    v8 = bm.verts.new(p1_b + h_vec)
    
    bm.faces.new((v1, v2, v3, v4))
    bm.faces.new((v8, v7, v6, v5))
    bm.faces.new((v5, v1, v4, v8))
    bm.faces.new((v2, v6, v7, v3))
    bm.faces.new((v4, v3, v7, v8))
    bm.faces.new((v1, v5, v6, v2))
    
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    if material:
        obj.data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj

def create_glass_mounting_clamp(location, axis='X', parent=root_obj):
    clamp_size = (0.04, 0.04, 0.03)
    return create_box("Glass_Clamp", clamp_size, location, material=mat_frame, parent=parent)

# -----------------------------------------------------------------------------
# 4. Staircase Layout Dimensions
# -----------------------------------------------------------------------------
flight_w = 1.1       # Width of each stair flight
well_gap = 0.2       # Gap between flights
n_steps = 10         # Steps per flight
tread_d = 0.28       # Depth of each step
riser_h = 0.16       # Height of each step
landing_d = 1.30     # Intermediate landing depth
tread_thick = 0.04   # Wood/composite tread thickness

total_w = flight_w * 2 + well_gap # 2.4m
x_left_ctr = -(well_gap / 2.0 + flight_w / 2.0)   # -0.65m
x_right_ctr = +(well_gap / 2.0 + flight_w / 2.0)  # +0.65m

run_length = n_steps * tread_d                    # 2.8m
rise_height = n_steps * riser_h                   # 1.6m
top_height = rise_height * 2.0                    # 3.2m

landing_y1 = run_length                           # 2.8m
landing_y2 = run_length + landing_d              # 4.1m

def z_lower(y):
    """Height along lower flight tread baseline (0.0 to rise_height)."""
    return (y / run_length) * rise_height

def z_upper(y):
    """Height along upper flight tread baseline (rise_height to top_height)."""
    return rise_height + ((run_length - y) / run_length) * rise_height

# -----------------------------------------------------------------------------
# 5. Structural Metal Support Beams & Columns
# -----------------------------------------------------------------------------
# A. Intermediate Landing Columns (4 Corner Support Columns)
column_positions = [
    (-total_w/2.0 + 0.05, landing_y1 + 0.05),
    ( total_w/2.0 - 0.05, landing_y1 + 0.05),
    (-total_w/2.0 + 0.05, landing_y2 - 0.05),
    ( total_w/2.0 - 0.05, landing_y2 - 0.05)
]

for col_x, col_y in column_positions:
    create_box(
        "Landing_Column",
        size=(0.08, 0.08, rise_height - 0.08),
        location=(col_x, col_y, (rise_height - 0.08) / 2.0),
        material=mat_frame
    )

# Intermediate Landing Structural Steel Frame
landing_frame_z = rise_height - 0.08
create_beam("Landing_Frame_L", (-total_w/2.0 + 0.04, landing_y1, landing_frame_z), (-total_w/2.0 + 0.04, landing_y2, landing_frame_z), 0.08, 0.16, mat_frame)
create_beam("Landing_Frame_R", ( total_w/2.0 - 0.04, landing_y1, landing_frame_z), ( total_w/2.0 - 0.04, landing_y2, landing_frame_z), 0.08, 0.16, mat_frame)
create_beam("Landing_Frame_B", (-total_w/2.0, landing_y2 - 0.04, landing_frame_z), ( total_w/2.0, landing_y2 - 0.04, landing_frame_z), 0.08, 0.16, mat_frame)
create_beam("Landing_Frame_F_Well", (-well_gap/2.0, landing_y1 + 0.04, landing_frame_z), (well_gap/2.0, landing_y1 + 0.04, landing_frame_z), 0.08, 0.16, mat_frame)

# B. Upper Flight Top Platform & Structural Support Posts (Fixes Issue 2)
top_platform_d = 0.50
top_platform_y = -top_platform_d
top_frame_z = top_height - 0.08

# Top Landing Structural Frame
create_beam("Top_Frame_Outer", (total_w/2.0 - 0.04, 0.0, top_frame_z), (total_w/2.0 - 0.04, top_platform_y, top_frame_z), 0.08, 0.16, mat_frame)
create_beam("Top_Frame_Inner", (well_gap/2.0 + 0.04, 0.0, top_frame_z), (well_gap/2.0 + 0.04, top_platform_y, top_frame_z), 0.08, 0.16, mat_frame)
create_beam("Top_Frame_Header", (well_gap/2.0, top_platform_y + 0.04, top_frame_z), (total_w/2.0, top_platform_y + 0.04, top_frame_z), 0.08, 0.16, mat_frame)

# Vertical Support Columns under Top Landing
top_columns = [
    (well_gap/2.0 + 0.05, top_platform_y + 0.05),
    (total_w/2.0 - 0.05, top_platform_y + 0.05),
]

for col_x, col_y in top_columns:
    create_box(
        "Top_Landing_Column",
        size=(0.08, 0.08, top_height - 0.08),
        location=(col_x, col_y, (top_height - 0.08) / 2.0),
        material=mat_frame
    )

# C. Inclined Structural Stringers (Side Support Beams)
# Lower Flight Stringers
create_beam("Stringer_Lower_Outer", (-total_w/2.0 + 0.03, 0.0, 0.0), (-total_w/2.0 + 0.03, run_length, rise_height - 0.08), 0.06, 0.22, mat_frame)
create_beam("Stringer_Lower_Inner", (-well_gap/2.0 - 0.03, 0.0, 0.0), (-well_gap/2.0 - 0.03, run_length, rise_height - 0.08), 0.06, 0.22, mat_frame)

# Upper Flight Stringers (Extending cleanly into top platform framing)
create_beam("Stringer_Upper_Inner", ( well_gap/2.0 + 0.03, run_length, rise_height - 0.08), ( well_gap/2.0 + 0.03, top_platform_y, top_height - 0.08), 0.06, 0.22, mat_frame)
create_beam("Stringer_Upper_Outer", ( total_w/2.0 - 0.03, run_length, rise_height - 0.08), ( total_w/2.0 - 0.03, top_platform_y, top_height - 0.08), 0.06, 0.22, mat_frame)

# Base Mounting Plates at Ground Level
create_box("Base_Plate_Lower_Outer", (0.12, 0.12, 0.02), (-total_w/2.0 + 0.03, 0.0, 0.01), material=mat_frame)
create_box("Base_Plate_Lower_Inner", (0.12, 0.12, 0.02), (-well_gap/2.0 - 0.03, 0.0, 0.01), material=mat_frame)

# -----------------------------------------------------------------------------
# 6. Stair Treads & Landing Platforms
# -----------------------------------------------------------------------------
# Intermediate Landing Slab
create_box(
    "Landing_Slab",
    size=(total_w, landing_d, tread_thick),
    location=(0.0, landing_y1 + landing_d / 2.0, rise_height - tread_thick / 2.0),
    material=mat_tread
)

# Top Landing Platform Slab
create_box(
    "Top_Landing_Slab",
    size=(flight_w + 0.08, top_platform_d, tread_thick),
    location=(x_right_ctr, top_platform_y / 2.0, top_height - tread_thick / 2.0),
    material=mat_tread
)

# Treads for Lower Flight
for i in range(n_steps):
    y_c = i * tread_d + tread_d / 2.0
    z_top = (i + 1) * riser_h
    # Tread plate
    create_box(
        f"Tread_Lower_{i+1}",
        size=(flight_w, tread_d + 0.02, tread_thick),
        location=(x_left_ctr, y_c, z_top - tread_thick / 2.0),
        material=mat_tread
    )
    # Under-tread structural bracket
    create_box(
        f"Bracket_Lower_{i+1}",
        size=(flight_w - 0.04, tread_d * 0.6, 0.02),
        location=(x_left_ctr, y_c, z_top - tread_thick - 0.01),
        material=mat_frame
    )

# Treads for Upper Flight
for i in range(n_steps):
    y_c = run_length - (i * tread_d + tread_d / 2.0)
    z_top = rise_height + (i + 1) * riser_h
    # Tread plate
    create_box(
        f"Tread_Upper_{i+1}",
        size=(flight_w, tread_d + 0.02, tread_thick),
        location=(x_right_ctr, y_c, z_top - tread_thick / 2.0),
        material=mat_tread
    )
    # Under-tread structural bracket
    create_box(
        f"Bracket_Upper_{i+1}",
        size=(flight_w - 0.04, tread_d * 0.6, 0.02),
        location=(x_right_ctr, y_c, z_top - tread_thick - 0.01),
        material=mat_frame
    )

# -----------------------------------------------------------------------------
# 7. Perimeter Glass Balustrades & Continuous Handrails (Fixes Issue 1)
# -----------------------------------------------------------------------------
# Unobstructed Walking Path Design:
# The glass balustrade panels enclose only the outer perimeter walls and the middle well gap.
# The entries from Lower Flight -> Intermediate Landing and Intermediate Landing -> Upper Flight are 100% open.

glass_h = 1.00       # Height of glass balustrade panels
glass_thick = 0.015  # 15mm tempered glass thickness
base_shoe_h = 0.07   # Base shoe channel height
base_shoe_w = 0.04   # Base shoe channel width
rail_w = 0.04        # Top handrail width
rail_h = 0.04        # Top handrail height

def build_balustrade_segment(name, p1_base, p2_base):
    """Generates base shoe, glass panel, clamps, and top handrail cap."""
    h_vec = Vector((0, 0, glass_h))
    
    # Base Shoe (Metal Channel)
    create_panel_3d(f"{name}_BaseShoe", p1_base, p2_base, Vector((0, 0, base_shoe_h)), base_shoe_w, mat_frame)
    
    # Tinted Glass Panel
    p1_g = Vector(p1_base) + Vector((0, 0, base_shoe_h * 0.4))
    p2_g = Vector(p2_base) + Vector((0, 0, base_shoe_h * 0.4))
    create_panel_3d(f"{name}_Glass", p1_g, p2_g, h_vec, glass_thick, mat_glass)
    
    # Glass Mounting Clamp
    mid_p = (Vector(p1_base) + Vector(p2_base)) / 2.0
    dir_v = Vector(p2_base) - Vector(p1_base)
    axis_clamp = 'Y' if abs(dir_v.x) > abs(dir_v.y) else 'X'
    create_glass_mounting_clamp(mid_p + Vector((0, 0, base_shoe_h / 2.0)), axis=axis_clamp)
    
    # Top Capping Handrail
    p1_top = Vector(p1_base) + h_vec
    p2_top = Vector(p2_base) + h_vec
    create_beam(f"{name}_Handrail", p1_top, p2_top, rail_w, rail_h, mat_frame)

# --- A. LOWER FLIGHT OUTER BALUSTRADE ---
x_lo = -total_w / 2.0 - 0.02
panel_y_splits_lower = [(0.05, 0.92), (0.94, 1.84), (1.86, 2.75)]
for idx, (y_a, y_b) in enumerate(panel_y_splits_lower):
    p1 = (x_lo, y_a, z_lower(y_a))
    p2 = (x_lo, y_b, z_lower(y_b))
    build_balustrade_segment(f"Balustrade_LowerOuter_{idx+1}", p1, p2)

# --- B. LANDING LEFT OUTER BALUSTRADE ---
x_ll = -total_w / 2.0 - 0.02
panel_y_splits_land = [(2.82, 3.44), (3.46, 4.08)]
for idx, (y_a, y_b) in enumerate(panel_y_splits_land):
    p1 = (x_ll, y_a, rise_height)
    p2 = (x_ll, y_b, rise_height)
    build_balustrade_segment(f"Balustrade_LandingLeft_{idx+1}", p1, p2)

# --- C. LANDING BACK BALUSTRADE ---
y_lb = landing_y2 + 0.02
panel_x_splits_back = [(-total_w/2.0 + 0.03, -0.42), (-0.40, 0.40), (0.42, total_w/2.0 - 0.03)]
for idx, (x_a, x_b) in enumerate(panel_x_splits_back):
    p1 = (x_a, y_lb, rise_height)
    p2 = (x_b, y_lb, rise_height)
    build_balustrade_segment(f"Balustrade_LandingBack_{idx+1}", p1, p2)

# --- D. LANDING RIGHT OUTER BALUSTRADE ---
x_lr = total_w / 2.0 + 0.02
for idx, (y_a, y_b) in enumerate(panel_y_splits_land):
    p1 = (x_lr, y_b, rise_height)
    p2 = (x_lr, y_a, rise_height)
    build_balustrade_segment(f"Balustrade_LandingRight_{idx+1}", p1, p2)

# --- E. UPPER FLIGHT OUTER BALUSTRADE ---
x_uo = total_w / 2.0 + 0.02
panel_y_splits_upper = [(2.75, 1.86), (1.84, 0.94), (0.92, -0.20)]
for idx, (y_a, y_b) in enumerate(panel_y_splits_upper):
    p1 = (x_uo, y_a, z_upper(y_a))
    p2 = (x_uo, y_b, z_upper(y_b))
    build_balustrade_segment(f"Balustrade_UpperOuter_{idx+1}", p1, p2)

# --- F. INNER WELL BALUSTRADES (ENCLOSING MIDDLE GAP ONLY) ---
x_li = -well_gap / 2.0 + 0.02
for idx, (y_a, y_b) in enumerate(panel_y_splits_lower):
    p1 = (x_li, y_a, z_lower(y_a))
    p2 = (x_li, y_b, z_lower(y_b))
    build_balustrade_segment(f"Balustrade_LowerInner_{idx+1}", p1, p2)

# Transverse inner panel strictly across the middle well gap (landing front edge)
p1_gap = (-well_gap / 2.0 + 0.02, landing_y1 - 0.02, rise_height)
p2_gap = ( well_gap / 2.0 - 0.02, landing_y1 - 0.02, rise_height)
build_balustrade_segment("Balustrade_InnerGap", p1_gap, p2_gap)

x_ui = well_gap / 2.0 - 0.02
for idx, (y_a, y_b) in enumerate(panel_y_splits_upper):
    p1 = (x_ui, y_a, z_upper(y_a))
    p2 = (x_ui, y_b, z_upper(y_b))
    build_balustrade_segment(f"Balustrade_UpperInner_{idx+1}", p1, p2)

# -----------------------------------------------------------------------------
# 8. Handrail Corner Connectors & Posts (Continuous Seamless Railing Frame)
# -----------------------------------------------------------------------------
corner_posts_data = [
    # Outer left corner post
    (-total_w/2.0 - 0.02, landing_y2 + 0.02, rise_height + glass_h / 2.0),
    # Outer right corner post
    ( total_w/2.0 + 0.02, landing_y2 + 0.02, rise_height + glass_h / 2.0),
    # Top landing outer post
    ( total_w/2.0 + 0.02, top_platform_y - 0.02, top_height + glass_h / 2.0),
    # Top landing inner post
    ( well_gap/2.0 - 0.02, top_platform_y - 0.02, top_height + glass_h / 2.0),
]

for idx, loc in enumerate(corner_posts_data):
    create_box(f"Balustrade_Corner_Post_{idx+1}", size=(0.04, 0.04, glass_h), location=loc, material=mat_frame)

# Handrail transition elbows
elbow_locations = [
    (-total_w/2.0 - 0.02, landing_y1, rise_height + glass_h + rail_h/2.0),
    (-total_w/2.0 - 0.02, landing_y2 + 0.02, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, landing_y2 + 0.02, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, landing_y1, rise_height + glass_h + rail_h/2.0),
    (-well_gap/2.0 + 0.02, landing_y1 - 0.02, rise_height + glass_h + rail_h/2.0),
    ( well_gap/2.0 - 0.02, landing_y1 - 0.02, rise_height + glass_h + rail_h/2.0),
]

for idx, loc in enumerate(elbow_locations):
    create_box(f"Handrail_Elbow_{idx+1}", size=(rail_w, rail_w, rail_h), location=loc, material=mat_frame)
