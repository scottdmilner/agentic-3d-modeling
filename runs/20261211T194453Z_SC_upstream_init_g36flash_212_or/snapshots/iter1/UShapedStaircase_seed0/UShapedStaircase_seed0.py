import bpy
import bmesh
import math
from mathutils import Vector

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
    # 0: Dark Navy / Purple Steel Frame
    mat_frame = bpy.data.materials.new(name="Dark_Navy_Purple_Steel")
    mat_frame.use_nodes = True
    bsdf_f = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs['Base Color'].default_value = (0.04, 0.03, 0.12, 1.0)
        bsdf_f.inputs['Metallic'].default_value = 0.90
        bsdf_f.inputs['Roughness'].default_value = 0.20

    # 1: Semi-Transparent Brownish-Tinted Glass Balustrade
    mat_glass = bpy.data.materials.new(name="Brown_Tinted_Glass")
    mat_glass.use_nodes = True
    bsdf_g = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.45, 0.28, 0.15, 1.0)
        if 'Transmission Weight' in bsdf_g.inputs:
            bsdf_g.inputs['Transmission Weight'].default_value = 0.85
        elif 'Transmission' in bsdf_g.inputs:
            bsdf_g.inputs['Transmission'].default_value = 0.85
        bsdf_g.inputs['Roughness'].default_value = 0.05
        bsdf_g.inputs['IOR'].default_value = 1.52
        if 'Alpha' in bsdf_g.inputs:
            bsdf_g.inputs['Alpha'].default_value = 0.60

    # 2: Dark Architectural Tread Material
    mat_tread = bpy.data.materials.new(name="Stair_Tread_Dark")
    mat_tread.use_nodes = True
    bsdf_t = mat_tread.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.10, 0.09, 0.10, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.30

    return [mat_frame, mat_glass, mat_tread]

materials = build_materials()

# -----------------------------------------------------------------------------
# 3. BMesh Builder Utilities
# -----------------------------------------------------------------------------
bm = bmesh.new()

def add_box(bm, size, loc, mat_idx):
    """Add an axis-aligned box to the bmesh."""
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    cx, cy, cz = loc
    v = [
        bm.verts.new((cx - dx, cy - dy, cz - dz)),
        bm.verts.new((cx + dx, cy - dy, cz - dz)),
        bm.verts.new((cx + dx, cy + dy, cz - dz)),
        bm.verts.new((cx - dx, cy + dy, cz - dz)),
        bm.verts.new((cx - dx, cy - dy, cz + dz)),
        bm.verts.new((cx + dx, cy - dy, cz + dz)),
        bm.verts.new((cx + dx, cy + dy, cz + dz)),
        bm.verts.new((cx - dx, cy + dy, cz + dz)),
    ]
    faces = [
        (v[0], v[1], v[2], v[3]), # bottom
        (v[4], v[7], v[6], v[5]), # top
        (v[0], v[4], v[5], v[1]), # front
        (v[2], v[6], v[7], v[3]), # back
        (v[0], v[3], v[7], v[4]), # left
        (v[1], v[5], v[6], v[2]), # right
    ]
    for f_v in faces:
        f = bm.faces.new(f_v)
        f.material_index = mat_idx

def add_beam(bm, p1, p2, width, height, mat_idx):
    """Add a oriented rectangular beam between p1 and p2."""
    p1, p2 = Vector(p1), Vector(p2)
    dir_v = p2 - p1
    length = dir_v.length
    if length < 1e-5:
        return
    
    y_axis = dir_v.normalized()
    up = Vector((0, 0, 1))
    x_axis = y_axis.cross(up)
    if x_axis.length < 1e-5:
        x_axis = Vector((1, 0, 0))
    else:
        x_axis.normalize()
    z_axis = x_axis.cross(y_axis).normalized()
    
    hw, hh = width / 2.0, height / 2.0
    
    # 4 corners at p1, 4 at p2
    v_p1 = [
        p1 - x_axis * hw - z_axis * hh,
        p1 + x_axis * hw - z_axis * hh,
        p1 + x_axis * hw + z_axis * hh,
        p1 - x_axis * hw + z_axis * hh,
    ]
    v_p2 = [
        p2 - x_axis * hw - z_axis * hh,
        p2 + x_axis * hw - z_axis * hh,
        p2 + x_axis * hw + z_axis * hh,
        p2 - x_axis * hw + z_axis * hh,
    ]
    
    bv = [bm.verts.new(pt) for pt in (v_p1 + v_p2)]
    faces = [
        (bv[0], bv[3], bv[2], bv[1]), # p1 cap
        (bv[4], bv[5], bv[6], bv[7]), # p2 cap
        (bv[0], bv[1], bv[5], bv[4]), # bottom
        (bv[2], bv[3], bv[7], bv[6]), # top
        (bv[0], bv[4], bv[7], bv[3]), # left
        (bv[1], bv[2], bv[6], bv[5]), # right
    ]
    for f_v in faces:
        f = bm.faces.new(f_v)
        f.material_index = mat_idx

def add_glass_balustrade(bm, p1, p2, height=1.0, thickness=0.015, mat_glass_idx=1, mat_frame_idx=0):
    """Adds a glass panel balustrade with metal base shoe and capping top rail."""
    p1, p2 = Vector(p1), Vector(p2)
    dir_v = p2 - p1
    dir_h = Vector((dir_v.x, dir_v.y, 0.0))
    if dir_h.length < 1e-5:
        norm = Vector((1, 0, 0))
    else:
        norm = Vector((-dir_h.y, dir_h.x, 0.0)).normalized()
    
    ht = thickness / 2.0
    h_vec = Vector((0, 0, height))
    shoe_h = 0.06
    shoe_w = 0.04
    rail_w, rail_h = 0.04, 0.04

    # 1. Base Shoe Channel (Frame Material)
    add_beam(bm, p1, p2, shoe_w, shoe_h, mat_frame_idx)

    # 2. Glass Panel (Glass Material)
    p1_g = p1 + Vector((0, 0, shoe_h * 0.5))
    p2_g = p2 + Vector((0, 0, shoe_h * 0.5))
    
    v0 = bm.verts.new(p1_g - norm * ht)
    v1 = bm.verts.new(p1_g + norm * ht)
    v2 = bm.verts.new(p2_g + norm * ht)
    v3 = bm.verts.new(p2_g - norm * ht)
    
    v4 = bm.verts.new(p1_g - norm * ht + h_vec)
    v5 = bm.verts.new(p1_g + norm * ht + h_vec)
    v6 = bm.verts.new(p2_g + norm * ht + h_vec)
    v7 = bm.verts.new(p2_g - norm * ht + h_vec)
    
    g_faces = [
        (v0, v3, v2, v1), (v4, v5, v6, v7),
        (v0, v1, v5, v4), (v2, v3, v7, v6),
        (v0, v4, v7, v3), (v1, v2, v6, v5),
    ]
    for f_v in g_faces:
        f = bm.faces.new(f_v)
        f.material_index = mat_glass_idx

    # 3. Top Capping Handrail (Frame Material)
    p1_rail = p1 + h_vec
    p2_rail = p2 + h_vec
    add_beam(bm, p1_rail, p2_rail, rail_w, rail_h, mat_frame_idx)

# -----------------------------------------------------------------------------
# 4. Construct U-Staircase Geometry Centered at (0,0,0)
# -----------------------------------------------------------------------------
# Staircase Dimensions
n_steps = 10
flight_w = 1.05
well_gap = 0.20
tread_d = 0.28
riser_h = 0.16
landing_d = 1.30
tread_thick = 0.04

run_length = n_steps * tread_d        # 2.80m
total_rise = n_steps * riser_h        # 1.60m total rise per flight
total_w = flight_w * 2 + well_gap     # 2.30m total width
total_depth = run_length + landing_d  # 4.10m total Y depth
total_h = total_rise * 2              # 3.20m total height

# Centering Offsets
# Center of model: Y_mid = total_depth/2, Z_mid = total_h/2
y_off = -total_depth / 2.0            # -2.05m
z_off = -total_h / 2.0                # -1.60m

x_left = -(well_gap / 2.0 + flight_w / 2.0)   # -0.625m
x_right = +(well_gap / 2.0 + flight_w / 2.0)  # +0.625m

y_start_lower = y_off                         # -2.05m
y_landing_start = y_off + run_length          # +0.75m
y_landing_end = y_off + total_depth           # +2.05m

z_lower_start = z_off                         # -1.60m
z_landing = z_off + total_rise                # 0.00m
z_upper_end = z_off + total_h                 # +1.60m

# --- A. Support Columns Under Intermediate Landing ---
col_size = 0.10
col_z_mid = (z_off + z_landing) / 2.0
col_z_h = z_landing - z_off

col_positions = [
    (-total_w / 2.0 + 0.08, y_landing_start + 0.08),
    (+total_w / 2.0 - 0.08, y_landing_start + 0.08),
    (-total_w / 2.0 + 0.08, y_landing_end - 0.08),
    (+total_w / 2.0 - 0.08, y_landing_end - 0.08),
]
for cx, cy in col_positions:
    add_box(bm, (col_size, col_size, col_z_h), (cx, cy, col_z_mid), mat_idx=0)

# --- B. Landing Support Frame & Slab ---
landing_y_mid = (y_landing_start + y_landing_end) / 2.0
add_box(bm, (total_w, landing_d, 0.12), (0.0, landing_y_mid, z_landing - 0.08), mat_idx=0)
add_box(bm, (total_w, landing_d, tread_thick), (0.0, landing_y_mid, z_landing - tread_thick / 2.0), mat_idx=2)

# --- C. Structural Stringers ---
# Lower Flight Stringers (going from y_start_lower, z_lower_start to y_landing_start, z_landing)
p_low_out_1 = (-total_w / 2.0 + 0.04, y_start_lower, z_lower_start)
p_low_out_2 = (-total_w / 2.0 + 0.04, y_landing_start, z_landing)
add_beam(bm, p_low_out_1, p_low_out_2, 0.06, 0.24, mat_idx=0)

p_low_in_1 = (-well_gap / 2.0 - 0.04, y_start_lower, z_lower_start)
p_low_in_2 = (-well_gap / 2.0 - 0.04, y_landing_start, z_landing)
add_beam(bm, p_low_in_1, p_low_in_2, 0.06, 0.24, mat_idx=0)

# Upper Flight Stringers (going from y_landing_start, z_landing to y_start_lower, z_upper_end)
p_up_in_1 = (well_gap / 2.0 + 0.04, y_landing_start, z_landing)
p_up_in_2 = (well_gap / 2.0 + 0.04, y_start_lower, z_upper_end)
add_beam(bm, p_up_in_1, p_up_in_2, 0.06, 0.24, mat_idx=0)

p_up_out_1 = (total_w / 2.0 - 0.04, y_landing_start, z_landing)
p_up_out_2 = (total_w / 2.0 - 0.04, y_start_lower, z_upper_end)
add_beam(bm, p_up_out_1, p_up_out_2, 0.06, 0.24, mat_idx=0)

# --- D. Stair Treads & Brackets ---
for i in range(n_steps):
    # Lower Flight (Rising +Y)
    y_c_low = y_start_lower + i * tread_d + tread_d / 2.0
    z_top_low = z_lower_start + (i + 1) * riser_h
    add_box(bm, (flight_w, tread_d + 0.02, tread_thick), (x_left, y_c_low + 0.01, z_top_low - tread_thick / 2.0), mat_idx=2)
    add_box(bm, (flight_w - 0.08, tread_d * 0.6, 0.03), (x_left, y_c_low, z_top_low - tread_thick - 0.015), mat_idx=0)

    # Upper Flight (Rising -Y back towards start)
    y_c_up = y_landing_start - i * tread_d - tread_d / 2.0
    z_top_up = z_landing + (i + 1) * riser_h
    add_box(bm, (flight_w, tread_d + 0.02, tread_thick), (x_right, y_c_up - 0.01, z_top_up - tread_thick / 2.0), mat_idx=2)
    add_box(bm, (flight_w - 0.08, tread_d * 0.6, 0.03), (x_right, y_c_up, z_top_up - tread_thick - 0.015), mat_idx=0)

# --- E. Perimeter Glass Balustrades ---
# 1. Lower Outer Balustrade (Sloped)
add_glass_balustrade(bm,
    (-total_w / 2.0 - 0.02, y_start_lower, z_lower_start),
    (-total_w / 2.0 - 0.02, y_landing_start, z_landing)
)

# 2. Landing Outer Left Balustrade
add_glass_balustrade(bm,
    (-total_w / 2.0 - 0.02, y_landing_start, z_landing),
    (-total_w / 2.0 - 0.02, y_landing_end + 0.02, z_landing)
)

# 3. Landing Outer Back Balustrade
add_glass_balustrade(bm,
    (-total_w / 2.0 - 0.02, y_landing_end + 0.02, z_landing),
    (+total_w / 2.0 + 0.02, y_landing_end + 0.02, z_landing)
)

# 4. Landing Outer Right Balustrade
add_glass_balustrade(bm,
    (+total_w / 2.0 + 0.02, y_landing_end + 0.02, z_landing),
    (+total_w / 2.0 + 0.02, y_landing_start, z_landing)
)

# 5. Upper Outer Balustrade (Sloped)
add_glass_balustrade(bm,
    (+total_w / 2.0 + 0.02, y_landing_start, z_landing),
    (+total_w / 2.0 + 0.02, y_start_lower, z_upper_end)
)

# 6. Inner Well Balustrades (Inner edges around well gap)
add_glass_balustrade(bm,
    (-well_gap / 2.0 + 0.02, y_start_lower, z_lower_start),
    (-well_gap / 2.0 + 0.02, y_landing_start - 0.02, z_landing)
)

add_glass_balustrade(bm,
    (-well_gap / 2.0 + 0.02, y_landing_start - 0.02, z_landing),
    (+well_gap / 2.0 - 0.02, y_landing_start - 0.02, z_landing)
)

add_glass_balustrade(bm,
    (+well_gap / 2.0 - 0.02, y_landing_start - 0.02, z_landing),
    (+well_gap / 2.0 - 0.02, y_start_lower, z_upper_end)
)

# -----------------------------------------------------------------------------
# 5. Final Mesh Finalization
# -----------------------------------------------------------------------------
mesh = bpy.data.meshes.new("U_Staircase_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("U_Staircase", mesh)
for mat in materials:
    mesh_obj.data.materials.append(mat)

bpy.context.collection.objects.link(mesh_obj)
mesh_obj.location = (0, 0, 0)