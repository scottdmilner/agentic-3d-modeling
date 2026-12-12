import math
import random
import bmesh
import bpy
import mathutils

# -----------------------------------------------------------------------------
# 1. Clear Default Scene & Setup
# -----------------------------------------------------------------------------
bpy.context.scene.cursor.location = (0, 0, 0)

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


# -----------------------------------------------------------------------------
# 2. Helper Functions for Leaf & Stalk Geometry
# -----------------------------------------------------------------------------
def get_leaf_radius(a, L):
    """
    Returns the polar radius R for a taro (Colocasia) leaf contour given angle 'a' (in radians, [0, pi]).
    a = 0 is the apex tip (+Y), a = pi is the sinus notch (-Y).
    """
    pi = math.pi
    if a < pi * 0.25:
        t = a / (pi * 0.25)
        r = L * (1.0 - 0.18 * (t**1.4))
    elif a < pi * 0.5:
        t = (a - pi * 0.25) / (pi * 0.25)
        r = L * (0.82 - 0.16 * t)
    elif a < pi * 0.75:
        t = (a - pi * 0.5) / (pi * 0.25)
        r = L * (0.66 - 0.14 * t)
    elif a < pi * 0.9:
        t = (a - pi * 0.75) / (pi * 0.15)
        r = L * (0.52 - 0.26 * (t**0.8))
    else:
        t = (a - pi * 0.9) / (pi * 0.1)
        r = L * (0.26 - 0.08 * t)

    # Accentuate the acuminate tip at apex (a -> 0)
    if a < 0.22:
        tip_factor = ((0.22 - a) / 0.22) ** 2
        r += L * 0.07 * tip_factor

    return r


def create_petiole_mesh(bm, path_points, r_base, r_top):
    """
    Sweeps a circular/channeled cross-section along path_points to build a petiole/stalk.
    """
    n_pts = len(path_points)
    n_sides = 12
    rings = []

    for i, pt in enumerate(path_points):
        t = i / max(1, n_pts - 1)
        r = r_base * (1.0 - t) + r_top * t

        if i < n_pts - 1:
            tangent = (path_points[i + 1] - pt).normalized()
        else:
            tangent = (pt - path_points[i - 1]).normalized()

        up = mathutils.Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            up = mathutils.Vector((1, 0, 0))

        side = tangent.cross(up).normalized()
        normal = side.cross(tangent).normalized()

        ring_verts = []
        for s in range(n_sides):
            angle = (s / n_sides) * 2.0 * math.pi
            # Flatten/groove the inner side for realistic petiole cross-section
            local_r = r
            if math.cos(angle) < -0.1:
                local_r *= 0.82

            offset = (
                side * math.sin(angle) + normal * math.cos(angle)
            ) * local_r
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(n_pts - 1):
        for s in range(n_sides):
            s_next = (s + 1) % n_sides
            v1 = rings[i][s]
            v2 = rings[i][s_next]
            v3 = rings[i + 1][s_next]
            v4 = rings[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))

    bm.faces.new(rings[0])


def add_leaf_blade_to_bmesh(
    bm, L, width_scale, mat_transform, is_young=False
):
    """
    Constructs a detailed peltate leaf blade with 3D curvature, midrib fold, edge ruffles, and vein ridges.
    """
    n_rings = 14
    n_segs = 32
    vert_matrix = []

    p_center_local = mathutils.Vector((0, 0, 0))
    v_center = bm.verts.new(mat_transform @ p_center_local)

    for r_i in range(1, n_rings + 1):
        f_r = r_i / n_rings
        ring_verts = []
        for s_i in range(n_segs):
            phi = (s_i / n_segs) * 2.0 * math.pi
            if phi > math.pi:
                phi -= 2.0 * math.pi

            a = abs(phi)
            r_bound = get_leaf_radius(a, L) * width_scale

            r = f_r * r_bound
            x = r * math.sin(phi)
            y = r * math.cos(phi)

            # 3D Leaf shaping
            # 1. V-shape fold along midrib
            x_norm = x / (0.5 * L + 1e-4)
            z_fold = 0.14 * L * (x_norm**2) * math.exp(-0.45 * abs(x_norm))

            # 2. Longitudinal arching (droop towards apex)
            y_norm = y / L
            if y_norm > 0:
                z_arch = -0.24 * L * (y_norm**2.1)
            else:
                z_arch = -0.09 * L * (abs(y_norm) ** 1.3)

            # 3. Unfurling roll if young leaf
            if is_young:
                z_fold *= 1.7
                z_arch *= 0.4

            # 4. Margin undulations
            z_wave = (
                0.022 * L * (f_r**2) * math.sin(10.0 * phi)
                if f_r > 0.55
                else 0.0
            )

            # 5. Radiating vein pillowing effect
            z_vein = (
                0.012
                * L
                * f_r
                * math.cos(6.0 * phi)
                * math.sin(math.pi * f_r)
            )

            z = z_fold + z_arch + z_wave + z_vein

            p_local = mathutils.Vector((x, y, z))
            p_world = mat_transform @ p_local
            v = bm.verts.new(p_world)
            ring_verts.append(v)

        vert_matrix.append(ring_verts)

    # Faces: Central fan
    for s_i in range(n_segs):
        s_next = (s_i + 1) % n_segs
        bm.faces.new((v_center, vert_matrix[0][s_i], vert_matrix[0][s_next]))

    # Faces: Concentric rings
    for r_i in range(n_rings - 1):
        for s_i in range(n_segs):
            s_next = (s_i + 1) % n_segs
            v1 = vert_matrix[r_i][s_i]
            v2 = vert_matrix[r_i][s_next]
            v3 = vert_matrix[r_i + 1][s_next]
            v4 = vert_matrix[r_i + 1][s_i]
            bm.faces.new((v1, v2, v3, v4))

    # Underside Vein Ribs
    vein_paths = [
        # (start_local, end_local, r_start, r_end)
        (
            mathutils.Vector((0, -0.18 * L, -0.005 * L)),
            mathutils.Vector((0, 0.92 * L, -0.16 * L)),
            0.012 * L,
            0.003 * L,
        ),
        (
            mathutils.Vector((0, 0, 0)),
            mathutils.Vector((0.28 * L, -0.28 * L, -0.02 * L)),
            0.008 * L,
            0.002 * L,
        ),
        (
            mathutils.Vector((0, 0, 0)),
            mathutils.Vector((-0.28 * L, -0.28 * L, -0.02 * L)),
            0.008 * L,
            0.002 * L,
        ),
        (
            mathutils.Vector((0, 0.28 * L, -0.03 * L)),
            mathutils.Vector((0.38 * L, 0.32 * L, -0.05 * L)),
            0.006 * L,
            0.002 * L,
        ),
        (
            mathutils.Vector((0, 0.28 * L, -0.03 * L)),
            mathutils.Vector((-0.38 * L, 0.32 * L, -0.05 * L)),
            0.006 * L,
            0.002 * L,
        ),
        (
            mathutils.Vector((0, 0.58 * L, -0.08 * L)),
            mathutils.Vector((0.28 * L, 0.62 * L, -0.11 * L)),
            0.005 * L,
            0.0015 * L,
        ),
        (
            mathutils.Vector((0, 0.58 * L, -0.08 * L)),
            mathutils.Vector((-0.28 * L, 0.62 * L, -0.11 * L)),
            0.005 * L,
            0.0015 * L,
        ),
    ]

    for v_start, v_end, r1, r2 in vein_paths:
        n_sub = 8
        pts = []
        for i in range(n_sub):
            t = i / (n_sub - 1)
            p_loc = v_start.lerp(v_end, t)
            pts.append(mat_transform @ p_loc)
        create_petiole_mesh(bm, pts, r1, r2)


def add_base_sheaths_to_bmesh(bm):
    """
    Generates overlapping basal sheaths around origin Z=0.
    """
    n_sheaths = 7
    for i in range(n_sheaths):
        angle = (i / n_sheaths) * 2.0 * math.pi
        r_inner = 0.035 + 0.008 * (i % 2)
        height = 0.22 + 0.12 * (i / n_sheaths)

        n_rings = 8
        n_segs = 10
        rings = []
        for r_i in range(n_rings):
            t_h = r_i / (n_rings - 1)
            z = height * t_h
            w_angle = (math.pi * 0.75) * (1.0 - 0.4 * t_h)
            r_curr = r_inner * (1.0 - 0.15 * t_h)

            ring_verts = []
            for s_i in range(n_segs):
                t_s = (s_i / (n_segs - 1)) - 0.5
                a_curr = angle + t_s * w_angle
                x = r_curr * math.cos(a_curr)
                y = r_curr * math.sin(a_curr)
                if t_h < 0.25:
                    x *= 1.25
                    y *= 1.25
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
            rings.append(ring_verts)

        for r_i in range(n_rings - 1):
            for s_i in range(n_segs - 1):
                v1 = rings[r_i][s_i]
                v2 = rings[r_i][s_i + 1]
                v3 = rings[r_i + 1][s_i + 1]
                v4 = rings[r_i + 1][s_i]
                bm.faces.new((v1, v2, v3, v4))


# -----------------------------------------------------------------------------
# 3. Main Assembly Construction
# -----------------------------------------------------------------------------
def build_taro_plant():
    bm = bmesh.new()

    # Configuration for leaf cluster (angle_deg, height, spread, leaf_length, width_scale, droop_deg, is_young)
    leaf_configs = [
        # Outer mature leaves
        (0, 1.95, 1.15, 0.95, 0.65, 36, False),
        (45, 2.15, 1.30, 1.05, 0.68, 42, False),
        (95, 1.85, 1.05, 0.90, 0.62, 38, False),
        (150, 2.05, 1.20, 1.00, 0.66, 40, False),
        (205, 1.75, 1.00, 0.88, 0.60, 35, False),
        (260, 1.90, 1.10, 0.94, 0.64, 38, False),
        (310, 1.60, 0.85, 0.80, 0.58, 32, False),
        # Inner younger leaves
        (25, 1.35, 0.45, 0.60, 0.52, 20, True),
        (180, 1.15, 0.35, 0.50, 0.48, 16, True),
        (280, 0.80, 0.20, 0.35, 0.42, 10, True),  # Emerging shoot
    ]

    for (
        dir_angle_deg,
        height,
        spread,
        L,
        width_scale,
        droop_deg,
        is_young,
    ) in leaf_configs:
        rad = math.radians(dir_angle_deg)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        # Petiole path generation
        n_pts = 22
        r_base_off = 0.035
        p_base = mathutils.Vector((r_base_off * cos_a, r_base_off * sin_a, 0.0))

        path_pts = []
        for i in range(n_pts):
            t = i / (n_pts - 1)
            curr_spread = spread * (t**1.35)
            curr_h = height * (1.1 * t - 0.1 * (t**3))
            x = p_base.x + curr_spread * cos_a
            y = p_base.y + curr_spread * sin_a
            z = p_base.z + curr_h
            path_pts.append(mathutils.Vector((x, y, z)))

        # Petiole thickness taper
        r_base = 0.045 if not is_young else 0.025
        r_top = 0.018 if not is_young else 0.010
        create_petiole_mesh(bm, path_pts, r_base, r_top)

        # Compute transformation matrix for leaf attachment at top of petiole
        P_top = path_pts[-1]
        T_top = (path_pts[-1] - path_pts[-2]).normalized()

        D_out = mathutils.Vector((cos_a, sin_a, 0.0)).normalized()
        droop_rad = math.radians(droop_deg)
        Y_leaf = (
            D_out * math.cos(droop_rad)
            - mathutils.Vector((0, 0, 1)) * math.sin(droop_rad)
        ).normalized()

        Z_leaf = T_top
        X_leaf = Y_leaf.cross(Z_leaf).normalized()
        Y_leaf = Z_leaf.cross(X_leaf).normalized()

        mat_rot = mathutils.Matrix.Identity(3)
        mat_rot.col[0] = X_leaf
        mat_rot.col[1] = Y_leaf
        mat_rot.col[2] = Z_leaf

        mat_transform = mathutils.Matrix.Translation(P_top) @ mat_rot.to_4x4()

        # Add leaf blade mesh
        add_leaf_blade_to_bmesh(
            bm, L, width_scale, mat_transform, is_young=is_young
        )

    # Add central ground sheaths
    add_base_sheaths_to_bmesh(bm)

    # Recalculate normals & create object
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh_data = bpy.data.meshes.new("Taro_Plant_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    plant_obj = bpy.data.objects.new("Taro_Plant", mesh_data)
    bpy.context.collection.objects.link(plant_obj)

    bpy.context.view_layer.objects.active = plant_obj
    plant_obj.select_set(True)

    # -------------------------------------------------------------------------
    # 4. Modifiers & Smooth Shading
    # -------------------------------------------------------------------------
    bpy.ops.object.shade_smooth()

    # Solidify modifier for realistic leaf thickness
    sol_mod = plant_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sol_mod.thickness = 0.003
    sol_mod.offset = 0.0

    # Subdivision surface modifier for smooth organic curvature
    sub_mod = plant_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    sub_mod.levels = 1
    sub_mod.render_levels = 2

    # -------------------------------------------------------------------------
    # 5. Material Setup (Light Green Taro Coloring)
    # -------------------------------------------------------------------------
    mat = bpy.data.materials.new(name="Taro_Light_Green")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.48, 0.14, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.15
            bsdf.inputs["Subsurface Color"].default_value = (
                0.35,
                0.58,
                0.18,
                1.0,
            )

    plant_obj.data.materials.append(mat)


# Execute construction
build_taro_plant()
