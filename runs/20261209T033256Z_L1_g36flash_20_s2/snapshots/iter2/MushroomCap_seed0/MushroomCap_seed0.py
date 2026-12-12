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
    Nt_top = 45
    Nt_rim = 8
    Nt_under = 35
    Nt = Nt_top + Nt_rim + Nt_under
    Ntheta = 140

    grid_verts = []

    for i in range(Nt):
        row = []
        for j in range(Ntheta):
            theta = 2.0 * math.pi * j / Ntheta

            # Macro irregular shape deformation for organic perimeter and height
            d_macro = (
                0.06 * math.sin(3 * theta)
                + 0.04 * math.sin(5 * theta + 1.2)
                + 0.02 * math.cos(7 * theta - 0.5)
            )
            R_cap = 2.0 * (1.0 + d_macro)
            Z_rim = 0.35 + 0.05 * math.sin(3 * theta + 0.5) + 0.03 * math.cos(4 * theta)
            Z_apex = 1.30

            if i < Nt_top:
                # Convex upper dome surface (apex at center, sloping down to rim)
                s = i / (Nt_top - 1)
                r = s * R_cap
                u = s

                z_base = Z_rim + (Z_apex - Z_rim) * ((1.0 - u * u) ** 0.75)

                # Smooth organic wavy pattern using Cartesian coordinates to prevent apex pinch
                x = r * math.cos(theta)
                y = r * math.sin(theta)
                w_cart = 0.032 * math.sin(4.5 * x + 2.8 * y + 1.8 * math.cos(2.8 * x - 3.5 * y)) + 0.018 * math.cos(7.5 * x - 5.2 * y)
                w_rad = 0.022 * (u ** 1.5) * math.sin(16.0 * u + 3.5 * math.cos(4.0 * theta))
                wavy = (w_cart + w_rad) * (1.0 - 0.15 * u * u)

                z = z_base + wavy
                mat_id = cap_mat_idx

            elif i < Nt_top + Nt_rim:
                # Rounded rim edge rolling under
                s_rim = (i - Nt_top + 1) / Nt_rim
                r = R_cap - 0.08 * s_rim
                z = Z_rim - 0.08 * math.sin(s_rim * math.pi * 0.5)
                mat_id = cap_mat_idx if s_rim < 0.5 else gill_mat_idx

            else:
                # Underside ceiling curving upward into cap interior
                s_under = (i - Nt_top - Nt_rim + 1) / Nt_under
                R_stem = 0.35
                R_outer_under = R_cap - 0.08
                r = R_outer_under - (R_outer_under - R_stem) * s_under

                z_under_base = (Z_rim - 0.08) + 0.38 * (1.0 - ((1.0 - s_under) ** 0.7))
                z = z_under_base + 0.008 * math.sin(12.0 * theta) * s_under
                mat_id = gill_mat_idx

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
    N_gills = 180

    for i in range(N_gills):
        theta_base = 2.0 * math.pi * i / N_gills

        mod4 = i % 4
        if mod4 == 0:
            r_start = 0.38
            h_max = 0.24
        elif mod4 == 2:
            r_start = 0.85
            h_max = 0.18
        else:
            r_start = 1.35
            h_max = 0.12

        d_macro = (
            0.06 * math.sin(3 * theta_base)
            + 0.04 * math.sin(5 * theta_base + 1.2)
            + 0.02 * math.cos(7 * theta_base - 0.5)
        )
        R_cap = 2.0 * (1.0 + d_macro)
        Z_rim = 0.35 + 0.05 * math.sin(3 * theta_base + 0.5) + 0.03 * math.cos(4 * theta_base)

        r_end = R_cap - 0.12
        if r_end <= r_start:
            continue

        theta_offset = 0.015 * math.sin(5.0 * theta_base)
        theta_gill = theta_base + theta_offset

        N_seg = 10
        thickness = 0.008

        blade_left_top = []
        blade_right_top = []
        blade_left_bot = []
        blade_right_bot = []

        R_stem = 0.35
        R_outer_under = R_cap - 0.08

        for seg in range(N_seg + 1):
            s = seg / N_seg
            r = r_start + (r_end - r_start) * s

            s_under = max(0.0, min(1.0, (R_outer_under - r) / (R_outer_under - R_stem)))
            z_ceil = (Z_rim - 0.08) + 0.38 * (1.0 - ((1.0 - s_under) ** 0.7)) + 0.008 * math.sin(12.0 * theta_gill) * s_under

            h = h_max * (math.sin(s * math.pi) ** 0.7)
            z_bot = z_ceil - h

            w_lat = 0.008 * math.sin(16.0 * s + 4.0 * theta_gill)
            th_curr = theta_gill + w_lat / r

            cos_t = math.cos(th_curr)
            sin_t = math.sin(th_curr)
            nx = -sin_t
            ny = cos_t

            cx = r * cos_t
            cy = r * sin_t
            half_t = thickness * 0.5

            v_tl = bm.verts.new((cx + nx * half_t, cy + ny * half_t, z_ceil - 0.005))
            v_tr = bm.verts.new((cx - nx * half_t, cy - ny * half_t, z_ceil - 0.005))
            v_bl = bm.verts.new((cx + nx * half_t, cy + ny * half_t, z_bot))
            v_br = bm.verts.new((cx - nx * half_t, cy - ny * half_t, z_bot))

            blade_left_top.append(v_tl)
            blade_right_top.append(v_tr)
            blade_left_bot.append(v_bl)
            blade_right_bot.append(v_br)

        for seg in range(N_seg):
            tl0, tl1 = blade_left_top[seg], blade_left_top[seg + 1]
            tr0, tr1 = blade_right_top[seg], blade_right_top[seg + 1]
            bl0, bl1 = blade_left_bot[seg], blade_left_bot[seg + 1]
            br0, br1 = blade_right_bot[seg], blade_right_bot[seg + 1]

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
    r_top = 0.35
    z_bottom = 0.15
    z_top = 0.65

    ring_verts = []
    for ih in range(N_h):
        vh = ih / (N_h - 1)
        r_curr = r_bottom + (r_top - r_bottom) * (vh**1.2)
        z_curr = z_bottom + (z_top - z_bottom) * vh
        row = []
        for ir in range(N_ring):
            th = 2.0 * math.pi * ir / N_ring
            w_stem = 0.01 * math.sin(10 * th + 4 * vh)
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

    # Tilt cap slightly to display upper wavy dome and dark gill region from an elevated perspective
    cap_obj.rotation_euler = (
        math.radians(25.0),
        math.radians(-15.0),
        math.radians(10.0),
    )


create_mushroom_cap()
