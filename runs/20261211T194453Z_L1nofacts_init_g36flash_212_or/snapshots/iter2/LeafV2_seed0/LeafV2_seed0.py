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

# Geometric parameters
L_blade = 3.5
L_petiole = 0.8
W_max = 0.85
N_teeth = 18

rings_data = []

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

    if i == 0:
        rings_data.append({"y": y0, "w_mult": 0.84, "is_petiole": False})
    rings_data.append({"y": y1, "w_mult": 0.98, "is_petiole": False})
    rings_data.append({"y": y2, "w_mult": 1.25, "is_petiole": False})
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
N_x = 21  # High resolution across width for smooth transition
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
        abs_u = abs(u)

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

            # Smooth outer width envelope of the blade body
            W_env = (
                W_max
                * math.sin(math.pow(t_blade, 0.68) * math.pi)
                * (1.08 - 0.25 * t_blade)
            )

            # Restrict serration width modulation to outer margin (|u| > 0.5)
            # keeping interior blade surface completely smooth
            if abs_u > 0.5:
                margin_factor = math.pow((abs_u - 0.5) / 0.5, 1.8)
                effective_w_mult = 1.0 + (w_mult - 1.0) * margin_factor
            else:
                effective_w_mult = 1.0

            W_blade = max(0.001, W_env * effective_w_mult)
            x = u * W_blade

            # Smooth longitudinal blade arching curve
            z_long = 0.24 * math.sin(t_blade * math.pi) - 0.12 * math.pow(
                t_blade, 1.4
            )

            # Smooth transverse V-shape cupping and curving
            z_trans = abs_u * 0.14 * (1.0 - 0.25 * t_blade) - 0.035 * (
                u * u
            ) * math.sin(t_blade * math.pi)

            # Smooth central midrib ridge geometry (bottom ridge & top slight groove)
            R_mid = 0.048 * (1.0 - 0.72 * t_blade)
            u_mid_width = max(0.12, min(1.0, R_mid / (W_env + 1e-4)))
            if abs_u < u_mid_width:
                u_norm = abs_u / u_mid_width
                f_mid = (math.cos(u_norm * math.pi) + 1.0) * 0.5
            else:
                f_mid = 0.0

            # Blade thickness tapering out smoothly to edges
            thickness = 0.009 * (1.0 - 0.5 * abs_u) + 0.003

            # Smooth top and bottom surface positions without interior accordion ridges
            z_top = z_long + z_trans + 0.5 * thickness - 0.004 * f_mid
            z_bot = z_long + z_trans - 0.5 * thickness - (1.8 * R_mid) * f_mid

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

# Create Bottom Surface Faces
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
