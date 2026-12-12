import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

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

# Initialize BMesh structures
bm_frame = bmesh.new()
bm_glass = bmesh.new()
bm_tread = bmesh.new()

# -----------------------------------------------------------------------------
# 3. Parametric Quad-Primitive Builders
# -----------------------------------------------------------------------------
def add_cube_to_bm(bm, size, location=(0, 0, 0), rotation=(0, 0, 0)):
    """Adds a box centered at location with clean, explicit quad topology."""
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    
    local_verts = [
        Vector((-dx, -dy, -dz)),
        Vector(( dx, -dy, -dz)),
        Vector(( dx,  dy, -dz)),
        Vector((-dx,  dy, -dz)),
        Vector((-dx, -dy,  dz)),
        Vector(( dx, -dy,  dz)),
        Vector(( dx,  dy,  dz)),
        Vector((-dx,  dy,  dz)),
    ]
    
    R = Euler(rotation).to_matrix().to_4x4()
    T = Matrix.Translation(location)
    M = T @ R
    
    wv = [bm.verts.new(M @ v) for v in local_verts]
    
    bm.faces.new((wv[3], wv[2], wv[1], wv[0]))  # Bottom -Z
    bm.faces.new((wv[4], wv[5], wv[6], wv[7]))  # Top +Z
    bm.faces.new((wv[0], wv[1], wv[5], wv[4]))  # Front -Y
    bm.faces.new((wv[2], wv[6], wv[7], wv[3]))  # Back +Y
    bm.faces.new((wv[0], wv[4], wv[7], wv[3]))  # Left -X
    bm.faces.new((wv[1], wv[2], wv[6], wv[5]))  # Right +X

def add_beam_to_bm(bm, p1, p2, width, height):
    """Adds an oriented beam between p1 and p2 with exact quad geometry."""
    p1, p2 = Vector(p1), Vector(p2)
    dir_vec = p2 - p1
    length = dir_vec.length
    if length < 1e-6:
        return
    
    mid = (p1 + p2) / 2.0
    v_y = dir_vec / length
    
    if abs(v_y.z) > 0.99:
        v_x = Vector((1, 0, 0))
    else:
        v_x = Vector((-v_y.y, v_y.x, 0.0)).normalized()
    v_z = v_x.cross(v_y).normalized()
    
    hw = width / 2.0
    hl = length / 2.0
    hh = height / 2.0
    
    def local_to_world(lx, ly, lz):
        return mid + lx * v_x + ly * v_y + lz * v_z
    
    wv = [
        bm.verts.new(local_to_world(-hw, -hl, -hh)),
        bm.verts.new(local_to_world( hw, -hl, -hh)),
        bm.verts.new(local_to_world( hw,  hl, -hh)),
        bm.verts.new(local_to_world(-hw,  hl, -hh)),
        bm.verts.new(local_to_world(-hw, -hl,  hh)),
        bm.verts.new(local_to_world( hw, -hl,  hh)),
        bm.verts.new(local_to_world( hw,  hl,  hh)),
        bm.verts.new(local_to_world(-hw,  hl,  hh)),
    ]
    
    bm.faces.new((wv[3], wv[2], wv[1], wv[0]))  # Bottom
    bm.faces.new((wv[4], wv[5], wv[6], wv[7]))  # Top
    bm.faces.new((wv[0], wv[1], wv[5], wv[4]))  # Front
    bm.faces.new((wv[2], wv[6], wv[7], wv[3]))  # Back
    bm.faces.new((wv[0], wv[4], wv[7], wv[3]))  # Left
    bm.faces.new((wv[1], wv[2], wv[6], wv[5]))  # Right

def add_panel_to_bm(bm, p1_base, p2_base, height_vec, thickness):
    """Adds an extruded panel along base vector with clean, manifold quads."""
    p1 = Vector(p1_base)
    p2 = Vector(p2_base)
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
    
    v0 = bm.verts.new(p1_f)
    v1 = bm.verts.new(p2_f)
    v2 = bm.verts.new(p2_f + h_vec)
    v3 = bm.verts.new(p1_f + h_vec)
    
    v4 = bm.verts.new(p1_b)
    v5 = bm.verts.new(p2_b)
    v6 = bm.verts.new(p2_b + h_vec)
    v7 = bm.verts.new(p1_b + h_vec)
    
    bm.faces.new((v0, v3, v2, v1))  # Front (+normal)
    bm.faces.new((v5, v6, v7, v4))  # Back (-normal)
    bm.faces.new((v4, v7, v3, v0))  # Left (p1)
    bm.faces.new((v1, v2, v6, v5))  # Right (p2)
    bm.faces.new((v3, v7, v6, v2))  # Top (+h_vec)
    bm.faces.new((v0, v1, v5, v4))  # Bottom

def add_glass_clamp(bm, location, axis='X'):
    clamp_size = (0.04, 0.04, 0.03)
    add_cube_to_bm(bm, clamp_size, location)

# -----------------------------------------------------------------------------
# 4. Staircase Layout Dimensions
# -----------------------------------------------------------------------------
flight_w = 1.1       # Width of each stair flight
well_gap = 0.2       # Gap between flights
n_steps = 10         # Steps per flight
tread_d = 0.28       # Depth of each step
riser_h = 0.16       # Height of each step
landing_d = 1.30     # Intermediate landing depth
top_landing_d = 0.80 # Upper exit platform depth
tread_thick = 0.04   # Tread thickness

total_w = flight_w * 2 + well_gap  # 2.4m
x_left_ctr = -(well_gap / 2.0 + flight_w / 2.0)   # -0.65m
x_right_ctr = +(well_gap / 2.0 + flight_w / 2.0)  # +0.65m

run_length = n_steps * tread_d                    # 2.8m
rise_height = n_steps * riser_h                   # 1.6m
total_rise = rise_height * 2.0                    # 3.2m upper level height

landing_y1 = run_length                           # 2.8m
landing_y2 = run_length + landing_d              # 4.1m

def z_lower(y):
    return 0.16 + (y / run_length) * 1.60

def z_upper(y):
    return 1.76 + ((run_length - y) / run_length) * 1.60

# -----------------------------------------------------------------------------
# 5. Structural Metal Support Beams & Columns
# -----------------------------------------------------------------------------
# A. Intermediate Landing Support Columns (4 Corner Columns)
column_positions_landing = [
    (-total_w/2.0 + 0.05, landing_y1 + 0.05),
    ( total_w/2.0 - 0.05, landing_y1 + 0.05),
    (-total_w/2.0 + 0.05, landing_y2 - 0.05),
    ( total_w/2.0 - 0.05, landing_y2 - 0.05)
]

for col_x, col_y in column_positions_landing:
    add_cube_to_bm(
        bm_frame,
        size=(0.08, 0.08, rise_height - 0.10),
        location=(col_x, col_y, (rise_height - 0.10) / 2.0)
    )

# Intermediate Landing Perimeter Steel Frame
landing_frame_z = rise_height - 0.08
add_beam_to_bm(bm_frame, (-total_w/2.0 + 0.04, landing_y1, landing_frame_z), (-total_w/2.0 + 0.04, landing_y2, landing_frame_z), 0.08, 0.16)
add_beam_to_bm(bm_frame, ( total_w/2.0 - 0.04, landing_y1, landing_frame_z), ( total_w/2.0 - 0.04, landing_y2, landing_frame_z), 0.08, 0.16)
add_beam_to_bm(bm_frame, (-total_w/2.0, landing_y2 - 0.04, landing_frame_z), ( total_w/2.0, landing_y2 - 0.04, landing_frame_z), 0.08, 0.16)
add_beam_to_bm(bm_frame, (-total_w/2.0, landing_y1 + 0.04, landing_frame_z), ( total_w/2.0, landing_y1 + 0.04, landing_frame_z), 0.08, 0.16)

# B. Upper Exit Platform Structural Support Frame & Vertical Columns
upper_frame_z = total_rise - 0.08
upper_column_positions = [
    (well_gap / 2.0 + 0.05, 0.05),
    (total_w / 2.0 - 0.05, 0.05),
    (well_gap / 2.0 + 0.05, -top_landing_d + 0.05),
    (total_w / 2.0 - 0.05, -top_landing_d + 0.05),
]

for col_x, col_y in upper_column_positions:
    add_cube_to_bm(
        bm_frame,
        size=(0.08, 0.08, total_rise - 0.10),
        location=(col_x, col_y, (total_rise - 0.10) / 2.0)
    )

# Upper Exit Support Header Beams and Cross-Bracing
add_beam_to_bm(bm_frame, (well_gap / 2.0, 0.0, upper_frame_z), (total_w / 2.0, 0.0, upper_frame_z), 0.08, 0.16)
add_beam_to_bm(bm_frame, (well_gap / 2.0, -top_landing_d, upper_frame_z), (total_w / 2.0, -top_landing_d, upper_frame_z), 0.08, 0.16)
add_beam_to_bm(bm_frame, (well_gap / 2.0 + 0.04, 0.0, upper_frame_z), (well_gap / 2.0 + 0.04, -top_landing_d, upper_frame_z), 0.08, 0.16)
add_beam_to_bm(bm_frame, (total_w / 2.0 - 0.04, 0.0, upper_frame_z), (total_w / 2.0 - 0.04, -top_landing_d, upper_frame_z), 0.08, 0.16)

# Ground Floor Base Anchor Plates for Lower Flight Base
add_cube_to_bm(bm_frame, size=(flight_w + 0.08, 0.14, 0.04), location=(x_left_ctr, 0.0, 0.02))

# C. Inclined Stringers (Side Support Beams)
# Lower Flight
add_beam_to_bm(bm_frame, (-total_w/2.0 + 0.03, 0.0, 0.08), (-total_w/2.0 + 0.03, run_length, rise_height - 0.08), 0.06, 0.22)
add_beam_to_bm(bm_frame, (-well_gap/2.0 - 0.03, 0.0, 0.08), (-well_gap/2.0 - 0.03, run_length, rise_height - 0.08), 0.06, 0.22)

# Upper Flight Stringers (connecting intermediate landing frame to top exit platform frame)
add_beam_to_bm(bm_frame, ( well_gap/2.0 + 0.03, run_length, rise_height + 0.08), ( well_gap/2.0 + 0.03, 0.0, total_rise - 0.08), 0.06, 0.22)
add_beam_to_bm(bm_frame, ( total_w/2.0 - 0.03, run_length, rise_height + 0.08), ( total_w/2.0 - 0.03, 0.0, total_rise - 0.08), 0.06, 0.22)

# -----------------------------------------------------------------------------
# 6. Stair Treads & Landing Slabs
# -----------------------------------------------------------------------------
# Intermediate Landing Slab
add_cube_to_bm(
    bm_tread,
    size=(total_w, landing_d, tread_thick),
    location=(0.0, landing_y1 + landing_d / 2.0, rise_height - tread_thick / 2.0)
)

# Upper Exit Landing Slab / Platform
add_cube_to_bm(
    bm_tread,
    size=(flight_w, top_landing_d, tread_thick),
    location=(x_right_ctr, -top_landing_d / 2.0, total_rise - tread_thick / 2.0)
)

# Treads for Lower Flight
for i in range(n_steps):
    y_c = i * tread_d + tread_d / 2.0
    z_top = (i + 1) * riser_h
    add_cube_to_bm(
        bm_tread,
        size=(flight_w, tread_d + 0.02, tread_thick),
        location=(x_left_ctr, y_c + 0.01, z_top - tread_thick / 2.0)
    )
    add_cube_to_bm(
        bm_frame,
        size=(flight_w - 0.04, tread_d * 0.6, 0.02),
        location=(x_left_ctr, y_c, z_top - tread_thick - 0.01)
    )

# Treads for Upper Flight
for i in range(n_steps):
    y_c = run_length - (i * tread_d + tread_d / 2.0)
    z_top = rise_height + (i + 1) * riser_h
    add_cube_to_bm(
        bm_tread,
        size=(flight_w, tread_d + 0.02, tread_thick),
        location=(x_right_ctr, y_c - 0.01, z_top - tread_thick / 2.0)
    )
    add_cube_to_bm(
        bm_frame,
        size=(flight_w - 0.04, tread_d * 0.6, 0.02),
        location=(x_right_ctr, y_c, z_top - tread_thick - 0.01)
    )

# -----------------------------------------------------------------------------
# 7. Perimeter Glass Balustrades & Structural Handrails
# -----------------------------------------------------------------------------
glass_h = 1.05       # Height of glass balustrade panels
glass_thick = 0.015  # 15mm tempered glass thickness
base_shoe_h = 0.07   # Base shoe channel height
base_shoe_w = 0.04   # Base shoe channel width
rail_w = 0.04        # Top handrail width
rail_h = 0.04        # Top handrail height

def build_balustrade_segment(p1_base, p2_base):
    """Generates base shoe, glass panel, clamps, and top handrail cap."""
    h_vec = Vector((0, 0, glass_h))
    
    # 1. Base Shoe (Metal Channel)
    add_panel_to_bm(bm_frame, p1_base, p2_base, Vector((0, 0, base_shoe_h)), base_shoe_w)
    
    # 2. Tinted Glass Panel
    p1_g = Vector(p1_base) + Vector((0, 0, base_shoe_h * 0.4))
    p2_g = Vector(p2_base) + Vector((0, 0, base_shoe_h * 0.4))
    add_panel_to_bm(bm_glass, p1_g, p2_g, h_vec, glass_thick)
    
    # 3. Mounting Clamps along base
    mid_p = (Vector(p1_base) + Vector(p2_base)) / 2.0
    dir_v = Vector(p2_base) - Vector(p1_base)
    axis_clamp = 'Y' if abs(dir_v.x) > abs(dir_v.y) else 'X'
    add_glass_clamp(bm_frame, mid_p + Vector((0, 0, base_shoe_h / 2.0)), axis=axis_clamp)
    
    # 4. Top Capping Handrail
    p1_top = Vector(p1_base) + h_vec
    p2_top = Vector(p2_base) + h_vec
    add_beam_to_bm(bm_frame, p1_top, p2_top, rail_w, rail_h)

# --- A. LOWER FLIGHT OUTER BALUSTRADE ---
x_lo = -total_w / 2.0 - 0.02
panel_y_splits_lower = [(0.05, 0.92), (0.94, 1.84), (1.86, 2.75)]
for y_a, y_b in panel_y_splits_lower:
    p1 = (x_lo, y_a, z_lower(y_a))
    p2 = (x_lo, y_b, z_lower(y_b))
    build_balustrade_segment(p1, p2)

# --- B. LANDING LEFT BALUSTRADE ---
x_ll = -total_w / 2.0 - 0.02
panel_y_splits_land = [(2.82, 3.44), (3.46, 4.08)]
for y_a, y_b in panel_y_splits_land:
    p1 = (x_ll, y_a, rise_height)
    p2 = (x_ll, y_b, rise_height)
    build_balustrade_segment(p1, p2)

# --- C. LANDING BACK BALUSTRADE ---
y_lb = landing_y2 + 0.02
panel_x_splits_back = [(-total_w/2.0 + 0.03, -0.42), (-0.40, 0.40), (0.42, total_w/2.0 - 0.03)]
for x_a, x_b in panel_x_splits_back:
    p1 = (x_a, y_lb, rise_height)
    p2 = (x_b, y_lb, rise_height)
    build_balustrade_segment(p1, p2)

# --- D. LANDING RIGHT BALUSTRADE ---
x_lr = total_w / 2.0 + 0.02
for y_a, y_b in panel_y_splits_land:
    p1 = (x_lr, y_b, rise_height)
    p2 = (x_lr, y_a, rise_height)
    build_balustrade_segment(p1, p2)

# --- E. UPPER FLIGHT OUTER BALUSTRADE & EXIT PLATFORM OUTER RAIL ---
x_uo = total_w / 2.0 + 0.02
panel_y_splits_upper = [(2.75, 1.86), (1.84, 0.94), (0.92, 0.05)]
for y_a, y_b in panel_y_splits_upper:
    p1 = (x_uo, y_a, z_upper(y_a))
    p2 = (x_uo, y_b, z_upper(y_b))
    build_balustrade_segment(p1, p2)

# Exit platform outer edge panel
build_balustrade_segment((x_uo, 0.0, total_rise), (x_uo, -top_landing_d, total_rise))

# --- F. INNER WELL BALUSTRADE & UPPER EXIT INNER RAIL ---
x_li = -well_gap / 2.0 + 0.02
for y_a, y_b in panel_y_splits_lower:
    p1 = (x_li, y_a, z_lower(y_a))
    p2 = (x_li, y_b, z_lower(y_b))
    build_balustrade_segment(p1, p2)

# Transverse inner panel along landing edge gap
p1_gap = (-well_gap / 2.0 + 0.02, landing_y1 - 0.02, rise_height)
p2_gap = ( well_gap / 2.0 - 0.02, landing_y1 - 0.02, rise_height)
build_balustrade_segment(p1_gap, p2_gap)

x_ui = well_gap / 2.0 - 0.02
for y_a, y_b in panel_y_splits_upper:
    p1 = (x_ui, y_a, z_upper(y_a))
    p2 = (x_ui, y_b, z_upper(y_b))
    build_balustrade_segment(p1, p2)

# Exit platform inner edge panel
build_balustrade_segment((x_ui, 0.0, total_rise), (x_ui, -top_landing_d, total_rise))

# -----------------------------------------------------------------------------
# 8. Corner Handrail Elbow Connectors
# -----------------------------------------------------------------------------
elbow_locations = [
    (-total_w/2.0 - 0.02, landing_y1, rise_height + glass_h + rail_h/2.0),
    (-total_w/2.0 - 0.02, landing_y2 + 0.02, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, landing_y2 + 0.02, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, landing_y1, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, 0.0, total_rise + glass_h + rail_h/2.0),
    ( well_gap/2.0 - 0.02, 0.0, total_rise + glass_h + rail_h/2.0),
]

for loc in elbow_locations:
    add_cube_to_bm(bm_frame, size=(rail_w, rail_w, rail_h), location=loc)

# -----------------------------------------------------------------------------
# 9. Finalize Meshes and Instantiate Scene Objects
# -----------------------------------------------------------------------------
def finalize_bmesh(bm, object_name, material):
    bm.normal_update()
    mesh = bpy.data.meshes.new(object_name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(object_name, mesh)
    if material:
        obj.data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    obj.parent = root_obj
    return obj

finalize_bmesh(bm_frame, "Staircase_Framing", mat_frame)
finalize_bmesh(bm_glass, "Staircase_Glass_Panels", mat_glass)
finalize_bmesh(bm_tread, "Staircase_Treads", mat_tread)
