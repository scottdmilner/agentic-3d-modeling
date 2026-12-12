import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def build_fan_palm_leaf():
    clear_scene()

    # -------------------------------------------------------------
    # 1. LEAF BLADE GEOMETRY
    # -------------------------------------------------------------
    bm_blade = bmesh.new()

    num_leaflets = 36
    half_angle = math.radians(105)  # 210 degree total spread
    r_min = 0.015                   # Reduced to connect cleanly at petiole origin
    r_max_center = 0.88
    r_max_side = 0.50

    M_fused = 5
    M_split = 7
    M_total = M_fused + M_split

    tilt_angle = math.radians(34)
    rot_matrix = Matrix.Rotation(tilt_angle, 4, 'X')
    blade_origin = Vector((0.0, -0.04, 1.05))

    v_grid = {}

    # Radial maximums with natural variation per leaflet
    leaflet_r_max = []
    for k in range(num_leaflets):
        theta_c = -half_angle + (k + 0.5) * (2.0 * half_angle / num_leaflets)
        rel_angle = theta_c / half_angle
        base_r = r_max_side + (r_max_center - r_max_side) * math.pow(max(0.0, 1.0 - rel_angle**2), 0.65)
        var = 1.0 + 0.025 * math.sin(k * 2.8) + 0.015 * math.cos(k * 4.2)
        leaflet_r_max.append(base_r * var)

    # Generate Vertices
    for m in range(M_total + 1):
        u = m / M_total
        is_fused = (m <= M_fused)
        is_tip = (m == M_total)

        for k in range(num_leaflets):
            theta_c = -half_angle + (k + 0.5) * (2.0 * half_angle / num_leaflets)
            theta_l = -half_angle + k * (2.0 * half_angle / num_leaflets)
            theta_r = -half_angle + (k + 1) * (2.0 * half_angle / num_leaflets)
            delta_theta = theta_r - theta_l

            rk_max = leaflet_r_max[k]
            r = r_min + u * (rk_max - r_min)

            # Pleat amplitude
            r_norm = (r - r_min) / max(0.001, rk_max - r_min)
            h_pleat = 0.038 * math.sin(math.pi * r_norm)**0.6

            # Surface curvature & droop
            z_arch = -0.12 * math.pow(r / r_max_center, 1.4)
            z_droop = -0.26 * math.pow(max(0.0, (r - 0.35) / (r_max_center - 0.35)), 2.1) if r > 0.35 else 0.0

            for p in range(5):
                # Shared vertices across fused adjacent leaflets
                if is_fused and k > 0 and p == 0:
                    v_grid[(m, k, p)] = v_grid[(m, k - 1, 4)]
                    continue

                # Tip convergence
                if is_tip:
                    if p > 0:
                        v_grid[(m, k, p)] = v_grid[(m, k, 0)]
                        continue

                t_param = -1.0 + p * 0.5  # -1.0, -0.5, 0.0, 0.5, 1.0

                if is_fused:
                    th = theta_c + t_param * (0.5 * delta_theta)
                else:
                    split_progress = (m - M_fused) / M_split
                    w_frac = 1.0 - 0.80 * math.pow(split_progress, 0.85)
                    th = theta_c + t_param * (0.5 * delta_theta * w_frac)

                x_local = r * math.sin(th)
                y_local = r * math.cos(th) + 0.02 * (r / r_max_center)**2
                z_fold = h_pleat * math.cos(t_param * math.pi)
                z_local = z_arch + z_droop + z_fold

                pos_local = Vector((x_local, y_local, z_local))
                pos_world = blade_origin + (rot_matrix @ pos_local)

                v_grid[(m, k, p)] = bm_blade.verts.new(pos_world)

    # Generate Faces
    for m in range(M_total):
        for k in range(num_leaflets):
            for p in range(4):
                v1 = v_grid[(m, k, p)]
                v2 = v_grid[(m, k, p + 1)]
                v3 = v_grid[(m + 1, k, p + 1)]
                v4 = v_grid[(m + 1, k, p)]

                face_verts = []
                for v in [v1, v2, v3, v4]:
                    if not face_verts or face_verts[-1] != v:
                        face_verts.append(v)
                if len(face_verts) > 1 and face_verts[0] == face_verts[-1]:
                    face_verts.pop()

                if len(face_verts) >= 3:
                    try:
                        bm_blade.faces.new(face_verts)
                    except ValueError:
                        pass

    bm_blade.normal_update()

    # -------------------------------------------------------------
    # 2. PETIOLE (STEM) GEOMETRY
    # -------------------------------------------------------------
    bm_stem = bmesh.new()

    num_stem_rings = 40
    z_start, z_end = 0.0, 1.15  # Extended so petiole penetrates into leaf origin

    stem_rings = []
    for i in range(num_stem_rings + 1):
        t = i / num_stem_rings
        z = z_start + t * (z_end - z_start)
        y = -0.22 * math.pow(max(0.0, 1.0 - t), 1.6) - 0.04
        x = 0.0

        w = 0.022 * (1.0 - 0.30 * t)  # width
        h = 0.018 * (1.0 - 0.30 * t)  # thickness

        center = Vector((x, y, z))

        ring_v = []
        num_p = 12
        for j in range(num_p):
            ang = 2.0 * math.pi * j / num_p
            dx = math.cos(ang) * w
            dy = math.sin(ang) * h

            # Concave groove on top (+Y side)
            if math.sin(ang) > 0:
                dy *= 0.45 + 0.55 * (1.0 - math.pow(abs(math.cos(ang)), 1.5))

            pt = center + Vector((dx, dy, 0))
            ring_v.append(bm_stem.verts.new(pt))

        stem_rings.append(ring_v)

        if i > 0:
            r1 = stem_rings[i - 1]
            r2 = stem_rings[i]
            for j in range(num_p):
                j_next = (j + 1) % num_p
                bm_stem.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Caps for stem ends
    bm_stem.faces.new(reversed(stem_rings[0]))
    bm_stem.faces.new(stem_rings[-1])

    # Small petiole teeth along margins
    num_teeth = 16
    for i in range(num_teeth):
        t = 0.12 + 0.75 * (i / (num_teeth - 1))
        z = z_start + t * (z_end - z_start)
        y = -0.22 * math.pow(max(0.0, 1.0 - t), 1.6) - 0.04
        w = 0.022 * (1.0 - 0.30 * t)

        for side in [-1, 1]:
            p_b1 = Vector((side * w, y - 0.007, z - 0.006))
            p_b2 = Vector((side * w, y + 0.007, z + 0.004))
            p_tp = Vector((side * (w + 0.010), y + 0.004, z + 0.008))

            v_b1 = bm_stem.verts.new(p_b1)
            v_b2 = bm_stem.verts.new(p_b2)
            v_tp = bm_stem.verts.new(p_tp)
            bm_stem.faces.new([v_b1, v_b2, v_tp])

    bm_stem.normal_update()

    # -------------------------------------------------------------
    # 3. HASTULA (JUNCTION COLLAR) GEOMETRY (SOLID VOLUMETRIC MESH)
    # -------------------------------------------------------------
    bm_hastula = bmesh.new()
    hc = Vector((0.0, -0.04, 1.04))

    # Closed 3D wedge enclosing petiole top & blade center
    v0 = bm_hastula.verts.new(hc + Vector((0.0, 0.035, 0.06)))    # apex top
    v1 = bm_hastula.verts.new(hc + Vector((-0.035, -0.01, 0.00))) # left corner
    v2 = bm_hastula.verts.new(hc + Vector((0.035, -0.01, 0.00)))  # right corner
    v3 = bm_hastula.verts.new(hc + Vector((0.0, 0.02, 0.01)))     # front center
    v4 = bm_hastula.verts.new(hc + Vector((0.0, -0.025, -0.03)))  # back base
    v5 = bm_hastula.verts.new(hc + Vector((0.0, 0.01, -0.03)))   # front base

    bm_hastula.faces.new([v1, v3, v0])
    bm_hastula.faces.new([v3, v2, v0])
    bm_hastula.faces.new([v1, v0, v4])
    bm_hastula.faces.new([v2, v4, v0])
    bm_hastula.faces.new([v1, v4, v5])
    bm_hastula.faces.new([v2, v5, v4])
    bm_hastula.faces.new([v1, v5, v3])
    bm_hastula.faces.new([v2, v3, v5])
    bm_hastula.normal_update()

    # -------------------------------------------------------------
    # 4. CONVERT TO BLENDER OBJECTS & APPLY MODIFIERS
    # -------------------------------------------------------------
    blade_mesh = bpy.data.meshes.new("BladeMesh")
    bm_blade.to_mesh(blade_mesh)
    bm_blade.free()
    blade_obj = bpy.data.objects.new("Blade", blade_mesh)
    bpy.context.collection.objects.link(blade_obj)

    # Solidify modifier for realistic leaf sheet thickness
    mod_sol = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0018
    mod_sol.offset = 0.0
    mod_sol.use_rim = True

    # Subdivision modifier for smooth folds and tips
    mod_sub_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_blade.levels = 1
    mod_sub_blade.render_levels = 2

    stem_mesh = bpy.data.meshes.new("StemMesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()
    stem_obj = bpy.data.objects.new("Stem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)

    mod_sub_stem = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_stem.levels = 1

    hastula_mesh = bpy.data.meshes.new("HastulaMesh")
    bm_hastula.to_mesh(hastula_mesh)
    bm_hastula.free()
    hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
    bpy.context.collection.objects.link(hastula_obj)

    mod_sub_hastula = hastula_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_hastula.levels = 1

    # Set Smooth Shading
    for msh in [blade_mesh, stem_mesh, hastula_mesh]:
        msh.polygons.foreach_set("use_smooth", [True] * len(msh.polygons))

    # Join into single final object
    bpy.ops.object.select_all(action='DESELECT')
    blade_obj.select_set(True)
    stem_obj.select_set(True)
    hastula_obj.select_set(True)
    bpy.context.view_layer.objects.active = blade_obj

    bpy.ops.object.join()

    final_obj = blade_obj
    final_obj.name = "Fan_Palm_Leaf"

    # Shift base to origin
    final_obj.location = Vector((0.0, 0.10, 0.0))

build_fan_palm_leaf()