import math
import bpy
import bmesh
from mathutils import Vector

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
        bsdf_pink.inputs['Base Color'].default_value = (0.91, 0.65, 0.72, 1.0)
        bsdf_pink.inputs['Roughness'].default_value = 0.65
        if 'Subsurface Weight' in bsdf_pink.inputs:
            bsdf_pink.inputs['Subsurface Weight'].default_value = 0.04

    # Dark patterned trim material
    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    nodes_trim = mat_trim.node_tree.nodes
    links_trim = mat_trim.node_tree.links
    bsdf_trim = nodes_trim.get("Principled BSDF")

    tex_coord = nodes_trim.new('ShaderNodeTexCoord')
    wave_tex = nodes_trim.new('ShaderNodeTexWave')
    wave_tex.inputs['Scale'].default_value = 140.0
    wave_tex.inputs['Distortion'].default_value = 1.5

    color_ramp = nodes_trim.new('ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.35
    color_ramp.color_ramp.elements[0].color = (0.10, 0.09, 0.12, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.65
    color_ramp.color_ramp.elements[1].color = (0.22, 0.18, 0.23, 1.0)

    links_trim.new(tex_coord.outputs['Object'], wave_tex.inputs['Vector'])
    links_trim.new(wave_tex.outputs['Color'], color_ramp.inputs['Fac'])

    if bsdf_trim:
        links_trim.new(color_ramp.outputs['Color'], bsdf_trim.inputs['Base Color'])
        bsdf_trim.inputs['Roughness'].default_value = 0.45

    return mat_pink, mat_trim

def is_in_neck_cutout(x, y):
    # Elliptical cutout for crew neck
    dx = x / 0.105
    dy = (y - 0.25) / 0.125
    return (dx * dx + dy * dy < 1.0) and (y > 0.13)

def generate_shirt():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    bm = bmesh.new()

    nx_torso = 16
    ny_torso = 20
    nx_sleeve = 10
    ny_sleeve = 8

    torso_grid = {}

    # 1. Generate Torso Vertices
    for j in range(ny_torso + 1):
        v_frac = j / ny_torso
        y_base = -0.38 + v_frac * 0.66

        for i in range(nx_torso + 1):
            u_frac = i / nx_torso
            x_base = -0.25 + u_frac * 0.50

            # Subtle waist curve shaping
            waist_taper = 1.0 - 0.05 * math.sin(v_frac * math.pi)
            x_pos = x_base * waist_taper
            y_pos = y_base

            if not is_in_neck_cutout(x_pos, y_pos):
                v = bm.verts.new((x_pos, y_pos, 0.01))
                torso_grid[(i, j)] = v

    # 2. Generate Torso Faces & Tag Neck Trim
    neck_trim_faces = []
    for j in range(ny_torso):
        for i in range(nx_torso):
            v00 = torso_grid.get((i, j))
            v10 = torso_grid.get((i + 1, j))
            v11 = torso_grid.get((i + 1, j + 1))
            v01 = torso_grid.get((i, j + 1))

            if v00 and v10 and v11 and v01:
                face = bm.faces.new((v00, v10, v11, v01))
                
                # Check if neighboring cells hit neck cutout -> mark as collar trim
                has_cutout_neighbor = False
                for di, dj in [(-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (-1, 1)]:
                    ni, nj = i + di, j + dj
                    if 0 <= ni <= nx_torso and 0 <= nj <= ny_torso:
                        nx_p = (-0.25 + (ni / nx_torso) * 0.50)
                        ny_p = (-0.38 + (nj / ny_torso) * 0.66)
                        if is_in_neck_cutout(nx_p, ny_p):
                            has_cutout_neighbor = True
                            break
                
                if has_cutout_neighbor:
                    face.material_index = 1
                    neck_trim_faces.append(face)
                elif j == 0:
                    # Bottom hem trim
                    face.material_index = 1
                else:
                    face.material_index = 0

    # 3. Generate Left Sleeve
    left_sleeve_grid = {}
    for si in range(nx_sleeve + 1):
        su = si / nx_sleeve
        for sj in range(ny_sleeve + 1):
            sv = sj / ny_sleeve
            j_torso = (ny_torso - ny_sleeve) + sj

            if si == 0:
                left_sleeve_grid[(si, sj)] = torso_grid[(0, j_torso)]
            else:
                x_pos = -0.25 - su * 0.28
                y_top = 0.28 - su * 0.05
                y_bot = 0.02 - su * 0.01
                y_pos = y_bot + sv * (y_top - y_bot)

                v = bm.verts.new((x_pos, y_pos, 0.01))
                left_sleeve_grid[(si, sj)] = v

    for si in range(nx_sleeve):
        for sj in range(ny_sleeve):
            v00 = left_sleeve_grid[(si, sj)]
            v10 = left_sleeve_grid[(si + 1, sj)]
            v11 = left_sleeve_grid[(si + 1, sj + 1)]
            v01 = left_sleeve_grid[(si, sj + 1)]

            face = bm.faces.new((v00, v10, v11, v01))
            if si == nx_sleeve - 1:
                face.material_index = 1  # Cuff trim
            else:
                face.material_index = 0

    # 4. Generate Right Sleeve
    right_sleeve_grid = {}
    for si in range(nx_sleeve + 1):
        su = si / nx_sleeve
        for sj in range(ny_sleeve + 1):
            sv = sj / ny_sleeve
            j_torso = (ny_torso - ny_sleeve) + sj

            if si == 0:
                right_sleeve_grid[(si, sj)] = torso_grid[(nx_torso, j_torso)]
            else:
                x_pos = 0.25 + su * 0.28
                y_top = 0.28 - su * 0.05
                y_bot = 0.02 - su * 0.01
                y_pos = y_bot + sv * (y_top - y_bot)

                v = bm.verts.new((x_pos, y_pos, 0.01))
                right_sleeve_grid[(si, sj)] = v

    for si in range(nx_sleeve):
        for sj in range(ny_sleeve):
            v00 = right_sleeve_grid[(si, sj)]
            v10 = right_sleeve_grid[(si + 1, sj)]
            v11 = right_sleeve_grid[(si + 1, sj + 1)]
            v01 = right_sleeve_grid[(si, sj + 1)]

            face = bm.faces.new((v00, v01, v11, v10))
            if si == nx_sleeve - 1:
                face.material_index = 1  # Cuff trim
            else:
                face.material_index = 0

    # 5. Apply 3D Displacement (Raised Arms, Cloth Folds, Draping)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        abs_x = abs(x)

        # Raised arms effect (arms floating above body surface)
        if abs_x > 0.25:
            arm_ratio = (abs_x - 0.25) / 0.28
            # Arch lift up to 4.5 cm
            arm_lift = 0.045 * math.sin(arm_ratio * math.pi * 0.85)
            cross_arch = 0.012 * math.sin(((y - 0.01) / 0.26) * math.pi)
            v.co.z += arm_lift + cross_arch
        else:
            # Torso central fullness / soft draping
            torso_drape = 0.014 * (1.0 - (x / 0.25) ** 2) * (1.0 - ((y + 0.05) / 0.35) ** 2)
            v.co.z += max(0.0, torso_drape)

        # Shoulder transition height boost
        if 0.18 < abs_x <= 0.27 and y > 0.12:
            shoulder_boost = 0.02 * math.exp(-((abs_x - 0.25) ** 2) / 0.005)
            v.co.z += shoulder_boost

        # Cloth tension wrinkles radiating from armpits
        d_left_armpit = math.hypot(x + 0.25, y - 0.08)
        d_right_armpit = math.hypot(x - 0.25, y - 0.08)

        w_tension = (
            0.005 * math.sin(d_left_armpit * 36.0) * math.exp(-d_left_armpit * 2.8) +
            0.005 * math.sin(d_right_armpit * 36.0) * math.exp(-d_right_armpit * 2.8)
        )
        v.co.z += w_tension

        # Soft horizontal stomach folds
        if abs_x <= 0.25:
            w_stomach = 0.0035 * math.sin(y * 30.0 + x * 5.0) * (1.0 - abs_x / 0.25)
            v.co.z += w_stomach

        # Sleeve wrinkle ripples
        if abs_x > 0.25:
            w_sleeve = 0.004 * math.sin(abs_x * 40.0 + y * 14.0)
            v.co.z += w_sleeve

    # Slightly raise neck trim vertices for ribbed collar band depth
    for face in neck_trim_faces:
        for v in face.verts:
            v.co.z += 0.004

    # Finish BMesh
    mesh = bpy.data.meshes.new("ShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Assign Materials
    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Add Solidify Modifier for realistic fabric thickness
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = -1.0

    # Add Subdivision Surface Modifier for smooth cloth curvature
    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

generate_shirt()
