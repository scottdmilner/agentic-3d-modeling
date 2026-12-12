import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# Scene Cleanup
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# ---------------------------------------------------------
# Main BMesh Construction
# ---------------------------------------------------------
bm = bmesh.new()

def add_cylinder(bm, r1, r2, h, pos, rot=None, segments=32):
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        radius1=r1,
        radius2=r2,
        depth=h,
        segments=segments
    )
    mat = Matrix.Translation(pos)
    if rot is not None:
        if isinstance(rot, Euler):
            mat = mat @ rot.to_matrix().to_4x4()
        elif isinstance(rot, Matrix):
            mat = mat @ rot.to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=res['verts'])
    return res['verts']

def add_cube(bm, size_vec, pos, rot=None):
    res = bmesh.ops.create_cube(bm, size=1.0)
    mat = Matrix.Translation(pos)
    if rot is not None:
        if isinstance(rot, Euler):
            mat = mat @ rot.to_matrix().to_4x4()
        elif isinstance(rot, Matrix):
            mat = mat @ rot.to_4x4()
    mat = mat @ Matrix.Scale(size_vec[0], 4, (1, 0, 0)) @ Matrix.Scale(size_vec[1], 4, (0, 1, 0)) @ Matrix.Scale(size_vec[2], 4, (0, 0, 1))
    bmesh.ops.transform(bm, matrix=mat, verts=res['verts'])
    return res['verts']

def add_rounded_plate(bm, size_x, size_y, height, radius, pos, corner_segments=8, top_bevel=0.0):
    """Generates a clean rounded-corner rectangular plate (escutcheon / gasket) with quad sides."""
    hx = size_x / 2.0 - radius
    hy = size_y / 2.0 - radius

    profile_2d = []
    centers = [
        (hx, hy, 0, math.pi / 2),
        (-hx, hy, math.pi / 2, math.pi),
        (-hx, -hy, math.pi, 3 * math.pi / 2),
        (hx, -hy, 3 * math.pi / 2, 2 * math.pi)
    ]

    for cx, cy, start_angle, end_angle in centers:
        for i in range(corner_segments):
            angle = start_angle + (end_angle - start_angle) * (i / corner_segments)
            px = cx + radius * math.cos(angle)
            py = cy + radius * math.sin(angle)
            profile_2d.append((px, py))

    N = len(profile_2d)
    z_bot = pos[2]
    z_top = pos[2] + height

    bot_verts = [bm.verts.new((px + pos[0], py + pos[1], z_bot)) for px, py in profile_2d]
    bm.faces.new(bot_verts)

    if top_bevel > 0 and height > top_bevel * 1.2:
        z_mid = z_top - top_bevel
        mid_verts = [bm.verts.new((px + pos[0], py + pos[1], z_mid)) for px, py in profile_2d]
        scale_x = (size_x - 2 * top_bevel) / size_x
        scale_y = (size_y - 2 * top_bevel) / size_y
        top_verts = [bm.verts.new((px * scale_x + pos[0], py * scale_y + pos[1], z_top)) for px, py in profile_2d]

        for i in range(N):
            ni = (i + 1) % N
            bm.faces.new([bot_verts[i], bot_verts[ni], mid_verts[ni], mid_verts[i]])

        for i in range(N):
            ni = (i + 1) % N
            bm.faces.new([mid_verts[i], mid_verts[ni], top_verts[ni], top_verts[i]])

        bm.faces.new(reversed(top_verts))
        return bot_verts + mid_verts + top_verts
    else:
        top_verts = [bm.verts.new((px + pos[0], py + pos[1], z_top)) for px, py in profile_2d]
        for i in range(N):
            ni = (i + 1) % N
            bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])

        bm.faces.new(reversed(top_verts))
        return bot_verts + top_verts

# 1. Base Gasket (Clean rubber seal under deck plate)
add_rounded_plate(bm, size_x=0.244, size_y=0.068, height=0.002, radius=0.020, pos=(0, 0, 0.0), corner_segments=8, top_bevel=0.0)

# 2. Deck Plate (Escutcheon Plate sitting directly on gasket)
add_rounded_plate(bm, size_x=0.240, size_y=0.064, height=0.008, radius=0.018, pos=(0, 0, 0.002), corner_segments=8, top_bevel=0.002)

# 3. Central Base Pillar & Swivel Housing
add_cylinder(bm, 0.027, 0.025, 0.006, (0, 0, 0.013))
add_cylinder(bm, 0.024, 0.022, 0.015, (0, 0, 0.0235))
add_cylinder(bm, 0.022, 0.021, 0.090, (0, 0, 0.076))
add_cylinder(bm, 0.0226, 0.0226, 0.004, (0, 0, 0.066))
add_cylinder(bm, 0.021, 0.0195, 0.015, (0, 0, 0.1285))
add_cylinder(bm, 0.0195, 0.0185, 0.010, (0, 0, 0.141))

# 4. Control Handle Assembly
handle_center = Vector((0.012, -0.012, 0.071))
handle_rot = Euler((math.radians(15), 0, math.radians(-30)), 'XYZ')
cyl_rot = Euler((0, math.radians(90), 0), 'XYZ')
val_rot_mat = handle_rot.to_matrix() @ cyl_rot.to_matrix()
val_rot = val_rot_mat.to_euler()

def add_handle_part(offset, r1, r2, h, seg=24):
    pos = handle_center + handle_rot.to_matrix() @ offset
    return add_cylinder(bm, r1, r2, h, pos, val_rot, segments=seg)

add_handle_part(Vector((0.010, 0, 0)), 0.0135, 0.013, 0.022)
add_handle_part(Vector((0.021, 0, 0)), 0.013, 0.010, 0.010)
add_handle_part(Vector((0.028, 0, 0)), 0.005, 0.004, 0.012)

lever_rot = handle_rot.to_matrix() @ Euler((0, math.radians(-20), 0), 'XYZ').to_matrix()
lever_pos = handle_center + handle_rot.to_matrix() @ Vector((0.065, 0, 0.015))
lever_verts = add_cube(bm, (0.095, 0.013, 0.006), lever_pos, lever_rot.to_euler())
lever_set = set(lever_verts)
lever_edges = [e for e in bm.edges if e.verts[0] in lever_set and e.verts[1] in lever_set]
if lever_edges:
    bmesh.ops.bevel(bm, geom=lever_edges, offset=0.0015, segments=3, profile=0.5)

# Temperature indicator dot
dot_pos = handle_center + handle_rot.to_matrix() @ Vector((0.016, 0, 0.014))
add_cylinder(bm, 0.0025, 0.0025, 0.003, dot_pos, handle_rot, segments=12)

# 5. Aerator Head
head_pos = Vector((0.0, 0.185, 0.240))
tilt_rot = Euler((math.radians(5), 0, 0), 'XYZ')

def add_head_part(offset, r1, r2, h, seg=32):
    pos = head_pos + tilt_rot.to_matrix() @ offset
    return add_cylinder(bm, r1, r2, h, pos, tilt_rot, segments=seg)

add_head_part(Vector((0, 0, -0.0175)), 0.012, 0.0155, 0.035)
add_head_part(Vector((0, 0, -0.018)), 0.0145, 0.0145, 0.004)
add_head_part(Vector((0, 0, -0.036)), 0.0158, 0.0145, 0.006)
add_head_part(Vector((0, 0, -0.038)), 0.0135, 0.0135, 0.002)

btn_pos = head_pos + tilt_rot.to_matrix() @ Vector((0, -0.0145, -0.020))
btn_verts = add_cube(bm, (0.008, 0.005, 0.018), btn_pos, tilt_rot)
btn_set = set(btn_verts)
btn_edges = [e for e in bm.edges if e.verts[0] in btn_set and e.verts[1] in btn_set]
if btn_edges:
    bmesh.ops.bevel(bm, geom=btn_edges, offset=0.001, segments=2, profile=0.5)

num_holes = 10
for i in range(num_holes):
    ang = i * (2 * math.pi / num_holes)
    nx = 0.009 * math.cos(ang)
    ny = 0.009 * math.sin(ang)
    add_head_part(Vector((nx, ny - 0.001, -0.0395)), 0.0012, 0.0008, 0.003, seg=8)

# Recalculate face normals for clean shading
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Convert BMesh body to object
main_mesh = bpy.data.meshes.new("FaucetMainMesh")
bm.to_mesh(main_mesh)
bm.free()

main_obj = bpy.data.objects.new("FaucetBody", main_mesh)
bpy.context.collection.objects.link(main_obj)

# ---------------------------------------------------------
# Gooseneck Spout Curve Creation
# ---------------------------------------------------------
curve_data = bpy.data.curves.new(name="GooseneckCurve", type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 0.0105
curve_data.bevel_resolution = 12
curve_data.use_fill_caps = True

spline = curve_data.splines.new('BEZIER')
spline.bezier_points.add(2)

p0 = spline.bezier_points[0]
p0.co = Vector((0.0, 0.0, 0.139))
p0.handle_left = Vector((0.0, 0.0, 0.10))
p0.handle_right = Vector((0.0, 0.0, 0.27))

p1 = spline.bezier_points[1]
p1.co = Vector((0.0, 0.075, 0.370))
p1.handle_left = Vector((0.0, 0.015, 0.370))
p1.handle_right = Vector((0.0, 0.135, 0.370))

p2 = spline.bezier_points[2]
p2.co = Vector((0.0, 0.185, 0.240))
p2.handle_left = Vector((0.0, 0.185, 0.295))
p2.handle_right = Vector((0.0, 0.185, 0.200))

spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
bpy.context.collection.objects.link(spout_obj)

# Convert curve to mesh
bpy.ops.object.select_all(action='DESELECT')
spout_obj.select_set(True)
bpy.context.view_layer.objects.active = spout_obj
bpy.ops.object.convert(target='MESH')

# ---------------------------------------------------------
# Combine Components into Single Object
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
main_obj.select_set(True)
spout_obj.select_set(True)
bpy.context.view_layer.objects.active = main_obj
bpy.ops.object.join()

faucet_object = bpy.context.active_object
faucet_object.name = "Kitchen_Faucet"

# Apply smooth shading cleanly
bpy.ops.object.shade_smooth()