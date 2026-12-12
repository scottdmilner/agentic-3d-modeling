import bpy
import bmesh
import math
from mathutils import Vector

def build_comforter():
    # Clear existing scene objects completely
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # ---------------------------------------------------------
    # Material Setup
    # ---------------------------------------------------------
    def create_mat(name, color, roughness=0.65):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value = roughness
        return mat

    mat_peach = create_mat("PeachPink_Mat", (0.97, 0.68, 0.58, 1.0))
    mat_lavender = create_mat("Lavender_Mat", (0.76, 0.68, 0.84, 1.0))
    mat_cream = create_mat("Cream_Mat", (0.96, 0.95, 0.88, 1.0))
    mat_blue = create_mat("PaleBlue_Mat", (0.65, 0.82, 0.92, 1.0))
    mat_stitch = create_mat("Stitch_Mat", (0.92, 0.90, 0.85, 1.0), roughness=0.4)
    mat_dot = create_mat("PolkaDot_Mat", (0.98, 0.97, 0.92, 1.0), roughness=0.5)

    materials = [mat_peach, mat_lavender, mat_cream, mat_blue, mat_stitch, mat_dot]

    # ---------------------------------------------------------
    # Dimensions & Parametric Grid
    # ---------------------------------------------------------
    W = 1.8   # Overall Width (X axis)
    L = 2.2   # Overall Length (Y axis)
    Nx = 6    # Number of box columns
    Ny = 8    # Number of box rows
    Rx = 10   # Resolution per box in X
    Ry = 10   # Resolution per box in Y

    tot_x = Nx * Rx
    tot_y = Ny * Ry

    border_y_min = (L / 2.0) - 0.28  # Folded border region at top short end

    # Patchwork assignment map (bx, by) -> Material Index
    box_mats = {}
    for bx in range(Nx):
        for by in range(Ny):
            if by >= 6:
                box_mats[(bx, by)] = 1  # Folded Lavender border strip
            else:
                box_mats[(bx, by)] = 0  # Peach-Pink dominant background

    # Custom patchwork blocks
    cream_boxes = [(1, 1), (1, 2), (4, 3), (4, 4)]
    lavender_boxes = [(0, 3), (3, 1), (5, 4)]
    blue_boxes = [(2, 0), (0, 5), (3, 4), (4, 1)]

    for b in cream_boxes:
        box_mats[b] = 2
    for b in lavender_boxes:
        box_mats[b] = 1
    for b in blue_boxes:
        box_mats[b] = 3

    # Parametric height function for box-stitched quilt surface
    def get_quilt_point(x, y, is_top=True):
        u_global = max(0.0, min(1.0, (x + W/2.0) / W))
        v_global = max(0.0, min(1.0, (y + L/2.0) / L))

        fx = u_global * Nx
        fy = v_global * Ny

        bx = int(min(fx, Nx - 1))
        by = int(min(fy, Ny - 1))

        u_local = fx - bx
        v_local = fy - by

        # Pillow/puff curve per box segment
        puff = (math.sin(math.pi * u_local) * math.sin(math.pi * v_local)) ** 0.65

        # Seam groove indentation
        du = min(u_local, 1.0 - u_local)
        dv = min(v_local, 1.0 - v_local)
        d_edge = min(du, dv)

        seam_w = 0.12
        if d_edge < seam_w:
            t = d_edge / seam_w
            seam_factor = 3.0 * t * t - 2.0 * t * t * t
        else:
            seam_factor = 1.0

        # Tuft corner pinch at grid intersections
        d_corner = math.sqrt(du * du + dv * dv)
        pinch = 1.0 - math.exp(-d_corner * 16.0)

        # Macro drape & Billing wave
        macro = 0.012 * math.sin(math.pi * u_global) * math.cos(math.pi * v_global) \
              + 0.005 * math.sin(3.0 * math.pi * u_global + math.pi * v_global)

        # Subtle fabric micro wrinkles
        wrinkle = 0.002 * math.sin(24.0 * x + 18.0 * y) + 0.0012 * math.cos(38.0 * x - 28.0 * y)

        if is_top:
            h_box = 0.038 * puff * seam_factor * pinch
            base_z = 0.015
            if y >= border_y_min:
                lip_dist = y - border_y_min
                base_z += 0.005 * min(1.0, lip_dist / 0.04)
            z = base_z + h_box + macro + wrinkle
        else:
            h_box = 0.020 * puff * seam_factor * pinch
            base_z = -0.015
            z = base_z - h_box + macro + wrinkle

        return Vector((x, y, z))

    def get_surface_normal(x, y, is_top=True):
        eps = 0.002
        p0 = get_quilt_point(x, y, is_top)
        px = get_quilt_point(x + eps, y, is_top)
        py = get_quilt_point(x, y + eps, is_top)
        tx = px - p0
        ty = py - p0
        norm = tx.cross(ty)
        if norm.length > 0:
            norm.normalize()
        else:
            norm = Vector((0, 0, 1 if is_top else -1))
        return p0, norm

    # ---------------------------------------------------------
    # Build Mesh via BMesh
    # ---------------------------------------------------------
    bm = bmesh.new()

    top_verts = []
    bot_verts = []

    # Generate grid vertices
    for i in range(tot_x + 1):
        x = -W/2.0 + (i / tot_x) * W
        top_row = []
        bot_row = []
        for j in range(tot_y + 1):
            y = -L/2.0 + (j / tot_y) * L
            pt_top = get_quilt_point(x, y, is_top=True)
            pt_bot = get_quilt_point(x, y, is_top=False)

            v_top = bm.verts.new(pt_top)
            v_bot = bm.verts.new(pt_bot)

            top_row.append(v_top)
            bot_row.append(v_bot)
        top_verts.append(top_row)
        bot_verts.append(bot_row)

    bm.verts.ensure_lookup_table()

    # Construct quad faces for top and bottom skins
    for i in range(tot_x):
        bx = min(i // Rx, Nx - 1)
        for j in range(tot_y):
            by = min(j // Ry, Ny - 1)
            mat_idx = box_mats.get((bx, by), 0)

            v1 = top_verts[i][j]
            v2 = top_verts[i+1][j]
            v3 = top_verts[i+1][j+1]
            v4 = top_verts[i][j+1]

            f_top = bm.faces.new([v1, v2, v3, v4])
            f_top.material_index = mat_idx

            v1_b = bot_verts[i][j]
            v2_b = bot_verts[i+1][j]
            v3_b = bot_verts[i+1][j+1]
            v4_b = bot_verts[i][j+1]

            f_bot = bm.faces.new([v1_b, v4_b, v3_b, v2_b])
            f_bot.material_index = mat_idx

    # Perimeter edge walls (closed manifold volume)
    for i in range(tot_x):
        bx = min(i // Rx, Nx - 1)
        mat_idx = box_mats.get((bx, 0), 0)
        f = bm.faces.new([top_verts[i][0], top_verts[i+1][0], bot_verts[i+1][0], bot_verts[i][0]])
        f.material_index = mat_idx

    for i in range(tot_x):
        bx = min(i // Rx, Nx - 1)
        mat_idx = box_mats.get((bx, Ny-1), 1)
        f = bm.faces.new([top_verts[i+1][tot_y], top_verts[i][tot_y], bot_verts[i][tot_y], bot_verts[i+1][tot_y]])
        f.material_index = mat_idx

    for j in range(tot_y):
        by = min(j // Ry, Ny - 1)
        mat_idx = box_mats.get((0, by), 0)
        f = bm.faces.new([top_verts[0][j+1], top_verts[0][j], bot_verts[0][j], bot_verts[0][j+1]])
        f.material_index = mat_idx

    for j in range(tot_y):
        by = min(j // Ry, Ny - 1)
        mat_idx = box_mats.get((Nx-1, by), 0)
        f = bm.faces.new([top_verts[tot_x][j], top_verts[tot_x][j+1], bot_verts[tot_x][j+1], bot_verts[tot_x][j]])
        f.material_index = mat_idx

    # Folded border hem piping strip across short end
    piping_steps = 40
    for step in range(piping_steps):
        x0 = -W/2.0 + (step / piping_steps) * W
        x1 = -W/2.0 + ((step + 1) / piping_steps) * W
        p0, n0 = get_surface_normal((x0 + x1)/2.0, border_y_min, is_top=True)

        v_a = bm.verts.new(p0 + Vector((-0.005, -0.003, 0.003)))
        v_b = bm.verts.new(p0 + Vector(( 0.005, -0.003, 0.003)))
        v_c = bm.verts.new(p0 + Vector(( 0.005,  0.003, 0.003)))
        v_d = bm.verts.new(p0 + Vector((-0.005,  0.003, 0.003)))
        f_pipe = bm.faces.new([v_a, v_b, v_c, v_d])
        f_pipe.material_index = 1

    # Add 3D Geometric Polka Dots on designated patch boxes
    dot_boxes = blue_boxes + lavender_boxes
    for (bx, by) in dot_boxes:
        if by >= 6:
            continue
        x_start = -W/2.0 + bx * (W / Nx)
        y_start = -L/2.0 + by * (L / Ny)
        dx = (W / Nx)
        dy = (L / Ny)

        for du in [0.25, 0.5, 0.75]:
            for dv in [0.25, 0.5, 0.75]:
                x_dot = x_start + du * dx
                y_dot = y_start + dv * dy
                p_surf, norm = get_surface_normal(x_dot, y_dot, is_top=True)

                r_dot = 0.011
                h_dot = 0.0008

                if abs(norm.z) < 0.9:
                    tx = norm.cross(Vector((0, 0, 1))).normalized()
                else:
                    tx = norm.cross(Vector((1, 0, 0))).normalized()
                ty = norm.cross(tx).normalized()

                dot_v = []
                for rx in [-1.0, 0.0, 1.0]:
                    row = []
                    for ry in [-1.0, 0.0, 1.0]:
                        scale = 1.0
                        if abs(rx) > 0.5 and abs(ry) > 0.5:
                            scale = 0.707
                        px = rx * r_dot * scale
                        py = ry * r_dot * scale
                        v_pos = p_surf + norm * h_dot + tx * px + ty * py
                        row.append(bm.verts.new(v_pos))
                    dot_v.append(row)

                f1 = bm.faces.new([dot_v[0][0], dot_v[1][0], dot_v[1][1], dot_v[0][1]])
                f2 = bm.faces.new([dot_v[1][0], dot_v[2][0], dot_v[2][1], dot_v[1][1]])
                f3 = bm.faces.new([dot_v[0][1], dot_v[1][1], dot_v[1][2], dot_v[0][2]])
                f4 = bm.faces.new([dot_v[1][1], dot_v[2][1], dot_v[2][2], dot_v[1][2]])

                for f in [f1, f2, f3, f4]:
                    f.material_index = 5

    # Physical Box Stitches along grid seam lines
    # Y-oriented seams
    for k in range(1, Nx):
        x_seam = -W/2.0 + k * (W / Nx)
        y_steps = int((L - 0.08) / 0.016)
        for s_idx in range(y_steps):
            y_s = -L/2.0 + 0.04 + s_idx * 0.016
            p_s, n_s = get_surface_normal(x_seam, y_s, is_top=True)

            if abs(n_s.z) < 0.9:
                tx = n_s.cross(Vector((0, 0, 1))).normalized()
            else:
                tx = n_s.cross(Vector((1, 0, 0))).normalized()
            ty = n_s.cross(tx).normalized()

            sl, sw, sh = 0.007, 0.0016, 0.0008
            c0 = p_s + n_s * sh - ty * (sl/2.0) - tx * (sw/2.0)
            c1 = p_s + n_s * sh - ty * (sl/2.0) + tx * (sw/2.0)
            c2 = p_s + n_s * sh + ty * (sl/2.0) + tx * (sw/2.0)
            c3 = p_s + n_s * sh + ty * (sl/2.0) - tx * (sw/2.0)

            v0 = bm.verts.new(c0)
            v1 = bm.verts.new(c1)
            v2 = bm.verts.new(c2)
            v3 = bm.verts.new(c3)

            f_st = bm.faces.new([v0, v1, v2, v3])
            f_st.material_index = 4

    # X-oriented seams
    for m in range(1, Ny):
        y_seam = -L/2.0 + m * (L / Ny)
        x_steps = int((W - 0.08) / 0.016)
        for s_idx in range(x_steps):
            x_s = -W/2.0 + 0.04 + s_idx * 0.016
            p_s, n_s = get_surface_normal(x_s, y_seam, is_top=True)

            if abs(n_s.z) < 0.9:
                tx = n_s.cross(Vector((0, 0, 1))).normalized()
            else:
                tx = n_s.cross(Vector((1, 0, 0))).normalized()
            ty = n_s.cross(tx).normalized()

            sl, sw, sh = 0.007, 0.0016, 0.0008
            c0 = p_s + n_s * sh - tx * (sl/2.0) - ty * (sw/2.0)
            c1 = p_s + n_s * sh - tx * (sl/2.0) + ty * (sw/2.0)
            c2 = p_s + n_s * sh + tx * (sl/2.0) + ty * (sw/2.0)
            c3 = p_s + n_s * sh + tx * (sl/2.0) - ty * (sw/2.0)

            v0 = bm.verts.new(c0)
            v1 = bm.verts.new(c1)
            v2 = bm.verts.new(c2)
            v3 = bm.verts.new(c3)

            f_st = bm.faces.new([v0, v1, v2, v3])
            f_st.material_index = 4

    # Recalculate normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Convert to Blender Object
    mesh_data = bpy.data.meshes.new("ComforterMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    comforter_obj = bpy.data.objects.new("Comforter", mesh_data)
    bpy.context.collection.objects.link(comforter_obj)

    # Attach Materials
    for mat in materials:
        comforter_obj.data.materials.append(mat)

    # Set Smooth Shading
    for face in comforter_obj.data.polygons:
        face.use_smooth = True

    # Add Subdivision Surface Modifier for soft realistic bedding curves
    subsurf = comforter_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Select final object
    bpy.context.view_layer.objects.active = comforter_obj
    comforter_obj.select_set(True)

build_comforter()