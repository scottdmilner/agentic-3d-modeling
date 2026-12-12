import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Leaf geometry parameters
L_petiole = 0.7
L_blade = 3.6
W_max = 0.95
N_teeth = 15

# Build cross-section ring data along Y-axis
rings = []

# 1. Petiole rings (stem)
N_petiole_rings = 8
for i in range(N_petiole_rings):
    t = i / (N_petiole_rings - 1)
    y = -L_petiole + t * L_petiole
    rings.append({
        'y': y,
        'w_factor': 0.0,
        'is_petiole': True,
        'pet_radius': 0.055 * (1.0 - 0.2 * t)
    })

# 2. Blade rings with forward-pointing serrations
for i in range(N_teeth):
    y_start = (i / N_teeth) * L_blade
    y_next = ((i + 1) / N_teeth) * L_blade
    dy = y_next - y_start

    # Notch ring
    y_notch = y_start
    # Tooth peak ring (positioned forward at 75% of segment to create sawtooth)
    y_peak = y_start + 0.75 * dy

    rings.append({'y': y_notch, 'w_factor': 0.72, 'is_petiole': False, 'is_peak': False, 'tooth_idx': i})
    rings.append({'y': y_peak, 'w_factor': 1.18, 'is_petiole': False, 'is_peak': True, 'tooth_idx': i})

# 3. Apex ring (sharp tip)
rings.append({'y': L_blade, 'w_factor': 0.0, 'is_petiole': False, 'is_apex': True})

# Secondary vein line segments for surface elevation
vein_segments = []
for r in rings:
    if r.get('is_peak', False):
        y_p = r['y']
        i_t = r['tooth_idx']
        y_v0 = max(0.0, y_p - 0.35)
        t_tip = y_p / L_blade
        w_env = W_max * math.sin(t_tip * math.pi)**0.75 * (1.05 - 0.2 * t_tip)
        w_p = w_env * 1.18
        vein_segments.append(((0.0, y_v0), (w_p, y_p)))
        vein_segments.append(((0.0, y_v0), (-w_p, y_p)))

def dist_to_seg(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    l2 = abx * abx + aby * aby
    if l2 < 1e-8:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / l2))
    return math.hypot(px - (ax + t * abx), py - (ay + t * aby))

# Create grid points per ring
N_cols = 13  # Odd number so central column (index 6) is midrib x=0
mid_col = N_cols // 2

grid_top = []
grid_bot = []

for ring in rings:
    y = ring['y']
    
    # Longitudinal arching curve
    t_y = max(0.0, min(1.0, (y + L_petiole) / (L_blade + L_petiole)))
    z_bend = 0.28 * math.sin(t_y * math.pi) - 0.15 * (t_y ** 1.5)

    if ring['is_petiole']:
        r_pet = ring['pet_radius']
        row_t, row_b = [], []
        for c in range(N_cols):
            u = (c - mid_col) / mid_col  # -1 to 1
            ang = u * (math.pi * 0.5)
            x = r_pet * math.sin(ang)
            z_t = z_bend + r_pet * math.cos(ang) * 0.7
            z_b = z_bend - r_pet * math.cos(ang) * 0.9
            row_t.append((x, y, z_t))
            row_b.append((x, y, z_b))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    elif ring.get('is_apex', False):
        # Collapse tip ring to a single point for sharp tip
        pt_tip = (0.0, L_blade, z_bend)
        grid_top.append([pt_tip] * N_cols)
        grid_bot.append([pt_tip] * N_cols)

    else:
        # Blade ring
        t_b = min(1.0, max(0.001, y / L_blade))
        w_envelope = W_max * math.sin(t_b * math.pi)**0.72 * (1.08 - 0.22 * t_b)
        w_actual = max(0.005, w_envelope * ring['w_factor'])

        row_t, row_b = [], []
        for c in range(N_cols):
            u = (c - mid_col) / mid_col  # -1 to 1
            x = u * w_actual

            # Transverse V-shape cupping
            z_cup = abs(u) * 0.12 * (1.0 - 0.3 * t_b)

            # Midrib ridge profile
            abs_u = abs(u)
            midrib_w = 0.22  # relative central region width
            if abs_u < midrib_w:
                f_mid = 0.5 * (1.0 + math.cos((abs_u / midrib_w) * math.pi))
            else:
                f_mid = 0.0

            # Vein height bump
            min_vd = 1e6
            for (v0x, v0y), (v1x, v1y) in vein_segments:
                if (x >= 0 and v1x >= 0) or (x <= 0 and v1x <= 0):
                    d = dist_to_seg(x, y, v0x, v0y, v1x, v1y)
                    if d < min_vd:
                        min_vd = d
            vein_h = 0.0
            if min_vd < 0.05:
                vein_h = 0.012 * ((1.0 - min_vd / 0.05) ** 2) * (1.0 - 0.5 * abs_u)

            thickness = 0.008 * (1.0 - 0.6 * abs_u) + 0.002
            R_mid = 0.045 * (1.0 - 0.7 * t_b)

            # Top surface: subtle central groove and vein ridges
            z_t = z_bend + z_cup + 0.5 * thickness - 0.003 * f_mid + vein_h * 0.5
            # Bottom surface: prominent midrib projection downwards
            z_b = z_bend + z_cup - 0.5 * thickness - (R_mid * 1.8) * f_mid - vein_h * 0.6

            row_t.append((x, y, z_t))
            row_b.append((x, y, z_b))

        grid_top.append(row_t)
        grid_bot.append(row_b)

# Construct mesh using BMesh
bm = bmesh.new()

N_rings = len(rings)
v_top = []
v_bot = []

for r in range(N_rings):
    if rings[r].get('is_apex', False):
        # Single vertex for apex
        vt = bm.verts.new(grid_top[r][0])
        vb = bm.verts.new(grid_bot[r][0])
        v_top.append([vt] * N_cols)
        v_bot.append([vb] * N_cols)
    else:
        row_t = [bm.verts.new(pt) for pt in grid_top[r]]
        row_b = [bm.verts.new(pt) for pt in grid_bot[r]]
        v_top.append(row_t)
        v_bot.append(row_b)

bm.verts.ensure_lookup_table()

# Faces between rings
for r in range(N_rings - 1):
    r_next = r + 1
    is_next_apex = rings[r_next].get('is_apex', False)

    if is_next_apex:
        # Apex fan faces
        vt_apex = v_top[r_next][0]
        vb_apex = v_bot[r_next][0]
        for c in range(N_cols - 1):
            # Top fan face
            bm.faces.new((v_top[r][c], v_top[r][c + 1], vt_apex))
            # Bottom fan face
            bm.faces.new((v_bot[r][c + 1], v_bot[r][c], vb_apex))
        # Side rim triangles connecting to apex
        bm.faces.new((v_top[r][0], vt_apex, v_bot[r][0]))
        bm.faces.new((v_top[r][N_cols - 1], v_bot[r][N_cols - 1], vt_apex))

    else:
        for c in range(N_cols - 1):
            # Top quad
            bm.faces.new((v_top[r][c], v_top[r][c + 1], v_top[r_next][c + 1], v_top[r_next][c]))
            # Bottom quad
            bm.faces.new((v_bot[r][c + 1], v_bot[r][c], v_bot[r_next][c], v_bot[r_next][c + 1]))

        # Side rim faces (Left and Right edges)
        bm.faces.new((v_top[r][0], v_top[r_next][0], v_bot[r_next][0], v_bot[r][0]))
        bm.faces.new((v_top[r][N_cols - 1], v_bot[r][N_cols - 1], v_bot[r_next][N_cols - 1], v_top[r_next][N_cols - 1]))

# Base petiole cap (r = 0)
for c in range(N_cols - 1):
    bm.faces.new((v_top[0][c], v_bot[0][c], v_bot[0][c + 1], v_top[0][c + 1]))

# Smooth shading
for f in bm.faces:
    f.smooth = True

# Create Mesh Object
mesh_data = bpy.data.meshes.new("SerratedLeafMesh")
bm.to_mesh(mesh_data)
bm.free()

leaf_obj = bpy.data.objects.new("SerratedLeaf", mesh_data)
bpy.context.collection.objects.link(leaf_obj)

# Add Subdivision modifier for smooth organic shape
subsurf = leaf_obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Subtle natural tilt/curve position
leaf_obj.rotation_euler = (math.radians(10), math.radians(-5), math.radians(12))
leaf_obj.location = (0.0, -0.8, 0.0)

# Active object setup
bpy.ops.object.select_all(action="DESELECT")
leaf_obj.select_set(True)
bpy.context.view_layer.objects.active = leaf_obj