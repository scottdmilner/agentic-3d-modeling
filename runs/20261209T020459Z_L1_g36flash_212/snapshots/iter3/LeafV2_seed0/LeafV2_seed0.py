import math
import bmesh
import bpy

# Clear existing objects, meshes, and materials from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def get_blade_width(y, L_blade, W_max):
    """Calculate smooth, natural elongated ovate blade width at position y."""
    t = max(0.0, min(1.0, y / L_blade))
    # Ovate envelope: smooth expansion peaking in lower-middle third (~t=0.35), then tapering to tip
    profile = math.sin(math.pi * math.pow(t, 0.55)) * math.pow(1.0 - 0.96 * t, 0.48)
    w = (W_max / 0.81) * profile
    return max(0.03, w)


def get_tooth_offset(y, L_blade, N_teeth, W_max):
    """Calculate forward-pointing serration tooth extension along the margin edge."""
    y_start = 0.08 * L_blade
    y_end = 0.93 * L_blade
    if y < y_start or y > y_end:
        return 0.0

    t_teeth = (y - y_start) / (y_end - y_start)
    tooth_pos = t_teeth * N_teeth
    phase = tooth_pos - math.floor(tooth_pos)

    # Forward-pointing sawtooth profile (gentle outward rise, sharp notch drop)
    if phase < 0.72:
        r = math.sin((phase / 0.72) * (math.pi / 2.0))
    else:
        s = (phase - 0.72) / 0.28
        r = math.cos(s * (math.pi / 2.0))

    damp = math.sin(math.pi * math.pow(t_teeth, 0.8))
    tooth_height = 0.13 * W_max * math.pow(damp, 0.6)
    return max(0.0, r * tooth_height)


# Main leaf proportions
L_blade = 3.6
L_petiole = 0.75
W_max = 0.95
N_teeth = 16

# Resolution settings
N_petiole = 16
N_blade = 120
N_x = 17  # Odd number: k=8 is exact center axis (midrib)

rings = []
# Petiole rings
for i in range(N_petiole):
    t = i / N_petiole
    y = -L_petiole + t * L_petiole
    rings.append((y, True))

# Blade rings
for i in range(N_blade):
    t = i / (N_blade - 1)
    y = t * L_blade
    rings.append((y, False))

N_y = len(rings)
center_y = L_blade * 0.40  # Offset to keep object centered at origin

top_grid_coords = []
bot_grid_coords = []

for j, (y, is_petiole) in enumerate(rings):
    y_centered = y - center_y
    top_row = []
    bot_row = []

    if is_petiole:
        t_p = (y + L_petiole) / L_petiole  # 0 to 1 along petiole
        R_p = 0.058 - 0.012 * t_p
        z_long = -0.04 * (1.0 - t_p) ** 2

        for k in range(N_x):
            u = (k - 8) / 8.0  # -1 to +1
            x = u * R_p

            # Rounded petiole stem cross-section
            shape_top = math.sqrt(max(0.0, 1.0 - (u * 0.82) ** 2))
            shape_bot = math.sqrt(max(0.0, 1.0 - u**2))

            z_top = z_long + R_p * 0.70 * shape_top
            z_bot = z_long - R_p * 1.05 * shape_bot

            top_row.append((x, y_centered, z_top))
            bot_row.append((x, y_centered, z_bot))
    else:
        t = y / L_blade  # 0 to 1 along blade
        W_smooth = get_blade_width(y, L_blade, W_max)
        t_offset = get_tooth_offset(y, L_blade, N_teeth, W_max)

        # Midrib radius tapering smoothly along length
        R_mid = 0.048 * math.pow(1.0 - 0.85 * t, 0.7) + 0.007

        # Gentle longitudinal arching along length
        z_long = 0.22 * math.sin(t * math.pi * 0.85) - 0.12 * math.pow(t, 1.3)

        for k in range(N_x):
            # Interior vertices (k=1..15) form a perfectly smooth blade grid.
            # Serration tooth offset is applied STRICTLY to outer margin profile (k=0 and k=16).
            if k == 8:
                x = 0.0
            elif k == 0:
                x = -(W_smooth + t_offset)
            elif k == 16:
                x = +(W_smooth + t_offset)
            elif k < 8:
                frac = (8 - k) / 7.0
                x = -(R_mid * (1.0 - frac) + W_smooth * frac)
            else:
                frac = (k - 8) / 7.0
                x = +(R_mid * (1.0 - frac) + W_smooth * frac)

            abs_x = abs(x)
            abs_u_lamina = min(1.0, abs_x / (W_smooth + 1e-5))

            # Transverse V-shape cupping across width
            z_cup = 0.10 * math.pow(abs_u_lamina, 1.4) * (1.0 - 0.3 * t)

            # Thin organic blade thickness tapering toward margins and apex
            thick = (0.010 * (1.0 - 0.4 * abs_u_lamina) + 0.003) * (1.0 - 0.5 * t)

            # Continuous semi-cylindrical central midrib ridge
            d_mid = abs_x / R_mid
            if d_mid <= 1.0:
                mid_factor = math.pow(max(0.0, 1.0 - d_mid**2), 1.5)
                z_mid_top = R_mid * 0.50 * mid_factor
                z_mid_bot = R_mid * 1.35 * mid_factor
            else:
                z_mid_top = 0.0
                z_mid_bot = 0.0

            # Subtle secondary vein relief running toward teeth
            z_vein = 0.0
            if 0.15 < t < 0.90 and 0.2 < abs_u_lamina < 0.85:
                y_tooth_scale = (y - 0.08 * L_blade) / (0.85 * L_blade) * N_teeth
                phase_v = (y_tooth_scale - 0.45 * abs_u_lamina) % 1.0
                dist_v = abs(phase_v - 0.5)
                if dist_v < 0.12:
                    z_vein = 0.0035 * (1.0 - dist_v / 0.12) * math.sin(t * math.pi)

            z_top = z_long + z_cup + 0.5 * thick + z_mid_top + z_vein
            z_bot = z_long + z_cup - 0.5 * thick - z_mid_bot

            top_row.append((x, y_centered, z_top))
            bot_row.append((x, y_centered, z_bot))

    top_grid_coords.append(top_row)
    bot_grid_coords.append(bot_row)

# Construct closed 3D solid mesh via BMesh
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

# Create Upper Blade Surface Faces
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = top_grid_verts[j][k]
        v1 = top_grid_verts[j][k + 1]
        v2 = top_grid_verts[j + 1][k + 1]
        v3 = top_grid_verts[j + 1][k]
        bm.faces.new((v0, v1, v2, v3))

# Create Lower Blade Surface Faces
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = bot_grid_verts[j][k]
        v1 = bot_grid_verts[j + 1][k]
        v2 = bot_grid_verts[j + 1][k + 1]
        v3 = bot_grid_verts[j][k + 1]
        bm.faces.new((v0, v1, v2, v3))

# Create Outer Margin Rim Faces (Left and Right serrated side boundaries)
for j in range(N_y - 1):
    # Left margin
    v0 = top_grid_verts[j][0]
    v1 = top_grid_verts[j + 1][0]
    v2 = bot_grid_verts[j + 1][0]
    v3 = bot_grid_verts[j][0]
    bm.faces.new((v0, v1, v2, v3))

    # Right margin
    v0 = top_grid_verts[j][N_x - 1]
    v1 = bot_grid_verts[j][N_x - 1]
    v2 = bot_grid_verts[j + 1][N_x - 1]
    v3 = top_grid_verts[j + 1][N_x - 1]
    bm.faces.new((v0, v1, v2, v3))

# Create Petiole Base End Cap (j = 0)
for k in range(N_x - 1):
    v0 = top_grid_verts[0][k]
    v1 = bot_grid_verts[0][k]
    v2 = bot_grid_verts[0][k + 1]
    v3 = top_grid_verts[0][k + 1]
    bm.faces.new((v0, v1, v2, v3))

# Create Apex Tip End Cap (j = N_y - 1)
for k in range(N_x - 1):
    v0 = top_grid_verts[N_y - 1][k]
    v1 = top_grid_verts[N_y - 1][k + 1]
    v2 = bot_grid_verts[N_y - 1][k + 1]
    v3 = bot_grid_verts[N_y - 1][k]
    bm.faces.new((v0, v1, v2, v3))

# Set smooth shading on all faces
for f in bm.faces:
    f.smooth = True

# Transfer BMesh to Blender Object
mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Add Subdivision Surface Modifier for organic surface perfection
subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Rotate and orient for clear three-quarter perspective viewing
leaf_obj.rotation_euler = (math.radians(22), math.radians(-16), math.radians(30))
leaf_obj.location = (0.0, 0.0, 0.0)

# Make object active and selected
bpy.ops.object.select_all(action="DESELECT")
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
