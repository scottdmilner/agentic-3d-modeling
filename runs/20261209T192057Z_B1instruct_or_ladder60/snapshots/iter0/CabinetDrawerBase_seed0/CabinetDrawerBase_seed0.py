import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ------------------------------------------------------------------------------
# Scene Cleanup
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Remove remaining orphan meshes/materials if any
for m in bpy.data.meshes:
    bpy.data.meshes.remove(m)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ------------------------------------------------------------------------------
# Materials Setup (Rich Dark Wood & Metal Accents)
# ------------------------------------------------------------------------------
mat_wood = bpy.data.materials.new(name="DarkWalnutWood")
mat_wood.use_nodes = True
nodes_w = mat_wood.node_tree.nodes
bsdf_w = nodes_w.get("Principled BSDF")
if bsdf_w:
    bsdf_w.inputs['Base Color'].default_value = (0.08, 0.045, 0.025, 1.0)
    bsdf_w.inputs['Roughness'].default_value = 0.32

mat_metal = bpy.data.materials.new(name="BrushedBronze")
mat_metal.use_nodes = True
nodes_m = mat_metal.node_tree.nodes
bsdf_m = nodes_m.get("Principled BSDF")
if bsdf_m:
    bsdf_m.inputs['Base Color'].default_value = (0.22, 0.20, 0.18, 1.0)
    bsdf_m.inputs['Metallic'].default_value = 0.92
    bsdf_m.inputs['Roughness'].default_value = 0.28

# ------------------------------------------------------------------------------
# Helper Geometry Functions
# ------------------------------------------------------------------------------
def add_cuboid(bm, p0, p1, p2, p3, p4, p5, p6, p7):
    """
    Adds a 6-sided cuboid block defined by 8 corner vertices.
    p0..p3: bottom face (CCW from left-front)
    p4..p7: top face (CCW from left-front)
    """
    v0 = bm.verts.new(p0)
    v1 = bm.verts.new(p1)
    v2 = bm.verts.new(p2)
    v3 = bm.verts.new(p3)
    v4 = bm.verts.new(p4)
    v5 = bm.verts.new(p5)
    v6 = bm.verts.new(p6)
    v7 = bm.verts.new(p7)

    bm.faces.new((v0, v3, v2, v1))  # Bottom
    bm.faces.new((v4, v5, v6, v7))  # Top
    bm.faces.new((v0, v1, v5, v4))  # Front (-Y)
    bm.faces.new((v1, v2, v6, v5))  # Right (+X)
    bm.faces.new((v2, v3, v7, v6))  # Back (+Y)
    bm.faces.new((v3, v0, v4, v7))  # Left (-X)

def make_block(bm, x0, x1, y0, y1, z0, z1):
    """Creates a simple axis-aligned rectangular block."""
    xl, xh = min(x0, x1), max(x0, x1)
    yl, yh = min(y0, y1), max(y0, y1)
    zl, zh = min(z0, z1), max(z0, z1)
    p0 = (xl, yl, zl)
    p1 = (xh, yl, zl)
    p2 = (xh, yh, zl)
    p3 = (xl, yh, zl)
    p4 = (xl, yl, zh)
    p5 = (xh, yl, zh)
    p6 = (xh, yh, zh)
    p7 = (xl, yh, zh)
    add_cuboid(bm, p0, p1, p2, p3, p4, p5, p6, p7)

# ------------------------------------------------------------------------------
# 1. Main Drawer Box Mesh (Dovetailed Walls & Dado Slot)
# ------------------------------------------------------------------------------
W = 0.42           # Total Width (X)
D = 0.48           # Total Depth (Y)
Hf = 0.14          # Front Height (Z)
Hb = 0.15          # Back Height (Z)
Hs = 0.10          # Min Side Height (Z)
t = 0.015          # Wall Thickness
dado_z0 = 0.012    # Dado slot bottom Z
dado_z1 = 0.018    # Dado slot top Z
dado_d = 0.006     # Dado slot depth
num_tails = 3      # Dovetails per corner

box_mesh = bpy.data.meshes.new("DrawerBoxMesh")
box_obj = bpy.data.objects.new("DrawerBox", box_mesh)
bpy.context.collection.objects.link(box_obj)

bm = bmesh.new()

# Corner dovetail generator helper
def build_dovetail_corner(corner_idx):
    # Determine corner bounds
    if corner_idx == 0:   # Left-Front
        xl, xh = -W/2, -W/2 + t
        yl, yh = -D/2, -D/2 + t
        H = Hf
        outer_p = (-W/2, -D/2)
    elif corner_idx == 1: # Right-Front
        xl, xh = W/2 - t, W/2
        yl, yh = -D/2, -D/2 + t
        H = Hf
        outer_p = (W/2, -D/2)
    elif corner_idx == 2: # Right-Back
        xl, xh = W/2 - t, W/2
        yl, yh = D/2 - t, D/2
        H = Hb
        outer_p = (W/2, D/2)
    else:                 # Left-Back
        xl, xh = -W/2, -W/2 + t
        yl, yh = D/2 - t, D/2
        H = Hb
        outer_p = (-W/2, D/2)

    h_tail_out = 0.028
    h_tail_in = 0.018

    # Calculate tail centers and Z ranges
    tail_z = []
    for i in range(num_tails):
        zc = (i + 0.5) * (H / num_tails)
        tail_z.append((zc, zc - h_tail_out/2, zc + h_tail_out/2, zc - h_tail_in/2, zc + h_tail_in/2))

    # Build sequence of blocks (Pins and Tails alternating)
    z_curr_out = 0.0
    z_curr_in = 0.0

    for i in range(num_tails):
        zc, t_bot_out, t_top_out, t_bot_in, t_top_in = tail_z[i]

        # Pin block below tail
        p_bot_o, p_bot_i = z_curr_out, z_curr_in
        p_top_o, p_top_i = t_bot_out, t_bot_in

        # Assign Z coordinates to the 4 corners of the cuboid based on proximity to outer corner
        def get_z_corner(px, py, zo, zi):
            return zo if (abs(px - outer_p[0]) < 0.001 and abs(py - outer_p[1]) < 0.001) else zi

        # Add Pin block
        p0 = (xl, yl, get_z_corner(xl, yl, p_bot_o, p_bot_i))
        p1 = (xh, yl, get_z_corner(xh, yl, p_bot_o, p_bot_i))
        p2 = (xh, yh, get_z_corner(xh, yh, p_bot_o, p_bot_i))
        p3 = (xl, yh, get_z_corner(xl, yh, p_bot_o, p_bot_i))
        p4 = (xl, yl, get_z_corner(xl, yl, p_top_o, p_top_i))
        p5 = (xh, yl, get_z_corner(xh, yl, p_top_o, p_top_i))
        p6 = (xh, yh, get_z_corner(xh, yh, p_top_o, p_top_i))
        p7 = (xl, yh, get_z_corner(xl, yh, p_top_o, p_top_i))
        add_cuboid(bm, p0, p1, p2, p3, p4, p5, p6, p7)

        # Add Tail block
        p0 = (xl, yl, get_z_corner(xl, yl, t_bot_out, t_bot_in))
        p1 = (xh, yl, get_z_corner(xh, yl, t_bot_out, t_bot_in))
        p2 = (xh, yh, get_z_corner(xh, yh, t_bot_out, t_bot_in))
        p3 = (xl, yh, get_z_corner(xl, yh, t_bot_out, t_bot_in))
        p4 = (xl, yl, get_z_corner(xl, yl, t_top_out, t_top_in))
        p5 = (xh, yl, get_z_corner(xh, yl, t_top_out, t_top_in))
        p6 = (xh, yh, get_z_corner(xh, yh, t_top_out, t_top_in))
        p7 = (xl, yh, get_z_corner(xl, yh, t_top_out, t_top_in))
        add_cuboid(bm, p0, p1, p2, p3, p4, p5, p6, p7)

        z_curr_out = t_top_out
        z_curr_in = t_top_in

    # Top Pin block
    p0 = (xl, yl, get_z_corner(xl, yl, z_curr_out, z_curr_in))
    p1 = (xh, yl, get_z_corner(xh, yl, z_curr_out, z_curr_in))
    p2 = (xh, yh, get_z_corner(xh, yh, z_curr_out, z_curr_in))
    p3 = (xl, yh, get_z_corner(xl, yh, z_curr_out, z_curr_in))
    p4 = (xl, yl, H)
    p5 = (xh, yl, H)
    p6 = (xh, yh, H)
    p7 = (xl, yh, H)
    add_cuboid(bm, p0, p1, p2, p3, p4, p5, p6, p7)

for c in range(4):
    build_dovetail_corner(c)

# Front Wall Main Body
# Below Dado
make_block(bm, -W/2 + t, W/2 - t, -D/2, -D/2 + t, 0.0, dado_z0)
# At Dado (indented on interior face)
make_block(bm, -W/2 + t, W/2 - t, -D/2, -D/2 + t - dado_d, dado_z0, dado_z1)
# Above Dado
make_block(bm, -W/2 + t, W/2 - t, -D/2, -D/2 + t, dado_z1, Hf)

# Back Wall Main Body
# Below Dado
make_block(bm, -W/2 + t, W/2 - t, D/2 - t, D/2, 0.0, dado_z0)
# At Dado
make_block(bm, -W/2 + t, W/2 - t, D/2 - t + dado_d, D/2, dado_z0, dado_z1)
# Above Dado
make_block(bm, -W/2 + t, W/2 - t, D/2 - t, D/2, dado_z1, Hb)

# Side Walls (Left and Right) with gentle scooped top profile
def build_side_wall(is_left=True):
    x0 = -W/2 if is_left else W/2 - t
    x1 = -W/2 + t if is_left else W/2
    
    # Dado Y-inward adjustment
    x_in_dado = (-W/2 + t - dado_d) if is_left else (W/2 - t + dado_d)

    y_pts = [-D/2 + t, -D/2 + t + 0.08, D/2 - t - 0.08, D/2 - t]
    z_pts = [Hf, Hs, Hs, Hb]

    for i in range(len(y_pts) - 1):
        ya, yb = y_pts[i], y_pts[i+1]
        za, zb = z_pts[i], z_pts[i+1]

        # Below Dado
        make_block(bm, x0, x1, ya, yb, 0.0, dado_z0)
        # At Dado
        if is_left:
            make_block(bm, x0, x_in_dado, ya, yb, dado_z0, dado_z1)
        else:
            make_block(bm, x_in_dado, x1, ya, yb, dado_z0, dado_z1)
        # Above Dado (sloped top)
        p0 = (x0, ya, dado_z1)
        p1 = (x1, ya, dado_z1)
        p2 = (x1, yb, dado_z1)
        p3 = (x0, yb, dado_z1)
        p4 = (x0, ya, za)
        p5 = (x1, ya, za)
        p6 = (x1, yb, zb)
        p7 = (x0, yb, zb)
        add_cuboid(bm, p0, p1, p2, p3, p4, p5, p6, p7)

build_side_wall(is_left=True)
build_side_wall(is_left=False)

# Clean topology: Weld vertices and remove interior double faces
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

face_map = {}
faces_to_delete = []
for f in bm.faces:
    key = frozenset(f.verts)
    if key in face_map:
        faces_to_delete.append(f)
        faces_to_delete.append(face_map[key])
    else:
        face_map[key] = f

if faces_to_delete:
    bmesh.ops.delete(bm, geom=list(set(faces_to_delete)), context='FACES')

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(box_mesh)
bm.free()

box_obj.data.materials.append(mat_wood)

# ------------------------------------------------------------------------------
# 2. Bottom Panel (Plywood panel inserted in dado slot)
# ------------------------------------------------------------------------------
panel_mesh = bpy.data.meshes.new("BottomPanelMesh")
panel_obj = bpy.data.objects.new("BottomPanel", panel_mesh)
bpy.context.collection.objects.link(panel_obj)

bm = bmesh.new()
px0 = -W/2 + t - dado_d + 0.001
px1 = W/2 - t + dado_d - 0.001
py0 = -D/2 + t - dado_d + 0.001
py1 = D/2 - t + dado_d - 0.001
pz0 = dado_z0 + 0.0005
pz1 = dado_z1 - 0.0005

make_block(bm, px0, px1, py0, py1, pz0, pz1)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(panel_mesh)
bm.free()

panel_obj.data.materials.append(mat_wood)
panel_obj.parent = box_obj

# ------------------------------------------------------------------------------
# 3. Undermount Steel Drawer Glides (Left & Right)
# ------------------------------------------------------------------------------
glides_mesh = bpy.data.meshes.new("DrawerGlidesMesh")
glides_obj = bpy.data.objects.new("DrawerGlides", glides_mesh)
bpy.context.collection.objects.link(glides_obj)

bm = bmesh.new()

def add_glide_rail(x_center):
    rail_w = 0.022
    rail_h = 0.016
    rail_len = D - 0.05
    y_start = -D/2 + 0.025
    y_end = y_start + rail_len
    z_top = -0.001
    z_bot = z_top - rail_h

    rx0 = x_center - rail_w/2
    rx1 = x_center + rail_w/2

    # Outer C-Channel Body
    make_block(bm, rx0, rx1, y_start, y_end, z_bot, z_top)
    
    # Inner sliding track cutout accent
    make_block(bm, rx0 + 0.003, rx1 - 0.003, y_start - 0.002, y_end + 0.002, z_bot - 0.003, z_bot + 0.004)
    
    # Front mounting latch clip
    make_block(bm, x_center - 0.015, x_center + 0.015, y_start, y_start + 0.035, z_bot - 0.004, z_bot + 0.008)

add_glide_rail(x_center = -W/2 + 0.045)
add_glide_rail(x_center = W/2 - 0.045)

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

face_map = {}
faces_to_delete = []
for f in bm.faces:
    key = frozenset(f.verts)
    if key in face_map:
        faces_to_delete.append(f)
        faces_to_delete.append(face_map[key])
    else:
        face_map[key] = f

if faces_to_delete:
    bmesh.ops.delete(bm, geom=list(set(faces_to_delete)), context='FACES')

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(glides_mesh)
bm.free()

glides_obj.data.materials.append(mat_metal)
glides_obj.parent = box_obj

# ------------------------------------------------------------------------------
# 4. Front Cabinet Cup Pull / Shell Handle
# ------------------------------------------------------------------------------
handle_mesh = bpy.data.meshes.new("DrawerHandleMesh")
handle_obj = bpy.data.objects.new("DrawerHandle", handle_mesh)
bpy.context.collection.objects.link(handle_obj)

bm = bmesh.new()

# Shell Hood
hx_w = 0.045   # Half width
hy_front = -D/2 - 0.022
hy_back = -D/2
hz_center = Hf / 2
hz_h = 0.022

segments_u = 8
segments_v = 6

verts_grid = []
for iv in range(segments_v + 1):
    row = []
    v_frac = iv / segments_v
    phi = v_frac * math.pi / 2
    
    curr_z = hz_center + math.sin(phi) * hz_h
    y_pop = math.cos(phi) * 0.022

    for iu in range(segments_u + 1):
        u_frac = iu / segments_u
        theta = (u_frac - 0.5) * math.pi
        
        curr_x = math.sin(theta) * hx_w
        curr_y = hy_back - y_pop * math.cos(theta * 0.5)
        
        v = bm.verts.new((curr_x, curr_y, curr_z))
        row.append(v)
    verts_grid.append(row)

for iv in range(segments_v):
    for iu in range(segments_u):
        v0 = verts_grid[iv][iu]
        v1 = verts_grid[iv][iu+1]
        v2 = verts_grid[iv+1][iu+1]
        v3 = verts_grid[iv+1][iu]
        bm.faces.new((v0, v1, v2, v3))

# Flange rim around cup pull
make_block(bm, -0.052, 0.052, -D/2 - 0.003, -D/2, hz_center - 0.005, hz_center + 0.025)

# Screw heads on flange
def add_screw_head(x_pos):
    sc_r = 0.0035
    sc_y = -D/2 - 0.0045
    sc_z = hz_center + 0.010
    make_block(bm, x_pos - sc_r, x_pos + sc_r, sc_y - 0.001, sc_y + 0.001, sc_z - sc_r, sc_z + sc_r)

add_screw_head(-0.042)
add_screw_head(0.042)

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(handle_mesh)
bm.free()

handle_obj.data.materials.append(mat_metal)
handle_obj.parent = box_obj

# ------------------------------------------------------------------------------
# Final Presentation Setup (Three-Quarter Orientation)
# ------------------------------------------------------------------------------
box_obj.rotation_euler = (math.radians(18), math.radians(-8), math.radians(35))
box_obj.location = (0.0, 0.0, 0.02)
