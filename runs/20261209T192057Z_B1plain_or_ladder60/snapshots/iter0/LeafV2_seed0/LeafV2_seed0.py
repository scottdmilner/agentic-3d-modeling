import math
import bmesh
import bpy


def create_serrated_leaf():
    # Clear existing scene objects and meshes
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

    # Grid parameters
    Ny = 140  # Resolution along length
    Nx = 21  # Resolution across width (odd for symmetry)

    L = 2.5  # Total leaf length
    y_offset = -0.4  # Offset along Y axis
    N_teeth = 18  # Number of serrations

    def clamp(val, min_val, max_val):
        return max(min_val, min(max_val, val))

    def get_leaf_geometry(iy, ix):
        v = iy / (Ny - 1)
        y = y_offset + v * L
        u = -1.0 + 2.0 * ix / (Nx - 1)

        v_blade_start = 0.14

        if v < v_blade_start:
            # Petiole / Stem segment
            s = v / v_blade_start
            w = 0.022 + 0.012 * (1.0 - s)
            thick = 0.025 * (1.0 - 0.2 * s)

            x = u * w
            z_arch = -0.04 * ((1.0 - s) ** 2)

            # U-shape profile for stem cross-section
            r_factor = math.sqrt(max(0.0, 1.0 - u * u))
            z_top = z_arch + thick * 0.3 - 0.005 * (1.0 - u * u)
            z_bot = z_arch - thick * 0.7 * r_factor
        else:
            # Leaf Blade segment
            t = (v - v_blade_start) / (1.0 - v_blade_start)
            t = clamp(t, 0.0, 1.0)

            # Blade width envelope (elongated ovate curve)
            env = (
                0.48
                * math.sin(math.pi * (t**0.65))
                * (max(0.0, 1.0 - t) ** 0.38)
            )

            # Sawtooth serration pattern along edges
            p_raw = t * N_teeth
            phi = p_raw - math.floor(p_raw)

            if phi <= 0.72:
                s_tooth = (phi / 0.72) ** 0.8
            else:
                s_tooth = 1.0 - ((phi - 0.72) / 0.28) ** 1.25

            tooth_amp = env * 0.16 * math.sin(math.pi * t)
            w = env + tooth_amp * (s_tooth - 0.4)
            w = max(0.001, w)

            x = u * w

            # Longitudinal curvature / arching
            z_arch = 0.15 * math.sin(math.pi * t) - 0.06 * (t**2)

            # Transverse curvature (blade cupping)
            z_cup = 0.12 * (abs(u) ** 1.4) * math.sin(math.pi * t)

            # Central midrib ridge
            w_mid = 0.03 * (1.0 - 0.5 * t)
            midrib_f = math.exp(-((x / w_mid) ** 2))
            z_mid_top = 0.012 * midrib_f
            z_mid_bot = -0.022 * midrib_f

            # Secondary veins angling outward toward serration tips
            v_vein = t * N_teeth - abs(u) * 0.65
            phi_vein = v_vein - math.floor(v_vein)
            vein_dist = abs(phi_vein - 0.72)
            vein_f = (
                math.exp(-((vein_dist / 0.12) ** 2))
                * (1.0 - 0.3 * abs(u))
                * math.sin(math.pi * t)
            )

            z_vein_top = 0.005 * vein_f
            z_vein_bot = -0.006 * vein_f

            # Blade thickness tapering toward margins
            thick = 0.007 * (1.0 - 0.5 * abs(u))

            z_top = z_arch + z_cup + 0.5 * thick + z_mid_top + z_vein_top
            z_bot = z_arch + z_cup - 0.5 * thick + z_mid_bot + z_vein_bot

        return x, y, z_top, z_bot

    # Build BMesh grid
    bm = bmesh.new()

    top_verts = []
    bot_verts = []

    for iy in range(Ny):
        row_top = []
        row_bot = []
        for ix in range(Nx):
            x, y, z_top, z_bot = get_leaf_geometry(iy, ix)
            v_t = bm.verts.new((x, y, z_top))
            v_b = bm.verts.new((x, y, z_bot))
            row_top.append(v_t)
            row_bot.append(v_b)
        top_verts.append(row_top)
        bot_verts.append(row_bot)

    bm.verts.ensure_lookup_table()

    # Create top and bottom surface quad faces
    for iy in range(Ny - 1):
        for ix in range(Nx - 1):
            # Top surface
            bm.faces.new(
                (
                    top_verts[iy][ix],
                    top_verts[iy][ix + 1],
                    top_verts[iy + 1][ix + 1],
                    top_verts[iy + 1][ix],
                )
            )
            # Bottom surface
            bm.faces.new(
                (
                    bot_verts[iy][ix],
                    bot_verts[iy + 1][ix],
                    bot_verts[iy + 1][ix + 1],
                    bot_verts[iy][ix + 1],
                )
            )

    # Edge margin faces (left and right sides)
    for iy in range(Ny - 1):
        # Left margin (ix = 0)
        bm.faces.new(
            (
                top_verts[iy][0],
                top_verts[iy + 1][0],
                bot_verts[iy + 1][0],
                bot_verts[iy][0],
            )
        )
        # Right margin (ix = Nx - 1)
        bm.faces.new(
            (
                top_verts[iy][Nx - 1],
                bot_verts[iy][Nx - 1],
                bot_verts[iy + 1][Nx - 1],
                top_verts[iy + 1][Nx - 1],
            )
        )

    # Stem base cap (iy = 0)
    for ix in range(Nx - 1):
        bm.faces.new(
            (
                top_verts[0][ix],
                bot_verts[0][ix],
                bot_verts[0][ix + 1],
                top_verts[0][ix + 1],
            )
        )

    # Leaf tip cap (iy = Ny - 1)
    for ix in range(Nx - 1):
        bm.faces.new(
            (
                top_verts[Ny - 1][ix],
                top_verts[Ny - 1][ix + 1],
                bot_verts[Ny - 1][ix + 1],
                bot_verts[Ny - 1][ix],
            )
        )

    # Weld apex and close tiny gaps at tip
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)

    # Reorient face normals cleanly
    bm.faces.ensure_lookup_table()
    bmesh.ops.normals_make_consistent(bm, faces=bm.faces)

    # Set smooth shading flag on BMesh faces
    for face in bm.faces:
        face.smooth = True

    # Create mesh & object
    mesh = bpy.data.meshes.new("SerratedLeafMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SerratedLeaf", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Subdivision surface modifier for smooth realistic contours
    subsurf = obj.modifiers.new(name="Subsurface", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Set object active and selected
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


create_serrated_leaf()