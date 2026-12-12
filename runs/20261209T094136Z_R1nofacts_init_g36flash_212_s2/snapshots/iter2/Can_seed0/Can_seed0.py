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

def create_square_tin(mat_body, mat_lid, mat_silver):
    """
    Construct a single continuous 3D model of a square tin can.
    Features rounded vertical edges, indented structural ribs, a rolled top rim,
    a deeply recessed lid well with stamped concentric details, and a silver pull tab.
    """
    mesh = bpy.data.meshes.new("SquareTinMesh")
    bm = bmesh.new()

    sx, sy, sz = 1.0, 1.0, 1.15
    corner_rad = 0.16

    # 1. Base cube scaled to tin dimensions
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, sz / 2.0), verts=bm.verts)

    # 2. Softly round the four vertical edges
    vert_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > sz * 0.8
    ]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=corner_rad, segments=8, profile=0.5, affect='EDGES')

    # 3. Horizontal bisect cuts for ribbing and crimped seams
    cuts = [0.04, 0.08, 0.36, 0.42, 0.72, 0.78, 1.08]
    for z_cut in cuts:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z_cut), plane_no=(0, 0, 1))

    # 4. Proportional outer vertex scaling for structural ribbing and seam flares
    for v in bm.verts:
        z = v.co.z
        if z <= 0.04:
            # Bottom crimped seam flare
            v.co.x *= 1.016
            v.co.y *= 1.016
        elif 0.36 <= z <= 0.42:
            # Lower indented rib channel
            v.co.x *= 0.982
            v.co.y *= 0.982
        elif 0.72 <= z <= 0.78:
            # Upper indented rib channel
            v.co.x *= 0.982
            v.co.y *= 0.982
        elif z >= 1.08:
            # Top rolled rim exterior flare
            v.co.x *= 1.014
            v.co.y *= 1.014

    # Assign default exterior material index (0)
    for f in bm.faces:
        f.material_index = 0

    # 5. Clean single top face for rim insetting & recessed lid creation
    bm.faces.ensure_lookup_table()
    top_faces = [f for f in bm.faces if f.normal.z > 0.95 and f.calc_center_median().z > 1.05]
    if len(top_faces) > 1:
        bmesh.ops.dissolve_faces(bm, faces=top_faces)

    bm.faces.ensure_lookup_table()
    top_face = None
    for f in bm.faces:
        if f.normal.z > 0.95 and f.calc_center_median().z > 1.05:
            top_face = f
            break

    if top_face:
        # Step A: Inset top face to define top rim width
        res_in1 = bmesh.ops.inset_individual(bm, faces=[top_face], thickness=0.065, use_even_offset=True)
        if res_in1['faces']:
            inner_top_face = res_in1['faces'][0]

            # Step B: Extrude inner face downwards to form the recessed lid well
            res_ext1 = bmesh.ops.extrude_face_region(bm, geom=[inner_top_face])
            ext_verts = [v for v in res_ext1['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, 0, -0.075), verts=ext_verts)

            # Assign dark lid material index (1) to recessed interior well faces
            recessed_floor = None
            for elem in res_ext1['geom']:
                if isinstance(elem, bmesh.types.BMFace):
                    elem.material_index = 1
                    if elem.normal.z > 0.95:
                        recessed_floor = elem

            # Step C: Stamped concentric lid details on the recessed lid surface
            if recessed_floor:
                # Outer recessed ring channel
                res_in2 = bmesh.ops.inset_individual(bm, faces=[recessed_floor], thickness=0.04, use_even_offset=True)
                if res_in2['faces']:
                    f_in2 = res_in2['faces'][0]
                    f_in2.material_index = 1
                    res_ext2 = bmesh.ops.extrude_face_region(bm, geom=[f_in2])
                    v_ext2 = [v for v in res_ext2['geom'] if isinstance(v, bmesh.types.BMVert)]
                    bmesh.ops.translate(bm, vec=(0, 0, -0.006), verts=v_ext2)

                    f_step2 = None
                    for elem in res_ext2['geom']:
                        if isinstance(elem, bmesh.types.BMFace):
                            elem.material_index = 1
                            if elem.normal.z > 0.95:
                                f_step2 = elem

                    if f_step2:
                        # Raised central lid panel
                        res_in3 = bmesh.ops.inset_individual(bm, faces=[f_step2], thickness=0.05, use_even_offset=True)
                        if res_in3['faces']:
                            f_in3 = res_in3['faces'][0]
                            f_in3.material_index = 1
                            res_ext3 = bmesh.ops.extrude_face_region(bm, geom=[f_in3])
                            v_ext3 = [v for v in res_ext3['geom'] if isinstance(v, bmesh.types.BMVert)]
                            bmesh.ops.translate(bm, vec=(0, 0, 0.005), verts=v_ext3)

                            for elem in res_ext3['geom']:
                                if isinstance(elem, bmesh.types.BMFace):
                                    elem.material_index = 1

    # 6. Add Silver Pull Tab & Attachment Rivet onto the Recessed Lid Surface
    faces_before_tab = set(bm.faces)
    z_tab = 1.076

    # Central attachment rivet
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.018, depth=0.012,
        matrix=Matrix.Translation((0, -0.12, z_tab))
    )

    # Attachment tongue plate
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.05, z_tab))
    )
    bmesh.ops.scale(bm, vec=(0.07, 0.11, 0.006), verts=tongue['verts'])

    # Circular ring pull tab
    ring_center = Vector((0, 0.08, z_tab))
    r_outer, r_inner = 0.12, 0.065
    n_seg = 24
    thickness = 0.006

    ring_verts_top_out, ring_verts_top_in = [], []
    ring_verts_bot_out, ring_verts_bot_in = [], []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        cos_a, sin_a = math.cos(angle), math.sin(angle)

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

    # Assign silver metallic material index (2) to pull tab elements
    new_faces = [f for f in bm.faces if f not in faces_before_tab]
    for f in new_faces:
        f.material_index = 2

    # Finalize BMesh conversion
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SquareTinCan", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    obj.data.materials.append(mat_silver)
    return obj

def setup_camera_and_lighting():
    """Position camera for an elevated three-quarter view with 3-point studio lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    # Elevated three-quarter camera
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
    fill_data.energy = 95
    fill_data.size = 2.0
    fill_data.color = (0.88, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.5, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim light (metallic highlight)
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 240
    rim_data.spot_size = math.radians(45)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.5, 2.2, 2.5)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    # Materials setup
    mat_body = create_material("WarmBrownMetal", (0.42, 0.20, 0.08, 1.0), metallic=0.90, roughness=0.25)
    mat_lid = create_material("DarkLidMetal", (0.08, 0.08, 0.09, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.80, 0.80, 0.82, 1.0), metallic=0.95, roughness=0.15)

    # Build tin object
    tin_obj = create_square_tin(mat_body, mat_lid, mat_silver)
    bpy.context.scene.collection.objects.link(tin_obj)

    # Smooth shading across polygons
    for poly in tin_obj.data.polygons:
        poly.use_smooth = True

    # Bevel modifier for crisp, realistic metallic edges
    bevel_mod = tin_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Set up view camera and lighting
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
