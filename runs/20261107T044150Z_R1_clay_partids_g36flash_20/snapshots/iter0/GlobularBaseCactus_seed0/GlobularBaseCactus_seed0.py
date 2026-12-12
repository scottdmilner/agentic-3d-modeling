import math
import bmesh
import bpy


def clear_scene():
    """Clear default scene objects and materials."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)


def create_globular_cactus():
    """Generates a smooth, procedural base mesh of a globular lobed cactus."""
    # Parameters for cactus shape
    num_ribs = 13  # Odd number of ribs for natural organic look
    subdiv_per_rib = 10  # Horizontal mesh density per rib
    n_lon = num_ribs * subdiv_per_rib  # 130 longitude steps
    n_lat = 80  # Latitude steps

    height_scale = 1.15
    twist_amount = 0.40  # Helical rib twist wrapping around the body

    verts = []
    faces = []

    # Latitude angle range (stopping just short of exact poles for clean fan caps)
    v_min = -0.46 * math.pi
    v_max = 0.47 * math.pi

    # Generate latitude / longitude vertex grid
    for j in range(n_lat + 1):
        v_frac = j / n_lat
        v = v_min + v_frac * (v_max - v_min)

        # Base height profile
        z_base = math.sin(v) * height_scale

        # Apical crater depression at the top center
        apex_factor = math.exp(-((v_frac - 1.0) / 0.14) ** 2)
        z_depress = 0.22 * apex_factor
        z = z_base - z_depress

        # Radius envelope along height
        cos_v = math.cos(v)
        r_base = (max(0.001, cos_v)) ** 0.65 * 1.08

        # Rib depth modulation (prominent around middle, tapering towards poles)
        rib_amp = 0.20 * (max(0.0, cos_v) ** 0.4)

        for i in range(n_lon):
            u = (i / n_lon) * 2.0 * math.pi

            # Helical twist effect along vertical form
            theta = u + twist_amount * math.sin(v)

            # Lobed rib cross-section using multi-frequency harmonic shape
            c1 = math.cos(num_ribs * theta)
            c2 = math.cos(2.0 * num_ribs * theta)
            c3 = math.cos(3.0 * num_ribs * theta)
            rib_profile = c1 + 0.28 * c2 - 0.08 * c3

            # Organic vertical scalloping (areole lobes along rib crests)
            lobe_wave = math.cos(24.0 * v)
            crest_mask = max(0.0, c1)
            notch = 0.035 * lobe_wave * crest_mask * cos_v

            # Radius calculation
            r = r_base * (1.0 + rib_amp * rib_profile) + notch
            r = max(0.005, r)

            x = r * math.cos(u)
            y = r * math.sin(u)

            verts.append((x, y, z))

    # Generate quad grid faces
    for j in range(n_lat):
        for i in range(n_lon):
            next_i = (i + 1) % n_lon
            v0 = j * n_lon + i
            v1 = j * n_lon + next_i
            v2 = (j + 1) * n_lon + next_i
            v3 = (j + 1) * n_lon + i
            faces.append([v0, v1, v2, v3])

    # Top apex pole vertex (centered inside depression)
    top_ring_z = verts[-1][2]
    top_pole_idx = len(verts)
    verts.append((0.0, 0.0, top_ring_z - 0.04))

    # Bottom base pole vertex
    bottom_ring_z = verts[0][2]
    bottom_pole_idx = len(verts)
    verts.append((0.0, 0.0, bottom_ring_z - 0.05))

    # Connect top edge ring to top pole vertex
    top_row_start = n_lat * n_lon
    for i in range(n_lon):
        next_i = (i + 1) % n_lon
        faces.append([top_row_start + i, top_row_start + next_i, top_pole_idx])

    # Connect bottom edge ring to bottom pole vertex
    bottom_row_start = 0
    for i in range(n_lon):
        next_i = (i + 1) % n_lon
        faces.append(
            [bottom_row_start + next_i, bottom_row_start + i, bottom_pole_idx]
        )

    # Build Blender mesh and object
    mesh = bpy.data.meshes.new("GlobularCactusMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    cactus_obj = bpy.data.objects.new("GlobularCactusBaseMesh", mesh)
    bpy.context.collection.objects.link(cactus_obj)
    bpy.context.view_layer.objects.active = cactus_obj
    cactus_obj.select_set(True)

    # Recalculate mesh normals cleanly with BMesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Apply Subdivision Surface modifier for smooth organic surface
    subsurf = cactus_obj.modifiers.new(
        name="Subdivision Surface", type="SUBSURF"
    )
    subsurf.render_levels = 2
    subsurf.levels = 2

    # Enable smooth shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.update()

    # Assign plain white untextured material
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = 0.0

    cactus_obj.data.materials.append(mat)

    return cactus_obj


# Execute construction sequence
clear_scene()
cactus = create_globular_cactus()
cactus.location = (0.0, 0.0, 0.0)
