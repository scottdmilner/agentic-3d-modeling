import bpy
import bmesh
import math

def create_comforter_model():
    # Clear existing scene objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    # Create procedural materials
    def make_mat(name, color_rgba, roughness=0.6):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color_rgba
            bsdf.inputs["Roughness"].default_value = roughness
        return mat

    mat_peach = make_mat("Mat_PeachPink", (0.95, 0.68, 0.62, 1.0))
    mat_lavender = make_mat("Mat_Lavender", (0.75, 0.68, 0.85, 1.0))
    mat_blue = make_mat("Mat_BlueDotted", (0.62, 0.75, 0.88, 1.0))
    mat_cream = make_mat("Mat_CreamSquare", (0.96, 0.92, 0.82, 1.0))
    mat_palepink = make_mat("Mat_PalePinkSolid", (0.96, 0.78, 0.80, 1.0))
    mat_dot = make_mat("Mat_Dot", (0.98, 0.95, 0.92, 1.0))
    mat_stitch = make_mat("Mat_Stitch", (0.92, 0.90, 0.85, 1.0))
    mat_piping = make_mat("Mat_Piping", (0.88, 0.58, 0.55, 1.0))

    materials = [mat_peach, mat_lavender, mat_blue, mat_cream, mat_palepink, mat_dot, mat_stitch, mat_piping]

    # Grid and Comforter Dimensions
    cols = 8
    rows = 10
    width = 1.6
    length = 2.0

    subdiv_x = 8
    subdiv_y = 8

    dx = width / cols
    dy = length / rows

    x_min = -width / 2.0
    y_min = -length / 2.0

    # Fold parameters along top short end
    y_fold_start = y_min + 7.8 * dy
    fold_R = 0.042

    # Patchwork layout matrix (8 cols x 10 rows)
    # 0: Peach-Pink (Dominant background)
    # 1: Lavender Polka-dot
    # 2: Blue Dotted block
    # 3: Cream square
    # 4: Pale Pink solid
    patch_map = [
        [0, 1, 0, 3, 0, 2, 0, 4],
        [2, 0, 4, 0, 1, 0, 3, 0],
        [0, 3, 0, 1, 0, 4, 0, 2],
        [1, 0, 2, 0, 3, 0, 1, 0],
        [0, 4, 0, 3, 0, 2, 0, 4],
        [3, 0, 1, 0, 4, 0, 3, 0],
        [0, 2, 0, 4, 0, 1, 0, 1],
        [4, 0, 3, 0, 2, 0, 4, 0],
        [0, 1, 0, 1, 0, 3, 0, 2], # Folded cuff region
        [2, 0, 4, 0, 3, 0, 1, 0], # Folded cuff region
    ]

    def get_surface_point(x_raw, y_raw):
        # Calculate cell indices
        cx = int(math.floor((x_raw - x_min) / dx))
        cy = int(math.floor((y_raw - y_min) / dy))
        cx = max(0, min(cols - 1, cx))
        cy = max(0, min(rows - 1, cy))

        u = (x_raw - (x_min + cx * dx)) / dx
        v = (y_raw - (y_min + cy * dy)) / dy
        u = max(0.0, min(1.0, u))
        v = max(0.0, min(1.0, v))

        # Puffed quilt cushion displacement
        puff = (math.sin(math.pi * u) * math.sin(math.pi * v)) ** 0.65
        z_puff = 0.036 * puff

        # Micro-wrinkles for realistic soft fabric drape
        w1 = 0.005 * math.sin(6.0 * x_raw + 3.0 * y_raw)
        w2 = 0.003 * math.cos(10.0 * x_raw - 5.0 * y_raw)
        z_puff += w1 + w2

        # Parametric 180-degree fold for the top cuff
        if y_raw > y_fold_start:
            s = y_raw - y_fold_start
            arc_len = math.pi * fold_R
            if s <= arc_len:
                theta = s / fold_R
                y_pos = y_fold_start + fold_R * math.sin(theta)
                z_pos = z_puff + fold_R * (1.0 - math.cos(theta))
            else:
                s_back = s - arc_len
                y_pos = y_fold_start - s_back * 0.95
                z_pos = z_puff + 2.0 * fold_R + 0.006 + 0.006 * math.sin(s_back * 12.0)
        else:
            y_pos = y_raw
            z_pos = z_puff

        return (x_raw, y_pos, z_pos), cx, cy

    # Create primary Comforter Mesh via BMesh
    bm = bmesh.new()

    tot_i = cols * subdiv_x + 1
    tot_j = rows * subdiv_y + 1

    vert_grid = []
    for j in range(tot_j):
        row_verts = []
        y_raw = y_min + (j / (tot_j - 1)) * length
        for i in range(tot_i):
            x_raw = x_min + (i / (tot_i - 1)) * width
            pos, cx, cy = get_surface_point(x_raw, y_raw)
            v = bm.verts.new(pos)
            row_verts.append((v, cx, cy))
        vert_grid.append(row_verts)

    bm.verts.ensure_lookup_table()

    # Build quilt grid faces and assign patchwork material slots
    for j in range(tot_j - 1):
        for i in range(tot_i - 1):
            v1, cx, cy = vert_grid[j][i]
            v2, _, _ = vert_grid[j][i + 1]
            v3, _, _ = vert_grid[j + 1][i + 1]
            v4, _, _ = vert_grid[j + 1][i]

            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = patch_map[cy][cx]

    # Add geometric 3D Polka Dots to Lavender and Blue patches
    dot_radius = 0.015
    dot_height = 0.0025
    dot_segments = 8

    for cy in range(rows):
        for cx in range(cols):
            ptype = patch_map[cy][cx]
            if ptype in (1, 2):  # Lavender or Blue patch
                if ptype == 1:
                    u_coords = [0.25, 0.5, 0.75]
                    v_coords = [0.25, 0.5, 0.75]
                else:
                    u_coords = [0.33, 0.67]
                    v_coords = [0.33, 0.67]

                for u_d in u_coords:
                    for v_d in v_coords:
                        x_d = x_min + (cx + u_d) * dx
                        y_d = y_min + (cy + v_d) * dy
                        (px, py, pz), _, _ = get_surface_point(x_d, y_d)

                        center_v = bm.verts.new((px, py, pz + dot_height))
                        ring_verts = []
                        for s in range(dot_segments):
                            angle = 2.0 * math.pi * s / dot_segments
                            rx = px + dot_radius * math.cos(angle)
                            ry = py + dot_radius * math.sin(angle)
                            ring_verts.append(bm.verts.new((rx, ry, pz + 0.0005)))

                        for s in range(dot_segments):
                            s_next = (s + 1) % dot_segments
                            f = bm.faces.new((center_v, ring_verts[s], ring_verts[s_next]))
                            f.material_index = 5  # Mat_Dot

    # Add geometric stitching ridges along quilt seams
    stitch_len = 0.012
    stitch_width = 0.0022
    stitch_gap = 0.022

    # Horizontal seam stitches
    for cy in range(1, rows):
        y_seam = y_min + cy * dy
        x_curr = x_min + 0.01
        while x_curr < x_min + width - 0.01:
            (px1, py1, pz1), _, _ = get_surface_point(x_curr, y_seam)
            (px2, py2, pz2), _, _ = get_surface_point(x_curr + stitch_len, y_seam)

            sv1 = bm.verts.new((px1, py1 - stitch_width, pz1 + 0.0012))
            sv2 = bm.verts.new((px2, py2 - stitch_width, pz2 + 0.0012))
            sv3 = bm.verts.new((px2, py2 + stitch_width, pz2 + 0.0012))
            sv4 = bm.verts.new((px1, py1 + stitch_width, pz1 + 0.0012))

            sf = bm.faces.new((sv1, sv2, sv3, sv4))
            sf.material_index = 6  # Mat_Stitch

            x_curr += stitch_len + stitch_gap

    # Vertical seam stitches
    for cx in range(1, cols):
        x_seam = x_min + cx * dx
        y_curr = y_min + 0.01
        while y_curr < y_min + length - 0.01:
            (px1, py1, pz1), _, _ = get_surface_point(x_seam, y_curr)
            (px2, py2, pz2), _, _ = get_surface_point(x_seam, y_curr + stitch_len)

            sv1 = bm.verts.new((px1 - stitch_width, py1, pz1 + 0.0012))
            sv2 = bm.verts.new((px1 + stitch_width, py1, pz1 + 0.0012))
            sv3 = bm.verts.new((px2 + stitch_width, py2, pz2 + 0.0012))
            sv4 = bm.verts.new((px2 - stitch_width, py2, pz2 + 0.0012))

            sf = bm.faces.new((sv1, sv2, sv3, sv4))
            sf.material_index = 6  # Mat_Stitch

            y_curr += stitch_len + stitch_gap

    # Finalize Mesh geometry
    mesh = bpy.data.meshes.new("ComforterMesh")
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Assign material slots
    for mat in materials:
        obj.data.materials.append(mat)

    # Add Modifiers for Realistic Volume and Smoothness
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.024
    solid_mod.offset = -1.0
    solid_mod.use_rim = True

    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2

    # Set object active & smooth shading
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    return obj

create_comforter_model()