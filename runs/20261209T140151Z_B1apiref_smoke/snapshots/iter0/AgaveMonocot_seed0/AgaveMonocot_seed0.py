import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

def build_agave_plant():
    clear_scene()
    random.seed(42)

    bm = bmesh.new()

    # Central core stem base
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=24,
        radius1=0.38,
        radius2=0.06,
        depth=0.45,
        matrix=Matrix.Translation((0, 0, 0.08))
    )

    num_leaves = 52
    golden_angle = 2.39996323  # ~137.50776 degrees in radians

    for k in range(num_leaves):
        # Normalized age: 0.0 (outermost, oldest) to 1.0 (innermost, youngest center)
        u = k / (num_leaves - 1)

        jitter_angle = random.uniform(-0.05, 0.05)
        jitter_len = random.uniform(0.95, 1.05)
        jitter_width = random.uniform(0.93, 1.07)

        phi = k * golden_angle + jitter_angle

        # Parametric dimensions based on leaf position in rosette
        leaf_len = (2.2 * (1.0 - 0.72 * (u ** 0.8))) * jitter_len
        max_w = (0.34 * (1.0 - 0.62 * (u ** 0.85))) * jitter_width
        max_t = 0.075 * (1.0 - 0.55 * (u ** 0.9))

        # Tilt angles (outer leaves arch outward/downward, inner leaves stay upright)
        tilt_start = math.radians(68.0 * ((1.0 - u) ** 1.2) + 4.0)
        tilt_end = math.radians(98.0 * ((1.0 - u) ** 1.1) + 10.0)

        # Base positioning along stem core
        r_base = 0.34 * (1.0 - 0.88 * u)
        z_base = -0.12 + 0.38 * (u ** 1.2)

        N_slices = 24
        step_len = leaf_len / N_slices

        # Spine path calculation
        path_pts = []
        path_dirs = []
        path_ups = []
        curr_p = Vector((0.0, 0.0, 0.0))

        for j in range(N_slices + 1):
            t = j / N_slices
            angle = tilt_start + (tilt_end - tilt_start) * (t ** 1.25)

            dir_v = Vector((0.0, math.sin(angle), math.cos(angle))).normalized()
            up_v = Vector((0.0, -math.cos(angle), math.sin(angle))).normalized()

            path_pts.append(curr_p.copy())
            path_dirs.append(dir_v)
            path_ups.append(up_v)

            curr_p += dir_v * step_len

        # Transform local leaf frame to rosette position
        rot_m = Matrix.Rotation(phi, 4, 'Z')
        roll_angle = random.uniform(-0.04, 0.04)
        roll_m = Matrix.Rotation(roll_angle, 4, 'Y')
        trans_pos = Vector((r_base * math.cos(phi), r_base * math.sin(phi), z_base))
        trans_m = Matrix.Translation(trans_pos)

        leaf_transform = trans_m @ rot_m @ roll_m

        num_teeth = max(4, int(14 * (1.0 - 0.7 * u)))
        ring_verts_all = []

        # Generate cross-section slices along leaf length
        for j in range(N_slices):
            t = j / N_slices
            P = path_pts[j]
            D = path_dirs[j]
            U = path_ups[j]
            R = Vector((1.0, 0.0, 0.0))

            # Width profile (narrow base -> wide middle -> sharp tip taper)
            if t < 0.22:
                w_fac = 0.35 + 0.65 * math.sin((t / 0.22) * (math.pi / 2))
            elif t < 0.86:
                f = (t - 0.22) / (0.86 - 0.22)
                w_fac = 1.0 - 0.75 * (f ** 1.1)
            else:
                f = (t - 0.86) / (1.0 - 0.86)
                w_fac = 0.25 * ((1.0 - f) ** 1.5) + 0.02

            w = max_w * w_fac

            # Thickness profile
            if t < 0.2:
                t_fac = 0.6 + 0.4 * (t / 0.2)
            elif t < 0.86:
                f = (t - 0.2) / (0.86 - 0.2)
                t_fac = 1.0 - 0.6 * f
            else:
                f = (t - 0.86) / (1.0 - 0.86)
                t_fac = 0.4 * (1.0 - f) + 0.05

            thick = max_t * t_fac

            # Sharp marginal teeth along edges
            tooth_x = 0.0
            tooth_y = 0.0
            tooth_z = 0.0

            if 0.10 < t < 0.84:
                phase = ((t - 0.10) / 0.74) * num_teeth
                frac = phase - math.floor(phase)
                if frac > 0.58:
                    tf = math.sin((frac - 0.58) / 0.42 * math.pi)
                    tooth_x = tf * max_w * 0.15
                    tooth_y = tf * step_len * 0.45
                    tooth_z = tf * thick * 0.15

            # 8-point cross-section profile: scooped upper surface, keeled bottom
            offsets = [
                -R * (w * 0.5 + tooth_x) + U * (thick * 0.30 + tooth_z) + D * tooth_y,  # 0: Left margin
                -R * (w * 0.25) + U * (thick * 0.20),                                    # 1: Top mid-left
                U * (thick * 0.12),                                                      # 2: Top center (channel)
                R * (w * 0.25) + U * (thick * 0.20),                                     # 3: Top mid-right
                R * (w * 0.5 + tooth_x) + U * (thick * 0.30 + tooth_z) + D * tooth_y,   # 4: Right margin
                R * (w * 0.25) - U * (thick * 0.35),                                     # 5: Bottom mid-right
                -U * (thick * 0.70),                                                     # 6: Bottom keel
                -R * (w * 0.25) - U * (thick * 0.35),                                    # 7: Bottom mid-left
            ]

            ring_bm_verts = []
            for v_off in offsets:
                pt_local = P + v_off
                pt_world = leaf_transform @ pt_local
                ring_bm_verts.append(bm.verts.new(pt_world))

            ring_verts_all.append(ring_bm_verts)

        # Terminal spine point at tip
        P_tip_local = path_pts[N_slices] + path_dirs[N_slices] * (step_len * 0.5)
        P_tip_world = leaf_transform @ P_tip_local
        v_tip = bm.verts.new(P_tip_world)

        # Quad faces connecting consecutive cross-section rings
        for j in range(N_slices - 1):
            r1 = ring_verts_all[j]
            r2 = ring_verts_all[j + 1]
            for m in range(8):
                m_next = (m + 1) % 8
                bm.faces.new((r1[m], r1[m_next], r2[m_next], r2[m]))

        # Triangles closing the tip
        r_last = ring_verts_all[N_slices - 1]
        for m in range(8):
            m_next = (m + 1) % 8
            bm.faces.new((r_last[m], r_last[m_next], v_tip))

        # Cap base ring
        r_base_ring = ring_verts_all[0]
        bm.faces.new(list(reversed(r_base_ring)))

    # Ensure clean normals across all generated geometry
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Transfer BMesh to standard Blender mesh data
    mesh_data = bpy.data.meshes.new("Agave_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    agave_obj = bpy.data.objects.new("Agave_Plant", mesh_data)
    bpy.context.collection.objects.link(agave_obj)

    # Set as active and smooth shade
    bpy.context.view_layer.objects.active = agave_obj
    agave_obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Add Subdivision Surface for high fidelity organic curves
    subsurf = agave_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    mesh_data.update()
    return agave_obj

build_agave_plant()
