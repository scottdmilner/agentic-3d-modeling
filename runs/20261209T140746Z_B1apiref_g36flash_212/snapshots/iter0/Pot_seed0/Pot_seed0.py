import bpy
import bmesh
import math


def reset_scene():
    """Clear default objects and reset context."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)


def make_arc(center_r, center_z, radius, start_deg, end_deg, num_points):
    """Generate points along a circular arc in the R-Z plane."""
    points = []
    for i in range(num_points):
        t = i / (num_points - 1)
        ang_rad = math.radians(start_deg + t * (end_deg - start_deg))
        r = center_r + radius * math.cos(ang_rad)
        z = center_z + radius * math.sin(ang_rad)
        points.append((r, z))
    return points


def build_pot_profile():
    """
    Construct a detailed 2D cross-section profile of a wide cooking pot.
    Returns a list of (r, z) tuples from bottom center to inner floor center.
    """
    raw_profile = []

    # 1. Exterior Bottom Center Recess (r=0 to r=0.150)
    raw_profile.append((0.0, 0.0))
    raw_profile.append((0.150, 0.0))

    # Smooth transition step up from central recess to main bottom plate
    for i in range(1, 5):
        t = i / 4.0
        r = 0.150 + t * 0.015
        z = 0.002 * (0.5 - 0.5 * math.cos(t * math.pi))
        raw_profile.append((r, z))

    # 2. Main Base Plate exterior face (r=0.165 to r=0.225)
    raw_profile.append((0.225, 0.002))

    # Rounded bottom corner transition to outer wall
    arc_bottom_outer = make_arc(0.224, 0.017, 0.015, -90, 0, 6)
    raw_profile.extend(arc_bottom_outer[1:])

    # 3. Straight Outer Vertical Wall
    wall_z_steps = [0.043, 0.083, 0.123, 0.163, 0.203, 0.238]
    for z_val in wall_z_steps:
        raw_profile.append((0.239, z_val))

    # 4. Top Rolled Rim Lip / Bead Detail
    rim_points = [
        (0.2415, 0.2450),
        (0.2435, 0.2500),
        (0.2445, 0.2540),
        (0.2440, 0.2575),
        (0.2420, 0.2595),
        (0.2380, 0.2600),
        (0.2340, 0.2585),
        (0.2320, 0.2555),
        (0.2310, 0.2510),
    ]
    raw_profile.extend(rim_points)

    # 5. Straight Inner Vertical Wall
    inner_z_steps = [0.213, 0.173, 0.133, 0.093, 0.053, 0.028]
    for z_val in inner_z_steps:
        raw_profile.append((0.231, z_val))

    # 6. Radiused Inner Bottom Corner (Fillet for wall-to-floor transition)
    arc_inner_bottom = make_arc(0.211, 0.028, 0.020, 0, -90, 7)
    raw_profile.extend(arc_inner_bottom[1:])

    # 7. Flat Inner Floor to center axis
    raw_profile.append((0.100, 0.008))
    raw_profile.append((0.000, 0.008))

    return raw_profile


def create_cooking_pot():
    reset_scene()

    profile = build_pot_profile()
    n_segments = 72

    mesh_verts = []
    mesh_faces = []
    vert_lookup = {}

    # Build 3D vertex grid by revolving 2D profile around Z axis
    for p_idx, (r, z) in enumerate(profile):
        if abs(r) < 1e-6:
            v_idx = len(mesh_verts)
            mesh_verts.append((0.0, 0.0, z))
            for s in range(n_segments):
                vert_lookup[(p_idx, s)] = v_idx
        else:
            for s in range(n_segments):
                angle = 2.0 * math.pi * s / n_segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v_idx = len(mesh_verts)
                mesh_verts.append((x, y, z))
                vert_lookup[(p_idx, s)] = v_idx

    # Build faces connecting adjacent profile rings
    for p_idx in range(len(profile) - 1):
        r1, z1 = profile[p_idx]
        r2, z2 = profile[p_idx + 1]

        is_c1 = abs(r1) < 1e-6
        is_c2 = abs(r2) < 1e-6

        if is_c1 and is_c2:
            continue

        for s in range(n_segments):
            s_next = (s + 1) % n_segments

            v1 = vert_lookup[(p_idx, s)]
            v2 = vert_lookup[(p_idx + 1, s)]
            v3 = vert_lookup[(p_idx + 1, s_next)]
            v4 = vert_lookup[(p_idx, s_next)]

            if is_c1:
                mesh_faces.append((v1, v2, v3))
            elif is_c2:
                mesh_faces.append((v1, v2, v4))
            else:
                mesh_faces.append((v1, v2, v3, v4))

    # Instantiate mesh object
    mesh = bpy.data.meshes.new("CookingPotMesh")
    mesh.from_pydata(mesh_verts, [], mesh_faces)
    mesh.update()

    obj = bpy.data.objects.new("Cylindrical_Cooking_Pot", mesh)
    bpy.context.collection.objects.link(obj)

    # Set active object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Ensure clean face normals
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Apply smooth shading
    bpy.ops.object.shade_smooth()


create_cooking_pot()
