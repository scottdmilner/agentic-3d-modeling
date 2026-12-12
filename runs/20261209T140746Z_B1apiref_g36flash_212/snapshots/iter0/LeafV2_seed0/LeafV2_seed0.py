import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_serrated_leaf():
    clear_scene()

    # Core Dimensions & Leaf Profile Parameters
    L = 2.4  # Leaf blade length
    L_p = 0.5  # Petiole stem length
    W_max = 0.46  # Half-width maximum (blade width ~0.92)
    R_p = 0.035  # Petiole stem radius
    N_teeth = 14  # Number of serration teeth along each side

    Ny = 160  # Longitudinal grid resolution
    Nx = 25  # Transverse grid resolution (odd number for center vertex)
    half_nx = Nx // 2

    # Calculate secondary vein trajectories leading to tooth tips
    veins = []
    for k in range(N_teeth):
        t_tip = (k + 0.78) / N_teeth
        if 0.04 < t_tip < 0.96:
            y_tip = t_tip * L
            env = (
                W_max
                * 3.6
                * (t_tip**0.7)
                * ((1.0 - t_tip) ** 1.1)
                * math.sin(math.pi * t_tip) ** 0.3
            )
            w_tip = env * 1.12
            y_start = y_tip - 0.38 * env
            veins.append(
                {
                    "t_tip": t_tip,
                    "y_tip": y_tip,
                    "w_tip": w_tip,
                    "y_start": y_start,
                }
            )

    def clamp(val, minv, maxv):
        return max(minv, min(val, maxv))

    def get_tooth_width(y):
        if y < 0:
            # Petiole section width
            t_p = (y + L_p) / L_p
            return R_p * (1.0 + 0.25 * (1.0 - t_p))

        t = y / L
        if t <= 0.0 or t >= 1.0:
            return 0.001

        # Smooth ovate envelope
        env = (
            W_max
            * 3.6
            * (t**0.7)
            * ((1.0 - t) ** 1.1)
            * math.sin(math.pi * t) ** 0.3
        )

        # Sawtooth modulation pointing forward toward tip
        p = t * N_teeth
        u = p - math.floor(p)  # Phase within tooth cycle [0, 1)

        if u < 0.78:
            s_prof = (u / 0.78) ** 0.82
        else:
            s_prof = 1.0 - ((u - 0.78) / 0.22) ** 1.45

        # Serration depth modulation along blade
        depth = 0.25 * (math.sin(math.pi * t) ** 0.5)
        mod = (1.0 - depth) + depth * s_prof

        w_blade = env * mod

        # Blend transition near petiole junction (y = 0)
        if y < 0.15:
            factor = y / 0.15
            w_pet = R_p
            return (1.0 - factor) * w_pet + factor * w_blade
        return w_blade

    def get_height(x, y, w_y):
        s = x / w_y if w_y > 1e-5 else 0.0
        abs_s = abs(s)

        if y < 0:
            # Petiole cross section curve
            z_arch = -0.04 * (y / L_p)
            z_tube = R_p * math.cos(0.5 * math.pi * clamp(abs_s, 0, 1)) * 0.55
            return z_arch + z_tube

        t = y / L

        # 1. Longitudinal graceful arching
        z_arch = 0.17 * math.sin(math.pi * t) ** 0.85 - 0.06 * t

        # 2. Transverse boat/V-shape curvature across width
        z_trans = (0.11 * (abs_s**1.4) - 0.035 * (s**2)) * math.sin(
            math.pi * t
        ) ** 0.5

        # 3. Central midrib top ridge
        r_mid = 0.028 * (1.0 - 0.65 * t)
        z_mid = r_mid * math.exp(-((s / 0.14) ** 2))

        # 4. Secondary lateral veins branching outward to serration tips
        z_vein = 0.0
        if w_y > 0.02 and abs_s > 0.02:
            abs_x = abs(x)
            for v in veins:
                y_tip = v["y_tip"]
                w_tip = v["w_tip"]
                y_start = v["y_start"]

                if y_start <= y <= y_tip + 0.08:
                    x_norm = abs_x / w_tip if w_tip > 0 else 0
                    if 0 <= x_norm <= 1.05:
                        y_v = y_start + (y_tip - y_start) * (x_norm**0.85)
                        dy = y - y_v
                        wv = 0.028 * (1.0 - 0.45 * x_norm)
                        if abs(dy) < wv:
                            v_factor = math.cos(0.5 * math.pi * (dy / wv)) ** 2
                            z_vein += (
                                0.009
                                * (1.0 - 0.45 * x_norm)
                                * v_factor
                                * (abs_s**0.5)
                            )

        # 5. Organic puckering between veins
        z_pucker = 0.0035 * math.sin(N_teeth * 2 * math.pi * t) * (abs_s**0.75)

        return z_arch + z_trans + z_mid + z_vein + z_pucker

    # Create BMesh
    bm = bmesh.new()
    grid_verts = []
    total_len = L + L_p

    # Build primary blade surface grid
    for i in range(Ny + 1):
        frac = i / Ny
        y = -L_p + frac * total_len
        w_y = get_tooth_width(y)

        row = []
        for j in range(Nx):
            s = (j / (Nx - 1)) * 2.0 - 1.0
            x = s * w_y
            z = get_height(x, y, w_y)
            v = bm.verts.new((x, y, z))
            row.append(v)
        grid_verts.append(row)

    # Add quad faces to blade surface
    for i in range(Ny):
        for j in range(Nx - 1):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            bm.faces.new((v1, v2, v3, v4))

    # Construct underside semi-cylindrical midrib stem
    midrib_bots = []
    for i in range(Ny + 1):
        frac = i / Ny
        y = -L_p + frac * total_len
        t = max(0.0, y / L) if y >= 0 else 0.0

        r_stem = R_p * (1.0 - 0.62 * t) if y >= 0 else R_p
        top_v = grid_verts[i][half_nx]
        top_co = top_v.co

        bot_z = top_co.z - r_stem * 1.35
        v_bot = bm.verts.new((top_co.x, top_co.y, bot_z))
        midrib_bots.append(v_bot)

    # Connect midrib stem geometry underneath the spine
    for i in range(Ny):
        v_bot_curr = midrib_bots[i]
        v_bot_next = midrib_bots[i + 1]

        v_left_curr = grid_verts[i][half_nx - 1]
        v_left_next = grid_verts[i + 1][half_nx - 1]
        bm.faces.new((v_left_curr, v_left_next, v_bot_next, v_bot_curr))

        v_right_curr = grid_verts[i][half_nx + 1]
        v_right_next = grid_verts[i + 1][half_nx + 1]
        bm.faces.new((v_bot_curr, v_bot_next, v_right_next, v_right_curr))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Convert BMesh to Mesh Object
    mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
    bpy.context.collection.objects.link(leaf_obj)

    # Set Active Object
    bpy.context.view_layer.objects.active = leaf_obj
    leaf_obj.select_set(True)

    # Apply Solidify Modifier for natural blade thickness
    mod_sol = leaf_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_sol.thickness = 0.007
    mod_sol.offset = -1.0

    # Apply Subdivision Surface for high fidelity organic smoothness
    mod_sub = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Smooth Shading
    bpy.ops.object.shade_smooth()

    # Recenter origin to geometry bounds
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    leaf_obj.location = (0, 0, 0)

    # Pose leaf in a dynamic three-quarter perspective orientation
    leaf_obj.rotation_euler = (
        math.radians(22),
        math.radians(-16),
        math.radians(38),
    )

    return leaf_obj


create_serrated_leaf()
