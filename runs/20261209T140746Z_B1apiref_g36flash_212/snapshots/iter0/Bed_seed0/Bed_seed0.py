import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix


def setup_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images, bpy.data.curves]:
        for item in collection:
            collection.remove(item)

    bpy.context.scene.cursor.location = (0, 0, 0)


def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat


def add_box(bm, center, size):
    cx, cy, cz = center
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5

    v1 = bm.verts.new((cx - sx, cy - sy, cz - sz))
    v2 = bm.verts.new((cx + sx, cy - sy, cz - sz))
    v3 = bm.verts.new((cx + sx, cy + sy, cz - sz))
    v4 = bm.verts.new((cx - sx, cy + sy, cz - sz))

    v5 = bm.verts.new((cx - sx, cy - sy, cz + sz))
    v6 = bm.verts.new((cx + sx, cy - sy, cz + sz))
    v7 = bm.verts.new((cx + sx, cy + sy, cz + sz))
    v8 = bm.verts.new((cx - sx, cy + sy, cz + sz))

    bm.faces.new((v1, v4, v3, v2))
    bm.faces.new((v5, v6, v7, v8))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v4, v8, v7))
    bm.faces.new((v4, v1, v5, v8))


def create_bed_frame(mat_wood):
    me = bpy.data.meshes.new("BedFrame_mesh")
    obj = bpy.data.objects.new("Bed_Frame", me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    def add_tapered_leg(x, y, z_bottom, z_top, w_bot, w_top):
        wb, wt = w_bot * 0.5, w_top * 0.5

        v1 = bm.verts.new((x - wb, y - wb, z_bottom))
        v2 = bm.verts.new((x + wb, y - wb, z_bottom))
        v3 = bm.verts.new((x + wb, y + wb, z_bottom))
        v4 = bm.verts.new((x - wb, y + wb, z_bottom))

        v5 = bm.verts.new((x - wt, y - wt, z_top))
        v6 = bm.verts.new((x + wt, y - wt, z_top))
        v7 = bm.verts.new((x + wt, y + wt, z_top))
        v8 = bm.verts.new((x - wt, y + wt, z_top))

        bm.faces.new((v1, v4, v3, v2))
        bm.faces.new((v5, v6, v7, v8))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v4, v8, v7))
        bm.faces.new((v4, v1, v5, v8))

    def add_finial(x, y, z_base, width, height):
        w = width * 0.5
        v1 = bm.verts.new((x - w, y - w, z_base))
        v2 = bm.verts.new((x + w, y - w, z_base))
        v3 = bm.verts.new((x + w, y + w, z_base))
        v4 = bm.verts.new((x - w, y + w, z_base))
        v_top = bm.verts.new((x, y, z_base + height))

        bm.faces.new((v1, v4, v3, v2))
        bm.faces.new((v1, v2, v_top))
        bm.faces.new((v2, v3, v_top))
        bm.faces.new((v3, v4, v_top))
        bm.faces.new((v4, v1, v_top))

    x_posts = [-0.83, 0.83]
    y_foot = -1.03
    y_head = 1.03

    # Posts & Tapered Legs
    for xp in x_posts:
        # Foot posts (front)
        add_tapered_leg(xp, y_foot, 0.04, 0.22, 0.045, 0.075)
        add_box(bm, (xp, y_foot, 0.46), (0.075, 0.075, 0.48))
        add_finial(xp, y_foot, 0.70, 0.08, 0.05)

        # Head posts (back)
        add_tapered_leg(xp, y_head, 0.04, 0.22, 0.045, 0.075)
        add_box(bm, (xp, y_head, 0.77), (0.075, 0.075, 1.10))
        add_finial(xp, y_head, 1.32, 0.08, 0.06)

    # Side & End Rails
    add_box(bm, (-0.83, 0.0, 0.28), (0.04, 1.98, 0.16))
    add_box(bm, (0.83, 0.0, 0.28), (0.04, 1.98, 0.16))
    add_box(bm, (0.0, y_foot, 0.28), (1.58, 0.04, 0.16))
    add_box(bm, (0.0, y_head, 0.28), (1.58, 0.04, 0.16))

    # Support Slats
    for i in range(5):
        ys = -0.8 + i * 0.4
        add_box(bm, (0.0, ys, 0.30), (1.58, 0.08, 0.02))

    # Decorative Headboard
    arch_segments = 16
    arch_verts_bot = []
    arch_verts_top = []
    for i in range(arch_segments + 1):
        t = i / arch_segments
        x = -0.79 + t * 1.58
        arch_h = 0.06 * math.sin(t * math.pi)
        z_b = 1.22 + arch_h
        z_t = 1.28 + arch_h

        arch_verts_bot.append((bm.verts.new((x, y_head - 0.02, z_b)), bm.verts.new((x, y_head + 0.02, z_b))))
        arch_verts_top.append((bm.verts.new((x, y_head - 0.02, z_t)), bm.verts.new((x, y_head + 0.02, z_t))))

    for i in range(arch_segments):
        b1_f, b1_b = arch_verts_bot[i]
        b2_f, b2_b = arch_verts_bot[i + 1]
        t1_f, t1_b = arch_verts_top[i]
        t2_f, t2_b = arch_verts_top[i + 1]

        bm.faces.new((b1_f, b2_f, t2_f, t1_f))
        bm.faces.new((b1_b, t1_b, t2_b, b2_b))
        bm.faces.new((t1_f, t2_f, t2_b, t1_b))
        bm.faces.new((b1_f, b1_b, b2_b, b2_f))

    add_box(bm, (0.0, y_head, 0.42), (1.58, 0.04, 0.06))
    add_box(bm, (0.0, y_head, 0.83), (1.54, 0.02, 0.78))

    n_slats = 7
    for i in range(n_slats):
        xs = -0.63 + i * (1.26 / (n_slats - 1))
        arch_h_slat = 0.06 * math.sin(((xs + 0.79) / 1.58) * math.pi)
        h_top_slat = 1.22 + arch_h_slat - 0.02
        h_slat = h_top_slat - 0.45
        z_c = 0.45 + h_slat * 0.5
        add_box(bm, (xs, y_head, z_c), (0.07, 0.038, h_slat))

    # Decorative Footboard
    add_box(bm, (0.0, y_foot, 0.67), (1.58, 0.05, 0.06))
    add_box(bm, (0.0, y_foot, 0.38), (1.58, 0.04, 0.05))
    add_box(bm, (0.0, y_foot, 0.525), (1.54, 0.02, 0.24))

    n_fslats = 5
    for i in range(n_fslats):
        xs = -0.52 + i * (1.04 / (n_fslats - 1))
        add_box(bm, (xs, y_foot, 0.525), (0.07, 0.038, 0.24))

    bm.to_mesh(me)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.004
    bevel.segments = 2

    if mat_wood:
        obj.data.materials.append(mat_wood)

    return obj


def create_brass_feet(mat_brass):
    me = bpy.data.meshes.new("BrassFeet_mesh")
    obj = bpy.data.objects.new("Brass_Feet", me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    x_posts = [-0.83, 0.83]
    y_posts = [-1.03, 1.03]

    for xp in x_posts:
        for yp in y_posts:
            wb, wt = 0.042 * 0.5, 0.048 * 0.5

            v1 = bm.verts.new((xp - wb, yp - wb, 0.00))
            v2 = bm.verts.new((xp + wb, yp - wb, 0.00))
            v3 = bm.verts.new((xp + wb, yp + wb, 0.00))
            v4 = bm.verts.new((xp - wb, yp + wb, 0.00))

            v5 = bm.verts.new((xp - wt, yp - wt, 0.04))
            v6 = bm.verts.new((xp + wt, yp - wt, 0.04))
            v7 = bm.verts.new((xp + wt, yp + wt, 0.04))
            v8 = bm.verts.new((xp - wt, yp + wt, 0.04))

            bm.faces.new((v1, v4, v3, v2))
            bm.faces.new((v5, v6, v7, v8))
            bm.faces.new((v1, v2, v6, v5))
            bm.faces.new((v2, v3, v7, v6))
            bm.faces.new((v3, v4, v8, v7))
            bm.faces.new((v4, v1, v5, v8))

    bm.to_mesh(me)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.002
    bevel.segments = 2

    if mat_brass:
        obj.data.materials.append(mat_brass)

    return obj


def create_mattress(mat_green):
    me = bpy.data.meshes.new("Mattress_mesh")
    obj = bpy.data.objects.new("Green_Mattress", me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    add_box(bm, (0.0, 0.0, 0.45), (1.58, 1.98, 0.24))
    bm.to_mesh(me)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.035
    bevel.segments = 4

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    for poly in me.polygons:
        poly.use_smooth = True

    if mat_green:
        obj.data.materials.append(mat_green)

    create_mattress_piping(1.58, 1.98, 0.565, mat_green)
    create_mattress_piping(1.58, 1.98, 0.335, mat_green)

    return obj


def create_mattress_piping(wx, wy, z_pos, material):
    me = bpy.data.meshes.new("Piping_mesh")
    obj = bpy.data.objects.new("Mattress_Piping", me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    n_path = 64
    n_cross = 8
    pipe_r = 0.008

    r_x, r_y = wx * 0.5 - 0.015, wy * 0.5 - 0.015

    path_pts = []
    for i in range(n_path):
        t = 2.0 * math.pi * i / n_path
        ct, st = math.cos(t), math.sin(t)
        px = r_x * math.copysign(abs(ct)**0.35, ct)
        py = r_y * math.copysign(abs(st)**0.35, st)
        path_pts.append(Vector((px, py, z_pos)))

    grid_verts = []
    for i in range(n_path):
        p_curr = path_pts[i]
        p_next = path_pts[(i + 1) % n_path]
        p_prev = path_pts[(i - 1) % n_path]

        tangent = (p_next - p_prev).normalized()
        normal = Vector((-tangent.y, tangent.x, 0)).normalized()
        binormal = tangent.cross(normal).normalized()

        ring = []
        for j in range(n_cross):
            phi = 2.0 * math.pi * j / n_cross
            offset = normal * (pipe_r * math.cos(phi)) + binormal * (pipe_r * math.sin(phi))
            v = bm.verts.new(p_curr + offset)
            ring.append(v)
        grid_verts.append(ring)

    for i in range(n_path):
        i_next = (i + 1) % n_path
        for j in range(n_cross):
            j_next = (j + 1) % n_cross
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j_next]
            v3 = grid_verts[i_next][j_next]
            v4 = grid_verts[i_next][j]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(me)
    bm.free()

    for p in me.polygons:
        p.use_smooth = True
    if material:
        obj.data.materials.append(material)


def create_pink_blanket(mat_pink):
    me = bpy.data.meshes.new("PinkBlanket_mesh")
    obj = bpy.data.objects.new("Pink_Blanket", me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nx, ny = 24, 24
    x_min, x_max = -0.83, 0.83
    y_min, y_max = -0.30, 0.76

    verts_grid = []
    for iy in range(ny + 1):
        row = []
        ty = iy / ny
        y = y_min + ty * (y_max - y_min)

        for ix in range(nx + 1):
            tx = ix / nx
            x = x_min + tx * (x_max - x_min)

            z = 0.585

            edge_dist_x = min(tx, 1.0 - tx)
            if edge_dist_x < 0.10:
                drape_factor = (0.10 - edge_dist_x) / 0.10
                z -= drape_factor**1.5 * 0.18
                x += math.copysign(drape_factor * 0.03, x)

            if ty > 0.75:
                fold_t = (ty - 0.75) / 0.25
                z += 0.018 * math.sin(fold_t * math.pi)

            z += 0.003 * math.sin(x * 14 + y * 18)

            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            v1 = verts_grid[iy][ix]
            v2 = verts_grid[iy][ix + 1]
            v3 = verts_grid[iy + 1][ix + 1]
            v4 = verts_grid[iy + 1][ix]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(me)
    bm.free()

    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.012
    sol.offset = -1.0

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in me.polygons:
        poly.use_smooth = True

    if mat_pink:
        obj.data.materials.append(mat_pink)

    return obj


def create_comforter(mat_comforter):
    me = bpy.data.meshes.new("Comforter_mesh")
    obj = bpy.data.objects.new("Folded_Comforter", me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Main comforter layer
    nx, ny = 26, 30
    x_min, x_max = -0.84, 0.84
    y_min, y_max = -1.04, 0.18

    verts_grid = []
    for iy in range(ny + 1):
        row = []
        ty = iy / ny
        y = y_min + ty * (y_max - y_min)

        for ix in range(nx + 1):
            tx = ix / nx
            x = x_min + tx * (x_max - x_min)

            z = 0.60

            edge_dist_x = min(tx, 1.0 - tx)
            if edge_dist_x < 0.12:
                drape_factor = (0.12 - edge_dist_x) / 0.12
                z -= drape_factor**1.5 * 0.20
                x += math.copysign(drape_factor * 0.04, x)

            if ty < 0.10:
                drape_factor = (0.10 - ty) / 0.10
                z -= drape_factor**1.5 * 0.20
                y -= drape_factor * 0.04

            puff_x = math.sin(tx * math.pi * 6)
            puff_y = math.sin(ty * math.pi * 8)
            puff = puff_x * puff_y
            if puff > 0:
                z += 0.02 * (puff ** 0.7)
            else:
                z += 0.004 * puff

            z += 0.003 * math.sin(x * 15 + y * 12)

            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            v1 = verts_grid[iy][ix]
            v2 = verts_grid[iy][ix + 1]
            v3 = verts_grid[iy + 1][ix + 1]
            v4 = verts_grid[iy + 1][ix]
            bm.faces.new((v1, v2, v3, v4))

    # Folded-back top layer of comforter
    fold_ny = 12
    fold_y_start = 0.18
    fold_y_end = -0.12
    fold_verts_grid = []

    for iy in range(fold_ny + 1):
        row = []
        tf = iy / fold_ny
        y = fold_y_start + tf * (fold_y_end - fold_y_start)

        for ix in range(nx + 1):
            tx = ix / nx
            x = x_min + tx * (x_max - x_min)

            z = 0.66 + 0.015 * math.sin(tf * math.pi)

            edge_dist_x = min(tx, 1.0 - tx)
            if edge_dist_x < 0.12:
                drape_factor = (0.12 - edge_dist_x) / 0.12
                z -= drape_factor**1.5 * 0.18
                x += math.copysign(drape_factor * 0.035, x)

            puff_x = math.sin(tx * math.pi * 6)
            puff_y = math.sin(tf * math.pi * 2)
            puff = puff_x * puff_y
            if puff > 0:
                z += 0.015 * (puff ** 0.7)

            z += 0.003 * math.cos(x * 12)

            v = bm.verts.new((x, y, z))
            row.append(v)
        fold_verts_grid.append(row)

    for iy in range(fold_ny):
        for ix in range(nx):
            v1 = fold_verts_grid[iy][ix]
            v2 = fold_verts_grid[iy][ix + 1]
            v3 = fold_verts_grid[iy + 1][ix + 1]
            v4 = fold_verts_grid[iy + 1][ix]
            bm.faces.new((v1, v2, v3, v4))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()

    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.035
    sol.offset = -1.0

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in me.polygons:
        poly.use_smooth = True

    if mat_comforter:
        obj.data.materials.append(mat_comforter)

    return obj


def create_pillow(name, location, size, rotation_euler, material):
    me = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    wx, wy, wz = size
    nx, ny = 16, 12

    top_grid = []
    bot_grid = []
    for j in range(ny + 1):
        ty = j / ny
        y = (ty - 0.5) * wy
        fac_y = math.cos((ty - 0.5) * math.pi)
        top_row = []
        bot_row = []
        for i in range(nx + 1):
            tx = i / nx
            x = (tx - 0.5) * wx
            fac_x = math.cos((tx - 0.5) * math.pi)
            bulge = fac_x * fac_y

            z_top = (wz * 0.5) * (0.15 + 0.85 * bulge)
            z_bot = -z_top

            x_pos = x * (0.92 + 0.08 * fac_y)
            y_pos = y * (0.92 + 0.08 * fac_x)
            z_top += 0.003 * math.sin(tx * 12) * math.cos(ty * 10)

            vt = bm.verts.new((x_pos, y_pos, z_top))
            vb = bm.verts.new((x_pos, y_pos, z_bot))
            top_row.append(vt)
            bot_row.append(vb)
        top_grid.append(top_row)
        bot_grid.append(bot_row)

    for j in range(ny):
        for i in range(nx):
            bm.faces.new((top_grid[j][i], top_grid[j + 1][i], top_grid[j + 1][i + 1], top_grid[j][i + 1]))
            bm.faces.new((bot_grid[j][i], bot_grid[j][i + 1], bot_grid[j + 1][i + 1], bot_grid[j + 1][i]))

    for i in range(nx):
        bm.faces.new((bot_grid[0][i], bot_grid[0][i + 1], top_grid[0][i + 1], top_grid[0][i]))
        bm.faces.new((bot_grid[ny][i], top_grid[ny][i], top_grid[ny][i + 1], bot_grid[ny][i + 1]))
    for j in range(ny):
        bm.faces.new((bot_grid[j][0], top_grid[j][0], top_grid[j + 1][0], bot_grid[j + 1][0]))
        bm.faces.new((bot_grid[j][nx], bot_grid[j + 1][nx], top_grid[j + 1][nx], top_grid[j][nx]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()

    obj.location = location
    obj.rotation_euler = rotation_euler

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in me.polygons:
        poly.use_smooth = True

    if material:
        obj.data.materials.append(material)

    return obj


def build_complete_bed():
    setup_scene()

    # Materials
    mat_wood = create_material("Wood_Frame", (0.22, 0.11, 0.05, 1.0), roughness=0.35)
    mat_brass = create_material("Brass_Feet", (0.82, 0.66, 0.28, 1.0), roughness=0.25, metallic=0.9)
    mat_green = create_material("Green_Mattress", (0.13, 0.33, 0.19, 1.0), roughness=0.6)
    mat_pink = create_material("Light_Pink_Blanket", (0.88, 0.62, 0.67, 1.0), roughness=0.7)
    mat_comforter = create_material("White_Comforter", (0.94, 0.93, 0.90, 1.0), roughness=0.8)
    mat_pillow_back = create_material("Pillow_White", (0.95, 0.94, 0.92, 1.0), roughness=0.75)
    mat_pillow_front = create_material("Pillow_Accent", (0.78, 0.55, 0.45, 1.0), roughness=0.7)

    # 1. Wooden Frame & Brass Caps
    create_bed_frame(mat_wood)
    create_brass_feet(mat_brass)

    # 2. Green Mattress
    create_mattress(mat_green)

    # 3. Layered Bedding
    create_pink_blanket(mat_pink)
    create_comforter(mat_comforter)

    # 4. Pillows Arranged at Headboard
    create_pillow("Pillow_Back_Left",
                  location=(-0.38, 0.76, 0.70),
                  size=(0.66, 0.44, 0.16),
                  rotation_euler=(math.radians(18), 0, 0),
                  material=mat_pillow_back)

    create_pillow("Pillow_Back_Right",
                  location=(0.38, 0.76, 0.70),
                  size=(0.66, 0.44, 0.16),
                  rotation_euler=(math.radians(18), 0, 0),
                  material=mat_pillow_back)

    create_pillow("Pillow_Front_Left",
                  location=(-0.30, 0.52, 0.65),
                  size=(0.42, 0.42, 0.14),
                  rotation_euler=(math.radians(12), 0, math.radians(6)),
                  material=mat_pillow_front)

    create_pillow("Pillow_Front_Right",
                  location=(0.30, 0.52, 0.65),
                  size=(0.42, 0.42, 0.14),
                  rotation_euler=(math.radians(12), 0, math.radians(-6)),
                  material=mat_pillow_front)


build_complete_bed()
