import math
import bmesh
import bpy
from mathutils import Vector, Matrix

# Clear default scene completely
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for cat in (
    bpy.data.meshes,
    bpy.data.materials,
    bpy.data.curves,
    bpy.data.lights,
    bpy.data.cameras,
):
    for item in list(cat):
        cat.remove(item)

# ------------------------------------------------------------------------------
# Material Setup: Soft Pale Blush Pink Fabric
# ------------------------------------------------------------------------------
pink_mat = bpy.data.materials.new(name="BlushPinkFabric")
pink_mat.use_nodes = True
nodes = pink_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

# Calibrated sRGB blush pink converted to linear RGB space
blush_color = (0.78, 0.42, 0.46, 1.0)

if bsdf:
    bsdf.inputs["Base Color"].default_value = blush_color

    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.85

    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.12

    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.5
    elif "Sheen" in bsdf.inputs:
        bsdf.inputs["Sheen"].default_value = 0.5


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


# Helper functions for outline geometry
def get_x_outer(v):
    # Smooth hip/thigh silhouette contour
    return 0.25 + 0.035 * math.sin(math.pi * v) - 0.02 * v


def get_z_displacement(x, y, v):
    # Organic flat-lay fabric ripples and drape
    z = 0.006 * math.cos(x * 7.0) * math.cos(y * 6.0)
    z += 0.003 * math.sin(x * 18.0 + y * 14.0)
    z += 0.002 * math.cos(x * 32.0 - y * 24.0)

    # Elastic waistband gathered ripples at top
    if v > 0.80:
        w_factor = (v - 0.80) / 0.20
        z += 0.003 * math.sin(x * 110.0) * w_factor

    return z


# ------------------------------------------------------------------------------
# Main Garment Mesh (Seamless Grid with Inverted-V Cutout)
# ------------------------------------------------------------------------------
def create_shorts_body():
    bm = bmesh.new()

    nu_leg = 14
    ny_leg = 14
    ny_upper = 18

    y_bottom = -0.22
    y_crotch = -0.02
    y_top = 0.22

    # 1. Right Leg Grid
    verts_R = []
    for iv in range(ny_leg + 1):
        t_leg = iv / ny_leg
        y = y_bottom + t_leg * (y_crotch - y_bottom)
        v_glob = (y - y_bottom) / (y_top - y_bottom)

        x_out = get_x_outer(v_glob)
        x_in = 0.08 * (1.0 - t_leg) ** 0.85

        row = []
        for iu in range(nu_leg + 1):
            u = iu / nu_leg
            x = x_in + u * (x_out - x_in)
            z = get_z_displacement(x, y, v_glob)
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        verts_R.append(row)

    for iv in range(ny_leg):
        for iu in range(nu_leg):
            bm.faces.new(
                (
                    verts_R[iv][iu],
                    verts_R[iv][iu + 1],
                    verts_R[iv + 1][iu + 1],
                    verts_R[iv + 1][iu],
                )
            )

    # 2. Left Leg Grid
    verts_L = []
    for iv in range(ny_leg + 1):
        t_leg = iv / ny_leg
        y = y_bottom + t_leg * (y_crotch - y_bottom)
        v_glob = (y - y_bottom) / (y_top - y_bottom)

        x_out = get_x_outer(v_glob)
        x_in = 0.08 * (1.0 - t_leg) ** 0.85

        row = []
        for iu in range(nu_leg + 1):
            u = iu / nu_leg
            x = -(x_in + u * (x_out - x_in))
            z = get_z_displacement(x, y, v_glob)
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        verts_L.append(row)

    for iv in range(ny_leg):
        for iu in range(nu_leg):
            bm.faces.new(
                (
                    verts_L[iv][iu],
                    verts_L[iv][iu + 1],
                    verts_L[iv + 1][iu + 1],
                    verts_L[iv + 1][iu],
                )
            )

    # 3. Upper Body Grid (Merging at crotch seam line)
    verts_U = []

    # Row 0 at y_crotch uses existing top vertices of Left and Right legs
    row_0 = []
    for iu in range(nu_leg, -1, -1):
        row_0.append(verts_L[ny_leg][iu])
    for iu in range(1, nu_leg + 1):
        row_0.append(verts_R[ny_leg][iu])
    verts_U.append(row_0)

    # Remaining upper body rows
    n_up_total = 2 * nu_leg
    for iv in range(1, ny_upper + 1):
        t_up = iv / ny_upper
        y = y_crotch + t_up * (y_top - y_crotch)
        v_glob = (y - y_bottom) / (y_top - y_bottom)

        x_out = get_x_outer(v_glob)

        row = []
        for iu in range(n_up_total + 1):
            u = iu / n_up_total
            x = -x_out + u * (2.0 * x_out)
            z = get_z_displacement(x, y, v_glob)
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        verts_U.append(row)

    for iv in range(ny_upper):
        for iu in range(n_up_total):
            bm.faces.new(
                (
                    verts_U[iv][iu],
                    verts_U[iv][iu + 1],
                    verts_U[iv + 1][iu + 1],
                    verts_U[iv + 1][iu],
                )
            )

    mesh = bpy.data.meshes.new("ShortsMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ShortsBody", mesh)
    bpy.context.collection.objects.link(obj)

    select_only(obj)

    # Add fabric thickness
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.005
    solid.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Smooth surface subdivision
    subd = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subd.levels = 2
    subd.render_levels = 2

    return obj


# ------------------------------------------------------------------------------
# Waistband Trim & Seam Detail
# ------------------------------------------------------------------------------
def create_waistband_trim():
    curve_data = bpy.data.curves.new(name="WaistbandCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.006
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new("BEZIER")
    pts = [
        (-0.235, 0.215, 0.005),
        (-0.120, 0.212, 0.007),
        (0.000, 0.210, 0.008),
        (0.120, 0.212, 0.007),
        (0.235, 0.215, 0.005),
    ]
    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    wb_obj = bpy.data.objects.new("WaistbandTrim", curve_data)
    bpy.context.collection.objects.link(wb_obj)

    select_only(wb_obj)
    bpy.ops.object.convert(target="MESH")
    return wb_obj


# ------------------------------------------------------------------------------
# Tied Drawstring Cord Detail
# ------------------------------------------------------------------------------
def create_drawstring_bow():
    curve_data = bpy.data.curves.new(name="DrawstringCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0035
    curve_data.bevel_resolution = 4

    # Bow Left Loop
    s1 = curve_data.splines.new("BEZIER")
    pts1 = [
        (0.000, 0.185, 0.012),
        (-0.035, 0.205, 0.016),
        (-0.055, 0.175, 0.015),
        (-0.025, 0.155, 0.013),
        (0.000, 0.185, 0.012),
    ]
    s1.bezier_points.add(len(pts1) - 1)
    for i, p in enumerate(pts1):
        bp = s1.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    # Bow Right Loop
    s2 = curve_data.splines.new("BEZIER")
    pts2 = [
        (0.000, 0.185, 0.012),
        (0.035, 0.205, 0.016),
        (0.055, 0.175, 0.015),
        (0.025, 0.155, 0.013),
        (0.000, 0.185, 0.012),
    ]
    s2.bezier_points.add(len(pts2) - 1)
    for i, p in enumerate(pts2):
        bp = s2.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    # Hanging Strand Left
    s3 = curve_data.splines.new("BEZIER")
    pts3 = [
        (-0.005, 0.180, 0.012),
        (-0.020, 0.130, 0.014),
        (-0.040, 0.070, 0.011),
        (-0.025, 0.010, 0.007),
    ]
    s3.bezier_points.add(len(pts3) - 1)
    for i, p in enumerate(pts3):
        bp = s3.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    # Hanging Strand Right
    s4 = curve_data.splines.new("BEZIER")
    pts4 = [
        (0.005, 0.180, 0.012),
        (0.022, 0.125, 0.014),
        (0.035, 0.065, 0.011),
        (0.048, -0.015, 0.007),
    ]
    s4.bezier_points.add(len(pts4) - 1)
    for i, p in enumerate(pts4):
        bp = s4.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    ds_obj = bpy.data.objects.new("DrawstringBow", curve_data)
    bpy.context.collection.objects.link(ds_obj)

    select_only(ds_obj)
    bpy.ops.object.convert(target="MESH")
    return ds_obj


# ------------------------------------------------------------------------------
# Eyelet Ring Trim
# ------------------------------------------------------------------------------
def create_eyelet_rings():
    bm = bmesh.new()
    for side in [-1, 1]:
        center = Vector((side * 0.016, 0.185, 0.011))
        # Create filled annulus ring for eyelet
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=0.006,
            radius2=0.006,
            depth=0.002,
            matrix=Matrix.Translation(center),
        )

    mesh = bpy.data.meshes.new("EyeletsMesh")
    bm.to_mesh(mesh)
    bm.free()

    eyelets_obj = bpy.data.objects.new("EyeletRings", mesh)
    bpy.context.collection.objects.link(eyelets_obj)
    return eyelets_obj


# ------------------------------------------------------------------------------
# Build Assembly & Output Final Model
# ------------------------------------------------------------------------------
shorts_body = create_shorts_body()
waistband_trim = create_waistband_trim()
drawstring_bow = create_drawstring_bow()
eyelet_rings = create_eyelet_rings()

parts = [shorts_body, waistband_trim, drawstring_bow, eyelet_rings]

for part in parts:
    select_only(part)
    if len(part.data.materials) == 0:
        part.data.materials.append(pink_mat)
    else:
        part.data.materials[0] = pink_mat

bpy.ops.object.select_all(action="DESELECT")
for part in parts:
    part.select_set(True)

bpy.context.view_layer.objects.active = shorts_body
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Flat_Laid_Blush_Shorts"

# Ensure smooth shading on all faces
for poly in final_obj.data.polygons:
    poly.use_smooth = True