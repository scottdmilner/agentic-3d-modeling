import math
import bmesh
import bpy


def clear_scene():
    """Clear existing objects, meshes, and materials in scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_materials():
    """Create procedural shaders for the young green coconut husk and calyx/stalk."""
    # 1. Coconut Husk Material
    mat_husk = bpy.data.materials.new(name="Coconut_Husk")
    nodes_h = mat_husk.node_tree.nodes
    links_h = mat_husk.node_tree.links
    nodes_h.clear()

    output_h = nodes_h.new(type="ShaderNodeOutputMaterial")
    bsdf_h = nodes_h.new(type="ShaderNodeBsdfPrincipled")
    links_h.new(bsdf_h.outputs["BSDF"], output_h.inputs["Surface"])

    # Position-based vertical gradient setup
    tex_coord = nodes_h.new(type="ShaderNodeTexCoord")
    sep_xyz = nodes_h.new(type="ShaderNodeSeparateXYZ")
    links_h.new(tex_coord.outputs["Object"], sep_xyz.inputs["Vector"])

    # Map object Z coordinate (-0.13 to +0.13) to [0, 1]
    map_range = nodes_h.new(type="ShaderNodeMapRange")
    map_range.inputs["From Min"].default_value = -0.12
    map_range.inputs["From Max"].default_value = 0.12
    map_range.inputs["To Min"].default_value = 0.0
    map_range.inputs["To Max"].default_value = 1.0
    links_h.new(sep_xyz.outputs["Z"], map_range.inputs["Value"])

    # Color ramp transitioning from pale white-green at bottom to dark green at top
    color_ramp = nodes_h.new(type="ShaderNodeValToRGB")
    ramp = color_ramp.color_ramp
    ramp.interpolation = "LINEAR"

    # Bottom stop: pale white-green
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.72, 0.85, 0.55, 1.0)

    # Mid-lower stop: bright fresh green
    e1 = ramp.elements.new(0.35)
    e1.color = (0.18, 0.64, 0.12, 1.0)

    # Mid-upper stop: deep vibrant green
    e2 = ramp.elements.new(0.78)
    e2.color = (0.06, 0.45, 0.07, 1.0)

    # Top crown stop: slightly muted dark green
    ramp.elements[-1].position = 1.0
    ramp.elements[-1].color = (0.26, 0.48, 0.18, 1.0)

    links_h.new(map_range.outputs["Result"], color_ramp.inputs["Fac"])

    # Micro noise for subtle organic husk variation
    noise_node = nodes_h.new(type="ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = 32.0
    noise_node.inputs["Detail"].default_value = 3.0
    noise_node.inputs["Roughness"].default_value = 0.5

    mix_color = nodes_h.new(type="ShaderNodeMix")
    mix_color.data_type = "RGBA"
    mix_color.blend_type = "SOFT_LIGHT"
    mix_color.inputs["Factor"].default_value = 0.15

    links_h.new(color_ramp.outputs["Color"], mix_color.inputs["A"])
    links_h.new(noise_node.outputs["Factor"], mix_color.inputs["B"])
    links_h.new(mix_color.outputs["Result"], bsdf_h.inputs["Base Color"])

    # Smooth glossy surface finish (typical young drinking coconut)
    bsdf_h.inputs["Roughness"].default_value = 0.22
    bsdf_h.inputs["Coat Weight"].default_value = 0.30
    bsdf_h.inputs["Coat Roughness"].default_value = 0.12

    # 2. Calyx and Stalk Material
    mat_stalk = bpy.data.materials.new(name="Calyx_And_Stalk")
    nodes_s = mat_stalk.node_tree.nodes
    links_s = mat_stalk.node_tree.links
    nodes_s.clear()

    output_s = nodes_s.new(type="ShaderNodeOutputMaterial")
    bsdf_s = nodes_s.new(type="ShaderNodeBsdfPrincipled")
    links_s.new(bsdf_s.outputs["BSDF"], output_s.inputs["Surface"])

    # Pale green / beige stalk tone
    bsdf_s.inputs["Base Color"].default_value = (0.48, 0.58, 0.32, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.45

    return mat_husk, mat_stalk


def generate_green_coconut():
    clear_scene()
    mat_husk, mat_stalk = create_materials()

    bm = bmesh.new()

    # --- 1. MAIN COCONUT HUSK BODY ---
    res_u, res_v = 64, 48
    sphere_mesh = bmesh.ops.create_uvsphere(
        bm, u_segments=res_u, v_segments=res_v, radius=1.0
    )
    husk_verts = sphere_mesh["verts"]

    H = 0.26  # Total height: 26 cm
    R_max = 0.105  # Maximum radius: 10.5 cm

    for v in husk_verts:
        # Normalized Z from 0.0 (bottom) to 1.0 (top)
        z_norm = (v.co.z + 1.0) / 2.0

        # Asymmetric oval profile (wider base, gentle taper toward top)
        p_factor = math.sin(z_norm * math.pi * 0.95 + 0.08) ** 0.65
        p_taper = 1.0 - 0.22 * (z_norm - 0.35)
        r_profile = R_max * max(0.01, p_factor * p_taper)

        # Trigonous (3-sided rounded) cross-section modulation
        theta = math.atan2(v.co.y, v.co.x)
        trigonous = (
            1.0
            + 0.04 * math.cos(3 * theta)
            + 0.012 * math.cos(6 * theta + math.pi / 3)
        )

        # Three subtle suture grooves near the upper husk
        suture_mask = max(0.0, (z_norm - 0.4) / 0.6) ** 1.5
        suture_indent = 0.003 * (math.cos(3 * theta + math.pi) - 0.5)
        suture_indent = max(-0.0035, min(0.0, suture_indent)) * suture_mask

        r_final = max(0.002, r_profile * trigonous + suture_indent)

        z_pos = (z_norm - 0.5) * H

        # Crown top indentation (basin surrounding stem)
        if z_norm > 0.94:
            depress = ((z_norm - 0.94) / 0.06) ** 2 * 0.006
            z_pos -= depress
            r_final *= 1.0 - 0.15 * ((z_norm - 0.94) / 0.06)

        # Soft base flattening
        if z_norm < 0.08:
            base_flatten = (1.0 - z_norm / 0.08) ** 2 * 0.006
            z_pos += base_flatten

        v.co.x = math.cos(theta) * r_final
        v.co.y = math.sin(theta) * r_final
        v.co.z = z_pos

    # Assign husk faces to Material Slot 0
    husk_faces = list(bm.faces)
    for f in husk_faces:
        f.material_index = 0

    z_top = 0.5 * H - 0.006

    # --- 2. CROWN FLOWER SCAR & CALYX ROSING ---
    # Raised circular ring around the stem base
    ring_r_outer = 0.014
    ring_r_inner = 0.0075
    ring_height = 0.004
    seg = 24

    ring_bo, ring_bi, ring_to, ring_ti = [], [], [], []

    for i in range(seg):
        ang = i * 2 * math.pi / seg
        ca, sa = math.cos(ang), math.sin(ang)

        ring_bo.append(
            bm.verts.new((ca * ring_r_outer, sa * ring_r_outer, z_top))
        )
        ring_bi.append(
            bm.verts.new((ca * ring_r_inner, sa * ring_r_inner, z_top))
        )
        ring_to.append(
            bm.verts.new(
                (
                    ca * ring_r_outer * 0.92,
                    sa * ring_r_outer * 0.92,
                    z_top + ring_height,
                )
            )
        )
        ring_ti.append(
            bm.verts.new(
                (
                    ca * ring_r_inner * 1.05,
                    sa * ring_r_inner * 1.05,
                    z_top + ring_height,
                )
            )
        )

    for i in range(seg):
        inxt = (i + 1) % seg
        f_side_out = bm.faces.new(
            [ring_bo[i], ring_bo[inxt], ring_to[inxt], ring_to[i]]
        )
        f_top = bm.faces.new(
            [ring_to[i], ring_to[inxt], ring_ti[inxt], ring_ti[i]]
        )
        f_side_in = bm.faces.new(
            [ring_ti[i], ring_ti[inxt], ring_bi[inxt], ring_bi[i]]
        )
        for f in (f_side_out, f_top, f_side_in):
            f.material_index = 1

    # 6-Part Sepal Flower Scar Rosette (3 outer, 3 inner sepals)
    for s_idx in range(6):
        is_outer = s_idx % 2 == 0
        ang = s_idx * math.pi / 3.0
        length = 0.022 if is_outer else 0.016
        width = 0.013 if is_outer else 0.009

        ca, sa = math.cos(ang), math.sin(ang)
        px, py = -sa, ca

        r_root = ring_r_outer * 0.88
        r_mid = r_root + length * 0.5
        r_tip = r_root + length

        z_root = z_top + ring_height * 0.65
        z_mid = z_top + 0.001 - (length * 0.5) * 0.12
        z_tip = z_top - (length) * 0.22

        v_rl = bm.verts.new(
            (
                ca * r_root - px * width * 0.35,
                sa * r_root - py * width * 0.35,
                z_root,
            )
        )
        v_rr = bm.verts.new(
            (
                ca * r_root + px * width * 0.35,
                sa * r_root + py * width * 0.35,
                z_root,
            )
        )
        v_ml = bm.verts.new(
            (
                ca * r_mid - px * width * 0.5,
                sa * r_mid - py * width * 0.5,
                z_mid,
            )
        )
        v_mr = bm.verts.new(
            (
                ca * r_mid + px * width * 0.5,
                sa * r_mid + py * width * 0.5,
                z_mid,
            )
        )
        v_tip = bm.verts.new((ca * r_tip, sa * r_tip, z_tip))

        f_sepal_a = bm.faces.new([v_rl, v_rr, v_mr, v_ml])
        f_sepal_b = bm.faces.new([v_ml, v_mr, v_tip])
        for f in (f_sepal_a, f_sepal_b):
            f.material_index = 1

    # --- 3. SHORT PALE GREEN STALK ---
    stem_segs = 16
    stem_rings = 10
    stem_height = 0.035
    r_stem_base = 0.007
    r_stem_top = 0.0052

    stem_ring_verts = []
    for ring in range(stem_rings + 1):
        frac = ring / stem_rings
        sz = z_top + ring_height * 0.4 + frac * stem_height
        sr = r_stem_base + (r_stem_top - r_stem_base) * frac

        bend_x = 0.0035 * (frac**1.6)
        bend_y = 0.0015 * math.sin(frac * math.pi)

        r_verts = []
        for i in range(stem_segs):
            ang = i * 2 * math.pi / stem_segs
            cx = bend_x + math.cos(ang) * sr
            cy = bend_y + math.sin(ang) * sr
            cz = sz + math.cos(ang) * 0.0012 * frac  # Slanted top cut slope
            v = bm.verts.new((cx, cy, cz))
            r_verts.append(v)
        stem_ring_verts.append(r_verts)

    for r in range(stem_rings):
        for i in range(stem_segs):
            inxt = (i + 1) % stem_segs
            v1 = stem_ring_verts[r][i]
            v2 = stem_ring_verts[r][inxt]
            v3 = stem_ring_verts[r + 1][inxt]
            v4 = stem_ring_verts[r + 1][r] if False else stem_ring_verts[r + 1][i]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = 1

    top_cap = bm.faces.new(stem_ring_verts[stem_rings][::-1])
    top_cap.material_index = 1

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Build Object & Mesh
    mesh_data = bpy.data.meshes.new("Green_Coconut_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    obj = bpy.data.objects.new("Green_Coconut", mesh_data)
    bpy.context.collection.objects.link(obj)

    # Assign Materials to Object
    obj.data.materials.append(mat_husk)
    obj.data.materials.append(mat_stalk)

    # Set object active and shade smooth
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Add Subdivision Surface Modifier for silky smooth coconut curvature
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Center object slightly so base sits neatly near Z=0
    obj.location.z = H * 0.5 - 0.005

    return obj


# Generate the model
generate_green_coconut()
