import math
import bpy
import bmesh
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_materials():
    # 1. Main blush pink fabric material
    mat_pink = bpy.data.materials.new(name="Pink_Blush_Fabric")
    mat_pink.use_nodes = True
    nodes_pink = mat_pink.node_tree.nodes
    bsdf_pink = nodes_pink.get("Principled BSDF")
    if bsdf_pink:
        bsdf_pink.inputs['Base Color'].default_value = (0.93, 0.72, 0.76, 1.0)
        bsdf_pink.inputs['Roughness'].default_value = 0.55

    # 2. Dark patterned trim material
    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    nodes_trim = mat_trim.node_tree.nodes
    links_trim = mat_trim.node_tree.links
    bsdf_trim = nodes_trim.get("Principled BSDF")

    if bsdf_trim:
        bsdf_trim.inputs['Base Color'].default_value = (0.10, 0.08, 0.12, 1.0)
        bsdf_trim.inputs['Roughness'].default_value = 0.40
        try:
            tex_coord = nodes_trim.new('ShaderNodeTexCoord')
            wave_tex = nodes_trim.new('ShaderNodeTexWave')
            wave_tex.inputs['Scale'].default_value = 120.0
            wave_tex.inputs['Distortion'].default_value = 1.5

            color_ramp = nodes_trim.new('ShaderNodeValToRGB')
            color_ramp.color_ramp.elements[0].position = 0.35
            color_ramp.color_ramp.elements[0].color = (0.08, 0.07, 0.10, 1.0)
            color_ramp.color_ramp.elements[1].position = 0.65
            color_ramp.color_ramp.elements[1].color = (0.22, 0.18, 0.24, 1.0)

            links_trim.new(tex_coord.outputs['Object'], wave_tex.inputs['Vector'])
            links_trim.new(wave_tex.outputs['Color'], color_ramp.inputs['Fac'])
            links_trim.new(color_ramp.outputs['Color'], bsdf_trim.inputs['Base Color'])
        except Exception:
            pass

    return mat_pink, mat_trim

def generate_torso_vertex(i, j, nx, ny):
    u = i / nx
    v = j / ny

    x_base = -0.26 + u * 0.52
    y_base = -0.48 + v * 0.88

    # Waist contour shaping
    waist = 1.0 - 0.05 * math.sin(v * math.pi)
    x = x_base * waist
    y = y_base

    # Downward shoulder slope near top
    if v > 0.65:
        v_sh = (v - 0.65) / 0.35
        y -= 0.045 * ((x / 0.26) ** 2) * v_sh

    # Circular/Elliptical neck opening parameters
    neck_cx, neck_cy = 0.0, 0.22
    neck_rx, neck_ry = 0.10, 0.08

    dx = (x - neck_cx) / neck_rx
    dy = (y - neck_cy) / neck_ry
    dist = math.hypot(dx, dy)

    if dist < 0.98 and v > 0.50:
        # Project inner vertices outward to neck opening boundary
        scale = 0.98 / max(dist, 0.001)
        x = neck_cx + dx * scale * neck_rx
        y = neck_cy + dy * scale * neck_ry

    # Soft 3D chest fullness & surface draping folds
    z = 0.016 * (1.0 - (x / 0.26) ** 2) * (1.0 - ((y + 0.05) / 0.45) ** 2)
    z += 0.003 * math.sin(x * 24.0 + y * 16.0) * (1.0 - abs(x) / 0.28)

    return Vector((x, y, z)), dist

def create_shirt_garment():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    bm = bmesh.new()

    nx_torso, ny_torso = 24, 36
    j_armpit = int(ny_torso * 0.60)
    ny_sleeve = ny_torso - j_armpit
    nx_sleeve = 16

    torso_verts = {}
    dist_vals = {}

    # 1. Create Torso Vertices
    for j in range(ny_torso + 1):
        for i in range(nx_torso + 1):
            pos, dist = generate_torso_vertex(i, j, nx_torso, ny_torso)
            v = bm.verts.new(pos)
            torso_verts[(i, j)] = v
            dist_vals[(i, j)] = dist

    # 2. Create Torso Faces & Assign Trim Material
    for j in range(ny_torso):
        for i in range(nx_torso):
            v00 = torso_verts[(i, j)]
            v10 = torso_verts[(i + 1, j)]
            v11 = torso_verts[(i + 1, j + 1)]
            v01 = torso_verts[(i, j + 1)]

            d00 = dist_vals[(i, j)]
            d10 = dist_vals[(i + 1, j)]
            d11 = dist_vals[(i + 1, j + 1)]
            d01 = dist_vals[(i, j + 1)]

            # Omit quads entirely inside the neck cutout hole
            inside_count = sum(1 for d in (d00, d10, d11, d01) if d < 0.95)
            if inside_count == 4 and j > int(ny_torso * 0.5):
                continue

            face = bm.faces.new((v00, v10, v11, v01))

            # Material assignment: Neck collar edge & bottom hem trim
            if 1 <= inside_count <= 3 or (any(d < 1.15 for d in (d00, d10, d11, d01)) and j >= int(ny_torso * 0.55)):
                face.material_index = 1
                for v_face in face.verts:
                    v_face.co.z += 0.002
            elif j < 2:
                # Bottom hem trim
                face.material_index = 1
            else:
                face.material_index = 0

    # 3. Create Left Sleeve (Extending outward to negative X, raised in Z)
    left_sleeve_verts = {}
    for sj in range(ny_sleeve + 1):
        j_torso = j_armpit + sj
        left_sleeve_verts[(0, sj)] = torso_verts[(0, j_torso)]

    for si in range(1, nx_sleeve + 1):
        u = si / nx_sleeve
        for sj in range(ny_sleeve + 1):
            v_att = left_sleeve_verts[(0, sj)].co
            v_ratio = sj / ny_sleeve

            x = v_att.x - u * 0.42
            y = v_att.y - u * 0.08 + (v_ratio - 0.5) * 0.03 * u

            # Raised arm effect floating above surface
            arm_lift = 0.050 * math.sin(u * math.pi * 0.85)
            arm_cross_arch = 0.012 * math.sin(v_ratio * math.pi)
            arm_wrinkles = 0.003 * math.sin(u * 30.0 + sj * 5.0)

            z = v_att.z + arm_lift + arm_cross_arch + arm_wrinkles

            v = bm.verts.new(Vector((x, y, z)))
            left_sleeve_verts[(si, sj)] = v

    for si in range(nx_sleeve):
        for sj in range(ny_sleeve):
            v00 = left_sleeve_verts[(si, sj)]
            v10 = left_sleeve_verts[(si + 1, sj)]
            v11 = left_sleeve_verts[(si + 1, sj + 1)]
            v01 = left_sleeve_verts[(si, sj + 1)]

            face = bm.faces.new((v00, v01, v11, v10))
            if si >= nx_sleeve - 2:
                face.material_index = 1  # Cuff trim
            else:
                face.material_index = 0

    # 4. Create Right Sleeve (Extending outward to positive X, raised in Z)
    right_sleeve_verts = {}
    for sj in range(ny_sleeve + 1):
        j_torso = j_armpit + sj
        right_sleeve_verts[(0, sj)] = torso_verts[(nx_torso, j_torso)]

    for si in range(1, nx_sleeve + 1):
        u = si / nx_sleeve
        for sj in range(ny_sleeve + 1):
            v_att = right_sleeve_verts[(0, sj)].co
            v_ratio = sj / ny_sleeve

            x = v_att.x + u * 0.42
            y = v_att.y - u * 0.08 + (v_ratio - 0.5) * 0.03 * u

            arm_lift = 0.050 * math.sin(u * math.pi * 0.85)
            arm_cross_arch = 0.012 * math.sin(v_ratio * math.pi)
            arm_wrinkles = 0.003 * math.sin(u * 30.0 + sj * 5.0)

            z = v_att.z + arm_lift + arm_cross_arch + arm_wrinkles

            v = bm.verts.new(Vector((x, y, z)))
            right_sleeve_verts[(si, sj)] = v

    for si in range(nx_sleeve):
        for sj in range(ny_sleeve):
            v00 = right_sleeve_verts[(si, sj)]
            v10 = right_sleeve_verts[(si + 1, sj)]
            v11 = right_sleeve_verts[(si + 1, sj + 1)]
            v01 = right_sleeve_verts[(si, sj + 1)]

            face = bm.faces.new((v00, v10, v11, v01))
            if si >= nx_sleeve - 2:
                face.material_index = 1  # Cuff trim
            else:
                face.material_index = 0

    # Clean up isolated vertices from neck cutout
    isolated = [v for v in bm.verts if len(v.link_faces) == 0]
    bmesh.ops.delete(bm, geom=isolated, context='VERTS')

    # Convert BMesh to Mesh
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

    # Solidify Modifier for fabric thickness
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.004
    mod_solid.offset = -1.0

    # Subdivision Surface Modifier for smooth fabric curves
    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

create_shirt_garment()
