import math
import bmesh
import bpy
from mathutils import Vector, Matrix

# Clear scene completely
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for cat in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights, bpy.data.cameras):
    for item in list(cat):
        cat.remove(item)

# ------------------------------------------------------------------------------
# Material Setup: Calibrated Soft Blush Pink Fabric
# ------------------------------------------------------------------------------
pink_mat = bpy.data.materials.new(name="SoftBlushPinkFabric")
pink_mat.use_nodes = True
nodes = pink_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

# Calibrated blush pink in linear RGB space to avoid overexposure clipping
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.48, 0.22, 0.25, 1.0)
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.85
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.08
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.08
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.5


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


# ------------------------------------------------------------------------------
# Main Flat-Laid Shorts Mesh Creation
# ------------------------------------------------------------------------------
bm = bmesh.new()

nx = 40
ny = 40

x_min, x_max = -0.32, 0.32
y_min, y_max = -0.24, 0.22
y_crotch = 0.02

grid_verts = []
for iy in range(ny + 1):
    ty = iy / ny
    y = y_min + ty * (y_max - y_min)
    row = []
    for ix in range(nx + 1):
        tx = ix / nx
        x = x_min + tx * (x_max - x_min)

        # Body outline contour width
        if y > y_crotch:
            t_up = (y - y_crotch) / (y_max - y_crotch)
            half_w = 0.26 + 0.03 * math.sin(t_up * math.pi) - 0.02 * t_up
        else:
            t_leg = (y - y_min) / (y_crotch - y_min)
            half_w = 0.28 - 0.02 * (1.0 - t_leg)

        # Inverted-V crotch cutout logic
        cut_w = 0.10
        if y <= y_crotch:
            t_cut = (y_crotch - y) / (y_crotch - y_min)
            v_inner_x = cut_w * t_cut
        else:
            v_inner_x = 0.0

        # Gentle organic fabric flat-lay folds/ripples
        z = 0.004 * math.sin(x * 12.0) * math.cos(y * 10.0)
        z += 0.002 * math.cos(x * 25.0 + y * 18.0)
        z += 0.003 * (y / y_max) ** 2

        # Validate geometry inclusion within shorts silhouette
        is_valid = True
        if abs(x) > half_w:
            is_valid = False
        if y <= y_crotch and abs(x) < v_inner_x:
            is_valid = False

        if is_valid:
            v = bm.verts.new((x, y, z))
            row.append(v)
        else:
            row.append(None)
    grid_verts.append(row)

# Connect quad faces
for iy in range(ny):
    for ix in range(nx):
        v00 = grid_verts[iy][ix]
        v10 = grid_verts[iy][ix + 1]
        v11 = grid_verts[iy + 1][ix + 1]
        v01 = grid_verts[iy + 1][ix]

        if v00 and v10 and v11 and v01:
            bm.faces.new((v00, v10, v11, v01))

# Cleanup unused vertices
bmesh.ops.delete(
    bm,
    geom=[v for v in bm.verts if len(v.link_faces) == 0],
    context="VERTS",
)

mesh = bpy.data.meshes.new("ShortsBodyMesh")
bm.to_mesh(mesh)
bm.free()

shorts_obj = bpy.data.objects.new("ShortsBody", mesh)
bpy.context.collection.objects.link(shorts_obj)
select_only(shorts_obj)

# Solidify for fabric thickness
mod_solid = shorts_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.006
mod_solid.offset = 0
bpy.ops.object.modifier_apply(modifier="Solidify")

# Subdivision for smooth fabric drape
mod_sub = shorts_obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 2
mod_sub.render_levels = 2

# ------------------------------------------------------------------------------
# Waistband Seam Band
# ------------------------------------------------------------------------------
curve_wb = bpy.data.curves.new(name="WaistbandCurve", type="CURVE")
curve_wb.dimensions = "3D"
curve_wb.bevel_depth = 0.008
curve_wb.bevel_resolution = 4

spline_wb = curve_wb.splines.new("BEZIER")
wb_pts = [
    (-0.24, 0.22, 0.006),
    (-0.12, 0.218, 0.007),
    (0.00, 0.217, 0.008),
    (0.12, 0.218, 0.007),
    (0.24, 0.22, 0.006),
]
spline_wb.bezier_points.add(len(wb_pts) - 1)
for i, p in enumerate(wb_pts):
    bp = spline_wb.bezier_points[i]
    bp.co = p
    bp.handle_left_type = "AUTO"
    bp.handle_right_type = "AUTO"

wb_obj = bpy.data.objects.new("Waistband", curve_wb)
bpy.context.collection.objects.link(wb_obj)
select_only(wb_obj)
bpy.ops.object.convert(target="MESH")

# ------------------------------------------------------------------------------
# Tied Drawstring Cord
# ------------------------------------------------------------------------------
curve_ds = bpy.data.curves.new(name="DrawstringCurve", type="CURVE")
curve_ds.dimensions = "3D"
curve_ds.bevel_depth = 0.004
curve_ds.bevel_resolution = 4

# Bow Loop Left
s_l = curve_ds.splines.new("BEZIER")
pts_l = [
    (0.0, 0.19, 0.012),
    (-0.04, 0.21, 0.015),
    (-0.06, 0.17, 0.014),
    (-0.02, 0.15, 0.012),
    (0.0, 0.19, 0.012),
]
s_l.bezier_points.add(len(pts_l) - 1)
for i, p in enumerate(pts_l):
    bp = s_l.bezier_points[i]
    bp.co = p
    bp.handle_left_type = "AUTO"
    bp.handle_right_type = "AUTO"

# Bow Loop Right
s_r = curve_ds.splines.new("BEZIER")
pts_r = [
    (0.0, 0.19, 0.012),
    (0.04, 0.21, 0.015),
    (0.06, 0.17, 0.014),
    (0.02, 0.15, 0.012),
    (0.0, 0.19, 0.012),
]
s_r.bezier_points.add(len(pts_r) - 1)
for i, p in enumerate(pts_r):
    bp = s_r.bezier_points[i]
    bp.co = p
    bp.handle_left_type = "AUTO"
    bp.handle_right_type = "AUTO"

# Tail Left
s_tl = curve_ds.splines.new("BEZIER")
pts_tl = [
    (-0.005, 0.185, 0.012),
    (-0.02, 0.13, 0.013),
    (-0.035, 0.07, 0.010),
    (-0.025, 0.01, 0.008),
]
s_tl.bezier_points.add(len(pts_tl) - 1)
for i, p in enumerate(pts_tl):
    bp = s_tl.bezier_points[i]
    bp.co = p
    bp.handle_left_type = "AUTO"
    bp.handle_right_type = "AUTO"

# Tail Right
s_tr = curve_ds.splines.new("BEZIER")
pts_tr = [
    (0.005, 0.185, 0.012),
    (0.02, 0.125, 0.013),
    (0.032, 0.065, 0.010),
    (0.045, -0.015, 0.008),
]
s_tr.bezier_points.add(len(pts_tr) - 1)
for i, p in enumerate(pts_tr):
    bp = s_tr.bezier_points[i]
    bp.co = p
    bp.handle_left_type = "AUTO"
    bp.handle_right_type = "AUTO"

ds_obj = bpy.data.objects.new("Drawstring", curve_ds)
bpy.context.collection.objects.link(ds_obj)
select_only(ds_obj)
bpy.ops.object.convert(target="MESH")

# ------------------------------------------------------------------------------
# Join Parts & Material Assignment
# ------------------------------------------------------------------------------
all_parts = [shorts_obj, wb_obj, ds_obj]
for p in all_parts:
    select_only(p)
    if len(p.data.materials) == 0:
        p.data.materials.append(pink_mat)
    else:
        p.data.materials[0] = pink_mat

bpy.ops.object.select_all(action="DESELECT")
for p in all_parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = shorts_obj
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Flat_Laid_Blush_Shorts"

for poly in final_obj.data.polygons:
    poly.use_smooth = True