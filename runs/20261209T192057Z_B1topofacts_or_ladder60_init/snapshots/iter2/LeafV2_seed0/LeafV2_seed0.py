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


# Geometric parameters
L_blade = 3.5
L_petiole = 0.8
W_max = 0.85
N_teeth = 18

rings_data = []
veins = []

# 1. Petiole Rings
N_petiole = 10
for i in range(N_petiole):
    t = i / (N_petiole - 1)
    y = -L_petiole + t * L_petiole
    rings_data.append({"y": y, "w_mult": 1.0, "is_petiole": True})

# 2. Blade Serrated Rings
y_blade_start = 0.05
y_blade_end = 3.30
dy_tooth = (y_blade_end - y_blade_start) / N_teeth

for i in range(N_teeth):
    y0 = y_blade_start + i * dy_tooth
    y1 = y0 + dy_tooth * 0.40
    y2 = y0 + dy_tooth * 0.78  # Tooth peak
    y3 = y0 + dy_tooth * 0.96  # Tooth notch

    # Calculate tip envelope to position secondary vein endpoints
    t_tip = min(1.0, max(0.0, y2 / L_blade))
    w_env_tip = (
        W_max * math.sin(math.pow(t_tip, 0.68) * math.pi) * (1.08 - 0.25 * t_tip)
    )
    x_tip = w_env_tip * 1.22
    y_vein_start = y0 + dy_tooth * 0.10

    # Secondary veins branching toward tooth peaks on both sides
    veins.append(((0.0, y_vein_start), (x_tip, y2)))
    veins.append(((0.0, y_vein_start), (-x_tip, y2)))

    if i == 0:
        rings_data.append({"y": y0, "w_mult": 0.82, "is_petiole": False})
    rings_data.append({"y": y1, "w_mult": 0.98, "is_petiole": False})
    rings_data.append({"y": y2, "w_mult": 1.24, "is_petiole": False})
    rings_data.append({"y": y3, "w_mult": 0.84, "is_petiole": False})

# 3. Leaf Apex Transition Rings
N_apex = 6
y_apex_start = y_blade_end
for i in range(N_apex):
    t = (i + 1) / N_apex
    y = y_apex_start + t * (L_blade - y_apex_start)
    w_m = math.pow(1.0 - t, 0.8) * 0.84
    rings_data.append({"y": y, "w_mult": w_m, "is_petiole": False})

# Transverse Grid Columns
N_x = 17  # 8 quad columns left, 8 quad columns right of midrib
N_y = len(rings_data)

top_grid_coords = []
bot_grid_coords = []

for j, ring in enumerate(rings_data):
    y = ring["y"]
    is_petiole = ring["is_petiole"]
    w_mult = ring["w_mult"]

    top_row = []
    bot_row = []

    for k in range(N_x):
        u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)  # normalized -1.0 to +1.0

        if is_petiole:
            t_pet = (y + L_petiole) / L_petiole
            R_pet = 0.058 - 0.016 * t_pet
            angle = u * (math.pi * 0.5)

            x = R_pet * math.sin(angle)
            z_mid = -0.08 * math.pow(1.0 - t_pet, 2.0) + 0.02 * t_pet
            z_top = z_mid + R_pet * math.cos(angle) * 0.65 + 0.008
            z_bot = z_mid - R_pet * math.cos(angle)
        else:
            t_blade = min(1.0, max(0.0, y / L_blade))
            W_env = (
                W_max
                * math.sin(math.pow(t_blade, 0.68) * math.pi)
                * (1.08 - 0.25 * t_blade)
            )
            W_blade = max(0.001, W_env * w_mult)
            x = u * W_blade

            # Longitudinal blade arching curve
            z_long = 0.24 * math.sin(t_blade * math.pi) - 0.12 * math.pow(
                t_blade, 1.4
            )

            # Transverse V-shape cupping and curving
            z_trans = abs(u) * 0.15 * (1.0 - 0.28 * t_blade) - 0.04 * (
                u * u
            ) * math.sin(t_blade * math.pi)

            # Midrib ridge geometry
            R_mid = 0.048 * (1.0 - 0.75 * t_blade)
            u_mid_width = max(0.12, min(1.0, R_mid / (W_blade + 1e-4)))
            if abs(u) < u_mid_width:
                u_norm = abs(u) / u_mid_width
                f_mid = (math.cos(u_norm * math.pi) + 1.0) * 0.5
            else:
                f_mid = 0.0

            # Vein elevation
            min_v_dist = 1e6
            if abs(x) > 0.015:
                for (v0x, v0y), (v1x, v1y) in veins:
                    if (x >= 0 and v1x >= 0) or (x < 0 and v1x <= 0):
                        d = dist_to_segment_2d(x, y, v0x, v0y, v1x, v1y)
                        if d < min_v_dist:
                            min_v_dist = d

            vein_h = 0.0
            if min_v_dist < 0.042:
                vf = math.pow(1.0 - min_v_dist / 0.042, 2.0)
                vein_h = 0.013 * vf * (1.0 - 0.5 * abs(u))

            # Blade thickness tapering out to edges
            thickness = 0.010 * (1.0 - 0.55 * abs(u)) + 0.0035

            z_top = (
                z_long
                + z_trans
                + 0.5 * thickness
                - 0.004 * f_mid
                + 0.45 * vein_h
            )
            z_bot = (
                z_long
                + z_trans
                - 0.5 * thickness
                - (1.9 * R_mid) * f_mid
                - 0.7 * vein_h
            )

        top_row.append((x, y, z_top))
        bot_row.append((x, y, z_bot))

    top_grid_coords.append(top_row)
    bot_grid_coords.append(bot_row)

# Construct Solid Mesh with BMesh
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

# Create Bottom Surface Faces (Reversed sequence for downward facing normals)
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = bot_grid_verts[j][k]
        v1 = bot_grid_verts[j + 1][k]
        v2 = bot_grid_verts[j + 1][k + 1]
        v3 = bot_grid_verts[j][k + 1]
        bm.faces.new((v0, v1, v2, v3))

# Create Side Rim Faces (Left and Right serrated boundaries)
for j in range(N_y - 1):
    # Left edge (k = 0)
    v0 = top_grid_verts[j][0]
    v1 = top_grid_verts[j + 1][0]
    v2 = bot_grid_verts[j + 1][0]
    v3 = bot_grid_verts[j][0]
    bm.faces.new((v0, v1, v2, v3))

    # Right edge (k = N_x - 1)
    v0 = top_grid_verts[j][N_x - 1]
    v1 = bot_grid_verts[j][N_x - 1]
    v2 = bot_grid_verts[j + 1][N_x - 1]
    v3 = top_grid_verts[j + 1][N_x - 1]
    bm.faces.new((v0, v1, v2, v3))

# Create End Caps
# Petiole Base Cap (j = 0)
for k in range(N_x - 1):
    v0 = top_grid_verts[0][k]
    v1 = bot_grid_verts[0][k]
    v2 = bot_grid_verts[0][k + 1]
    v3 = top_grid_verts[0][k + 1]
    bm.faces.new((v0, v1, v2, v3))

# Leaf Tip Cap (j = N_y - 1)
for k in range(N_x - 1):
    v0 = top_grid_verts[N_y - 1][k]
    v1 = top_grid_verts[N_y - 1][k + 1]
    v2 = bot_grid_verts[N_y - 1][k + 1]
    v3 = bot_grid_verts[N_y - 1][k]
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

# Add Subdivision Surface Modifier for smooth organic curvature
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
