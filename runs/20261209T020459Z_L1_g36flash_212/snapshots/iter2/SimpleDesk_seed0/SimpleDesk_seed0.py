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

def build_3d_tube_frame(bm, pts, tube_w, tube_d, mat_idx):
    """Builds a continuous mitered 3D tubular polygon frame from a list of 3D coplanar points."""
    n = len(pts)
    e0 = pts[1] - pts[0]
    e1 = pts[2] - pts[1]
    norm = e0.cross(e1).normalized()
    
    dirs = []
    in_normals = []
    for i in range(n):
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        e = (p_next - p_curr).normalized()
        dirs.append(e)
        in_n = e.cross(norm).normalized()
        in_normals.append(in_n)
        
    rings = []
    half_d = tube_d / 2.0
    half_w = tube_w / 2.0
    
    for i in range(n):
        prev_i = (i - 1 + n) % n
        u_prev = in_normals[prev_i]
        u_curr = in_normals[i]
        
        miter = (u_prev + u_curr).normalized()
        dot = miter.dot(u_curr)
        miter_len = half_w / dot if abs(dot) > 1e-5 else half_w
        
        v_in = miter * miter_len
        v_out = norm * half_d
        p = pts[i]
        
        v0 = bm.verts.new(p + v_in + v_out)
        v1 = bm.verts.new(p + v_in - v_out)
        v2 = bm.verts.new(p - v_in - v_out)
        v3 = bm.verts.new(p - v_in + v_out)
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

# 1. Main Tabletop (Clean white finish, material index 0)
# Tabletop dimensions: 1.40m wide, 0.70m deep, 0.03m thick, top surface at Z = 0.75m
add_box(bm, (0.0, 0.0, 0.735), (1.40, 0.70, 0.03), mat_idx=0)

# 2. Angled Black Metal Trapezoidal Leg Frames (Material index 1)
# Leg frames angle inward towards the top in X (from X=±0.60 at floor to X=±0.50 at top)
# and expand outward at the bottom in Y (from Y=±0.25 at top to Y=±0.31 at floor).
left_frame_pts = [
    Vector((-0.50, -0.25, 0.705)),  # Top Front
    Vector((-0.50,  0.25, 0.705)),  # Top Back
    Vector((-0.60,  0.31, 0.030)),  # Bottom Back (angled outward)
    Vector((-0.60, -0.31, 0.030))   # Bottom Front (angled outward)
]

right_frame_pts = [
    Vector((0.50, -0.25, 0.705)),   # Top Front
    Vector((0.50,  0.25, 0.705)),   # Top Back
    Vector((0.60,  0.31, 0.030)),   # Bottom Back (angled outward)
    Vector((0.60, -0.31, 0.030))    # Bottom Front (angled outward)
]

# Build continuous mitered 3D trapezoid frames (tube thickness 0.03m x 0.03m)
build_3d_tube_frame(bm, left_frame_pts, tube_w=0.03, tube_d=0.03, mat_idx=1)
build_3d_tube_frame(bm, right_frame_pts, tube_w=0.03, tube_d=0.03, mat_idx=1)

# 3. Top Support Crossbars (Connecting left & right leg frames under tabletop, Black metal, mat_idx 1)
# Penetrate into side frames for continuous seamless joining
add_box(bm, (0.0, -0.20, 0.705), (1.04, 0.025, 0.025), mat_idx=1)
add_box(bm, (0.0,  0.20, 0.705), (1.04, 0.025, 0.025), mat_idx=1)

# 4. Lower Shelf Support Crossbars (Connecting leg frames at shelf level Z=0.31m, Black metal, mat_idx 1)
add_box(bm, (0.0, -0.16, 0.315), (1.14, 0.025, 0.025), mat_idx=1)
add_box(bm, (0.0,  0.16, 0.315), (1.14, 0.025, 0.025), mat_idx=1)

# 5. Rectangular Lower Shelf (Dark gray finish, resting on lower crossbars, mat_idx 2)
# Dimensions: 1.08m wide, 0.44m deep, 0.018m thick
add_box(bm, (0.0, 0.0, 0.3365), (1.08, 0.44, 0.018), mat_idx=2)

# 6. Rubber Foot Pads (Black rubber at bottom corners of trapezoid frames, mat_idx 3)
feet_positions = [
    (-0.60, -0.31),
    (-0.60,  0.31),
    ( 0.60, -0.31),
    ( 0.60,  0.31)
]
for fx, fy in feet_positions:
    add_cylinder(bm, (fx, fy, 0.015), radius=0.022, height=0.030, segments=16, mat_idx=3)

# 7. Hardware Details - Steel Mounting Brackets & Screws (Chrome, mat_idx 4)
top_bracket_positions = [
    (-0.48, -0.20), (0.48, -0.20),
    (-0.48,  0.20), (0.48,  0.20)
]
for bx, by in top_bracket_positions:
    add_box(bm, (bx, by, 0.719), (0.05, 0.05, 0.004), mat_idx=4)
    add_cylinder(bm, (bx - 0.015, by - 0.015, 0.716), radius=0.0035, height=0.004, segments=10, mat_idx=4)
    add_cylinder(bm, (bx + 0.015, by + 0.015, 0.716), radius=0.0035, height=0.004, segments=10, mat_idx=4)

shelf_bracket_positions = [
    (-0.535, -0.16), (-0.535, 0.16),
    ( 0.535, -0.16), ( 0.535, 0.16)
]
for sbx, sby in shelf_bracket_positions:
    add_box(bm, (sbx, sby, 0.3275), (0.018, 0.035, 0.012), mat_idx=4)

# Finalize mesh data
bm.to_mesh(mesh)
bm.free()

# Set face smoothing
for poly in mesh.polygons:
    poly.use_smooth = True

# Add procedural Bevel Modifier for sharp edge rounding
bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0025
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)
bevel_mod.harden_normals = True

# Add Weighted Normal Modifier for realistic shading
wn_mod = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True