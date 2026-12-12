import bmesh
import bpy
import math
from mathutils import Vector

# Clear default scene objects and meshes
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)


def create_fan_palm_leaf():
    # --- Structural Parameters ---
    num_segments = 30  # Number of radiating palmate leaf segments
    total_arc = math.radians(220)  # Total angle of fan spread
    start_angle = -total_arc / 2.0
    delta_angle = total_arc / num_segments

    M_fused = 5  # Radial rings in fused base region
    M_split = 6  # Radial rings in split segment region
    M_total = M_fused + M_split  # Total radial rings

    r_in = 0.05  # Blade inner radius at hastula
    R_max_center = 0.95  # Maximum radius for central segments

    petiole_len = 0.85
    petiole_steps = 16

    bm = bmesh.new()

    # --- Helper Functions ---
    def get_segment_max_r(k):
        # Center segments are longer, outer lateral segments taper down
        t = k / (num_segments - 1) if num_segments > 1 else 0.5
        s = 0.65 + 0.35 * math.sin(math.pi * t) ** 0.85
        return R_max_center * s

    def compute_blade_pos(r, theta, z_fold_offset):
        # Curvature and organic droop of the leaf blade
        u = r / R_max_center
        # Transverse arch (center lifts higher)
        z_arch = 0.12 * math.cos(theta * 0.70) * min(u / 0.4, 1.0)
        # Radial droop (tips bow downward under gravity)
        z_droop = -0.30 * (u**2.2)
        x = r * math.sin(theta)
        y = r * math.cos(theta)
        z = z_arch + z_droop + z_fold_offset
        return Vector((x, y, z))

    # --- 1. GENERATE BLADE VERTICES ---
    rings_bound = {}
    rings_center = {}
    rings_left = {}
    rings_right = {}
    tip_verts = []

    for j in range(M_total):
        u = j / (M_total - 1)
        # Plication (accordion fold height)
        h_fold = 0.055 * math.sin(math.pi * (u**0.75))

        if j <= M_fused:
            # Fused inner blade zone
            b_list = []
            for k in range(num_segments + 1):
                theta_b = start_angle + k * delta_angle
                r_seg_left = (
                    get_segment_max_r(k - 1) if k > 0 else get_segment_max_r(0)
                )
                r_seg_right = (
                    get_segment_max_r(k)
                    if k < num_segments
                    else get_segment_max_r(num_segments - 1)
                )
                R_max_b = 0.5 * (r_seg_left + r_seg_right)
                r_b = r_in + (R_max_b - r_in) * u
                pos = compute_blade_pos(r_b, theta_b, -h_fold / 2.0)
                b_list.append(bm.verts.new(pos))
            rings_bound[j] = b_list

            c_list = []
            for k in range(num_segments):
                theta_c = start_angle + (k + 0.5) * delta_angle
                r_c = r_in + (get_segment_max_r(k) - r_in) * u
                pos = compute_blade_pos(r_c, theta_c, +h_fold / 2.0)
                c_list.append(bm.verts.new(pos))
            rings_center[j] = c_list

        elif j < M_total - 1:
            # Outer split segment zone
            split_progress = (j - M_fused) / (M_total - 1 - M_fused)
            gap_frac = 0.30 * split_progress

            c_list, l_list, r_list = [], [], []
            for k in range(num_segments):
                theta_c = start_angle + (k + 0.5) * delta_angle
                theta_l = theta_c - (0.5 * delta_angle) * (1.0 - gap_frac)
                theta_r = theta_c + (0.5 * delta_angle) * (1.0 - gap_frac)

                R_max_k = get_segment_max_r(k)
                r_k = r_in + (R_max_k - r_in) * u
                valley_z = -h_fold / 2.0 * (1.0 - 0.35 * split_progress)

                pos_c = compute_blade_pos(r_k, theta_c, +h_fold / 2.0)
                pos_l = compute_blade_pos(r_k, theta_l, valley_z)
                pos_r = compute_blade_pos(r_k, theta_r, valley_z)

                c_list.append(bm.verts.new(pos_c))
                l_list.append(bm.verts.new(pos_l))
                r_list.append(bm.verts.new(pos_r))

            rings_center[j] = c_list
            rings_left[j] = l_list
            rings_right[j] = r_list

        else:
            # Pointed segment tips
            for k in range(num_segments):
                theta_c = start_angle + (k + 0.5) * delta_angle
                R_max_k = get_segment_max_r(k)
                pos_tip = compute_blade_pos(R_max_k, theta_c, 0.0)
                tip_verts.append(bm.verts.new(pos_tip))

    # --- 2. BUILD BLADE FACES ---
    # Fused Zone Quads
    for j in range(M_fused):
        for k in range(num_segments):
            bm.faces.new(
                (
                    rings_bound[j][k],
                    rings_center[j][k],
                    rings_center[j + 1][k],
                    rings_bound[j + 1][k],
                )
            )
            bm.faces.new(
                (
                    rings_center[j][k],
                    rings_bound[j][k + 1],
                    rings_bound[j + 1][k + 1],
                    rings_center[j + 1][k],
                )
            )

    # Transition Ring (Fused to Split)
    j = M_fused
    for k in range(num_segments):
        bm.faces.new(
            (
                rings_bound[j][k],
                rings_center[j][k],
                rings_center[j + 1][k],
                rings_left[j + 1][k],
            )
        )
        bm.faces.new(
            (
                rings_center[j][k],
                rings_bound[j][k + 1],
                rings_right[j + 1][k],
                rings_center[j + 1][k],
            )
        )

    # Split Zone Quads & Tips
    for j in range(M_fused + 1, M_total - 1):
        for k in range(num_segments):
            if j < M_total - 2:
                bm.faces.new(
                    (
                        rings_left[j][k],
                        rings_center[j][k],
                        rings_center[j + 1][k],
                        rings_left[j + 1][k],
                    )
                )
                bm.faces.new(
                    (
                        rings_center[j][k],
                        rings_right[j][k],
                        rings_right[j + 1][k],
                        rings_center[j + 1][k],
                    )
                )
            else:
                bm.faces.new(
                    (rings_left[j][k], rings_center[j][k], tip_verts[k])
                )
                bm.faces.new(
                    (rings_center[j][k], rings_right[j][k], tip_verts[k])
                )

    # --- 3. GENERATE PETIOLE (STEM) & HASTULA ---
    def get_petiole_profile(w, h):
        return [
            Vector((0.0, -0.15 * h, 0.0)),
            Vector((0.55 * w, 0.25 * h, 0.0)),
            Vector((w, 0.0, 0.0)),
            Vector((0.70 * w, -0.80 * h, 0.0)),
            Vector((0.0, -h, 0.0)),
            Vector((-0.70 * w, -0.80 * h, 0.0)),
            Vector((-w, 0.0, 0.0)),
            Vector((-0.55 * w, 0.25 * h, 0.0)),
        ]

    petiole_rings = []
    for i in range(petiole_steps + 1):
        t = i / petiole_steps
        py = -0.50 * (1.0 - t) - 0.08 * (1.0 - t) ** 2
        pz = -0.75 * (1.0 - t) - 0.15 * (1.0 - t) ** 2
        pos = Vector((0.0, py, pz))

        tangent = (
            Vector((0.0, 0.6, 0.8)).normalized()
            if i == petiole_steps
            else Vector(
                (
                    0.0,
                    -0.50 * (1.0 - (i + 1) / petiole_steps)
                    - 0.08 * (1.0 - (i + 1) / petiole_steps) ** 2
                    - py,
                    -0.75 * (1.0 - (i + 1) / petiole_steps)
                    - 0.15 * (1.0 - (i + 1) / petiole_steps) ** 2
                    - pz,
                )
            ).normalized()
        )

        side = Vector((1.0, 0.0, 0.0))
        up = tangent.cross(side).normalized()
        side = up.cross(tangent).normalized()

        w = 0.016 * (1.0 + 0.5 * (1.0 - t))
        h = 0.012 * (1.0 + 0.4 * (1.0 - t))

        profile_local = get_petiole_profile(w, h)
        ring_verts = [
            bm.verts.new(pos + side * p_loc.x + up * p_loc.y)
            for p_loc in profile_local
        ]
        petiole_rings.append(ring_verts)

    # Petiole Tube Faces
    for i in range(petiole_steps):
        r1, r2 = petiole_rings[i], petiole_rings[i + 1]
        for p in range(len(r1)):
            p_next = (p + 1) % len(r1)
            bm.faces.new((r1[p], r1[p_next], r2[p_next], r2[p]))

    # Petiole Bottom Cap
    r0 = petiole_rings[0]
    bm.faces.new((r0[0], r0[1], r0[2], r0[3]))
    bm.faces.new((r0[0], r0[3], r0[4], r0[7]))
    bm.faces.new((r0[4], r0[5], r0[6], r0[7]))

    # Hastula Crest
    hastula_center = bm.verts.new(Vector((0.0, 0.02, 0.025)))
    hastula_left = bm.verts.new(Vector((-0.025, 0.035, 0.01)))
    hastula_right = bm.verts.new(Vector((0.025, 0.035, 0.01)))
    hastula_base = petiole_rings[-1][0]

    bm.faces.new(
        (hastula_base, petiole_rings[-1][1], hastula_right, hastula_center)
    )
    bm.faces.new(
        (hastula_base, hastula_center, hastula_left, petiole_rings[-1][7])
    )

    # Skin Leaf Base to Petiole Top
    leaf_base = rings_bound[0]
    n_lb = len(leaf_base)
    top_p = petiole_rings[-1]
    n_p = len(top_p)

    for k in range(n_lb - 1):
        v1, v2 = leaf_base[k], leaf_base[k + 1]
        p_idx = int((k / (n_lb - 1)) * (n_p - 1))
        p_idx_next = int(((k + 1) / (n_lb - 1)) * (n_p - 1))
        if p_idx == p_idx_next:
            bm.faces.new((v1, v2, top_p[p_idx]))
        else:
            bm.faces.new((v1, v2, top_p[p_idx_next], top_p[p_idx]))

    # --- 4. CREATE OBJECT & APPLY MODIFIERS ---
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh_data = bpy.data.meshes.new("PalmLeafMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    leaf_obj = bpy.data.objects.new("PalmLeaf", mesh_data)
    bpy.context.scene.collection.objects.link(leaf_obj)

    # Smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Solidify Modifier
    mod_solid = leaf_obj.modifiers.new("Solidify", "SOLIDIFY")
    mod_solid.thickness = 0.0022
    mod_solid.offset = 0.0
    mod_solid.use_even_offset = True

    # Subdivision Surface
    mod_sub = leaf_obj.modifiers.new("Subdivision", "SUBSURF")
    mod_sub.levels = 1
    mod_sub.render_levels = 2

    # Orientation for elevated perspective presentation
    leaf_obj.rotation_euler = (math.radians(15), math.radians(-10), 0.0)

    return leaf_obj


create_fan_palm_leaf()
