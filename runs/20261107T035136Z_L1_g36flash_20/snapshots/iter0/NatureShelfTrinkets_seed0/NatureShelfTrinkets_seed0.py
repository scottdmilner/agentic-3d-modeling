import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def create_materials():
    # Light cream / beige material for upper zen disc
    mat_cream = bpy.data.materials.new(name="Cream_Beige_Trinket")
    mat_cream.use_nodes = True
    nodes_c = mat_cream.node_tree.nodes
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs["Base Color"].default_value = (0.92, 0.87, 0.78, 1.0)
        bsdf_c.inputs["Roughness"].default_value = 0.35

    # Dark charcoal material for base disc
    mat_charcoal = bpy.data.materials.new(name="Dark_Charcoal_Base")
    mat_charcoal.use_nodes = True
    nodes_b = mat_charcoal.node_tree.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.12, 0.12, 0.14, 1.0)
        bsdf_b.inputs["Roughness"].default_value = 0.45

    return mat_cream, mat_charcoal


def build_upper_disc():
    # Oval dimensions
    A = 2.2  # Semi-major axis
    B = 1.5  # Semi-minor axis

    Nr = 80  # Radial ring subdivisions
    Na = 140  # Angular subdivisions
    N_rings = 14  # Number of concentric ridges
    A_ring = 0.025  # Height of concentric ridges

    Z_top = 0.35
    Z_cap = 0.08
    Z_bot = 0.15

    # Center offset for natural wood ring / zen rake pith
    xp, yp = 0.10, -0.06

    verts = []
    faces = []

    # 1. Top Surface Geometry
    dx0 = (0.0 - xp) / A
    dy0 = (0.0 - yp) / B
    d_pith0 = math.sqrt(dx0 * dx0 + dy0 * dy0)
    ang0 = math.atan2(dy0, dx0)
    d_pert0 = max(
        0.0,
        d_pith0
        + 0.015 * math.sin(3.0 * ang0)
        + 0.010 * math.cos(5.0 * ang0 + 1.2),
    )
    z_center = (
        Z_top
        + Z_cap
        + A_ring * math.cos(2.0 * math.pi * N_rings * (d_pert0**0.85))
    )
    verts.append((0.0, 0.0, z_center))

    for i in range(1, Nr + 1):
        r_norm = i / Nr
        for j in range(Na):
            angle = 2.0 * math.pi * j / Na
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x = r_norm * A * cos_a
            y = r_norm * B * sin_a

            # Distance calculation from offset pith
            dx = (x - xp) / A
            dy = (y - yp) / B
            d_pith = math.sqrt(dx * dx + dy * dy)
            ang_pith = math.atan2(dy, dx)

            # Natural organic undulation on ring spacing (ensure positive for fractional power)
            d_pert = max(
                0.0,
                d_pith
                + 0.015 * math.sin(3.0 * ang_pith)
                + 0.010 * math.cos(5.0 * ang_pith + 1.2)
                + 0.005 * math.sin(7.0 * ang_pith),
            )

            # Smooth edge falloff so outer rim transitions cleanly
            w_edge = max(0.0, min(1.0, (1.0 - r_norm) / 0.15))
            w_edge = w_edge * w_edge * (3.0 - 2.0 * w_edge)

            # Concentric zen/tree ring profile
            h_ring = A_ring * math.cos(
                2.0 * math.pi * N_rings * (d_pert**0.85)
            )
            # Subtle radial ray texture
            h_ray = 0.002 * math.sin(36.0 * angle) * (1.0 - r_norm)
            # Gentle overall doming
            h_dome = Z_top + Z_cap * (1.0 - r_norm * r_norm)

            z = h_dome + h_ring * w_edge + h_ray
            verts.append((x, y, z))

    # Top Surface Topology
    for j in range(Na):
        j_next = (j + 1) % Na
        faces.append((0, 1 + j, 1 + j_next))

    for i in range(1, Nr):
        r1_start = 1 + (i - 1) * Na
        r2_start = 1 + i * Na
        for j in range(Na):
            j_next = (j + 1) % Na
            faces.append(
                (
                    r1_start + j,
                    r1_start + j_next,
                    r2_start + j_next,
                    r2_start + j,
                )
            )

    # 2. Bevelled Outer Rim Profile
    top_outer_start = 1 + (Nr - 1) * Na
    rim_profiles = [
        (1.015, Z_top - 0.03),
        (1.010, Z_top - 0.10),
        (0.975, Z_bot),
    ]

    prev_loop_start = top_outer_start
    for scale_r, z_rim in rim_profiles:
        curr_loop_start = len(verts)
        for j in range(Na):
            angle = 2.0 * math.pi * j / Na
            x = scale_r * A * math.cos(angle)
            y = scale_r * B * math.sin(angle)
            verts.append((x, y, z_rim))

        for j in range(Na):
            j_next = (j + 1) % Na
            faces.append(
                (
                    prev_loop_start + j,
                    prev_loop_start + j_next,
                    curr_loop_start + j_next,
                    curr_loop_start + j,
                )
            )

        prev_loop_start = curr_loop_start

    # 3. Bottom Surface Topology
    N_bot_r = 8
    bot_prev_start = prev_loop_start
    for k in range(1, N_bot_r):
        r_factor = 0.975 * (1.0 - k / N_bot_r)
        z_bot_k = Z_bot - 0.008 * (1.0 - (k / N_bot_r) ** 2)
        curr_bot_start = len(verts)
        for j in range(Na):
            angle = 2.0 * math.pi * j / Na
            x = r_factor * A * math.cos(angle)
            y = r_factor * B * math.sin(angle)
            verts.append((x, y, z_bot_k))

        for j in range(Na):
            j_next = (j + 1) % Na
            faces.append(
                (
                    bot_prev_start + j,
                    bot_prev_start + j_next,
                    curr_bot_start + j_next,
                    curr_bot_start + j,
                )
            )

        bot_prev_start = curr_bot_start

    bot_center_idx = len(verts)
    verts.append((0.0, 0.0, Z_bot - 0.008))
    for j in range(Na):
        j_next = (j + 1) % Na
        faces.append(
            (bot_center_idx, bot_prev_start + j_next, bot_prev_start + j)
        )

    mesh = bpy.data.meshes.new("UpperDisc_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("UpperDisc", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def build_base_disc():
    # Base disc is slightly smaller oval
    A = 1.90
    B = 1.30
    Nr = 30
    Na = 140
    Z_top = 0.155
    Z_bot = 0.0

    verts = []
    faces = []

    # 1. Top Face
    verts.append((0.0, 0.0, Z_top - 0.01))

    for i in range(1, Nr + 1):
        r_norm = i / Nr
        z_val = Z_top - 0.01 * (1.0 - r_norm * r_norm)
        for j in range(Na):
            angle = 2.0 * math.pi * j / Na
            x = r_norm * A * math.cos(angle)
            y = r_norm * B * math.sin(angle)
            verts.append((x, y, z_val))

    for j in range(Na):
        j_next = (j + 1) % Na
        faces.append((0, 1 + j, 1 + j_next))

    for i in range(1, Nr):
        r1_start = 1 + (i - 1) * Na
        r2_start = 1 + i * Na
        for j in range(Na):
            j_next = (j + 1) % Na
            faces.append(
                (
                    r1_start + j,
                    r1_start + j_next,
                    r2_start + j_next,
                    r2_start + j,
                )
            )

    # 2. Side Walls & Bevels
    top_outer_start = 1 + (Nr - 1) * Na
    rim_profiles = [
        (1.02, Z_top - 0.03),
        (1.01, Z_top - 0.09),
        (0.96, Z_bot + 0.015),
        (0.92, Z_bot),
    ]

    prev_loop_start = top_outer_start
    for scale_r, z_rim in rim_profiles:
        curr_loop_start = len(verts)
        for j in range(Na):
            angle = 2.0 * math.pi * j / Na
            x = scale_r * A * math.cos(angle)
            y = scale_r * B * math.sin(angle)
            verts.append((x, y, z_rim))

        for j in range(Na):
            j_next = (j + 1) % Na
            faces.append(
                (
                    prev_loop_start + j,
                    prev_loop_start + j_next,
                    curr_loop_start + j_next,
                    curr_loop_start + j,
                )
            )

        prev_loop_start = curr_loop_start

    # 3. Bottom Face
    N_bot_r = 6
    bot_prev_start = prev_loop_start
    for k in range(1, N_bot_r):
        r_factor = 0.92 * (1.0 - k / N_bot_r)
        curr_bot_start = len(verts)
        for j in range(Na):
            angle = 2.0 * math.pi * j / Na
            x = r_factor * A * math.cos(angle)
            y = r_factor * B * math.sin(angle)
            verts.append((x, y, Z_bot))

        for j in range(Na):
            j_next = (j + 1) % Na
            faces.append(
                (
                    bot_prev_start + j,
                    bot_prev_start + j_next,
                    curr_bot_start + j_next,
                    curr_bot_start + j,
                )
            )

        bot_prev_start = curr_bot_start

    bot_center_idx = len(verts)
    verts.append((0.0, 0.0, Z_bot))
    for j in range(Na):
        j_next = (j + 1) % Na
        faces.append(
            (bot_center_idx, bot_prev_start + j_next, bot_prev_start + j)
        )

    mesh = bpy.data.meshes.new("BaseDisc_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("BaseDisc", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def recalculate_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def main():
    clear_scene()

    mat_cream, mat_charcoal = create_materials()

    # Generate lower dark charcoal base disc
    base_obj = build_base_disc()
    base_obj.data.materials.append(mat_charcoal)
    recalculate_normals(base_obj)

    # Generate upper light cream disc with concentric ridges
    upper_obj = build_upper_disc()
    upper_obj.data.materials.append(mat_cream)
    recalculate_normals(upper_obj)

    # Subtle organic orientation shift between base and upper disc
    base_obj.rotation_euler = (0.0, 0.0, math.radians(-3.5))

    # Parent upper disc to base disc
    upper_obj.parent = base_obj

    # Select final objects
    base_obj.select_set(True)
    upper_obj.select_set(True)
    bpy.context.view_layer.objects.active = upper_obj


main()
