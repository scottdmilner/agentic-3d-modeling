import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing objects and data blocks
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
# Material Setup: Soft Pale Pink / Blush Fabric
# ------------------------------------------------------------------------------
pink_mat = bpy.data.materials.new(name="BlushPinkFabric")
pink_mat.use_nodes = True
nodes = pink_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

blush_color = (0.95, 0.77, 0.81, 1.0)

if bsdf:
    bsdf.inputs["Base Color"].default_value = blush_color
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.75
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.08
    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = blush_color


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


# ------------------------------------------------------------------------------
# Geometry 1: Main Shorts Body (Flat-Laid Garment with Inverted-V Cutout)
# ------------------------------------------------------------------------------
def create_shorts_body():
    mesh = bpy.data.meshes.new("ShortsMesh")
    obj = bpy.data.objects.new("ShortsBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 24  # Across half-leg width
    nv = 38  # Along height (bottom hem to waist)

    v_crotch = 0.44  # Crotch apex height fraction

    verts_grid = []

    for iv in range(nv + 1):
        v = iv / nv
        row = []
        for iu in range(nu + 1):
            u = iu / nu

            # Inner boundary (inseam / crotch line)
            if v < v_crotch:
                t = v / v_crotch
                # Inverted-V leg cutout profile
                x_in = 0.12 * (1.0 - t) ** 0.85
                y_in = -0.24 + t * (0.01 - (-0.24))
            else:
                t = (v - v_crotch) / (1.0 - v_crotch)
                x_in = 0.0
                y_in = 0.01 + t * (0.24 - 0.01)

            # Outer boundary (hip silhouette)
            hip_flare = 0.065 * math.sin(math.pi * v)
            x_out = 0.35 + hip_flare
            y_out = -0.24 + v * 0.48

            # Interpolated (x, y) across fabric
            x = x_in + u * (x_out - x_in)
            y = y_in + u * (y_out - y_in)

            # Leg opening hem subtle curve
            if v < 0.12:
                hem_factor = 1.0 - (v / 0.12)
                y -= 0.014 * math.sin(math.pi * u) * hem_factor

            # Top waistband slight curve
            if v > 0.88:
                waist_factor = (v - 0.88) / 0.12
                y -= 0.008 * (1.0 - u * u) * waist_factor

            # Flat-lay organic Z-drape / soft cloth ripples
            z = 0.007 * math.sin(u * math.pi) * math.sin(v * math.pi)
            z += 0.0035 * math.sin(x * 16.0 + y * 12.0)
            z += 0.0025 * math.cos(x * 24.0 - y * 18.0)

            # Gathered elastic wrinkles at waistband
            if v >= 0.82:
                w_t = (v - 0.82) / 0.18
                ripple = 0.003 * math.sin(x * 130.0) * w_t
                z += ripple
                y += ripple * 0.25

            # Folded hem ridge
            if v <= 0.05:
                z += 0.0025 * math.sin((1.0 - v / 0.05) * math.pi)

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        verts_grid.append(row)

    # Construct Quad Mesh
    for iv in range(nv):
        for iu in range(nu):
            v0 = verts_grid[iv][iu]
            v1 = verts_grid[iv][iu + 1]
            v2 = verts_grid[iv + 1][iu + 1]
            v3 = verts_grid[iv + 1][iu]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    # Mirror Modifier (Left & Right Leg Connection)
    select_only(obj)
    mirror = obj.modifiers.new(name="Mirror", type="MIRROR")
    mirror.use_axis[0] = True
    mirror.use_clip = True
    mirror.merge_threshold = 0.0005
    bpy.ops.object.modifier_apply(modifier="Mirror")

    # Solidify Fabric Thickness
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.004
    solid.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Subdivision Surface for Soft Smooth Cloth Curves
    subd = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subd.levels = 2
    subd.render_levels = 2

    return obj


# ------------------------------------------------------------------------------
# Geometry 2: Elastic Waistband Band
# ------------------------------------------------------------------------------
def create_waistband():
    curve_data = bpy.data.curves.new(name="WaistbandCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.005
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new("BEZIER")
    pts = [
        (-0.35, 0.232, 0.005),
        (-0.18, 0.228, 0.008),
        (0.0, 0.224, 0.009),
        (0.18, 0.228, 0.008),
        (0.35, 0.232, 0.005),
    ]
    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    wb_obj = bpy.data.objects.new("WaistbandBand", curve_data)
    bpy.context.collection.objects.link(wb_obj)

    select_only(wb_obj)
    bpy.ops.object.convert(target="MESH")
    return wb_obj


# ------------------------------------------------------------------------------
# Geometry 3: Drawstrings & Knotted Cord Details
# ------------------------------------------------------------------------------
def create_drawstring():
    curve_data = bpy.data.curves.new(name="DrawstringCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.003
    curve_data.bevel_resolution = 4

    # Left strand
    s1 = curve_data.splines.new("BEZIER")
    pts1 = [
        (-0.018, 0.195, 0.012),
        (-0.028, 0.155, 0.014),
        (-0.012, 0.105, 0.016),
        (-0.042, 0.035, 0.011),
        (-0.065, -0.045, 0.006),
    ]
    s1.bezier_points.add(len(pts1) - 1)
    for i, p in enumerate(pts1):
        bp = s1.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    # Right strand
    s2 = curve_data.splines.new("BEZIER")
    pts2 = [
        (0.018, 0.195, 0.012),
        (0.028, 0.155, 0.014),
        (0.012, 0.105, 0.016),
        (0.038, 0.025, 0.011),
        (0.055, -0.065, 0.006),
    ]
    s2.bezier_points.add(len(pts2) - 1)
    for i, p in enumerate(pts2):
        bp = s2.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    ds_obj = bpy.data.objects.new("Drawstring", curve_data)
    bpy.context.collection.objects.link(ds_obj)

    select_only(ds_obj)
    bpy.ops.object.convert(target="MESH")
    return ds_obj


# ------------------------------------------------------------------------------
# Geometry 4: Pocket Opening Piping Details
# ------------------------------------------------------------------------------
def create_pocket_piping():
    curve_data = bpy.data.curves.new(name="PocketPipingCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0025
    curve_data.bevel_resolution = 3

    for side in [-1, 1]:
        spline = curve_data.splines.new("BEZIER")
        pts = [
            (side * 0.22, 0.175, 0.009),
            (side * 0.29, 0.125, 0.010),
            (side * 0.35, 0.055, 0.008),
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = p
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"

    piping_obj = bpy.data.objects.new("PocketPiping", curve_data)
    bpy.context.collection.objects.link(piping_obj)

    select_only(piping_obj)
    bpy.ops.object.convert(target="MESH")
    return piping_obj


# ------------------------------------------------------------------------------
# Geometry 5: Waistband Eyelet Rings
# ------------------------------------------------------------------------------
def create_eyelets():
    bm = bmesh.new()
    for side in [-1, 1]:
        center = Vector((side * 0.018, 0.195, 0.011))
        bmesh.ops.create_circle(
            bm,
            cap_ends=False,
            radius=0.0055,
            segments=16,
            matrix=Matrix.Translation(center),
        )

    mesh = bpy.data.meshes.new("EyeletsMesh")
    bm.to_mesh(mesh)
    bm.free()

    eyelets_obj = bpy.data.objects.new("Eyelets", mesh)
    bpy.context.collection.objects.link(eyelets_obj)

    select_only(eyelets_obj)
    mod = eyelets_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod.thickness = 0.0025
    bpy.ops.object.modifier_apply(modifier="Solidify")

    return eyelets_obj


# ------------------------------------------------------------------------------
# Build Assembly & Apply Uniform Blush Pink Material
# ------------------------------------------------------------------------------
shorts_body = create_shorts_body()
waistband = create_waistband()
drawstring = create_drawstring()
pocket_piping = create_pocket_piping()
eyelets = create_eyelets()

parts = [shorts_body, waistband, drawstring, pocket_piping, eyelets]

for part in parts:
    select_only(part)
    if len(part.data.materials) == 0:
        part.data.materials.append(pink_mat)
    else:
        part.data.materials[0] = pink_mat

# Join into a single cohesive object sitting flat at origin
bpy.ops.object.select_all(action="DESELECT")
for part in parts:
    part.select_set(True)

bpy.context.view_layer.objects.active = shorts_body
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Flat_Laid_Blush_Shorts"

# Ensure smooth shading across all polygons
for poly in final_obj.data.polygons:
    poly.use_smooth = True