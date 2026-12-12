import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    # Wood Top Material (warm wood tone)
    wood_mat = bpy.data.materials.new(name="Wood_Top_Material")
    wood_mat.use_nodes = True
    bsdf_wood = wood_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_wood:
        bsdf_wood.inputs["Base Color"].default_value = (0.32, 0.16, 0.06, 1.0)
        bsdf_wood.inputs["Roughness"].default_value = 0.35

    # Dark Material for Legs, Apron and Shelf (satin charcoal/black)
    dark_mat = bpy.data.materials.new(name="Dark_Legs_Material")
    dark_mat.use_nodes = True
    bsdf_dark = dark_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1.0)
        bsdf_dark.inputs["Roughness"].default_value = 0.45

    return wood_mat, dark_mat

def boundary_tabletop(u, v, half_w):
    r = 0.02
    w_inner = half_w - r

    def top_edge(t):
        x = t * half_w
        if abs(x) <= w_inner:
            y = half_w
        else:
            dx = abs(x) - w_inner
            dy = math.sqrt(max(0.0, r * r - dx * dx))
            y = w_inner + dy
        return Vector((x, y))

    def right_edge(t):
        y = t * half_w
        if abs(y) <= w_inner:
            x = half_w
        else:
            dy = abs(y) - w_inner
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            x = w_inner + dx
        return Vector((x, y))

    def bottom_edge(t):
        pt = top_edge(t)
        return Vector((pt.x, -pt.y))

    def left_edge(t):
        pt = right_edge(t)
        return Vector((-pt.x, pt.y))

    p_top = top_edge(u)
    p_bot = bottom_edge(u)
    p_right = right_edge(v)
    p_left = left_edge(v)

    l_u = (1.0 - u) / 2.0 * p_left + (1.0 + u) / 2.0 * p_right
    l_v = (1.0 - v) / 2.0 * p_bot + (1.0 + v) / 2.0 * p_top

    c_bl = bottom_edge(-1.0)
    c_br = bottom_edge(1.0)
    c_tl = top_edge(-1.0)
    c_tr = top_edge(1.0)

    b = (1.0 - u) * (1.0 - v) / 4.0 * c_bl + \
        (1.0 + u) * (1.0 - v) / 4.0 * c_br + \
        (1.0 - u) * (1.0 + v) / 4.0 * c_tl + \
        (1.0 + u) * (1.0 + v) / 4.0 * c_tr

    p = l_u + l_v - b
    return p.x, p.y

def boundary_shelf(u, v, half_w):
    cut = 0.035
    w_inner = half_w - cut

    def top_edge(t):
        x = t * half_w
        if abs(x) <= w_inner:
            y = half_w
        else:
            dx = abs(x) - w_inner
            y = half_w - dx
        return Vector((x, y))

    def right_edge(t):
        y = t * half_w
        if abs(y) <= w_inner:
            x = half_w
        else:
            dy = abs(y) - w_inner
            x = half_w - dy
        return Vector((x, y))

    def bottom_edge(t):
        pt = top_edge(t)
        return Vector((pt.x, -pt.y))

    def left_edge(t):
        pt = right_edge(t)
        return Vector((-pt.x, pt.y))

    p_top = top_edge(u)
    p_bot = bottom_edge(u)
    p_right = right_edge(v)
    p_left = left_edge(v)

    l_u = (1.0 - u) / 2.0 * p_left + (1.0 + u) / 2.0 * p_right
    l_v = (1.0 - v) / 2.0 * p_bot + (1.0 + v) / 2.0 * p_top

    c_bl = bottom_edge(-1.0)
    c_br = bottom_edge(1.0)
    c_tl = top_edge(-1.0)
    c_tr = top_edge(1.0)

    b = (1.0 - u) * (1.0 - v) / 4.0 * c_bl + \
        (1.0 + u) * (1.0 - v) / 4.0 * c_br + \
        (1.0 - u) * (1.0 + v) / 4.0 * c_tl + \
        (1.0 + u) * (1.0 + v) / 4.0 * c_tr

    p = l_u + l_v - b
    return p.x, p.y

def create_grid_prism_bmesh(bm, N, width, z_bottom, thickness, boundary_func, mat_index=0):
    half_w = width / 2.0
    grid_bot = []
    grid_top = []

    for j in range(N + 1):
        row_b = []
        row_t = []
        v_val = -1.0 + 2.0 * j / N
        for i in range(N + 1):
            u_val = -1.0 + 2.0 * i / N
            x, y = boundary_func(u_val, v_val, half_w)
            vb = bm.verts.new((x, y, z_bottom))
            vt = bm.verts.new((x, y, z_bottom + thickness))
            row_b.append(vb)
            row_t.append(vt)
        grid_bot.append(row_b)
        grid_top.append(row_t)

    # Bottom faces (facing down)
    for j in range(N):
        for i in range(N):
            f = bm.faces.new([
                grid_bot[j][i],
                grid_bot[j + 1][i],
                grid_bot[j + 1][i + 1],
                grid_bot[j][i + 1]
            ])
            f.material_index = mat_index

    # Top faces (facing up)
    for j in range(N):
        for i in range(N):
            f = bm.faces.new([
                grid_top[j][i],
                grid_top[j][i + 1],
                grid_top[j + 1][i + 1],
                grid_top[j + 1][i]
            ])
            f.material_index = mat_index

    # Perimeter side faces
    for i in range(N):
        f = bm.faces.new([
            grid_bot[0][i],
            grid_bot[0][i + 1],
            grid_top[0][i + 1],
            grid_top[0][i]
        ])
        f.material_index = mat_index

    for j in range(N):
        f = bm.faces.new([
            grid_bot[j][N],
            grid_bot[j + 1][N],
            grid_top[j + 1][N],
            grid_top[j][N]
        ])
        f.material_index = mat_index

    for i in range(N - 1, -1, -1):
        f = bm.faces.new([
            grid_bot[N][i + 1],
            grid_bot[N][i],
            grid_top[N][i],
            grid_top[N][i + 1]
        ])
        f.material_index = mat_index

    for j in range(N - 1, -1, -1):
        f = bm.faces.new([
            grid_bot[j + 1][0],
            grid_bot[j][0],
            grid_top[j][0],
            grid_top[j + 1][0]
        ])
        f.material_index = mat_index

def create_leg(bm, sx, sy, top_span, bot_span, top_z, bot_z, top_size, bot_size, num_segments=4, mat_index=1):
    rings = []
    for s in range(num_segments + 1):
        t = s / num_segments
        z = bot_z + t * (top_z - bot_z)
        cx = (1.0 - t) * (sx * bot_span) + t * (sx * top_span)
        cy = (1.0 - t) * (sy * bot_span) + t * (sy * top_span)
        size = (1.0 - t) * bot_size + t * top_size
        hs = size / 2.0

        v0 = bm.verts.new((cx - hs, cy - hs, z))
        v1 = bm.verts.new((cx + hs, cy - hs, z))
        v2 = bm.verts.new((cx + hs, cy + hs, z))
        v3 = bm.verts.new((cx - hs, cy + hs, z))
        rings.append([v0, v1, v2, v3])

    f_bot = bm.faces.new([rings[0][0], rings[0][3], rings[0][2], rings[0][1]])
    f_bot.material_index = mat_index

    f_top = bm.faces.new([rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]])
    f_top.material_index = mat_index

    for s in range(num_segments):
        r1 = rings[s]
        r2 = rings[s + 1]
        for i in range(4):
            ni = (i + 1) % 4
            f = bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            f.material_index = mat_index

def create_apron(bm, p1, p2, apron_top_z, apron_bot_z, apron_t, mat_index=1):
    side_dir = (p2 - p1).normalized()
    inward_dir = Vector((-side_dir.y, side_dir.x, 0.0))
    if inward_dir.dot(p1) > 0:
        inward_dir = -inward_dir

    p1_out = p1 + side_dir * 0.010
    p2_out = p2 - side_dir * 0.010

    p1_in = p1_out + inward_dir * apron_t
    p2_in = p2_out + inward_dir * apron_t

    v1 = bm.verts.new((p1_out.x, p1_out.y, apron_bot_z))
    v2 = bm.verts.new((p2_out.x, p2_out.y, apron_bot_z))
    v3 = bm.verts.new((p2_in.x, p2_in.y, apron_bot_z))
    v4 = bm.verts.new((p1_in.x, p1_in.y, apron_bot_z))

    v5 = bm.verts.new((p1_out.x, p1_out.y, apron_top_z))
    v6 = bm.verts.new((p2_out.x, p2_out.y, apron_top_z))
    v7 = bm.verts.new((p2_in.x, p2_in.y, apron_top_z))
    v8 = bm.verts.new((p1_in.x, p1_in.y, apron_top_z))

    faces = [
        [v1, v4, v3, v2],
        [v5, v6, v7, v8],
        [v1, v2, v6, v5],
        [v2, v3, v7, v6],
        [v3, v4, v8, v7],
        [v4, v1, v5, v8]
    ]
    for f_verts in faces:
        f = bm.faces.new(f_verts)
        f.material_index = mat_index

def create_rail(bm, p1, p2, rail_top_z, rail_bot_z, rail_w, mat_index=1):
    side_dir = (p2 - p1).normalized()
    perp_dir = Vector((-side_dir.y, side_dir.x, 0.0))
    half_w = rail_w / 2.0

    v1 = bm.verts.new(p1 + perp_dir * half_w + Vector((0, 0, rail_bot_z)))
    v2 = bm.verts.new(p2 + perp_dir * half_w + Vector((0, 0, rail_bot_z)))
    v3 = bm.verts.new(p2 - perp_dir * half_w + Vector((0, 0, rail_bot_z)))
    v4 = bm.verts.new(p1 - perp_dir * half_w + Vector((0, 0, rail_bot_z)))

    v5 = bm.verts.new(p1 + perp_dir * half_w + Vector((0, 0, rail_top_z)))
    v6 = bm.verts.new(p2 + perp_dir * half_w + Vector((0, 0, rail_top_z)))
    v7 = bm.verts.new(p2 - perp_dir * half_w + Vector((0, 0, rail_top_z)))
    v8 = bm.verts.new(p1 - perp_dir * half_w + Vector((0, 0, rail_top_z)))

    faces = [
        [v1, v4, v3, v2],
        [v5, v6, v7, v8],
        [v1, v2, v6, v5],
        [v2, v3, v7, v6],
        [v3, v4, v8, v7],
        [v4, v1, v5, v8]
    ]
    for f_verts in faces:
        f = bm.faces.new(f_verts)
        f.material_index = mat_index

def build_side_table():
    clear_scene()

    wood_mat, dark_mat = create_materials()

    bm = bmesh.new()

    # Tabletop Parameters
    top_w = 0.48
    top_thickness = 0.024
    table_height = 0.54
    under_top_z = table_height - top_thickness

    # 1. Quad Tabletop
    create_grid_prism_bmesh(bm, N=8, width=top_w, z_bottom=under_top_z, thickness=top_thickness, boundary_func=boundary_tabletop, mat_index=0)

    # Leg Parameters
    top_span = 0.38 / 2.0
    bot_span = 0.44 / 2.0
    top_size = 0.028
    bot_size = 0.018
    bot_z = 0.0

    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]

    # 2. Quad Angled Legs
    for sx, sy in signs:
        create_leg(bm, sx, sy, top_span, bot_span, under_top_z, bot_z, top_size, bot_size, num_segments=4, mat_index=1)

    # 3. Quad Apron Frame
    apron_h = 0.035
    apron_t = 0.014
    apron_top_z = under_top_z
    apron_bot_z = under_top_z - apron_h

    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]
        p1 = Vector((sx1 * top_span, sy1 * top_span, 0.0))
        p2 = Vector((sx2 * top_span, sy2 * top_span, 0.0))
        create_apron(bm, p1, p2, apron_top_z, apron_bot_z, apron_t, mat_index=1)

    # 4. Quad Lower Shelf
    shelf_z = 0.14
    shelf_t = 0.016
    shelf_w = 0.395
    create_grid_prism_bmesh(bm, N=8, width=shelf_w, z_bottom=shelf_z, thickness=shelf_t, boundary_func=boundary_shelf, mat_index=1)

    # 5. Quad Support Rails under Lower Shelf
    rail_w = 0.014
    rail_h = 0.014
    rail_top_z = shelf_z
    rail_bot_z = shelf_z - rail_h
    half_shelf = shelf_w / 2.0 - 0.015

    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]
        if sx1 == sx2:
            p1 = Vector((sx1 * half_shelf, -half_shelf, 0.0))
            p2 = Vector((sx1 * half_shelf, half_shelf, 0.0))
        else:
            p1 = Vector((-half_shelf, sy1 * half_shelf, 0.0))
            p2 = Vector((half_shelf, sy1 * half_shelf, 0.0))
        create_rail(bm, p1, p2, rail_top_z, rail_bot_z, rail_w, mat_index=1)

    bm.normal_update()

    mesh = bpy.data.meshes.new("SideTableMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SideTable", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(wood_mat)
    obj.data.materials.append(dark_mat)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

build_side_table()