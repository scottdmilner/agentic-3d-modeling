import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects and materials from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Material creation helper
def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Materials reflecting light tan frame, cream sash, white slats, and metal accents
mat_outer_frame = create_material("Wood_Frame_Tan", (0.78, 0.68, 0.54, 1.0), roughness=0.45)
mat_inner_sash  = create_material("Wood_Sash_Cream", (0.91, 0.87, 0.80, 1.0), roughness=0.35)
mat_slat        = create_material("Blind_Slat_White", (0.96, 0.95, 0.93, 1.0), roughness=0.25)
mat_hardware    = create_material("Metal_Hardware", (0.60, 0.60, 0.62, 1.0), roughness=0.20, metallic=0.9)
mat_cord        = create_material("Cord_Fabric", (0.90, 0.88, 0.84, 1.0), roughness=0.75)

materials = [mat_outer_frame, mat_inner_sash, mat_slat, mat_hardware, mat_cord]

mesh_data = bpy.data.meshes.new("Window_Mesh")
for mat in materials:
    mesh_data.materials.append(mat)

bm = bmesh.new()

# Geometric primitive helpers
def add_box(bm, center, size, mat_idx=0):
    cx, cy, cz = center
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    
    v1 = bm.verts.new((cx - dx, cy - dy, cz - dz))
    v2 = bm.verts.new((cx + dx, cy - dy, cz - dz))
    v3 = bm.verts.new((cx + dx, cy + dy, cz - dz))
    v4 = bm.verts.new((cx - dx, cy + dy, cz - dz))
    v5 = bm.verts.new((cx - dx, cy - dy, cz + dz))
    v6 = bm.verts.new((cx + dx, cy - dy, cz + dz))
    v7 = bm.verts.new((cx + dx, cy + dy, cz + dz))
    v8 = bm.verts.new((cx - dx, cy + dy, cz + dz))
    
    faces = [
        (v1, v4, v3, v2),
        (v5, v6, v7, v8),
        (v1, v2, v6, v5),
        (v2, v3, v7, v6),
        (v3, v4, v8, v7),
        (v4, v1, v5, v8)
    ]
    for f_verts in faces:
        f = bm.faces.new(f_verts)
        f.material_index = mat_idx

def add_slat(bm, center, width, depth, thickness, tilt_angle, mat_idx=2):
    cx, cy, cz = center
    hw = width / 2.0
    hd = depth / 2.0
    ht = thickness / 2.0
    
    cos_a = math.cos(tilt_angle)
    sin_a = math.sin(tilt_angle)
    
    num_sub = 4
    pts_bot = []
    pts_top = []
    for i in range(num_sub + 1):
        u = i / num_sub
        y_loc = -hd + u * depth
        z_curve = 0.0025 * math.sin(u * math.pi)
        pts_bot.append((y_loc, z_curve - ht))
        pts_top.append((y_loc, z_curve + ht))
        
    def rot(y, z):
        return (cy + y * cos_a - z * sin_a, cz + y * sin_a + z * cos_a)
        
    v_left = []
    v_right = []
    
    for y, z in pts_bot + list(reversed(pts_top)):
        ry, rz = rot(y, z)
        v_left.append(bm.verts.new((cx - hw, ry, rz)))
        v_right.append(bm.verts.new((cx + hw, ry, rz)))
        
    n = len(v_left)
    for i in range(n):
        i_next = (i + 1) % n
        f = bm.faces.new([v_left[i], v_right[i], v_right[i_next], v_left[i_next]])
        f.material_index = mat_idx
        
    f_l = bm.faces.new(v_left)
    f_l.material_index = mat_idx
    f_r = bm.faces.new(list(reversed(v_right)))
    f_r.material_index = mat_idx

def add_cylinder(bm, center, radius, height, axis='Z', sides=10, mat_idx=3):
    cx, cy, cz = center
    hh = height / 2.0
    b_verts = []
    t_verts = []
    for i in range(sides):
        ang = 2.0 * math.pi * i / sides
        ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
        if axis == 'Z':
            b_verts.append(bm.verts.new((cx + ca, cy + sa, cz - hh)))
            t_verts.append(bm.verts.new((cx + ca, cy + sa, cz + hh)))
        elif axis == 'Y':
            b_verts.append(bm.verts.new((cx + ca, cy - hh, cz + sa)))
            t_verts.append(bm.verts.new((cx + ca, cy + hh, cz + sa)))
        elif axis == 'X':
            b_verts.append(bm.verts.new((cx - hh, cy + ca, cz + sa)))
            t_verts.append(bm.verts.new((cx + hh, cy + ca, cz + sa)))
            
    for i in range(sides):
        i_n = (i + 1) % sides
        f = bm.faces.new([b_verts[i], b_verts[i_n], t_verts[i_n], t_verts[i]])
        f.material_index = mat_idx
    f_b = bm.faces.new(list(reversed(b_verts)))
    f_b.material_index = mat_idx
    f_t = bm.faces.new(t_verts)
    f_t.material_index = mat_idx

# Main Dimensions
WIN_W = 2.50
WIN_H = 1.45
FRAME_D = 0.11
FRAME_T = 0.055
NUM_PANELS = 4

# Outer Frame
# Top Header
add_box(bm, (0, 0, WIN_H / 2.0 - FRAME_T / 2.0), (WIN_W, FRAME_D, FRAME_T), mat_idx=0)
# Outer Sides
add_box(bm, (-WIN_W / 2.0 + FRAME_T / 2.0, 0, -FRAME_T / 2.0), (FRAME_T, FRAME_D, WIN_H - FRAME_T), mat_idx=0)
add_box(bm, (WIN_W / 2.0 - FRAME_T / 2.0, 0, -FRAME_T / 2.0), (FRAME_T, FRAME_D, WIN_H - FRAME_T), mat_idx=0)

# Bottom Projecting Window Sill
SILL_D = FRAME_D + 0.05
SILL_W = WIN_W + 0.10
SILL_H = 0.06
add_box(bm, (0, 0.015, -WIN_H / 2.0 - SILL_H / 2.0 + 0.02), (SILL_W, SILL_D, SILL_H), mat_idx=0)

# Vertical Mullions dividing into multiple panels
inner_w = WIN_W - 2.0 * FRAME_T
inner_h = WIN_H - FRAME_T - 0.02
MULLION_T = 0.038
MULLION_D = FRAME_D - 0.01

avail_w = inner_w - (NUM_PANELS - 1) * MULLION_T
panel_w = avail_w / NUM_PANELS

x_start = -inner_w / 2.0

for i in range(NUM_PANELS - 1):
    m_x = x_start + (i + 1) * panel_w + i * MULLION_T + MULLION_T / 2.0
    add_box(bm, (m_x, 0, -FRAME_T / 2.0), (MULLION_T, MULLION_D, inner_h), mat_idx=0)

# Panel Sashes & Louvered Blinds
SLAT_COUNT = 38
SLAT_TILT = math.radians(26)
SLAT_DEPTH = 0.035
SLAT_THICKNESS = 0.0016

for i in range(NUM_PANELS):
    px = x_start + i * (panel_w + MULLION_T) + panel_w / 2.0
    py = 0.0
    pz = -FRAME_T / 2.0
    
    # Wooden Sash Frame for this panel
    sash_t = 0.032
    sash_d = 0.045
    sash_w = panel_w
    sash_h = inner_h
    
    # Sash Rails and Stiles
    add_box(bm, (px, py, pz + sash_h / 2.0 - sash_t / 2.0), (sash_w, sash_d, sash_t), mat_idx=1)
    add_box(bm, (px, py, pz - sash_h / 2.0 + sash_t / 2.0), (sash_w, sash_d, sash_t), mat_idx=1)
    add_box(bm, (px - sash_w / 2.0 + sash_t / 2.0, py, pz), (sash_t, sash_d, sash_h - 2.0 * sash_t), mat_idx=1)
    add_box(bm, (px + sash_w / 2.0 - sash_t / 2.0, py, pz), (sash_t, sash_d, sash_h - 2.0 * sash_t), mat_idx=1)
    
    # Window Latches / Metal Handles
    add_box(bm, (px, py - sash_d / 2.0 - 0.008, pz - sash_h / 2.0 + sash_t + 0.03), (0.02, 0.016, 0.04), mat_idx=3)
    add_cylinder(bm, (px, py - sash_d / 2.0 - 0.018, pz - sash_h / 2.0 + sash_t + 0.04), 0.006, 0.06, axis='Z', mat_idx=3)

    # Louver Assembly inside Sash opening
    open_w = sash_w - 2.0 * sash_t
    open_h = sash_h - 2.0 * sash_t
    
    # Blind Headrail & Bottom Rail
    add_box(bm, (px, py, pz + open_h / 2.0 - 0.015), (open_w - 0.004, 0.038, 0.03), mat_idx=1)
    add_box(bm, (px, py, pz - open_h / 2.0 + 0.015), (open_w - 0.004, 0.035, 0.02), mat_idx=1)
    
    # Horizontal Slats forming finely-ribbed surface
    slat_w = open_w - 0.008
    z_top = pz + open_h / 2.0 - 0.04
    z_bot = pz - open_h / 2.0 + 0.035
    
    for s in range(SLAT_COUNT):
        factor = s / (SLAT_COUNT - 1)
        sz = z_bot + factor * (z_top - z_bot)
        add_slat(bm, (px, py, sz), slat_w, SLAT_DEPTH, SLAT_THICKNESS, SLAT_TILT, mat_idx=2)
        
    # Vertical Ladder Cords
    for cord_x_offset in [-open_w * 0.28, open_w * 0.28]:
        cx = px + cord_x_offset
        add_cylinder(bm, (cx, py + 0.016, pz), 0.0015, open_h - 0.05, axis='Z', sides=6, mat_idx=4)
        add_cylinder(bm, (cx, py - 0.016, pz), 0.0015, open_h - 0.05, axis='Z', sides=6, mat_idx=4)
        
    # Tilt Control Wand on the side
    wand_x = px + open_w / 2.0 - 0.015
    add_cylinder(bm, (wand_x, py - 0.022, pz + open_h * 0.20), 0.004, open_h * 0.55, axis='Z', sides=8, mat_idx=4)
    add_cylinder(bm, (wand_x, py - 0.022, pz - open_h * 0.075), 0.007, 0.05, axis='Z', sides=8, mat_idx=3)

# Finalize mesh
bm.to_mesh(mesh_data)
bm.free()

# Create final object in scene
window_obj = bpy.data.objects.new("Rectangular_Louvered_Window", mesh_data)
bpy.context.collection.objects.link(window_obj)

# Enable smooth shading for slats and round hardware elements
for polygon in mesh_data.polygons:
    if polygon.material_index in (2, 3, 4):
        polygon.use_smooth = True

# Center object at origin
window_obj.location = (0, 0, 0)