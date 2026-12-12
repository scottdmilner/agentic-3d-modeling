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
n_theta = 400  # Steps along spiral length
n_phi = 32     # Steps around whorl cross-section
height = 9.0
r_base = 1.15

verts = []
faces = []

# 1. Apex vertex (protoconch tip)
verts.append((0.0, 0.0, height))

grid_idx = []

# 2. Parametric spiral grid generation
for i in range(1, n_theta):
    t = i / (n_theta - 1)  # Parameter from 0 (apex) to 1 (base)
    theta = t * theta_max

    # Non-linear growth profile for slender shell taper
    t_shape = math.pow(t, 1.06)
    r_c = r_base * t_shape
    z_c = height * (1.0 - math.pow(t, 0.93))

    # Whorl cross-section radii based on spiral pitch
    pitch = (height / num_turns) * (0.35 + 0.65 * math.pow(t, 0.35))
    r_z = pitch * 0.53
    r_r = r_c * 0.56

    row = []
    for j in range(n_phi):
        phi = (j / n_phi) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        x_loc = r_r * cos_p
        z_loc = r_z * sin_p

        # Geometric surface details:
        # A. Subsutural groove (characteristic band near top of each whorl)
        d_sub = -0.16 * math.exp(-((phi - 0.78) ** 2) / 0.09) * r_r

        # B. Wavy axial growth ribs
        rib_phase = 18.0 * theta + 1.8 * sin_p
        rib_mask = max(0.0, math.cos(phi - 0.25)) ** 1.3
        d_rib = 0.075 * r_r * math.sin(rib_phase) * rib_mask

        # C. Fine spiral striae / parallel ridges
        d_ridge = 0.02 * r_r * math.cos(10.0 * phi)

        dr = d_sub + d_rib + d_ridge
        x_loc += dr * cos_p
        z_loc += dr * sin_p

        # Aperture flaring, columellar wall flattening, and siphonal notch near base
        if t > 0.80:
            w = (t - 0.80) / 0.20
            w_sq = w * w

            # Outer lip flaring (labrum)
            if cos_p > -0.3:
                flare = 1.0 + 0.38 * w_sq * (cos_p + 0.3)
                x_loc *= flare

            # Siphonal canal notch at lower anterior end
            if sin_p < 0:
                siph_factor = math.pow(abs(sin_p), 1.4) * w_sq
                z_loc -= 0.32 * pitch * siph_factor
                x_loc *= (1.0 - 0.12 * siph_factor)

            # Columellar wall flattening on inner axis
            if cos_p < -0.2:
                col_factor = abs(cos_p + 0.2) * w
                x_loc *= (1.0 - 0.25 * col_factor)

        # World coordinates (spiral transformation)
        x = (r_c + x_loc) * math.cos(theta)
        y = (r_c + x_loc) * math.sin(theta)
        z = z_c + z_loc

        verts.append((x, y, z))
        row.append(len(verts) - 1)

    grid_idx.append(row)

# 3. Build outer shell surface faces
# Apex tip fan
for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([0, grid_idx[0][j_next], grid_idx[0][j]])

# Main spire body quad grid
for i in range(len(grid_idx) - 1):
    r1 = grid_idx[i]
    r2 = grid_idx[i + 1]
    for j in range(n_phi):
        j_next = (j + 1) % n_phi
        faces.append([r1[j], r1[j_next], r2[j_next], r2[j]])

# 4. Hollow Aperture & Deep Columellar Cavity Construction
last_row = grid_idx[-1]

# Local frame at spiral termination
theta_end = theta_max
t_dir_x = -math.sin(theta_end)
t_dir_y = math.cos(theta_end)
t_dir_z = -0.25
t_len = math.sqrt(t_dir_x**2 + t_dir_y**2 + t_dir_z**2)
tx, ty, tz = t_dir_x / t_len, t_dir_y / t_len, t_dir_z / t_len

last_r_c = r_base * math.pow(1.0, 1.06)
c_x = last_r_c * math.cos(theta_end)
c_y = last_r_c * math.sin(theta_end)
c_z = height * (1.0 - math.pow(1.0, 0.93))
last_pitch = (height / num_turns) * (0.35 + 0.65)

# Ring A: Thickened outer lip / rim
rim_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    vx, vy, vz = v[0] - c_x, v[1] - c_y, v[2] - c_z
    inset = 0.12
    rx = v[0] - inset * vx - 0.05 * tx * last_pitch
    ry = v[1] - inset * vy - 0.05 * ty * last_pitch
    rz = v[2] - inset * vz - 0.05 * tz * last_pitch
    verts.append((rx, ry, rz))
    rim_idx.append(len(verts) - 1)

# Ring B: Interior cavity wall 1 (receding into the shell)
in1_idx = []
for j in range(n_phi):
    rv = verts[rim_idx[j]]
    depth1 = 0.45 * last_pitch
    ix = rv[0] - tx * depth1 - 0.08 * (rv[0] - c_x)
    iy = rv[1] - ty * depth1 - 0.08 * (rv[1] - c_y)
    iz = rv[2] - tz * depth1 - 0.08 * (rv[2] - c_z)
    verts.append((ix, iy, iz))
    in1_idx.append(len(verts) - 1)

# Ring C: Interior cavity wall 2 (wrapping around columella)
in2_idx = []
for j in range(n_phi):
    iv = verts[in1_idx[j]]
    depth2 = 0.9 * last_pitch
    ix = iv[0] * 0.55 - tx * depth2 * 0.5
    iy = iv[1] * 0.55 - ty * depth2 * 0.5
    iz = iv[2] + depth2 * 0.6
    verts.append((ix, iy, iz))
    in2_idx.append(len(verts) - 1)

# Ring D: Deep cavity apex cap
in3_idx = []
for j in range(n_phi):
    iv = verts[in2_idx[j]]
    ix = iv[0] * 0.25
    iy = iv[1] * 0.25
    iz = iv[2] + 0.8 * last_pitch
    verts.append((ix, iy, iz))
    in3_idx.append(len(verts) - 1)

deep_cap_idx = len(verts)
verts.append((0.0, 0.0, c_z + 2.2 * last_pitch))

# Faces for hollow interior aperture
for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([last_row[j], last_row[j_next], rim_idx[j_next], rim_idx[j]])
    faces.append([rim_idx[j], rim_idx[j_next], in1_idx[j_next], in1_idx[j]])
    faces.append([in1_idx[j], in1_idx[j_next], in2_idx[j_next], in2_idx[j]])
    faces.append([in2_idx[j], in2_idx[j_next], in3_idx[j_next], in3_idx[j]])
    faces.append([in3_idx[j], in3_idx[j_next], deep_cap_idx])

# 5. Create Object and Mesh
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

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier
subsurf = obj.modifiers.new(name="Subsurface", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Center object at origin and apply three-quarter presentation tilt
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (math.radians(15), math.radians(-10), math.radians(35))
