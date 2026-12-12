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

def add_strut(bm, p1, p2, width, height, mat_idx=1):
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    center = (p1 + p2) / 2.0
    dir_z = vec.normalized()
    
    if abs(dir_z.z) < 0.9:
        ref = Vector((0, 0, 1))
    else:
        ref = Vector((0, 1, 0))
        
    dir_x = dir_z.cross(ref).normalized()
    dir_y = dir_z.cross(dir_x).normalized()
    
    dx = width / 2.0
    dy = height / 2.0
    dz = length / 2.0
    
    local_verts = [
        Vector((-dx, -dy, -dz)), Vector((dx, -dy, -dz)),
        Vector((dx, dy, -dz)), Vector((-dx, dy, -dz)),
        Vector((-dx, -dy, dz)), Vector((dx, -dy, dz)),
        Vector((dx, dy, dz)), Vector((-dx, dy, dz))
    ]
    
    bm_verts = []
    for lv in local_verts:
        world_v = center + lv.x * dir_x + lv.y * dir_y + lv.z * dir_z
        bm_verts.append(bm.verts.new(world_v))
        
    faces = [
        bm.faces.new((bm_verts[3], bm_verts[2], bm_verts[1], bm_verts[0])),
        bm.faces.new((bm_verts[4], bm_verts[5], bm_verts[6], bm_verts[7])),
        bm.faces.new((bm_verts[0], bm_verts[1], bm_verts[5], bm_verts[4])),
        bm.faces.new((bm_verts[1], bm_verts[2], bm_verts[6], bm_verts[5])),
        bm.faces.new((bm_verts[2], bm_verts[3], bm_verts[7], bm_verts[6])),
        bm.faces.new((bm_verts[3], bm_verts[0], bm_verts[4], bm_verts[7])),
    ]
    for f in faces:
        f.material_index = mat_idx

def build_mitered_frame_3d(bm, pts, tube_w, tube_h, mat_idx):
    n = len(pts)
    dirs = []
    for i in range(n):
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        dirs.append((p_next - p_curr).normalized())
        
    rings = []
    for i in range(n):
        p_curr = pts[i]
        d_in = dirs[(i - 1 + n) % n]
        d_out = dirs[i]
        
        plane_norm = d_in.cross(d_out)
        if plane_norm.length < 1e-5:
            plane_norm = Vector((1, 0, 0))
        else:
            plane_norm.normalize()
            
        in_norm_prev = plane_norm.cross(d_in).normalized()
        in_norm_curr = plane_norm.cross(d_out).normalized()
        
        bisector = (in_norm_prev + in_norm_curr).normalized()
        dot = abs(bisector.dot(in_norm_curr))
        miter_scale = 1.0 / max(dot, 0.2)
        miter_vec = bisector * miter_scale
        
        half_w = tube_w / 2.0
        half_h = tube_h / 2.0
        
        v0 = bm.verts.new(p_curr + half_h * miter_vec + half_w * plane_norm)
        v1 = bm.verts.new(p_curr + half_h * miter_vec - half_w * plane_norm)
        v2 = bm.verts.new(p_curr - half_h * miter_vec - half_w * plane_norm)
        v3 = bm.verts.new(p_curr - half_h * miter_vec + half_w * plane_norm)
        rings.append((v0, v1, v2, v3))
        
    for i in range(n):
        i_next = (i + 1) % n
        r1 = rings[i]
        r2 = rings[i_next]
        
        f0 = bm.faces.new((r1[0], r1[1], r2[1], r2[0]))
        f1 = bm.faces.new((r1[1], r1[2], r2[2], r2[1]))
        f2 = bm.faces.new((r1[2], r1[3], r2[3], r2[2]))
        f3 = bm.faces.new((r1[3], r1[0], r2[0], r2[3]))
        
        for f in (f0, f1, f2, f3):
            f.material_index = mat_idx


# 1. Tabletop (White finish, material index 0)
# Dimensions: 1.40m wide, 0.70m deep, 0.03m thick, top surface at Z = 0.75m
add_box(bm, (0.0, 0.0, 0.735), (1.40, 0.70, 0.03), mat_idx=0)


# 2. Pronounced Angled Trapezoidal Metal Leg Frames (Black metal finish, material index 1)
# Top frame section is narrower (Y span = 0.36m, X = +/-0.50m)
# Bottom frame section angles outward to be wider (Y span = 0.66m, X = +/-0.58m)
left_trap_pts = [
    Vector((-0.50, -0.18, 0.710)),  # Top Front
    Vector((-0.50,  0.18, 0.710)),  # Top Back
    Vector((-0.58,  0.33, 0.030)),  # Bottom Back (angled outward in X & Y)
    Vector((-0.58, -0.33, 0.030))   # Bottom Front (angled outward in X & Y)
]

right_trap_pts = [
    Vector((0.50, -0.18, 0.710)),   # Top Front
    Vector((0.50,  0.18, 0.710)),   # Top Back
    Vector((0.58,  0.33, 0.030)),   # Bottom Back (angled outward in X & Y)
    Vector((0.58, -0.33, 0.030))    # Bottom Front (angled outward in X & Y)
]

# Build left and right 3D trapezoidal leg frames using 35mm x 35mm square tubing
build_mitered_frame_3d(bm, left_trap_pts, tube_w=0.035, tube_h=0.035, mat_idx=1)
build_mitered_frame_3d(bm, right_trap_pts, tube_w=0.035, tube_h=0.035, mat_idx=1)


# 3. Top Support Apron Crossbars (Black metal, material index 1)
# Connecting the top of left and right trapezoid frames directly under the tabletop
add_strut(bm, Vector((-0.50, -0.18, 0.710)), Vector((0.50, -0.18, 0.710)), 0.025, 0.025, mat_idx=1)
add_strut(bm, Vector((-0.50,  0.18, 0.710)), Vector((0.50,  0.18, 0.710)), 0.025, 0.025, mat_idx=1)


# 4. Lower Shelf Support Crossbars (Black metal, material index 1)
# Positioned at Z = 0.32m, spanning between the angled legs
z_shelf_supp = 0.320
t_ratio = (0.710 - z_shelf_supp) / (0.710 - 0.030)

x_leg_lower = -0.50 + t_ratio * (-0.58 - (-0.50))
y_leg_front_lower = -0.18 + t_ratio * (-0.33 - (-0.18))
y_leg_back_lower = 0.18 + t_ratio * (0.33 - 0.18)

# Lower front & rear crossbars
p_lf_front = Vector((x_leg_lower, y_leg_front_lower, z_shelf_supp))
p_rf_front = Vector((-x_leg_lower, y_leg_front_lower, z_shelf_supp))
p_lf_back  = Vector((x_leg_lower, y_leg_back_lower, z_shelf_supp))
p_rf_back  = Vector((-x_leg_lower, y_leg_back_lower, z_shelf_supp))

add_strut(bm, p_lf_front, p_rf_front, 0.025, 0.025, mat_idx=1)
add_strut(bm, p_lf_back, p_rf_back, 0.025, 0.025, mat_idx=1)


# 5. Rectangular Lower Shelf (Dark gray board, material index 2)
# Dimensions: 1.06m wide, 0.50m deep, 0.018m thick resting on lower crossbars
shelf_z_center = z_shelf_supp + 0.0125 + 0.009
add_box(bm, (0.0, 0.0, shelf_z_center), (1.06, 0.50, 0.018), mat_idx=2)


# 6. Rubber Foot Pads (Black rubber, material index 3)
# Located at the 4 bottom corners of the trapezoidal leg frames
feet_positions = [
    (-0.58, -0.33),
    (-0.58,  0.33),
    ( 0.58, -0.33),
    ( 0.58,  0.33)
]
for fx, fy in feet_positions:
    add_cylinder(bm, (fx, fy, 0.010), radius=0.020, height=0.020, segments=16, mat_idx=3)


# 7. Hardware Details - Brackets & Screws (Chrome, material index 4)
# Top mounting plates
top_bracket_positions = [
    (-0.45, -0.18), (0.45, -0.18),
    (-0.45,  0.18), (0.45,  0.18)
]
for bx, by in top_bracket_positions:
    add_box(bm, (bx, by, 0.7185), (0.05, 0.04, 0.004), mat_idx=4)
    add_cylinder(bm, (bx - 0.015, by, 0.716), radius=0.0035, height=0.004, segments=10, mat_idx=4)
    add_cylinder(bm, (bx + 0.015, by, 0.716), radius=0.0035, height=0.004, segments=10, mat_idx=4)

# Shelf support brackets
shelf_bracket_x = (x_leg_lower - 0.015)
shelf_bracket_positions = [
    (shelf_bracket_x, y_leg_front_lower), (shelf_bracket_x, y_leg_back_lower),
    (-shelf_bracket_x, y_leg_front_lower), (-shelf_bracket_x, y_leg_back_lower)
]
for sbx, sby in shelf_bracket_positions:
    add_box(bm, (sbx, sby, z_shelf_supp), (0.020, 0.035, 0.015), mat_idx=4)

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

# Add Weighted Normal Modifier for realistic shading
wn_mod = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True
