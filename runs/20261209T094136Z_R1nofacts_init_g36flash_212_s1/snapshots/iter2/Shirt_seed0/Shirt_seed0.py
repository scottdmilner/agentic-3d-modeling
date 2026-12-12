import math
import bpy
import bmesh
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    # Light blush pink main fabric material
    mat_pink = bpy.data.materials.new(name="Pink_Blush_Fabric")
    mat_pink.use_nodes = True
    nodes_pink = mat_pink.node_tree.nodes
    bsdf_pink = nodes_pink.get("Principled BSDF")
    if bsdf_pink:
        bsdf_pink.inputs['Base Color'].default_value = (0.92, 0.67, 0.73, 1.0)
        bsdf_pink.inputs['Roughness'].default_value = 0.60
        if 'Subsurface Weight' in bsdf_pink.inputs:
            bsdf_pink.inputs['Subsurface Weight'].default_value = 0.05

    # Dark patterned trim material for collar, cuffs, and hem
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
    color_ramp.color_ramp.elements[1].color = (0.22, 0.17, 0.22, 1.0)

    links_trim.new(tex_coord.outputs['Object'], wave_tex.inputs['Vector'])
    links_trim.new(wave_tex.outputs['Color'], color_ramp.inputs['Fac'])

    if bsdf_trim:
        links_trim.new(color_ramp.outputs['Color'], bsdf_trim.inputs['Base Color'])
        bsdf_trim.inputs['Roughness'].default_value = 0.40

    return mat_pink, mat_trim

def get_outer_perimeter_point(i, n_around):
    """
    Computes a smooth, realistic anatomical perimeter for a laid-flat shirt body.
    Includes sloped shoulders, rounded armhole scye curves, tapered waist, and hem.
    """
    # Map index 0..n_around to symmetric right (0..24) and left (24..48)
    n_half = n_around // 2
    is_left = i > n_half
    idx = (n_around - i) if is_left else i

    # Landmark segment distribution across 24 steps
    # 0..5: Shoulder slope
    # 5..10: Armhole scye curve
    # 10..17: Side seam with waist contour
    # 17..24: Bottom hem
    if idx <= 5:
        t = idx / 5.0
        x = 0.09 + t * (0.28 - 0.09)
        # Downward angled shoulder slope (~15 degrees)
        y = 0.27 - t * 0.06 - 0.008 * math.sin(t * math.pi)
    elif idx <= 10:
        t = (idx - 5) / 5.0
        # Smooth inward armhole curve (scye arc)
        shoulder_tip = (0.28, 0.21)
        armpit = (0.21, 0.06)
        x = (1.0 - t) * shoulder_tip[0] + t * armpit[0] - 0.035 * math.sin(t * math.pi)
        y = (1.0 - t) * shoulder_tip[1] + t * armpit[1]
    elif idx <= 17:
        t = (idx - 10) / 7.0
        # Side seam with subtle waist tapering
        x = 0.21 - 0.022 * math.sin(t * math.pi)
        y = 0.06 - t * 0.48
    else:
        t = (idx - 17) / 7.0
        # Bottom hem curve
        x = (1.0 - t) * 0.21
        y = -0.42 - t * 0.01 - 0.006 * math.sin(t * math.pi)

    if is_left:
        x = -x

    return Vector((x, y))

def generate_shirt():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    bm = bmesh.new()

    N_AROUND = 48
    N_RINGS = 12
    N_SLEEVE_STEPS = 10
    SLEEVE_LENGTH = 0.32

    # 1. Generate Collar & Neckline (Smooth Oval Curved Cutout)
    neck_center = Vector((0.0, 0.185))
    rx_inner, ry_inner = 0.085, 0.068
    collar_width = 0.016

    inner_neck_verts = []
    outer_collar_verts = []

    for i in range(N_AROUND):
        angle = math.pi / 2.0 - (2.0 * math.pi * i / N_AROUND)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        # Inner neck edge
        x_in = neck_center.x + rx_inner * cos_a
        y_in = neck_center.y + ry_inner * sin_a
        v_in = bm.verts.new((x_in, y_in, 0.006))
        inner_neck_verts.append(v_in)

        # Outer collar band edge
        rx_out = rx_inner + collar_width
        ry_out = ry_inner + collar_width
        x_out = neck_center.x + rx_out * cos_a
        y_out = neck_center.y + ry_out * sin_a
        v_out = bm.verts.new((x_out, y_out, 0.009))
        outer_collar_verts.append(v_out)

    # Collar Band Quad Faces (Tagged as Trim Material)
    for i in range(N_AROUND):
        i_next = (i + 1) % N_AROUND
        f = bm.faces.new((
            inner_neck_verts[i],
            outer_collar_verts[i],
            outer_collar_verts[i_next],
            inner_neck_verts[i_next]
        ))
        f.material_index = 1

    # 2. Generate Torso Radial Grid (Connecting Collar to Body Perimeter)
    torso_grid = []  # Matrix [r][i] of bmesh vertices
    torso_grid.append(outer_collar_verts)

    for r in range(1, N_RINGS + 1):
        t_ring = r / N_RINGS
        ring_verts = []
        for i in range(N_AROUND):
            p_col = outer_collar_verts[i].co.xy
            p_out = get_outer_perimeter_point(i, N_AROUND)
            
            p_curr = (1.0 - t_ring) * p_col + t_ring * p_out
            x, y = p_curr.x, p_curr.y

            # Organic cloth height field (smooth draping & armpit tension wrinkles)
            x_norm = x / 0.22
            y_norm = (y + 0.1) / 0.35
            drape = 0.013 * max(0.0, 1.0 - x_norm**2) * max(0.0, 1.0 - y_norm**2)

            d_l_armpit = math.hypot(x + 0.21, y - 0.06)
            d_r_armpit = math.hypot(x - 0.21, y - 0.06)
            tension = 0.003 * (
                math.sin(d_l_armpit * 35.0) * math.exp(-d_l_armpit * 4.0) +
                math.sin(d_r_armpit * 35.0) * math.exp(-d_r_armpit * 4.0)
            )

            z = 0.004 + drape + tension
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)

        torso_grid.append(ring_verts)

    # Build Torso Faces
    for r in range(N_RINGS):
        for i in range(N_AROUND):
            i_next = (i + 1) % N_AROUND
            v00 = torso_grid[r][i]
            v10 = torso_grid[r + 1][i]
            v11 = torso_grid[r + 1][i_next]
            v01 = torso_grid[r][i_next]

            f = bm.faces.new((v00, v10, v11, v01))

            # Tag bottom hem edge faces with dark patterned trim
            if r == N_RINGS - 1 and (17 <= i <= 30):
                f.material_index = 1
            else:
                f.material_index = 0

    # 3. Generate Sleeves Attached Seamlessly to Curved Armholes
    def create_sleeve(armhole_indices, direction_vec, is_right_side):
        armhole_verts = [torso_grid[N_RINGS][idx] for idx in armhole_indices]
        c_x = sum(v.co.x for v in armhole_verts) / len(armhole_verts)
        c_y = sum(v.co.y for v in armhole_verts) / len(armhole_verts)
        c_z = sum(v.co.z for v in armhole_verts) / len(armhole_verts)
        armhole_center = Vector((c_x, c_y, c_z))

        sleeve_rows = [armhole_verts]

        for step in range(1, N_SLEEVE_STEPS + 1):
            u = step / N_SLEEVE_STEPS
            row_verts = []

            # Raised sleeve height curve (lifted off surface)
            arm_lift = 0.042 * math.sin(u * math.pi * 0.82)
            taper = 1.0 - 0.16 * u

            for k, base_v in enumerate(armhole_verts):
                rel = base_v.co - armhole_center
                pos = armhole_center + direction_vec * (u * SLEEVE_LENGTH) + rel * taper
                
                # Soft sleeve wrinkle ripples
                ripple = 0.003 * math.sin(u * 18.0 + k * 1.2)
                pos.z = base_v.co.z + arm_lift + ripple

                v = bm.verts.new(pos)
                row_verts.append(v)

            sleeve_rows.append(row_verts)

        # Build Sleeve Faces
        n_seg = len(armhole_verts) - 1
        for s in range(N_SLEEVE_STEPS):
            for k in range(n_seg):
                v00 = sleeve_rows[s][k]
                v10 = sleeve_rows[s + 1][k]
                v11 = sleeve_rows[s + 1][k + 1]
                v01 = sleeve_rows[s][k + 1]

                if is_right_side:
                    f = bm.faces.new((v00, v10, v11, v01))
                else:
                    f = bm.faces.new((v00, v01, v11, v10))

                # Tag Cuff Trim at the end of the sleeve
                if s == N_SLEEVE_STEPS - 1:
                    f.material_index = 1
                else:
                    f.material_index = 0

    # Right Sleeve (Armhole indices 5 to 10 along torso perimeter)
    dir_right = Vector((math.cos(-0.32), math.sin(-0.32), 0.0))
    create_sleeve(range(5, 11), dir_right, is_right_side=True)

    # Left Sleeve (Armhole indices 38 to 43 along torso perimeter)
    dir_left = Vector((-math.cos(-0.32), math.sin(-0.32), 0.0))
    create_sleeve(range(38, 44), dir_left, is_right_side=False)

    # 4. Finalize Mesh Data & Objects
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

    # Modifiers for realistic fabric thickness & smooth curvature
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0035
    mod_solid.offset = -1.0

    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

generate_shirt()
