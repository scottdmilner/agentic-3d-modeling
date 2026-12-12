import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_balloon_materials():
    # 1. Dark Navy-Blue Glossy Outer Surface
    mat_outer = bpy.data.materials.new(name="NavyBlueGlossyOuter")
    nodes_o = mat_outer.node_tree.nodes
    bsdf_o = nodes_o.get("Principled BSDF")
    if bsdf_o:
        if "Base Color" in bsdf_o.inputs:
            bsdf_o.inputs["Base Color"].default_value = (0.008, 0.025, 0.10, 1.0)
        if "Roughness" in bsdf_o.inputs:
            bsdf_o.inputs["Roughness"].default_value = 0.06
        if "Metallic" in bsdf_o.inputs:
            bsdf_o.inputs["Metallic"].default_value = 0.05
        if "Coat Weight" in bsdf_o.inputs:
            bsdf_o.inputs["Coat Weight"].default_value = 1.0
        elif "Clearcoat" in bsdf_o.inputs:
            bsdf_o.inputs["Clearcoat"].default_value = 1.0
        if "Coat Roughness" in bsdf_o.inputs:
            bsdf_o.inputs["Coat Roughness"].default_value = 0.02

    # 2. Vivid Blue-Tinted Reflective Interior Surface
    mat_inner = bpy.data.materials.new(name="VividBlueReflectiveInner")
    nodes_i = mat_inner.node_tree.nodes
    bsdf_i = nodes_i.get("Principled BSDF")
    if bsdf_i:
        if "Base Color" in bsdf_i.inputs:
            bsdf_i.inputs["Base Color"].default_value = (0.0, 0.48, 0.98, 1.0)
        if "Metallic" in bsdf_i.inputs:
            bsdf_i.inputs["Metallic"].default_value = 0.88
        if "Roughness" in bsdf_i.inputs:
            bsdf_i.inputs["Roughness"].default_value = 0.10
        if "Emission Color" in bsdf_i.inputs:
            bsdf_i.inputs["Emission Color"].default_value = (0.0, 0.35, 0.90, 1.0)
        if "Emission Strength" in bsdf_i.inputs:
            bsdf_i.inputs["Emission Strength"].default_value = 0.45

    return mat_outer, mat_inner

def build_balloon_letters(text_str, mat_outer, mat_inner):
    # Create font curve text object
    font_curve = bpy.data.curves.new(name="BalloonTextCurve", type='FONT')
    font_curve.body = text_str
    font_curve.size = 1.3
    font_curve.align_x = 'CENTER'
    font_curve.align_y = 'MIDDLE'
    font_curve.extrude = 0.05
    font_curve.bevel_depth = 0.075
    font_curve.bevel_resolution = 6

    text_obj = bpy.data.objects.new(name="BalloonTextObj", object_data=font_curve)
    bpy.context.collection.objects.link(text_obj)
    
    bpy.context.view_layer.objects.active = text_obj
    text_obj.select_set(True)

    # Convert text to mesh
    bpy.ops.object.convert(target='MESH')
    mesh_obj = bpy.context.view_layer.objects.active

    # Edit geometry with bmesh for hollow open letter shapes & organic balloon swelling
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)

    # Remove duplicate vertices from curve conversion
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0015)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Inset and open front & back caps to reveal the reflective interior
    front_faces = [f for f in bm.faces if f.normal.y > 0.65]
    if front_faces:
        res_f = bmesh.ops.inset_region(bm, faces=front_faces, thickness=0.048, use_even_offset=True)
        bmesh.ops.delete(bm, geom=res_f['faces'], context='FACES')

    back_faces = [f for f in bm.faces if f.is_valid and f.normal.y < -0.65]
    if back_faces:
        res_b = bmesh.ops.inset_region(bm, faces=back_faces, thickness=0.048, use_even_offset=True)
        bmesh.ops.delete(bm, geom=res_b['faces'], context='FACES')

    # Apply subtle organic swelling to simulate pressurized air volume in rubber
    for v in bm.verts:
        swell = math.sin(v.co.x * 4.5) * math.cos(v.co.z * 4.5) * 0.006
        v.co += v.normal * swell

    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    # Assign materials
    mesh_obj.data.materials.append(mat_outer)
    mesh_obj.data.materials.append(mat_inner)

    # Solidify modifier creates the double-walled balloon shell (inner wall gets vivid inner material)
    mod_sol = mesh_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.026
    mod_sol.offset = -1.0
    mod_sol.material_offset = 1
    mod_sol.use_rim = True
    mod_sol.material_offset_rim = 0

    # Bevel modifier smooths the cut edges into rounded lips
    mod_bev = mesh_obj.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.012
    mod_bev.segments = 2
    mod_bev.limit_method = 'NONE'

    # Subdivision surface creates smooth, rounded, bubbly geometry
    mod_sub = mesh_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Enable smooth shading
    bpy.ops.object.shade_smooth()

    return mesh_obj

def add_balloon_knot(location, mat_outer, mat_inner):
    # Construct a pinched tie-off valve knot with a hanging ribbon tab
    bm = bmesh.new()

    # Pinched cone knot base
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=14,
        radius1=0.028,
        radius2=0.010,
        depth=0.045,
        matrix=Matrix.Translation((0, 0, -0.022))
    )

    # Flared nozzle ring
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=14,
        radius1=0.012,
        radius2=0.032,
        depth=0.018,
        matrix=Matrix.Translation((0, 0, -0.050))
    )

    # Curled ribbon tail strip
    ribbon_pts = 10
    prev_v1, prev_v2 = None, None
    for i in range(ribbon_pts):
        t = i / float(ribbon_pts - 1)
        angle = t * math.pi * 2.2
        rx = math.cos(angle) * 0.014 * (1.0 - t * 0.4)
        ry = math.sin(angle) * 0.014 * (1.0 - t * 0.4)
        rz = -0.06 - t * 0.16
        w = 0.011 * (1.0 - t * 0.5)

        v1 = bm.verts.new((rx - w, ry, rz))
        v2 = bm.verts.new((rx + w, ry, rz))
        if prev_v1 and prev_v2:
            bm.faces.new((prev_v1, prev_v2, v2, v1))
        prev_v1, prev_v2 = v1, v2

    mesh = bpy.data.meshes.new("BalloonKnotMesh")
    bm.to_mesh(mesh)
    bm.free()

    knot_obj = bpy.data.objects.new("BalloonKnot", mesh)
    knot_obj.location = location
    knot_obj.data.materials.append(mat_outer)
    knot_obj.data.materials.append(mat_inner)
    bpy.context.collection.objects.link(knot_obj)

    mod = knot_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 1

    return knot_obj

def build_support_frame(min_x, max_x, min_z, max_z, mat_outer):
    # Slim horizontal back mounting tubes connecting the letter sequence into a sign assembly
    bm = bmesh.new()

    # Top and bottom slim horizontal rails
    rails_z = [min_z + 0.15, max_z - 0.15]
    for rz in rails_z:
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.012,
            radius2=0.012,
            depth=(max_x - min_x) + 0.4,
            matrix=Matrix.Translation((0, -0.06, rz)) @ Matrix.Rotation(math.pi / 2.0, 4, 'Y')
        )

    mesh = bpy.data.meshes.new("SupportFrameMesh")
    bm.to_mesh(mesh)
    bm.free()

    frame_obj = bpy.data.objects.new("SupportFrame", mesh)
    frame_obj.data.materials.append(mat_outer)
    bpy.context.collection.objects.link(frame_obj)

    return frame_obj

def generate_balloon_sign():
    clear_scene()

    mat_outer, mat_inner = create_balloon_materials()

    # Primary elongated letter text
    text_str = "CELEBRATE"
    sign_text_obj = build_balloon_letters(text_str, mat_outer, mat_inner)

    # Get bounding dimensions
    bbox = [sign_text_obj.matrix_world @ Vector(c) for c in sign_text_obj.bound_box]
    min_x = min(v.x for v in bbox)
    max_x = max(v.x for v in bbox)
    min_z = min(v.z for v in bbox)
    max_z = max(v.z for v in bbox)

    created_objects = [sign_text_obj]

    # Add balloon tie knots along the base of each letter character
    num_letters = len(text_str)
    step_x = (max_x - min_x) / float(num_letters)
    for i in range(num_letters):
        kx = min_x + step_x * (i + 0.35)
        ky = -0.02
        kz = min_z + 0.04
        knot = add_balloon_knot(Vector((kx, ky, kz)), mat_outer, mat_inner)
        created_objects.append(knot)

    # Add slim backing frame rails
    frame_obj = build_support_frame(min_x, max_x, min_z, max_z, mat_outer)
    created_objects.append(frame_obj)

    # Join all components into one coherent balloon sign assembly
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = sign_text_obj
    bpy.ops.object.join()

    final_sign = bpy.context.view_layer.objects.active
    final_sign.name = "BalloonLetterSign"

    # Precise centering to origin (0, 0, 0)
    final_bbox = [final_sign.matrix_world @ Vector(c) for c in final_sign.bound_box]
    center_x = sum(v.x for v in final_bbox) / 8.0
    center_y = sum(v.y for v in final_bbox) / 8.0
    center_z = sum(v.z for v in final_bbox) / 8.0

    final_sign.location -= Vector((center_x, center_y, center_z))

generate_balloon_sign()
