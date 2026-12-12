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
L_petiole = 0.85
W_max = 0.95
N_teeth = 18

# Sampling resolution
N_petiole_rings = 14
N_blade_rings = 100
N_x = 21  # Transverse columns across width (odd number for centered midrib)

# Pre-calculate secondary vein segments leading to tooth peaks
y_t0 = 0.15
y_t1 = 3.30
L_teeth_zone = y_t1 - y_t0
p_tooth = L_teeth_zone / N_teeth

veins = []
for i in range(N_teeth):
    y_peak = y_t0 + (i + 0.80) * p_tooth
    t_peak = max(0.0, min(1.0, y_peak / L_blade))
    w_base_peak = W_max * math.sin(math.pi * math.pow(t_peak, 0.65)) * (1.05 - 0.22 * t_peak) + 0.04
    fade_peak = math.sin(math.pow((y_peak - y_t0) / L_teeth_zone, 1.0) * math.pi) ** 0.5
    x_peak = w_base_peak * (1.0 + 0.25 * fade_peak)
    
    y_vstart = y_t0 + (i + 0.40) * p_tooth
    veins.append(((0.0, y_vstart), (x_peak * 0.88, y_peak)))
    veins.append(((0.0, y_vstart), (-x_peak * 0.88, y_peak)))

# Generate Y coordinates for rings
y_rings = []
# Petiole rings
for i in range(N_petiole_rings):
    t = i / (N_petiole_rings - 1)
    y_rings.append(-L_petiole + t * L_petiole)

# Blade rings
for i in range(1, N_blade_rings + 1):
    t = i / N_blade_rings
    y_rings.append(t * L_blade)

N_y = len(y_rings)

top_grid_coords = []
bot_grid_coords = []

for j, y in enumerate(y_rings):
    is_petiole = (y < 0.0)
    top_row = []
    bot_row = []

    if is_petiole:
        t_pet = (y + L_petiole) / L_petiole
        R_pet = 0.052 - 0.012 * t_pet
        
        for k in range(N_x):
            u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)  # -1.0 to +1.0
            angle = u * (math.pi * 0.5)
            x = R_pet * math.sin(angle)
            
            z_mid = -0.06 * math.pow(1.0 - t_pet, 2.0) + 0.015 * t_pet
            z_top = z_mid + R_pet * math.cos(angle) * 0.60 + 0.008
            z_bot = z_mid - R_pet * math.cos(angle) * 0.85
            
            top_row.append((x, y, z_top))
            bot_row.append((x, y, z_bot))
    else:
        t_blade = max(0.0, min(1.0, y / L_blade))
        
        # Smooth envelope for the central leaf body width
        W_base = W_max * math.sin(math.pi * math.pow(t_blade, 0.65)) * (1.05 - 0.22 * t_blade) + 0.04
        
        # Serration tooth multiplier along the margin
        if y_t0 <= y <= y_t1:
            rel_y = y - y_t0
            tau = (rel_y % p_tooth) / p_tooth  # 0.0 to 1.0 within tooth cycle
            
            if tau < 0.80:
                tf = 0.82 + (1.25 - 0.82) * math.pow(tau / 0.80, 0.85)
            else:
                tf = 1.25 - (1.25 - 0.82) * math.pow((tau - 0.80) / 0.20, 1.3)
                
            fade = math.sin(math.pow(rel_y / L_teeth_zone, 1.0) * math.pi) ** 0.5
            tooth_mult = 1.0 + (tf - 1.0) * fade
        else:
            tooth_mult = 1.0

        # Longitudinal arching curve
        z_long = 0.22 * math.sin(t_blade * math.pi) - 0.12 * math.pow(t_blade, 1.3)
        
        # Smooth midrib radius
        R_mid = 0.046 * (1.0 - 0.70 * t_blade)

        for k in range(N_x):
            u = (k - (N_x - 1) / 2.0) / ((N_x - 1) / 2.0)  # -1.0 to +1.0
            abs_u = abs(u)
            
            # Keep central 70% of leaf smooth, apply serrations only to outer margins
            u_flat = 0.70
            if abs_u <= u_flat:
                x = u * W_base
            else:
                s = (abs_u - u_flat) / (1.0 - u_flat)
                margin_w = 1.0 + (tooth_mult - 1.0) * math.pow(s, 1.5)
                x = math.copysign(1.0, u) * W_base * (abs_u * margin_w)

            # Transverse V-shape cupping
            z_trans = math.pow(abs_u, 1.2) * 0.16 * (1.0 - 0.28 * t_blade) - 0.03 * (u * u) * math.sin(t_blade * math.pi)

            # Midrib ridge factor
            if abs(x) < R_mid and R_mid > 1e-4:
                f_mid = 0.5 * (1.0 + math.cos(math.pi * abs(x) / R_mid))
            else:
                f_mid = 0.0

            # Vein elevation calculation
            min_v_dist = 1e6
            if abs(x) > 0.015:
                for (v0x, v0y), (v1x, v1y) in veins:
                    if (x >= 0 and v1x >= 0) or (x < 0 and v1x <= 0):
                        d = dist_to_segment_2d(x, y, v0x, v0y, v1x, v1y)
                        if d < min_v_dist:
                            min_v_dist = d

            vein_h = 0.0
            if min_v_dist < 0.045:
                vf = math.pow(1.0 - min_v_dist / 0.045, 2.0)
                vein_h = 0.011 * vf * (1.0 - 0.45 * abs_u)

            # Blade thickness tapering towards outer margins
            thickness = 0.011 * (1.0 - 0.60 * abs_u) + 0.003

            z_top = z_long + z_trans + 0.5 * thickness - 0.003 * f_mid + 0.45 * vein_h
            z_bot = z_long + z_trans - 0.5 * thickness - (1.8 * R_mid) * f_mid - 0.7 * vein_h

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

# Create Bottom Surface Faces (Reversed sequence for correct normal direction)
for j in range(N_y - 1):
    for k in range(N_x - 1):
        v0 = bot_grid_verts[j][k]
        v1 = bot_grid_verts[j + 1][k]
        v2 = bot_grid_verts[j + 1][k + 1]
        v3 = bot_grid_verts[j][k + 1]
        bm.faces.new((v0, v1, v2, v3))

# Create Side Rim Faces (Serrated margin side edges)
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

# Enable smooth shading on all faces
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
