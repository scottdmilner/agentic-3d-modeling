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
    wood_mat = bpy.data.materials.new(name="Wood_Top_Material")
    wood_mat.use_nodes = True
    bsdf_wood = wood_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_wood:
        bsdf_wood.inputs["Base Color"].default_value = (0.35, 0.18, 0.08, 1.0)
        bsdf_wood.inputs["Roughness"].default_value = 0.3

    dark_mat = bpy.data.materials.new(name="Dark_Legs_Material")
    dark_mat.use_nodes = True
    bsdf_dark = dark_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1.0)
        bsdf_dark.inputs["Roughness"].default_value = 0.4

    return wood_mat, dark_mat

def create_tabletop(wood_mat):
    width = 0.48
    depth = 0.48
    thickness = 0.024
    top_z = 0.52
    center_z = top_z - thickness / 2.0

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= width
        v.co.y *= depth
        v.co.z *= thickness
        v.co.z += center_z

    bm.normal_update()

    mesh = bpy.data.meshes.new("Tabletop")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Tabletop", mesh)
    bpy.context.collection.objects.link(obj)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.008
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)

    obj.data.materials.append(wood_mat)
    return obj

def create_legs_and_apron(dark_mat):
    top_z = 0.496
    bot_z = 0.0

    top_offset = 0.15
    bot_offset = 0.23

    top_size = 0.030
    bot_size = 0.018

    bm = bmesh.new()
    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]

    # 1. Four Angled Tapered Legs
    for sx, sy in signs:
        t_center = Vector((sx * top_offset, sy * top_offset, top_z))
        b_center = Vector((sx * bot_offset, sy * bot_offset, bot_z))

        v_bot = []
        v_top = []

        offsets = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        for dx, dy in offsets:
            bx = b_center.x + dx * (bot_size / 2.0)
            by = b_center.y + dy * (bot_size / 2.0)
            v_bot.append(bm.verts.new((bx, by, b_center.z)))

            tx = t_center.x + dx * (top_size / 2.0)
            ty = t_center.y + dy * (top_size / 2.0)
            v_top.append(bm.verts.new((tx, ty, t_center.z)))

        bm.faces.new(list(reversed(v_bot)))
        bm.faces.new(v_top)
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new([v_bot[i], v_bot[ni], v_top[ni], v_top[i]])

    # 2. Apron Frame under tabletop
    apron_h = 0.038
    apron_t = 0.016
    apron_top_z = top_z
    apron_bot_z = top_z - apron_h

    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]

        p1 = Vector((sx1 * top_offset, sy1 * top_offset, 0))
        p2 = Vector((sx2 * top_offset, sy2 * top_offset, 0))

        side_dir = (p2 - p1).normalized()
        inward_dir = Vector((-side_dir.y, side_dir.x, 0))
        if inward_dir.dot(p1) > 0:
            inward_dir = -inward_dir

        margin = top_size * 0.4
        p1_out = p1 + side_dir * margin
        p2_out = p2 - side_dir * margin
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
    shelf_z = 0.14
    thickness = 0.018
    z_bot = shelf_z
    z_top = shelf_z + thickness

    bm = bmesh.new()

    # 4x4 Grid for pure-quad shelf structure:
    # Corners extend outward to +/- 0.212m to embed solidly into the angled legs
    # Sides pull back to +/- 0.170m for clean architectural shaping
    grid_2d = []
    for i in range(4):
        row = []
        for j in range(4):
            if i == 0:
                x = -0.212 if (j == 0 or j == 3) else -0.170
            elif i == 1:
                x = -0.140
            elif i == 2:
                x = 0.140
            else:
                x = 0.212 if (j == 0 or j == 3) else 0.170

            if j == 0:
                y = -0.212 if (i == 0 or i == 3) else -0.170
            elif j == 1:
                y = -0.140
            elif j == 2:
                y = 0.140
            else:
                y = 0.212 if (i == 0 or i == 3) else 0.170

            row.append((x, y))
        grid_2d.append(row)

    v_bot = [[bm.verts.new((grid_2d[i][j][0], grid_2d[i][j][1], z_bot)) for j in range(4)] for i in range(4)]
    v_top = [[bm.verts.new((grid_2d[i][j][0], grid_2d[i][j][1], z_top)) for j in range(4)] for i in range(4)]

    # Top and bottom faces (3x3 grid of quads)
    for i in range(3):
        for j in range(3):
            bm.faces.new([v_bot[i][j], v_bot[i][j+1], v_bot[i+1][j+1], v_bot[i+1][j]])
            bm.faces.new([v_top[i][j], v_top[i+1][j], v_top[i+1][j+1], v_top[i][j+1]])

    # Outer perimeter side quads
    for i in range(3):
        bm.faces.new([v_bot[i][0], v_bot[i+1][0], v_top[i+1][0], v_top[i][0]])
        bm.faces.new([v_bot[i+1][3], v_bot[i][3], v_top[i][3], v_top[i+1][3]])

    for j in range(3):
        bm.faces.new([v_bot[0][j+1], v_bot[0][j], v_top[0][j], v_top[0][j+1]])
        bm.faces.new([v_bot[3][j], v_bot[3][j+1], v_top[3][j+1], v_top[3][j]])

    # Structural support stretchers underneath shelf
    rail_w = 0.014
    rail_h = 0.014
    rail_top_z = z_bot
    rail_bot_z = z_bot - rail_h

    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    bot_offset = 0.23

    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]

        p1 = Vector((sx1 * bot_offset, sy1 * bot_offset, 0))
        p2 = Vector((sx2 * bot_offset, sy2 * bot_offset, 0))

        side_dir = (p2 - p1).normalized()
        inward_dir = Vector((-side_dir.y, side_dir.x, 0))
        if inward_dir.dot(p1) > 0:
            inward_dir = -inward_dir

        margin = 0.03
        p1_out = p1 + side_dir * margin
        p2_out = p2 - side_dir * margin
        p1_in = p1_out + inward_dir * rail_w
        p2_in = p2_out + inward_dir * rail_w

        scale_factor = 0.78
        r_v1 = bm.verts.new((p1_out.x * scale_factor, p1_out.y * scale_factor, rail_bot_z))
        r_v2 = bm.verts.new((p2_out.x * scale_factor, p2_out.y * scale_factor, rail_bot_z))
        r_v3 = bm.verts.new((p2_in.x * scale_factor, p2_in.y * scale_factor, rail_bot_z))
        r_v4 = bm.verts.new((p1_in.x * scale_factor, p1_in.y * scale_factor, rail_bot_z))

        r_v5 = bm.verts.new((p1_out.x * scale_factor, p1_out.y * scale_factor, rail_top_z))
        r_v6 = bm.verts.new((p2_out.x * scale_factor, p2_out.y * scale_factor, rail_top_z))
        r_v7 = bm.verts.new((p2_in.x * scale_factor, p2_in.y * scale_factor, rail_top_z))
        r_v8 = bm.verts.new((p1_in.x * scale_factor, p1_in.y * scale_factor, rail_top_z))

        bm.faces.new([r_v1, r_v2, r_v3, r_v4])
        bm.faces.new([r_v8, r_v7, r_v6, r_v5])
        bm.faces.new([r_v1, r_v5, r_v6, r_v2])
        bm.faces.new([r_v2, r_v6, r_v7, r_v3])
        bm.faces.new([r_v3, r_v7, r_v8, r_v4])
        bm.faces.new([r_v4, r_v8, r_v5, r_v1])

    bm.normal_update()

    mesh = bpy.data.meshes.new("LowerShelf")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LowerShelf", mesh)
    bpy.context.collection.objects.link(obj)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    obj.data.materials.append(dark_mat)
    return obj

def build_side_table():
    clear_scene()

    wood_mat, dark_mat = create_materials()

    top_obj = create_tabletop(wood_mat)
    legs_obj = create_legs_and_apron(dark_mat)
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