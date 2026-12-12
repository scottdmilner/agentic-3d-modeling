import math
import bmesh
import bpy

# ------------------------------------------------------------------------------
# Clear Scene
# ------------------------------------------------------------------------------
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


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


# ------------------------------------------------------------------------------
# Material Setup: Uniform Pale Blush Pink
# ------------------------------------------------------------------------------
pink_mat = bpy.data.materials.new(name="BlushPinkFabric")
pink_mat.use_nodes = True
nodes = pink_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

blush_color = (0.95, 0.78, 0.82, 1.0)

if bsdf:
    bsdf.inputs["Base Color"].default_value = blush_color
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.75
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.15
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.15
    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = blush_color


# ------------------------------------------------------------------------------
# Geometry 1: Main Shorts Body (Flat Laid Garment with Inverted-V Cutout)
# ------------------------------------------------------------------------------
def create_shorts_body():
    mesh = bpy.data.meshes.new("ShortsBodyMesh")
    obj = bpy.data.objects.new("ShortsBody", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 20
    nv = 32

    y_bottom = -0.38
    y_crotch = -0.05
    y_waist = 0.38

    v_crotch_ratio = (y_crotch - y_bottom) / (y_waist - y_bottom)

    x_outer_hem = 0.36
    x_outer_hip = 0.40
    x_outer_waist = 0.33
    x_inner_hem = 0.10

    left_verts = []
    right_verts = []

    for iv in range(nv + 1):
        v = iv / nv
        y_base = y_bottom + v * (y_waist - y_bottom)

        if v < v_crotch_ratio:
            t = v / v_crotch_ratio
            x_inner = x_inner_hem * ((1.0 - t) ** 1.3)
        else:
            x_inner = 0.0

        if v < 0.6:
            t = v / 0.6
            x_outer = x_outer_hem + (x_outer_hip - x_outer_hem) * math.sin(
                t * math.pi * 0.5
            )
        else:
            t = (v - 0.6) / 0.4
            x_outer = x_outer_hip + (x_outer_waist - x_outer_hip) * math.sin(
                t * math.pi * 0.5
            )

        y_eff = y_base
        if v < 0.12:
            hem_f = 1.0 - (v / 0.12)
            y_eff -= 0.015 * hem_f

        left_row = []
        right_row = []

        center_vert = None
        if x_inner == 0.0:
            z_c = 0.012 * math.sin(v * math.pi) + 0.003 * math.cos(y_eff * 15.0)
            center_vert = bm.verts.new((0.0, y_eff, z_c))

        for iu in range(nu + 1):
            u = iu / nu
            x_val = x_inner + u * (x_outer - x_inner)

            z_val = 0.014 * math.sin(u * math.pi) * math.sin(v * math.pi)
            z_val += 0.004 * math.sin(x_val * 12.0 + y_eff * 10.0)
            z_val += 0.002 * math.cos(x_val * 20.0 - y_eff * 16.0)

            if v > 0.82:
                wt = (v - 0.82) / 0.18
                z_val += 0.003 * math.sin(x_val * 90.0) * wt

            if iu == 0 and center_vert is not None:
                v_left = center_vert
            else:
                v_left = bm.verts.new((-x_val, y_eff, z_val))
            left_row.append(v_left)

            if iu == 0 and center_vert is not None:
                v_right = center_vert
            else:
                v_right = bm.verts.new((x_val, y_eff, z_val))
            right_row.append(v_right)

        left_verts.append(left_row)
        right_verts.append(right_row)

    for iv in range(nv):
        for iu in range(nu):
            v0_l = left_verts[iv][iu]
            v1_l = left_verts[iv][iu + 1]
            v2_l = left_verts[iv + 1][iu + 1]
            v3_l = left_verts[iv + 1][iu]

            if len({v0_l, v1_l, v2_l, v3_l}) == 4:
                bm.faces.new((v0_l, v3_l, v2_l, v1_l))
            elif len({v0_l, v1_l, v2_l, v3_l}) == 3:
                pts = []
                for p in (v0_l, v3_l, v2_l, v1_l):
                    if p not in pts:
                        pts.append(p)
                bm.faces.new(pts)

            v0_r = right_verts[iv][iu]
            v1_r = right_verts[iv][iu + 1]
            v2_r = right_verts[iv + 1][iu + 1]
            v3_r = right_verts[iv + 1][iu]

            if len({v0_r, v1_r, v2_r, v3_r}) == 4:
                bm.faces.new((v0_r, v1_r, v2_r, v3_r))
            elif len({v0_r, v1_r, v2_r, v3_r}) == 3:
                pts = []
                for p in (v0_r, v1_r, v2_r, v3_r):
                    if p not in pts:
                        pts.append(p)
                bm.faces.new(pts)

    bm.to_mesh(mesh)
    bm.free()

    select_only(obj)
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.007
    solid.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    subd = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subd.levels = 2
    subd.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return obj


# ------------------------------------------------------------------------------
# Geometry 2: Elastic Waistband Band
# ------------------------------------------------------------------------------
def create_waistband():
    mesh = bpy.data.meshes.new("WaistbandMesh")
    obj = bpy.data.objects.new("Waistband", mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    nx = 36
    ny = 6
    y0, y1 = 0.31, 0.385

    grid = []
    for iy in range(ny + 1):
        ty = iy / ny
        y = y0 + ty * (y1 - y0)
        row = []
        for ix in range(nx + 1):
            tx = ix / nx
            x = -0.33 + tx * 0.66
            x_scale = 1.0 - 0.04 * math.cos(math.pi * (tx - 0.5))
            x_pos = x * x_scale

            z = 0.010 + 0.003 * math.sin(tx * math.pi) + 0.002 * math.sin(x * 80.0)
            row.append(bm.verts.new((x_pos, y, z)))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            v0 = grid[iy][ix]
            v1 = grid[iy][ix + 1]
            v2 = grid[iy + 1][ix + 1]
            v3 = grid[iy + 1][ix]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    select_only(obj)
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.009
    solid.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    subd = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subd.levels = 1
    subd.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return obj


# ------------------------------------------------------------------------------
# Geometry 3: Leg Hem Fold Borders
# ------------------------------------------------------------------------------
def create_leg_hems():
    mesh = bpy.data.meshes.new("LegHemsMesh")
    obj = bpy.data.objects.new("LegHems", mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    n_pts = 16
    for side in [-1, 1]:
        row1 = []
        row2 = []
        for i in range(n_pts):
            t = i / (n_pts - 1)
            x_in = 0.10
            x_out = 0.36
            x_val = side * (x_in + t * (x_out - x_in))
            y_val = -0.38 - 0.015 * (1.0 - t)

            z_val = 0.005 + 0.003 * math.sin(t * math.pi)

            v1 = bm.verts.new((x_val, y_val, z_val))
            v2 = bm.verts.new((x_val, y_val + 0.025, z_val))
            row1.append(v1)
            row2.append(v2)

        for i in range(n_pts - 1):
            if side == 1:
                bm.faces.new((row1[i], row1[i + 1], row2[i + 1], row2[i]))
            else:
                bm.faces.new((row1[i], row2[i], row2[i + 1], row1[i + 1]))

    bm.to_mesh(mesh)
    bm.free()

    select_only(obj)
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.005
    solid.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    subd = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subd.levels = 1
    subd.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return obj


# ------------------------------------------------------------------------------
# Geometry 4: Fabric Drawstrings & Bow Knot Detail
# ------------------------------------------------------------------------------
def create_drawstring():
    curve_data = bpy.data.curves.new(name="DrawstringCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0035
    curve_data.bevel_resolution = 4

    # Left strand
    s1 = curve_data.splines.new("BEZIER")
    pts1 = [
        (-0.02, 0.35, 0.015),
        (-0.04, 0.28, 0.018),
        (-0.02, 0.18, 0.020),
        (-0.05, 0.08, 0.015),
        (-0.08, -0.02, 0.010),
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
        (0.02, 0.35, 0.015),
        (0.04, 0.28, 0.018),
        (0.02, 0.18, 0.020),
        (0.05, 0.06, 0.015),
        (0.07, -0.04, 0.010),
    ]
    s2.bezier_points.add(len(pts2) - 1)
    for i, p in enumerate(pts2):
        bp = s2.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    # Left bow loop
    s3 = curve_data.splines.new("BEZIER")
    pts3 = [
        (-0.02, 0.35, 0.016),
        (-0.10, 0.38, 0.022),
        (-0.12, 0.30, 0.022),
        (-0.02, 0.34, 0.016),
    ]
    s3.bezier_points.add(len(pts3) - 1)
    for i, p in enumerate(pts3):
        bp = s3.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    # Right bow loop
    s4 = curve_data.splines.new("BEZIER")
    pts4 = [
        (0.02, 0.35, 0.016),
        (0.10, 0.38, 0.022),
        (0.12, 0.30, 0.022),
        (0.02, 0.34, 0.016),
    ]
    s4.bezier_points.add(len(pts4) - 1)
    for i, p in enumerate(pts4):
        bp = s4.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    ds_obj = bpy.data.objects.new("Drawstring", curve_data)
    bpy.context.collection.objects.link(ds_obj)

    select_only(ds_obj)
    bpy.ops.object.convert(target="MESH")
    return ds_obj


# ------------------------------------------------------------------------------
# Geometry 5: Side Pocket Slant Piping
# ------------------------------------------------------------------------------
def create_pocket_piping():
    curve_data = bpy.data.curves.new(name="PocketPiping", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0025
    curve_data.bevel_resolution = 3

    for side in [-1, 1]:
        s = curve_data.splines.new("BEZIER")
        pts = [
            (side * 0.22, 0.32, 0.012),
            (side * 0.28, 0.24, 0.013),
            (side * 0.34, 0.12, 0.011),
        ]
        s.bezier_points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            bp = s.bezier_points[i]
            bp.co = p
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"

    obj = bpy.data.objects.new("PocketPipingObj", curve_data)
    bpy.context.collection.objects.link(obj)
    select_only(obj)
    bpy.ops.object.convert(target="MESH")
    return obj


# ------------------------------------------------------------------------------
# Assembly & Material Assignment
# ------------------------------------------------------------------------------
shorts_body = create_shorts_body()
waistband = create_waistband()
leg_hems = create_leg_hems()
drawstring = create_drawstring()
pocket_piping = create_pocket_piping()

all_parts = [shorts_body, waistband, leg_hems, drawstring, pocket_piping]

for part in all_parts:
    select_only(part)
    if len(part.data.materials) == 0:
        part.data.materials.append(pink_mat)
    else:
        part.data.materials[0] = pink_mat

bpy.ops.object.select_all(action="DESELECT")
for part in all_parts:
    part.select_set(True)

bpy.context.view_layer.objects.active = shorts_body
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Flat_Laid_Blush_Shorts"

for poly in final_obj.data.polygons:
    poly.use_smooth = True
