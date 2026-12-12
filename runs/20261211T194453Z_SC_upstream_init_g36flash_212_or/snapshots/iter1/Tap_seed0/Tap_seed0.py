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

# 1. Deck Plate (Escutcheon Plate)
deck_verts = add_cube(bm, (0.24, 0.064, 0.008), (0, 0, 0.005))
deck_set = set(deck_verts)
deck_edges = [e for e in bm.edges if e.verts[0] in deck_set and e.verts[1] in deck_set]
vert_edges = [e for e in deck_edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.004]
if vert_edges:
    bmesh.ops.bevel(bm, geom=vert_edges, offset=0.016, segments=6, profile=0.5)

# 2. Base Gasket
gasket_verts = add_cube(bm, (0.244, 0.068, 0.002), (0, 0, 0.001))
gasket_set = set(gasket_verts)
gasket_edges = [e for e in bm.edges if e.verts[0] in gasket_set and e.verts[1] in gasket_set]
g_vert_edges = [e for e in gasket_edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.001]
if g_vert_edges:
    bmesh.ops.bevel(bm, geom=g_vert_edges, offset=0.018, segments=6, profile=0.5)

# 3. Central Base Pillar & Swivel Housing
add_cylinder(bm, 0.027, 0.025, 0.006, (0, 0, 0.012))
add_cylinder(bm, 0.024, 0.022, 0.015, (0, 0, 0.0225))
add_cylinder(bm, 0.022, 0.021, 0.090, (0, 0, 0.075))
add_cylinder(bm, 0.0226, 0.0226, 0.004, (0, 0, 0.065))
add_cylinder(bm, 0.021, 0.0195, 0.015, (0, 0, 0.1275))
add_cylinder(bm, 0.0195, 0.0185, 0.010, (0, 0, 0.140))

# 4. Control Handle Assembly
handle_center = Vector((0.012, -0.012, 0.070))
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
p0.co = Vector((0.0, 0.0, 0.138))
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

# Apply smooth shading
bpy.ops.object.shade_smooth()