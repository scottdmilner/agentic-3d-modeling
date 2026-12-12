import math
import bmesh
import bpy
import mathutils


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_sandstone_material():
    mat = bpy.data.materials.new(name="SandstoneMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    # Create shader nodes
    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_tex_coord = nodes.new(type="ShaderNodeTexCoord")
    node_mapping = nodes.new(type="ShaderNodeMapping")
    node_noise_strata = nodes.new(type="ShaderNodeTexNoise")
    node_noise_detail = nodes.new(type="ShaderNodeTexNoise")
    node_color_ramp = nodes.new(type="ShaderNodeValToRGB")
    node_bump = nodes.new(type="ShaderNodeBump")

    # Layout nodes
    node_output.location = (400, 0)
    node_bsdf.location = (100, 0)
    node_color_ramp.location = (-200, 100)
    node_noise_strata.location = (-500, 200)
    node_noise_detail.location = (-500, -150)
    node_mapping.location = (-750, 0)
    node_tex_coord.location = (-950, 0)
    node_bump.location = (-150, -200)

    # Strata Noise Settings
    node_noise_strata.inputs["Scale"].default_value = 2.2
    node_noise_strata.inputs["Detail"].default_value = 8.0
    node_noise_strata.inputs["Roughness"].default_value = 0.75

    # Color Ramp: Warm Reddish-Brown Earth Tones (Weathered Sandstone)
    ramp = node_color_ramp.color_ramp
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.28, 0.12, 0.08, 1.0)  # Dark terracotta crevice

    e1 = ramp.elements.new(0.32)
    e1.color = (0.52, 0.23, 0.14, 1.0)  # Warm reddish brown

    e2 = ramp.elements.new(0.68)
    e2.color = (0.70, 0.38, 0.22, 1.0)  # Sandstone rust ochre

    ramp.elements[-1].position = 1.0
    ramp.elements[-1].color = (0.82, 0.60, 0.42, 1.0)  # Desert buff / tan

    # Material Roughness
    node_bsdf.inputs["Roughness"].default_value = 0.90

    # Micro Granular Detail Bump
    node_noise_detail.inputs["Scale"].default_value = 40.0
    node_noise_detail.inputs["Detail"].default_value = 10.0
    node_noise_detail.inputs["Roughness"].default_value = 0.85
    node_bump.inputs["Strength"].default_value = 0.30

    # Connect Nodes
    links.new(node_tex_coord.outputs["Object"], node_mapping.inputs["Vector"])
    links.new(node_mapping.outputs["Vector"], node_noise_strata.inputs["Vector"])
    links.new(node_mapping.outputs["Vector"], node_noise_detail.inputs["Vector"])

    links.new(node_noise_strata.outputs["Fac"], node_color_ramp.inputs["Fac"])
    links.new(node_color_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

    links.new(node_noise_detail.outputs["Fac"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    return mat


def create_sandstone_boulder():
    clear_scene()

    # 1. Create Base Quad Mesh
    mesh = bpy.data.meshes.new("BoulderMesh")
    obj = bpy.data.objects.new("SandstoneBoulder", mesh)

    scene = bpy.context.scene
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Build quad-sphere cage from subdivided cube for clean quad topology
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)

    # 5 levels of subdivision yields smooth, detailed quad grid
    for _ in range(5):
        bmesh.ops.subdivide(bm, edges=bm.edges[:], cuts=1)

    # Morph cube vertices onto unit sphere
    for v in bm.verts:
        v.co.normalize()

    bm.to_mesh(mesh)
    bm.free()

    # 2. Parametric Shape & Erosion Deformation
    scale_x = 2.2
    scale_y = 1.5
    scale_z = 0.70

    mesh.calc_normals_split()

    for v in mesh.vertices:
        p = v.co.copy()
        x, y, z = p.x, p.y, p.z

        r = math.sqrt(x * x + y * y)
        theta = math.atan2(y, x)

        # Macro outline asymmetry
        p_vec = mathutils.Vector((x * 1.1, y * 1.1, z * 1.1))
        n_macro = mathutils.noise.fractal(p_vec, 0.7, 2.0, 3)

        r_mod = (
            1.0
            + 0.22 * math.sin(3 * theta + 0.6)
            + 0.16 * math.cos(5 * theta - 1.2)
            + 0.20 * n_macro
        )

        px = x * scale_x * r_mod
        py = y * scale_y * r_mod
        pz = z * scale_z

        # Flatten upper surface for broad flat-topped plateau
        if pz > 0.0:
            pz_norm = pz / scale_z
            pz = scale_z * (pz_norm**0.42 * 0.78 + 0.22 * pz_norm)
            rim_expand = 1.0 + 0.14 * (pz_norm**2)
            px *= rim_expand
            py *= rim_expand

        # Geological strata tilt (7 degree tilt along rock bed)
        strata_z = pz + 0.09 * px - 0.06 * py

        # Sedimentary horizontal strata ledges
        s1 = math.sin(strata_z * 13.0)
        s2 = math.sin(strata_z * 28.0 + 1.2)
        s3 = math.sin(strata_z * 60.0 + 2.4)
        strata_wave = s1 + 0.35 * s2 + 0.15 * s3
        ledge_disp = math.tanh(strata_wave * 2.2) * 0.07

        # Vertical erosion runoff grooves on steep sides
        side_weight = max(0.0, 1.0 - (pz / scale_z) ** 2)
        erosion_noise = mathutils.noise.fractal(
            mathutils.Vector((px * 1.4, py * 1.4, pz * 0.7)), 0.5, 2.0, 2
        )
        fluting = (
            math.pow(abs(math.sin(7.0 * theta + 2.2 * erosion_noise)), 4.0)
            * 0.08
            * side_weight
        )

        # Sheared block fracture cutout on one side
        shear_quadrant = max(0.0, (-px - 0.2) / 1.5) * max(
            0.0, (-py + 0.3) / 1.5
        )
        shear_cut = 0.25 * math.tanh(shear_quadrant * 3.0)

        # Medium surface rock noise
        p_med = mathutils.Vector((px * 1.8, py * 1.8, pz * 1.8))
        n_med = mathutils.noise.fractal(p_med, 0.6, 2.1, 4) * 0.16

        # Fine pitting and micro erosion details
        p_fine = mathutils.Vector((px * 6.5, py * 6.5, pz * 6.5))
        n_fine = mathutils.noise.fractal(p_fine, 0.5, 2.3, 4) * 0.04

        p_pit = mathutils.Vector((px * 14.0, py * 14.0, pz * 14.0))
        n_pit = mathutils.noise.noise(p_pit)
        pitting = -0.05 * math.pow(max(0.0, n_pit - 0.25), 2.0)

        # Combine displacements along position vector
        dir_vec = mathutils.Vector((px, py, pz)).normalized()
        disp_total = (
            ledge_disp - fluting - shear_cut + n_med + n_fine + pitting
        )

        final_pos = mathutils.Vector((px, py, pz)) + dir_vec * disp_total
        v.co = final_pos

    mesh.update()

    # Ground the boulder so the lowest vertex rests at Z = 0
    min_z = min(v.co.z for v in mesh.vertices)
    for v in mesh.vertices:
        v.co.z -= min_z

    # Set shade smooth
    for polygon in mesh.polygons:
        polygon.use_smooth = True

    # Subdivision Surface Modifier for continuous high-fidelity detail
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Assign Sandstone Material
    mat = create_sandstone_material()
    obj.data.materials.append(mat)

    return obj


# Generate the sandstone boulder
create_sandstone_boulder()
