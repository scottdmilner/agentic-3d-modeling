import math
import bpy


def eval_cubic_bezier(p0, p1, p2, p3, num_samples):
    """Evaluates a 2D cubic Bezier curve defined by control points p0, p1, p2, p3."""
    pts = []
    for i in range(num_samples):
        t = i / (num_samples - 1 if num_samples > 1 else 1)
        one_minus_t = 1.0 - t
        x = (
            one_minus_t**3 * p0[0]
            + 3 * one_minus_t**2 * t * p1[0]
            + 3 * one_minus_t * t**2 * p2[0]
            + t**3 * p3[0]
        )
        z = (
            one_minus_t**3 * p0[1]
            + 3 * one_minus_t**2 * t * p1[1]
            + 3 * one_minus_t * t**2 * p2[1]
            + t**3 * p3[1]
        )
        pts.append((x, z))
    return pts


def generate_bowl_profile():
    """Generates the full cross-section profile of the deep serving bowl."""
    # Outer profile segments (from bottom center to top rim apex)
    seg1 = eval_cubic_bezier(
        (0.0, 0.05), (0.3, 0.05), (0.6, 0.01), (0.75, 0.0), 8
    )
    seg2 = eval_cubic_bezier(
        (0.75, 0.0), (0.95, 0.0), (1.25, 0.12), (1.75, 0.5), 10
    )
    seg3 = eval_cubic_bezier(
        (1.75, 0.5), (2.35, 0.95), (2.85, 1.55), (3.12, 2.15), 12
    )
    seg4 = eval_cubic_bezier(
        (3.12, 2.15), (3.25, 2.38), (3.12, 2.45), (3.0, 2.45), 8
    )

    # Inner profile segments (from rim apex down to interior center bottom)
    seg5 = eval_cubic_bezier(
        (3.0, 2.45), (2.88, 2.45), (2.78, 2.36), (2.72, 2.18), 8
    )
    seg6 = eval_cubic_bezier(
        (2.72, 2.18), (2.52, 1.65), (1.95, 1.0), (1.4, 0.48), 12
    )
    seg7 = eval_cubic_bezier(
        (1.4, 0.48), (0.95, 0.2), (0.5, 0.18), (0.0, 0.18), 10
    )

    profile = list(seg1)
    profile.extend(seg2[1:])
    profile.extend(seg3[1:])
    profile.extend(seg4[1:])

    split_idx = len(profile) - 1  # Boundary index at the top rim apex

    profile.extend(seg5[1:])
    profile.extend(seg6[1:])
    profile.extend(seg7[1:])

    return profile, split_idx


def create_serving_bowl():
    # Clear default scene
    bpy.ops.wm.read_factory_settings(use_empty=True)

    profile, split_idx = generate_bowl_profile()
    num_profile = len(profile)
    num_radial = 64

    vertices = []
    faces = []
    face_material_indices = []

    # 1. Add bottom outer center vertex (Index 0)
    vertices.append((0.0, 0.0, profile[0][1]))

    # 2. Add intermediate radial rings of vertices
    for i in range(1, num_profile - 1):
        radius, z = profile[i]
        for r in range(num_radial):
            angle = 2.0 * math.pi * r / num_radial
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            vertices.append((x, y, z))

    # 3. Add top inner center vertex (Index last)
    idx_inner_center = len(vertices)
    vertices.append((0.0, 0.0, profile[-1][1]))

    # Helper function to get vertex index for a given profile step and radial position
    def get_vert_idx(p_idx, r_idx):
        return 1 + (p_idx - 1) * num_radial + (r_idx % num_radial)

    # 4. Generate faces: Outer bottom cap (triangles)
    for r in range(num_radial):
        r_next = (r + 1) % num_radial
        faces.append((0, get_vert_idx(1, r), get_vert_idx(1, r_next)))
        face_material_indices.append(0)

    # 5. Generate faces: Quad rings along the bowl body and rim
    for i in range(1, num_profile - 2):
        mat_idx = 0 if i < split_idx else 1
        for r in range(num_radial):
            r_next = (r + 1) % num_radial
            v0 = get_vert_idx(i, r)
            v1 = get_vert_idx(i + 1, r)
            v2 = get_vert_idx(i + 1, r_next)
            v3 = get_vert_idx(i, r_next)
            faces.append((v0, v1, v2, v3))
            face_material_indices.append(mat_idx)

    # 6. Generate faces: Inner bottom cap (triangles)
    last_p = num_profile - 2
    for r in range(num_radial):
        r_next = (r + 1) % num_radial
        faces.append(
            (
                idx_inner_center,
                get_vert_idx(last_p, r_next),
                get_vert_idx(last_p, r),
            )
        )
        face_material_indices.append(1)

    # Create mesh and object
    mesh = bpy.data.meshes.new("ServingBowlMesh")
    mesh.from_pydata(vertices, [], faces)

    # Assign face material indices and smooth shading
    for poly, mat_idx in zip(mesh.polygons, face_material_indices):
        poly.material_index = mat_idx
        poly.use_smooth = True

    mesh.update()

    obj = bpy.data.objects.new("Deep_Serving_Bowl", mesh)
    scene = bpy.context.scene
    scene.collection.objects.link(obj)

    # Create materials
    # Dark outer wall material
    mat_outer = bpy.data.materials.new(name="Dark_Outer_Wall")
    mat_outer.use_nodes = True
    bsdf_outer = mat_outer.node_tree.nodes.get("Principled BSDF")
    if bsdf_outer:
        bsdf_outer.inputs["Base Color"].default_value = (0.035, 0.038, 0.042, 1.0)
        bsdf_outer.inputs["Roughness"].default_value = 0.45

    # Contrasting deep blue-gray interior glaze material
    mat_inner = bpy.data.materials.new(name="Deep_Blue_Gray_Interior")
    mat_inner.use_nodes = True
    bsdf_inner = mat_inner.node_tree.nodes.get("Principled BSDF")
    if bsdf_inner:
        bsdf_inner.inputs["Base Color"].default_value = (0.03, 0.08, 0.135, 1.0)
        bsdf_inner.inputs["Roughness"].default_value = 0.12
        if "Coat Weight" in bsdf_inner.inputs:
            bsdf_inner.inputs["Coat Weight"].default_value = 0.5

    # Append materials to object
    obj.data.materials.append(mat_outer)  # Material index 0
    obj.data.materials.append(mat_inner)  # Material index 1

    # Add Subdivision Surface modifier for smooth geometry
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Select and set as active object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


create_serving_bowl()
