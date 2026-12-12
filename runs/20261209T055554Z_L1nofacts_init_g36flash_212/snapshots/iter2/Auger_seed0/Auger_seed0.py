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
n_theta = 360  # Steps along spiral length
n_phi = 32     # Steps around whorl cross-section
height = 9.5
r_base = 1.2

verts = []
faces = []

# 1. Apex vertex (protoconch tip)
verts.append((0.0, 0.0, height))

grid_idx = []

# 2. Parametric spiral grid generation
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
    r_r = r_c * 0.56

    # Aperture & siphonal canal modifications near base (t > 0.82)
    if t > 0.82:
        u = (t - 0.82) / 0.18
        # Siphonal canal downward extension and slight outward curve
        z_c -= 0.38 * math.pow(u, 1.6)
        r_c += 0.10 * math.pow(u, 1.4)

    row = []
    for j in range(n_phi):
        phi = (j / n_phi) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        x_loc = r_r * cos_p
        z_loc = r_z * sin_p

        # Inner columella flattening towards central Z-axis
        if cos_p < 0:
            x_loc *= (1.0 + 0.28 * cos_p)

        # Geometric surface details:
        # A. Subsutural groove (characteristic spiral band near top of each whorl)
        d_sub = -0.16 * math.exp(-((phi - 0.78) ** 2) / 0.09) * r_r

        # B. Wavy axial growth ribs (18 per turn)
        rib_phase = 18.0 * theta + 1.8 * sin_p
        rib_mask = max(0.0, math.cos(phi - 0.25)) ** 1.3
        d_rib = 0.075 * r_r * math.sin(rib_phase) * rib_mask

        # C. Fine spiral striae / parallel ridges
        d_ridge = 0.02 * r_r * math.cos(10.0 * phi)

        dr = d_sub + d_rib + d_ridge
        x_loc += dr * cos_p
        z_loc += dr * sin_p

        # Aperture outer lip flaring and siphonal canal notch shaping near base
        if t > 0.82:
            u = (t - 0.82) / 0.18
            # Outer lip flaring on positive X side (aperture labrum)
            if cos_p > -0.3:
                flare = 1.0 + 0.42 * (u ** 1.5) * math.pow(max(0.0, cos_p + 0.3), 1.2)
                x_loc *= flare
                z_loc *= flare
            # Siphonal notch formation at lowest extremity
            if t > 0.92:
                u_notch = (t - 0.92) / 0.08
                if sin_p < 0:
                    z_loc -= 0.22 * u_notch * abs(sin_p)
                if cos_p < 0:
                    x_loc += 0.12 * u_notch * abs(cos_p)  # Notch opening curve

        # World coordinates (spiral transformation)
        x = (r_c + x_loc) * math.cos(theta)
        y = (r_c + x_loc) * math.sin(theta)
        z = z_c + z_loc

        verts.append((x, y, z))
        row.append(len(verts) - 1)

    grid_idx.append(row)

# 3. Build faces for spire
# Apex fan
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

# 4. Deep hollow aperture cavity & columella interior wall
last_row = grid_idx[-1]

# Layer 1: Recess inward from aperture rim/lip
inner1_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    # Move inward towards center and slightly up into aperture
    x_in = v[0] * 0.75
    y_in = v[1] * 0.75
    z_in = v[2] + 0.35
    verts.append((x_in, y_in, z_in))
    inner1_idx.append(len(verts) - 1)

# Layer 2: Deeper cavity wall along internal columella
inner2_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    x_in = v[0] * 0.45
    y_in = v[1] * 0.45
    z_in = v[2] + 1.10
    verts.append((x_in, y_in, z_in))
    inner2_idx.append(len(verts) - 1)

# Layer 3: Deepest columella cavity apex inside shell spire
inner3_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    x_in = v[0] * 0.20
    y_in = v[1] * 0.20
    z_in = v[2] + 2.10
    verts.append((x_in, y_in, z_in))
    inner3_idx.append(len(verts) - 1)

columella_apex_idx = len(verts)
verts.append((0.0, 0.0, verts[last_row[0]][2] + 2.80))

# Connect aperture rim to inner cavity walls (quads)
for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([last_row[j], last_row[j_next], inner1_idx[j_next], inner1_idx[j]])

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([inner1_idx[j], inner1_idx[j_next], inner2_idx[j_next], inner2_idx[j]])

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([inner2_idx[j], inner2_idx[j_next], inner3_idx[j_next], inner3_idx[j]])

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([inner3_idx[j], inner3_idx[j_next], columella_apex_idx])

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

# Set smooth shading safely across Blender versions
try:
    mesh.shade_smooth()
except AttributeError:
    bpy.ops.object.shade_smooth()

# Add Subdivision Surface Modifier
subsurf = obj.modifiers.new(name="Subsurface", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position object centered at origin with three-quarter presentation tilt
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (math.radians(15), math.radians(-10), math.radians(35))
