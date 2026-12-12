import math
import bpy


def clear_scene():
    """Clear all existing objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_materials():
    """Create dark exterior and deep blue-gray interior ceramic materials."""
    # Dark Exterior Material
    mat_exterior = bpy.data.materials.new(name="DarkExterior")
    mat_exterior.use_nodes = True
    bsdf_ext = mat_exterior.node_tree.nodes.get("Principled BSDF")
    if bsdf_ext:
        bsdf_ext.inputs["Base Color"].default_value = (0.025, 0.025, 0.03, 1.0)
        bsdf_ext.inputs["Roughness"].default_value = 0.35

    # Deep Blue-Gray Interior Material
    mat_interior = bpy.data.materials.new(name="DeepBlueGrayInterior")
    mat_interior.use_nodes = True
    bsdf_int = mat_interior.node_tree.nodes.get("Principled BSDF")
    if bsdf_int:
        bsdf_int.inputs["Base Color"].default_value = (0.04, 0.12, 0.20, 1.0)
        bsdf_int.inputs["Roughness"].default_value = 0.20

    return mat_exterior, mat_interior


def build_bowl_profile():
    """Generate 2D profile points (r, z, material_index) for the bowl cross-section."""
    profile = []

    # 1. Interior Cavity (Material 1: Deep Blue-Gray)
    profile.append((0.0, 0.12, 1))
    steps_int = 18
    for k in range(1, steps_int + 1):
        t = k / float(steps_int)
        r = 1.62 * (t**0.7)
        z = 0.12 + 0.96 * (t**1.7)
        profile.append((r, z, 1))

    # 2. Wide Rounded Rim (Transition from Interior Mat 1 to Exterior Mat 0)
    profile.append((1.66, 1.12, 1))
    profile.append((1.70, 1.14, 0))
    profile.append((1.73, 1.12, 0))
    profile.append((1.74, 1.06, 0))

    # 3. Smooth Curved Exterior Wall (Material 0: Dark Exterior)
    steps_ext = 18
    for k in range(1, steps_ext + 1):
        t = 1.0 - (k / float(steps_ext))
        r = 0.55 + (1.74 - 0.55) * (t**0.75)
        z = 0.04 + (1.06 - 0.04) * (t**1.4)
        profile.append((r, z, 0))

    # 4. Small Circular Flat Base & Foot Ring (Material 0)
    profile.append((0.55, 0.02, 0))
    profile.append((0.54, 0.00, 0))
    profile.append((0.46, 0.00, 0))
    profile.append((0.42, 0.03, 0))
    profile.append((0.00, 0.04, 0))

    return profile


def build_bowl():
    clear_scene()
    mat_exterior, mat_interior = create_materials()
    profile = build_bowl_profile()

    n_theta = 64
    verts = []
    faces = []
    face_mats = []

    ring_vert_indices = []

    # Generate vertices along revolved rings
    for r, z, mat_id in profile:
        if abs(r) < 1e-5:
            # Axis point at center
            v_idx = len(verts)
            verts.append((0.0, 0.0, z))
            ring_vert_indices.append([v_idx])
        else:
            # Ring of vertices
            indices = []
            for j in range(n_theta):
                angle = 2.0 * math.pi * j / n_theta
                vx = r * math.cos(angle)
                vy = r * math.sin(angle)
                indices.append(len(verts))
                verts.append((vx, vy, z))
            ring_vert_indices.append(indices)

    # Build quad and triangle faces between consecutive profile rings
    for i in range(len(profile) - 1):
        r_curr = ring_vert_indices[i]
        r_next = ring_vert_indices[i + 1]
        mat_id = profile[i][2]

        len_curr = len(r_curr)
        len_next = len(r_next)

        if len_curr == 1 and len_next > 1:
            # Interior bottom fan
            c_idx = r_curr[0]
            for j in range(n_theta):
                j_next = (j + 1) % n_theta
                faces.append([c_idx, r_next[j], r_next[j_next]])
                face_mats.append(mat_id)

        elif len_curr > 1 and len_next == 1:
            # Base bottom fan
            c_idx = r_next[0]
            for j in range(n_theta):
                j_next = (j + 1) % n_theta
                faces.append([r_curr[j], c_idx, r_curr[j_next]])
                face_mats.append(mat_id)

        elif len_curr > 1 and len_next > 1:
            # Quad strip between rings
            for j in range(n_theta):
                j_next = (j + 1) % n_theta
                faces.append(
                    [r_curr[j], r_next[j], r_next[j_next], r_curr[j_next]]
                )
                face_mats.append(mat_id)

    # Create mesh object
    mesh = bpy.data.meshes.new("DeepServingBowlMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    bowl_obj = bpy.data.objects.new("DeepServingBowl", mesh)
    bpy.context.collection.objects.link(bowl_obj)

    # Assign materials to object slots
    bowl_obj.data.materials.append(mat_exterior)  # Slot 0
    bowl_obj.data.materials.append(mat_interior)  # Slot 1

    # Set polygon material indices and smooth shading
    for poly, mat_idx in zip(mesh.polygons, face_mats):
        poly.material_index = mat_idx
        poly.use_smooth = True

    # Set active object and switch mode to ensure proper update
    bpy.context.view_layer.objects.active = bowl_obj
    bowl_obj.select_set(True)

    # Add Subdivision Surface Modifier for smooth ceramic finish
    subsurf = bowl_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2


build_bowl()
