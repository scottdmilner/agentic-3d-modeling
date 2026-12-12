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


def get_tooth_factor(t, n_teeth=16):
    """Calculate smooth forward-pointing serration multiplier for blade position t in [0, 1]."""
    if t <= 0.0 or t >= 1.0:
        return 1.0
    t_teeth = t * n_teeth
    phase = t_teeth - math.floor(t_teeth)

    # Forward-canted tooth profile (peak at phase 0.7, notch at 0.0 / 1.0)
    if phase < 0.7:
        s = 0.88 + 0.28 * math.sin((phase / 0.7) * (math.pi / 2.0))
    else:
        s = 1.16 - 0.28 * math.sin(((phase - 0.7) / 0.3) * (math.pi / 2.0))

    # Dampen serrations smoothly near the base and apex
    fade_base = min(1.0, t / 0.06)
    fade_tip = min(1.0, (1.0 - t) / 0.08)
    damp = fade_base * fade_tip
    return 1.0 + (s - 1.0) * damp


# Main Geometric Parameters
L_blade = 3.6
L_petiole = 0.75
W_max = 0.85
N_teeth = 16

# Resolution parameters
N_petiole_rings = 14
N_blade_rings = 86
N_x = 17  # 8 quad columns left, 8 quad columns right of midrib

# Pre-compute secondary veins branching toward tooth peaks
veins = []
for i in range(N_teeth):
    t_peak = (i + 0.7) / N_teeth
    if t_peak >= 0.96:
        continue
    y_peak = t_peak * L_blade
    w_peak = (
        W_max
        * math.sin(math.pow(t_peak, 0.65) * math.pi)
        * (1.05 - 0.2 * t_peak)
        * 1.16
    )
    y_start = (i + 0.25) / N_teeth * L_blade
    veins.append(((0.0, y_start), (w_peak, y_peak)))
    veins.append(((0.0, y_start), (-w_peak, y_peak)))

# Build cross-section ring specifications
rings = []

# 1. Petiole Rings
for i in range(N_petiole_rings):
    t = i / (N_petiole_rings - 1)
    y = -L_petiole + t * L_petiole
    rings.append({"y": y, "is_petiole": True, "t_pet": t, "t_blade": 0.0})

# 2. Blade Rings (sampled densely along Y)
for i in range(1, N_blade_rings + 1):
    t = i / N_blade_rings
    y = t * L_blade
    rings.append({"y": y, "is_petiole": False, "t_pet": 1.0, "t_blade": t})

N_y = len(rings)

# Calculate grid vertex positions
top_grid_coords = []
bot_grid_coords = []

for ring in rings:
    y = ring["y"]
    top_row = []
    bot_row = []

    if ring["is_petiole"]:
        t_pet = ring["t_pet"]
        R_pet = 0.052 - 0.014 * t_pet
        z_mid = -0.05 * math.pow(1.0 - t_pet, 2.0)
        for k in range(N_x):
            u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)
            angle = u * (math.pi * 0.52)
            x = R_pet * math.sin(angle)
            z_top = z_mid + R_pet * math.cos(angle) * 0.65 + 0.006
            z_bot = z_mid - R_pet * math.cos(angle)
            top_row.append((x, y, z_top))
            bot_row.append((x, y, z_bot))
    else:
        t = ring["t_blade"]
        if t >= 1.0:
            # Apex point: taper thickness and width to 0 at a single sharp tip vertex
            z_apex = 0.22 * math.sin(math.pi) - 0.10
            for k in range(N_x):
                top_row.append((0.0, L_blade, z_apex))
                bot_row.append((0.0, L_blade, z_apex))
        else:
            # Smooth blade envelope width
            W_env = W_max * math.sin(math.pow(t, 0.65) * math.pi) * (
                1.05 - 0.2 * t
            ) + 0.038 * (1.0 - math.pow(t, 0.3))
            tooth_factor = get_tooth_factor(t, N_teeth)

            # Longitudinal arching
            z_long = 0.22 * math.sin(t * math.pi) - 0.10 * math.pow(t, 1.3)

            # Taper thickness smoothly down to zero at the sharp apex
            t_taper = math.pow(t, 1.2)
            th_center = 0.018 * (1.0 - t_taper)
            th_edge = 0.003 * (1.0 - t_taper)

            # Central midrib profile parameters
            R_mid = 0.045 * (1.0 - 0.7 * t)
            u_mid = max(0.08, min(0.8, R_mid / (W_env + 1e-4)))

            for k in range(N_x):
                u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)
                abs_u = abs(u)

                # Restrict tooth serration strictly to outer edge margin (leaves inner blade smooth)
                margin_w = math.pow(abs_u, 2.5)
                width_mult = 1.0 + (tooth_factor - 1.0) * margin_w
                x = u * W_env * width_mult

                # Transverse surface curvature (gentle V-shaped cupping)
                z_trans = abs_u * 0.14 * (1.0 - 0.25 * t) - 0.03 * (
                    u * u
                ) * math.sin(t * math.pi)

                # Midrib ridge geometry
                if abs_u < u_mid:
                    f_mid = (math.cos((abs_u / u_mid) * math.pi) + 1.0) * 0.5
                else:
                    f_mid = 0.0

                # Secondary vein elevation
                vein_h = 0.0
                if abs(x) > 0.02:
                    min_v_dist = 1e6
                    for (v0x, v0y), (v1x, v1y) in veins:
                        if (x >= 0 and v1x >= 0) or (x < 0 and v1x <= 0):
                            d = dist_to_segment_2d(x, y, v0x, v0y, v1x, v1y)
                            if d < min_v_dist:
                                min_v_dist = d
                    if min_v_dist < 0.04:
                        vf = math.pow(1.0 - min_v_dist / 0.04, 2.0)
                        vein_h = 0.008 * vf * (1.0 - 0.6 * abs_u)

                thickness = th_center * (1.0 - math.pow(abs_u, 1.6)) + th_edge

                z_top = (
                    z_long
                    + z_trans
                    + 0.5 * thickness
                    - 0.003 * f_mid
                    + 0.4 * vein_h
                )
                z_bot = (
                    z_long
                    + z_trans
                    - 0.5 * thickness
                    - (1.8 * R_mid) * f_mid
                    - 0.8 * vein_h
                )

                top_row.append((x, y, z_top))
                bot_row.append((x, y, z_bot))

    top_grid_coords.append(top_row)
    bot_grid_coords.append(bot_row)

# Construct Solid BMesh Topology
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

# Top surface faces
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = top_grid_verts[j][k]
        v1 = top_grid_verts[j][k + 1]
        v2 = top_grid_verts[j + 1][k + 1]
        v3 = top_grid_verts[j + 1][k]
        bm.faces.new((v0, v1, v2, v3))

# Bottom surface faces (reversed winding for correct outward normals)
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = bot_grid_verts[j][k]
        v1 = bot_grid_verts[j + 1][k]
        v2 = bot_grid_verts[j + 1][k + 1]
        v3 = bot_grid_verts[j][k + 1]
        bm.faces.new((v0, v1, v2, v3))

# Side boundary rim faces
for j in range(N_y - 1):
    # Left edge
    v0 = top_grid_verts[j][0]
    v1 = top_grid_verts[j + 1][0]
    v2 = bot_grid_verts[j + 1][0]
    v3 = bot_grid_verts[j][0]
    bm.faces.new((v0, v1, v2, v3))

    # Right edge
    v0 = top_grid_verts[j][N_x - 1]
    v1 = bot_grid_verts[j][N_x - 1]
    v2 = bot_grid_verts[j + 1][N_x - 1]
    v3 = top_grid_verts[j + 1][N_x - 1]
    bm.faces.new((v0, v1, v2, v3))

# Petiole base cap face
for k in range(N_x - 1):
    v0 = top_grid_verts[0][k]
    v1 = bot_grid_verts[0][k]
    v2 = bot_grid_verts[0][k + 1]
    v3 = top_grid_verts[0][k + 1]
    bm.faces.new((v0, v1, v2, v3))

# Merge tip vertices into a clean single point apex
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

# Clean up any degenerate zero-area faces resulting from apex merging
degenerate_faces = [f for f in bm.faces if len(set(f.verts)) < 3]
if degenerate_faces:
    bmesh.ops.delete(bm, geom=degenerate_faces, context="FACES")

# Recalculate face normals and smooth shading
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

# Convert BMesh to Blender Mesh Object
mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Add Subdivision Surface Modifier for smooth organic geometry
subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Orient and position leaf for a three-quarter perspective display
leaf_obj.rotation_euler = (math.radians(20), math.radians(-14), math.radians(26))
leaf_obj.location = (0.0, -0.3, 0.0)

# Ensure leaf object is active and selected
bpy.ops.object.select_all(action="DESELECT")
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj
