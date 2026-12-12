import bpy
import bmesh
import math

# ---------------------------------------------------------
# 1. Clear Scene & Reset Cursor
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. Key Dimensions & Constants (Meters)
# ---------------------------------------------------------
OPENING_W = 0.90       # Door opening width
OPENING_H = 2.10       # Door opening height
JAMB_DEPTH = 0.150     # Total wall thickness / jamb depth (Y: -0.075 to +0.075)
JAMB_THICK = 0.018     # Jamb wood board thickness

REVEAL = 0.006         # Reveal offset between jamb and trim
CASING_W = 0.090       # Width of casing profile trim
PLINTH_H = 0.200       # Plinth block height at base

# Coordinates
X_INNER_LEFT = -(OPENING_W / 2.0 + REVEAL)   # -0.456
X_INNER_RIGHT = (OPENING_W / 2.0 + REVEAL)   # +0.456
Z_INNER_TOP = OPENING_H + REVEAL             # 2.106
Y_WALL_FRONT = JAMB_DEPTH / 2.0              # +0.075
Y_WALL_BACK = -JAMB_DEPTH / 2.0              # -0.075

# Closed 2D profile coordinates (u, v) for the molded trim casing
# u: radial offset from inner reveal (0 to 0.090)
# v: outward protrusion depth from wall surface (0 to 0.022)
PROFILE = [
    (0.000, 0.000),  # Inner corner against wall
    (0.000, 0.008),  # Inner reveal face
    (0.006, 0.008),  # Small flat step
    (0.010, 0.012),  # Bead start
    (0.015, 0.018),  # Rounded bead peak
    (0.020, 0.012),  # Bead end
    (0.026, 0.010),  # Ogee trough
    (0.040, 0.016),  # Cyma reversa rise
    (0.055, 0.022),  # Main crest peak
    (0.070, 0.012),  # Shallow concave sweep
    (0.082, 0.014),  # Outer margin step
    (0.090, 0.000),  # Outer edge against wall
]

# ---------------------------------------------------------
# 3. Geometry Construction Helpers (bmesh)
# ---------------------------------------------------------
bm = bmesh.new()

def add_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    """Adds a closed 3D solid box to bmesh."""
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
    bm.faces.new([verts[0], verts[3], verts[2], verts[1]]) # Bottom
    bm.faces.new([verts[4], verts[5], verts[6], verts[7]]) # Top
    bm.faces.new([verts[0], verts[1], verts[5], verts[4]]) # Front
    bm.faces.new([verts[1], verts[2], verts[6], verts[5]]) # Right
    bm.faces.new([verts[2], verts[3], verts[7], verts[6]]) # Back
    bm.faces.new([verts[3], verts[0], verts[4], verts[7]]) # Left
    return verts

def add_plinth_block(bm, x_center, y_sign):
    """Creates a classic architectural plinth block with chamfered cap."""
    pw = CASING_W + 0.020  # 0.110m wide block
    pd = 0.032            # 0.032m projection
    
    x0 = x_center - pw / 2.0
    x1 = x_center + pw / 2.0
    
    y_back = y_sign * Y_WALL_FRONT
    y_front = y_sign * (Y_WALL_FRONT + pd)
    
    z0 = 0.0
    z1 = PLINTH_H - 0.018
    z2 = PLINTH_H
    
    # Inset for top chamfer
    inset = 0.005
    x0_top = x0 + inset
    x1_top = x1 - inset
    y_front_top = y_sign * (Y_WALL_FRONT + pd - inset)
    
    # Vertices
    b0 = bm.verts.new((x0, y_back, z0))
    b1 = bm.verts.new((x1, y_back, z0))
    b2 = bm.verts.new((x1, y_front, z0))
    b3 = bm.verts.new((x0, y_front, z0))
    
    m0 = bm.verts.new((x0, y_back, z1))
    m1 = bm.verts.new((x1, y_back, z1))
    m2 = bm.verts.new((x1, y_front, z1))
    m3 = bm.verts.new((x0, y_front, z1))
    
    t0 = bm.verts.new((x0_top, y_back, z2))
    t1 = bm.verts.new((x1_top, y_back, z2))
    t2 = bm.verts.new((x1_top, y_front_top, z2))
    t3 = bm.verts.new((x0_top, y_back, z2)) if y_sign < 0 else bm.verts.new((x0_top, y_front_top, z2))
    # Correct top back vertices for negative/positive y_sign
    t2_correct = bm.verts.new((x1_top, y_front_top, z2))
    t3_correct = bm.verts.new((x0_top, y_front_top, z2))
    
    # Clean construction using standard box loft
    v_b = [b0, b1, b2, b3]
    v_m = [m0, m1, m2, m3]
    
    # Base face
    bm.faces.new(v_b)
    # Lower body faces
    for i in range(4):
        bm.faces.new([v_b[i], v_b[(i+1)%4], v_m[(i+1)%4], v_m[i]])
        
    # Top chamfer face
    v_t = [t0, t1, t2_correct, t3_correct]
    for i in range(4):
        bm.faces.new([v_m[i], v_m[(i+1)%4], v_t[(i+1)%4], v_t[i]])
    # Top cap face
    bm.faces.new(v_t)

def build_vertical_casing(bm, profile, y_sign, x_inner, x_dir):
    """Sweeps 2D profile vertically from plinth block top to top miter plane."""
    n_prof = len(profile)
    y_wall = y_sign * Y_WALL_FRONT
    
    verts_bot = []
    verts_top = []
    
    for u, v in profile:
        x = x_inner + x_dir * u
        y = y_wall + y_sign * v
        z_b = PLINTH_H
        z_t = Z_INNER_TOP + u
        
        verts_bot.append(bm.verts.new((x, y, z_b)))
        verts_top.append(bm.verts.new((x, y, z_t)))
        
    # Extruded quads along profile perimeter
    for k in range(n_prof):
        k_next = (k + 1) % n_prof
        bm.faces.new([verts_bot[k], verts_bot[k_next], verts_top[k_next], verts_top[k]])
        
    # Bottom cap
    bm.faces.new(verts_bot)
    # Top miter cap
    bm.faces.new(verts_top)

def build_header_casing(bm, profile, y_sign, x_left_inner, x_right_inner):
    """Sweeps 2D profile horizontally between left and right top 45-degree miter cuts."""
    n_prof = len(profile)
    y_wall = y_sign * Y_WALL_FRONT
    
    verts_left = []
    verts_right = []
    
    for u, v in profile:
        z = Z_INNER_TOP + u
        y = y_wall + y_sign * v
        x_l = x_left_inner - u
        x_r = x_right_inner + u
        
        verts_left.append(bm.verts.new((x_l, y, z)))
        verts_right.append(bm.verts.new((x_r, y, z)))
        
    # Extruded quads along longitudinal profile
    for k in range(n_prof):
        k_next = (k + 1) % n_prof
        bm.faces.new([verts_left[k], verts_right[k], verts_right[k_next], verts_left[k_next]])
        
    # Left miter cap
    bm.faces.new(verts_left)
    # Right miter cap
    bm.faces.new(verts_right)

def add_entablature_crown(bm):
    """Creates classic architectural header cap and crown molding top structure."""
    z0 = Z_INNER_TOP + CASING_W # 2.196
    
    # 1. Architrave Cap Fillet Plate
    z1 = z0 + 0.016
    x_ext1 = (OPENING_W / 2.0) + REVEAL + CASING_W + 0.015 # 0.571
    y_ext1 = Y_WALL_FRONT + 0.028
    add_box(bm, -x_ext1, x_ext1, -y_ext1, y_ext1, z0, z1)
    
    # 2. Crown Bed Molding (Slanted cove band)
    z2 = z1 + 0.042
    x_ext2 = x_ext1 + 0.024 # 0.595
    y_ext2 = y_ext1 + 0.022
    
    b0 = bm.verts.new((-x_ext1, -y_ext1, z1))
    b1 = bm.verts.new(( x_ext1, -y_ext1, z1))
    b2 = bm.verts.new(( x_ext1,  y_ext1, z1))
    b3 = bm.verts.new((-x_ext1,  y_ext1, z1))
    
    t0 = bm.verts.new((-x_ext2, -y_ext2, z2))
    t1 = bm.verts.new(( x_ext2, -y_ext2, z2))
    t2 = bm.verts.new(( x_ext2,  y_ext2, z2))
    t3 = bm.verts.new((-x_ext2,  y_ext2, z2))
    
    bm.faces.new([b0, b1, t1, t0])
    bm.faces.new([b1, b2, t2, t1])
    bm.faces.new([b2, b3, t3, t2])
    bm.faces.new([b3, b0, t0, t3])
    
    # 3. Top Cornice Shelf
    z3 = z2 + 0.020
    x_ext3 = x_ext2 + 0.012 # 0.607
    y_ext3 = y_ext2 + 0.010
    add_box(bm, -x_ext3, x_ext3, -y_ext3, y_ext3, z2, z3)

# ---------------------------------------------------------
# 4. Assembly & Mesh Construction
# ---------------------------------------------------------

# A. Door Jamb Liner & Door Stops
jamb_xl_out = -(OPENING_W / 2.0 + JAMB_THICK)
jamb_xl_in  = -OPENING_W / 2.0
jamb_xr_in  = OPENING_W / 2.0
jamb_xr_out = OPENING_W / 2.0 + JAMB_THICK

# Left, Right, Top Jamb Panels
add_box(bm, jamb_xl_out, jamb_xl_in, Y_WALL_BACK, Y_WALL_FRONT, 0.0, OPENING_H)
add_box(bm, jamb_xr_in, jamb_xr_out, Y_WALL_BACK, Y_WALL_FRONT, 0.0, OPENING_H)
add_box(bm, jamb_xl_out, jamb_xr_out, Y_WALL_BACK, Y_WALL_FRONT, OPENING_H, OPENING_H + JAMB_THICK)

# Door Stop Strips
stop_y_min, stop_y_max = -0.010, 0.020
stop_d = 0.015
add_box(bm, jamb_xl_in, jamb_xl_in + stop_d, stop_y_min, stop_y_max, 0.0, OPENING_H)
add_box(bm, jamb_xr_in - stop_d, jamb_xr_in, stop_y_min, stop_y_max, 0.0, OPENING_H)
add_box(bm, jamb_xl_in, jamb_xr_in, stop_y_min, stop_y_max, OPENING_H - stop_d, OPENING_H)

# B. Plinth Blocks (Base anchors for 4 vertical trim columns)
x_plinth_l = X_INNER_LEFT - CASING_W / 2.0
x_plinth_r = X_INNER_RIGHT + CASING_W / 2.0

add_plinth_block(bm, x_plinth_l, y_sign=1.0)   # Front Left
add_plinth_block(bm, x_plinth_r, y_sign=1.0)   # Front Right
add_plinth_block(bm, x_plinth_l, y_sign=-1.0)  # Back Left
add_plinth_block(bm, x_plinth_r, y_sign=-1.0)  # Back Right

# C. Vertical Molded Trim Casings (Front & Back)
build_vertical_casing(bm, PROFILE, y_sign=1.0,  x_inner=X_INNER_LEFT,  x_dir=-1.0) # Front Left
build_vertical_casing(bm, PROFILE, y_sign=1.0,  x_inner=X_INNER_RIGHT, x_dir=1.0)  # Front Right
build_vertical_casing(bm, PROFILE, y_sign=-1.0, x_inner=X_INNER_LEFT,  x_dir=-1.0) # Back Left
build_vertical_casing(bm, PROFILE, y_sign=-1.0, x_inner=X_INNER_RIGHT, x_dir=1.0)  # Back Right

# D. Horizontal Header Trim Casings with 45-degree Miter Seams (Front & Back)
build_header_casing(bm, PROFILE, y_sign=1.0,  x_left_inner=X_INNER_LEFT, x_right_inner=X_INNER_RIGHT)
build_header_casing(bm, PROFILE, y_sign=-1.0, x_left_inner=X_INNER_LEFT, x_right_inner=X_INNER_RIGHT)

# E. Decorative Header Entablature / Crown Assembly
add_entablature_crown(bm)

# ---------------------------------------------------------
# 5. Clean Mesh & Recalculate Normals
# ---------------------------------------------------------
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh = bpy.data.meshes.new("DoorCasingMesh")
bm.to_mesh(mesh)
bm.free()

casing_obj = bpy.data.objects.new("ArchitecturalDoorCasing", mesh)
bpy.context.collection.objects.link(casing_obj)

bpy.context.view_layer.objects.active = casing_obj
casing_obj.select_set(True)

# Smooth shading with crisp architectural auto-smooth angle
bpy.ops.object.shade_auto_smooth(angle=math.radians(35))

# ---------------------------------------------------------
# 6. Create Clean White Architectural Material
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="White_Satin_Enamel")
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Warm architectural off-white paint
    principled.inputs["Base Color"].default_value = (0.94, 0.94, 0.93, 1.0)
    principled.inputs["Roughness"].default_value = 0.28

casing_obj.data.materials.append(mat)
casing_obj.location = (0, 0, 0)
