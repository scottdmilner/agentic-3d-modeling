import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def generate_pillow():
    clear_scene()

    # Cushion dimensions (meters)
    width = 0.65   # X axis
    length = 0.48  # Y axis
    height = 0.19  # Total thickness

    half_w = width / 2.0
    half_l = length / 2.0
    half_h = height / 2.0

    # Grid resolution for high-detail cloth base
    nx, ny = 95, 75

    bm = bmesh.new()

    # Generate top and bottom grid vertices
    top_grid = []
    bot_grid = []

    seam_h = 0.003

    for i in range(nx):
        u = (i / (nx - 1)) * 2.0 - 1.0
        row_t = []
        row_b = []
        for j in range(ny):
            v = (j / (ny - 1)) * 2.0 - 1.0

            x = u * half_w
            y = v * half_l

            vt = bm.verts.new((x, y, seam_h))
            vb = bm.verts.new((x, y, -seam_h))

            row_t.append(vt)
            row_b.append(vb)

        top_grid.append(row_t)
        bot_grid.append(row_b)

    # Construct top grid faces
    for i in range(nx - 1):
        for j in range(ny - 1):
            bm.faces.new((
                top_grid[i][j],
                top_grid[i + 1][j],
                top_grid[i + 1][j + 1],
                top_grid[i][j + 1]
            ))

    # Construct bottom grid faces
    for i in range(nx - 1):
        for j in range(ny - 1):
            bm.faces.new((
                bot_grid[i][j],
                bot_grid[i][j + 1],
                bot_grid[i + 1][j + 1],
                bot_grid[i + 1][j]
            ))

    # Connect perimeter with quad ribbon to form realistic stitched seam line
    perimeter_pairs = []
    for i in range(nx - 1):
        perimeter_pairs.append(((i, 0), (i + 1, 0)))
    for j in range(ny - 1):
        perimeter_pairs.append(((nx - 1, j), (nx - 1, j + 1)))
    for i in range(nx - 1, 0, -1):
        perimeter_pairs.append(((i, ny - 1), (i - 1, ny - 1)))
    for j in range(ny - 1, 0, -1):
        perimeter_pairs.append(((0, j), (0, j - 1)))

    for (i1, j1), (i2, j2) in perimeter_pairs:
        v_t1 = top_grid[i1][j1]
        v_t2 = top_grid[i2][j2]
        v_b1 = bot_grid[i1][j1]
        v_b2 = bot_grid[i2][j2]
        bm.faces.new((v_t1, v_t2, v_b2, v_b1))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    def cloth_noise(px, py, pz):
        n1 = math.sin(px * 11.5 + py * 14.2) * math.cos(py * 13.8 - px * 9.5)
        n2 = math.sin(px * 23.0 - py * 18.5 + pz * 12.0) * 0.5
        n3 = math.cos(px * 39.0 + py * 34.0) * 0.25
        return (n1 + n2 + n3) / 1.75

    # Apply procedural cloth deformation
    for v in bm.verts:
        x, y, z_orig = v.co.x, v.co.y, v.co.z
        is_top = z_orig > 0

        u = x / half_w
        v_norm = y / half_l

        u_c = max(-1.0, min(1.0, u))
        v_c = max(-1.0, min(1.0, v_norm))

        dist_u = 1.0 - u_c**2
        dist_v = 1.0 - v_c**2

        # Plump dome profile
        dome = (dist_u**0.36) * (dist_v**0.36)

        # Central soft depression (resting indentation)
        r_sq = u_c**2 + v_c**2
        indentation = 1.0 - 0.14 * math.exp(-r_sq * 2.2)

        base_z = half_h * dome * indentation

        edge_factor = max(abs(u_c), abs(v_c))

        # Corner tension wrinkles radiating diagonally
        corner_folds = 0.0
        corners = [(-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0)]
        for cx, cy in corners:
            du = u_c - cx
            dv = v_norm - cy
            dist_c = math.sqrt(du * du + dv * dv)
            angle_c = math.atan2(dv, du)

            target_angle = math.atan2(-cy, -cx)
            ang_diff = (angle_c - target_angle + math.pi) % (2.0 * math.pi) - math.pi

            fold = (
                math.cos(ang_diff * 3.0)
                * math.exp(-dist_c * 2.2)
                * math.sin(dist_c * 30.0)
                * 0.0075
            )
            corner_folds += fold

        # Organic diagonal surface creases across main cushion body
        broad_creases = (
            math.sin(u_c * 5.0 + v_norm * 4.0) * 0.0065
            + math.cos(u_c * 6.0 - v_norm * 4.8) * 0.0055
        )

        # Shirring / seam gathering folds near edge
        edge_shirring = (
            math.sin(u_c * 38.0 + v_norm * 32.0)
            * (edge_factor**3.5)
            * 0.0035
        )

        # Fine micro cloth surface noise
        fine_wrinkles = (
            cloth_noise(u_c, v_norm, z_orig)
            * 0.004
            * (1.0 - edge_factor * 0.25)
        )

        total_z = base_z + corner_folds + broad_creases + edge_shirring + fine_wrinkles

        # Edge piping flange expansion
        if edge_factor > 0.90:
            piping_pop = ((edge_factor - 0.90) / 0.10) ** 1.5 * 0.009
            v.co.x += math.copysign(piping_pop, u)
            v.co.y += math.copysign(piping_pop, v_norm)

        # Asymmetrical resting compression (bottom slightly flatter under weight)
        if is_top:
            v.co.z = max(seam_h, total_z)
        else:
            flat_factor = 0.78
            v.co.z = min(-seam_h, -total_z * flat_factor)

        # Subtle organic resting warp/tilt
        v.co.z += math.sin(x * 3.2 + y * 2.1) * 0.0045

    mesh = bpy.data.meshes.new("PillowMesh")
    bm.to_mesh(mesh)
    bm.free()

    pillow_obj = bpy.data.objects.new("Pillow", mesh)
    bpy.context.collection.objects.link(pillow_obj)
    bpy.context.view_layer.objects.active = pillow_obj
    pillow_obj.select_set(True)

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Subdivision surface modifier for smooth realistic cloth curves
    subsurf = pillow_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 3

    # Light lavender material
    mat = bpy.data.materials.new(name="LightLavenderFabric")
    if mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            # Soft light lavender color
            bsdf.inputs["Base Color"].default_value = (0.76, 0.71, 0.87, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.85
    pillow_obj.data.materials.append(mat)


generate_pillow()
