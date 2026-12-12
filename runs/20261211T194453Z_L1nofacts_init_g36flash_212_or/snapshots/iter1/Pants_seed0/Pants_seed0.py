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
        bsdf.inputs["Roughness"].default_value = 0.70
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.05
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.05
    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = blush_color


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


# ------------------------------------------------------------------------------
# Geometry 1: Main Shorts Body with Straight Legs, Waistband Structure & Seams
# ------------------------------------------------------------------------------
def create_shorts_body():
    mesh = bpy.data.meshes.new("ShortsMesh")
    obj = bpy.data.objects.new("ShortsBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 28  # Resolution across width of one leg
    nv = 44  # Resolution along height (hem to waist)

    y_bottom = -0.24
    y_top = 0.24
    y_crotch = -0.02
    wb_v_start = 0.82  # Waistband region start threshold

    verts_grid = []

    for iv in range(nv + 1):
        v = iv / nv
        y_val = y_bottom + v * (y_top - y_bottom)
        row = []

        for iu in range(nu + 1):
            u = iu / nu

            # Inner boundary: Inverted-V leg cutout below crotch apex
            if y_val < y_crotch:
                t_crotch = (y_crotch - y_val) / (y_crotch - y_bottom)
                x_in = 0.085 * (t_crotch**0.9)
            else:
                x_in = 0.0

            # Outer boundary: Straight/slightly tapered side seam profile (no fan flaring)
            x_out = 0.265 + 0.012 * math.sin(v * math.pi)

            # Interpolate X and Y across fabric grid
            x = x_in + u * (x_out - x_in)
            y = y_val

            # Soft flat-laid Z profile with gentle fabric drape ripples
            z = 0.003 * math.sin(u * math.pi) * math.cos(v * math.pi * 0.5)
            z += 0.002 * math.sin(x * 14.0 + y * 10.0)
            z += 0.0015 * math.cos(x * 22.0 - y * 16.0)

            # Folded hem edge (bottom boundary definition)
            if v <= 0.05:
                hem_t = (0.05 - v) / 0.05
                z += 0.002 * hem_t
                y -= 0.003 * math.sin(u * math.pi) * hem_t

            # Distinct raised Waistband section with elastic gathers
            if v >= wb_v_start:
                w_t = (v - wb_v_start) / (1.0 - wb_v_start)
                z += 0.004 * math.sin(w_t * math.pi)  # Raised waist band profile
                z += 0.0012 * math.sin(x * 160.0) * w_t  # Elastic gathers
            elif v >= wb_v_start - 0.03:
                # Indented seam groove separating body fabric from waistband
                indent = 1.0 - (wb_v_start - v) / 0.03
                z -= 0.0015 * indent

            # Side seam welt ridge along outer edge
            if u >= 0.94:
                seam_t = (u - 0.94) / 0.06
                z += 0.0015 * math.sin(seam_t * math.pi)

            # Center seam ridge (above crotch apex)
            if y_val >= y_crotch and u <= 0.06:
                c_seam_t = (0.06 - u) / 0.06
                z += 0.0012 * math.sin(c_seam_t * math.pi)

            vert = bm.verts.new((x, y, z))
            row.append(vert)

        verts_grid.append(row)

    # Construct Quad Mesh Topology
    for iv in range(nv):
        for iu in range(nu):
            v0 = verts_grid[iv][iu]
            v1 = verts_grid[iv][iu + 1]
            v2 = verts_grid[iv + 1][iu + 1]
            v3 = verts_grid[iv + 1][iu]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    # Mirror Modifier for symmetrical left & right garment halves
    select_only(obj)
    mirror = obj.modifiers.new(name="Mirror", type="MIRROR")
    mirror.use_axis[0] = True
    mirror.use_clip = True
    mirror.merge_threshold = 0.0005
    bpy.ops.object.modifier_apply(modifier="Mirror")

    # Solidify Fabric Thickness (rounded edges, no paper-thin look)
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.005
    solid.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Subdivision Surface for smooth cloth curves
    subd = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subd.levels = 2
    subd.render_levels = 2

    return obj


# ------------------------------------------------------------------------------
# Geometry 2: Waistband Drawstring Details
# ------------------------------------------------------------------------------
def create_drawstring():
    curve_data = bpy.data.curves.new(name="DrawstringCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.003
    curve_data.bevel_resolution = 4

    # Left strand
    s1 = curve_data.splines.new("BEZIER")
    pts1 = [
        (-0.018, 0.205, 0.012),
        (-0.028, 0.165, 0.013),
        (-0.015, 0.115, 0.014),
        (-0.038, 0.045, 0.010),
        (-0.055, -0.035, 0.006),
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
        (0.018, 0.205, 0.012),
        (0.028, 0.165, 0.013),
        (0.015, 0.115, 0.014),
        (0.035, 0.035, 0.010),
        (0.048, -0.055, 0.006),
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
# Geometry 3: Waistband Grommets / Eyelets
# ------------------------------------------------------------------------------
def create_eyelets():
    bm = bmesh.new()
    for side in [-1, 1]:
        center = Vector((side * 0.018, 0.205, 0.010))
        bmesh.ops.create_circle(
            bm,
            cap_ends=False,
            radius=0.005,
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
# Geometry 4: Front Pocket Piping / Slit Details
# ------------------------------------------------------------------------------
def create_pocket_piping():
    curve_data = bpy.data.curves.new(name="PocketPipingCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0025
    curve_data.bevel_resolution = 3

    for side in [-1, 1]:
        spline = curve_data.splines.new("BEZIER")
        pts = [
            (side * 0.18, 0.175, 0.008),
            (side * 0.22, 0.125, 0.009),
            (side * 0.25, 0.055, 0.007),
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
# Assembly & Uniform Material Application
# ------------------------------------------------------------------------------
shorts_body = create_shorts_body()
drawstring = create_drawstring()
eyelets = create_eyelets()
pockets = create_pocket_piping()

parts = [shorts_body, drawstring, eyelets, pockets]

for part in parts:
    select_only(part)
    if len(part.data.materials) == 0:
        part.data.materials.append(pink_mat)
    else:
        part.data.materials[0] = pink_mat

# Join all components into a single flat-laid garment object
bpy.ops.object.select_all(action="DESELECT")
for part in parts:
    part.select_set(True)

bpy.context.view_layer.objects.active = shorts_body
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Flat_Laid_Blush_Shorts"

# Set smooth shading
for poly in final_obj.data.polygons:
    poly.use_smooth = True