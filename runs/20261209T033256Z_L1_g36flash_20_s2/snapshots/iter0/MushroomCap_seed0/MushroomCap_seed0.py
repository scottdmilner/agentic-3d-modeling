import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_materials():
    # Upper cap material (Beige-tan color)
    mat_cap = bpy.data.materials.new(name="Mushroom_Cap_Top")
    mat_cap.use_nodes = True
    nodes_cap = mat_cap.node_tree.nodes
    bsdf_cap = nodes_cap.get("Principled BSDF")
    if bsdf_cap:
        bsdf_cap.inputs["Base Color"].default_value = (0.78, 0.65, 0.48, 1.0)
        bsdf_cap.inputs["Roughness"].default_value = 0.55
        if "Subsurface Weight" in bsdf_cap.inputs:
            bsdf_cap.inputs["Subsurface Weight"].default_value = 0.15
        if "Subsurface Color" in bsdf_cap.inputs:
            bsdf_cap.inputs["Subsurface Color"].default_value = (
                0.85,
                0.72,
                0.55,
                1.0,
            )

    # Gill material (Dark chocolate brown underside)
    mat_gills = bpy.data.materials.new(name="Mushroom_Gills_Underside")
    mat_gills.use_nodes = True
    nodes_gills = mat_gills.node_tree.nodes
    bsdf_gills = nodes_gills.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.12, 0.07, 0.05, 1.0)
        bsdf_gills.inputs["Roughness"].default_value = 0.80
        if "Subsurface Weight" in bsdf_gills.inputs:
            bsdf_gills.inputs["Subsurface Weight"].default_value = 0.10

    return mat_cap, mat_gills


def safe_add_face(bm, verts, mat_idx):
    clean_verts = []
    for v in verts:
        if not clean_verts or clean_verts[-1] != v:
            clean_verts.append(v)
    if len(clean_verts) >= 3 and clean_verts[0] == clean_verts[-1]:
        clean_verts.pop()

    if len(clean_verts) >= 3:
        try:
            f = bm.faces.new(clean_verts)
            f.material_index = mat_idx
            return f
        except ValueError:
            pass
    return None


def build_cap(bm, cap_mat_idx, gill_mat_idx):
    Nt = 80
    Ntheta = 140

    grid_verts = []

    for i in range(Nt):
        t = i / (Nt - 1)
        row = []
        for j in range(Ntheta):
            theta = 2.0 * math.pi * j / Ntheta

            # Macro irregular shape deformation for organic dome
            d_macro = (
                0.075 * math.sin(3 * theta)
                + 0.045 * math.sin(5 * theta + 1.2)
                + 0.025 * math.cos(7 * theta - 0.5)
            )

            if t <= 0.35:
                # Underside inner ceiling contour
                s = t / 0.35
                r_base = 0.35 + (2.05 - 0.35) * s
                z_base = 0.38 + 0.68 * (1.0 - (1.0 - s) ** 2) - 0.05 * s
                r = r_base * (1.0 + 0.5 * d_macro)
                z = z_base + d_macro * 0.25 * s
                mat_id = gill_mat_idx

            elif t <= 0.44:
                # Curved rim edge lip
                s = (t - 0.35) / 0.09
                alpha = -math.pi / 2.0 + s * math.pi
                r_center = 2.05 * (1.0 + 0.5 * d_macro)
                z_center = 0.33 + d_macro * 0.25
                R_lip = 0.13
                r = r_center + R_lip * math.cos(alpha)
                z = z_center + R_lip * math.sin(alpha)
                mat_id = cap_mat_idx if s > 0.4 else gill_mat_idx

            else:
                # Upper cap surface with procedural organic wavy lines
                s = (t - 0.44) / 0.56
                u_top = 1.0 - s  # 1 at margin, 0 at apex

                r_base = 2.18 * math.sin(u_top * math.pi / 2.0) ** 0.85
                z_base = 0.46 + 0.95 * math.cos(u_top * math.pi / 2.0) ** 1.15

                # Layered frequencies for organic wavy surface pattern
                w1 = math.sin(
                    42.0 * u_top + 10.0 * math.cos(4.0 * theta) + 3.0 * theta
                )
                w2 = math.cos(
                    60.0 * theta / (2.0 * math.pi) + 20.0 * (u_top**1.3)
                )
                w3 = math.sin(20.0 * theta + 32.0 * u_top)
                w4 = math.sin(8.0 * theta)

                wavy = (
                    0.034 * w1 + 0.022 * w2 + 0.016 * w3 + 0.010 * w4
                ) * math.sin(u_top * math.pi) ** 0.55

                r = (
                    r_base * (1.0 + 0.4 * d_macro)
                    + wavy * math.cos(u_top * math.pi / 2.0) * 1.4
                )
                z = (
                    z_base
                    + d_macro * 0.22 * math.sin(u_top * math.pi)
                    + wavy * 1.3
                )
                mat_id = cap_mat_idx

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            v = bm.verts.new((x, y, z))
            row.append((v, mat_id))

        grid_verts.append(row)

    # Generate grid quad faces
    for i in range(Nt - 1):
        for j in range(Ntheta):
            j_next = (j + 1) % Ntheta
            v0, m0 = grid_verts[i][j]
            v1, m1 = grid_verts[i][j_next]
            v2, m2 = grid_verts[i + 1][j_next]
            v3, m3 = grid_verts[i + 1][j]

            safe_add_face(bm, (v0, v1, v2, v3), m2)


def build_gills(bm, gill_mat_idx):
    N_gills = 240

    for i in range(N_gills):
        theta_base = 2.0 * math.pi * i / N_gills

        mod4 = i % 4
        if mod4 == 0:
            r_start = 0.38
            h_max = 0.28
        elif mod4 == 2:
            r_start = 0.95
            h_max = 0.22
        else:
            r_start = 1.45
            h_max = 0.16

        r_end = 2.04
        theta_offset = 0.015 * math.sin(5.0 * theta_base)
        theta_gill = theta_base + theta_offset

        N_seg = 10
        thickness = 0.010

        blade_left_top = []
        blade_right_top = []
        blade_left_bot = []
        blade_right_bot = []

        for seg in range(N_seg + 1):
            s = seg / N_seg
            r = r_start + (r_end - r_start) * s

            d_macro = (
                0.075 * math.sin(3 * theta_gill)
                + 0.045 * math.sin(5 * theta_gill + 1.2)
                + 0.025 * math.cos(7 * theta_gill - 0.5)
            )

            s_ceil = max(0.0, min(1.0, (r - 0.35) / (2.05 - 0.35)))
            z_ceil = (
                0.38
                + 0.68 * (1.0 - (1.0 - s_ceil) ** 2)
                - 0.05 * s_ceil
                + d_macro * 0.25 * s_ceil
            )

            h = (
                h_max
                * math.sin(s * math.pi) ** 0.65
                * (1.0 - 0.12 * math.sin(4.0 * s * math.pi))
            )
            z_bot = z_ceil - h

            w_lat = 0.010 * math.sin(18.0 * s + 4.0 * theta_gill)
            th_curr = theta_gill + w_lat / r

            cos_t = math.cos(th_curr)
            sin_t = math.sin(th_curr)
            nx = -sin_t
            ny = cos_t

            cx = r * cos_t
            cy = r * sin_t
            half_t = thickness * 0.5

            v_tl = bm.verts.new(
                (cx + nx * half_t, cy + ny * half_t, z_ceil - 0.01)
            )
            v_tr = bm.verts.new(
                (cx - nx * half_t, cy - ny * half_t, z_ceil - 0.01)
            )
            v_bl = bm.verts.new((cx + nx * half_t, cy + ny * half_t, z_bot))
            v_br = bm.verts.new((cx - nx * half_t, cy - ny * half_t, z_bot))

            blade_left_top.append(v_tl)
            blade_right_top.append(v_tr)
            blade_left_bot.append(v_bl)
            blade_right_bot.append(v_br)

        for seg in range(N_seg):
            tl0 = blade_left_top[seg]
            tl1 = blade_left_top[seg + 1]
            tr0 = blade_right_top[seg]
            tr1 = blade_right_top[seg + 1]

            bl0 = blade_left_bot[seg]
            bl1 = blade_left_bot[seg + 1]
            br0 = blade_right_bot[seg]
            br1 = blade_right_bot[seg + 1]

            # Gill bottom face
            safe_add_face(bm, (bl0, br0, br1, bl1), gill_mat_idx)
            # Gill side faces
            safe_add_face(bm, (tl0, bl0, bl1, tl1), gill_mat_idx)
            safe_add_face(bm, (tr0, tr1, br1, br0), gill_mat_idx)

        # Gill end caps
        safe_add_face(
            bm,
            (
                blade_left_top[0],
                blade_left_bot[0],
                blade_right_bot[0],
                blade_right_top[0],
            ),
            gill_mat_idx,
        )
        safe_add_face(
            bm,
            (
                blade_left_top[-1],
                blade_right_top[-1],
                blade_right_bot[-1],
                blade_left_bot[-1],
            ),
            gill_mat_idx,
        )


def build_stem_stub(bm, gill_mat_idx):
    N_ring = 32
    N_h = 10
    r_bottom = 0.22
    r_top = 0.36
    z_bottom = 0.08
    z_top = 0.38

    ring_verts = []
    for ih in range(N_h):
        vh = ih / (N_h - 1)
        r_curr = r_bottom + (r_top - r_bottom) * (vh**1.5)
        z_curr = z_bottom + (z_top - z_bottom) * vh
        row = []
        for ir in range(N_ring):
            th = 2.0 * math.pi * ir / N_ring
            w_stem = 0.012 * math.sin(12 * th + 6 * vh)
            x = (r_curr + w_stem) * math.cos(th)
            y = (r_curr + w_stem) * math.sin(th)
            v = bm.verts.new((x, y, z_curr))
            row.append(v)
        ring_verts.append(row)

    for ih in range(N_h - 1):
        for ir in range(N_ring):
            ir_next = (ir + 1) % N_ring
            v0 = ring_verts[ih][ir]
            v1 = ring_verts[ih][ir_next]
            v2 = ring_verts[ih + 1][ir_next]
            v3 = ring_verts[ih + 1][ir]
            safe_add_face(bm, (v0, v1, v2, v3), gill_mat_idx)

    center_bot = bm.verts.new((0.0, 0.0, z_bottom))
    for ir in range(N_ring):
        ir_next = (ir + 1) % N_ring
        v0 = ring_verts[0][ir]
        v1 = ring_verts[0][ir_next]
        safe_add_face(bm, (v0, v1, center_bot), gill_mat_idx)


def create_mushroom_cap():
    clear_scene()

    mat_cap, mat_gills = create_materials()

    mesh = bpy.data.meshes.new("MushroomCapMesh")
    cap_obj = bpy.data.objects.new("MushroomCap", mesh)

    bpy.context.scene.collection.objects.link(cap_obj)
    bpy.context.view_layer.objects.active = cap_obj
    cap_obj.select_set(True)

    bm = bmesh.new()

    # Construct cap shell, gills, and stem socket
    build_cap(bm, cap_mat_idx=0, gill_mat_idx=1)
    build_gills(bm, gill_mat_idx=1)
    build_stem_stub(bm, gill_mat_idx=1)

    # Clean up coincident apex vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Assign Materials
    cap_obj.data.materials.append(mat_cap)
    cap_obj.data.materials.append(mat_gills)

    # Enable smooth shading across faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Slightly tilt cap to display both upper wavy dome and dark gill region from elevated view
    cap_obj.rotation_euler = (
        math.radians(22.0),
        math.radians(-14.0),
        math.radians(5.0),
    )


create_mushroom_cap()
