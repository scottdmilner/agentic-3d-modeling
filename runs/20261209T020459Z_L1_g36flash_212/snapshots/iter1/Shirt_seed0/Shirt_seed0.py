import math
import bpy
import bmesh

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    # Main blush pink fabric material
    mat_pink = bpy.data.materials.new(name="Pink_Blush_Fabric")
    mat_pink.use_nodes = True
    nodes_pink = mat_pink.node_tree.nodes
    bsdf_pink = nodes_pink.get("Principled BSDF")
    if bsdf_pink:
        bsdf_pink.inputs['Base Color'].default_value = (0.92, 0.68, 0.74, 1.0)
        bsdf_pink.inputs['Roughness'].default_value = 0.6

    # Dark patterned trim material
    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    nodes_trim = mat_trim.node_tree.nodes
    links_trim = mat_trim.node_tree.links
    bsdf_trim = nodes_trim.get("Principled BSDF")

    tex_coord = nodes_trim.new('ShaderNodeTexCoord')
    wave_tex = nodes_trim.new('ShaderNodeTexWave')
    wave_tex.inputs['Scale'].default_value = 120.0
    wave_tex.inputs['Distortion'].default_value = 1.2

    color_ramp = nodes_trim.new('ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.35
    color_ramp.color_ramp.elements[0].color = (0.12, 0.10, 0.14, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.65
    color_ramp.color_ramp.elements[1].color = (0.25, 0.20, 0.26, 1.0)

    links_trim.new(tex_coord.outputs['Object'], wave_tex.inputs['Vector'])
    links_trim.new(wave_tex.outputs['Color'], color_ramp.inputs['Fac'])

    if bsdf_trim:
        links_trim.new(color_ramp.outputs['Color'], bsdf_trim.inputs['Base Color'])
        bsdf_trim.inputs['Roughness'].default_value = 0.45

    return mat_pink, mat_trim

def generate_shirt():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    bm = bmesh.new()

    nx_torso = 16
    ny_torso = 20

    neck_cx, neck_cy = 0.0, 0.22
    neck_rx, neck_ry = 0.10, 0.075

    raw_coords = {}

    # 1. Calculate base layout and neck cutout projections for torso
    for j in range(ny_torso + 1):
        v_frac = j / ny_torso
        y_raw = -0.35 + v_frac * 0.66

        for i in range(8, 24 + 1):
            u_frac = (i - 8) / 16.0
            x_raw = -0.24 + u_frac * 0.48

            waist_taper = 1.0 - 0.04 * math.sin(v_frac * math.pi * 0.7)
            x_pos = x_raw * waist_taper
            y_pos = y_raw

            if j > 16:
                shoulder_factor = abs(u_frac - 0.5) * 2.0
                y_pos -= shoulder_factor * 0.02 * ((j - 16) / 4.0)

            dx = (x_pos - neck_cx) / neck_rx
            dy = (y_pos - neck_cy) / neck_ry
            dist = math.sqrt(dx * dx + dy * dy)

            raw_coords[(i, j)] = (x_pos, y_pos, dist)

    final_pos = {}
    for (i, j), (x, y, dist) in raw_coords.items():
        if dist < 1.0 and dist > 0.001:
            dx = (x - neck_cx) / neck_rx
            dy = (y - neck_cy) / neck_ry
            d_norm = math.sqrt(dx * dx + dy * dy)
            px = neck_cx + (x - neck_cx) / d_norm
            py = neck_cy + (y - neck_cy) / d_norm
            final_pos[(i, j)] = (px, py, dist)
        else:
            final_pos[(i, j)] = (x, y, dist)

    torso_verts = {}
    for (i, j), (x, y, dist) in final_pos.items():
        v = bm.verts.new((x, y, 0.005))
        torso_verts[(i, j)] = v

    # 2. Generate Left Sleeve Vertices
    left_sleeve_verts = {}
    for i in range(8):
        u_sleeve = i / 8.0
        x_pos = -0.56 + u_sleeve * (-0.24 - (-0.56))

        for j in range(13, 21):
            v_sleeve = (j - 13) / 7.0
            y_seam = final_pos[(8, j)][1]
            y_cuff_bot = -0.02
            y_cuff_top = 0.16
            y_cuff = y_cuff_bot + v_sleeve * (y_cuff_top - y_cuff_bot)

            y_pos = (1.0 - u_sleeve) * y_cuff + u_sleeve * y_seam
            v = bm.verts.new((x_pos, y_pos, 0.005))
            left_sleeve_verts[(i, j)] = v

    for j in range(13, 21):
        left_sleeve_verts[(8, j)] = torso_verts[(8, j)]

    # 3. Generate Right Sleeve Vertices
    right_sleeve_verts = {}
    for i in range(25, 33):
        u_sleeve = (i - 24) / 8.0
        x_pos = 0.24 + u_sleeve * (0.56 - 0.24)

        for j in range(13, 21):
            v_sleeve = (j - 13) / 7.0
            y_seam = final_pos[(24, j)][1]
            y_cuff_bot = -0.02
            y_cuff_top = 0.16
            y_cuff = y_cuff_bot + v_sleeve * (y_cuff_top - y_cuff_bot)

            y_pos = (1.0 - u_sleeve) * y_seam + u_sleeve * y_cuff
            v = bm.verts.new((x_pos, y_pos, 0.005))
            right_sleeve_verts[(i, j)] = v

    for j in range(13, 21):
        right_sleeve_verts[(24, j)] = torso_verts[(24, j)]

    # 4. Construct Torso Faces
    for j in range(ny_torso):
        for i in range(8, 24):
            v00 = torso_verts[(i, j)]
            v10 = torso_verts[(i + 1, j)]
            v11 = torso_verts[(i + 1, j + 1)]
            v01 = torso_verts[(i, j + 1)]

            d00 = raw_coords[(i, j)][2]
            d10 = raw_coords[(i + 1, j)][2]
            d11 = raw_coords[(i + 1, j + 1)][2]
            d01 = raw_coords[(i, j + 1)][2]

            if d00 < 0.98 and d10 < 0.98 and d11 < 0.98 and d01 < 0.98:
                continue

            verts_quad = [v00, v10, v11, v01]
            unique_verts = []
            for v in verts_quad:
                if v not in unique_verts:
                    unique_verts.append(v)

            if len(unique_verts) < 3:
                continue

            if len(unique_verts) == 3:
                face = bm.faces.new(unique_verts)
            else:
                face = bm.faces.new((v00, v10, v11, v01))

            min_d = min(d00, d10, d11, d01)
            max_d = max(d00, d10, d11, d01)

            if j == 0:
                face.material_index = 1
            elif min_d < 1.0 and max_d < 1.35:
                face.material_index = 1
            else:
                face.material_index = 0

    # 5. Construct Left Sleeve Faces
    for j in range(13, 20):
        for i in range(8):
            v00 = left_sleeve_verts[(i, j)]
            v10 = left_sleeve_verts[(i + 1, j)]
            v11 = left_sleeve_verts[(i + 1, j + 1)]
            v01 = left_sleeve_verts[(i, j + 1)]

            face = bm.faces.new((v00, v10, v11, v01))
            face.material_index = 1 if i == 0 else 0

    # 6. Construct Right Sleeve Faces
    for j in range(13, 20):
        for i in range(24, 32):
            v00 = right_sleeve_verts[(i, j)]
            v10 = right_sleeve_verts[(i + 1, j)]
            v11 = right_sleeve_verts[(i + 1, j + 1)]
            v01 = right_sleeve_verts[(i, j + 1)]

            face = bm.faces.new((v00, v10, v11, v01))
            face.material_index = 1 if i == 31 else 0

    # 7. Apply 3D Surface Displacement (Raised Arms & Gentle Draping)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        abs_x = abs(x)

        z = 0.005

        if abs_x > 0.24:
            arm_t = (abs_x - 0.24) / 0.32
            arm_lift = 0.038 * math.sin(arm_t * math.pi * 0.85)
            cross_arch = 0.006 * math.sin(((y + 0.02) / 0.18) * math.pi)
            z += arm_lift + cross_arch
        else:
            torso_drape = 0.010 * (1.0 - (x / 0.24) ** 2) * (1.0 - ((y + 0.05) / 0.35) ** 2)
            z += max(0.0, torso_drape)

        fold_ripple = 0.002 * math.sin(y * 24.0 + x * 6.0)
        z += fold_ripple

        v.co.z = z

    # Raise collar band slightly for ribbed trim depth
    for face in bm.faces:
        if face.material_index == 1:
            center_y = sum(v.co.y for v in face.verts) / len(face.verts)
            center_x = sum(v.co.x for v in face.verts) / len(face.verts)
            if center_y > 0.10 and abs(center_x) < 0.20:
                for v in face.verts:
                    v.co.z += 0.003

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Finish BMesh to Object
    mesh = bpy.data.meshes.new("ShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Modifiers
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = -1.0

    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

generate_shirt()
