import math
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def generate_auger_shell_mesh():
    # Structural parameters
    H = 3.4  # Total shell height
    N_whorls = 15.5  # Number of spiral turns
    theta_max = N_whorls * 2.0 * math.pi
    R_base = 0.44  # Maximum radius at shell base

    num_u = 360  # Resolution along length of spiral
    num_v = 32  # Resolution around whorl cross-section

    verts = []
    faces = []
    colors = []

    for i in range(num_u):
        t = (i + 1) / num_u  # Parameter from ~0 (apex) to 1 (base)

        theta = t * theta_max

        # Height along shell axis (tapering from apex to base)
        z_center = H * (1.0 - math.pow(t, 0.92)) - (H / 2.0)

        # Distance of whorl center from central axis
        r_center = R_base * math.pow(t, 1.06)

        # Whorl cross-section dimensions
        step_z = (H / N_whorls) * 0.60 * math.pow(t, 0.06)
        r_radial = r_center * 0.52

        # Axial rib parameters (vertical ridges along whorls)
        num_ribs = 20.0
        rib_freq = num_ribs * (theta / theta_max) * N_whorls

        for j in range(num_v):
            v_frac = j / num_v
            phi = 2.0 * math.pi * v_frac  # Cross-sectional angle

            cos_phi = math.cos(phi)
            sin_phi = math.sin(phi)

            # --- Surface Detail Modulations ---

            # 1. Subsutural band (distinct raised collar near top suture of each whorl)
            band = 0.0
            if 0.5 < phi < 1.35:
                band = 0.17 * math.sin((phi - 0.5) / 0.85 * math.pi)

            # 2. Subsutural groove (subtle indentation below the band)
            groove = 0.0
            if 0.1 < phi <= 0.5:
                groove = -0.09 * math.sin((phi - 0.1) / 0.4 * math.pi)

            # 3. Curved axial ribs (costae) sweeping gracefully across whorls
            rib_phase = rib_freq - 1.55 * phi
            outer_mask = max(0.0, math.cos(phi - 0.15))
            rib = (
                0.13
                * math.pow(outer_mask, 1.3)
                * math.cos(rib_phase)
                * math.pow(t, 0.18)
            )

            # 4. Fine spiral striae (horizontal growth lines)
            striae = 0.02 * outer_mask * math.sin(55.0 * t + 4.0 * phi)

            # Aperture flaring near lower end
            aperture_flare = 1.0
            if t > 0.91:
                aperture_flare += 0.38 * math.pow((t - 0.91) / 0.09, 2.0)

            # Total radial and vertical offsets
            dr = (
                r_radial
                * aperture_flare
                * (1.0 + band + groove + rib + striae)
            )
            dz = step_z * (1.0 + 0.35 * band + 0.35 * rib)

            # 3D spatial position
            r_total = r_center + dr * cos_phi

            # Form inner columella pillar on inside-facing profile
            if cos_phi < -0.25:
                r_col = r_center * 0.24
                blend = math.pow((-cos_phi - 0.25) / 0.75, 2.0)
                r_total = (1.0 - blend) * r_total + blend * r_col

            x = r_total * math.cos(theta)
            y = r_total * math.sin(theta)
            z = z_center + dz * sin_phi

            # Base siphonal canal notch pulling downward at lower aperture
            if t > 0.93 and sin_phi < -0.4:
                notch_factor = (t - 0.93) / 0.07
                z -= 0.22 * notch_factor * (-sin_phi)

            verts.append((x, y, z))

            # --- Brown-and-Cream Surface Growth Pattern Colors ---
            pattern = math.sin(rib_phase * 0.5 + 1.3 * math.sin(rib_phase * 0.5))
            pattern += 0.28 * math.sin(110.0 * t + phi)

            # Suture accent line
            if phi > 1.35 or phi < -1.35:
                pattern -= 0.35

            # Color palettes: Ivory Cream, Warm Caramel, Deep Chestnut Brown
            if pattern > 0.25:
                # Deep chestnut brown flammule
                f = min(1.0, (pattern - 0.25) / 0.75)
                r_c = 0.34 * (1.0 - f) + 0.22 * f
                g_c = 0.18 * (1.0 - f) + 0.10 * f
                b_c = 0.09 * (1.0 - f) + 0.05 * f
            elif pattern > -0.15:
                # Warm amber/caramel transition
                f = (pattern + 0.15) / 0.4
                r_c = 0.85 * (1.0 - f) + 0.58 * f
                g_c = 0.75 * (1.0 - f) + 0.36 * f
                b_c = 0.60 * (1.0 - f) + 0.18 * f
            else:
                # Cream / Ivory base surface
                r_c = 0.93
                g_c = 0.87
                b_c = 0.77

            # Subtle natural color variation along spiral growth
            r_c = max(0.0, min(1.0, r_c + 0.02 * math.sin(25.0 * theta)))
            g_c = max(0.0, min(1.0, g_c + 0.015 * math.sin(25.0 * theta)))
            b_c = max(0.0, min(1.0, b_c + 0.015 * math.sin(25.0 * theta)))

            colors.append((r_c, g_c, b_c, 1.0))

    # Add pointed apical tip vertex
    apex_idx = len(verts)
    verts.append((0.0, 0.0, H / 2.0 + 0.06))
    colors.append((0.92, 0.86, 0.76, 1.0))

    # Construct topology faces
    # Apex cap triangles
    for j in range(num_v):
        j_next = (j + 1) % num_v
        faces.append((apex_idx, j, j_next))

    # Quad faces looping around spiraling tube
    for i in range(num_u - 1):
        row1 = i * num_v
        row2 = (i + 1) * num_v
        for j in range(num_v):
            j_next = (j + 1) % num_v
            v1 = row1 + j
            v2 = row1 + j_next
            v3 = row2 + j_next
            v4 = row2 + j
            faces.append((v1, v4, v3, v2))

    return verts, faces, colors


def create_auger_shell():
    clear_scene()

    verts, faces, colors = generate_auger_shell_mesh()

    # Create mesh and object
    mesh = bpy.data.meshes.new("AugerShellMesh")
    mesh.from_pydata(verts, [], faces)

    # Assign smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Assign vertex colors (Blender 5.0 API)
    color_attr = mesh.color_attributes.new(
        name="Color", type="FLOAT_COLOR", domain="POINT"
    )
    for i, col in enumerate(colors):
        color_attr.data[i].color = col

    obj = bpy.data.objects.new("AugerShell", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # --- Procedural Material Setup ---
    mat = bpy.data.materials.new(name="AugerShellMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Shader Nodes
    node_attr = nodes.new(type="ShaderNodeColorAttribute")
    node_attr.attribute_name = "Color"

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.inputs["Roughness"].default_value = 0.22
    if "Coat Weight" in node_bsdf.inputs:
        node_bsdf.inputs["Coat Weight"].default_value = 0.35

    node_out = nodes.new(type="ShaderNodeOutputMaterial")

    # Connect material nodes
    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    obj.data.materials.append(mat)

    # --- Modifiers ---
    # 1. Solidify modifier for realistic shell wall thickness
    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.012
    solid.offset = -1.0
    solid.use_rim = True

    # 2. Subdivision Surface for organic smoothness
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Rotate object slightly to display nicely from a three-quarter perspective
    obj.rotation_euler = (
        math.radians(22),
        math.radians(-14),
        math.radians(40),
    )


create_auger_shell()
