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
    # Structural Metal: Dark Navy / Purple Steel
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

# Create BMesh accumulators for composite mesh building
bm_frame = bmesh.new()
bm_tread = bmesh.new()
bm_glass = bmesh.new()

# -----------------------------------------------------------------------------
# 3. Parametric Quad-Mesh Construction Helpers
# -----------------------------------------------------------------------------
def add_box_to_bmesh(bm, size, location, rotation=(0, 0, 0)):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    
    scale_mat = Matrix.Scale(size[0], 4, (1, 0, 0)) @ \
                Matrix.Scale(size[1], 4, (0, 1, 0)) @ \
                Matrix.Scale(size[2], 4, (0, 0, 1))
    
    rx = Matrix.Rotation(rotation[0], 4, 'X')
    ry = Matrix.Rotation(rotation[1], 4, 'Y')
    rz = Matrix.Rotation(rotation[2], 4, 'Z')
    rot_mat = rz @ ry @ rx
    
    trans_mat = Matrix.Translation(location)
    total_mat = trans_mat @ rot_mat @ scale_mat
    
    bmesh.ops.transform(bm, matrix=total_mat, verts=verts)

def add_beam_to_bmesh(bm, p1, p2, width, height):
    p1, p2 = Vector(p1), Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    mid = (p1 + p2) / 2.0
    direction = vec.normalized()
    rot_quat = Vector((0, 1, 0)).rotation_difference(direction)
    
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    
    scale_mat = Matrix.Scale(width, 4, (1, 0, 0)) @ \
                Matrix.Scale(length, 4, (0, 1, 0)) @ \
                Matrix.Scale(height, 4, (0, 0, 1))
    rot_mat = rot_quat.to_matrix().to_4x4()
    trans_mat = Matrix.Translation(mid)
    
    total_mat = trans_mat @ rot_mat @ scale_mat
    bmesh.ops.transform(bm, matrix=total_mat, verts=verts)

def add_panel_to_bmesh(bm, p1_base, p2_base, height_vec, thickness):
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
    
    v1 = bm.verts.new(p1_f)
    v2 = bm.verts.new(p2_f)
    v3 = bm.verts.new(p2_f + h_vec)
    v4 = bm.verts.new(p1_f + h_vec)
    
    v5 = bm.verts.new(p1_b)
    v6 = bm.verts.new(p2_b)
    v7 = bm.verts.new(p2_b + h_vec)
    v8 = bm.verts.new(p1_b + h_vec)
    
    # Consistent CCW face orientation for valid outward normals
    bm.faces.new((v1, v2, v3, v4)) # Front
    bm.faces.new((v5, v8, v7, v6)) # Back
    bm.faces.new((v1, v4, v8, v5)) # Left
    bm.faces.new((v2, v6, v7, v3)) # Right
    bm.faces.new((v4, v3, v7, v8)) # Top
    bm.faces.new((v1, v5, v6, v2)) # Bottom

# -----------------------------------------------------------------------------
# 4. Staircase Layout Dimensions
# -----------------------------------------------------------------------------
flight_w = 1.10       # Width of each stair flight
well_gap = 0.20       # Gap between flights
n_steps = 10         # Steps per flight
tread_d = 0.28       # Depth of each step
riser_h = 0.16       # Height of each step
landing_d = 1.30     # Intermediate landing depth
tread_thick = 0.04   # Wood/composite tread thickness

total_w = flight_w * 2 + well_gap # 2.40m
x_left_ctr = -(well_gap / 2.0 + flight_w / 2.0)   # -0.65m
x_right_ctr = +(well_gap / 2.0 + flight_w / 2.0)  # +0.65m

run_length = n_steps * tread_d                    # 2.80m
rise_height = n_steps * riser_h                   # 1.60m

landing_y1 = run_length                           # 2.80m
landing_y2 = run_length + landing_d              # 4.10m

def z_lower(y):
    return 0.16 + (y / run_length) * 1.60

def z_upper(y):
    return 1.76 + ((run_length - y) / run_length) * 1.60

# -----------------------------------------------------------------------------
# 5. Structural Frame Elements (Steel Beams, Columns, Brackets)
# -----------------------------------------------------------------------------
# Vertical Support Columns under Landing (4 Corner Columns)
column_positions = [
    (-total_w/2.0 + 0.05, landing_y1 + 0.05),
    ( total_w/2.0 - 0.05, landing_y1 + 0.05),
    (-total_w/2.0 + 0.05, landing_y2 - 0.05),
    ( total_w/2.0 - 0.05, landing_y2 - 0.05)
]

for col_x, col_y in column_positions:
    add_box_to_bmesh(
        bm_frame,
        size=(0.08, 0.08, rise_height - 0.10),
        location=(col_x, col_y, (rise_height - 0.10) / 2.0)
    )

# Landing Structural Perimeter Steel Frame
landing_frame_z = rise_height - 0.08
add_beam_to_bmesh(bm_frame, (-total_w/2.0 + 0.04, landing_y1, landing_frame_z), (-total_w/2.0 + 0.04, landing_y2, landing_frame_z), 0.08, 0.16)
add_beam_to_bmesh(bm_frame, ( total_w/2.0 - 0.04, landing_y1, landing_frame_z), ( total_w/2.0 - 0.04, landing_y2, landing_frame_z), 0.08, 0.16)
add_beam_to_bmesh(bm_frame, (-total_w/2.0, landing_y2 - 0.04, landing_frame_z), ( total_w/2.0, landing_y2 - 0.04, landing_frame_z), 0.08, 0.16)
add_beam_to_bmesh(bm_frame, (-total_w/2.0, landing_y1 + 0.04, landing_frame_z), ( total_w/2.0, landing_y1 + 0.04, landing_frame_z), 0.08, 0.16)

# Inclined Stringers (Side Beams) for Lower Flight
add_beam_to_bmesh(bm_frame, (-total_w/2.0 + 0.03, 0.0, 0.08), (-total_w/2.0 + 0.03, run_length, rise_height - 0.08), 0.06, 0.22)
add_beam_to_bmesh(bm_frame, (-well_gap/2.0 - 0.03, 0.0, 0.08), (-well_gap/2.0 - 0.03, run_length, rise_height - 0.08), 0.06, 0.22)

# Inclined Stringers for Upper Flight
add_beam_to_bmesh(bm_frame, ( well_gap/2.0 + 0.03, run_length, rise_height + 0.08), ( well_gap/2.0 + 0.03, 0.0, rise_height * 2.0 - 0.08), 0.06, 0.22)
add_beam_to_bmesh(bm_frame, ( total_w/2.0 - 0.03, run_length, rise_height + 0.08), ( total_w/2.0 - 0.03, 0.0, rise_height * 2.0 - 0.08), 0.06, 0.22)

# Under-tread Brackets for Lower & Upper Flights
for i in range(n_steps):
    y_lower = i * tread_d + tread_d / 2.0
    z_lower_top = (i + 1) * riser_h
    add_box_to_bmesh(bm_frame, (flight_w - 0.04, tread_d * 0.6, 0.02), (x_left_ctr, y_lower, z_lower_top - tread_thick - 0.01))

    y_upper = run_length - (i * tread_d + tread_d / 2.0)
    z_upper_top = rise_height + (i + 1) * riser_h
    add_box_to_bmesh(bm_frame, (flight_w - 0.04, tread_d * 0.6, 0.02), (x_right_ctr, y_upper, z_upper_top - tread_thick - 0.01))

# -----------------------------------------------------------------------------
# 6. Stair Treads & Landing Slab
# -----------------------------------------------------------------------------
# Intermediate Landing Slab
add_box_to_bmesh(
    bm_tread,
    size=(total_w, landing_d, tread_thick),
    location=(0.0, landing_y1 + landing_d / 2.0, rise_height - tread_thick / 2.0)
)

# Lower Flight Treads
for i in range(n_steps):
    y_c = i * tread_d + tread_d / 2.0
    z_top = (i + 1) * riser_h
    add_box_to_bmesh(
        bm_tread,
        size=(flight_w, tread_d + 0.02, tread_thick),
        location=(x_left_ctr, y_c + 0.01, z_top - tread_thick / 2.0)
    )

# Upper Flight Treads
for i in range(n_steps):
    y_c = run_length - (i * tread_d + tread_d / 2.0)
    z_top = rise_height + (i + 1) * riser_h
    add_box_to_bmesh(
        bm_tread,
        size=(flight_w, tread_d + 0.02, tread_thick),
        location=(x_right_ctr, y_c - 0.01, z_top - tread_thick / 2.0)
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
    """Adds base shoe, glass panel, mounting clamp, and capping handrail to BMesh buffers."""
    h_vec = Vector((0, 0, glass_h))
    
    # Base Shoe (Frame)
    add_panel_to_bmesh(bm_frame, p1_base, p2_base, Vector((0, 0, base_shoe_h)), base_shoe_w)
    
    # Glass Panel (Glass)
    p1_g = Vector(p1_base) + Vector((0, 0, base_shoe_h * 0.4))
    p2_g = Vector(p2_base) + Vector((0, 0, base_shoe_h * 0.4))
    add_panel_to_bmesh(bm_glass, p1_g, p2_g, h_vec, glass_thick)
    
    # Base Mounting Clamp (Frame)
    mid_p = (Vector(p1_base) + Vector(p2_base)) / 2.0
    clamp_loc = mid_p + Vector((0, 0, base_shoe_h / 2.0))
    add_box_to_bmesh(bm_frame, (0.04, 0.04, 0.03), clamp_loc)
    
    # Top Capping Handrail (Frame)
    p1_top = Vector(p1_base) + h_vec
    p2_top = Vector(p2_base) + h_vec
    add_beam_to_bmesh(bm_frame, p1_top, p2_top, rail_w, rail_h)

# A. LOWER FLIGHT OUTER BALUSTRADE
x_lo = -total_w / 2.0 - 0.02
panel_y_splits_lower = [(0.05, 0.92), (0.94, 1.84), (1.86, 2.75)]
for y_a, y_b in panel_y_splits_lower:
    build_balustrade_segment((x_lo, y_a, z_lower(y_a)), (x_lo, y_b, z_lower(y_b)))

# B. LANDING LEFT BALUSTRADE
x_ll = -total_w / 2.0 - 0.02
panel_y_splits_land = [(2.82, 3.44), (3.46, 4.08)]
for y_a, y_b in panel_y_splits_land:
    build_balustrade_segment((x_ll, y_a, rise_height), (x_ll, y_b, rise_height))

# C. LANDING BACK BALUSTRADE
y_lb = landing_y2 + 0.02
panel_x_splits_back = [(-total_w/2.0 + 0.03, -0.42), (-0.40, 0.40), (0.42, total_w/2.0 - 0.03)]
for x_a, x_b in panel_x_splits_back:
    build_balustrade_segment((x_a, y_lb, rise_height), (x_b, y_lb, rise_height))

# D. LANDING RIGHT BALUSTRADE
x_lr = total_w / 2.0 + 0.02
for y_a, y_b in panel_y_splits_land:
    build_balustrade_segment((x_lr, y_b, rise_height), (x_lr, y_a, rise_height))

# E. UPPER FLIGHT OUTER BALUSTRADE
x_uo = total_w / 2.0 + 0.02
panel_y_splits_upper = [(2.75, 1.86), (1.84, 0.94), (0.92, 0.05)]
for y_a, y_b in panel_y_splits_upper:
    build_balustrade_segment((x_uo, y_a, z_upper(y_a)), (x_uo, y_b, z_upper(y_b)))

# F. INNER WELL BALUSTRADE (ENCLOSING STAIR WELL GAP)
x_li = -well_gap / 2.0 + 0.02
for y_a, y_b in panel_y_splits_lower:
    build_balustrade_segment((x_li, y_a, z_lower(y_a)), (x_li, y_b, z_lower(y_b)))

# Transverse inner panel along landing edge gap
p1_gap = (-well_gap / 2.0 + 0.02, landing_y1 - 0.02, rise_height)
p2_gap = ( well_gap / 2.0 - 0.02, landing_y1 - 0.02, rise_height)
build_balustrade_segment(p1_gap, p2_gap)

x_ui = well_gap / 2.0 - 0.02
for y_a, y_b in panel_y_splits_upper:
    build_balustrade_segment((x_ui, y_a, z_upper(y_a)), (x_ui, y_b, z_upper(y_b)))

# G. CORNER HANDRAIL ELBOW CONNECTORS
elbow_locations = [
    (-total_w/2.0 - 0.02, landing_y1, rise_height + glass_h + rail_h/2.0),
    (-total_w/2.0 - 0.02, landing_y2 + 0.02, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, landing_y2 + 0.02, rise_height + glass_h + rail_h/2.0),
    ( total_w/2.0 + 0.02, landing_y1, rise_height + glass_h + rail_h/2.0),
]
for loc in elbow_locations:
    add_box_to_bmesh(bm_frame, (rail_w, rail_w, rail_h), loc)

# -----------------------------------------------------------------------------
# 8. Convert BMeshes to Blender Objects with Quad Bevel Topology
# -----------------------------------------------------------------------------
def build_final_object(bm, name, material, bevel_width=0.004):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    if material:
        obj.data.materials.append(material)
    
    # Set smooth face shading
    for p in mesh.polygons:
        p.use_smooth = True
        
    bpy.context.collection.objects.link(obj)
    
    # Apply clean quad bevel modifier to convert 90deg edges to continuous quad loops
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = bevel_width
    mod.segments = 2
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30.0)
    
    return obj

obj_frame = build_final_object(bm_frame, "Staircase_Structure", mat_frame, bevel_width=0.005)
obj_treads = build_final_object(bm_tread, "Staircase_Treads", mat_tread, bevel_width=0.004)
obj_glass = build_final_object(bm_glass, "Staircase_Glass", mat_glass, bevel_width=0.002)
