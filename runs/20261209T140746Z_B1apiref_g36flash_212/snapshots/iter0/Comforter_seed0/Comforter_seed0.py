import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_comforter_surface(u_frac, v_frac):
    width = 1.65
    length = 2.10
    
    # Base 2D coordinates
    x = -width / 2.0 + u_frac * width
    y_raw = -length / 2.0 + v_frac * length

    fold_v = 0.70
    R = 0.075

    # 1. Fold curvature logic along length (v axis)
    if v_frac <= fold_v:
        y = y_raw
        z = 0.0
    elif v_frac <= fold_v + 0.10:
        t_bend = (v_frac - fold_v) / 0.10
        angle = t_bend * math.pi
        y_fold = -length / 2.0 + fold_v * length
        y = y_fold + R * math.sin(angle)
        z = R * (1.0 - math.cos(angle))
    else:
        t_flap = (v_frac - (fold_v + 0.10)) / (1.0 - (fold_v + 0.10))
        y_fold = -length / 2.0 + fold_v * length
        y = y_fold - t_flap * 0.38
        z = 2.0 * R - t_flap * 0.015

    # 2. Quilt padding puffiness & recessed seam lines
    num_cells_x = 8
    num_cells_y = 11
    
    px = u_frac * num_cells_x
    py = v_frac * num_cells_y

    cell_x = px - math.floor(px)
    cell_y = py - math.floor(py)

    puff = math.sin(cell_x * math.pi) * math.sin(cell_y * math.pi)
    puff = math.pow(max(0.0, puff), 0.55)

    edge_dist_x = min(cell_x, 1.0 - cell_x)
    edge_dist_y = min(cell_y, 1.0 - cell_y)
    edge_dist = min(edge_dist_x, edge_dist_y)

    if edge_dist < 0.10:
        s_factor = edge_dist / 0.10
        h_puff = (s_factor * 0.022) - 0.005
    else:
        h_puff = puff * 0.022

    # Patchwork block height variation
    patch_ix = int(math.floor(px))
    patch_iy = int(math.floor(py))
    patch_seed = (patch_ix * 17 + patch_iy * 31) % 100
    h_puff *= (1.0 + 0.12 * math.sin(patch_seed))

    # Corner tufting dimple at seam intersections
    corner_dist = math.sqrt(edge_dist_x**2 + edge_dist_y**2)
    if corner_dist < 0.08:
        dimple = (1.0 - corner_dist / 0.08)
        h_puff -= dimple * 0.0065

    # Folded border hem strip along flap end
    if v_frac > 0.88:
        b_t = (v_frac - 0.88) / 0.12
        h_puff += 0.0035 + 0.002 * math.sin(b_t * math.pi)

    # Organic edge drooping
    droop = 0.0
    droop_m = 0.08
    if u_frac < droop_m:
        droop += math.pow((droop_m - u_frac) / droop_m, 2) * 0.035
    elif u_frac > (1.0 - droop_m):
        droop += math.pow((u_frac - (1.0 - droop_m)) / droop_m, 2) * 0.035

    if v_frac < droop_m:
        droop += math.pow((droop_m - v_frac) / droop_m, 2) * 0.035

    # Micro cloth ripples
    wave = math.sin(x * 4.2 + y * 2.8) * 0.007 + math.cos(x * 8.5) * math.sin(y * 6.0) * 0.003

    z_final = z + h_puff - droop + wave

    return Vector((x, y, z_final))

def build_comforter():
    clear_scene()

    res_x = 80
    res_y = 110
    num_cells_x = 8
    num_cells_y = 11

    # Main comforter mesh
    mesh = bpy.data.meshes.new("Comforter_Mesh")
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    vert_grid = []

    # 1. Generate surface grid vertices
    for j in range(res_y):
        row = []
        v_frac = j / (res_y - 1)
        for i in range(res_x):
            u_frac = i / (res_x - 1)
            pos = get_comforter_surface(u_frac, v_frac)
            v = bm.verts.new(pos)
            row.append(v)
        vert_grid.append(row)

    # 2. Build quad faces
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

    # 3. Add padded volume thickness via Solidify
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.032
    sol_mod.offset = -1.0
    sol_mod.use_even_offset = True
    sol_mod.use_rim = True
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # 4. Smooth cloth aesthetics via Subsurf
    sub_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    bpy.ops.object.shade_smooth()

    # 5. Physical cross-stitch tufting at quilt intersections
    stitch_mesh = bpy.data.meshes.new("Stitches_Mesh")
    stitch_obj = bpy.data.objects.new("Quilt_Stitches", stitch_mesh)
    bpy.context.collection.objects.link(stitch_obj)
    bm_s = bmesh.new()

    s_size = 0.007
    s_thick = 0.0018

    for cx in range(1, num_cells_x):
        u_f = cx / num_cells_x
        for cy in range(1, num_cells_y):
            v_f = cy / num_cells_y
            c_pos = get_comforter_surface(u_f, v_f) + Vector((0.0, 0.0, 0.0012))

            # Horizontal bar
            v1 = bm_s.verts.new(c_pos + Vector((-s_size, -s_thick, 0.0)))
            v2 = bm_s.verts.new(c_pos + Vector((s_size, -s_thick, 0.0)))
            v3 = bm_s.verts.new(c_pos + Vector((s_size, s_thick, 0.0)))
            v4 = bm_s.verts.new(c_pos + Vector((-s_size, s_thick, 0.0)))
            bm_s.faces.new((v1, v2, v3, v4))

            # Vertical bar
            v5 = bm_s.verts.new(c_pos + Vector((-s_thick, -s_size, 0.0003)))
            v6 = bm_s.verts.new(c_pos + Vector((s_thick, -s_size, 0.0003)))
            v7 = bm_s.verts.new(c_pos + Vector((s_thick, s_size, 0.0003)))
            v8 = bm_s.verts.new(c_pos + Vector((-s_thick, s_size, 0.0003)))
            bm_s.faces.new((v5, v6, v7, v8))

    bm_s.to_mesh(stitch_mesh)
    bm_s.free()

    bpy.context.view_layer.objects.active = stitch_obj
    stitch_obj.select_set(True)
    st_sol = stitch_obj.modifiers.new(name="StitchSolidify", type='SOLIDIFY')
    st_sol.thickness = 0.002
    bpy.ops.object.modifier_apply(modifier="StitchSolidify")
    bpy.ops.object.shade_smooth()

    # 6. Join stitches into main comforter object
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    stitch_obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()

    # Center origin and place object nicely at scene origin
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = (0.0, 0.0, 0.0)

build_comforter()