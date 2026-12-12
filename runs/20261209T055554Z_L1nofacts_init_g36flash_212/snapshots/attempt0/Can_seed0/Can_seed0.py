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

def create_materials():
    """Create metallic materials for warm brown body, dark lid, and silver tab."""
    # Warm Brown Metallic Exterior Material
    mat_body = bpy.data.materials.new(name="WarmBrownMetal")
    mat_body.use_nodes = True
    nodes = mat_body.node_tree.nodes
    bsdf_body = nodes.get("Principled BSDF")
    if bsdf_body:
        bsdf_body.inputs["Base Color"].default_value = (0.38, 0.18, 0.07, 1.0)
        bsdf_body.inputs["Metallic"].default_value = 0.88
        bsdf_body.inputs["Roughness"].default_value = 0.32

    # Recessed Dark Metallic Lid Material
    mat_lid = bpy.data.materials.new(name="DarkLidMetal")
    mat_lid.use_nodes = True
    nodes = mat_lid.node_tree.nodes
    bsdf_lid = nodes.get("Principled BSDF")
    if bsdf_lid:
        bsdf_lid.inputs["Base Color"].default_value = (0.06, 0.06, 0.07, 1.0)
        bsdf_lid.inputs["Metallic"].default_value = 0.92
        bsdf_lid.inputs["Roughness"].default_value = 0.22

    # Silver Accent Material (pull ring rivet & trim)
    mat_silver = bpy.data.materials.new(name="SilverMetal")
    mat_silver.use_nodes = True
    nodes = mat_silver.node_tree.nodes
    bsdf_silver = nodes.get("Principled BSDF")
    if bsdf_silver:
        bsdf_silver.inputs["Base Color"].default_value = (0.75, 0.75, 0.78, 1.0)
        bsdf_silver.inputs["Metallic"].default_value = 0.95
        bsdf_silver.inputs["Roughness"].default_value = 0.18

    return mat_body, mat_lid, mat_silver

def build_tin_body(mat_body):
    """Construct main square tin body with rounded vertical edges, crimp seams, and ribs."""
    mesh = bpy.data.meshes.new("TinBodyMesh")
    bm = bmesh.new()

    size_x, size_y, size_z = 1.0, 1.0, 1.15
    corner_rad = 0.16

    # Base block
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(size_x, size_y, size_z), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, size_z / 2.0), verts=bm.verts)

    # Bevel vertical edges to achieve softly rounded vertical corners
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > size_z * 0.8]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=corner_rad, segments=8, profile=0.5, affect='EDGES')

    # Bisect cuts for horizontal seams and body ribs
    cut_heights = [0.04, 0.36, 0.40, 0.72, 0.76, 1.08]
    for z_h in cut_heights:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z_h), plane_no=(0, 0, 1))

    # Create top recessed well
    top_faces = [f for f in bm.faces if f.normal.z > 0.9 and f.calc_center_median().z > 1.14]
    if top_faces:
        tf = top_faces[0]
        res1 = bmesh.ops.inset_individual(bm, faces=[tf], thickness=0.07, use_even_offset=True)
        f_in1 = res1['faces'][0]
        res_ex1 = bmesh.ops.extrude_face_region(bm, faces=[f_in1])
        v_ex1 = [v for v in res_ex1['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -0.05), verts=v_ex1)

        floor_faces = [f for f in res_ex1['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
        if floor_faces:
            res2 = bmesh.ops.inset_individual(bm, faces=floor_faces, thickness=0.03, use_even_offset=True)
            f_in2 = res2['faces'][0]
            res_ex2 = bmesh.ops.extrude_face_region(bm, faces=[f_in2])
            v_ex2 = [v for v in res_ex2['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, 0, -0.02), verts=v_ex2)

    # Extrude bottom crimped seam outwards
    side_bottom_faces = [
        f for f in bm.faces
        if abs(f.normal.z) < 0.2 and 0.001 < f.calc_center_median().z < 0.039
    ]
    if side_bottom_faces:
        res_b = bmesh.ops.extrude_face_region(bm, faces=side_bottom_faces)
        extruded_faces = [f for f in res_b['geom'] if isinstance(f, bmesh.types.BMFace) and f in side_bottom_faces]
        extruded_verts = list(set(v for f in extruded_faces for v in f.verts))
        for v in extruded_verts:
            norm_xy = Vector((v.co.x, v.co.y, 0)).normalized()
            v.co += norm_xy * 0.015

    # Extrude top rolled rim outwards
    side_top_faces = [
        f for f in bm.faces
        if abs(f.normal.z) < 0.2 and 1.081 < f.calc_center_median().z < 1.149
    ]
    if side_top_faces:
        res_t = bmesh.ops.extrude_face_region(bm, faces=side_top_faces)
        extruded_faces = [f for f in res_t['geom'] if isinstance(f, bmesh.types.BMFace) and f in side_top_faces]
        extruded_verts = list(set(v for f in extruded_faces for v in f.verts))
        for v in extruded_verts:
            norm_xy = Vector((v.co.x, v.co.y, 0)).normalized()
            v.co += norm_xy * 0.012

    # Indent mid-body structural ribs
    rib_verts = [
        v for v in bm.verts
        if (0.359 < v.co.z < 0.401) or (0.719 < v.co.z < 0.761)
    ]
    for v in rib_verts:
        norm_xy = Vector((v.co.x, v.co.y, 0)).normalized()
        v.co -= norm_xy * 0.008

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinBody", mesh)
    obj.data.materials.append(mat_body)
    return obj

def build_recessed_lid(mat_lid):
    """Construct the recessed dark metallic lid fitting inside top opening."""
    mesh = bpy.data.meshes.new("TinLidMesh")
    bm = bmesh.new()

    size_x, size_y, size_z = 0.80, 0.80, 0.04
    corner_rad = 0.13

    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(size_x, size_y, size_z), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 1.08), verts=bm.verts)

    # Bevel vertical edges
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > size_z * 0.8]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=corner_rad, segments=8, profile=0.5, affect='EDGES')

    # Add stepped top lid detailing
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        tf = top_faces[0]
        res1 = bmesh.ops.inset_individual(bm, faces=[tf], thickness=0.04, use_even_offset=True)
        f_in1 = res1['faces'][0]
        res_ex1 = bmesh.ops.extrude_face_region(bm, faces=[f_in1])
        v_ex1 = [v for v in res_ex1['geom'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -0.012), verts=v_ex1)

        floor_faces = [f for f in res_ex1['geom'] if isinstance(f, bmesh.types.BMFace) and f.normal.z > 0.9]
        if floor_faces:
            res2 = bmesh.ops.inset_individual(bm, faces=floor_faces, thickness=0.04, use_even_offset=True)
            f_in2 = res2['faces'][0]
            res_ex2 = bmesh.ops.extrude_face_region(bm, faces=[f_in2])
            v_ex2 = [v for v in res_ex2['geom'] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, 0, 0.005), verts=v_ex2)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinLid", mesh)
    obj.data.materials.append(mat_lid)
    return obj

def build_pull_tab(mat_silver):
    """Construct a detailed metallic pull ring / rivet on top of lid."""
    mesh = bpy.data.meshes.new("PullTabMesh")
    bm = bmesh.new()

    # Rivet central button
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.022, depth=0.010,
        matrix=Matrix.Translation((0, -0.08, 1.095))
    )

    # Pull ring lever body
    lever = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.01, 1.097))
    )
    bmesh.ops.scale(bm, vec=(0.10, 0.16, 0.008), verts=lever['verts'])

    # Bevel pull ring corners
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.005]
    if vert_edges:
        bmesh.ops.bevel(bm, geom=vert_edges, offset=0.035, segments=6, profile=0.5, affect='EDGES')

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("PullTab", mesh)
    obj.data.materials.append(mat_silver)
    return obj

def setup_camera_and_lighting():
    """Set up camera at a three-quarter elevated angle with studio lighting."""
    # Target center point of the tin can
    target_pos = Vector((0.0, 0.0, 0.55))

    # Camera placement
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.4, -2.4, 1.85))
    cam_obj.location = cam_pos
    
    # Point camera at target
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()
    
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key Light (Warm main directional light)
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 220
    key_data.size = 1.8
    key_data.color = (1.0, 0.96, 0.92)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.6, -1.8, 3.2)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    # Fill Light (Cool fill light)
    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 80
    fill_data.size = 2.2
    fill_data.color = (0.88, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.4, -1.6, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim Light (Highlighting vertical corners and recessed lid contours)
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 320
    rim_data.spot_size = math.radians(50)
    rim_data.color = (1.0, 0.98, 0.94)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.6, 2.5, 3.0)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    mat_body, mat_lid, mat_silver = create_materials()

    # Generate component objects
    body_obj = build_tin_body(mat_body)
    lid_obj = build_recessed_lid(mat_lid)
    tab_obj = build_pull_tab(mat_silver)

    # Link objects to active collection
    col = bpy.context.scene.collection
    col.objects.link(body_obj)
    col.objects.link(lid_obj)
    col.objects.link(tab_obj)

    # Select all parts and join into single final 3D tin object
    bpy.ops.object.select_all(action='DESELECT')
    body_obj.select_set(True)
    lid_obj.select_set(True)
    tab_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    final_obj = body_obj
    final_obj.name = "SquareTinCan"

    # Set smooth shading
    for poly in final_obj.data.polygons:
        poly.use_smooth = True

    # Add subtle bevel modifier for crisp metallic edge highlights
    bevel_mod = final_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_mode = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Set camera and lights
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()