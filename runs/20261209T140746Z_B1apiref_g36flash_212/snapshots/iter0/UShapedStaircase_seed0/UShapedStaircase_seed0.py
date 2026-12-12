import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

def create_materials():
    # 1. Navy/Purple Structural Frame Material
    mat_frame = bpy.data.materials.new(name="NavyPurple_Frame")
    bsdf_frame = mat_frame.node_tree.nodes.get("Principled BSDF")
    bsdf_frame.inputs["Base Color"].default_value = (0.035, 0.025, 0.085, 1.0)
    bsdf_frame.inputs["Metallic"].default_value = 0.88
    bsdf_frame.inputs["Roughness"].default_value = 0.22

    # 2. Semi-Transparent Brownish Tinted Glass Panel
    mat_glass = bpy.data.materials.new(name="Brownish_Glass")
    bsdf_glass = mat_glass.node_tree.nodes.get("Principled BSDF")
    bsdf_glass.inputs["Base Color"].default_value = (0.42, 0.26, 0.14, 1.0)
    bsdf_glass.inputs["Metallic"].default_value = 0.0
    bsdf_glass.inputs["Roughness"].default_value = 0.05
    if "Transmission Weight" in bsdf_glass.inputs:
        bsdf_glass.inputs["Transmission Weight"].default_value = 0.82
    elif "Transmission" in bsdf_glass.inputs:
        bsdf_glass.inputs["Transmission"].default_value = 0.82
    bsdf_glass.inputs["IOR"].default_value = 1.52

    # 3. Dark Accent Step Treads
    mat_tread = bpy.data.materials.new(name="Dark_Tread")
    bsdf_tread = mat_tread.node_tree.nodes.get("Principled BSDF")
    bsdf_tread.inputs["Base Color"].default_value = (0.06, 0.05, 0.07, 1.0)
    bsdf_tread.inputs["Metallic"].default_value = 0.35
    bsdf_tread.inputs["Roughness"].default_value = 0.30

    # 4. Polished Navy Chrome Hardware & Caps
    mat_hw = bpy.data.materials.new(name="Hardware_Navy")
    bsdf_hw = mat_hw.node_tree.nodes.get("Principled BSDF")
    bsdf_hw.inputs["Base Color"].default_value = (0.05, 0.03, 0.10, 1.0)
    bsdf_hw.inputs["Metallic"].default_value = 0.95
    bsdf_hw.inputs["Roughness"].default_value = 0.15

    return mat_frame, mat_glass, mat_tread, mat_hw

mat_frame, mat_glass, mat_tread, mat_hw = create_materials()

bm = bmesh.new()

# Material Index Lookup:
# 0: NavyPurple_Frame
# 1: Brownish_Glass
# 2: Dark_Tread
# 3: Hardware_Navy

def create_box_mesh(bm, min_pt, max_pt, mat_index=0, smooth=False):
    v000 = bm.verts.new((min_pt[0], min_pt[1], min_pt[2]))
    v100 = bm.verts.new((max_pt[0], min_pt[1], min_pt[2]))
    v110 = bm.verts.new((max_pt[0], max_pt[1], min_pt[2]))
    v010 = bm.verts.new((min_pt[0], max_pt[1], min_pt[2]))
    
    v001 = bm.verts.new((min_pt[0], min_pt[1], max_pt[2]))
    v101 = bm.verts.new((max_pt[0], min_pt[1], max_pt[2]))
    v111 = bm.verts.new((max_pt[0], max_pt[1], max_pt[2]))
    v011 = bm.verts.new((min_pt[0], max_pt[1], max_pt[2]))

    faces = [
        (v000, v010, v110, v100),
        (v001, v101, v111, v011),
        (v000, v100, v101, v001),
        (v100, v110, v111, v101),
        (v110, v010, v011, v111),
        (v010, v000, v001, v011),
    ]
    for f_verts in faces:
        f = bm.faces.new(f_verts)
        f.material_index = mat_index
        f.smooth = smooth

def create_sloped_box_mesh(bm, p1, p2, thickness_x, height_perp, mat_index=0):
    v_dir = Vector((0, p2[1] - p1[1], p2[2] - p1[2]))
    length = v_dir.length
    if length == 0:
        return
    v_dir.normalize()
    v_perp = Vector((0, -v_dir[2], v_dir[1]))
    
    x_half = thickness_x / 2.0
    h_half = height_perp / 2.0
    
    center1 = Vector((p1[0], p1[1], p1[2]))
    center2 = Vector((p2[0], p2[1], p2[2]))
    
    c1_v0 = center1 + Vector((-x_half, 0, 0)) - v_perp * h_half
    c1_v1 = center1 + Vector(( x_half, 0, 0)) - v_perp * h_half
    c1_v2 = center1 + Vector(( x_half, 0, 0)) + v_perp * h_half
    c1_v3 = center1 + Vector((-x_half, 0, 0)) + v_perp * h_half
    
    c2_v0 = center2 + Vector((-x_half, 0, 0)) - v_perp * h_half
    c2_v1 = center2 + Vector(( x_half, 0, 0)) - v_perp * h_half
    c2_v2 = center2 + Vector(( x_half, 0, 0)) + v_perp * h_half
    c2_v3 = center2 + Vector((-x_half, 0, 0)) + v_perp * h_half
    
    verts1 = [bm.verts.new(v) for v in (c1_v0, c1_v1, c1_v2, c1_v3)]
    verts2 = [bm.verts.new(v) for v in (c2_v0, c2_v1, c2_v2, c2_v3)]
    
    bm.faces.new((verts1[3], verts1[2], verts1[1], verts1[0])).material_index = mat_index
    bm.faces.new((verts2[0], verts2[1], verts2[2], verts2[3])).material_index = mat_index
    
    for i in range(4):
        next_i = (i + 1) % 4
        f = bm.faces.new((verts1[i], verts1[next_i], verts2[next_i], verts2[i]))
        f.material_index = mat_index
        f.smooth = False

def create_sloped_glass_panel_y(bm, p1, p2, thickness_x, height_z, x_center, mat_index=1):
    x0 = x_center - thickness_x / 2.0
    x1 = x_center + thickness_x / 2.0
    
    v_b1_l = Vector((x0, p1[0], p1[1]))
    v_b1_r = Vector((x1, p1[0], p1[1]))
    v_b2_l = Vector((x0, p2[0], p2[1]))
    v_b2_r = Vector((x1, p2[0], p2[1]))
    
    v_t1_l = v_b1_l + Vector((0, 0, height_z))
    v_t1_r = v_b1_r + Vector((0, 0, height_z))
    v_t2_l = v_b2_l + Vector((0, 0, height_z))
    v_t2_r = v_b2_r + Vector((0, 0, height_z))
    
    bm_v = [
        bm.verts.new(v) for v in (
            v_b1_l, v_b1_r, v_b2_r, v_b2_l,
            v_t1_l, v_t1_r, v_t2_r, v_t2_l
        )
    ]
    
    faces = [
        (bm_v[0], bm_v[3], bm_v[2], bm_v[1]),
        (bm_v[4], bm_v[5], bm_v[6], bm_v[7]),
        (bm_v[0], bm_v[1], bm_v[5], bm_v[4]),
        (bm_v[1], bm_v[2], bm_v[6], bm_v[5]),
        (bm_v[2], bm_v[3], bm_v[7], bm_v[6]),
        (bm_v[3], bm_v[0], bm_v[4], bm_v[7]),
    ]
    for f_verts in faces:
        f = bm.faces.new(f_verts)
        f.material_index = mat_index
        f.smooth = False

def create_sloped_glass_panel_x(bm, p1, p2, thickness_y, height_z, y_center, mat_index=1):
    y0 = y_center - thickness_y / 2.0
    y1 = y_center + thickness_y / 2.0
    
    v_b1_l = Vector((p1[0], y0, p1[1]))
    v_b1_r = Vector((p1[0], y1, p1[1]))
    v_b2_l = Vector((p2[0], y0, p2[1]))
    v_b2_r = Vector((p2[0], y1, p2[1]))
    
    v_t1_l = v_b1_l + Vector((0, 0, height_z))
    v_t1_r = v_b1_r + Vector((0, 0, height_z))
    v_t2_l = v_b2_l + Vector((0, 0, height_z))
    v_t2_r = v_b2_r + Vector((0, 0, height_z))
    
    bm_v = [
        bm.verts.new(v) for v in (
            v_b1_l, v_b1_r, v_b2_r, v_b2_l,
            v_t1_l, v_t1_r, v_t2_r, v_t2_l
        )
    ]
    
    faces = [
        (bm_v[0], bm_v[3], bm_v[2], bm_v[1]),
        (bm_v[4], bm_v[5], bm_v[6], bm_v[7]),
        (bm_v[0], bm_v[1], bm_v[5], bm_v[4]),
        (bm_v[1], bm_v[2], bm_v[6], bm_v[5]),
        (bm_v[2], bm_v[3], bm_v[7], bm_v[6]),
        (bm_v[3], bm_v[0], bm_v[4], bm_v[7]),
    ]
    for f_verts in faces:
        f = bm.faces.new(f_verts)
        f.material_index = mat_index
        f.smooth = False

def create_cylinder_mesh(bm, center_start, center_end, radius, segments=16, mat_index=0):
    v_dir = center_end - center_start
    length = v_dir.length
    if length == 0:
        return
    
    z_axis = v_dir.normalized()
    if abs(z_axis.z) < 0.9:
        x_axis = z_axis.cross(Vector((0, 0, 1))).normalized()
    else:
        x_axis = z_axis.cross(Vector((1, 0, 0))).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    ring1 = []
    ring2 = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle) * radius
        sin_a = math.sin(angle) * radius
        
        offset = x_axis * cos_a + y_axis * sin_a
        ring1.append(bm.verts.new(center_start + offset))
        ring2.append(bm.verts.new(center_end + offset))
        
    c1 = bm.verts.new(center_start)
    c2 = bm.verts.new(center_end)
    
    for i in range(segments):
        next_i = (i + 1) % segments
        f_side = bm.faces.new((ring1[i], ring1[next_i], ring2[next_i], ring2[i]))
        f_side.material_index = mat_index
        f_side.smooth = True
        
        f_b = bm.faces.new((c1, ring1[next_i], ring1[i]))
        f_b.material_index = mat_index
        f_b.smooth = True
        
        f_t = bm.faces.new((c2, ring2[i], ring2[next_i]))
        f_t.material_index = mat_index
        f_t.smooth = True

# --- Staircase Dimensions & Parameters ---
W_FLIGHT = 1.10
GAP = 0.16
N_STEPS = 9
H_LANDING = 1.60
H_STEP = H_LANDING / N_STEPS # 0.177778
TREAD_DEPTH = 0.28
TREAD_THICK = 0.04
NOSING = 0.025
LANDING_DEPTH = 1.25

STRINGER_W = 0.06
STRINGER_H = 0.22

GLASS_THICK = 0.015
GLASS_H = 1.00
HANDRAIL_R = 0.024
SHOE_H = 0.06
SHOE_W = 0.035

# Shift origin to center of staircase layout on XY
X_CENTER = (2 * W_FLIGHT + GAP) / 2.0  # 1.18
Y_CENTER = (8 * TREAD_DEPTH + LANDING_DEPTH) / 2.0 # 1.745

X_F1_OUT = 0.0 - X_CENTER
X_F1_IN = W_FLIGHT - X_CENTER
X_F2_IN = (W_FLIGHT + GAP) - X_CENTER
X_F2_OUT = (2 * W_FLIGHT + GAP) - X_CENTER

Y_START_F1 = 0.0 - Y_CENTER
Y_LAND_START = (8 * TREAD_DEPTH) - Y_CENTER
Y_LAND_END = Y_LAND_START + LANDING_DEPTH

# --------------------------------------------------------------------
# 1. TREADS & STEP SUPPORT BRACKETS
# --------------------------------------------------------------------
# Flight 1 Treads
for i in range(8):
    y_start = Y_START_F1 + i * TREAD_DEPTH
    y_end = Y_START_F1 + (i + 1) * TREAD_DEPTH + NOSING
    z_top = (i + 1) * H_STEP
    z_bot = z_top - TREAD_THICK
    
    # Tread Slab
    create_box_mesh(bm, (X_F1_OUT, y_start, z_bot), (X_F1_IN, y_end, z_top), mat_index=2)
    # Under-tread Support Plate
    create_box_mesh(bm, (X_F1_OUT - 0.01, y_start + 0.05, z_bot - 0.025), (X_F1_IN + 0.01, y_start + 0.23, z_bot), mat_index=0)

# Intermediate Landing Slab
create_box_mesh(bm, (X_F1_OUT, Y_LAND_START, H_LANDING - 0.06), (X_F2_OUT, Y_LAND_END, H_LANDING), mat_index=2)

# Flight 2 Treads
for i in range(8):
    y_start = Y_LAND_START - (i + 1) * TREAD_DEPTH - NOSING
    y_end = Y_LAND_START - i * TREAD_DEPTH
    z_top = H_LANDING + (i + 1) * H_STEP
    z_bot = z_top - TREAD_THICK
    
    # Tread Slab
    create_box_mesh(bm, (X_F2_IN, y_start, z_bot), (X_F2_OUT, y_end, z_top), mat_index=2)
    # Under-tread Support Plate
    create_box_mesh(bm, (X_F2_IN - 0.01, y_end - 0.23, z_bot - 0.025), (X_F2_OUT + 0.01, y_end - 0.05, z_bot), mat_index=0)

# Upper Floor Exit Platform
create_box_mesh(bm, (X_F2_IN, Y_START_F1 - 0.50, H_LANDING * 2 - 0.06), (X_F2_OUT, Y_START_F1, H_LANDING * 2), mat_index=2)

# --------------------------------------------------------------------
# 2. STRUCTURAL FRAMING (Navy/Purple Beams & Columns)
# --------------------------------------------------------------------
# Flight 1 Stringers
p1_f1_out = (X_F1_OUT - STRINGER_W / 2.0, Y_START_F1 - 0.10, -0.05)
p2_f1_out = (X_F1_OUT - STRINGER_W / 2.0, Y_LAND_START, H_LANDING - 0.15)
create_sloped_box_mesh(bm, p1_f1_out, p2_f1_out, STRINGER_W, STRINGER_H, mat_index=0)

p1_f1_in = (X_F1_IN + STRINGER_W / 2.0, Y_START_F1 - 0.10, -0.05)
p2_f1_in = (X_F1_IN + STRINGER_W / 2.0, Y_LAND_START, H_LANDING - 0.15)
create_sloped_box_mesh(bm, p1_f1_in, p2_f1_in, STRINGER_W, STRINGER_H, mat_index=0)

# Flight 2 Stringers
p1_f2_out = (X_F2_OUT + STRINGER_W / 2.0, Y_LAND_START, H_LANDING - 0.15)
p2_f2_out = (X_F2_OUT + STRINGER_W / 2.0, Y_START_F1 - 0.10, H_LANDING * 2 - 0.15)
create_sloped_box_mesh(bm, p1_f2_out, p2_f2_out, STRINGER_W, STRINGER_H, mat_index=0)

p1_f2_in = (X_F2_IN - STRINGER_W / 2.0, Y_LAND_START, H_LANDING - 0.15)
p2_f2_in = (X_F2_IN - STRINGER_W / 2.0, Y_START_F1 - 0.10, H_LANDING * 2 - 0.15)
create_sloped_box_mesh(bm, p1_f2_in, p2_f2_in, STRINGER_W, STRINGER_H, mat_index=0)

# Landing Support Structure
z_beam_bot = H_LANDING - 0.22
z_beam_top = H_LANDING - 0.06

# Perimeter Landing Box Beams
create_box_mesh(bm, (X_F1_OUT - 0.08, Y_LAND_START, z_beam_bot), (X_F1_OUT, Y_LAND_END, z_beam_top), mat_index=0)
create_box_mesh(bm, (X_F2_OUT, Y_LAND_START, z_beam_bot), (X_F2_OUT + 0.08, Y_LAND_END, z_beam_top), mat_index=0)
create_box_mesh(bm, (X_F1_OUT - 0.08, Y_LAND_END, z_beam_bot), (X_F2_OUT + 0.08, Y_LAND_END + 0.08, z_beam_top), mat_index=0)
create_box_mesh(bm, (X_F1_IN, Y_LAND_START - 0.08, z_beam_bot), (X_F2_IN, Y_LAND_START, z_beam_top), mat_index=0)

# Landing Under-Joists
for y_j in [Y_LAND_START + 0.35, Y_LAND_START + 0.65, Y_LAND_START + 0.95]:
    create_box_mesh(bm, (X_F1_OUT, y_j - 0.03, z_beam_bot), (X_F2_OUT, y_j + 0.03, z_beam_top), mat_index=0)

# Vertical Support Columns under Landing
col_r = 0.045
col_z_top = z_beam_bot
col_positions = [
    (X_F1_OUT - 0.04, Y_LAND_END - 0.04),
    (X_F2_OUT + 0.04, Y_LAND_END - 0.04),
    (X_F1_OUT - 0.04, Y_LAND_START + 0.04),
    (X_F2_OUT + 0.04, Y_LAND_START + 0.04),
]
for cx, cy in col_positions:
    create_cylinder_mesh(bm, Vector((cx, cy, 0.0)), Vector((cx, cy, col_z_top)), col_r, segments=20, mat_index=0)

# --------------------------------------------------------------------
# 3. SEMI-TRANSPARENT BROWNISH GLASS BALUSTRADES
# --------------------------------------------------------------------
# Glass Positions
X_GLASS_F1_OUT = X_F1_OUT - 0.05
X_GLASS_F1_IN = X_F1_IN + 0.05
X_GLASS_F2_IN = X_F2_IN - 0.05
X_GLASS_F2_OUT = X_F2_OUT + 0.05

# Flight 1 Outer Glass
p1_g1_out = (Y_START_F1, 0.08)
p2_g1_out = (Y_LAND_START, H_LANDING + 0.08)
create_sloped_glass_panel_y(bm, p1_g1_out, p2_g1_out, GLASS_THICK, GLASS_H, X_GLASS_F1_OUT, mat_index=1)

# Flight 1 Inner Glass
create_sloped_glass_panel_y(bm, p1_g1_out, p2_g1_out, GLASS_THICK, GLASS_H, X_GLASS_F1_IN, mat_index=1)

# Landing Outer Left Glass
create_sloped_glass_panel_y(bm, (Y_LAND_START, H_LANDING + 0.08), (Y_LAND_END, H_LANDING + 0.08), GLASS_THICK, GLASS_H, X_GLASS_F1_OUT, mat_index=1)

# Landing Rear Glass
p1_g_rear = (X_GLASS_F1_OUT, H_LANDING + 0.08)
p2_g_rear = (X_GLASS_F2_OUT, H_LANDING + 0.08)
create_sloped_glass_panel_x(bm, p1_g_rear, p2_g_rear, GLASS_THICK, GLASS_H, Y_LAND_END + 0.01, mat_index=1)

# Landing Outer Right Glass
create_sloped_glass_panel_y(bm, (Y_LAND_START, H_LANDING + 0.08), (Y_LAND_END, H_LANDING + 0.08), GLASS_THICK, GLASS_H, X_GLASS_F2_OUT, mat_index=1)

# Flight 2 Outer Glass
p1_g2_out = (Y_LAND_START, H_LANDING + 0.08)
p2_g2_out = (Y_START_F1 - 0.30, H_LANDING * 2 + 0.08)
create_sloped_glass_panel_y(bm, p1_g2_out, p2_g2_out, GLASS_THICK, GLASS_H, X_GLASS_F2_OUT, mat_index=1)

# Flight 2 Inner Glass
create_sloped_glass_panel_y(bm, p1_g2_out, p2_g2_out, GLASS_THICK, GLASS_H, X_GLASS_F2_IN, mat_index=1)

# Landing Inner Gap Glass Panel
p1_g_gap = (X_GLASS_F1_IN, H_LANDING + 0.08)
p2_g_gap = (X_GLASS_F2_IN, H_LANDING + 0.08)
create_sloped_glass_panel_x(bm, p1_g_gap, p2_g_gap, GLASS_THICK, GLASS_H, Y_LAND_START - 0.01, mat_index=1)

# --------------------------------------------------------------------
# 4. HARDWARE FITTINGS, CHANNEL SHOES & TOP HANDRAILS
# --------------------------------------------------------------------
# Bottom Shoe Channels for Glass Panels
# Flight 1 Outer Shoe
create_sloped_box_mesh(bm, (X_GLASS_F1_OUT, Y_START_F1, 0.08), (X_GLASS_F1_OUT, Y_LAND_START, H_LANDING + 0.08), SHOE_W, SHOE_H, mat_index=3)
# Flight 1 Inner Shoe
create_sloped_box_mesh(bm, (X_GLASS_F1_IN, Y_START_F1, 0.08), (X_GLASS_F1_IN, Y_LAND_START, H_LANDING + 0.08), SHOE_W, SHOE_H, mat_index=3)

# Landing Left Shoe
create_box_mesh(bm, (X_GLASS_F1_OUT - SHOE_W/2, Y_LAND_START, H_LANDING + 0.08), (X_GLASS_F1_OUT + SHOE_W/2, Y_LAND_END, H_LANDING + 0.08 + SHOE_H), mat_index=3)
# Landing Rear Shoe
create_box_mesh(bm, (X_GLASS_F1_OUT, Y_LAND_END + 0.01 - SHOE_W/2, H_LANDING + 0.08), (X_GLASS_F2_OUT, Y_LAND_END + 0.01 + SHOE_W/2, H_LANDING + 0.08 + SHOE_H), mat_index=3)
# Landing Right Shoe
create_box_mesh(bm, (X_GLASS_F2_OUT - SHOE_W/2, Y_LAND_START, H_LANDING + 0.08), (X_GLASS_F2_OUT + SHOE_W/2, Y_LAND_END, H_LANDING + 0.08 + SHOE_H), mat_index=3)

# Flight 2 Outer Shoe
create_sloped_box_mesh(bm, (X_GLASS_F2_OUT, Y_LAND_START, H_LANDING + 0.08), (X_GLASS_F2_OUT, Y_START_F1 - 0.30, H_LANDING * 2 + 0.08), SHOE_W, SHOE_H, mat_index=3)
# Flight 2 Inner Shoe
create_sloped_box_mesh(bm, (X_GLASS_F2_IN, Y_LAND_START, H_LANDING + 0.08), (X_GLASS_F2_IN, Y_START_F1 - 0.30, H_LANDING * 2 + 0.08), SHOE_W, SHOE_H, mat_index=3)

# Top Handrail Cap Tubes
# Flight 1 Outer Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F1_OUT, Y_START_F1, 0.08 + GLASS_H)), Vector((X_GLASS_F1_OUT, Y_LAND_START, H_LANDING + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)
# Flight 1 Inner Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F1_IN, Y_START_F1, 0.08 + GLASS_H)), Vector((X_GLASS_F1_IN, Y_LAND_START, H_LANDING + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)

# Landing Left Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F1_OUT, Y_LAND_START, H_LANDING + 0.08 + GLASS_H)), Vector((X_GLASS_F1_OUT, Y_LAND_END, H_LANDING + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)
# Landing Rear Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F1_OUT, Y_LAND_END + 0.01, H_LANDING + 0.08 + GLASS_H)), Vector((X_GLASS_F2_OUT, Y_LAND_END + 0.01, H_LANDING + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)
# Landing Right Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F2_OUT, Y_LAND_END, H_LANDING + 0.08 + GLASS_H)), Vector((X_GLASS_F2_OUT, Y_LAND_START, H_LANDING + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)

# Flight 2 Outer Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F2_OUT, Y_LAND_START, H_LANDING + 0.08 + GLASS_H)), Vector((X_GLASS_F2_OUT, Y_START_F1 - 0.30, H_LANDING * 2 + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)
# Flight 2 Inner Handrail
create_cylinder_mesh(bm, Vector((X_GLASS_F2_IN, Y_LAND_START, H_LANDING + 0.08 + GLASS_H)), Vector((X_GLASS_F2_IN, Y_START_F1 - 0.30, H_LANDING * 2 + 0.08 + GLASS_H)), HANDRAIL_R, mat_index=3)

# Standoff Hardware Pins Connecting Glass to Framing
pin_r = 0.016
# Flight 1 Standoff Pins
for i in range(4):
    y_p = Y_START_F1 + 0.3 + i * 0.55
    z_p = (y_p - Y_START_F1) * (H_LANDING / (Y_LAND_START - Y_START_F1)) + 0.12
    # Outer side pin
    create_cylinder_mesh(bm, Vector((X_F1_OUT - STRINGER_W / 2.0, y_p, z_p)), Vector((X_GLASS_F1_OUT, y_p, z_p)), pin_r, mat_index=3)
    # Inner side pin
    create_cylinder_mesh(bm, Vector((X_F1_IN + STRINGER_W / 2.0, y_p, z_p)), Vector((X_GLASS_F1_IN, y_p, z_p)), pin_r, mat_index=3)

# Flight 2 Standoff Pins
for i in range(4):
    y_p = Y_LAND_START - 0.3 - i * 0.55
    z_p = H_LANDING + (Y_LAND_START - y_p) * (H_LANDING / (Y_LAND_START - Y_START_F1)) + 0.12
    # Outer side pin
    create_cylinder_mesh(bm, Vector((X_F2_OUT + STRINGER_W / 2.0, y_p, z_p)), Vector((X_GLASS_F2_OUT, y_p, z_p)), pin_r, mat_index=3)
    # Inner side pin
    create_cylinder_mesh(bm, Vector((X_F2_IN - STRINGER_W / 2.0, y_p, z_p)), Vector((X_GLASS_F2_IN, y_p, z_p)), pin_r, mat_index=3)

# --------------------------------------------------------------------
# 5. FINAL MESH CONVERSION & SCENE ORGANIZATION
# --------------------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

mesh_data = bpy.data.meshes.new("UStaircase_Mesh")
bm.to_mesh(mesh_data)
bm.free()

staircase_obj = bpy.data.objects.new("UStaircase", mesh_data)
bpy.context.collection.objects.link(staircase_obj)

# Attach Materials
staircase_obj.data.materials.append(mat_frame)
staircase_obj.data.materials.append(mat_glass)
staircase_obj.data.materials.append(mat_tread)
staircase_obj.data.materials.append(mat_hw)

# Set Context Active Object
bpy.context.view_layer.objects.active = staircase_obj
staircase_obj.select_set(True)
staircase_obj.location = (0, 0, 0)