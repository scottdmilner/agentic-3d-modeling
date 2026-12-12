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

def create_tin_body(mat_body):
    """Construct main square tin body with rounded vertical edges, crimp seams, and structural ribs."""
    mesh = bpy.data.meshes.new("TinBodyMesh")
    bm = bmesh.new()

    sx, sy, sz = 1.0, 1.0, 1.15
    corner_rad = 0.16

    # Base cube scaled to tin dimensions
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, sz / 2.0), verts=bm.verts)

    # Softly round the four vertical edges
    vert_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > sz * 0.8
    ]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=corner_rad, segments=8, profile=0.5, affect='EDGES')

    # Add bisect cuts for horizontal seams, rims, and body ribs
    cut_heights = [0.045, 0.35, 0.40, 0.70, 0.75, 1.08]
    for z_cut in cut_heights:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z_cut), plane_no=(0, 0, 1))

    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # Recess top inner well to hold dark lid
    top_faces = [f for f in bm.faces if f.normal.z > 0.9 and f.calc_center_median().z > 1.1]
    if top_faces:
        res_inset = bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.06, use_even_offset=True)
        inset_face = res_inset['faces'][0]
        res_ext = bmesh.ops.extrude_face_region(bm, geom=[inset_face])
        ext_verts = [v for v in res_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -0.05), verts=ext_verts)

    # Expand bottom crimped seam outwards
    bm.faces.ensure_lookup_table()
    bottom_side_faces = [
        f for f in bm.faces
        if abs(f.normal.z) < 0.2 and f.calc_center_median().z < 0.044
    ]
    for f in bottom_side_faces:
        for v in f.verts:
            if v.co.z < 0.044:
                n_xy = Vector((v.co.x, v.co.y, 0)).normalized()
                v.co += n_xy * 0.012

    # Expand top rolled rim outwards
    top_side_faces = [
        f for f in bm.faces
        if abs(f.normal.z) < 0.2 and 1.081 < f.calc_center_median().z < 1.149
    ]
    for f in top_side_faces:
        for v in f.verts:
            n_xy = Vector((v.co.x, v.co.y, 0)).normalized()
            v.co += n_xy * 0.010

    # Indent mid-body rib bands slightly inward for tin structure
    rib_verts = [
        v for v in bm.verts
        if (0.351 < v.co.z < 0.399) or (0.701 < v.co.z < 0.749)
    ]
    for v in rib_verts:
        n_xy = Vector((v.co.x, v.co.y, 0)).normalized()
        v.co -= n_xy * 0.012

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinBody", mesh)
    obj.data.materials.append(mat_body)
    return obj

def create_recessed_lid(mat_lid):
    """Construct the recessed dark metallic lid inside top opening with stamped details."""
    mesh = bpy.data.meshes.new("TinLidMesh")
    bm = bmesh.new()

    sx, sy, sz = 0.86, 0.86, 0.035
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 1.09), verts=bm.verts)

    # Bevel vertical edges
    vert_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > sz * 0.8
    ]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=0.13, segments=8, profile=0.5, affect='EDGES')

    # Add stamped stepped concentric rings on top lid face
    bm.faces.ensure_lookup_table()
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        res1 = bmesh.ops.inset_individual(bm, faces=[top_faces[0]], thickness=0.04, use_even_offset=True)
        f_in1 = res1['faces'][0]
        res_ex1 = bmesh.ops.extrude_face_region(bm, geom=[f_in1])
        v_ex1 = [v for v in res_ex1['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -0.008), verts=v_ex1)

        f_floor = [f for f in res_ex1['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
        if f_floor:
            res2 = bmesh.ops.inset_individual(bm, faces=f_floor, thickness=0.05, use_even_offset=True)
            f_in2 = res2['faces'][0]
            res_ex2 = bmesh.ops.extrude_face_region(bm, geom=[f_in2])
            v_ex2 = [v for v in res_ex2['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, 0, 0.005), verts=v_ex2)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinLid", mesh)
    obj.data.materials.append(mat_lid)
    return obj

def create_pull_tab(mat_silver):
    """Construct silver metallic pull ring and attachment rivet on lid."""
    mesh = bpy.data.meshes.new("PullTabMesh")
    bm = bmesh.new()

    # Center attachment rivet
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.025, radius2=0.022, depth=0.012,
        matrix=Matrix.Translation((0, -0.12, 1.102))
    )

    # Pull tab attachment tongue
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.06, 1.103))
    )
    bmesh.ops.scale(bm, vec=(0.08, 0.12, 0.006), verts=tongue['verts'])

    # Circular ring pull tab
    ring_center = Vector((0, 0.08, 1.104))
    r_outer = 0.12
    r_inner = 0.065
    n_seg = 24
    thickness = 0.006

    ring_verts_top_out = []
    ring_verts_top_in = []
    ring_verts_bot_out = []
    ring_verts_bot_in = []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        vo_x = ring_center.x + r_outer * cos_a
        vo_y = ring_center.y + r_outer * sin_a
        vi_x = ring_center.x + r_inner * cos_a
        vi_y = ring_center.y + r_inner * sin_a

        vto = bm.verts.new((vo_x, vo_y, ring_center.z + thickness / 2.0))
        vti = bm.verts.new((vi_x, vi_y, ring_center.z + thickness / 2.0))
        vbo = bm.verts.new((vo_x, vo_y, ring_center.z - thickness / 2.0))
        vbi = bm.verts.new((vi_x, vi_y, ring_center.z - thickness / 2.0))

        ring_verts_top_out.append(vto)
        ring_verts_top_in.append(vti)
        ring_verts_bot_out.append(vbo)
        ring_verts_bot_in.append(vbi)

    bm.verts.ensure_lookup_table()

    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        bm.faces.new([ring_verts_top_out[i], ring_verts_top_out[nxt], ring_verts_top_in[nxt], ring_verts_top_in[i]])
        bm.faces.new([ring_verts_bot_out[nxt], ring_verts_bot_out[i], ring_verts_bot_in[i], ring_verts_bot_in[nxt]])
        bm.faces.new([ring_verts_bot_out[i], ring_verts_bot_out[nxt], ring_verts_top_out[nxt], ring_verts_top_out[i]])
        bm.faces.new([ring_verts_top_in[i], ring_verts_top_in[nxt], ring_verts_bot_in[nxt], ring_verts_bot_in[i]])

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("PullTab", mesh)
    obj.data.materials.append(mat_silver)
    return obj

def setup_camera_and_lighting():
    """Position camera for elevated three-quarter view with 3-point studio lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    # Elevated three-quarter camera setup
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.75))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key light (warm studio key)
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 280
    key_data.size = 1.5
    key_data.color = (1.0, 0.95, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.5, -1.8, 3.0)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    # Fill light (cool fill)
    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 90
    fill_data.size = 2.0
    fill_data.color = (0.88, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.5, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim light (highlight metallic edges)
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 220
    rim_data.spot_size = math.radians(45)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.5, 2.2, 2.5)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    # Create metallic materials
    mat_body = create_material("WarmBrownMetal", (0.38, 0.18, 0.07, 1.0), metallic=0.88, roughness=0.30)
    mat_lid = create_material("DarkLidMetal", (0.07, 0.07, 0.08, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.75, 0.75, 0.78, 1.0), metallic=0.95, roughness=0.18)

    # Construct sub-components
    body_obj = create_tin_body(mat_body)
    lid_obj = create_recessed_lid(mat_lid)
    tab_obj = create_pull_tab(mat_silver)

    col = bpy.context.scene.collection
    col.objects.link(body_obj)
    col.objects.link(lid_obj)
    col.objects.link(tab_obj)

    # Join into a single unified tin can object
    bpy.ops.object.select_all(action='DESELECT')
    body_obj.select_set(True)
    lid_obj.select_set(True)
    tab_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    final_obj = body_obj
    final_obj.name = "SquareTinCan"

    # Smooth shading
    for poly in final_obj.data.polygons:
        poly.use_smooth = True

    # Crisp metallic bevel modifier
    bevel_mod = final_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Setup camera and lights
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()