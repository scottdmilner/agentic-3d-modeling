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
        bsdf_wood.inputs["Base Color"].default_value = (0.38, 0.20, 0.09, 1.0)
        bsdf_wood.inputs["Roughness"].default_value = 0.32

    # Dark Charcoal Material for Base Frame & Shelf
    mat_dark = bpy.data.materials.new(name="Dark_Base")
    mat_dark.use_nodes = True
    bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1.0)
        bsdf_dark.inputs["Roughness"].default_value = 0.48

    return mat_wood, mat_dark

def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

def build_tabletop(mat_wood):
    mesh = bpy.data.meshes.new("Tabletop_Mesh")
    obj = bpy.data.objects.new("Tabletop", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    
    # Tabletop slab: 0.50m x 0.50m x 0.025m thick, top surface at Z = 0.55m
    add_box(bm, center=(0, 0, 0.5375), size=(0.50, 0.50, 0.025))

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_wood)

    # Smooth shading & clean edge bevels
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

    # Dimensions
    leg_top_z = 0.525
    leg_bot_z = 0.000
    w_top = 0.016   # half-width at top (0.032m leg)
    w_bot = 0.011   # half-width at bottom (0.022m tapered leg)
    top_off = 0.170  # leg center offset from origin at top
    bot_off = 0.215  # leg center offset from origin at bottom (angled outward)

    signs = [(1, 1), (1, -1), (-1, -1), (-1, 1)]

    # 1. Four Angled Tapered Legs
    for sx, sy in signs:
        c_top = Vector((sx * top_off, sy * top_off, leg_top_z))
        c_bot = Vector((sx * bot_off, sy * bot_off, leg_bot_z))

        v0 = bm.verts.new(c_top + Vector((-w_top, -w_top, 0)))
        v1 = bm.verts.new(c_top + Vector(( w_top, -w_top, 0)))
        v2 = bm.verts.new(c_top + Vector(( w_top,  w_top, 0)))
        v3 = bm.verts.new(c_top + Vector((-w_top,  w_top, 0)))

        v4 = bm.verts.new(c_bot + Vector((-w_bot, -w_bot, 0)))
        v5 = bm.verts.new(c_bot + Vector(( w_bot, -w_bot, 0)))
        v6 = bm.verts.new(c_bot + Vector(( w_bot,  w_bot, 0)))
        v7 = bm.verts.new(c_bot + Vector((-w_bot,  w_bot, 0)))

        bm.faces.new([v4, v7, v6, v5])  # Bottom cap
        bm.faces.new([v0, v1, v2, v3])  # Top cap
        bm.faces.new([v0, v4, v5, v1])
        bm.faces.new([v1, v5, v6, v2])
        bm.faces.new([v2, v6, v7, v3])
        bm.faces.new([v3, v7, v4, v0])

    # 2. Upper Apron Frame (under tabletop)
    apron_h = 0.038
    apron_z = leg_top_z - apron_h / 2.0
    apron_thick = 0.018

    for sy in [1, -1]:
        add_box(bm, center=(0, sy * (top_off - apron_thick / 2.0), apron_z),
                size=(top_off * 2 - 0.02, apron_thick, apron_h))
    for sx in [1, -1]:
        add_box(bm, center=(sx * (top_off - apron_thick / 2.0), 0, apron_z),
                size=(apron_thick, top_off * 2 - 0.02, apron_h))

    # 3. Lower Shelf (at Z = 0.16m with notched corners wrapping around angled legs)
    shelf_z = 0.160
    shelf_thick = 0.016
    z_bot = shelf_z - shelf_thick / 2.0
    z_top = shelf_z + shelf_thick / 2.0

    x0, x1, x2, x3 = -0.205, -0.185, 0.185, 0.205
    y0, y1, y2, y3 = -0.205, -0.185, 0.185, 0.205

    pts = [
        (x1, y1), (x2, y1), (x2, y2), (x1, y2),  # Center quads (0,1,2,3)
        (x1, y0), (x2, y0),                      # South extension (4,5)
        (x3, y1), (x3, y2),                      # East extension (6,7)
        (x2, y3), (x1, y3),                      # North extension (8,9)
        (x0, y2), (x0, y1)                       # West extension (10,11)
    ]

    top_v = {i: bm.verts.new((px, py, z_top)) for i, (px, py) in enumerate(pts)}
    bot_v = {i: bm.verts.new((px, py, z_bot)) for i, (px, py) in enumerate(pts)}

    # Top faces (5 quads)
    bm.faces.new([top_v[0], top_v[1], top_v[2], top_v[3]])
    bm.faces.new([top_v[4], top_v[5], top_v[1], top_v[0]])
    bm.faces.new([top_v[1], top_v[6], top_v[7], top_v[2]])
    bm.faces.new([top_v[3], top_v[2], top_v[8], top_v[9]])
    bm.faces.new([top_v[11], top_v[0], top_v[3], top_v[10]])

    # Bottom faces (5 quads)
    bm.faces.new([bot_v[3], bot_v[2], bot_v[1], bot_v[0]])
    bm.faces.new([bot_v[0], bot_v[1], bot_v[5], bot_v[4]])
    bm.faces.new([bot_v[2], bot_v[7], bot_v[6], bot_v[1]])
    bm.faces.new([bot_v[9], bot_v[8], bot_v[2], bot_v[3]])
    bm.faces.new([bot_v[10], bot_v[3], bot_v[0], bot_v[11]])

    # Side faces (12 boundary quads around notched perimeter)
    perimeter = [4, 5, 1, 6, 7, 2, 8, 9, 3, 10, 11, 0]
    num_p = len(perimeter)
    for i in range(num_p):
        i1 = perimeter[i]
        i2 = perimeter[(i + 1) % num_p]
        bm.faces.new([top_v[i1], bot_v[i1], bot_v[i2], top_v[i2]])

    # 4. Support Stretchers directly under lower shelf
    supp_h = 0.016
    supp_z = z_bot - supp_h / 2.0
    supp_thick = 0.014
    supp_pos = 0.188

    for sy in [1, -1]:
        add_box(bm, center=(0, sy * (supp_pos - supp_thick / 2.0), supp_z),
                size=(0.35, supp_thick, supp_h))
    for sx in [1, -1]:
        add_box(bm, center=(sx * (supp_pos - supp_thick / 2.0), 0, supp_z),
                size=(supp_thick, 0.35, supp_h))

    # Recalculate mesh topology
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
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

main()