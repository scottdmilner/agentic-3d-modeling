import math
import bmesh
import bpy

# Clear default scene objects safely
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Parameters for Auger Shell (Terebridae) morphology
num_turns = 14
theta_max = num_turns * 2.0 * math.pi
n_theta = 360  # Steps along outer spiral length
n_inner = 150  # Steps along inner cavity spiral
n_phi = 32     # Steps around whorl cross-section
height = 9.0
r_base = 1.20

verts = []
faces = []

# --- 1. Outer Shell Surface ---
# Apex vertex (protoconch tip)
verts.append((0.0, 0.0, height))
apex_idx = 0

grid_outer = []

for i in range(1, n_theta):
    t = i / (n_theta - 1)  # Parameter from 0 (apex) to 1 (base)
    theta = t * theta_max

    # Non-linear growth profile for realistic slender shell taper
    t_shape = math.pow(t, 1.06)
    r_c = r_base * t_shape
    z_c = height * (1.0 - math.pow(t, 0.93))

    # Whorl cross-section radii based on spiral pitch
    pitch = (height / num_turns) * (0.35 + 0.65 * math.pow(t, 0.35))
    r_z = pitch * 0.54
    r_r = r_c * 0.54

    row = []
    for j in range(n_phi):
        phi = (j / n_phi) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        x_loc = r_r * cos_p
        z_loc = r_z * sin_p

        # Inner columella flattening towards central Z-axis
        if cos_p < 0:
            x_loc *= (1.0 + 0.25 * cos_p)

        # Geometric surface details:
        # A. Subsutural groove (characteristic spiral band near top of each whorl)
        d_sub = -0.15 * math.exp(-((phi - 0.78) ** 2) / 0.10) * r_r

        # B. Wavy axial growth ribs (18 per turn)
        rib_phase = 18.0 * theta + 1.8 * sin_p
        rib_mask = max(0.0, math.cos(phi - 0.20)) ** 1.3
        d_rib = 0.07 * r_r * math.sin(rib_phase) * rib_mask

        # C. Fine spiral striae / parallel ridges
        d_ridge = 0.02 * r_r * math.cos(10.0 * phi)

        dr = d_sub + d_rib + d_ridge
        x_loc += dr * cos_p
        z_loc += dr * sin_p

        # Aperture outer lip flaring near base
        if t > 0.86:
            w = (t - 0.86) / 0.14
            flare = 1.0 + 0.25 * (w ** 2)
            x_loc *= flare
            z_loc *= flare
            # Siphonal canal notch
            if sin_p < 0 and cos_p > -0.2:
                z_loc -= 0.18 * (w ** 2) * abs(sin_p)

        # World coordinates (spiral transformation)
        x = (r_c + x_loc) * math.cos(theta)
        y = (r_c + x_loc) * math.sin(theta)
        z = z_c + z_loc

        verts.append((x, y, z))
        row.append(len(verts) - 1)

    grid_outer.append(row)

# Apex fan faces
for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([apex_idx, grid_outer[0][j_next], grid_outer[0][j]])

# Outer shell body quad grid
for i in range(len(grid_outer) - 1):
    r1 = grid_outer[i]
    r2 = grid_outer[i + 1]
    for j in range(n_phi):
        j_next = (j + 1) % n_phi
        faces.append([r1[j], r1[j_next], r2[j_next], r2[j]])

# --- 2. Inner Cavity Surface (Hollow Shell Chamber) ---
# Spirals backwards from base aperture lip (t = 1.0) deep up into shell interior (t = 0.20)
grid_inner = []
t_start = 1.0
t_end = 0.20

for i in range(n_inner):
    frac = i / (n_inner - 1)
    t = t_start - frac * (t_start - t_end)
    theta = t * theta_max

    t_shape = math.pow(t, 1.06)
    r_c = r_base * t_shape
    z_c = height * (1.0 - math.pow(t, 0.93))

    pitch = (height / num_turns) * (0.35 + 0.65 * math.pow(t, 0.35))
    # Wall thickness offset ratio (0.78 gives a realistic shell wall thickness)
    r_z = pitch * 0.54 * 0.78
    r_r = r_c * 0.54 * 0.78

    row = []
    for j in range(n_phi):
        phi = (j / n_phi) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        x_loc = r_r * cos_p
        z_loc = r_z * sin_p

        if cos_p < 0:
            x_loc *= (1.0 + 0.25 * cos_p)

        # Base flare matching outer lip geometry
        if t > 0.86:
            w = (t - 0.86) / 0.14
            flare = 1.0 + 0.25 * (w ** 2)
            x_loc *= flare
            z_loc *= flare
            if sin_p < 0 and cos_p > -0.2:
                z_loc -= 0.18 * (w ** 2) * abs(sin_p)

        x = (r_c + x_loc) * math.cos(theta)
        y = (r_c + x_loc) * math.sin(theta)
        z = z_c + z_loc

        verts.append((x, y, z))
        row.append(len(verts) - 1)

    grid_inner.append(row)

# Inner cavity quad faces (winding ordered so normals face interior cavity)
for i in range(len(grid_inner) - 1):
    r1 = grid_inner[i]
    r2 = grid_inner[i + 1]
    for j in range(n_phi):
        j_next = (j + 1) % n_phi
        faces.append([r1[j], r2[j], r2[j_next], r1[j_next]])

# --- 3. Shell Aperture Lip Rim ---
outer_rim = grid_outer[-1]
inner_rim = grid_inner[0]

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([outer_rim[j], outer_rim[j_next], inner_rim[j_next], inner_rim[j]])

# --- 4. Deep Internal Apex Closure Cap ---
inner_deep_end = grid_inner[-1]
deep_cap_idx = len(verts)

end_v = [verts[idx] for idx in inner_deep_end]
center_x = sum(v[0] for v in end_v) / n_phi
center_y = sum(v[1] for v in end_v) / n_phi
center_z = sum(v[2] for v in end_v) / n_phi + 0.08
verts.append((center_x, center_y, center_z))

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([inner_deep_end[j], deep_cap_idx, inner_deep_end[j_next]])

# --- 5. Object & Mesh Setup ---
mesh = bpy.data.meshes.new("AugerShellMesh")
obj = bpy.data.objects.new("AugerShell", mesh)

bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

mesh.from_pydata(verts, [], faces)
mesh.update()

# Recalculate mesh normals
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Set smooth shading across polygons
for f in mesh.polygons:
    f.use_smooth = True

# Add Subdivision Surface Modifier for high quality organic curves
subsurf = obj.modifiers.new(name="Subsurface", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Center object and position for three-quarter presentation highlighting the hollow aperture mouth
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (math.radians(65), math.radians(-15), math.radians(35))
