import math
import bmesh
import bpy


def create_serrated_leaf():
    # Clear existing scene objects
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Grid parameters
    Ny = 160
    Nx = 31  # Odd integer for symmetric central column (u = 0)
    L = 2.8  # Leaf total length
    y_offset = -1.3  # Center leaf around origin
    N_teeth = 22  # Number of serrations along each side

    def smoothstep(e0, e1, x):
        t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    def get_blade_width_at(t):
        # t in [0, 1] along the blade
        env = 0.58 * math.sin(math.pi * (t**0.6)) * ((1.0 - t) ** 0.5) * 1.32

        # Serration tooth profile
        p_raw = t * N_teeth
        phi = p_raw - math.floor(p_raw)

        # Forward sawtooth profile pointing toward the tip
        if phi <= 0.76:
            s = (phi / 0.76) ** 0.75
        else:
            s = 1.0 - ((phi - 0.76) / 0.24) ** 1.15

        amp = env * 0.18 * (math.sin(math.pi * t) ** 0.35)
        w = env + amp * (s - 0.45)
        return max(0.002, w)

    def get_leaf_width(v):
        if v < 0.12:
            sv = v / 0.12
            return 0.038 * (1.2 - 0.2 * sv)
        elif v < 0.18:
            f = smoothstep(0.12, 0.18, v)
            w_pet = 0.038
            w_bld = get_blade_width_at(0.0)
            return (1.0 - f) * w_pet + f * w_bld
        else:
            t = (v - 0.18) / 0.82
            return get_blade_width_at(t)

    def compute_vein_bump(x, y_loc):
        # Calculate secondary vein ridge height leading to tooth tips
        max_bump = 0.0
        abs_x = abs(x)

        for k in range(N_teeth):
            t_apex = (k + 0.76) / N_teeth
            v_apex = 0.18 + 0.82 * t_apex
            y_apex = v_apex * L + y_offset
            w_apex = get_blade_width_at(t_apex)

            t_start = max(0.0, t_apex - 0.85 / N_teeth)
            v_start = 0.18 + 0.82 * t_start
            y_start = v_start * L + y_offset

            x_start = 0.0
            x_apex = w_apex

            dx = x_apex - x_start
            dy = y_apex - y_start
            len_sq = dx * dx + dy * dy
            if len_sq < 1e-8:
                continue

            t_p = ((abs_x - x_start) * dx + (y_loc - y_start) * dy) / len_sq
            t_p = max(0.0, min(1.0, t_p))

            px = x_start + t_p * dx
            py = y_start + t_p * dy

            dist = math.hypot(abs_x - px, y_loc - py)
            w_vein = 0.024
            if dist < w_vein:
                factor = ((1.0 - dist / w_vein) ** 2) * (0.2 + 0.8 * t_p)
                if factor > max_bump:
                    max_bump = factor

        return max_bump

    # Create mesh & object
    mesh = bpy.data.meshes.new("SerratedLeafMesh")
    obj = bpy.data.objects.new("SerratedLeaf", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    top_verts = []
    bot_verts = []

    for iy in range(Ny):
        v = iy / (Ny - 1)
        y_loc = v * L + y_offset
        w = get_leaf_width(v)

        row_top = []
        row_bot = []

        blend = smoothstep(0.12, 0.20, v)

        # Petiole parameters
        sv = min(1.0, v / 0.18)
        z_arch_pet = -0.04 * ((1.0 - sv) ** 2)
        t_stem = 0.055 * (1.0 - 0.3 * sv)

        # Blade parameters
        t_blade = max(0.0, (v - 0.18) / 0.82)
        z_arch_bld = 0.22 * math.sin(math.pi * t_blade) - 0.08 * (t_blade**2)

        for ix in range(Nx):
            u = -1.0 + 2.0 * ix / (Nx - 1)
            x_loc = u * w

            # Petiole cross-section Z
            z_groove_pet = -0.018 * (1.0 - u**2)
            z_round_pet = -t_stem * math.sqrt(max(0.0, 1.0 - u**2))
            z_top_pet = z_arch_pet + 0.3 * t_stem + z_groove_pet
            z_bot_pet = z_arch_pet - 0.7 * t_stem + z_round_pet

            # Blade cross-section Z
            z_cup = 0.13 * (abs(u) ** 1.35) * (math.sin(math.pi * t_blade) ** 0.4)
            z_wave = (
                0.018
                * math.sin(2 * math.pi * N_teeth * t_blade + 0.4)
                * (u**2)
                * math.sin(math.pi * t_blade)
            )

            w_mid = 0.038 * (1.0 - 0.6 * t_blade)
            dx_mid = abs(x_loc)
            f_mid = math.exp(-((dx_mid / w_mid) ** 2))
            z_groove_bld = -0.012 * f_mid
            z_bulge_bld = -0.052 * f_mid * (1.0 - 0.5 * t_blade)

            vein_bump = (
                compute_vein_bump(x_loc, y_loc) if v >= 0.18 else 0.0
            )
            z_vein_top = 0.007 * vein_bump
            z_vein_bot = -0.012 * vein_bump

            thick_bld = 0.009 * (1.0 - 0.45 * abs(u))
            z_center_bld = z_arch_bld + z_cup + z_wave

            z_top_bld = (
                z_center_bld + 0.5 * thick_bld + z_groove_bld + z_vein_top
            )
            z_bot_bld = (
                z_center_bld - 0.5 * thick_bld + z_bulge_bld + z_vein_bot
            )

            # Smoothly blended Z
            z_top = (1.0 - blend) * z_top_pet + blend * z_top_bld
            z_bot = (1.0 - blend) * z_bot_pet + blend * z_bot_bld

            v_t = bm.verts.new((x_loc, y_loc, z_top))
            v_b = bm.verts.new((x_loc, y_loc, z_bot))

            row_top.append(v_t)
            row_bot.append(v_b)

        top_verts.append(row_top)
        bot_verts.append(row_bot)

    bm.verts.ensure_lookup_table()

    # Construct top & bottom quad faces
    for iy in range(Ny - 1):
        for ix in range(Nx - 1):
            # Top surface (+Z normal)
            bm.faces.new(
                (
                    top_verts[iy][ix],
                    top_verts[iy][ix + 1],
                    top_verts[iy + 1][ix + 1],
                    top_verts[iy + 1][ix],
                )
            )
            # Bottom surface (-Z normal)
            bm.faces.new(
                (
                    bot_verts[iy][ix],
                    bot_verts[iy + 1][ix],
                    bot_verts[iy + 1][ix + 1],
                    bot_verts[iy][ix + 1],
                )
            )

    # Side boundaries (closing the blade margin)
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

    # Caps (stem base and tip)
    for ix in range(Nx - 1):
        # Base cap (iy = 0)
        bm.faces.new(
            (
                top_verts[0][ix],
                bot_verts[0][ix],
                bot_verts[0][ix + 1],
                top_verts[0][ix + 1],
            )
        )
        # Tip cap (iy = Ny - 1)
        bm.faces.new(
            (
                top_verts[Ny - 1][ix],
                top_verts[Ny - 1][ix + 1],
                bot_verts[Ny - 1][ix + 1],
                bot_verts[Ny - 1][ix],
            )
        )

    # Weld collapsed apex vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface modifier
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set object active & selected
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


create_serrated_leaf()