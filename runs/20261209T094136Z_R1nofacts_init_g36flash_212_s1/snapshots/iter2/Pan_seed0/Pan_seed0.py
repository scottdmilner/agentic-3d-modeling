import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing mesh objects and materials from the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==========================================
# MATERIALS SETUP
# ==========================================

def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Dark blue-gray non-stick interior
mat_interior = create_material("Mat_Interior_BlueGray", (0.08, 0.11, 0.15, 1.0), roughness=0.35, metallic=0.15)
# Dark exterior body
mat_exterior = create_material("Mat_Exterior_Dark", (0.04, 0.04, 0.05, 1.0), roughness=0.45, metallic=0.1)
# Steel bottom plate
mat_bottom = create_material("Mat_Steel_Bottom", (0.55, 0.55, 0.58, 1.0), roughness=0.3, metallic=0.85)
# Light wood grip
mat_wood = create_material("Mat_Light_Wood", (0.68, 0.48, 0.26, 1.0), roughness=0.35, metallic=0.0)
# Satin metal hardware
mat_metal = create_material("Mat_Metal_Hardware", (0.6, 0.6, 0.63, 1.0), roughness=0.25, metallic=0.9)


# ==========================================
# 1. PAN BODY GEOMETRY (Lathe / Spin)
# ==========================================

# 2D cross-section profile of the pan (Radius X, Height Z)
profile_points = [
    (0.000, 0.0035),   # Interior center
    (0.090, 0.0035),   # Interior flat floor
    (0.105, 0.0060),   # Interior floor-to-wall curve start
    (0.134, 0.0450),   # Interior flared wall top
    (0.138, 0.0485),   # Rim inner top curve
    (0.1395, 0.0480),  # Rim crest
    (0.1390, 0.0465),  # Rim outer edge
    (0.1350, 0.0430),  # Outer wall top
    (0.1100, 0.0020),  # Outer wall bottom curve
    (0.1060, 0.0000),  # Outer bottom plate rim
    (0.0000, 0.0000),  # Exterior center base
]

bm_body = bmesh.new()

# Create profile vertices and edges
prof_verts = [bm_body.verts.new((pt[0], 0, pt[1])) for pt in profile_points]
for i in range(len(prof_verts) - 1):
    bm_body.edges.new((prof_verts[i], prof_verts[i+1]))

# Spin profile around Z-axis
spin_res = 64
bmesh.ops.spin(
    bm_body,
    geom=bm_body.edges[:] + bm_body.verts[:],
    angle=math.radians(360),
    steps=spin_res,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

# Merge central vertices
bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0001)

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)

# Create mesh object for Pan Body
mesh_body = bpy.data.meshes.new("PanBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Pan_Body", mesh_body)
bpy.context.collection.objects.link(obj_body)

# Assign materials to pan body faces
obj_body.data.materials.append(mat_interior)  # Slot 0
obj_body.data.materials.append(mat_exterior)  # Slot 1
obj_body.data.materials.append(mat_bottom)    # Slot 2

for poly in obj_body.data.polygons:
    normal = poly.normal
    center = poly.center
    
    # Bottom exterior base plate
    if center.z < 0.001 and center.length < 0.105 and normal.z < -0.5:
        poly.material_index = 2
    # Interior cooking surface
    elif normal.z > 0.05 and center.z >= 0.002 and math.hypot(center.x, center.y) < 0.136:
        poly.material_index = 0
    # Outer side walls & rim
    else:
        poly.material_index = 1

# Smooth shading for body
for poly in obj_body.data.polygons:
    poly.use_smooth = True

# Add subdivision modifier for clean curved surface
mod_sub = obj_body.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2


# ==========================================
# 2. HANDLE ATTACHMENT BRACKET (FLUSH EXTERIOR)
# ==========================================

# Pan outer wall at Z=0.034 is located at Y ≈ -0.130
bracket_y_attach = -0.131
bracket_z = 0.034
angle_tilt = math.radians(6)

bm_br = bmesh.new()

w_x = 0.017  # half width
d_y = 0.015  # depth extending outward (-Y direction)
h_z = 0.011  # half height

# Base block vertices
v0 = bm_br.verts.new((-w_x, 0, -h_z))
v1 = bm_br.verts.new(( w_x, 0, -h_z))
v2 = bm_br.verts.new(( w_x, 0,  h_z))
v3 = bm_br.verts.new((-w_x, 0,  h_z))

v4 = bm_br.verts.new((-w_x * 0.8, -d_y, -h_z * 0.85))
v5 = bm_br.verts.new(( w_x * 0.8, -d_y, -h_z * 0.85))
v6 = bm_br.verts.new(( w_x * 0.8, -d_y,  h_z * 0.9))
v7 = bm_br.verts.new((-w_x * 0.8, -d_y,  h_z * 0.9))

# Faces
bm_br.faces.new((v3, v2, v1, v0)) # back face (flush against outer wall)
bm_br.faces.new((v4, v5, v6, v7)) # front face (towards handle neck)
bm_br.faces.new((v0, v1, v5, v4)) # bottom
bm_br.faces.new((v2, v3, v7, v6)) # top
bm_br.faces.new((v0, v4, v7, v3)) # left
bm_br.faces.new((v1, v2, v6, v5)) # right

# Add two integrated rivet head details directly on the bracket's outer face
for side in [-1, 1]:
    r_x = side * 0.009
    r_y = -d_y - 0.0005
    r_z = 0.0
    r_rad = 0.0028
    r_verts = []
    num_pts = 8
    for i in range(num_pts):
        ang = 2 * math.pi * i / num_pts
        rx = r_x + r_rad * math.cos(ang)
        rz = r_z + r_rad * math.sin(ang)
        r_verts.append(bm_br.verts.new((rx, r_y, rz)))
    center_v = bm_br.verts.new((r_x, r_y - 0.0018, r_z))
    for i in range(num_pts):
        v_next = r_verts[(i + 1) % num_pts]
        bm_br.faces.new((r_verts[i], v_next, center_v))

bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)

mesh_br = bpy.data.meshes.new("BracketMesh")
bm_br.to_mesh(mesh_br)
bm_br.free()

obj_bracket = bpy.data.objects.new("Handle_Bracket", mesh_br)
bpy.context.collection.objects.link(obj_bracket)
obj_bracket.location = (0, bracket_y_attach, bracket_z)
obj_bracket.data.materials.append(mat_metal)

for p in obj_bracket.data.polygons:
    p.use_smooth = True

mod_bev_br = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev_br.width = 0.0015
mod_bev_br.segments = 2


# ==========================================
# 3. METAL NECK EXTENSION
# ==========================================

neck_start_y = bracket_y_attach - d_y + 0.002
neck_len = 0.038

bm_neck = bmesh.new()
nw_start, nh_start = 0.009, 0.0055
nw_end, nh_end = 0.011, 0.007

nv0 = bm_neck.verts.new((-nw_start, 0, -nh_start))
nv1 = bm_neck.verts.new(( nw_start, 0, -nh_start))
nv2 = bm_neck.verts.new(( nw_start, 0,  nh_start))
nv3 = bm_neck.verts.new((-nw_start, 0,  nh_start))

nv4 = bm_neck.verts.new((-nw_end, -neck_len, -nh_end))
nv5 = bm_neck.verts.new(( nw_end, -neck_len, -nh_end))
nv6 = bm_neck.verts.new(( nw_end, -neck_len,  nh_end))
nv7 = bm_neck.verts.new((-nw_end, -neck_len,  nh_end))

bm_neck.faces.new((nv3, nv2, nv1, nv0))
bm_neck.faces.new((nv4, nv5, nv6, nv7))
bm_neck.faces.new((nv0, nv1, nv5, nv4))
bm_neck.faces.new((nv2, nv3, nv7, nv6))
bm_neck.faces.new((nv0, nv4, nv7, nv3))
bm_neck.faces.new((nv1, nv2, nv6, nv5))

bmesh.ops.recalc_face_normals(bm_neck, faces=bm_neck.faces)

mesh_neck = bpy.data.meshes.new("NeckMesh")
bm_neck.to_mesh(mesh_neck)
bm_neck.free()

obj_neck = bpy.data.objects.new("Handle_Neck", mesh_neck)
bpy.context.collection.objects.link(obj_neck)
obj_neck.location = (0, neck_start_y, bracket_z)
obj_neck.rotation_euler = (-angle_tilt, 0, 0)
obj_neck.data.materials.append(mat_metal)

for p in obj_neck.data.polygons:
    p.use_smooth = True

mod_bev_nk = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_bev_nk.width = 0.0015
mod_bev_nk.segments = 2


# ==========================================
# 4. WOODEN GRIP WITH GEOMETRIC THROUGH-HOLE
# ==========================================

grip_start_y = neck_start_y - neck_len + 0.004

bm_grip = bmesh.new()

# Slices along Y axisdefining outer profile and hole region:
# (y_local, half_width_X, half_height_Z, is_hole_section)
slices = [
    (0.000,   0.0110, 0.0075, False), # Front connection to neck
    (-0.025,  0.0130, 0.0085, False), # Ergonomic taper start
    (-0.075,  0.0145, 0.0095, False), # Middle grip (widest)
    (-0.115,  0.0135, 0.0090, True),  # Hole front edge
    (-0.138,  0.0130, 0.0085, True),  # Hole back edge
    (-0.155,  0.0100, 0.0065, False), # Rear tip
]

# Hole half-width in X
hx = 0.0045

grid_verts = []

for y, w, h, is_hole in slices:
    v_top = [
        bm_grip.verts.new((-w, y, h)),
        bm_grip.verts.new((-hx, y, h)),
        bm_grip.verts.new(( hx, y, h)),
        bm_grip.verts.new(( w, y, h)),
    ]
    v_bot = [
        bm_grip.verts.new((-w, y, -h)),
        bm_grip.verts.new((-hx, y, -h)),
        bm_grip.verts.new(( hx, y, -h)),
        bm_grip.verts.new(( w, y, -h)),
    ]
    grid_verts.append({
        'top': v_top,
        'bot': v_bot,
        'is_hole': is_hole,
        'y': y
    })

# Front cap face
s0 = grid_verts[0]
bm_grip.faces.new((s0['top'][0], s0['top'][3], s0['bot'][3], s0['bot'][0]))

# Back cap face
s5 = grid_verts[5]
bm_grip.faces.new((s5['top'][3], s5['top'][0], s5['bot'][0], s5['bot'][3]))

# Loft between slices along Y
for s in range(len(slices) - 1):
    curr = grid_verts[s]
    nxt = grid_verts[s + 1]
    
    is_hole_tunnel = (curr['is_hole'] and nxt['is_hole'])
    
    # Outer left & right side walls
    bm_grip.faces.new((curr['top'][0], curr['bot'][0], nxt['bot'][0], nxt['top'][0]))
    bm_grip.faces.new((curr['bot'][3], curr['top'][3], nxt['top'][3], nxt['bot'][3]))
    
    # Top surface (left & right of hole)
    bm_grip.faces.new((curr['top'][0], nxt['top'][0], nxt['top'][1], curr['top'][1]))
    bm_grip.faces.new((curr['top'][2], nxt['top'][2], nxt['top'][3], curr['top'][3]))
    
    # Bottom surface (left & right of hole)
    bm_grip.faces.new((curr['bot'][1], nxt['bot'][1], nxt['bot'][0], curr['bot'][0]))
    bm_grip.faces.new((curr['bot'][3], nxt['bot'][3], nxt['bot'][2], curr['bot'][2]))
    
    if not is_hole_tunnel:
        # Solid center top & bottom faces
        bm_grip.faces.new((curr['top'][1], nxt['top'][1], nxt['top'][2], curr['top'][2]))
        bm_grip.faces.new((curr['bot'][2], nxt['bot'][2], nxt['bot'][1], curr['bot'][1]))
    else:
        # Tunnel inner side walls (left & right interior surfaces of the rectangular hole)
        bm_grip.faces.new((curr['top'][1], curr['bot'][1], nxt['bot'][1], nxt['top'][1]))
        bm_grip.faces.new((curr['bot'][2], curr['top'][2], nxt['top'][2], nxt['bot'][2]))

# Front wall of the rectangular through-hole
s_h_front = grid_verts[3]
bm_grip.faces.new((s_h_front['top'][1], s_h_front['top'][2], s_h_front['bot'][2], s_h_front['bot'][1]))

# Back wall of the rectangular through-hole
s_h_back = grid_verts[4]
bm_grip.faces.new((s_h_back['top'][2], s_h_back['top'][1], s_h_back['bot'][1], s_h_back['bot'][2]))

bmesh.ops.recalc_face_normals(bm_grip, faces=bm_grip.faces)

mesh_grip = bpy.data.meshes.new("GripMesh")
bm_grip.to_mesh(mesh_grip)
bm_grip.free()

obj_grip = bpy.data.objects.new("Wooden_Grip", mesh_grip)
bpy.context.collection.objects.link(obj_grip)

obj_grip.location = (0, grip_start_y, bracket_z)
obj_grip.rotation_euler = (-angle_tilt, 0, 0)
obj_grip.data.materials.append(mat_wood)

for p in obj_grip.data.polygons:
    p.use_smooth = True

# Smooth edge bevel and subsurf for ergonomic wood feel
mod_bev_g = obj_grip.modifiers.new("Bevel", 'BEVEL')
mod_bev_g.width = 0.002
mod_bev_g.segments = 2

mod_sub_g = obj_grip.modifiers.new("Subsurf", 'SUBSURF')
mod_sub_g.levels = 1
mod_sub_g.render_levels = 2


# ==========================================
# 5. PARENTING AND FINAL SCENE ASSEMBLY
# ==========================================

# Parent handle components to main Pan Body
for child in [obj_bracket, obj_neck, obj_grip]:
    child.parent = obj_body

# Rotate pan object into a clear 3/4 perspective view
obj_body.rotation_euler = (math.radians(24), math.radians(-10), math.radians(135))
obj_body.location = (0.0, 0.0, 0.0)

# Clean active object selection
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body
