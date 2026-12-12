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

def get_top_y(x):
    """Calculates smooth Y coordinate for top edge of torso (neck curve + sloped shoulders)."""
    abs_x = abs(x)
    r_neck = 0.09
    x_shoulder_tip = 0.25
    y_neck_bottom = 0.14
    y_shoulder_in = 0.26
    y_shoulder_out = 0.19

    if abs_x <= r_neck:
        # Smooth rounded front neck cutout curve
        s = abs_x / r_neck
        return y_neck_bottom + (y_shoulder_in - y_neck_bottom) * (1.0 - math.cos(s * math.pi * 0.5))
    else:
        # Realistic downward sloping shoulder seam
        s = (abs_x - r_neck) / (x_shoulder_tip - r_neck)
        return y_shoulder_in + (y_shoulder_out - y_shoulder_in) * s

def generate_shirt():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    bm = bmesh.new()

    nx_torso = 20
    ny_torso = 24
    j_armpit = 14  # Row index where armhole scye starts
    nx_sleeve = 10
    ny_sleeve = ny_torso - j_armpit  # 10 rows matching armhole seam exactly

    torso_grid = {}

    # 1. Generate Torso Vertices with Continuous Smooth Contours
    for j in range(ny_torso + 1):
        v_frac = j / ny_torso

        for i in range(nx_torso + 1):
            u_frac = i / nx_torso
            # Map u_frac [-0.5 .. 0.5]
            u_sym = u_frac - 0.5

            if j <= j_armpit:
                # Lower & Mid Torso (Hem up to Armpit)
                v_low = j / j_armpit
                y_pos = -0.38 + v_low * 0.43  # Y from -0.38 to +0.05
                # Waist taper curve
                half_w = 0.22 * (1.0 - 0.04 * math.sin(v_low * math.pi))
                x_pos = u_sym * 2.0 * half_w
            else:
                # Upper Torso (Armholes, Chest, Shoulders & Neck)
                v_up = (j - j_armpit) / (ny_torso - j_armpit)
                # Curved armhole (scye) width expansion up to shoulder tip
                half_w = 0.21 + 0.04 * (v_up ** 1.3)
                x_pos = u_sym * 2.0 * half_w

                # Interpolate Y between armpit level (0.05) and top contour (y_top)
                y_top_val = get_top_y(x_pos)
                y_pos = 0.05 + v_up * (y_top_val - 0.05)

            # Base resting height on flat surface
            z_pos = 0.008

            v = bm.verts.new((x_pos, y_pos, z_pos))
            torso_grid[(i, j)] = v

    # 2. Build Torso Faces
    for j in range(ny_torso):
        for i in range(nx_torso):
            v00 = torso_grid[(i, j)]
            v10 = torso_grid[(i + 1, j)]
            v11 = torso_grid[(i + 1, j + 1)]
            v01 = torso_grid[(i, j + 1)]

            face = bm.faces.new((v00, v10, v11, v01))
            if j == 0:
                face.material_index = 1  # Dark trim on bottom hem
            else:
                face.material_index = 0

    # 3. Ribbed Collar Band (Smooth Annular Trim around Neckline Cutout)
    neck_verts = []
    for i in range(nx_torso + 1):
        v = torso_grid[(i, ny_torso)]
        if abs(v.co.x) <= 0.095:
            neck_verts.append((i, v))

    band_inner_verts = []
    for i, v in neck_verts:
        # Inset direction towards neck center (0.0, 0.20)
        dir_x = 0.0 - v.co.x
        dir_y = 0.20 - v.co.y
        dist = math.hypot(dir_x, dir_y)
        if dist > 0.0001:
            dir_x /= dist
            dir_y /= dist

        inset_dist = 0.016
        in_x = v.co.x + dir_x * inset_dist
        in_y = v.co.y + dir_y * inset_dist
        in_z = v.co.z + 0.004  # Raised collar band profile

        v_inner = bm.verts.new((in_x, in_y, in_z))
        band_inner_verts.append((i, v_inner))

    # Connect Collar Band Faces
    for idx in range(len(neck_verts) - 1):
        v_out_curr = neck_verts[idx][1]
        v_out_next = neck_verts[idx + 1][1]
        v_in_curr = band_inner_verts[idx][1]
        v_in_next = band_inner_verts[idx + 1][1]

        face = bm.faces.new((v_out_curr, v_out_next, v_in_next, v_in_curr))
        face.material_index = 1  # Dark patterned trim

    # 4. Generate Left Sleeve (Seamlessly Attached to Torso Armhole Seam)
    left_sleeve_grid = {}
    for si in range(nx_sleeve + 1):
        su = si / nx_sleeve
        for sj in range(ny_sleeve + 1):
            sv = sj / ny_sleeve
            j_torso = j_armpit + sj

            if si == 0:
                # Seam directly shares vertices with torso armhole
                left_sleeve_grid[(si, sj)] = torso_grid[(0, j_torso)]
            else:
                v_torso = torso_grid[(0, j_torso)]
                
                # Cuff endpoint calculation (angled slightly downward, tapered)
                cuff_bot_x, cuff_bot_y = -0.40, -0.01
                cuff_top_x, cuff_top_y = -0.44, 0.12
                
                cuff_x = cuff_bot_x + sv * (cuff_top_x - cuff_bot_x)
                cuff_y = cuff_bot_y + sv * (cuff_top_y - cuff_bot_y)

                x_pos = v_torso.co.x + su * (cuff_x - v_torso.co.x)
                y_pos = v_torso.co.y + su * (cuff_y - v_torso.co.y)
                
                # Sleeve height & soft cross-sectional curve
                z_base = v_torso.co.z
                z_pos = z_base + 0.002

                v = bm.verts.new((x_pos, y_pos, z_pos))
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

    # 5. Generate Right Sleeve (Seamlessly Attached to Right Armhole)
    right_sleeve_grid = {}
    for si in range(nx_sleeve + 1):
        su = si / nx_sleeve
        for sj in range(ny_sleeve + 1):
            sv = sj / ny_sleeve
            j_torso = j_armpit + sj

            if si == 0:
                right_sleeve_grid[(si, sj)] = torso_grid[(nx_torso, j_torso)]
            else:
                v_torso = torso_grid[(nx_torso, j_torso)]

                cuff_bot_x, cuff_bot_y = 0.40, -0.01
                cuff_top_x, cuff_top_y = 0.44, 0.12
                
                cuff_x = cuff_bot_x + sv * (cuff_top_x - cuff_bot_x)
                cuff_y = cuff_bot_y + sv * (cuff_top_y - cuff_bot_y)

                x_pos = v_torso.co.x + su * (cuff_x - v_torso.co.x)
                y_pos = v_torso.co.y + su * (cuff_y - v_torso.co.y)
                z_pos = v_torso.co.z + 0.002

                v = bm.verts.new((x_pos, y_pos, z_pos))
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

    # 6. Apply Natural Fabric Draping & Raised Arm Elevation
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        abs_x = abs(x)

        if abs_x > 0.22:
            # Raised arms: natural gentle smooth lift off the flat surface
            su_arm = min(1.0, (abs_x - 0.22) / 0.20)
            arm_lift = 0.032 * math.sin(su_arm * math.pi * 0.8)
            
            # Subtle natural sleeve cross-section curvature
            sleeve_arch = 0.006 * math.sin(((y + 0.01) / 0.14) * math.pi)
            v.co.z += arm_lift + max(0.0, sleeve_arch)
            
            # Very fine sleeve fabric ripple
            v.co.z += 0.0015 * math.sin(abs_x * 35.0 + y * 12.0)
        else:
            # Main chest fullness & natural flat lay draping
            torso_fullness = 0.012 * (1.0 - (x / 0.23) ** 2) * (1.0 - ((y + 0.05) / 0.35) ** 2)
            v.co.z += max(0.0, torso_fullness)

            # Soft horizontal fabric folds on stomach
            stomach_fold = 0.002 * math.sin(y * 22.0 + x * 4.0) * (1.0 - abs_x / 0.23)
            v.co.z += stomach_fold

        # Subtle underarm tension folds radiating from armpits
        for armpit_x in (-0.21, 0.21):
            d_armpit = math.hypot(x - armpit_x, y - 0.05)
            tension = 0.003 * math.sin(d_armpit * 40.0) * math.exp(-d_armpit * 3.5)
            v.co.z += tension

    # Finish BMesh
    mesh = bpy.data.meshes.new("ShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Assign Materials
    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Add Solidify Modifier for realistic cloth thickness
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0025
    mod_solid.offset = -1.0

    # Add Subdivision Surface Modifier for smooth organic cloth curvature
    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

generate_shirt()
