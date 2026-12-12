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

def create_material(name, color, metallic=0.9, roughness=0.3):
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
    """Construct complete square tin can with body, recessed dark lid, and pull tab."""
    # Materials
    mat_body = create_material("WarmBrownMetal", (0.42, 0.20, 0.08, 1.0), metallic=0.88, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.07, 0.07, 0.09, 1.0), metallic=0.92, roughness=0.20)
    mat_silver = create_material("SilverMetal", (0.78, 0.78, 0.80, 1.0), metallic=0.95, roughness=0.15)

    # 1. Main Tin Body
    bm_body = bmesh.new()
    width, length, height = 1.0, 1.0, 1.05
    corner_rad = 0.18

    # Base cube scaled to tin dimensions
    bmesh.ops.create_cube(bm_body, size=1.0)
    bmesh.ops.scale(bm_body, vec=(width, length, height), verts=bm_body.verts)
    bmesh.ops.translate(bm_body, vec=(0, 0, height / 2.0), verts=bm_body.verts)

    # Round vertical edges
    vert_edges = [
        e for e in bm_body.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > height * 0.8
    ]
    bmesh.ops.bevel(bm_body, geom=vert_edges, offset=corner_rad, segments=8, profile=0.5, affect='EDGES')

    # Top inset rim to hold recessed lid
    bm_body.faces.ensure_lookup_table()
    top_faces = [f for f in bm_body.faces if f.normal.z > 0.9]
    res_inset = bmesh.ops.inset_individual(bm_body, faces=top_faces, thickness=0.06, use_even_offset=True)
    inset_face = res_inset['faces'][0]

    # Recess interior well
    res_ext = bmesh.ops.extrude_face_region(bm_body, geom=[inset_face])
    ext_verts = [v for v in res_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm_body, vec=(0, 0, -0.07), verts=ext_verts)

    mesh_body = bpy.data.meshes.new("TinBodyMesh")
    bm_body.to_mesh(mesh_body)
    bm_body.free()

    obj_body = bpy.data.objects.new("TinBody", mesh_body)
    obj_body.data.materials.append(mat_body)

    # 2. Recessed Dark Lid Surface
    bm_lid = bmesh.new()
    lid_w, lid_l, lid_h = width - 0.11, length - 0.11, 0.03
    lid_z = height - 0.065

    bmesh.ops.create_cube(bm_lid, size=1.0)
    bmesh.ops.scale(bm_lid, vec=(lid_w, lid_l, lid_h), verts=bm_lid.verts)
    bmesh.ops.translate(bm_lid, vec=(0, 0, lid_z), verts=bm_lid.verts)

    vert_edges_lid = [
        e for e in bm_lid.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > lid_h * 0.8
    ]
    bmesh.ops.bevel(bm_lid, geom=vert_edges_lid, offset=corner_rad - 0.05, segments=8, profile=0.5, affect='EDGES')

    # Stamped lid concentric inner panel
    bm_lid.faces.ensure_lookup_table()
    top_lid_faces = [f for f in bm_lid.faces if f.normal.z > 0.9]
    if top_lid_faces:
        r1 = bmesh.ops.inset_individual(bm_lid, faces=top_lid_faces, thickness=0.04, use_even_offset=True)
        f1 = r1['faces'][0]
        r1_ext = bmesh.ops.extrude_face_region(bm_lid, geom=[f1])
        v1_ext = [v for v in r1_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm_lid, vec=(0, 0, -0.005), verts=v1_ext)

        f1_top = [f for f in r1_ext['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
        if f1_top:
            r2 = bmesh.ops.inset_individual(bm_lid, faces=f1_top, thickness=0.04, use_even_offset=True)
            f2 = r2['faces'][0]
            r2_ext = bmesh.ops.extrude_face_region(bm_lid, geom=[f2])
            v2_ext = [v for v in r2_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm_lid, vec=(0, 0, 0.004), verts=v2_ext)

    mesh_lid = bpy.data.meshes.new("TinLidMesh")
    bm_lid.to_mesh(mesh_lid)
    bm_lid.free()

    obj_lid = bpy.data.objects.new("TinLid", mesh_lid)
    obj_lid.data.materials.append(mat_lid)

    # 3. Metallic Pull Tab
    bm_tab = bmesh.new()
    tab_z = lid_z + lid_h / 2.0 + 0.002

    # Attachment rivet
    bmesh.ops.create_cone(
        bm_tab, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.03, radius2=0.025, depth=0.012,
        matrix=Matrix.Translation((0, -0.15, tab_z + 0.006))
    )

    # Connector plate
    plate = bmesh.ops.create_cube(bm_tab, size=1.0, matrix=Matrix.Translation((0, -0.04, tab_z + 0.006)))
    bmesh.ops.scale(bm_tab, vec=(0.09, 0.16, 0.008), verts=plate['verts'])

    # Ring pull handle
    ring_center = Vector((0, 0.08, tab_z + 0.006))
    r_outer, r_inner = 0.13, 0.075
    n_seg = 24
    thickness = 0.008

    v_top_o, v_top_i, v_bot_o, v_bot_i = [], [], [], []
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(a), math.sin(a)
        v_top_o.append(bm_tab.verts.new((ring_center.x + r_outer * ca, ring_center.y + r_outer * sa, ring_center.z + thickness / 2.0)))
        v_top_i.append(bm_tab.verts.new((ring_center.x + r_inner * ca, ring_center.y + r_inner * sa, ring_center.z + thickness / 2.0)))
        v_bot_o.append(bm_tab.verts.new((ring_center.x + r_outer * ca, ring_center.y + r_outer * sa, ring_center.z - thickness / 2.0)))
        v_bot_i.append(bm_tab.verts.new((ring_center.x + r_inner * ca, ring_center.y + r_inner * sa, ring_center.z - thickness / 2.0)))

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

    # Link objects to collection
    col = bpy.context.scene.collection
    col.objects.link(obj_body)
    col.objects.link(obj_lid)
    col.objects.link(obj_tab)

    # Apply smooth shading and subtle bevel modifier to each sub-component
    for obj in [obj_body, obj_lid, obj_tab]:
        for p in obj.data.polygons:
            p.use_smooth = True
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = 0.005
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)

    # Join into single final mesh object preserving materials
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
    """Position camera elevated at 3/4 view to showcase top recessed lid and body."""
    target_pos = Vector((0.0, 0.0, 0.50))

    # Camera elevated to clearly show the top recessed lid
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 2.3))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # 3-Point Studio Lighting
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 320
    key_data.size = 2.0
    key_data.color = (1.0, 0.95, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.6, -2.0, 3.6)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 130
    fill_data.size = 2.5
    fill_data.color = (0.86, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.5, -1.8, 2.5)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 260
    rim_data.spot_size = math.radians(50)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.8, 2.5, 3.2)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()
    create_square_tin()
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()