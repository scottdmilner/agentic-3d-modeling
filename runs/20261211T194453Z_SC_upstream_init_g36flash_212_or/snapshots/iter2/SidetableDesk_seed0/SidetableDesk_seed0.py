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
    # Rich warm wood top material
    wood_mat = bpy.data.materials.new(name="Wood_Top")
    wood_mat.use_nodes = True
    bsdf_wood = wood_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_wood:
        bsdf_wood.inputs["Base Color"].default_value = (0.15, 0.06, 0.018, 1.0)
        bsdf_wood.inputs["Roughness"].default_value = 0.35

    # Satin dark charcoal material for legs and shelf
    dark_mat = bpy.data.materials.new(name="Dark_Frame")
    dark_mat.use_nodes = True
    bsdf_dark = dark_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs["Base Color"].default_value = (0.015, 0.015, 0.018, 1.0)
        bsdf_dark.inputs["Roughness"].default_value = 0.50

    return wood_mat, dark_mat

def build_side_table():
    clear_scene()
    wood_mat, dark_mat = create_materials()

    bm = bmesh.new()

    # Material indices: 0 = Wood Top, 1 = Dark Frame/Legs/Shelf
    MAT_WOOD = 0
    MAT_DARK = 1

    # Key dimensions
    table_height = 0.54
    top_thickness = 0.024
    top_width = 0.48
    top_bevel_r = 0.012

    apron_height = 0.045
    apron_thick = 0.015

    leg_top_z = table_height - top_thickness
    leg_bot_z = 0.0
    leg_top_span = 0.175  # half distance from center
    leg_bot_span = 0.225  # angled outwards at base
    leg_top_w = 0.026
    leg_bot_w = 0.016

    shelf_z_bot = 0.12
    shelf_thickness = 0.018
    shelf_half_w = 0.205
    shelf_corner_cut = 0.028

    # ----------------------------------------------------
    # 1. TABLETOP (Wood Tone)
    # ----------------------------------------------------
    hw = top_width / 2.0 - top_bevel_r
    segments = 4
    corners = [(hw, hw), (-hw, hw), (-hw, -hw), (hw, -hw)]
    top_2d = []
    for i, (cx, cy) in enumerate(corners):
        start_angle = i * (math.pi / 2.0)
        for s in range(segments + 1):
            angle = start_angle + (s / segments) * (math.pi / 2.0)
            x = cx + math.cos(angle) * top_bevel_r
            y = cy + math.sin(angle) * top_bevel_r
            top_2d.append((x, y))

    # Remove duplicates
    cleaned_2d = []
    for p in top_2d:
        if not cleaned_2d or (Vector(p) - Vector(cleaned_2d[-1])).length > 1e-5:
            cleaned_2d.append(p)

    bot_verts = [bm.verts.new((p[0], p[1], leg_top_z)) for p in cleaned_2d]
    f_bot = bm.faces.new(bot_verts)
    f_bot.material_index = MAT_WOOD

    res = bmesh.ops.extrude_face_region(bm, geom=[f_bot])
    top_verts = [e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, top_thickness), verts=top_verts)

    for elem in res['geom']:
        if isinstance(elem, bmesh.types.BMFace):
            elem.material_index = MAT_WOOD

    # ----------------------------------------------------
    # 2. FOUR ANGLED LEGS (Dark Material)
    # ----------------------------------------------------
    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for sx, sy in signs:
        t_center = Vector((sx * leg_top_span, sy * leg_top_span, leg_top_z))
        b_center = Vector((sx * leg_bot_span, sy * leg_bot_span, leg_bot_z))

        v_b = []
        v_t = []

        for dx, dy in [(1, 1), (-1, 1), (-1, -1), (1, -1)]:
            v_b.append(bm.verts.new((
                b_center.x + dx * (leg_bot_w / 2.0),
                b_center.y + dy * (leg_bot_w / 2.0),
                b_center.z
            )))
            v_t.append(bm.verts.new((
                t_center.x + dx * (leg_top_w / 2.0),
                t_center.y + dy * (leg_top_w / 2.0),
                t_center.z
            )))

        fb = bm.faces.new(v_b)
        ft = bm.faces.new(reversed(v_t))
        fs1 = bm.faces.new([v_b[0], v_b[1], v_t[1], v_t[0]])
        fs2 = bm.faces.new([v_b[1], v_b[2], v_t[2], v_t[1]])
        fs3 = bm.faces.new([v_b[2], v_b[3], v_t[3], v_t[2]])
        fs4 = bm.faces.new([v_b[3], v_b[0], v_t[0], v_t[3]])

        for f in [fb, ft, fs1, fs2, fs3, fs4]:
            f.material_index = MAT_DARK

    # ----------------------------------------------------
    # 3. APRON FRAME (Dark Material)
    # ----------------------------------------------------
    apron_top_z = leg_top_z
    apron_bot_z = leg_top_z - apron_height

    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]

        p1 = Vector((sx1 * leg_top_span, sy1 * leg_top_span, 0))
        p2 = Vector((sx2 * leg_top_span, sy2 * leg_top_span, 0))

        side_dir = (p2 - p1).normalized()
        inward_dir = Vector((-side_dir.y, side_dir.x, 0))
        if inward_dir.dot(p1) > 0:
            inward_dir = -inward_dir

        offset = leg_top_w * 0.4
        p1_out = p1 + side_dir * offset
        p2_out = p2 - side_dir * offset
        p1_in = p1_out + inward_dir * apron_thick
        p2_in = p2_out + inward_dir * apron_thick

        v1 = bm.verts.new((p1_out.x, p1_out.y, apron_bot_z))
        v2 = bm.verts.new((p2_out.x, p2_out.y, apron_bot_z))
        v3 = bm.verts.new((p2_in.x, p2_in.y, apron_bot_z))
        v4 = bm.verts.new((p1_in.x, p1_in.y, apron_bot_z))

        v5 = bm.verts.new((p1_out.x, p1_out.y, apron_top_z))
        v6 = bm.verts.new((p2_out.x, p2_out.y, apron_top_z))
        v7 = bm.verts.new((p2_in.x, p2_in.y, apron_top_z))
        v8 = bm.verts.new((p1_in.x, p1_in.y, apron_top_z))

        faces = [
            bm.faces.new([v1, v2, v3, v4]),
            bm.faces.new([v8, v7, v6, v5]),
            bm.faces.new([v1, v5, v6, v2]),
            bm.faces.new([v2, v6, v7, v3]),
            bm.faces.new([v3, v7, v8, v4]),
            bm.faces.new([v4, v8, v5, v1]),
        ]
        for f in faces:
            f.material_index = MAT_DARK

    # ----------------------------------------------------
    # 4. LOWER SHELF (Dark Material)
    # ----------------------------------------------------
    shw = shelf_half_w
    scut = shelf_corner_cut
    shelf_poly_2d = [
        (shw - scut, shw),
        (-shw + scut, shw),
        (-shw, shw - scut),
        (-shw, -shw + scut),
        (-shw + scut, -shw),
        (shw - scut, -shw),
        (shw, -shw + scut),
        (shw, shw - scut)
    ]

    s_bot_verts = [bm.verts.new((p[0], p[1], shelf_z_bot)) for p in shelf_poly_2d]
    f_shelf_bot = bm.faces.new(s_bot_verts)
    f_shelf_bot.material_index = MAT_DARK

    res_shelf = bmesh.ops.extrude_face_region(bm, geom=[f_shelf_bot])
    s_top_verts = [e for e in res_shelf['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, shelf_thickness), verts=s_top_verts)

    for elem in res_shelf['geom']:
        if isinstance(elem, bmesh.types.BMFace):
            elem.material_index = MAT_DARK

    # Clean mesh up
    bm.normal_update()

    mesh = bpy.data.meshes.new("SideTableMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SideTable", mesh)
    bpy.context.collection.objects.link(obj)

    # Assign materials in exact order of material indices
    obj.data.materials.append(wood_mat)  # index 0
    obj.data.materials.append(dark_mat)  # index 1

    # Bevel modifier for smooth realistic edges
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

    obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

build_side_table()