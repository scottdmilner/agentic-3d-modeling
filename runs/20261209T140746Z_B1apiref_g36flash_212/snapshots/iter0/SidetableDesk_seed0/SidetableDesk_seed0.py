import bpy
import bmesh
from mathutils import Vector

def create_side_table():
    # Clear existing scene objects and reset cursor
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # Create materials for two-tone appearance
    mat_wood = bpy.data.materials.new(name="Wood_Tone")
    bsdf_w = mat_wood.node_tree.nodes.get("Principled BSDF")
    if bsdf_w:
        bsdf_w.inputs['Base Color'].default_value = (0.42, 0.23, 0.11, 1.0)
        bsdf_w.inputs['Roughness'].default_value = 0.35

    mat_dark = bpy.data.materials.new(name="Dark_Finish")
    bsdf_d = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.04, 0.04, 0.05, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.45

    objs_to_join = []

    # -------------------------------------------------------------
    # 1. Square Tabletop (Wood Toned)
    # -------------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.5375))
    top_obj = bpy.context.active_object
    top_obj.name = "Tabletop"
    top_obj.scale = (0.48, 0.48, 0.025)
    bpy.ops.object.transform_apply(scale=True)
    top_obj.data.materials.append(mat_wood)

    bev_top = top_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_top.width = 0.003
    bev_top.segments = 3
    objs_to_join.append(top_obj)

    # -------------------------------------------------------------
    # 2. Four Slender Angled Tapered Legs (Dark Finish)
    # -------------------------------------------------------------
    bm_legs = bmesh.new()
    corners = [(1, 1), (1, -1), (-1, -1), (-1, 1)]

    top_z = 0.525
    bot_z = 0.006
    top_r = 0.165
    bot_r = 0.205
    top_w = 0.014  # Half-width at top (0.028m total)
    bot_w = 0.008  # Half-width at bottom (0.016m total)

    for sx, sy in corners:
        cx_t, cy_t = sx * top_r, sy * top_r
        cx_b, cy_b = sx * bot_r, sy * bot_r

        # Bottom 4 verts of leg
        v0 = bm_legs.verts.new((cx_b - bot_w, cy_b - bot_w, bot_z))
        v1 = bm_legs.verts.new((cx_b + bot_w, cy_b - bot_w, bot_z))
        v2 = bm_legs.verts.new((cx_b + bot_w, cy_b + bot_w, bot_z))
        v3 = bm_legs.verts.new((cx_b - bot_w, cy_b + bot_w, bot_z))

        # Top 4 verts of leg
        v4 = bm_legs.verts.new((cx_t - top_w, cy_t - top_w, top_z))
        v5 = bm_legs.verts.new((cx_t + top_w, cy_t - top_w, top_z))
        v6 = bm_legs.verts.new((cx_t + top_w, cy_t + top_w, top_z))
        v7 = bm_legs.verts.new((cx_t - top_w, cy_t + top_w, top_z))

        bm_legs.faces.new([v0, v1, v2, v3])
        bm_legs.faces.new([v7, v6, v5, v4])
        bm_legs.faces.new([v0, v4, v5, v1])
        bm_legs.faces.new([v1, v5, v6, v2])
        bm_legs.faces.new([v2, v6, v7, v3])
        bm_legs.faces.new([v3, v7, v4, v0])

    # Protective feet glides at base of legs
    foot_w = 0.009
    for sx, sy in corners:
        cx_b, cy_b = sx * bot_r, sy * bot_r
        v0 = bm_legs.verts.new((cx_b - foot_w, cy_b - foot_w, 0.0))
        v1 = bm_legs.verts.new((cx_b + foot_w, cy_b - foot_w, 0.0))
        v2 = bm_legs.verts.new((cx_b + foot_w, cy_b + foot_w, 0.0))
        v3 = bm_legs.verts.new((cx_b - foot_w, cy_b + foot_w, 0.0))

        v4 = bm_legs.verts.new((cx_b - foot_w, cy_b - foot_w, bot_z))
        v5 = bm_legs.verts.new((cx_b + foot_w, cy_b - foot_w, bot_z))
        v6 = bm_legs.verts.new((cx_b + foot_w, cy_b + foot_w, bot_z))
        v7 = bm_legs.verts.new((cx_b - foot_w, cy_b + foot_w, bot_z))

        bm_legs.faces.new([v0, v3, v2, v1])
        bm_legs.faces.new([v4, v5, v6, v7])
        bm_legs.faces.new([v0, v1, v5, v4])
        bm_legs.faces.new([v1, v2, v6, v5])
        bm_legs.faces.new([v2, v3, v7, v6])
        bm_legs.faces.new([v3, v0, v4, v7])

    bmesh.ops.recalc_face_normals(bm_legs, faces=bm_legs.faces[:])
    mesh_legs = bpy.data.meshes.new("Legs_Mesh")
    bm_legs.to_mesh(mesh_legs)
    bm_legs.free()

    legs_obj = bpy.data.objects.new("Legs", mesh_legs)
    bpy.context.collection.objects.link(legs_obj)
    legs_obj.data.materials.append(mat_dark)

    bev_legs = legs_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_legs.width = 0.0018
    bev_legs.segments = 2
    objs_to_join.append(legs_obj)

    # -------------------------------------------------------------
    # 3. Upper Apron / Support Frame under Tabletop (Dark Finish)
    # -------------------------------------------------------------
    bm_apron = bmesh.new()
    apron_z_min = 0.490
    apron_z_max = 0.525
    apron_th = 0.014
    offset = 0.165

    # Parallel to X
    for sy in [1, -1]:
        y_center = sy * offset
        y0, y1 = y_center - apron_th / 2.0, y_center + apron_th / 2.0
        x0, x1 = -0.150, 0.150

        v0 = bm_apron.verts.new((x0, y0, apron_z_min))
        v1 = bm_apron.verts.new((x1, y0, apron_z_min))
        v2 = bm_apron.verts.new((x1, y1, apron_z_min))
        v3 = bm_apron.verts.new((x0, y1, apron_z_min))
        v4 = bm_apron.verts.new((x0, y0, apron_z_max))
        v5 = bm_apron.verts.new((x1, y0, apron_z_max))
        v6 = bm_apron.verts.new((x1, y1, apron_z_max))
        v7 = bm_apron.verts.new((x0, y1, apron_z_max))

        bm_apron.faces.new([v0, v1, v2, v3])
        bm_apron.faces.new([v7, v6, v5, v4])
        bm_apron.faces.new([v0, v4, v5, v1])
        bm_apron.faces.new([v1, v5, v6, v2])
        bm_apron.faces.new([v2, v6, v7, v3])
        bm_apron.faces.new([v3, v7, v4, v0])

    # Parallel to Y
    for sx in [1, -1]:
        x_center = sx * offset
        x0, x1 = x_center - apron_th / 2.0, x_center + apron_th / 2.0
        y0, y1 = -0.150, 0.150

        v0 = bm_apron.verts.new((x0, y0, apron_z_min))
        v1 = bm_apron.verts.new((x1, y0, apron_z_min))
        v2 = bm_apron.verts.new((x1, y1, apron_z_min))
        v3 = bm_apron.verts.new((x0, y1, apron_z_min))
        v4 = bm_apron.verts.new((x0, y0, apron_z_max))
        v5 = bm_apron.verts.new((x1, y0, apron_z_max))
        v6 = bm_apron.verts.new((x1, y1, apron_z_max))
        v7 = bm_apron.verts.new((x0, y1, apron_z_max))

        bm_apron.faces.new([v0, v1, v2, v3])
        bm_apron.faces.new([v7, v6, v5, v4])
        bm_apron.faces.new([v0, v4, v5, v1])
        bm_apron.faces.new([v1, v5, v6, v2])
        bm_apron.faces.new([v2, v6, v7, v3])
        bm_apron.faces.new([v3, v7, v4, v0])

    bmesh.ops.recalc_face_normals(bm_apron, faces=bm_apron.faces[:])
    mesh_apron = bpy.data.meshes.new("Apron_Mesh")
    bm_apron.to_mesh(mesh_apron)
    bm_apron.free()

    apron_obj = bpy.data.objects.new("Apron", mesh_apron)
    bpy.context.collection.objects.link(apron_obj)
    apron_obj.data.materials.append(mat_dark)

    bev_apron = apron_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_apron.width = 0.0015
    bev_apron.segments = 2
    objs_to_join.append(apron_obj)

    # -------------------------------------------------------------
    # 4. Support Stretchers under Lower Shelf (Dark Finish)
    # -------------------------------------------------------------
    bm_str = bmesh.new()
    str_z_min = 0.125
    str_z_max = 0.1425
    str_th = 0.012
    str_pos = 0.175

    for sy in [1, -1]:
        y0, y1 = sy * str_pos - str_th / 2.0, sy * str_pos + str_th / 2.0
        x0, x1 = -0.160, 0.160
        v0 = bm_str.verts.new((x0, y0, str_z_min))
        v1 = bm_str.verts.new((x1, y0, str_z_min))
        v2 = bm_str.verts.new((x1, y1, str_z_min))
        v3 = bm_str.verts.new((x0, y1, str_z_min))
        v4 = bm_str.verts.new((x0, y0, str_z_max))
        v5 = bm_str.verts.new((x1, y0, str_z_max))
        v6 = bm_str.verts.new((x1, y1, str_z_max))
        v7 = bm_str.verts.new((x0, y1, str_z_max))

        bm_str.faces.new([v0, v1, v2, v3])
        bm_str.faces.new([v7, v6, v5, v4])
        bm_str.faces.new([v0, v4, v5, v1])
        bm_str.faces.new([v1, v5, v6, v2])
        bm_str.faces.new([v2, v6, v7, v3])
        bm_str.faces.new([v3, v7, v4, v0])

    for sx in [1, -1]:
        x0, x1 = sx * str_pos - str_th / 2.0, sx * str_pos + str_th / 2.0
        y0, y1 = -0.160, 0.160
        v0 = bm_str.verts.new((x0, y0, str_z_min))
        v1 = bm_str.verts.new((x1, y0, str_z_min))
        v2 = bm_str.verts.new((x1, y1, str_z_min))
        v3 = bm_str.verts.new((x0, y1, str_z_min))
        v4 = bm_str.verts.new((x0, y0, str_z_max))
        v5 = bm_str.verts.new((x1, y0, str_z_max))
        v6 = bm_str.verts.new((x1, y1, str_z_max))
        v7 = bm_str.verts.new((x0, y1, str_z_max))

        bm_str.faces.new([v0, v1, v2, v3])
        bm_str.faces.new([v7, v6, v5, v4])
        bm_str.faces.new([v0, v4, v5, v1])
        bm_str.faces.new([v1, v5, v6, v2])
        bm_str.faces.new([v2, v6, v7, v3])
        bm_str.faces.new([v3, v7, v4, v0])

    bmesh.ops.recalc_face_normals(bm_str, faces=bm_str.faces[:])
    mesh_str = bpy.data.meshes.new("Stretchers_Mesh")
    bm_str.to_mesh(mesh_str)
    bm_str.free()

    str_obj = bpy.data.objects.new("Stretchers", mesh_str)
    bpy.context.collection.objects.link(str_obj)
    str_obj.data.materials.append(mat_dark)

    bev_str = str_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_str.width = 0.0015
    bev_str.segments = 2
    objs_to_join.append(str_obj)

    # -------------------------------------------------------------
    # 5. Lower Shelf with Corner Notches (Dark Finish)
    # -------------------------------------------------------------
    bm_shelf = bmesh.new()
    shelf_z_top = 0.1575
    shelf_th = 0.015

    # 12-vertex profile for square board with corner notches
    verts_2d = [
        ( 0.162,  0.190),
        ( 0.162,  0.162),
        ( 0.190,  0.162),
        ( 0.190, -0.162),
        ( 0.162, -0.162),
        ( 0.162, -0.190),
        (-0.162, -0.190),
        (-0.162, -0.162),
        (-0.190, -0.162),
        (-0.190,  0.162),
        (-0.162,  0.162),
        (-0.162,  0.190),
    ]

    top_verts = [bm_shelf.verts.new((x, y, shelf_z_top)) for x, y in verts_2d]
    top_face = bm_shelf.faces.new(top_verts)
    bm_shelf.faces.ensure_lookup_table()

    res = bmesh.ops.extrude_face_region(bm_shelf, geom=[top_face])
    extruded_verts = [e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm_shelf, vec=(0, 0, -shelf_th), verts=extruded_verts)

    bmesh.ops.recalc_face_normals(bm_shelf, faces=bm_shelf.faces[:])
    mesh_shelf = bpy.data.meshes.new("LowerShelf_Mesh")
    bm_shelf.to_mesh(mesh_shelf)
    bm_shelf.free()

    shelf_obj = bpy.data.objects.new("LowerShelf", mesh_shelf)
    bpy.context.collection.objects.link(shelf_obj)
    shelf_obj.data.materials.append(mat_dark)

    bev_shelf = shelf_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_shelf.width = 0.002
    bev_shelf.segments = 2
    objs_to_join.append(shelf_obj)

    # -------------------------------------------------------------
    # 6. Apply Modifiers and Join into Single Cohesive Object
    # -------------------------------------------------------------
    for o in objs_to_join:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        for mod in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        o.select_set(False)

    bpy.context.view_layer.objects.active = objs_to_join[0]
    for o in objs_to_join:
        o.select_set(True)

    bpy.ops.object.join()
    final_table = bpy.context.active_object
    final_table.name = "SideTable"

    bpy.ops.object.shade_smooth()
    final_table.select_set(True)

create_side_table()
