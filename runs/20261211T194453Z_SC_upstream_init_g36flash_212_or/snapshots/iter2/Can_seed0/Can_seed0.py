import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Remove default objects and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam, do_unlink=True)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light, do_unlink=True)

def create_material(name, color, metallic=0.9, roughness=0.25):
    """Create a metallic material using Principled BSDF."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def create_square_tin():
    """Construct complete square tin can centered at origin."""
    # Materials
    mat_body = create_material("WarmBrownMetal", (0.30, 0.13, 0.04, 1.0), metallic=0.85, roughness=0.25)
    mat_lid = create_material("DarkLidMetal", (0.04, 0.04, 0.05, 1.0), metallic=0.92, roughness=0.20)
    mat_silver = create_material("SilverMetal", (0.80, 0.80, 0.82, 1.0), metallic=0.95, roughness=0.15)

    width, length, height = 0.8, 0.8, 0.8
    corner_rad = 0.14

    # 1. Main Tin Body (centered at origin)
    bm_body = bmesh.new()
    bmesh.ops.create_cube(bm_body, size=1.0)
    bmesh.ops.scale(bm_body, vec=(width, length, height), verts=bm_body.verts)

    # Round vertical edges
    vert_edges = [
        e for e in bm_body.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > height * 0.8
    ]
    bmesh.ops.bevel(bm_body, geom=vert_edges, offset=corner_rad, segments=8, profile=0.5, affect='EDGES')

    # Recess top face
    bm_body.faces.ensure_lookup_table()
    top_faces = [f for f in bm_body.faces if f.normal.z > 0.8]
    res_inset = bmesh.ops.inset_individual(bm_body, faces=top_faces, thickness=0.035, use_even_offset=True)
    inset_face = res_inset['faces'][0]

    res_ext = bmesh.ops.extrude_face_region(bm_body, geom=[inset_face])
    ext_verts = [v for v in res_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm_body, vec=(0, 0, -0.025), verts=ext_verts)

    mesh_body = bpy.data.meshes.new("TinBodyMesh")
    bm_body.to_mesh(mesh_body)
    bm_body.free()

    obj_body = bpy.data.objects.new("TinBody", mesh_body)
    obj_body.data.materials.append(mat_body)

    # 2. Recessed Dark Lid Surface
    bm_lid = bmesh.new()
    lid_w, lid_l = width - 0.07, length - 0.07
    lid_h = 0.02
    lid_z = (height / 2.0) - 0.02

    bmesh.ops.create_cube(bm_lid, size=1.0)
    bmesh.ops.scale(bm_lid, vec=(lid_w, lid_l, lid_h), verts=bm_lid.verts)
    bmesh.ops.translate(bm_lid, vec=(0, 0, lid_z), verts=bm_lid.verts)

    vert_edges_lid = [
        e for e in bm_lid.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > lid_h * 0.8
    ]
    bmesh.ops.bevel(bm_lid, geom=vert_edges_lid, offset=corner_rad - 0.03, segments=6, profile=0.5, affect='EDGES')

    # Stamped lid concentric inner pattern
    bm_lid.faces.ensure_lookup_table()
    top_lid_faces = [f for f in bm_lid.faces if f.normal.z > 0.8]
    if top_lid_faces:
        r1 = bmesh.ops.inset_individual(bm_lid, faces=top_lid_faces, thickness=0.04, use_even_offset=True)
        if r1['faces']:
            f1 = r1['faces'][0]
            r1_ext = bmesh.ops.extrude_face_region(bm_lid, geom=[f1])
            v1_ext = [v for v in r1_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm_lid, vec=(0, 0, -0.004), verts=v1_ext)

    mesh_lid = bpy.data.meshes.new("TinLidMesh")
    bm_lid.to_mesh(mesh_lid)
    bm_lid.free()

    obj_lid = bpy.data.objects.new("TinLid", mesh_lid)
    obj_lid.data.materials.append(mat_lid)

    # 3. Metallic Pull Tab
    bm_tab = bmesh.new()
    tab_z = lid_z + lid_h / 2.0 + 0.003

    # Attachment rivet
    bmesh.ops.create_cone(
        bm_tab, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.025, radius2=0.02, depth=0.008,
        matrix=Matrix.Translation((0, -0.12, tab_z + 0.004))
    )

    # Stem connector
    stem = bmesh.ops.create_cube(bm_tab, size=1.0, matrix=Matrix.Translation((0, -0.04, tab_z + 0.004)))
    bmesh.ops.scale(bm_tab, vec=(0.06, 0.12, 0.006), verts=stem['verts'])

    # Pull ring handle
    ring_center = Vector((0, 0.06, tab_z + 0.004))
    r_outer, r_inner = 0.10, 0.055
    n_seg = 20
    thick = 0.006

    v_top_o, v_top_i, v_bot_o, v_bot_i = [], [], [], []
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(a), math.sin(a)
        v_top_o.append(bm_tab.verts.new((ring_center.x + r_outer * ca, ring_center.y + r_outer * sa, ring_center.z + thick / 2.0)))
        v_top_i.append(bm_tab.verts.new((ring_center.x + r_inner * ca, ring_center.y + r_inner * sa, ring_center.z + thick / 2.0)))
        v_bot_o.append(bm_tab.verts.new((ring_center.x + r_outer * ca, ring_center.y + r_outer * sa, ring_center.z - thick / 2.0)))
        v_bot_i.append(bm_tab.verts.new((ring_center.x + r_inner * ca, ring_center.y + r_inner * sa, ring_center.z - thick / 2.0)))

    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        bm_tab.faces.new([v_top_o[i], v_top_o[nxt], v_top_i[nxt], v_top_i[i]])
        bm_tab.faces.new([v_bot_o[nxt], v_bot_o[i], v_bot_i[i], v_bot_i[nxt]])
        bm_tab.faces.new([v_bot_o[i], v_bot_o[nxt], v_top_o[nxt], v_top_o[i]])
        bm_tab.faces.new([v_top_i[i], v_top_i[nxt], v_bot_i[nxt], v_bot_i[i]])

    mesh_tab = bpy.data.meshes.new("PullTabMesh")
    bm_tab.to_mesh(mesh_tab)
    bm_tab.free()

    obj_tab = bpy.data.objects.new("PullTab", mesh_tab)
    obj_tab.data.materials.append(mat_silver)

    col = bpy.context.scene.collection
    for o in [obj_body, obj_lid, obj_tab]:
        col.objects.link(o)

    for obj in [obj_body, obj_lid, obj_tab]:
        for p in obj.data.polygons:
            p.use_smooth = True
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = 0.004
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)

    # Join into single final object
    bpy.ops.object.select_all(action='DESELECT')
    obj_body.select_set(True)
    obj_lid.select_set(True)
    obj_tab.select_set(True)
    bpy.context.view_layer.objects.active = obj_body
    bpy.ops.object.join()

    final_obj = obj_body
    final_obj.name = "SquareTinCan"
    return final_obj

def setup_camera_and_lighting():
    target_pos = Vector((0.0, 0.0, 0.0))

    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((1.7, -1.7, 1.4))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Studio 3-point lighting setup
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 220
    key_data.size = 2.0
    key_data.color = (1.0, 0.95, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.0, -1.5, 2.5)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 90
    fill_data.size = 2.5
    fill_data.color = (0.88, 0.94, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.0, -1.2, 1.8)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 160
    rim_data.spot_size = math.radians(50)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.5, 1.8, 2.2)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()
    create_square_tin()
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()