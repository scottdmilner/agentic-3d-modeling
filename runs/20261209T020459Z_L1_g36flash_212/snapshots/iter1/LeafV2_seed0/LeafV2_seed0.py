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


def get_tooth_factor(y, L_blade, N_teeth):
    """Calculate serration multiplier along the leaf margin.

    Returns a sawtooth multiplier > 1.0 at tooth peaks and < 1.0 at notches.
    """
    t = y / L_blade
    # Suppress teeth at petiole junction and extreme apex tip
    if t < 0.05 or t > 0.94:
        return 1.0

    y_start = 0.05 * L_blade
    y_end = 0.94 * L_blade
    tooth_len = (y_end - y_start) / N_teeth

    rel_y = (y - y_start) / tooth_len
    phase = rel_y - math.floor(rel_y)

    # Forward-pointing sawtooth profile (gentle rise to tip, steep notch drop)
    if phase < 0.78:
        s = math.sin((phase / 0.78) * (math.pi / 2.0))
        tf = 0.82 + 0.44 * math.pow(s, 1.2)
    else:
        s = (phase - 0.78) / 0.22
        tf = 1.26 - 0.44 * math.pow(s, 0.6)

    # Smooth damping toward base and tip
    damp = math.sin(math.pi * (t - 0.05) / (0.94 - 0.05))
    return 1.0 + (tf - 1.0) * math.pow(damp, 0.5)


# Main dimensions
L_blade = 3.6
L_petiole = 0.8
W_max = 0.90
N_teeth = 16

# Resolution along length and width
N_petiole = 12
N_blade = 88
N_x = 21  # Odd number ensures exact central midrib axis at u = 0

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

top_grid_coords = []
bot_grid_coords = []

for j, (y, is_petiole) in enumerate(rings):
    top_row = []
    bot_row = []

    for k in range(N_x):
        # Normalized u coordinate from -1.0 (left margin) to +1.0 (right margin)
        u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)

        if is_petiole:
            t_p = (y + L_petiole) / L_petiole  # 0 to 1 along petiole
            R_p = 0.058 - 0.014 * t_p
            x = u * R_p

            # Rounded petiole stem cross-section
            shape_top = math.sqrt(max(0.0, 1.0 - (u * 0.88) ** 2))
            shape_bot = math.sqrt(max(0.0, 1.0 - u**2))

            z_mid = -0.04 * (1.0 - t_p) ** 2
            z_top = z_mid + R_p * 0.68 * shape_top
            z_bot = z_mid - R_p * shape_bot
        else:
            t = y / L_blade  # 0 to 1 along blade length

            # Smooth base envelope curve (defines main ovate blade width)
            W_smooth = (
                W_max
                * math.sin(math.pow(t, 0.65) * math.pi)
                * (1.08 - 0.22 * t)
            )
            W_smooth = max(0.008, W_smooth)

            tf = get_tooth_factor(y, L_blade, N_teeth)

            # Edge blending: keep inner blade surface completely smooth
            # and confine serrated tooth profile strictly to outer margins (|u| > 0.4)
            abs_u = abs(u)
            if abs_u < 0.40:
                blend = 0.0
            elif abs_u > 0.92:
                blend = 1.0
            else:
                tb = (abs_u - 0.40) / (0.92 - 0.40)
                blend = tb * tb * (3.0 - 2.0 * tb)

            W_eff = W_smooth * ((1.0 - blend) + blend * tf)
            x = u * W_eff

            # Longitudinal arching along the leaf length
            z_long = 0.26 * math.sin(t * math.pi * 0.85) - 0.14 * math.pow(
                t, 1.4
            )

            # Smooth transverse V-shape cupping across width
            z_cup = 0.11 * math.pow(abs_u, 1.35) * (1.0 - 0.25 * t)

            # Prominent central midrib ridge down center axis (u = 0)
            R_mid = (0.052 - 0.035 * t) * (1.0 - 0.4 * t) + 0.006
            u_mid = min(0.45, R_mid / (W_eff + 1e-5))

            if abs_u < u_mid:
                u_norm = abs_u / u_mid
                shape_mid = math.cos(u_norm * (math.pi / 2.0))
            else:
                shape_mid = 0.0

            # Blade thickness tapering smoothly toward edges and tip
            thick = (0.011 * (1.0 - 0.5 * abs_u) + 0.003) * (1.0 - 0.45 * t)

            # Combine height components: smooth blade + distinct raised midrib cylinder
            z_top = z_long + z_cup + 0.5 * thick + (R_mid * 0.35) * shape_mid
            z_bot = z_long + z_cup - 0.5 * thick - (R_mid * 1.25) * shape_mid

        top_row.append((x, y, z_top))
        bot_row.append((x, y, z_bot))

    top_grid_coords.append(top_row)
    bot_grid_coords.append(bot_row)

# Construct Solid Mesh using BMesh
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

# Create Outer Margin Rim Faces (Left and Right serrated boundaries)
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

# Enable smooth shading across all polygon faces
for f in bm.faces:
    f.smooth = True

# Transfer BMesh geometry to Blender Object
mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Add Subdivision Surface Modifier for organic smoothness
subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Position and orient leaf for a natural three-quarter perspective
leaf_obj.rotation_euler = (math.radians(20), math.radians(-14), math.radians(26))
leaf_obj.location = (0.0, -0.4, 0.0)

# Select and activate final object
bpy.ops.object.select_all(action="DESELECT")
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
