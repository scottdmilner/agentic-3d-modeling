import math
import bpy
import bmesh

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    # 1. Light blush pink fabric material
    mat_pink = bpy.data.materials.new(name="Blush_Pink_Fabric")
    mat_pink.use_nodes = True
    nodes_p = mat_pink.node_tree.nodes
    bsdf_p = nodes_p.get("Principled BSDF")
    if bsdf_p:
        bsdf_p.inputs['Base Color'].default_value = (0.92, 0.68, 0.74, 1.0)
        bsdf_p.inputs['Roughness'].default_value = 0.55

    # 2. Dark patterned trim material along edges
    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    nodes_t = mat_trim.node_tree.nodes
    links_t = mat_trim.node_tree.links
    bsdf_t = nodes_t.get("Principled BSDF")

    tex_coord = nodes_t.new('ShaderNodeTexCoord')
    wave = nodes_t.new('ShaderNodeTexWave')
    wave.inputs['Scale'].default_value = 80.0
    wave.inputs['Distortion'].default_value = 2.0

    color_ramp = nodes_t.new('ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.3
    color_ramp.color_ramp.elements[0].color = (0.10, 0.08, 0.12, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.7
    color_ramp.color_ramp.elements[1].color = (0.22, 0.18, 0.24, 1.0)

    links_t.new(tex_coord.outputs['Object'], wave.inputs['Vector'])
    links_t.new(wave.outputs['Color'], color_ramp.inputs['Fac'])
    if bsdf_t:
        links_t.new(color_ramp.outputs['Color'], bsdf_t.inputs['Base Color'])
        bsdf_t.inputs['Roughness'].default_value = 0.40

    return mat_pink, mat_trim

def generate_shirt():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    bm = bmesh.new()

    # Torso Grid parameters
    nx = 20
    ny = 24

    neck_cx, neck_cy = 0.0, 0.26
    neck_rx, neck_ry = 0.14, 0.11

    torso_verts = {}
    is_neck_hole = {}

    for j in range(ny + 1):
        v_fac = j / float(ny)
        y_pos = -0.55 + v_fac * 0.95

        # Torso width profile
        if v_fac < 0.65:
            w = 0.33 - 0.03 * math.sin(v_fac / 0.65 * math.pi)
        else:
            t = (v_fac - 0.65) / 0.35
            w = 0.33 + t * 0.15

        for i in range(nx + 1):
            u_fac = i / float(nx)
            x_pos = (u_fac - 0.5) * 2.0 * w

            # Subtle fabric drape height & folds
            z_pos = 0.015 * (1.0 - (x_pos / 0.5)**2) * math.cos(v_fac * math.pi * 0.5)
            z_pos += 0.002 * math.sin(x_pos * 25.0 + y_pos * 15.0)

            # Neck opening cutout calculation
            dx = (x_pos - neck_cx) / neck_rx
            dy = (y_pos - neck_cy) / neck_ry
            dist = math.sqrt(dx*dx + dy*dy)

            if dist < 1.0 and y_pos > 0.12:
                is_neck_hole[(i, j)] = True
                if dist > 0.01:
                    px = neck_cx + (x_pos - neck_cx) / dist
                    py = neck_cy + (y_pos - neck_cy) / dist
                    v = bm.verts.new((px, py, z_pos + 0.004))
                    torso_verts[(i, j)] = v
                else:
                    v = bm.verts.new((neck_cx, neck_cy + neck_ry, z_pos + 0.004))
                    torso_verts[(i, j)] = v
            else:
                is_neck_hole[(i, j)] = False
                v = bm.verts.new((x_pos, y_pos, z_pos))
                torso_verts[(i, j)] = v

    # Torso faces
    for j in range(ny):
        for i in range(nx):
            h00 = is_neck_hole.get((i, j), False)
            h10 = is_neck_hole.get((i+1, j), False)
            h11 = is_neck_hole.get((i+1, j+1), False)
            h01 = is_neck_hole.get((i, j+1), False)

            if h00 and h10 and h11 and h01:
                continue

            v00 = torso_verts[(i, j)]
            v10 = torso_verts[(i+1, j)]
            v11 = torso_verts[(i+1, j+1)]
            v01 = torso_verts[(i, j+1)]

            quad = [v00, v10, v11, v01]
            unique_q = []
            for v in quad:
                if v not in unique_q:
                    unique_q.append(v)

            if len(unique_q) == 4:
                face = bm.faces.new((v00, v10, v11, v01))
                # Bottom hem row receives dark patterned trim
                face.material_index = 1 if j == 0 else 0
            elif len(unique_q) == 3:
                face = bm.faces.new(unique_q)
                face.material_index = 0

    # Arms/Sleeves (Slightly raised above torso surface)
    sleeve_steps_length = 12
    sleeve_steps_width = 8

    # Left Sleeve
    left_sleeve_verts = {}
    for i in range(sleeve_steps_length + 1):
        u = i / float(sleeve_steps_length)
        x_base = -0.38 - u * 0.52
        
        # Elevation curve for raised arm appearance
        z_arm = 0.018 + math.sin(u * math.pi * 0.85) * 0.038

        for j in range(sleeve_steps_width + 1):
            v = j / float(sleeve_steps_width)
            y_bottom = 0.05 - u * 0.12
            y_top = 0.40 - u * 0.15
            y_pos = y_bottom + v * (y_top - y_bottom)
            z_pos = z_arm + 0.015 * math.sin(v * math.pi)

            vert = bm.verts.new((x_base, y_pos, z_pos))
            left_sleeve_verts[(i, j)] = vert

    for i in range(sleeve_steps_length):
        for j in range(sleeve_steps_width):
            v00 = left_sleeve_verts[(i, j)]
            v10 = left_sleeve_verts[(i+1, j)]
            v11 = left_sleeve_verts[(i+1, j+1)]
            v01 = left_sleeve_verts[(i, j+1)]
            face = bm.faces.new((v00, v10, v11, v01))
            # Sleeve cuff gets trim material
            face.material_index = 1 if i == sleeve_steps_length - 1 else 0

    # Right Sleeve
    right_sleeve_verts = {}
    for i in range(sleeve_steps_length + 1):
        u = i / float(sleeve_steps_length)
        x_base = 0.38 + u * 0.52

        z_arm = 0.018 + math.sin(u * math.pi * 0.85) * 0.038

        for j in range(sleeve_steps_width + 1):
            v = j / float(sleeve_steps_width)
            y_bottom = 0.05 - u * 0.12
            y_top = 0.40 - u * 0.15
            y_pos = y_bottom + v * (y_top - y_bottom)
            z_pos = z_arm + 0.015 * math.sin(v * math.pi)

            vert = bm.verts.new((x_base, y_pos, z_pos))
            right_sleeve_verts[(i, j)] = vert

    for i in range(sleeve_steps_length):
        for j in range(sleeve_steps_width):
            v00 = right_sleeve_verts[(i, j)]
            v10 = right_sleeve_verts[(i+1, j)]
            v11 = right_sleeve_verts[(i+1, j+1)]
            v01 = right_sleeve_verts[(i, j+1)]
            face = bm.faces.new((v00, v10, v11, v01))
            # Sleeve cuff gets trim material
            face.material_index = 1 if i == sleeve_steps_length - 1 else 0

    # Neck Collar Trim Band
    n_collar = 28
    inner_rx, inner_ry = neck_rx * 0.82, neck_ry * 0.82
    outer_rx, outer_ry = neck_rx * 1.05, neck_ry * 1.05

    collar_inner = []
    collar_outer = []

    for a in range(n_collar):
        angle = (a / float(n_collar)) * 2.0 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        xi = neck_cx + inner_rx * cos_a
        yi = neck_cy + inner_ry * sin_a
        zi = 0.024 + 0.004 * sin_a

        xo = neck_cx + outer_rx * cos_a
        yo = neck_cy + outer_ry * sin_a
        zo = 0.014 + 0.003 * sin_a

        vi = bm.verts.new((xi, yi, zi))
        vo = bm.verts.new((xo, yo, zo))

        collar_inner.append(vi)
        collar_outer.append(vo)

    for a in range(n_collar):
        a_next = (a + 1) % n_collar
        v00 = collar_outer[a]
        v10 = collar_outer[a_next]
        v11 = collar_inner[a_next]
        v01 = collar_inner[a]

        face = bm.faces.new((v00, v10, v11, v01))
        face.material_index = 1  # Dark patterned trim

    # Recalculate normals and cleanup duplicates
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.004)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("BlushShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Attach Materials
    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Modifiers for realistic cloth thickness & smooth shape
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.004
    mod_solid.offset = -1.0

    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

generate_shirt()