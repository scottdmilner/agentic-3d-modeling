import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# -------------------------------------------------------------
# Clear Scene & Reset 3D Cursor
# -------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)
bpy.context.scene.cursor.location = (0, 0, 0)

# Master BMesh to aggregate all geometry
bm_main = bmesh.new()

def merge_bm(src_bm):
    """Helper to cleanly merge a source BMesh into the main BMesh."""
    temp_mesh = bpy.data.meshes.new("temp")
    src_bm.to_mesh(temp_mesh)
    bm_main.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    src_bm.free()

def merge_bm_to(src_bm, target_bm):
    """Helper to merge one sub-BMesh into another target BMesh."""
    temp_mesh = bpy.data.meshes.new("temp")
    src_bm.to_mesh(temp_mesh)
    target_bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    src_bm.free()

# -------------------------------------------------------------
# 1. Base Deck Plate (Elongated flat rectangular mounting plate)
# -------------------------------------------------------------
bm_plate = bmesh.new()
bmesh.ops.create_cube(bm_plate, size=1.0)
for v in bm_plate.verts:
    v.co.x *= 0.24         # 24 cm length
    v.co.y *= 0.07         # 7 cm depth
    v.co.z = (v.co.z + 0.5) * 0.008  # 0.8 cm height starting from Z=0

# Bevel vertical corner edges to make a rounded rectangular deck
vert_edges = list({e for e in bm_plate.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.005})
if vert_edges:
    bmesh.ops.bevel(bm_plate, geom=vert_edges, offset=0.015, segments=6, affect='EDGES')

# Bevel top outer edges for a smooth polished chamfer
top_edges = list({e for e in bm_plate.edges if all(v.co.z > 0.007 for v in e.verts)})
if top_edges:
    bmesh.ops.bevel(bm_plate, geom=top_edges, offset=0.0015, segments=3, affect='EDGES')

merge_bm(bm_plate)

# -------------------------------------------------------------
# 2. Base Escutcheon Collar (Decorative base ring)
# -------------------------------------------------------------
bm_collar = bmesh.new()
bmesh.ops.create_cone(
    bm_collar,
    cap_ends=True,
    cap_tris=False,
    segments=32,
    radius1=0.027,
    radius2=0.023,
    depth=0.012
)
bm_collar.transform(Matrix.Translation((0, 0, 0.014)))

top_bot_edges = list({e for e in bm_collar.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 0.001})
if top_bot_edges:
    bmesh.ops.bevel(bm_collar, geom=top_bot_edges, offset=0.001, segments=2, affect='EDGES')

merge_bm(bm_collar)

# -------------------------------------------------------------
# 3. Main Body Column
# -------------------------------------------------------------
bm_body = bmesh.new()
bmesh.ops.create_cone(
    bm_body,
    cap_ends=True,
    cap_tris=False,
    segments=32,
    radius1=0.021,
    radius2=0.019,
    depth=0.11
)
bm_body.transform(Matrix.Translation((0, 0, 0.075)))
merge_bm(bm_body)

# Decorative seam ring at top of body column
bm_ring = bmesh.new()
bmesh.ops.create_cone(
    bm_ring,
    cap_ends=True,
    cap_tris=False,
    segments=32,
    radius1=0.0205,
    radius2=0.0205,
    depth=0.005
)
bm_ring.transform(Matrix.Translation((0, 0, 0.128)))
merge_bm(bm_ring)

# -------------------------------------------------------------
# 4. Lever Handle Assembly
# -------------------------------------------------------------
bm_handle_all = bmesh.new()

# Lateral valve housing extending from body
bm_valve = bmesh.new()
bmesh.ops.create_cone(bm_valve, cap_ends=True, cap_tris=False, segments=24, radius1=0.0125, radius2=0.0115, depth=0.03)
bm_valve.transform(Matrix.Rotation(math.radians(90), 4, 'Y'))
bm_valve.transform(Matrix.Translation((0.023, 0, 0)))
merge_bm_to(bm_valve, bm_handle_all)

# Lever hub dome
bm_hub = bmesh.new()
bmesh.ops.create_uvsphere(bm_hub, u_segments=24, v_segments=16, radius=0.012)
bm_hub.transform(Matrix.Scale(0.65, 4, (1, 0, 0)))
bm_hub.transform(Matrix.Translation((0.038, 0, 0)))
merge_bm_to(bm_hub, bm_handle_all)

# Lever stick
bm_stick = bmesh.new()
bmesh.ops.create_cone(bm_stick, cap_ends=True, cap_tris=False, segments=20, radius1=0.0045, radius2=0.003, depth=0.09)
for v in bm_stick.verts:
    v.co.z += 0.045
rot_stick = Matrix.Rotation(math.radians(-68), 4, 'Y') @ Matrix.Rotation(math.radians(10), 4, 'X')
bm_stick.transform(rot_stick)
bm_stick.transform(Matrix.Translation((0.039, 0, 0)))
merge_bm_to(bm_stick, bm_handle_all)

# Lever tip sphere cap
bm_tip = bmesh.new()
bmesh.ops.create_uvsphere(bm_tip, u_segments=16, v_segments=12, radius=0.0035)
tip_pos = rot_stick @ Vector((0, 0, 0.09)) + Vector((0.039, 0, 0))
bm_tip.transform(Matrix.Translation(tip_pos))
merge_bm_to(bm_tip, bm_handle_all)

# Place and rotate handle assembly on main body column
mat_h = Matrix.Translation((0, 0, 0.065)) @ Matrix.Rotation(math.radians(-25), 4, 'Z')
bm_handle_all.transform(mat_h)
merge_bm(bm_handle_all)

# -------------------------------------------------------------
# 5. Tall Curved Gooseneck Spout
# -------------------------------------------------------------
curve_data = bpy.data.curves.new(name="GooseneckCurve", type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 0.0105
curve_data.bevel_resolution = 12
curve_data.use_fill_caps = True

spline = curve_data.splines.new('BEZIER')

# Bezier control points defining high gooseneck arch
points = [
    ((0.0, 0.0, 0.12), (0.0, 0.0, 0.08), (0.0, 0.0, 0.20)),
    ((0.0, 0.0, 0.30), (0.0, 0.0, 0.25), (0.0, 0.0, 0.37)),
    ((0.0, 0.08, 0.385), (0.0, 0.03, 0.385), (0.0, 0.14, 0.385)),
    ((0.0, 0.165, 0.23), (0.0, 0.165, 0.28), (0.0, 0.165, 0.20))
]

spline.bezier_points.add(len(points) - 1)
for i, (co, hl, hr) in enumerate(points):
    bp = spline.bezier_points[i]
    bp.co = Vector(co)
    bp.handle_left = Vector(hl)
    bp.handle_right = Vector(hr)
    bp.handle_left_type = 'FREE'
    bp.handle_right_type = 'FREE'

spout_curve_obj = bpy.data.objects.new("SpoutCurveObj", curve_data)
bpy.context.collection.objects.link(spout_curve_obj)

dg = bpy.context.evaluated_depsgraph_get()
spout_mesh = bpy.data.meshes.new_from_object(spout_curve_obj.evaluated_get(dg))
bpy.data.objects.remove(spout_curve_obj, do_unlink=True)

bm_spout = bmesh.new()
bm_spout.from_mesh(spout_mesh)
bpy.data.meshes.remove(spout_mesh)

merge_bm(bm_spout)

# -------------------------------------------------------------
# 6. Aerator / Nozzle Assembly at Spout Tip
# -------------------------------------------------------------
bm_nozzle = bmesh.new()
bmesh.ops.create_cone(
    bm_nozzle,
    cap_ends=True,
    cap_tris=False,
    segments=32,
    radius1=0.0122,
    radius2=0.0112,
    depth=0.022
)
bm_nozzle.transform(Matrix.Translation((0, 0, -0.011)))

# Bevel outer rims of nozzle casing
edge_sel = [e for e in bm_nozzle.edges if len(e.link_faces) == 2]
top_bot = list({e for e in edge_sel if abs(e.verts[0].co.z - e.verts[1].co.z) < 0.001})
if top_bot:
    bmesh.ops.bevel(bm_nozzle, geom=top_bot, offset=0.0008, segments=2, affect='EDGES')

# Recessed aerator outlet detail (using set for unique vertices)
bottom_faces = [f for f in bm_nozzle.faces if f.normal.z < -0.9]
if bottom_faces:
    res = bmesh.ops.inset_individual(bm_nozzle, faces=bottom_faces, thickness=0.0018)
    inset_faces = res.get('faces', [])
    if inset_faces:
        inset_verts = list({v for f in inset_faces for v in f.verts})
        bmesh.ops.translate(bm_nozzle, vec=(0, 0, 0.003), verts=inset_verts)
        res2 = bmesh.ops.inset_individual(bm_nozzle, faces=inset_faces, thickness=0.0012)
        inset_faces2 = res2.get('faces', [])
        if inset_faces2:
            inset_verts2 = list({v for f in inset_faces2 for v in f.verts})
            bmesh.ops.translate(bm_nozzle, vec=(0, 0, -0.002), verts=inset_verts2)

bm_nozzle.transform(Matrix.Translation((0.0, 0.165, 0.225)))
merge_bm(bm_nozzle)

# -------------------------------------------------------------
# 7. Deck Plate Hardware Caps / Mounting Studs
# -------------------------------------------------------------
for x_pos in [-0.085, 0.085]:
    bm_bolt = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bolt, u_segments=16, v_segments=12, radius=0.0055)
    bm_bolt.transform(Matrix.Scale(0.4, 4, (0, 0, 1)))
    bm_bolt.transform(Matrix.Translation((x_pos, 0, 0.0085)))
    merge_bm(bm_bolt)

# -------------------------------------------------------------
# Finalize Mesh & Apply Smooth Shading
# -------------------------------------------------------------
bmesh.ops.remove_doubles(bm_main, dist=0.0001)
bmesh.ops.recalc_face_normals(bm_main)

final_mesh = bpy.data.meshes.new("Kitchen_Faucet_Mesh")
bm_main.to_mesh(final_mesh)
bm_main.free()

faucet_obj = bpy.data.objects.new("Kitchen_Faucet", final_mesh)
bpy.context.collection.objects.link(faucet_obj)

bpy.context.view_layer.objects.active = faucet_obj
faucet_obj.select_set(True)
bpy.ops.object.shade_smooth()
