import bpy
import bmesh

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def create_materials():
    wood_mat = bpy.data.materials.new(name="DarkWood")
    wood_mat.use_nodes = True
    bsdf = wood_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.04, 0.02, 0.012, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35

    metal_mat = bpy.data.materials.new(name="AgedBronze")
    metal_mat.use_nodes = True
    bsdf_m = metal_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.12, 0.09, 0.06, 1.0)
        bsdf_m.inputs['Metallic'].default_value = 0.9
        bsdf_m.inputs['Roughness'].default_value = 0.28

    return wood_mat, metal_mat

def build_cabinet_carcass(wood_mat):
    mesh = bpy.data.meshes.new("Cabinet_Carcass_Mesh")
    obj = bpy.data.objects.new("Cabinet_Carcass", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= 0.52
        v.co.y *= 0.42
        v.co.z *= 1.66
        v.co.z += 0.91

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    top_face = [f for f in bm.faces if f.normal.z > 0.9][0]

    res = bmesh.ops.extrude_face_region(bm, faces=[top_face])
    top_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, 0.025), verts=top_verts)
    bmesh.ops.scale(bm, vec=(1.035, 1.035, 1.0), verts=top_verts)

    top_face = [f for f in res['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9][0]
    res = bmesh.ops.extrude_face_region(bm, faces=[top_face])
    top_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, 0.035), verts=top_verts)
    bmesh.ops.scale(bm, vec=(1.04, 1.04, 1.0), verts=top_verts)

    top_face = [f for f in res['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9][0]
    res = bmesh.ops.extrude_face_region(bm, faces=[top_face])
    top_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, 0.015), verts=top_verts)

    bottom_face = [f for f in bm.faces if f.normal.z < -0.9][0]

    res = bmesh.ops.extrude_face_region(bm, faces=[bottom_face])
    bot_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, -0.02), verts=bot_verts)
    bmesh.ops.scale(bm, vec=(1.03, 1.03, 1.0), verts=bot_verts)

    bottom_face = [f for f in res['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z < -0.9][0]
    res = bmesh.ops.extrude_face_region(bm, faces=[bottom_face])
    bot_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, -0.06), verts=bot_verts)

    front_face = [f for f in bm.faces if f.normal.y > 0.9 and 0.2 < f.calc_center_median().z < 1.7][0]
    res_inset = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=0.045, depth=0.0)
    cavity_face = res_inset['faces'][0]

    res_ext = bmesh.ops.extrude_face_region(bm, faces=[cavity_face])
    cav_verts = [v for v in res_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, -0.04, 0), verts=cav_verts)

    side_faces = [f for f in bm.faces if abs(f.normal.x) > 0.9 and 0.2 < f.calc_center_median().z < 1.7]
    for sf in side_faces:
        res_s = bmesh.ops.inset_individual(bm, faces=[sf], thickness=0.04, depth=0.0)
        s_face = res_s['faces'][0]
        res_se = bmesh.ops.extrude_face_region(bm, faces=[s_face])
        s_verts = [v for v in res_se['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=-sf.normal * 0.012, verts=s_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(wood_mat)

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.0025
    bev.segments = 2
    bev.limit_method = 'ANGLE'

    return obj

def build_door(wood_mat):
    mesh = bpy.data.meshes.new("Cabinet_Door_Mesh")
    obj = bpy.data.objects.new("Cabinet_Door", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.422
        v.co.y *= 0.024
        v.co.z *= 1.56
        v.co.z += 0.905
        v.co.y += 0.200

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    front_face = [f for f in bm.faces if f.normal.y > 0.9][0]

    res1 = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=0.05, depth=0.0)
    panel_face1 = res1['faces'][0]

    res2 = bmesh.ops.extrude_face_region(bm, faces=[panel_face1])
    p_verts1 = [v for v in res2['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, -0.012, 0), verts=p_verts1)

    panel_face2 = [f for f in res2['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.y > 0.9][0]
    res3 = bmesh.ops.inset_individual(bm, faces=[panel_face2], thickness=0.025, depth=0.0)
    panel_face3 = res3['faces'][0]

    res4 = bmesh.ops.extrude_face_region(bm, faces=[panel_face3])
    p_verts2 = [v for v in res4['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0.006, 0), verts=p_verts2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(wood_mat)

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'

    return obj

def build_handle(metal_mat):
    mesh = bpy.data.meshes.new("Cabinet_Handle_Mesh")
    obj = bpy.data.objects.new("Cabinet_Handle", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * 0.012 + 0.165
        v.co.y = v.co.y * 0.012 + 0.240
        v.co.z = v.co.z * 0.18 + 0.905

    v_start1 = len(bm.verts)
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts[v_start1:]:
        v.co.x = v.co.x * 0.010 + 0.165
        v.co.y = v.co.y * 0.026 + 0.221
        v.co.z = v.co.z * 0.012 + 0.960

    v_start2 = len(bm.verts)
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts[v_start2:]:
        v.co.x = v.co.x * 0.010 + 0.165
        v.co.y = v.co.y * 0.026 + 0.221
        v.co.z = v.co.z * 0.012 + 0.850

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(metal_mat)

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.0015
    bev.segments = 2

    return obj

def build_shelves(wood_mat):
    mesh = bpy.data.meshes.new("Cabinet_Shelves_Mesh")
    obj = bpy.data.objects.new("Cabinet_Shelves", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    shelf_heights = [0.52, 0.90, 1.28]
    for z in shelf_heights:
        s_bm = bmesh.new()
        bmesh.ops.create_cube(s_bm, size=1.0)
        for v in s_bm.verts:
            v.co.x *= 0.43
            v.co.y = v.co.y * 0.34 - 0.01
            v.co.z = v.co.z * 0.018 + z

        for f in s_bm.faces:
            bm.faces.new([bm.verts.new(v.co) for v in f.verts])
        s_bm.free()

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(wood_mat)
    return obj

def main():
    clear_scene()
    wood_mat, metal_mat = create_materials()

    carcass = build_cabinet_carcass(wood_mat)
    door = build_door(wood_mat)
    handle = build_handle(metal_mat)
    shelves = build_shelves(wood_mat)

    door.parent = carcass
    handle.parent = door
    shelves.parent = carcass

    bpy.ops.object.select_all(action='DESELECT')
    carcass.select_set(True)
    bpy.context.view_layer.objects.active = carcass

if __name__ == "__main__":
    main()
