import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_materials():
    # Warm Wood Material for Tabletop
    mat_wood = bpy.data.materials.new(name="Wood_Top")
    mat_wood.use_nodes = True
    bsdf_wood = mat_wood.node_tree.nodes.get("Principled BSDF")
    if bsdf_wood:
        bsdf_wood.inputs["Base Color"].default_value = (0.42, 0.22, 0.09, 1.0)
        bsdf_wood.inputs["Roughness"].default_value = 0.30

    # Dark Charcoal / Black Finish for Base Frame & Lower Shelf
    mat_dark = bpy.data.materials.new(name="Dark_Base")
    mat_dark.use_nodes = True
    bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1.0)
        bsdf_dark.inputs["Roughness"].default_value = 0.45

    return mat_wood, mat_dark

def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    for v in verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        v.co += Vector(center)
    return verts

def add_tapered_column(bm, top_center, bot_center, top_size, bot_size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    tc = Vector(top_center)
    bc = Vector(bot_center)
    for v in verts:
        if v.co.z > 0:
            vx = v.co.x * top_size[0] + tc.x
            vy = v.co.y * top_size[1] + tc.y
            vz = tc.z
        else:
            vx = v.co.x * bot_size[0] + bc.x
            vy = v.co.y * bot_size[1] + bc.y
            vz = bc.z
        v.co = Vector((vx, vy, vz))
    return verts

def build_tabletop(mat_wood):
    mesh = bpy.data.meshes.new("Tabletop_Mesh")
    obj = bpy.data.objects.new("Tabletop", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    # Main slab: 0.50m x 0.50m x 0.025m thick, top surface at Z = 0.55m
    add_box(bm, center=(0, 0, 0.5375), size=(0.50, 0.50, 0.025))

    # Under-edge chamfer trim slab
    add_box(bm, center=(0, 0, 0.5225), size=(0.47, 0.47, 0.005))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_wood)

    for poly in mesh.polygons:
        poly.use_smooth = True

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.003
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40)

    return obj

def build_table_base(mat_dark):
    mesh = bpy.data.meshes.new("TableBase_Mesh")
    obj = bpy.data.objects.new("TableBase", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Base Dimensions
    leg_top_z = 0.520
    leg_bot_z = 0.000
    top_off = 0.170  # leg center offset at top
    bot_off = 0.215  # leg center offset at bottom (angled outward)
    top_size = (0.030, 0.030)
    bot_size = (0.020, 0.020)

    signs = [(1, 1), (1, -1), (-1, -1), (-1, 1)]

    # 1. Four Angled Tapered Legs
    for sx, sy in signs:
        c_top = (sx * top_off, sy * top_off, leg_top_z)
        c_bot = (sx * bot_off, sy * bot_off, leg_bot_z)
        add_tapered_column(bm, c_top, c_bot, top_size, bot_size)

    # 2. Upper Apron Frame (under tabletop)
    apron_h = 0.035
    apron_z = leg_top_z - apron_h / 2.0
    apron_thick = 0.016
    apron_len = top_off * 2 - top_size[0]

    for sy in [1, -1]:
        add_box(bm, center=(0, sy * (top_off - apron_thick / 2.0), apron_z),
                size=(apron_len, apron_thick, apron_h))
    for sx in [1, -1]:
        add_box(bm, center=(sx * (top_off - apron_thick / 2.0), 0, apron_z),
                size=(apron_thick, apron_len, apron_h))

    # 3. Lower Support Stretchers (at Z = 0.15m)
    stretcher_h = 0.018
    stretcher_z = 0.150
    stretcher_thick = 0.016
    stretcher_pos = 0.198
    stretcher_len = stretcher_pos * 2 - 0.02

    for sy in [1, -1]:
        add_box(bm, center=(0, sy * (stretcher_pos - stretcher_thick / 2.0), stretcher_z),
                size=(stretcher_len, stretcher_thick, stretcher_h))
    for sx in [1, -1]:
        add_box(bm, center=(sx * (stretcher_pos - stretcher_thick / 2.0), 0, stretcher_z),
                size=(stretcher_thick, stretcher_len, stretcher_h))

    # 4. Lower Shelf Board (resting on lower stretchers)
    shelf_thick = 0.014
    shelf_z = stretcher_z + stretcher_h / 2.0 + shelf_thick / 2.0
    shelf_width = stretcher_pos * 2.0 - stretcher_thick

    add_box(bm, center=(0, 0, shelf_z),
            size=(shelf_width, shelf_width, shelf_thick))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_dark)

    for poly in mesh.polygons:
        poly.use_smooth = True

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.002
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj

def main():
    clear_scene()
    mat_wood, mat_dark = create_materials()
    build_tabletop(mat_wood)
    build_table_base(mat_dark)

if __name__ == "__main__":
    main()