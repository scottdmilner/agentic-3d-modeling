import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
        
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

bm = bmesh.new()

# Dimensions & Parameters
shelf_size = 0.44
post_r = 0.013
z_bottom_offset = 0.0

# Post locations (Corner P0, Right P1, Left P2)
P0 = Vector((0.032, 0.032))
P1 = Vector((shelf_size - 0.032, 0.032))
P2 = Vector((0.032, shelf_size - 0.032))
posts = [P0, P1, P2]

# Shelf Z positions (bottom surface of each board)
shelf_z_list = [0.12, 0.62, 1.12]
shelf_thickness = 0.020
total_height = 1.26

# Center offset to position unit at scene origin
xy_offset = Vector((-0.18, -0.18, 0.0))

def add_cylinder_bm(bm, radius, height, pos, rot=Euler((0,0,0)), segments=24, cap_top=True, cap_bottom=True, smooth_sides=True):
    mat = Matrix.Translation(pos + xy_offset) @ rot.to_matrix().to_4x4()
    bot_verts = []
    top_verts = []
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        v_bot = bm.verts.new(mat @ Vector((x, y, 0.0)))
        v_top = bm.verts.new(mat @ Vector((x, y, height)))
        bot_verts.append(v_bot)
        top_verts.append(v_top)
        
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = smooth_sides
        
    if cap_bottom:
        f_b = bm.faces.new(reversed(bot_verts))
        f_b.smooth = False
    if cap_top:
        f_t = bm.faces.new(top_verts)
        f_t.smooth = False

def add_pipe_bm(bm, p1, p2, radius, segments=14, smooth=True):
    p1_off = p1 + xy_offset
    p2_off = p2 + xy_offset
    v_dir = p2_off - p1_off
    length = v_dir.length
    if length < 1e-6:
        return
    
    z_axis = Vector((0, 0, 1))
    dir_norm = v_dir.normalized()
    
    if abs(dir_norm.z - 1.0) < 1e-6:
        rot_mat = Matrix.Identity(3)
    elif abs(dir_norm.z + 1.0) < 1e-6:
        rot_mat = Matrix.Scale(-1, 3)
    else:
        rot_q = z_axis.rotation_difference(dir_norm)
        rot_mat = rot_q.to_matrix()
        
    mat = Matrix.Translation(p1_off) @ rot_mat.to_4x4()
    bot_verts = []
    top_verts = []
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        v_bot = bm.verts.new(mat @ Vector((x, y, 0.0)))
        v_top = bm.verts.new(mat @ Vector((x, y, length)))
        bot_verts.append(v_bot)
        top_verts.append(v_top)
        
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = smooth
        
    f_b = bm.faces.new(reversed(bot_verts))
    f_b.smooth = False
    f_t = bm.faces.new(top_verts)
    f_t.smooth = False

def add_dome_cap_bm(bm, radius, pos, segments=20, rings=6):
    center = pos + xy_offset
    ring_verts = []
    for r in range(rings):
        phi = (math.pi / 2.0) * (r / rings)
        z = radius * math.sin(phi)
        r_curr = radius * math.cos(phi)
        curr_ring = []
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            x = r_curr * math.cos(theta)
            y = r_curr * math.sin(theta)
            v = bm.verts.new(center + Vector((x, y, z)))
            curr_ring.append(v)
        ring_verts.append(curr_ring)
        
    v_tip = bm.verts.new(center + Vector((0, 0, radius)))
    
    for r in range(rings - 1):
        r1 = ring_verts[r]
        r2 = ring_verts[r + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            f = bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            f.smooth = True
            
    r_last = ring_verts[rings - 1]
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([r_last[i], r_last[ni], v_tip])
        f.smooth = True

def add_hex_bolt_bm(bm, pos, dir_vec, radius=0.004, length=0.007):
    z_axis = Vector((0, 0, 1))
    dir_norm = dir_vec.normalized()
    rot_q = z_axis.rotation_difference(dir_norm)
    mat = Matrix.Translation(pos + xy_offset) @ rot_q.to_matrix().to_4x4()
    
    bot_verts = []
    top_verts = []
    segments = 6
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        v_bot = bm.verts.new(mat @ Vector((x, y, 0.0)))
        v_top = bm.verts.new(mat @ Vector((x, y, length)))
        bot_verts.append(v_bot)
        top_verts.append(v_top)
        
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = False
    f_t = bm.faces.new(top_verts)
    f_t.smooth = False

def get_shelf_contour_2d(size=0.44, arc_seg=20, corner_seg=5):
    pts = []
    r_b = 0.025
    r_c = 0.030
    
    # Back corner arc (180° to 270°)
    c_back = Vector((r_b, r_b))
    for i in range(corner_seg):
        a = math.pi + (0.5 * math.pi) * (i / corner_seg)
        pts.append(c_back + Vector((r_b * math.cos(a), r_b * math.sin(a))))
        
    # Right corner arc (270° to 360°)
    c_right = Vector((size - r_c, r_c))
    for i in range(corner_seg):
        a = (1.5 * math.pi) + (0.5 * math.pi) * (i / corner_seg)
        pts.append(c_right + Vector((r_c * math.cos(a), r_c * math.sin(a))))
        
    # Main front arc
    a_start = math.asin(r_c / size)
    a_end = (0.5 * math.pi) - a_start
    for i in range(arc_seg + 1):
        a = a_start + (a_end - a_start) * (i / arc_seg)
        pts.append(Vector((size * math.cos(a), size * math.sin(a))))
        
    # Left corner arc (90° to 180°)
    c_left = Vector((r_c, size - r_c))
    for i in range(corner_seg):
        a = (0.5 * math.pi) + (0.5 * math.pi) * (i / corner_seg)
        pts.append(c_left + Vector((r_c * math.cos(a), r_c * math.sin(a))))
        
    return pts

def add_shelf_board_bm(bm, z_pos, thickness=0.020, size=0.44):
    pts_2d = get_shelf_contour_2d(size=size)
    N = len(pts_2d)
    
    bot_verts = [bm.verts.new(Vector((p.x, p.y, z_pos)) + xy_offset) for p in pts_2d]
    top_verts = [bm.verts.new(Vector((p.x, p.y, z_pos + thickness)) + xy_offset) for p in pts_2d]
    
    # Bottom face
    bot_edges = [bm.edges.new((bot_verts[i], bot_verts[(i+1)%N])) for i in range(N)]
    bmesh.ops.triangle_fill(bm, use_beauty=True, normal=Vector((0, 0, -1)), edges=bot_edges)
    
    # Top face
    top_edges = [bm.edges.new((top_verts[i], top_verts[(i+1)%N])) for i in range(N)]
    bmesh.ops.triangle_fill(bm, use_beauty=True, normal=Vector((0, 0, 1)), edges=top_edges)
    
    # Side faces
    for i in range(N):
        ni = (i + 1) % N
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = True

# --- 1. BUILD VERTICAL POSTS & FEET/CAPS ---
for p_xy in posts:
    # Base foot pad
    add_cylinder_bm(bm, radius=0.018, height=0.008, pos=Vector((p_xy.x, p_xy.y, 0.0)), segments=20)
    add_cylinder_bm(bm, radius=0.015, height=0.015, pos=Vector((p_xy.x, p_xy.y, 0.008)), segments=20)
    
    # Main post tube
    add_cylinder_bm(bm, radius=post_r, height=total_height - 0.023, pos=Vector((p_xy.x, p_xy.y, 0.023)), segments=24)
    
    # Top decorative cap
    add_cylinder_bm(bm, radius=0.016, height=0.012, pos=Vector((p_xy.x, p_xy.y, total_height)), segments=20)
    add_dome_cap_bm(bm, radius=0.016, pos=Vector((p_xy.x, p_xy.y, total_height + 0.012)), segments=20)

# --- 2. BUILD SHELVES, COLLARS & UNDER-SHELF SUPPORT FRAMES ---
for z_s in shelf_z_list:
    # Shelf Board
    add_shelf_board_bm(bm, z_pos=z_s, thickness=shelf_thickness, size=shelf_size)
    
    # Collar brackets at each post under shelf
    collar_h = 0.032
    collar_z = z_s - 0.022
    for idx, p_xy in enumerate(posts):
        add_cylinder_bm(bm, radius=post_r + 0.005, height=collar_h, pos=Vector((p_xy.x, p_xy.y, collar_z)), segments=20)
        
        # Hex bolt fastener head
        bolt_dir = (Vector((shelf_size/2.0, shelf_size/2.0)) - p_xy).normalized()
        add_hex_bolt_bm(bm, pos=Vector((p_xy.x, p_xy.y, collar_z + collar_h*0.5)), dir_vec=Vector((bolt_dir.x, bolt_dir.y, 0)))

    # Under-shelf metal support tubes connecting collars
    frame_z = z_s - 0.012
    p0_3d = Vector((P0.x, P0.y, frame_z))
    p1_3d = Vector((P1.x, P1.y, frame_z))
    p2_3d = Vector((P2.x, P2.y, frame_z))
    
    # Straight support bars along back walls
    add_pipe_bm(bm, p0_3d, p1_3d, radius=0.0075)
    add_pipe_bm(bm, p0_3d, p2_3d, radius=0.0075)
    
    # Curved front support bar
    front_arc_seg = 12
    r_front = shelf_size - 0.030
    a_start = math.asin(0.030 / shelf_size)
    a_end = (0.5 * math.pi) - a_start
    
    arc_pts = []
    for i in range(front_arc_seg + 1):
        a = a_start + (a_end - a_start) * (i / front_arc_seg)
        arc_pts.append(Vector((r_front * math.cos(a), r_front * math.sin(a), frame_z)))
        
    for i in range(front_arc_seg):
        add_pipe_bm(bm, arc_pts[i], arc_pts[i+1], radius=0.0075)

# --- 3. BACK GUARD RAILS / SIDE SAFETY BARS ---
# Add horizontal guard rails on back sides between shelf tiers
shelf_tiers = [(shelf_z_list[0] + shelf_thickness, shelf_z_list[1]),
               (shelf_z_list[1] + shelf_thickness, shelf_z_list[2])]

for z_low, z_high in shelf_tiers:
    h_gap = z_high - z_low
    rail_heights = [z_low + h_gap * 0.35, z_low + h_gap * 0.70]
    
    for r_z in rail_heights:
        # X-back wall rail
        p_x1 = Vector((P0.x, P0.y, r_z))
        p_x2 = Vector((P1.x, P1.y, r_z))
        add_pipe_bm(bm, p_x1, p_x2, radius=0.004)
        
        # Y-back wall rail
        p_y1 = Vector((P0.x, P0.y, r_z))
        p_y2 = Vector((P2.x, P2.y, r_z))
        add_pipe_bm(bm, p_y1, p_y2, radius=0.004)

# --- 4. TOP SHELF GALLERY GUARDRAIL ---
top_z = shelf_z_list[2] + shelf_thickness
rail_z = top_z + 0.045
stanchion_r = 0.0045

# 4 stanchion posts on top shelf
stanchion_pos = [
    Vector((P0.x, P0.y)),
    Vector((P1.x, P1.y)),
    Vector((P2.x, P2.y)),
    Vector((shelf_size * 0.65 * math.cos(math.pi/4), shelf_size * 0.65 * math.sin(math.pi/4)))
]

for s_pos in stanchion_pos:
    add_cylinder_bm(bm, radius=stanchion_r, height=0.048, pos=Vector((s_pos.x, s_pos.y, top_z)), segments=14)

# Top perimeter gallery rail
# Back X top rail
add_pipe_bm(bm, Vector((P0.x, P0.y, rail_z)), Vector((P1.x, P1.y, rail_z)), radius=0.004)
# Back Y top rail
add_pipe_bm(bm, Vector((P0.x, P0.y, rail_z)), Vector((P2.x, P2.y, rail_z)), radius=0.004)

# Front arc top gallery rail
front_rail_pts = []
g_arc_seg = 16
for i in range(g_arc_seg + 1):
    a = a_start + (a_end - a_start) * (i / g_arc_seg)
    front_rail_pts.append(Vector((r_front * math.cos(a), r_front * math.sin(a), rail_z)))

for i in range(g_arc_seg):
    add_pipe_bm(bm, front_rail_pts[i], front_rail_pts[i+1], radius=0.004)

# Set flat shading for planar top/bottom shelf faces
for f in bm.faces:
    if abs(f.normal.z) > 0.85:
        f.smooth = False

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# --- CONVERT BMESH TO MESH OBJECT ---
mesh = bpy.data.meshes.new("TriangularCornerShelf")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("TriangularCornerShelf", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)