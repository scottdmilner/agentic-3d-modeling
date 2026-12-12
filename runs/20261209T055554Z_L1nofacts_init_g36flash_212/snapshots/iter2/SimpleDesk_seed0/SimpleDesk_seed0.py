import bpy
import bmesh
from mathutils import Vector
import math

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Material helper
def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

# Create materials
mat_white = create_material("Desk_White_Top", (0.95, 0.95, 0.95, 1.0), roughness=0.18, metallic=0.0)
mat_black = create_material("Frame_Black_Metal", (0.025, 0.025, 0.03, 1.0), roughness=0.35, metallic=0.85)
mat_dark_gray = create_material("Shelf_Dark_Gray", (0.11, 0.11, 0.12, 1.0), roughness=0.3, metallic=0.05)
mat_rubber = create_material("Feet_Black_Rubber", (0.01, 0.01, 0.01, 1.0), roughness=0.7, metallic=0.0)
mat_chrome = create_material("Hardware_Chrome", (0.8, 0.8, 0.82, 1.0), roughness=0.15, metallic=0.95)

# Create single mesh object for Desk
mesh = bpy.data.meshes.new("DeskMesh")
obj = bpy.data.objects.new("Desk", mesh)
bpy.context.collection.objects.link(obj)

# Append material slots
materials = [mat_white, mat_black, mat_dark_gray, mat_rubber, mat_chrome]
for mat in materials:
    obj.data.materials.append(mat)

bm = bmesh.new()

# Geometric helper functions
def add_box(bm, center, size, mat_idx=0):
    cx, cy, cz = center
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    
    v0 = bm.verts.new((cx - dx, cy - dy, cz - dz))
    v1 = bm.verts.new((cx + dx, cy - dy, cz - dz))
    v2 = bm.verts.new((cx + dx, cy + dy, cz - dz))
    v3 = bm.verts.new((cx - dx, cy + dy, cz - dz))
    v4 = bm.verts.new((cx - dx, cy - dy, cz + dz))
    v5 = bm.verts.new((cx + dx, cy - dy, cz + dz))
    v6 = bm.verts.new((cx + dx, cy + dy, cz + dz))
    v7 = bm.verts.new((cx - dx, cy + dy, cz + dz))
    
    faces = [
        bm.faces.new((v3, v2, v1, v0)),
        bm.faces.new((v4, v5, v6, v7)),
        bm.faces.new((v0, v1, v5, v4)),
        bm.faces.new((v1, v2, v6, v5)),
        bm.faces.new((v2, v3, v7, v6)),
        bm.faces.new((v3, v0, v4, v7)),
    ]
    for f in faces:
        f.material_index = mat_idx

def add_cylinder(bm, center, radius, height, segments=16, mat_idx=0):
    cx, cy, cz = center
    hz = height / 2.0
    
    bottom_verts = []
    top_verts = []
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = cx + radius * math.cos(angle)
        y = cy + radius * math.sin(angle)
        bottom_verts.append(bm.verts.new((x, y, cz - hz)))
        top_verts.append(bm.verts.new((x, y, cz + hz)))
        
    f_top = bm.faces.new(reversed(top_verts))
    f_top.material_index = mat_idx
    
    f_bot = bm.faces.new(bottom_verts)
    f_bot.material_index = mat_idx
    
    for i in range(segments):
        i_next = (i + 1) % segments
        v_b1 = bottom_verts[i]
        v_b2 = bottom_verts[i_next]
        v_t2 = top_verts[i_next]
        v_t1 = top_verts[i]
        f_side = bm.faces.new((v_b1, v_b2, v_t2, v_t1))
        f_side.material_index = mat_idx

def intersect_lines_2d(p1, d1, p2, d2):
    det = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(det) < 1e-8:
        return Vector((p1[0], p1[1]))
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    t = (dx * d2[1] - dy * d2[0]) / det
    return Vector((p1[0] + t * d1[0], p1[1] + t * d1[1]))

def build_trapezoid_frame_3d(bm, pts_3d, tube_w, tube_h, mat_idx):
    n = len(pts_3d)
    pts = [Vector(p) for p in pts_3d]
    
    # Plane basis vectors for planar 3D ring
    u_vec = (pts[1] - pts[0]).normalized()
    v_temp = (pts[3] - pts[0])
    n_vec = u_vec.cross(v_temp).normalized()
    v_vec = n_vec.cross(u_vec).normalized()
    
    origin = sum(pts, Vector((0, 0, 0))) / float(n)
    
    # Project 3D centerline to local 2D plane
    pts_2d = [Vector(((p - origin).dot(u_vec), (p - origin).dot(v_vec))) for p in pts]
    
    dirs = []
    normals = []
    for i in range(n):
        p_curr = pts_2d[i]
        p_next = pts_2d[(i + 1) % n]
        edge = p_next - p_curr
        d = edge.normalized()
        dirs.append(d)
        normals.append(Vector((-d[1], d[0])))

    v_outer_2d = []
    v_inner_2d = []
    half_h = tube_h / 2.0
    
    for i in range(n):
        prev_i = (i - 1 + n) % n
        out_p_prev = pts_2d[prev_i] + half_h * normals[prev_i]
        out_p_curr = pts_2d[i] + half_h * normals[i]
        out_pt = intersect_lines_2d(out_p_prev, dirs[prev_i], out_p_curr, dirs[i])
        v_outer_2d.append(out_pt)
        
        in_p_prev = pts_2d[prev_i] - half_h * normals[prev_i]
        in_p_curr = pts_2d[i] - half_h * normals[i]
        in_pt = intersect_lines_2d(in_p_prev, dirs[prev_i], in_p_curr, dirs[i])
        v_inner_2d.append(in_pt)

    half_w = tube_w / 2.0
    bm_verts_ring = []
    
    # Unproject back to 3D and form profile rings
    for i in range(n):
        out_3d = origin + v_outer_2d[i].x * u_vec + v_outer_2d[i].y * v_vec
        in_3d  = origin + v_inner_2d[i].x  * u_vec + v_inner_2d[i].y  * v_vec
        
        v0 = bm.verts.new(out_3d - half_w * n_vec)
        v1 = bm.verts.new(out_3d + half_w * n_vec)
        v2 = bm.verts.new(in_3d  + half_w * n_vec)
        v3 = bm.verts.new(in_3d  - half_w * n_vec)
        bm_verts_ring.append((v0, v1, v2, v3))
        
    for i in range(n):
        i_next = (i + 1) % n
        r1 = bm_verts_ring[i]
        r2 = bm_verts_ring[i_next]
        
        f0 = bm.faces.new((r1[0], r1[1], r2[1], r2[0]))
        f1 = bm.faces.new((r1[1], r1[2], r2[2], r2[1]))
        f2 = bm.faces.new((r1[2], r1[3], r2[3], r2[2]))
        f3 = bm.faces.new((r1[3], r1[0], r2[0], r2[3]))
        
        for f in (f0, f1, f2, f3):
            f.material_index = mat_idx

# 1. Main Tabletop (White finish, material index 0)
# Tabletop dimensions: 1.40m wide, 0.70m deep, 0.03m thick, top surface at Z = 0.75m
add_box(bm, (0.0, 0.0, 0.735), (1.40, 0.70, 0.03), mat_idx=0)

# 2. Angled Trapezoid Metal Leg Frames (Black metal finish, material index 1)
# Leg frames angle outward both in depth (Y: 0.44m top -> 0.62m bottom) 
# and width (X: ±0.52m top -> ±0.62m bottom) to create distinct trapezoidal frames.

trap_pts_right = [
    Vector((0.52, -0.22, 0.705)),  # Top Front
    Vector((0.52,  0.22, 0.705)),  # Top Back
    Vector((0.62,  0.31, 0.035)),  # Bottom Back
    Vector((0.62, -0.31, 0.035))   # Bottom Front
]

trap_pts_left = [
    Vector((-0.52, -0.22, 0.705)),  # Top Front
    Vector((-0.52,  0.22, 0.705)),  # Top Back
    Vector((-0.62,  0.31, 0.035)),  # Bottom Back
    Vector((-0.62, -0.31, 0.035))   # Bottom Front
]

# Right trapezoidal leg frame
build_trapezoid_frame_3d(bm, trap_pts_right, tube_w=0.03, tube_h=0.03, mat_idx=1)

# Left trapezoidal leg frame
build_trapezoid_frame_3d(bm, trap_pts_left, tube_w=0.03, tube_h=0.03, mat_idx=1)

# 3. Top Support Crossbars (Black metal, material index 1)
add_box(bm, (0.0, -0.18, 0.705), (0.99, 0.025, 0.025), mat_idx=1)
add_box(bm, (0.0,  0.18, 0.705), (0.99, 0.025, 0.025), mat_idx=1)

# 4. Lower Shelf Support Crossbars (Black metal, material index 1)
add_box(bm, (0.0, -0.15, 0.33), (1.10, 0.025, 0.025), mat_idx=1)
add_box(bm, (0.0,  0.15, 0.33), (1.10, 0.025, 0.025), mat_idx=1)

# 5. Rectangular Lower Shelf (Dark gray board, material index 2)
# Dimensions: 1.04m wide, 0.44m deep, 0.018m thick
add_box(bm, (0.0, 0.0, 0.3515), (1.04, 0.44, 0.018), mat_idx=2)

# 6. Rubber Foot Pads (Black rubber, material index 3)
feet_coords = [
    (-0.62, -0.31),
    (-0.62,  0.31),
    ( 0.62, -0.31),
    ( 0.62,  0.31)
]
for fx, fy in feet_coords:
    add_cylinder(bm, (fx, fy, 0.010), radius=0.018, height=0.020, segments=16, mat_idx=3)

# 7. Hardware Details - Brackets & Screws (Chrome, material index 4)
bracket_positions = [
    (-0.38, -0.18), (0.38, -0.18),
    (-0.38,  0.18), (0.38,  0.18)
]
for bx, by in bracket_positions:
    add_box(bm, (bx, by, 0.7185), (0.05, 0.05, 0.003), mat_idx=4)
    add_cylinder(bm, (bx - 0.015, by - 0.015, 0.716), radius=0.0035, height=0.003, segments=10, mat_idx=4)
    add_cylinder(bm, (bx + 0.015, by + 0.015, 0.716), radius=0.0035, height=0.003, segments=10, mat_idx=4)

shelf_bracket_positions = [
    (-0.51, -0.15), (-0.51, 0.15),
    ( 0.51, -0.15), ( 0.51, 0.15)
]
for sbx, sby in shelf_bracket_positions:
    add_box(bm, (sbx, sby, 0.338), (0.018, 0.035, 0.012), mat_idx=4)

# Finalize mesh data
bm.to_mesh(mesh)
bm.free()

# Set face smoothing
for poly in mesh.polygons:
    poly.use_smooth = True

# Add procedural Bevel Modifier for clean edge highlights
bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0025
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)
bevel_mod.harden_normals = True

# Add Weighted Normal Modifier for realistic CAD shading
wn_mod = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True
