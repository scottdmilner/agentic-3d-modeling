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
    """Construct square tin body with rounded corners, recessed top cavity, and body ribs."""
    mesh = bpy.data.meshes.new("TinBodyMesh")
    bm = bmesh.new()

    sx, sy, sz = 1.0, 1.0, 1.15
    corner_rad = 0.16

    # Base cube scaled to tin dimensions, resting on z=0
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, sz / 2.0), verts=bm.verts)

    # Softly round the vertical edges
    vert_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > sz * 0.8
    ]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=corner_rad, segments=6, profile=0.5, affect='EDGES')

    # Bisect cuts for horizontal features (rims, seams, ribs)
    cut_heights = [0.03, 0.06, 0.38, 0.43, 0.72, 0.77, 1.09]
    for z_cut in cut_heights:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z_cut), plane_no=(0, 0, 1))

    bm.normal_update()
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # Recess top face downward to create the top lip rim and well
    top_faces = [f for f in bm.faces if f.normal.z > 0.9 and f.calc_center_median().z > 1.14]
    if top_faces:
        res_inset = bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.07, use_even_offset=True)
        f_in = res_inset['faces'][0]
        res_ext = bmesh.ops.extrude_face_region(bm, geom=[f_in])
        v_ext = [v for v in res_ext['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -0.07), verts=v_ext)

        bm.faces.ensure_lookup_table()
        floor_faces = [f for f in res_ext['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
        if floor_faces:
            bmesh.ops.inset_individual(bm, faces=floor_faces, thickness=0.02, use_even_offset=True)

    # Use true topological vertex normals to shape bottom seam, top rim, and body ribs
    bm.normal_update()
    for v in bm.verts:
        # Bottom seam expansion
        if 0.001 < v.co.z < 0.059:
            n_xy = Vector((v.normal.x, v.normal.y, 0.0))
            if n_xy.length > 0.001:
                v.co += n_xy.normalized() * 0.012

        # Outer top rolled rim offset (skip inner cavity verts)
        elif 1.091 < v.co.z < 1.149 and abs(v.normal.z) < 0.2 and Vector((v.co.x, v.co.y)).length > 0.35:
            n_xy = Vector((v.normal.x, v.normal.y, 0.0))
            if n_xy.length > 0.001:
                v.co += n_xy.normalized() * 0.008

        # Structural body rib indents
        elif (0.381 < v.co.z < 0.429) or (0.721 < v.co.z < 0.769):
            n_xy = Vector((v.normal.x, v.normal.y, 0.0))
            if n_xy.length > 0.001:
                v.co -= n_xy.normalized() * 0.010

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinBody", mesh)
    obj.data.materials.append(mat_body)
    return obj

def create_recessed_lid(mat_lid):
    """Construct the recessed dark metallic lid with stepped concentric ring details."""
    mesh = bpy.data.meshes.new("TinLidMesh")
    bm = bmesh.new()

    sx, sy, sz = 0.84, 0.84, 0.018
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 1.085), verts=bm.verts)

    # Bevel vertical edges to match inner corner radius
    vert_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > sz * 0.8
    ]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=0.13, segments=6, profile=0.5, affect='EDGES')

    bm.normal_update()
    bm.faces.ensure_lookup_table()

    # Create stamped stepped concentric ring details on lid surface
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        # Outer recessed channel
        res1 = bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.03, use_even_offset=True)
        f_in1 = res1['faces'][0]
        res_ex1 = bmesh.ops.extrude_face_region(bm, geom=[f_in1])
        v_ex1 = [v for v in res_ex1['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -0.004), verts=v_ex1)

        # Inner raised central panel
        bm.faces.ensure_lookup_table()
        f_floor1 = [f for f in res_ex1['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
        if f_floor1:
            res2 = bmesh.ops.inset_individual(bm, faces=f_floor1, thickness=0.03, use_even_offset=True)
            f_in2 = res2['faces'][0]
            res_ex2 = bmesh.ops.extrude_face_region(bm, geom=[f_in2])
            v_ex2 = [v for v in res_ex2['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, 0, 0.003), verts=v_ex2)

            # Center debossed stamped ring
            bm.faces.ensure_lookup_table()
            f_floor2 = [f for f in res_ex2['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
            if f_floor2:
                res3 = bmesh.ops.inset_individual(bm, faces=f_floor2, thickness=0.05, use_even_offset=True)
                f_in3 = res3['faces'][0]
                res_ex3 = bmesh.ops.extrude_face_region(bm, geom=[f_in3])
                v_ex3 = [v for v in res_ex3['geom'] if isinstance(v, bmesh.types.BMVert)]
                bmesh.ops.translate(bm, vec=(0, 0, -0.002), verts=v_ex3)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinLid", mesh)
    obj.data.materials.append(mat_lid)
    return obj

def create_pull_tab(mat_silver):
    """Construct silver metallic pull ring and attachment rivet on lid."""
    mesh = bpy.data.meshes.new("PullTabMesh")
    bm = bmesh.new()

    # Rivet head
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.020, depth=0.010,
        matrix=Matrix.Translation((0, -0.20, 1.092))
    )

    # Attachment tongue
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.11, 1.093))
    )
    bmesh.ops.scale(bm, vec=(0.07, 0.14, 0.005), verts=tongue['verts'])

    # Ring pull tilted slightly for realistic placement
    ring_center = Vector((0, 0.06, 1.097))
    tilt_angle = math.radians(8)
    rot_m = Matrix.Rotation(tilt_angle, 4, 'X')

    r_outer = 0.105
    r_inner = 0.060
    n_seg = 24
    thickness = 0.005

    ring_verts_top_out = []
    ring_verts_top_in = []
    ring_verts_bot_out = []
    ring_verts_bot_in = []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        p_to = Vector((r_outer * cos_a, r_outer * sin_a, thickness / 2.0))
        p_ti = Vector((r_inner * cos_a, r_inner * sin_a, thickness / 2.0))
        p_bo = Vector((r_outer * cos_a, r_outer * sin_a, -thickness / 2.0))
        p_bi = Vector((r_inner * cos_a, r_inner * sin_a, -thickness / 2.0))

        vto = bm.verts.new(ring_center + rot_m @ p_to)
        vti = bm.verts.new(ring_center + rot_m @ p_ti)
        vbo = bm.verts.new(ring_center + rot_m @ p_bo)
        vbi = bm.verts.new(ring_center + rot_m @ p_bi)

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

    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.8))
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

    # Materials
    mat_body = create_material("WarmBrownMetal", (0.42, 0.20, 0.08, 1.0), metallic=0.88, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.08, 0.08, 0.10, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.78, 0.78, 0.80, 1.0), metallic=0.95, roughness=0.18)

    # Sub-components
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
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
