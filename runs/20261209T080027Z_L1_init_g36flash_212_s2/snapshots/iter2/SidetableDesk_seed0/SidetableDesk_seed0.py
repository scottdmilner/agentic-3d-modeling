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

    # Dark Material for Legs and Shelf (satin charcoal/black)
    dark_mat = bpy.data.materials.new(name="Dark_Legs_Material")
    dark_mat.use_nodes = True
    bsdf_dark = dark_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1.0)
        bsdf_dark.inputs["Roughness"].default_value = 0.45

    return wood_mat, dark_mat

def create_tabletop(wood_mat):
    width = 0.48
    depth = 0.48
    thickness = 0.024
    top_z = 0.54
    bot_z = top_z - thickness
    bevel_radius = 0.015
    segments = 6

    bm = bmesh.new()

    half_w = width / 2.0 - bevel_radius
    half_d = depth / 2.0 - bevel_radius

    corners = [(half_w, half_d), (-half_w, half_d), (-half_w, -half_d), (half_w, -half_d)]
    points_2d = []

    for i, (cx, cy) in enumerate(corners):
        start_angle = i * (math.pi / 2.0)
        for s in range(segments + 1):
            angle = start_angle + (s / segments) * (math.pi / 2.0)
            x = cx + math.cos(angle) * bevel_radius
            y = cy + math.sin(angle) * bevel_radius
            points_2d.append((x, y))

    cleaned_points = []
    for p in points_2d:
        if not cleaned_points or (Vector(p) - Vector(cleaned_points[-1])).length > 1e-5:
            cleaned_points.append(p)

    bottom_verts = [bm.verts.new((p[0], p[1], bot_z)) for p in cleaned_points]
    bottom_face = bm.faces.new(bottom_verts)

    res = bmesh.ops.extrude_face_region(bm, geom=[bottom_face])
    top_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, thickness), verts=top_verts)

    bm.normal_update()

    mesh = bpy.data.meshes.new("Tabletop")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Tabletop", mesh)
    bpy.context.collection.objects.link(obj)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    obj.data.materials.append(wood_mat)
    return obj

def create_legs_and_frame(dark_mat):
    top_z = 0.54 - 0.024
    bot_z = 0.0

    # Pronounced splay/angle: top legs attached closer to center, spreading outwards to base
    top_span = 0.145
    bot_span = 0.235

    top_size = 0.032
    bot_size = 0.016

    bm = bmesh.new()

    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]

    # 4 Angled, tapered legs splayed outward
    for sx, sy in signs:
        t_center = Vector((sx * top_span, sy * top_span, top_z))
        b_center = Vector((sx * bot_span, sy * bot_span, bot_z))

        v_bot = []
        v_top = []

        for dx, dy in [(1, 1), (-1, 1), (-1, -1), (1, -1)]:
            bx = b_center.x + dx * (bot_size / 2.0)
            by = b_center.y + dy * (bot_size / 2.0)
            v_bot.append(bm.verts.new((bx, by, b_center.z)))

            tx = t_center.x + dx * (top_size / 2.0)
            ty = t_center.y + dy * (top_size / 2.0)
            v_top.append(bm.verts.new((tx, ty, t_center.z)))

        bm.faces.new(v_bot)
        bm.faces.new(reversed(v_top))
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new([v_bot[i], v_bot[ni], v_top[ni], v_top[i]])

    # Upper apron frame connecting top of legs underneath tabletop
    apron_h = 0.038
    apron_t = 0.014
    apron_top_z = top_z
    apron_bot_z = top_z - apron_h

    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]

        p1 = Vector((sx1 * top_span, sy1 * top_span, apron_bot_z))
        p2 = Vector((sx2 * top_span, sy2 * top_span, apron_bot_z))

        side_dir = (p2 - p1).normalized()
        inward_dir = Vector((-side_dir.y, side_dir.x, 0))
        if inward_dir.dot(p1) > 0:
            inward_dir = -inward_dir

        offset = top_size * 0.35
        p1_out = p1 + side_dir * offset
        p2_out = p2 - side_dir * offset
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

        bm.faces.new([v1, v2, v3, v4])
        bm.faces.new([v8, v7, v6, v5])
        bm.faces.new([v1, v5, v6, v2])
        bm.faces.new([v2, v6, v7, v3])
        bm.faces.new([v3, v7, v8, v4])
        bm.faces.new([v4, v8, v5, v1])

    bm.normal_update()

    mesh = bpy.data.meshes.new("LegsAndFrame")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LegsAndFrame", mesh)
    bpy.context.collection.objects.link(obj)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    obj.data.materials.append(dark_mat)
    return obj

def create_lower_shelf(dark_mat):
    shelf_bot_z = 0.14
    thickness = 0.008  # Reduced vertical thickness for a sleeker look
    shelf_top_z = shelf_bot_z + thickness

    # Calculate exact position of legs at shelf height
    top_z = 0.54 - 0.024
    top_span = 0.145
    bot_span = 0.235
    top_size = 0.032
    bot_size = 0.016

    mid_z = shelf_bot_z + thickness / 2.0
    fac = (top_z - mid_z) / top_z
    leg_offset = top_span + (bot_span - top_span) * fac
    leg_w = top_size + (bot_size - top_size) * fac

    # Shelf outline notched at the 4 corners to fit around angled legs
    half_w = leg_offset + leg_w * 0.2
    notch = leg_w * 0.65

    profile = [
        (half_w - notch, half_w),
        (-half_w + notch, half_w),
        (-half_w, half_w - notch),
        (-half_w, -half_w + notch),
        (-half_w + notch, -half_w),
        (half_w - notch, -half_w),
        (half_w, -half_w + notch),
        (half_w, half_w - notch)
    ]

    bm = bmesh.new()

    bot_verts = [bm.verts.new((x, y, shelf_bot_z)) for x, y in profile]
    bot_face = bm.faces.new(bot_verts)

    res = bmesh.ops.extrude_face_region(bm, geom=[bot_face])
    top_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, thickness), verts=top_verts)

    # Sleek thin support rails underneath shelf edges
    rail_w = 0.010
    rail_h = 0.010
    r_bot_z = shelf_bot_z - rail_h

    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]

        span = half_w - notch

        if sx1 == sx2:
            rx = sx1 * (half_w - notch / 2.0)
            ry_min = min(sy1 * span, sy2 * span)
            ry_max = max(sy1 * span, sy2 * span)

            v1 = bm.verts.new((rx - rail_w/2, ry_min, r_bot_z))
            v2 = bm.verts.new((rx + rail_w/2, ry_min, r_bot_z))
            v3 = bm.verts.new((rx + rail_w/2, ry_max, r_bot_z))
            v4 = bm.verts.new((rx - rail_w/2, ry_max, r_bot_z))

            v5 = bm.verts.new((rx - rail_w/2, ry_min, shelf_bot_z))
            v6 = bm.verts.new((rx + rail_w/2, ry_min, shelf_bot_z))
            v7 = bm.verts.new((rx + rail_w/2, ry_max, shelf_bot_z))
            v8 = bm.verts.new((rx - rail_w/2, ry_max, shelf_bot_z))
        else:
            ry = sy1 * (half_w - notch / 2.0)
            rx_min = min(sx1 * span, sx2 * span)
            rx_max = max(sx1 * span, sx2 * span)

            v1 = bm.verts.new((rx_min, ry - rail_w/2, r_bot_z))
            v2 = bm.verts.new((rx_max, ry - rail_w/2, r_bot_z))
            v3 = bm.verts.new((rx_max, ry + rail_w/2, r_bot_z))
            v4 = bm.verts.new((rx_min, ry + rail_w/2, r_bot_z))

            v5 = bm.verts.new((rx_min, ry - rail_w/2, shelf_bot_z))
            v6 = bm.verts.new((rx_max, ry - rail_w/2, shelf_bot_z))
            v7 = bm.verts.new((rx_max, ry + rail_w/2, shelf_bot_z))
            v8 = bm.verts.new((rx_min, ry + rail_w/2, shelf_bot_z))

        bm.faces.new([v1, v2, v3, v4])
        bm.faces.new([v8, v7, v6, v5])
        bm.faces.new([v1, v5, v6, v2])
        bm.faces.new([v2, v6, v7, v3])
        bm.faces.new([v3, v7, v8, v4])
        bm.faces.new([v4, v8, v5, v1])

    bm.normal_update()

    mesh = bpy.data.meshes.new("LowerShelf")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LowerShelf", mesh)
    bpy.context.collection.objects.link(obj)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.001
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    obj.data.materials.append(dark_mat)
    return obj

def build_side_table():
    clear_scene()

    wood_mat, dark_mat = create_materials()

    top_obj = create_tabletop(wood_mat)
    legs_obj = create_legs_and_frame(dark_mat)
    shelf_obj = create_lower_shelf(dark_mat)

    bpy.ops.object.select_all(action='DESELECT')
    top_obj.select_set(True)
    legs_obj.select_set(True)
    shelf_obj.select_set(True)

    bpy.context.view_layer.objects.active = top_obj
    bpy.ops.object.join()

    final_table = bpy.context.active_object
    final_table.name = "SideTable"
    final_table.location = (0, 0, 0)

build_side_table()
