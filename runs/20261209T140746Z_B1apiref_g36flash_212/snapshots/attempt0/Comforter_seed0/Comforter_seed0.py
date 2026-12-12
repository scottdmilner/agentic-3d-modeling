import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def calculate_surface_pos(u_frac, v_frac, width, length, fold_start_frac, num_cells_x, num_cells_y):
    x_raw = -width / 2.0 + u_frac * width
    y_raw = -length / 2.0 + v_frac * length

    # 1. Fold curvature
    if v_frac <= fold_start_frac:
        x = x_raw
        y = y_raw
        z = 0.0
        in_fold_flap = False
    else:
        t = (v_frac - fold_start_frac) / (1.0 - fold_start_frac)
        R = 0.065  # Fold bend radius
        if t <= 0.45:
            angle = (t / 0.45) * math.pi
            y = (-length / 2.0 + fold_start_frac * length) + R * math.sin(angle)
            z = R * (1.0 - math.cos(angle))
        else:
            t_flat = (t - 0.45) / 0.55
            y = (-length / 2.0 + fold_start_frac * length) - t_flat * 0.32
            z = 2.0 * R - t_flat * 0.025
        in_fold_flap = True

    # 2. Quilt puffiness & recessed seam lines
    px = u_frac * num_cells_x
    py = v_frac * num_cells_y

    cell_x = px - math.floor(px)
    cell_y = py - math.floor(py)

    cx_dist = min(cell_x, 1.0 - cell_x) * 2.0
    cy_dist = min(cell_y, 1.0 - cell_y) * 2.0
    edge_dist = min(cx_dist, cy_dist)

    # Pillow bulge profile
    puff = math.sin(cell_x * math.pi) * math.sin(cell_y * math.pi)
    puff = math.pow(max(0.0, puff), 0.55)

    if edge_dist < 0.12:
        s_factor = edge_dist / 0.12
        height = (s_factor * 0.022) - 0.004
    else:
        height = puff * 0.024

    # Patchwork block height variations
    patch_ix = int(math.floor(px))
    patch_iy = int(math.floor(py))
    patch_seed = (patch_ix * 17 + patch_iy * 31) % 100
    patch_var = 1.0 + 0.14 * math.sin(patch_seed)
    height *= patch_var

    # Folded border strip styling along flap end
    is_border_strip = in_fold_flap and (v_frac > 0.86)
    if is_border_strip:
        border_t = (v_frac - 0.86) / 0.14
        height += 0.004 + 0.003 * math.sin(border_t * math.pi)

    # Tufting dimple at quilt intersections
    dist_to_corner_x = min(cell_x, 1.0 - cell_x)
    dist_to_corner_y = min(cell_y, 1.0 - cell_y)
    corner_dist = math.sqrt(dist_to_corner_x**2 + dist_to_corner_y**2)
    if corner_dist < 0.06:
        dimple = (1.0 - corner_dist / 0.06)
        height -= dimple * 0.007

    # Natural cloth ripples
    wave1 = math.sin(x_raw * 3.2 + y_raw * 2.1) * 0.011
    wave2 = math.sin(x_raw * 7.5) * math.cos(y_raw * 5.8) * 0.0035
    wave3 = math.cos(x_raw * 15.0 + y_raw * 11.5) * 0.0015

    total_z = z + height + wave1 + wave2 + wave3

    # Organic edge drooping
    droop_margin = 0.10
    if u_frac < droop_margin:
        f = (droop_margin - u_frac) / droop_margin
        total_z -= f * f * 0.035
    elif u_frac > (1.0 - droop_margin):
        f = (u_frac - (1.0 - droop_margin)) / droop_margin
        total_z -= f * f * 0.035

    if v_frac < droop_margin and not in_fold_flap:
        f = (droop_margin - v_frac) / droop_margin
        total_z -= f * f * 0.035

    return Vector((x, y, total_z)), in_fold_flap, is_border_strip

def build_comforter():
    clear_scene()

    width = 1.65
    length = 2.10
    res_x = 72
    res_y = 96

    num_cells_x = 8
    num_cells_y = 11
    fold_start_frac = 0.68

    mesh = bpy.data.meshes.new("Comforter_Mesh")
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    vert_grid = []

    # Build primary grid
    for j in range(res_y):
        row = []
        v_frac = j / (res_y - 1)
        for i in range(res_x):
            u_frac = i / (res_x - 1)
            pos, _, _ = calculate_surface_pos(
                u_frac, v_frac, width, length, fold_start_frac, num_cells_x, num_cells_y
            )
            v = bm.verts.new(pos)
            row.append(v)
        vert_grid.append(row)

    # Faces
    for j in range(res_y - 1):
        for i in range(res_x - 1):
            v1 = vert_grid[j][i]
            v2 = vert_grid[j][i+1]
            v3 = vert_grid[j+1][i+1]
            v4 = vert_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Padded volume via Solidify
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.038
    sol_mod.offset = -1.0
    sol_mod.use_even_offset = True
    sol_mod.use_rim = True
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Soft cloth smoothing via Subsurf
    sub_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    bpy.ops.object.shade_smooth()

    # Add physical tufting stitches at quilt corners
    stitch_mesh = bpy.data.meshes.new("Stitches_Mesh")
    stitch_obj = bpy.data.objects.new("Quilt_Stitches", stitch_mesh)
    bpy.context.collection.objects.link(stitch_obj)
    bm_stitch = bmesh.new()

    stitch_size = 0.009
    stitch_thick = 0.002

    for cx in range(1, num_cells_x):
        u_frac = cx / num_cells_x
        for cy in range(1, num_cells_y):
            v_frac = cy / num_cells_y
            pos, in_flap, _ = calculate_surface_pos(
                u_frac, v_frac, width, length, fold_start_frac, num_cells_x, num_cells_y
            )
            
            # Offset slightly above surface normal
            normal_offset = Vector((0.0, 0.0, 0.0025))
            if in_flap:
                normal_offset = Vector((0.0, 0.0, 0.0025))

            c_pos = pos + normal_offset

            # Cross stitch bar 1
            v1 = bm_stitch.verts.new(c_pos + Vector((-stitch_size, -stitch_thick, 0.0)))
            v2 = bm_stitch.verts.new(c_pos + Vector((stitch_size, -stitch_thick, 0.0)))
            v3 = bm_stitch.verts.new(c_pos + Vector((stitch_size, stitch_thick, 0.0)))
            v4 = bm_stitch.verts.new(c_pos + Vector((-stitch_size, stitch_thick, 0.0)))
            bm_stitch.faces.new((v1, v2, v3, v4))

            # Cross stitch bar 2
            v5 = bm_stitch.verts.new(c_pos + Vector((-stitch_thick, -stitch_size, 0.0005)))
            v6 = bm_stitch.verts.new(c_pos + Vector((stitch_thick, -stitch_size, 0.0005)))
            v7 = bm_stitch.verts.new(c_pos + Vector((stitch_thick, stitch_size, 0.0005)))
            v8 = bm_stitch.verts.new(c_pos + Vector((-stitch_thick, stitch_size, 0.0005)))
            bm_stitch.faces.new((v5, v6, v7, v8))

    bm_stitch.to_mesh(stitch_mesh)
    bm_stitch.free()

    bpy.context.view_layer.objects.active = stitch_obj
    stitch_obj.select_set(True)
    
    # Add minor thickness to stitches
    st_sol = stitch_obj.modifiers.new(name="StitchSolidify", type='SOLIDIFY')
    st_sol.thickness = 0.0015
    bpy.ops.object.modifier_apply(modifier="StitchSolidify")
    bpy.ops.object.shade_smooth()

    # Border Seam Binding Strip along folded end
    border_seam_mesh = bpy.data.meshes.new("Border_Seam_Mesh")
    border_seam_obj = bpy.data.objects.new("Border_Seam_Ribbon", border_seam_mesh)
    bpy.context.collection.objects.link(border_seam_obj)
    bm_seam = bmesh.new()

    seam_v_frac = 0.86
    seam_res = 60
    seam_verts_1 = []
    seam_verts_2 = []

    for i in range(seam_res):
        u_frac = i / (seam_res - 1)
        pos, _, _ = calculate_surface_pos(
            u_frac, seam_v_frac, width, length, fold_start_frac, num_cells_x, num_cells_y
        )
        p1 = pos + Vector((0.0, 0.003, 0.003))
        p2 = pos + Vector((0.0, -0.003, 0.003))
        
        v1 = bm_seam.verts.new(p1)
        v2 = bm_seam.verts.new(p2)
        seam_verts_1.append(v1)
        seam_verts_2.append(v2)

    for i in range(seam_res - 1):
        bm_seam.faces.new((seam_verts_1[i], seam_verts_1[i+1], seam_verts_2[i+1], seam_verts_2[i]))

    bm_seam.to_mesh(border_seam_mesh)
    bm_seam.free()

    bpy.context.view_layer.objects.active = border_seam_obj
    border_seam_obj.select_set(True)
    bs_sol = border_seam_obj.modifiers.new(name="RibbonSolidify", type='SOLIDIFY')
    bs_sol.thickness = 0.0025
    bpy.ops.object.modifier_apply(modifier="RibbonSolidify")
    bpy.ops.object.shade_smooth()

    # Combine all parts into single main comforter object
    obj.select_set(True)
    stitch_obj.select_set(True)
    border_seam_obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()

    # Ensure origin is centered at geometry base
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = (0.0, 0.0, 0.0)

build_comforter()
