import bpy
import bmesh
import math

# Clear existing objects and meshes from the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def dist_to_segment_2d(px, py, ax, ay, bx, by):
    """Calculate 2D distance from point (px, py) to segment (ax, ay)-(bx, by)."""
    abx = bx - ax
    aby = by - ay
    len_sq = abx * abx + aby * aby
    if len_sq < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / len_sq))
    proj_x = ax + t * abx
    proj_y = ay + t * aby
    return math.hypot(px - proj_x, py - proj_y)


# --- Leaf Geometric Parameters ---
L_blade = 3.2
L_petiole = 0.85
W_max = 0.62
N_teeth = 18

# Build longitudinal (Y) ring structure
y_rings = []
veins = []  # Secondary vein segments ((x0, y0), (x1, y1))

# 1. Petiole Rings
N_petiole = 12
for i in range(N_petiole):
    t = i / (N_petiole - 1)
    y = -L_petiole + t * L_petiole
    y_rings.append({"y": y, "is_blade": False, "m_width": 0.0})

# 2. Blade Serrated Rings
y_start_blade = 0.10
y_end_blade = 2.92
dy_tooth = (y_end_blade - y_start_blade) / N_teeth

y_rings.append({"y": 0.0, "is_blade": True, "m_width": 0.5})

for i in range(N_teeth):
    y_base = y_start_blade + i * dy_tooth
    y_mid = y_base + dy_tooth * 0.35
    y_tip = y_base + dy_tooth * 0.78
    y_notch = y_base + dy_tooth * 0.95

    # Compute tip envelope to position secondary vein endpoints
    t_tip = min(1.0, max(0.0, y_tip / L_blade))
    w_env_tip = (
        W_max * math.sin(math.pow(t_tip, 0.72) * math.pi) * (1.06 - 0.22 * t_tip)
    )
    x_tip = w_env_tip * 1.18
    y_vein_start = y_base + dy_tooth * 0.08

    # Store vein segments for left and right sides
    veins.append(((0.0, y_vein_start), (x_tip, y_tip)))
    veins.append(((0.0, y_vein_start), (-x_tip, y_tip)))

    if i == 0:
        y_rings.append({"y": y_base, "is_blade": True, "m_width": 0.84})

    y_rings.append({"y": y_mid, "is_blade": True, "m_width": 1.00})
    y_rings.append({"y": y_tip, "is_blade": True, "m_width": 1.18})
    y_rings.append({"y": y_notch, "is_blade": True, "m_width": 0.86})

# 3. Leaf Tip Transition Rings
y_tip_start = y_end_blade
N_tip_rings = 7
for i in range(N_tip_rings):
    t = (i + 1) / N_tip_rings
    y = y_tip_start + t * (L_blade - y_tip_start)
    m_w = math.pow(1.0 - t, 0.85) * 0.85
    y_rings.append({"y": y, "is_blade": True, "m_width": m_w})

# Transverse Grid Columns
N_x = 17  # 8 quads left, 8 quads right of midrib
N_y = len(y_rings)


def get_W_env(y):
    """Outer blade envelope width."""
    if y <= 0.0 or y >= L_blade:
        return 0.0
    t = y / L_blade
    return W_max * math.sin(math.pow(t, 0.72) * math.pi) * (1.06 - 0.22 * t)


def get_vein_elevation(x, y):
    """Calculate 3D secondary vein elevation."""
    if y <= 0.0:
        return 0.0
    min_dist = 1e6
    for (v0x, v0y), (v1x, v1y) in veins:
        if (x >= 0 and v1x >= 0) or (x < 0 and v1x <= 0):
            d = dist_to_segment_2d(x, y, v0x, v0y, v1x, v1y)
            if d < min_dist:
                min_dist = d

    vein_width = 0.042
    if min_dist < vein_width:
        factor = math.pow(1.0 - min_dist / vein_width, 2.0)
        edge_taper = 1.0 - 0.45 * (abs(x) / (W_max + 1e-4))
        return 0.015 * factor * max(0.1, edge_taper)
    return 0.0


# Generate 3D grid vertices (Top and Bottom surfaces)
top_grid = []
bot_grid = []

for j, ring in enumerate(y_rings):
    y = ring["y"]
    is_blade = ring["is_blade"]
    m_w = ring["m_width"]

    top_row = []
    bot_row = []

    for k in range(N_x):
        u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)  # -1.0 to +1.0

        if not is_blade:
            # Petiole region
            t_pet = (y + L_petiole) / L_petiole
            R_pet = 0.062 - 0.018 * t_pet
            angle = u * (math.pi * 0.5)

            x = R_pet * math.sin(angle)
            z_mid = -0.10 * math.pow(1.0 - t_pet, 2.0) + 0.03 * t_pet

            # Top channel groove on petiole
            z_top = (
                z_mid
                + R_pet * math.cos(angle)
                - 0.007 * (math.cos(u * math.pi) + 1.0) * 0.5
            )
            z_bot = z_mid - R_pet * math.cos(angle)

        else:
            # Blade region
            t_blade = min(1.0, max(0.0, y / L_blade))
            W_blade = max(0.001, get_W_env(y) * m_w)
            x = u * W_blade

            # Longitudinal arch curve
            z_mid = 0.20 * math.sin(t_blade * math.pi) - 0.12 * math.pow(
                t_blade, 1.35
            )

            # Transverse V-shape fold and cupping
            z_v = abs(u) * 0.14 * (1.0 - 0.25 * t_blade)
            z_arch = -0.05 * (u * u) * math.sin(t_blade * math.pi)
            z_blade_surf = z_v + z_arch

            # Midrib dimensions
            R_mid = 0.048 * (1.0 - 0.78 * t_blade)
            u_mid_width = max(0.12, min(1.0, R_mid / (W_blade + 1e-4)))
            u_norm = min(1.0, abs(u) / u_mid_width)
            f_mid = (math.cos(u_norm * math.pi) + 1.0) * 0.5

            # Vein displacement
            z_vein = get_vein_elevation(x, y)

            # Blade thickness tapering towards edges
            T_blade = 0.009 * (1.0 - 0.45 * abs(u)) + 0.0035

            z_top = (
                z_mid
                + z_blade_surf
                + 0.5 * T_blade
                - 0.005 * f_mid
                + 0.4 * z_vein
            )
            z_bot = (
                z_mid
                + z_blade_surf
                - 0.5 * T_blade
                - (2.1 * R_mid) * f_mid
                - 0.85 * z_vein
            )

        top_row.append((x, y, z_top))
        bot_row.append((x, y, z_bot))

    top_grid.append(top_row)
    bot_grid.append(bot_row)

# Create BMesh solid geometry
bm = bmesh.new()

bm_top = []
bm_bot = []

for j in range(N_y):
    top_v_row = []
    bot_v_row = []
    for k in range(N_x):
        v_t = bm.verts.new(top_grid[j][k])
        v_b = bm.verts.new(bot_grid[j][k])
        top_v_row.append(v_t)
        bot_v_row.append(v_b)
    top_grid[j] = top_v_row
    bot_grid[j] = bot_v_row

bm.verts.ensure_lookup_table()

# Create Top Surface Faces
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = top_grid[j][k]
        v1 = top_grid[j][k + 1]
        v2 = top_grid[j + 1][k + 1]
        v3 = top_grid[j + 1][k]
        bm.faces.new((v0, v1, v2, v3))

# Create Bottom Surface Faces (Reversed for downward normals)
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = bot_grid[j][k]
        v1 = bot_grid[j + 1][k]
        v2 = bot_grid[j + 1][k + 1]
        v3 = bot_grid[j][k + 1]
        bm.faces.new((v0, v1, v2, v3))

# Crease layer for crisp serration edges under subdivision
crease_layer = bm.edges.layers.crease.verify()

# Create Side Rim Faces (Left and Right Margins)
for j in range(N_y - 1):
    # Left edge (k = 0)
    v0 = top_grid[j][0]
    v1 = top_grid[j + 1][0]
    v2 = bot_grid[j + 1][0]
    v3 = bot_grid[j][0]
    f_left = bm.faces.new((v0, v1, v2, v3))

    # Right edge (k = N_x - 1)
    v0 = top_grid[j][N_x - 1]
    v1 = bot_grid[j][N_x - 1]
    v2 = bot_grid[j + 1][N_x - 1]
    v3 = top_grid[j + 1][N_x - 1]
    f_right = bm.faces.new((v0, v1, v2, v3))

    # Apply crease to outer boundary edges for sharp serrated teeth tips
    for e in f_left.edges:
        e[crease_layer] = 0.45
    for e in f_right.edges:
        e[crease_layer] = 0.45

# Create End Caps
# Petiole Base Cap (j = 0)
for k in range(N_x - 1):
    v0 = top_grid[0][k]
    v1 = bot_grid[0][k]
    v2 = bot_grid[0][k + 1]
    v3 = top_grid[0][k + 1]
    bm.faces.new((v0, v1, v2, v3))

# Leaf Tip Cap (j = N_y - 1)
for k in range(N_x - 1):
    v0 = top_grid[N_y - 1][k]
    v1 = top_grid[N_y - 1][k + 1]
    v2 = bot_grid[N_y - 1][k + 1]
    v3 = bot_grid[N_y - 1][k]
    bm.faces.new((v0, v1, v2, v3))

# Set smooth shading on all faces
for f in bm.faces:
    f.smooth = True

# Convert BMesh to Blender Mesh Object
mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Apply Subdivision Surface Modifier for smooth organic curves
subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Position leaf for optimal three-quarter perspective display
leaf_obj.rotation_euler = (math.radians(18), math.radians(-12), math.radians(25))
leaf_obj.location = (0.0, -0.4, 0.0)

# Ensure object is selected and active
bpy.ops.object.select_all(action="DESELECT")
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
