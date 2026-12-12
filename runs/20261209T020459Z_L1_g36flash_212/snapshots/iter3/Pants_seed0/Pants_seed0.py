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
# Geometry 1: Main Shorts Body (Realistic Silhouette & Smooth Crotch Arch)
# ------------------------------------------------------------------------------
def create_shorts_body():
    mesh = bpy.data.meshes.new("ShortsMesh")
    obj = bpy.data.objects.new("ShortsBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 32  # Across half-leg width
    nv = 48  # Along height (bottom hem to top waistband)

    v_crotch = 0.44  # Fraction where crotch apex meets center line
    v_waistband = 0.80  # Fraction where waistband casing starts

    verts_grid = []

    for iv in range(nv + 1):
        v = iv / nv
        row = []

        # Calculate Inner Boundary (smooth crotch arc & center seam)
        if v < v_crotch:
            t = v / v_crotch
            # Smooth rounded inverted-U/V arch for crotch cutout
            x_in = 0.14 * (math.cos(t * math.pi * 0.5) ** 1.35)
            y_in = -0.20 + t * 0.22
        else:
            t = (v - v_crotch) / (1.0 - v_crotch)
            x_in = 0.0
            y_in = 0.02 + t * 0.20

        # Calculate Outer Boundary (realistic tailored hip flare and inward waist curve)
        if v <= 0.60:
            t_hip = v / 0.60
            x_out = 0.32 + 0.035 * math.sin(t_hip * math.pi * 0.5)
        else:
            t_waist = (v - 0.60) / 0.40
            # Curve inward from hip (0.355) to waist (0.290)
            x_out = 0.355 - 0.065 * (t_waist**1.2)

        y_out = -0.20 + v * 0.42

        for iu in range(nu + 1):
            u = iu / nu

            # Interpolate (x, y) across fabric
            x = x_in + u * (x_out - x_in)
            y = y_in + u * (y_out - y_in)

            # Leg opening hem subtle natural downward drape curve
            if v < 0.10:
                hem_factor = 1.0 - (v / 0.10)
                y -= 0.010 * math.sin(math.pi * u) * hem_factor

            # Natural organic Z-drape (cloth flat-lay height variations)
            z = 0.006 * math.sin(u * math.pi) * math.sin(v * math.pi)
            z += 0.0025 * math.sin(x * 18.0 + y * 14.0)

            # Waistband seam channel indent at boundary
            if abs(v - v_waistband) < 0.025:
                indent = math.cos((v - v_waistband) / 0.025 * (math.pi * 0.5))
                z -= 0.0018 * indent

            # Distinct elastic waistband casing and gathered ripples
            if v >= v_waistband:
                w_t = (v - v_waistband) / (1.0 - v_waistband)
                z += 0.0025 + 0.0015 * w_t
                # Fine gather wrinkles along X
                z += 0.0028 * math.sin(x * 140.0) * w_t
                y += 0.0010 * math.sin(x * 140.0) * w_t

            # Soft folded hem turnup edge profile
            if v <= 0.05:
                z += 0.0020 * math.sin((1.0 - v / 0.05) * math.pi)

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

    # Mirror Modifier (Left & Right Leg Symmetry)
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
# Geometry 2: Elastic Waistband Top Trim
# ------------------------------------------------------------------------------
def create_waistband():
    curve_data = bpy.data.curves.new(name="WaistbandCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0045
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new("BEZIER")
    pts = [
        (-0.292, 0.218, 0.007),
        (-0.150, 0.214, 0.009),
        (0.000, 0.212, 0.010),
        (0.150, 0.214, 0.009),
        (0.292, 0.218, 0.007),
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
        (-0.015, 0.170, 0.012),
        (-0.025, 0.120, 0.014),
        (-0.010, 0.060, 0.013),
        (-0.035, -0.010, 0.008),
        (-0.055, -0.070, 0.005),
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
        (0.015, 0.170, 0.012),
        (0.025, 0.120, 0.014),
        (0.010, 0.060, 0.013),
        (0.035, -0.020, 0.008),
        (0.050, -0.080, 0.005),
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
            (side * 0.190, 0.175, 0.008),
            (side * 0.260, 0.120, 0.009),
            (side * 0.330, 0.050, 0.007),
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
        center = Vector((side * 0.015, 0.170, 0.011))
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