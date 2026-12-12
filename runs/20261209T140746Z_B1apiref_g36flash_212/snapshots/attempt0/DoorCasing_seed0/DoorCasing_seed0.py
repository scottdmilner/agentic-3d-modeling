import bpy
import bmesh
import math
from mathutils import Vector

# ---------------------------------------------------------
# 1. Clear Default Scene
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. Parameters & Dimensions (Meters)
# ---------------------------------------------------------
# Opening dimensions
OPENING_W = 0.90      # Doorway opening width
OPENING_H = 2.10      # Doorway opening height
JAMB_DEPTH = 0.150    # Wall thickness / jamb depth (Y: -0.075 to +0.075)
JAMB_THICK = 0.018    # Jamb wood thickness

# Reveal and casing placement
REVEAL = 0.006        # Setback between jamb edge and casing
CASING_W = 0.100      # Width of the casing trim
PLINTH_H = 0.200      # Height of plinth blocks at base

# Key coordinates
X_INNER_LEFT = -(OPENING_W / 2.0 + REVEAL)   # -0.456
X_INNER_RIGHT = (OPENING_W / 2.0 + REVEAL)   # +0.456
Z_INNER_TOP = OPENING_H + REVEAL             # 2.106
Y_WALL_FRONT = JAMB_DEPTH / 2.0              # +0.075
Y_WALL_BACK = -JAMB_DEPTH / 2.0              # -0.075

# ---------------------------------------------------------
# 3. 2D Casing Molded Profile Definition
# (u: radial distance from inner reveal to outer margin [0, 0.100])
# (v: protrusion outward from wall surface [0, 0.024])
# ---------------------------------------------------------
PROFILE_POINTS = [
    (0.000, 0.000),  # Back corner against wall (inner reveal)
    (0.000, 0.010),  # Inner jamb reveal edge face
    (0.006, 0.010),  # Inner flat fillet
    (0.010, 0.014),  # Bead start
    (0.016, 0.020),  # Bead peak (rounded trim accent)
    (0.022, 0.014),  # Bead end
    (0.026, 0.012),  # Ogee trough
    (0.040, 0.018),  # Cyma reversa rise
    (0.056, 0.024),  # Main crest peak
    (0.072, 0.014),  # Wide concave sweep
    (0.084, 0.016),  # Outer margin step ridge
    (0.094, 0.016),  # Outer flat face
    (0.100, 0.007),  # Outer chamfer edge
    (0.100, 0.000),  # Back corner against wall (outer margin)
]

# ---------------------------------------------------------
# 4. Helper BMesh Construction Functions
# ---------------------------------------------------------
bm = bmesh.new()

def add_box(bm, x_min, x_max, y_min, y_max, z_min, z_max, smooth=False):
    """Adds a solid axis-aligned box to the bmesh."""
    verts = [
        bm.verts.new((x_min, y_min, z_min)),
        bm.verts.new((x_max, y_min, z_min)),
        bm.verts.new((x_max, y_max, z_min)),
        bm.verts.new((x_min, y_max, z_min)),
        bm.verts.new((x_min, y_min, z_max)),
        bm.verts.new((x_max, y_min, z_max)),
        bm.verts.new((x_max, y_max, z_max)),
        bm.verts.new((x_min, y_max, z_max)),
    ]
    faces = [
        bm.faces.new([verts[0], verts[3], verts[2], verts[1]]), # Bottom
        bm.faces.new([verts[4], verts[5], verts[6], verts[7]]), # Top
        bm.faces.new([verts[0], verts[1], verts[5], verts[4]]), # Front (-Y)
        bm.faces.new([verts[1], verts[2], verts[6], verts[5]]), # Right (+X)
        bm.faces.new([verts[2], verts[3], verts[7], verts[6]]), # Back (+Y)
        bm.faces.new([verts[3], verts[0], verts[4], verts[7]]), # Left (-X)
    ]
    for f in faces:
        f.smooth = smooth
    return verts

def add_plinth_block(bm, x_center, side_sign):
    """Adds a detailed architectural plinth block at the base of vertical casings."""
    w = CASING_W + 0.016         # 0.116 wide
    d_extra = 0.012              # Protrudes beyond casing depth
    x_min = x_center - (w / 2.0)
    x_max = x_center + (w / 2.0)
    
    # Base block
    z0, z1, z2 = 0.000, PLINTH_H - 0.018, PLINTH_H
    y_wall = side_sign * Y_WALL_FRONT
    y_front = side_sign * (Y_WALL_FRONT + 0.024 + d_extra)
    
    # Main block lower vertices
    b0 = bm.verts.new((x_min, y_wall, z0))
    b1 = bm.verts.new((x_max, y_wall, z0))
    b2 = bm.verts.new((x_max, y_front, z0))
    b3 = bm.verts.new((x_min, y_front, z0))
    
    # Mid-height transition vertices
    m0 = bm.verts.new((x_min, y_wall, z1))
    m1 = bm.verts.new((x_max, y_wall, z1))
    m2 = bm.verts.new((x_max, y_front, z1))
    m3 = bm.verts.new((x_min, y_front, z1))
    
    # Top chamfered cap vertices (inset slightly to meet casing profile)
    c_inset = 0.006
    y_top_front = side_sign * (Y_WALL_FRONT + 0.024 + 0.004)
    t0 = bm.verts.new((x_min + c_inset, y_wall, z2))
    t1 = bm.verts.new((x_max - c_inset, y_wall, z2))
    t2 = bm.verts.new((x_max - c_inset, y_top_front, z2))
    t3 = bm.verts.new((x_min + c_inset, y_top_front, z2))
    
    # Faces
    bm.faces.new([b0, b3, b2, b1]) # Bottom
    
    # Lower body faces
    bm.faces.new([b0, b1, m1, m0])
    bm.faces.new([b1, b2, m2, m1])
    bm.faces.new([b2, b3, m3, m2])
    bm.faces.new([b3, b0, m0, m3])
    
    # Chamfered cap faces
    bm.faces.new([m0, m1, t1, t0])
    bm.faces.new([m1, m2, t2, t1])
    bm.faces.new([m2, m3, t3, t2])
    bm.faces.new([m3, m0, t0, t3])
    
    bm.faces.new([t0, t1, t2, t3]) # Top cap face

def build_vertical_casing(bm, profile, side_sign, x_inner, x_dir):
    """Extrudes casing profile vertically from plinth top to top miter plane."""
    n_prof = len(profile)
    y_wall = side_sign * Y_WALL_FRONT
    vert_pairs = []
    
    for u, v in profile:
        x = x_inner + x_dir * u
        y = y_wall + side_sign * v
        z_bot = PLINTH_H
        z_top = Z_INNER_TOP + u  # 45-degree miter plane line: Z = Z_INNER_TOP + u
        
        v_bot = bm.verts.new((x, y, z_bot))
        v_top = bm.verts.new((x, y, z_top))
        vert_pairs.append((v_bot, v_top))
        
    # Profile strip faces
    for i in range(n_prof - 1):
        v_b1, v_t1 = vert_pairs[i]
        v_b2, v_t2 = vert_pairs[i + 1]
        face = bm.faces.new([v_b1, v_b2, v_t2, v_t1])
        face.smooth = True

    # Bottom cap face at plinth junction
    bot_verts = [vp[0] for vp in vert_pairs]
    bm.faces.new(bot_verts)
    
    # Inner and outer reveal side caps
    # Inner side cap (u=0 face facing opening reveal)
    v_b0, v_t0 = vert_pairs[0]
    v_b1, v_t1 = vert_pairs[1]
    bm.faces.new([v_b0, v_t0, v_t1, v_b1])
    
    # Outer side cap (u=max face facing wall)
    v_b_last2, v_t_last2 = vert_pairs[-2]
    v_b_last1, v_t_last1 = vert_pairs[-1]
    bm.faces.new([v_b_last2, v_t_last2, v_t_last1, v_b_last1])

def build_header_casing(bm, profile, side_sign, x_left_inner, x_right_inner):
    """Extrudes casing profile horizontally between left and right top miters."""
    n_prof = len(profile)
    y_wall = side_sign * Y_WALL_FRONT
    vert_pairs = []
    
    for u, v in profile:
        z = Z_INNER_TOP + u
        y = y_wall + side_sign * v
        x_left = x_left_inner - u    # 45-degree left miter
        x_right = x_right_inner + u  # 45-degree right miter
        
        v_left = bm.verts.new((x_left, y, z))
        v_right = bm.verts.new((x_right, y, z))
        vert_pairs.append((v_left, v_right))
        
    # Profile strip faces
    for i in range(n_prof - 1):
        v_l1, v_r1 = vert_pairs[i]
        v_l2, v_r2 = vert_pairs[i + 1]
        face = bm.faces.new([v_l1, v_r1, v_r2, v_l2])
        face.smooth = True

    # Inner and outer reveal side caps along bottom and top edges of header
    v_l0, v_r0 = vert_pairs[0]
    v_l1, v_r1 = vert_pairs[1]
    bm.faces.new([v_l0, v_r0, v_r1, v_l1])
    
    v_l_last2, v_r_last2 = vert_pairs[-2]
    v_l_last1, v_r_last1 = vert_pairs[-1]
    bm.faces.new([v_l_last2, v_r_last2, v_r_last1, v_l_last1])

def add_header_entablature(bm):
    """Adds a classic architectural crown/cap molding assembly atop the casing."""
    z_start = Z_INNER_TOP + CASING_W # 2.206
    x_span = (OPENING_W / 2.0) + REVEAL + CASING_W # 0.556
    
    # Layer 1: Architrave Cap Fillet
    z0, z1 = z_start, z_start + 0.016
    x_ext1 = x_span + 0.015
    y_ext1 = Y_WALL_FRONT + 0.028
    add_box(bm, -x_ext1, x_ext1, -y_ext1, y_ext1, z0, z1)
    
    # Layer 2: Crown Bed Molding (Slanted overhang profile)
    z2 = z1 + 0.038
    x_ext2 = x_ext1 + 0.022
    y_ext2 = y_ext1 + 0.020
    
    # Bottom vertices of crown cove
    b_fl = bm.verts.new((-x_ext1, -y_ext1, z1))
    b_fr = bm.verts.new((x_ext1, -y_ext1, z1))
    b_br = bm.verts.new((x_ext1, y_ext1, z1))
    b_bl = bm.verts.new((-x_ext1, y_ext1, z1))
    
    # Top flared vertices of crown cove
    t_fl = bm.verts.new((-x_ext2, -y_ext2, z2))
    t_fr = bm.verts.new((x_ext2, -y_ext2, z2))
    t_br = bm.verts.new((x_ext2, y_ext2, z2))
    t_bl = bm.verts.new((-x_ext2, y_ext2, z2))
    
    # Side faces of crown slope
    bm.faces.new([b_fl, b_fr, t_fr, t_fl]).smooth = True
    bm.faces.new([b_fr, b_br, t_br, t_fr]).smooth = True
    bm.faces.new([b_br, b_bl, t_bl, t_br]).smooth = True
    bm.faces.new([b_bl, b_fl, t_fl, t_bl]).smooth = True
    
    # Layer 3: Top Cap Ledge Plate
    z3 = z2 + 0.018
    x_ext3 = x_ext2 + 0.010
    y_ext3 = y_ext2 + 0.008
    add_box(bm, -x_ext3, x_ext3, -y_ext3, y_ext3, z2, z3)

# ---------------------------------------------------------
# 5. Build Complete Casing Assembly Geometry
# ---------------------------------------------------------

# A. Inner Jamb Box Liner (Left, Right, Top panels surrounding opening)
jamb_x_outer_l = -(OPENING_W / 2.0 + JAMB_THICK)
jamb_x_inner_l = -OPENING_W / 2.0
jamb_x_inner_r = OPENING_W / 2.0
jamb_x_outer_r = OPENING_W / 2.0 + JAMB_THICK

# Left Jamb panel
add_box(bm, jamb_x_outer_l, jamb_x_inner_l, Y_WALL_BACK, Y_WALL_FRONT, 0.000, OPENING_H)
# Right Jamb panel
add_box(bm, jamb_x_inner_r, jamb_x_outer_r, Y_WALL_BACK, Y_WALL_FRONT, 0.000, OPENING_H)
# Top Jamb panel
add_box(bm, jamb_x_outer_l, jamb_x_outer_r, Y_WALL_BACK, Y_WALL_FRONT, OPENING_H, OPENING_H + JAMB_THICK)

# Door Stop Trim (Inward protruding strip along middle of jamb depth)
stop_y_min, stop_y_max = -0.012, 0.022
stop_depth = 0.015

# Left door stop
add_box(bm, jamb_x_inner_l, jamb_x_inner_l + stop_depth, stop_y_min, stop_y_max, 0.000, OPENING_H - stop_depth)
# Right door stop
add_box(bm, jamb_x_inner_r - stop_depth, jamb_x_inner_r, stop_y_min, stop_y_max, 0.000, OPENING_H - stop_depth)
# Top door stop
add_box(bm, jamb_x_inner_l, jamb_x_inner_r, stop_y_min, stop_y_max, OPENING_H - stop_depth, OPENING_H)

# B. Plinth Blocks (Base anchors for 4 vertical trim columns: Front/Back x Left/Right)
x_plinth_left = (X_INNER_LEFT - CASING_W / 2.0)
x_plinth_right = (X_INNER_RIGHT + CASING_W / 2.0)

add_plinth_block(bm, x_plinth_left, side_sign=1.0)   # Front Left
add_plinth_block(bm, x_plinth_right, side_sign=1.0)  # Front Right
add_plinth_block(bm, x_plinth_left, side_sign=-1.0)  # Back Left
add_plinth_block(bm, x_plinth_right, side_sign=-1.0) # Back Right

# C. Vertical Trim Casings (Front & Back)
# Front Left & Right Casings
build_vertical_casing(bm, PROFILE_POINTS, side_sign=1.0, x_inner=X_INNER_LEFT, x_dir=-1.0)
build_vertical_casing(bm, PROFILE_POINTS, side_sign=1.0, x_inner=X_INNER_RIGHT, x_dir=1.0)

# Back Left & Right Casings
build_vertical_casing(bm, PROFILE_POINTS, side_sign=-1.0, x_inner=X_INNER_LEFT, x_dir=-1.0)
build_vertical_casing(bm, PROFILE_POINTS, side_sign=-1.0, x_inner=X_INNER_RIGHT, x_dir=1.0)

# D. Horizontal Header Casings with Miter Joints (Front & Back)
build_header_casing(bm, PROFILE_POINTS, side_sign=1.0, x_left_inner=X_INNER_LEFT, x_right_inner=X_INNER_RIGHT)
build_header_casing(bm, PROFILE_POINTS, side_sign=-1.0, x_left_inner=X_INNER_LEFT, x_right_inner=X_INNER_RIGHT)

# E. Header Architectural Crown / Entablature Assembly
add_header_entablature(bm)

# ---------------------------------------------------------
# 6. Finalize Mesh, Weld Vertices & Normals
# ---------------------------------------------------------
# Weld matching vertices along miter seams
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh = bpy.data.meshes.new("ArchitecturalDoorCasingMesh")
bm.to_mesh(mesh)
bm.free()

casing_obj = bpy.data.objects.new("ArchitecturalDoorCasing", mesh)
bpy.context.collection.objects.link(casing_obj)

bpy.context.view_layer.objects.active = casing_obj
casing_obj.select_set(True)

# Enable Auto Smooth for crisp architectural edges and smooth profiles
bpy.ops.object.shade_auto_smooth(angle=math.radians(35))

# ---------------------------------------------------------
# 7. Create White Architectural Paint Material
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="White_Satin_Paint")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Off-white architectural enamel paint
    principled.inputs["Base Color"].default_value = (0.95, 0.95, 0.94, 1.0)
    principled.inputs["Roughness"].default_value = 0.30

casing_obj.data.materials.append(mat)
casing_obj.location = (0, 0, 0)
