import bpy
import bmesh
import math
import mathutils

# Clear existing objects in scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# -----------------------------------------------------------------------------
# Math & 2D Profile Helpers
# -----------------------------------------------------------------------------
def transform_2d(x, y, R):
    """Centers and rotates 2D corner points to align symmetrically facing forward (+Y)."""
    cx = R * 0.38
    cy = R * 0.38
    dx = x - cx
    dy = y - cy
    angle = math.pi / 4.0  # 45 degrees
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    rx = dx * cos_a - dy * sin_a
    ry = dx * sin_a + dy * cos_a
    return rx, ry

def generate_shelf_2d_points(R, r_corner, n_arc=24):
    """Generates 2D closed polygon outline for a 90-degree rounded corner shelf."""
    raw_pts = []
    
    # 1. Back corner arc around (r_corner, r_corner)
    n_back = 8
    for i in range(n_back + 1):
        a = math.pi + (0.5 * math.pi) * (i / n_back)
        x = r_corner + r_corner * math.cos(a)
        y = r_corner + r_corner * math.sin(a)
        raw_pts.append((x, y))
        
    # 2. Right corner arc around (R - r_corner, r_corner)
    n_corner = 6
    for i in range(1, n_corner + 1):
        a = 1.5 * math.pi + (0.5 * math.pi) * (i / n_corner)
        x = (R - r_corner) + r_corner * math.cos(a)
        y = r_corner + r_corner * math.sin(a)
        raw_pts.append((x, y))
        
    # 3. Front curved arc around (0, 0) with radius R
    a_start = math.asin(r_corner / R)
    a_end = math.acos(r_corner / R)
    for i in range(1, n_arc):
        a = a_start + (a_end - a_start) * (i / n_arc)
        x = R * math.cos(a)
        y = R * math.sin(a)
        raw_pts.append((x, y))
        
    # 4. Top/Left corner arc around (r_corner, R - r_corner)
    for i in range(n_corner + 1):
        a = 0.0 + (0.5 * math.pi) * (i / n_corner)
        x = r_corner + r_corner * math.cos(a)
        y = (R - r_corner) + r_corner * math.sin(a)
        raw_pts.append((x, y))
        
    return [transform_2d(px, py, R) for px, py in raw_pts]

def add_cylinder(bm, p_start, p_end, radius, segments=16):
    """Creates a cylinder in BMesh between two 3D coordinates."""
    v1 = mathutils.Vector(p_start)
    v2 = mathutils.Vector(p_end)
    vec = v2 - v1
    length = vec.length
    if length < 1e-6:
        return
    mid = (v1 + v2) / 2.0
    up = mathutils.Vector((0, 0, 1))
    dir_vec = vec.normalized()
    rot_quat = up.rotation_difference(dir_vec)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=mathutils.Matrix.Translation(mid) @ rot_quat.to_matrix().to_4x4()
    )

def add_cone(bm, p_start, p_end, r1, r2, segments=16):
    """Creates a tapered cone in BMesh between two 3D coordinates."""
    v1 = mathutils.Vector(p_start)
    v2 = mathutils.Vector(p_end)
    vec = v2 - v1
    length = vec.length
    if length < 1e-6:
        return
    mid = (v1 + v2) / 2.0
    up = mathutils.Vector((0, 0, 1))
    dir_vec = vec.normalized()
    rot_quat = up.rotation_difference(dir_vec)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=length,
        matrix=mathutils.Matrix.Translation(mid) @ rot_quat.to_matrix().to_4x4()
    )

def build_shelf_panel(bm, pts, z_base, thickness):
    """Extrudes a solid 3D shelf surface panel from a 2D profile."""
    n = len(pts)
    v_bot = [bm.verts.new((x, y, z_base)) for x, y in pts]
    v_top = [bm.verts.new((x, y, z_base + thickness)) for x, y in pts]
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new([v_bot[i], v_bot[ni], v_top[ni], v_top[i]])

def build_frame_rim(bm, pts_in, pts_out, z_base, height):
    """Extrudes an outer hollow metal frame rim surrounding the shelf panel."""
    n = len(pts_in)
    z_top = z_base + height
    v_in_bot = [bm.verts.new((x, y, z_base)) for x, y in pts_in]
    v_out_bot = [bm.verts.new((x, y, z_base)) for x, y in pts_out]
    v_in_top = [bm.verts.new((x, y, z_top)) for x, y in pts_in]
    v_out_top = [bm.verts.new((x, y, z_top)) for x, y in pts_out]
    
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new([v_out_bot[i], v_out_bot[ni], v_out_top[ni], v_out_top[i]])
        bm.faces.new([v_in_bot[ni], v_in_bot[i], v_in_top[i], v_in_top[ni]])
        bm.faces.new([v_out_bot[ni], v_out_bot[i], v_in_bot[i], v_in_bot[ni]])
        bm.faces.new([v_out_top[i], v_out_top[ni], v_in_top[ni], v_in_top[i]])

# -----------------------------------------------------------------------------
# Main Assembly Setup
# -----------------------------------------------------------------------------
R_outer = 0.42
R_inner = 0.408
r_corner_out = 0.038
r_corner_in = 0.033

shelf_heights = [0.15, 0.58, 1.01]
post_total_height = 1.15
post_radius = 0.012

# 3 Corner Post positions in rotated space
p_back = transform_2d(r_corner_out, r_corner_out, R_outer)
p_right = transform_2d(R_outer - r_corner_out, r_corner_out, R_outer)
p_left = transform_2d(r_corner_out, R_outer - r_corner_out, R_outer)
p_center = transform_2d(R_outer * 0.38, R_outer * 0.38, R_outer)

posts = [p_back, p_right, p_left]

# =============================================================================
# 1. METALLIC FRAME GEOMETRY
# =============================================================================
bm_frame = bmesh.new()

# Vertical Support Posts, Feet, Finial Top Caps, and Collar Clamps
for px, py in posts:
    # Rubber / Metal Foot Pad
    add_cone(bm_frame, (px, py, 0.0), (px, py, 0.03), 0.018, 0.012, segments=20)
    # Main Vertical Support Tube
    add_cylinder(bm_frame, (px, py, 0.03), (px, py, post_total_height), post_radius, segments=20)
    # Decorative Top Cap
    add_cone(bm_frame, (px, py, post_total_height), (px, py, post_total_height + 0.025), 0.014, 0.006, segments=20)
    # Mounting Collar Clamps at each shelf level
    for z_s in shelf_heights:
        add_cylinder(bm_frame, (px, py, z_s - 0.01), (px, py, z_s + 0.025), 0.015, segments=20)

# Outer Metal Rims and Under-shelf Cross-Support Bracing
pts_in = generate_shelf_2d_points(R_inner, r_corner_in)
pts_out = generate_shelf_2d_points(R_outer, r_corner_out)

for z_s in shelf_heights:
    # Metal Border Frame Rim
    build_frame_rim(bm_frame, pts_in, pts_out, z_s - 0.005, 0.028)
    
    # Structural Under-shelf Support Bars
    for p_dest in posts:
        add_cylinder(bm_frame, (p_center[0], p_center[1], z_s - 0.003),
                               (p_dest[0], p_dest[1], z_s - 0.003),
                               radius=0.005, segments=12)

# Back Protective Guard Rails
p_mid_left = ((p_back[0] + p_left[0]) / 2.0, (p_back[1] + p_left[1]) / 2.0)
p_mid_right = ((p_back[0] + p_right[0]) / 2.0, (p_back[1] + p_right[1]) / 2.0)

for idx, z_s in enumerate(shelf_heights):
    if idx < 2:  # Lower and middle shelves: double back rails
        rail_z_list = [z_s + 0.08, z_s + 0.16]
        for r_z in rail_z_list:
            add_cylinder(bm_frame, (p_back[0], p_back[1], r_z), (p_left[0], p_left[1], r_z), 0.0035, segments=12)
            add_cylinder(bm_frame, (p_back[0], p_back[1], r_z), (p_right[0], p_right[1], r_z), 0.0035, segments=12)
        # Vertical support pins for rails
        add_cylinder(bm_frame, (p_mid_left[0], p_mid_left[1], z_s + 0.02), (p_mid_left[0], p_mid_left[1], z_s + 0.17), 0.0035, segments=12)
        add_cylinder(bm_frame, (p_mid_right[0], p_mid_right[1], z_s + 0.02), (p_mid_right[0], p_mid_right[1], z_s + 0.17), 0.0035, segments=12)
    else:  # Top shelf: single gallery rail
        r_z = z_s + 0.07
        add_cylinder(bm_frame, (p_back[0], p_back[1], r_z), (p_left[0], p_left[1], r_z), 0.0035, segments=12)
        add_cylinder(bm_frame, (p_back[0], p_back[1], r_z), (p_right[0], p_right[1], r_z), 0.0035, segments=12)
        add_cylinder(bm_frame, (p_mid_left[0], p_mid_left[1], z_s + 0.02), (p_mid_left[0], p_mid_left[1], r_z), 0.0035, segments=12)
        add_cylinder(bm_frame, (p_mid_right[0], p_mid_right[1], z_s + 0.02), (p_mid_right[0], p_mid_right[1], r_z), 0.0035, segments=12)

# Finalize Frame Mesh
for f in bm_frame.faces:
    f.smooth = True

mesh_frame = bpy.data.meshes.new("Frame_Mesh")
bm_frame.to_mesh(mesh_frame)
bm_frame.free()

obj_frame = bpy.data.objects.new("Shelf_Frame", mesh_frame)
bpy.context.scene.collection.objects.link(obj_frame)

# =============================================================================
# 2. DARK SHELF SURFACES GEOMETRY
# =============================================================================
bm_panels = bmesh.new()

for z_s in shelf_heights:
    build_shelf_panel(bm_panels, pts_in, z_s, 0.016)

for f in bm_panels.faces:
    f.smooth = True

mesh_panels = bpy.data.meshes.new("Panels_Mesh")
bm_panels.to_mesh(mesh_panels)
bm_panels.free()

obj_panels = bpy.data.objects.new("Shelf_Panels", mesh_panels)
bpy.context.scene.collection.objects.link(obj_panels)

# =============================================================================
# 3. MATERIALS & FINISHING
# =============================================================================
def create_material(name, color, metallic, roughness):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_metal = create_material("Metallic_Frame", (0.08, 0.08, 0.09, 1.0), 0.85, 0.25)
mat_dark_shelf = create_material("Dark_Shelf_Surface", (0.025, 0.022, 0.020, 1.0), 0.0, 0.45)

obj_frame.data.materials.append(mat_metal)
obj_panels.data.materials.append(mat_dark_shelf)

for p in mesh_frame.polygons:
    p.use_smooth = True
for p in mesh_panels.polygons:
    p.use_smooth = True

# Add subtle Bevel Modifiers for smooth hard-surface edge highlights
bev_frame = obj_frame.modifiers.new(name="Bevel", type='BEVEL')
bev_frame.width = 0.0015
bev_frame.segments = 2

bev_panels = obj_panels.modifiers.new(name="Bevel", type='BEVEL')
bev_panels.width = 0.002
bev_panels.segments = 2