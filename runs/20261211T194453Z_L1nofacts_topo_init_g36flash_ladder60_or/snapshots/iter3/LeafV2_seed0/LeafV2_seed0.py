import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials from the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def dist_to_segment_2d(px, py, ax, ay, bx, by):
    """Calculate 2D distance from point (px, py) to line segment (ax, ay)-(bx, by)."""
    abx = bx - ax
    aby = by - ay
    len_sq = abx * abx + aby * aby
    if len_sq < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / len_sq))
    proj_x = ax + t * abx
    proj_y = ay + t * aby
    return math.hypot(px - proj_x, py - proj_y)


# Geometric Parameters
L_blade = 3.5
L_petiole = 0.8
W_max = 0.88
N_teeth = 18

y_start_teeth = 0.12 * L_blade
y_end_teeth = 0.93 * L_blade

# Precompute secondary vein segments branching from midrib to tooth tips
veins = []
for i in range(N_teeth):
    y_peak = y_start_teeth + ((i + 0.78) / N_teeth) * (y_end_teeth - y_start_teeth)
    y_v_start = y_start_teeth + ((i + 0.12) / N_teeth) * (y_end_teeth - y_start_teeth)
    t_peak = y_peak / L_blade
    w_base_peak = W_max * math.sin(math.pow(t_peak, 0.68) * math.pi) * (1.08 - 0.25 * t_peak)
    x_peak = w_base_peak * 1.18
    veins.append(((0.0, y_v_start), (x_peak, y_peak)))
    veins.append(((0.0, y_v_start), (-x_peak, y_peak)))

# Build Y rings along length from petiole base to blade tip
y_rings = []

# Petiole rings
N_petiole_rings = 14
for i in range(N_petiole_rings):
    t = i / (N_petiole_rings - 1)
    y = -L_petiole + t * L_petiole
    y_rings.append({"y": y, "is_petiole": True})

# Blade rings
N_blade_rings = 90
for i in range(1, N_blade_rings + 1):
    t = i / N_blade_rings
    y = t * L_blade
    y_rings.append({"y": y, "is_petiole": False})

N_y = len(y_rings)

# Non-uniform column distribution across width (-1.0 to +1.0) with dense sampling near center
N_half = 14
N_x = 2 * N_half + 1  # 29 columns

u_coords = []
for k in range(N_x):
    s = (k - N_half) / float(N_half)  # -1.0 to +1.0
    u = math.copysign(math.pow(abs(s), 1.6), s)
    u_coords.append(u)

top_grid_coords = []
bot_grid_coords = []

for ring in y_rings:
    y = ring["y"]
    is_petiole = ring["is_petiole"]

    top_row = []
    bot_row = []

    if is_petiole:
        t_pet = (y + L_petiole) / L_petiole
        R_pet = 0.062 - 0.014 * t_pet
        z_long = -0.04 * math.pow(1.0 - t_pet, 2.0)

        for u in u_coords:
            x = u * R_pet
            angle = u * (math.pi * 0.52)
            z_top = z_long + R_pet * math.cos(angle) * 0.55 + 0.006
            z_bot = z_long - R_pet * math.cos(angle) * 0.95
            top_row.append((x, y, z_top))
            bot_row.append((x, y, z_bot))
    else:
        t_blade = min(1.0, max(0.0, y / L_blade))

        # Smooth overall blade width envelope
        W_base = W_max * math.sin(math.pow(t_blade, 0.68) * math.pi) * (1.08 - 0.25 * t_blade)
        W_base = max(0.005, W_base)

        # Tooth serration factor S(y)
        if y_start_teeth <= y <= y_end_teeth:
            p = ((y - y_start_teeth) / (y_end_teeth - y_start_teeth)) * N_teeth
            f = p - math.floor(p)
            if f < 0.78:
                tf = f / 0.78
                T_f = 0.82 + 0.38 * math.pow(tf, 1.1)
            else:
                tf = (f - 0.78) / 0.22
                T_f = 1.20 - 0.38 * math.pow(tf, 0.7)

            mask = math.pow(math.sin(math.pi * (y - y_start_teeth) / (y_end_teeth - y_start_teeth)), 0.4)
            S_y = 1.0 + (T_f - 1.0) * mask
        else:
            S_y = 1.0

        # Longitudinal blade arching curve
        z_long = 0.20 * math.sin(t_blade * math.pi) - 0.09 * math.pow(t_blade, 1.4)

        # Continuous midrib radius along blade
        R_mid = 0.052 * (1.0 - 0.82 * math.pow(t_blade, 0.75)) + 0.006

        for u in u_coords:
            # Margin blend factor: serrations affect ONLY outer blade edge (|u| > 0.6)
            if abs(u) <= 0.6:
                m_u = 0.0
            else:
                m_u = math.pow((abs(u) - 0.6) / 0.4, 1.5)

            W_eff = W_base * (1.0 + (S_y - 1.0) * m_u)
            x = u * W_eff

            # Transverse cupping (v-shaped lift away from center)
            z_cup = 0.12 * math.pow(abs(u), 1.3) * (1.0 - 0.3 * t_blade)

            # Blade thickness tapering out to edges
            thickness = 0.011 * (1.0 - 0.55 * abs(u)) + 0.003

            # Continuous Semi-Cylindrical Midrib Profile along central axis
            r_abs = abs(x)
            if r_abs < R_mid:
                arc = math.sqrt(1.0 - math.pow(r_abs / R_mid, 2.0))
                z_mid_top = 0.22 * R_mid * arc
                z_mid_bot = -1.15 * R_mid * arc
            else:
                z_mid_top = 0.0
                z_mid_bot = 0.0

            # Secondary vein elevation
            min_v_dist = 1e6
            if abs(x) > 0.02 and t_blade < 0.95:
                for (v0x, v0y), (v1x, v1y) in veins:
                    if (x >= 0 and v1x >= 0) or (x < 0 and v1x <= 0):
                        d = dist_to_segment_2d(x, y, v0x, v0y, v1x, v1y)
                        if d < min_v_dist:
                            min_v_dist = d

            vein_top = 0.0
            vein_bot = 0.0
            if min_v_dist < 0.035:
                vf = math.pow(1.0 - min_v_dist / 0.035, 2.0)
                vein_top = 0.005 * vf * (1.0 - 0.4 * abs(u))
                vein_bot = -0.009 * vf * (1.0 - 0.4 * abs(u))

            z_top = z_long + z_cup + 0.5 * thickness + z_mid_top + vein_top
            z_bot = z_long + z_cup - 0.5 * thickness + z_mid_bot + vein_bot

            top_row.append((x, y, z_top))
            bot_row.append((x, y, z_bot))

    top_grid_coords.append(top_row)
    bot_grid_coords.append(bot_row)

# Build BMesh
bm = bmesh.new()

top_grid_verts = []
bot_grid_verts = []

for j in range(N_y):
    top_v_row = []
    bot_v_row = []
    for k in range(N_x):
        vt = bm.verts.new(top_grid_coords[j][k])
        vb = bm.verts.new(bot_grid_coords[j][k])
        top_v_row.append(vt)
        bot_v_row.append(vb)
    top_grid_verts.append(top_v_row)
    bot_grid_verts.append(bot_v_row)

bm.verts.ensure_lookup_table()

# Create Top Surface Faces
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = top_grid_verts[j][k]
        v1 = top_grid_verts[j][k + 1]
        v2 = top_grid_verts[j + 1][k + 1]
        v3 = top_grid_verts[j + 1][k]
        bm.faces.new((v0, v1, v2, v3))

# Create Bottom Surface Faces (Reversed sequence for downward normals)
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = bot_grid_verts[j][k]
        v1 = bot_grid_verts[j + 1][k]
        v2 = bot_grid_verts[j + 1][k + 1]
        v3 = bot_grid_verts[j][k + 1]
        bm.faces.new((v0, v1, v2, v3))

# Create Side Rim Faces (Serrated margin side edge caps)
for j in range(N_y - 1):
    # Left margin (k = 0)
    v0 = top_grid_verts[j][0]
    v1 = top_grid_verts[j + 1][0]
    v2 = bot_grid_verts[j + 1][0]
    v3 = bot_grid_verts[j][0]
    bm.faces.new((v0, v1, v2, v3))

    # Right margin (k = N_x - 1)
    v0 = top_grid_verts[j][N_x - 1]
    v1 = bot_grid_verts[j][N_x - 1]
    v2 = bot_grid_verts[j + 1][N_x - 1]
    v3 = top_grid_verts[j + 1][N_x - 1]
    bm.faces.new((v0, v1, v2, v3))

# End caps (Petiole base cap j=0, Leaf tip cap j=N_y-1)
for k in range(N_x - 1):
    v0 = top_grid_verts[0][k]
    v1 = bot_grid_verts[0][k]
    v2 = bot_grid_verts[0][k + 1]
    v3 = top_grid_verts[0][k + 1]
    bm.faces.new((v0, v1, v2, v3))

for k in range(N_x - 1):
    v0 = top_grid_verts[N_y - 1][k]
    v1 = top_grid_verts[N_y - 1][k + 1]
    v2 = bot_grid_verts[N_y - 1][k + 1]
    v3 = bot_grid_verts[N_y - 1][k]
    bm.faces.new((v0, v1, v2, v3))

# Set smooth shading
for f in bm.faces:
    f.smooth = True

# Convert BMesh to Blender Object
mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Add Subdivision Surface Modifier
subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Position and orient leaf for three-quarter perspective display
leaf_obj.rotation_euler = (math.radians(22), math.radians(-14), math.radians(28))
leaf_obj.location = (0.0, -0.4, 0.0)

# Ensure leaf object is active and selected
bpy.ops.object.select_all(action="DESELECT")
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
