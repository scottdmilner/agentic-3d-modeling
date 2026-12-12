import math
import bmesh
import bpy


def clear_scene():
    """Clear existing mesh objects, lights, and cameras; reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)

    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)


def create_elongated_leaf():
    clear_scene()

    # Leaf dimensions and resolution parameters
    L_stem = 0.35
    L_blade = 2.75
    total_L = L_stem + L_blade

    N_slices = 100

    # Normalized cross-section sampling from left edge (-1.0) to right edge (+1.0)
    v_list = [
        -1.0,
        -0.9,
        -0.8,
        -0.7,
        -0.6,
        -0.5,
        -0.4,
        -0.3,
        -0.2,
        -0.1,
        0.0,
        0.1,
        0.2,
        0.3,
        0.4,
        0.5,
        0.6,
        0.7,
        0.8,
        0.9,
        1.0,
    ]
    M = len(v_list)
    K = 2 * M - 2  # 40 vertices per cross-section loop

    bm = bmesh.new()

    # Base stem vertex (rounded stem origin)
    stem_base_pos = (0.0, -L_stem - 0.04, 0.0)
    v_stem_base = bm.verts.new(stem_base_pos)

    # Pointed apex tip position
    spine_x_tip = 0.08 * math.sin(math.pi) - 0.03 * math.sin(2.0 * math.pi)
    spine_z_tip = (
        0.35 * math.sin(math.pi) - 0.08 * math.sin(2.0 * math.pi) + 0.04
    )
    v_leaf_tip = bm.verts.new((spine_x_tip, L_blade + 0.01, spine_z_tip))

    ring_verts_all = []

    for i in range(N_slices):
        t_slice = i / (N_slices - 1)
        y = -L_stem + t_slice * total_L

        # Stop slightly before the exact tip to keep clean topology before apex merge
        if i == N_slices - 1:
            y = L_blade - 0.012

        y_t = (y + L_stem) / total_L

        # Width profile along length
        if y < 0:
            t_stem = (y + L_stem) / L_stem
            w = 0.020 + 0.018 * (t_stem**2)
        else:
            t_b = min(max(y / L_blade, 0.0), 1.0)
            w = 0.32 * (math.sin(math.pi * (t_b**0.55)) ** 1.15) * (
                (1.0001 - t_b) ** 0.45
            ) + 0.038 * (1.0 - t_b)

        # Midrib radius tapering from petiole to tip
        if y < 0:
            r_mid = 0.016 - 0.003 * ((y + L_stem) / L_stem)
        else:
            t_b = min(y / L_blade, 1.0)
            r_mid = 0.014 * ((1.0 - 0.88 * t_b) ** 1.2)

        th_base = 0.0045 * (1.0 - 0.5 * y_t)

        # 3D longitudinal curvature (spine bend & subtle twist)
        spine_x = 0.08 * math.sin(math.pi * y_t) - 0.03 * math.sin(
            2.0 * math.pi * y_t
        )
        spine_z = (
            0.35 * math.sin(math.pi * (y_t**1.15))
            - 0.08 * math.sin(2.0 * math.pi * y_t)
            + 0.04 * (y_t**2)
        )
        twist = math.radians(24.0) * (y_t**1.3)
        cos_t = math.cos(twist)
        sin_t = math.sin(twist)

        ring_verts = []

        def compute_point(v, is_top):
            x_raw = v * (w / 2.0)

            # Transverse cupping / V-cross-section curvature
            cupping_factor = max(0.0, min(1.0, (y + L_stem * 0.5) / total_L))
            cupping_factor = cupping_factor * cupping_factor * (
                3.0 - 2.0 * cupping_factor
            )
            z_cup = 0.30 * (abs(v) ** 1.35) * (w / 2.0) * cupping_factor

            # Secondary lateral vein subtle ribbing
            if y > 0:
                dist_vein = y - 0.5 * abs(x_raw)
                z_vein = (
                    0.0016
                    * math.sin(45.0 * dist_vein)
                    * (1.0 - abs(v) ** 2)
                    * (y_t**0.5)
                )
            else:
                z_vein = 0.0

            blade_th = th_base * (1.0 - 0.75 * (abs(v) ** 1.5))
            v_mid = 0.16
            abs_v = abs(v)

            if is_top:
                # Upper side midrib contour (subtle central ridge)
                if abs_v < v_mid:
                    mid_top = (
                        r_mid
                        * 0.45
                        * math.cos((abs_v / v_mid) * math.pi * 0.5)
                    )
                else:
                    mid_top = 0.0
                z_local = z_cup + z_vein + blade_th * 0.5 + mid_top
            else:
                # Underside midrib contour (prominent convex half-cylinder)
                if abs_v < v_mid:
                    frac = abs_v / v_mid
                    mid_bot_depth = r_mid * 1.5 * math.sqrt(max(0.0, 1.0 - frac**2))
                    z_blade_bot = z_cup + z_vein - blade_th * 0.5
                    z_mid_bot = z_cup - mid_bot_depth
                    blend = math.cos(frac * math.pi * 0.5) ** 2
                    z_local = (1.0 - blend) * z_blade_bot + blend * z_mid_bot
                else:
                    z_local = z_cup + z_vein - blade_th * 0.5

            # Outer leaf margin knife-edge convergence
            if abs(abs_v - 1.0) < 1e-5:
                z_local = z_cup

            # Rotate cross section by local twist angle
            x_rot = x_raw * cos_t - z_local * sin_t
            z_rot = x_raw * sin_t + z_local * cos_t

            return (spine_x + x_rot, y, spine_z + z_rot)

        # Top surface vertices (left to right)
        for v in v_list:
            pt = compute_point(v, is_top=True)
            ring_verts.append(bm.verts.new(pt))

        # Bottom surface vertices (right to left, excluding shared edges)
        for v in reversed(v_list[1:-1]):
            pt = compute_point(v, is_top=False)
            ring_verts.append(bm.verts.new(pt))

        ring_verts_all.append(ring_verts)

    # Construct quad & triangle topology
    # 1. Stem base end cap
    r0 = ring_verts_all[0]
    for k in range(K):
        k_next = (k + 1) % K
        bm.faces.new((v_stem_base, r0[k], r0[k_next]))

    # 2. Main blade quad shell
    for i in range(N_slices - 1):
        r_curr = ring_verts_all[i]
        r_next = ring_verts_all[i + 1]
        for k in range(K):
            k_next = (k + 1) % K
            bm.faces.new((r_curr[k], r_curr[k_next], r_next[k_next], r_next[k]))

    # 3. Apex tip cap
    r_last = ring_verts_all[-1]
    for k in range(K):
        k_next = (k + 1) % K
        bm.faces.new((r_last[k], r_last[k_next], v_leaf_tip))

    # Recalculate face normals for consistent orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Convert bmesh to object mesh
    mesh = bpy.data.meshes.new("ElongatedLeafMesh")
    bm.to_mesh(mesh)
    bm.free()

    leaf_obj = bpy.data.objects.new("ElongatedLeaf", mesh)
    bpy.context.collection.objects.link(leaf_obj)

    # Set as active and selected object
    bpy.context.view_layer.objects.active = leaf_obj
    leaf_obj.select_set(True)

    # Apply smooth shading
    bpy.ops.object.shade_smooth()

    # Add Subdivision Surface modifier for smooth, organic curvature
    subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Center object bounding volume near origin
    leaf_obj.location = (0.0, -1.2, -0.1)


create_elongated_leaf()
