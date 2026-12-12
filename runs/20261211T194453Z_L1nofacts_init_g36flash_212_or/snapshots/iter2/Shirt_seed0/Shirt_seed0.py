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
        bsdf_pink.inputs['Roughness'].default_value = 0.60
        if 'Subsurface Weight' in bsdf_pink.inputs:
            bsdf_pink.inputs['Subsurface Weight'].default_value = 0.05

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
    color_ramp.color_ramp.elements[0].color = (0.08, 0.07, 0.10, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.65
    color_ramp.color_ramp.elements[1].color = (0.20, 0.16, 0.22, 1.0)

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

    nx = 26
    ny = 34

    # 1. Generate Torso Grid Vertices
    verts_grid = []
    for j in range(ny + 1):
        v_row = []
        v_frac = j / ny
        y_raw = -0.50 + v_frac * 0.82

        for i in range(nx + 1):
            u_frac = i / nx
            x_raw = -0.26 + u_frac * 0.52

            # Apply subtle waist taper and shoulder slope
            abs_x = abs(x_raw)
            x_pos = x_raw
            if 0.25 < v_frac < 0.65:
                # waist taper
                x_pos *= (1.0 - 0.035 * math.sin((v_frac - 0.25) / 0.40 * math.pi))

            y_pos = y_raw
            if v_frac > 0.70 and abs_x > 0.10:
                # shoulder slope downwards
                slope_factor = ((abs_x - 0.10) / 0.16) ** 1.5
                y_pos -= 0.045 * slope_factor

            v = bm.verts.new((x_pos, y_pos, 0.0))
            v_row.append(v)
        verts_grid.append(v_row)

    # 2. Build Torso Faces
    torso_faces = []
    for j in range(ny):
        for i in range(nx):
            v00 = verts_grid[j][i]
            v10 = verts_grid[j][i + 1]
            v11 = verts_grid[j + 1][i + 1]
            v01 = verts_grid[j + 1][i]
            face = bm.faces.new((v00, v10, v11, v01))
            face.material_index = 0
            torso_faces.append((i, j, face))

    # Bottom hem trim
    for i, j, face in torso_faces:
        if j == 0:
            face.material_index = 1

    # 3. Clean Smooth Neck Cutout & Collar Trim Loop
    faces_to_delete = []
    neck_center_x, neck_center_y = 0.0, 0.21
    ellipse_rx, ellipse_ry = 0.088, 0.068

    for i, j, face in torso_faces:
        fc_x = sum(v.co.x for v in face.verts) / 4.0
        fc_y = sum(v.co.y for v in face.verts) / 4.0

        dx = fc_x / ellipse_rx
        dy = (fc_y - neck_center_y) / ellipse_ry
        if dx * dx + dy * dy < 1.0:
            faces_to_delete.append(face)

    bmesh.ops.delete(bm, geom=faces_to_delete, context='FACES')

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Identify boundary vertices around the neck hole
    neck_boundary_verts = []
    for v in bm.verts:
        if v.is_boundary:
            dx = v.co.x / (ellipse_rx * 1.35)
            dy = (v.co.y - neck_center_y) / (ellipse_ry * 1.35)
            if dx * dx + dy * dy < 1.0:
                neck_boundary_verts.append(v)

    # Sort boundary vertices counter-clockwise around neck center
    neck_boundary_verts.sort(key=lambda v: math.atan2(v.co.y - neck_center_y, v.co.x))

    # Snap outer collar boundary vertices to a clean elliptical curve
    for v in neck_boundary_verts:
        ang = math.atan2(v.co.y - neck_center_y, v.co.x)
        v.co.x = ellipse_rx * math.cos(ang)
        v.co.y = neck_center_y + ellipse_ry * math.sin(ang)

    # Relax nearby interior grid vertices for smooth mesh topology
    for _ in range(4):
        for v in bm.verts:
            if not v.is_boundary:
                d = math.hypot(v.co.x, v.co.y - neck_center_y)
                if d < 0.22:
                    neighbors = [e.other_vert(v) for e in v.link_edges]
                    if neighbors:
                        avg_x = sum(n.co.x for n in neighbors) / len(neighbors)
                        avg_y = sum(n.co.y for n in neighbors) / len(neighbors)
                        v.co.x = v.co.x * 0.5 + avg_x * 0.5
                        v.co.y = v.co.y * 0.5 + avg_y * 0.5

    # Construct clean, continuous quad band for collar trim
    rx_inner = 0.072
    ry_inner = 0.052
    inner_collar_verts = []
    for v in neck_boundary_verts:
        ang = math.atan2(v.co.y - neck_center_y, v.co.x)
        in_x = rx_inner * math.cos(ang)
        in_y = neck_center_y + ry_inner * math.sin(ang)
        nv = bm.verts.new((in_x, in_y, v.co.z))
        inner_collar_verts.append(nv)

    num_neck = len(neck_boundary_verts)
    if num_neck >= 3:
        for k in range(num_neck):
            k_next = (k + 1) % num_neck
            v_out1 = neck_boundary_verts[k]
            v_out2 = neck_boundary_verts[k_next]
            v_in2 = inner_collar_verts[k_next]
            v_in1 = inner_collar_verts[k]
            collar_face = bm.faces.new((v_out1, v_out2, v_in2, v_in1))
            collar_face.material_index = 1

    # 4. Extrude Attached Sleeves directly from torso armhole boundary
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    right_arm_verts = []
    left_arm_verts = []

    for v in bm.verts:
        if v.is_boundary:
            # Right armhole boundary region
            if v.co.x > 0.21 and 0.02 < v.co.y < 0.28:
                right_arm_verts.append(v)
            # Left armhole boundary region
            elif v.co.x < -0.21 and 0.02 < v.co.y < 0.28:
                left_arm_verts.append(v)

    # Sort vertically from bottom to top
    right_arm_verts.sort(key=lambda v: v.co.y)
    left_arm_verts.sort(key=lambda v: v.co.y)

    num_sleeve_steps = 12

    # Extrude Right Sleeve
    if len(right_arm_verts) >= 2:
        prev_verts = right_arm_verts
        base_coords = [v.co.copy() for v in right_arm_verts]

        for step in range(1, num_sleeve_steps + 1):
            t = step / num_sleeve_steps
            new_verts = []
            for k, v_orig_co in enumerate(base_coords):
                ext_x = v_orig_co.x + t * 0.38
                ext_y = v_orig_co.y - t * 0.09
                ext_z = v_orig_co.z
                nv = bm.verts.new((ext_x, ext_y, ext_z))
                new_verts.append(nv)

            for k in range(len(prev_verts) - 1):
                f = bm.faces.new((prev_verts[k], new_verts[k], new_verts[k + 1], prev_verts[k + 1]))
                f.material_index = 1 if step == num_sleeve_steps else 0

            prev_verts = new_verts

    # Extrude Left Sleeve
    if len(left_arm_verts) >= 2:
        prev_verts = left_arm_verts
        base_coords = [v.co.copy() for v in left_arm_verts]

        for step in range(1, num_sleeve_steps + 1):
            t = step / num_sleeve_steps
            new_verts = []
            for k, v_orig_co in enumerate(base_coords):
                ext_x = v_orig_co.x - t * 0.38
                ext_y = v_orig_co.y - t * 0.09
                ext_z = v_orig_co.z
                nv = bm.verts.new((ext_x, ext_y, ext_z))
                new_verts.append(nv)

            for k in range(len(prev_verts) - 1):
                f = bm.faces.new((prev_verts[k], prev_verts[k + 1], new_verts[k + 1], new_verts[k]))
                f.material_index = 1 if step == num_sleeve_steps else 0

            prev_verts = new_verts

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # 5. Apply 3D Cloth Shaping, Raised Arms & Organic Wrinkles
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        abs_x = abs(x)

        # Raised arms elevation
        if abs_x > 0.23:
            arm_t = min(1.0, max(0.0, (abs_x - 0.23) / 0.40))
            # Lift arms smoothly above surface
            arm_lift = 0.042 * math.sin(arm_t * math.pi * 0.85)
            # Arch cross section
            cross_arch = 0.008 * math.sin(arm_t * math.pi)
            v.co.z += arm_lift + cross_arch
        else:
            # Soft torso arch
            torso_drape = 0.012 * (1.0 - (x / 0.26) ** 2) * (1.0 - ((y + 0.1) / 0.45) ** 2)
            v.co.z += max(0.0, torso_drape)

        # Shoulder height transition contour
        if 0.12 < abs_x <= 0.25 and y > 0.05:
            s_t = (abs_x - 0.12) / 0.13
            v.co.z += 0.015 * math.sin(s_t * math.pi)

        # Cloth wrinkles radiating from armpits
        d_l = math.hypot(x + 0.23, y - 0.05)
        d_r = math.hypot(x - 0.23, y - 0.05)
        tension = 0.004 * (
            math.sin(d_l * 32.0) * math.exp(-d_l * 2.8) +
            math.sin(d_r * 32.0) * math.exp(-d_r * 2.8)
        )
        v.co.z += tension

        # Stomach horizontal fold waves
        if abs_x <= 0.24:
            stomach_fold = 0.003 * math.sin(y * 28.0 + x * 6.0) * (1.0 - abs_x / 0.26)
            v.co.z += stomach_fold

        # Sleeve ripples
        if abs_x > 0.23:
            sleeve_fold = 0.0035 * math.sin(abs_x * 36.0 + y * 12.0)
            v.co.z += sleeve_fold

    # Collar trim Z offset
    for f in bm.faces:
        if f.material_index == 1:
            for v in f.verts:
                if abs(v.co.x) < 0.22 and v.co.y > 0.08:
                    v.co.z += 0.0025

    # Finalize Mesh
    mesh = bpy.data.meshes.new("ShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Assign Materials
    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Add Modifiers for physical fabric realism
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0028
    mod_solid.offset = -1.0

    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

generate_shirt()
