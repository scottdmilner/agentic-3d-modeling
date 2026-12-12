import math
import bmesh
import bpy

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_serving_bowl():
    clear_scene()

    m = 8  # 8x8 quad grid yields 4 * 8 = 32 boundary vertices
    num_perimeter = 4 * m

    verts = []
    faces = []
    face_materials = []

    # 1. Outer Bottom Base Quad Grid (z = 0.0)
    r_base_outer = 0.50
    grid_outer_idx = {}
    for i in range(m + 1):
        u = -1.0 + 2.0 * i / m
        for j in range(m + 1):
            v = -1.0 + 2.0 * j / m
            x = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0)) * r_base_outer
            y = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0)) * r_base_outer
            grid_outer_idx[(i, j)] = len(verts)
            verts.append((x, y, 0.0))

    # Faces for outer bottom grid (facing downward)
    for i in range(m):
        for j in range(m):
            v0 = grid_outer_idx[(i, j)]
            v1 = grid_outer_idx[(i + 1, j)]
            v2 = grid_outer_idx[(i + 1, j + 1)]
            v3 = grid_outer_idx[(i, j + 1)]
            faces.append((v0, v3, v2, v1))
            face_materials.append(0)

    # Perimeter vertices of outer bottom grid (counter-clockwise)
    perimeter_outer = []
    for i in range(m):
        perimeter_outer.append(grid_outer_idx[(i, 0)])
    for j in range(m):
        perimeter_outer.append(grid_outer_idx[(m, j)])
    for i in range(m, 0, -1):
        perimeter_outer.append(grid_outer_idx[(i, m)])
    for j in range(m, 0, -1):
        perimeter_outer.append(grid_outer_idx[(0, j)])

    # Unit direction vectors for perimeter vertices
    radial_dirs = []
    for idx in perimeter_outer:
        vx, vy, _ = verts[idx]
        length = math.hypot(vx, vy)
        if length > 1e-6:
            radial_dirs.append((vx / length, vy / length))
        else:
            radial_dirs.append((1.0, 0.0))

    # Cross-sectional profile: (radius, z_height, material_id)
    profile = [
        # Outer Base Transition
        (0.52, 0.00, 0),
        (0.58, 0.03, 0),
        # Curved Outer Wall
        (0.72, 0.12, 0),
        (0.92, 0.28, 0),
        (1.15, 0.48, 0),
        (1.35, 0.70, 0),
        (1.48, 0.92, 0),
        (1.55, 1.10, 0),
        # Wide Rounded Rim
        (1.56, 1.18, 0),
        (1.52, 1.23, 0),
        (1.44, 1.25, 1),  # Rim apex transition to interior material
        (1.36, 1.22, 1),
        (1.30, 1.15, 1),
        # Curved Inner Wall
        (1.24, 0.98, 1),
        (1.12, 0.76, 1),
        (0.94, 0.54, 1),
        (0.74, 0.35, 1),
        (0.54, 0.22, 1),
        (0.42, 0.16, 1),
    ]

    # Generate vertex rings along profile
    rings = [perimeter_outer]
    for r_val, z_val, mat_id in profile:
        current_ring = []
        for dir_x, dir_y in radial_dirs:
            v_idx = len(verts)
            verts.append((dir_x * r_val, dir_y * r_val, z_val))
            current_ring.append(v_idx)
        rings.append(current_ring)

    # Connect adjacent rings with quad faces
    for r_idx in range(len(rings) - 1):
        ring_a = rings[r_idx]
        ring_b = rings[r_idx + 1]
        mat_id = profile[r_idx][2] if r_idx < len(profile) else profile[-1][2]

        for k in range(num_perimeter):
            k_next = (k + 1) % num_perimeter
            v0 = ring_a[k]
            v1 = ring_a[k_next]
            v2 = ring_b[k_next]
            v3 = ring_b[k]
            faces.append((v0, v1, v2, v3))
            face_materials.append(mat_id)

    # Inner Bottom Base Quad Grid (z = 0.16, r = 0.42)
    r_base_inner = profile[-1][0]
    z_base_inner = profile[-1][1]
    grid_inner_idx = {}

    for i in range(m + 1):
        u = -1.0 + 2.0 * i / m
        for j in range(m + 1):
            v = -1.0 + 2.0 * j / m
            x = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0)) * r_base_inner
            y = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0)) * r_base_inner
            grid_inner_idx[(i, j)] = len(verts)
            verts.append((x, y, z_base_inner))

    # Faces for inner bottom grid (facing upward)
    for i in range(m):
        for j in range(m):
            v0 = grid_inner_idx[(i, j)]
            v1 = grid_inner_idx[(i + 1, j)]
            v2 = grid_inner_idx[(i + 1, j + 1)]
            v3 = grid_inner_idx[(i, j + 1)]
            faces.append((v0, v1, v2, v3))
            face_materials.append(1)

    # Perimeter vertices of inner bottom grid
    perimeter_inner_grid = []
    for i in range(m):
        perimeter_inner_grid.append(grid_inner_idx[(i, 0)])
    for j in range(m):
        perimeter_inner_grid.append(grid_inner_idx[(m, j)])
    for i in range(m, 0, -1):
        perimeter_inner_grid.append(grid_inner_idx[(i, m)])
    for j in range(m, 0, -1):
        perimeter_inner_grid.append(grid_inner_idx[(0, j)])

    # Connect lowest inner ring to inner bottom grid perimeter
    last_ring = rings[-1]
    for k in range(num_perimeter):
        k_next = (k + 1) % num_perimeter
        v0 = last_ring[k]
        v1 = last_ring[k_next]
        v2 = perimeter_inner_grid[k_next]
        v3 = perimeter_inner_grid[k]
        faces.append((v0, v1, v2, v3))
        face_materials.append(1)

    # Build Mesh Object
    mesh = bpy.data.meshes.new("ServingBowlMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("ServingBowl", mesh)
    bpy.context.collection.objects.link(obj)

    # Recalculate Normals for consistent orientation
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Create Materials
    mat_outer = bpy.data.materials.new(name="Dark_Outer_Wall")
    mat_outer.use_nodes = True
    bsdf_out = mat_outer.node_tree.nodes.get("Principled BSDF")
    if bsdf_out:
        if "Base Color" in bsdf_out.inputs:
            bsdf_out.inputs["Base Color"].default_value = (0.035, 0.035, 0.04, 1.0)
        if "Roughness" in bsdf_out.inputs:
            bsdf_out.inputs["Roughness"].default_value = 0.38
        if "Specular IOR Level" in bsdf_out.inputs:
            bsdf_out.inputs["Specular IOR Level"].default_value = 0.5

    mat_inner = bpy.data.materials.new(name="Deep_Blue_Gray_Interior")
    mat_inner.use_nodes = True
    bsdf_in = mat_inner.node_tree.nodes.get("Principled BSDF")
    if bsdf_in:
        if "Base Color" in bsdf_in.inputs:
            bsdf_in.inputs["Base Color"].default_value = (0.03, 0.11, 0.17, 1.0)
        if "Roughness" in bsdf_in.inputs:
            bsdf_in.inputs["Roughness"].default_value = 0.22
        if "Specular IOR Level" in bsdf_in.inputs:
            bsdf_in.inputs["Specular IOR Level"].default_value = 0.65

    mesh.materials.append(mat_outer)
    mesh.materials.append(mat_inner)

    # Assign face materials
    for poly, mat_id in zip(mesh.polygons, face_materials):
        poly.material_index = mat_id
        poly.use_smooth = True

    # Subdivision Surface Modifier for smooth curvature
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Make Active and Selected
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

create_serving_bowl()