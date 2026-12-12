import math
import bmesh
import bpy
import mathutils


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)


def create_sandstone_material():
    mat = bpy.data.materials.new(name="SandstoneMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    # Warm reddish-brown earth color
    if "Base Color" in node_bsdf.inputs:
        node_bsdf.inputs["Base Color"].default_value = (0.55, 0.24, 0.14, 1.0)
    if "Roughness" in node_bsdf.inputs:
        node_bsdf.inputs["Roughness"].default_value = 0.92

    links.new(node_bsdf.outputs[0], node_output.inputs[0])
    return mat


def create_sandstone_boulder():
    clear_scene()

    mesh = bpy.data.meshes.new("BoulderMesh")
    obj = bpy.data.objects.new("SandstoneBoulder", mesh)

    scene = bpy.context.scene
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Build quad-sphere cage from subdivided cube for clean quad topology
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)

    # Subdivide edges 5 times to create a dense quad grid
    for _ in range(5):
        edges = list(bm.edges)
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1)

    # Morph cube vertices onto unit sphere
    for v in bm.verts:
        v.co.normalize()

    bm.to_mesh(mesh)
    bm.free()

    # Parametric Shape & Geological Displacements
    scale_x = 2.2
    scale_y = 1.5
    scale_z = 0.70

    for v in mesh.vertices:
        p = v.co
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

        # Geological strata tilt along rock bed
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

        # Sheared fracture cutout on one side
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

        dir_vec = mathutils.Vector((px, py, pz))
        if dir_vec.length > 1e-6:
            dir_vec.normalize()
        else:
            dir_vec = mathutils.Vector((0.0, 0.0, 1.0))

        disp_total = (
            ledge_disp - fluting - shear_cut + n_med + n_fine + pitting
        )

        v.co = mathutils.Vector((px, py, pz)) + dir_vec * disp_total

    mesh.update()

    # Ground the boulder so the lowest vertex rests at Z = 0
    min_z = min(v.co.z for v in mesh.vertices)
    for v in mesh.vertices:
        v.co.z -= min_z

    # Set shade smooth
    for polygon in mesh.polygons:
        polygon.use_smooth = True

    # Subdivision Surface Modifier
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Assign Sandstone Material
    mat = create_sandstone_material()
    obj.data.materials.append(mat)

    return obj


create_sandstone_boulder()