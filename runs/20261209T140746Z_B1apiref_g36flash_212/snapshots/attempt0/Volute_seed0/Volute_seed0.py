import math
import bmesh
import mathutils
import bpy

# Clear default scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# Parametric spiral parameters for the Volute shell
U_TURNS = 4.15
U_MAX = U_TURNS * 2.0 * math.pi
N_U = 180
N_V = 48

def get_volute_vertex(u, v):
    t = u / U_MAX  # Normalized position along spiral (0 = apex, 1 = aperture lip)

    # Base spiral radius expansion (logarithmic growth)
    r_base = 0.032 * math.exp(3.55 * t)

    # Vertical path: low spire at top, dropping down to form the inflated body whorl
    z_center = 1.05 * math.pow(1.0 - t, 1.25) - 0.6 * math.pow(t, 1.4)

    # Whorl cross-section radii (inflated globular shape)
    rx = r_base * 0.78
    rz = r_base * 0.98

    # Aperture flare towards end of body whorl
    flare = 1.0
    if t > 0.78:
        lip_t = (t - 0.78) / 0.22
        flare = 1.0 + 0.15 * math.sin(lip_t * math.pi * 0.5)

    rx *= flare
    rz *= flare

    # 1. Shoulder crown nodes / knobs characteristic of Voluta shells
    knob_freq = 13.0
    v_shoulder_dist = abs(v - 1.15)
    knob_zone = math.exp(-((v_shoulder_dist / 0.42) ** 2))
    knob_height = 0.065 * (t**0.6) * knob_zone * (math.sin(u * knob_freq) ** 4)

    # 2. Radiating wavy stripes / growth ridges sculpted directly into geometry
    wave_freq = 68.0
    wave_zone = math.exp(-(((v - 0.85) / 1.1) ** 2))
    wave_height = 0.006 * (t**0.5) * wave_zone * math.sin(u * wave_freq + 2.8 * math.sin(v))

    total_mod = 1.0 + knob_height + wave_height

    local_x = rx * total_mod * math.cos(v)
    local_z = rz * total_mod * math.sin(v)

    # Siphonal canal notch extension at the base of the shell
    if t > 0.72:
        siphon_weight = math.exp(-(((v - 4.71) / 0.55) ** 2)) * ((t - 0.72) / 0.28)
        local_z -= 0.24 * r_base * siphon_weight
        local_x += 0.09 * r_base * siphon_weight

    # Flared outer aperture lip
    if t > 0.88:
        lip_factor = (t - 0.88) / 0.12
        if -0.4 < v < 1.7:
            lip_expand = 0.14 * r_base * math.sin(lip_factor * math.pi) * math.cos(v * 0.85)
            local_x += lip_expand

    cos_u = math.cos(u)
    sin_u = math.sin(u)

    r_total = r_base + local_x

    # Bound inner wall around central columella core
    columella_min = 0.038 + 0.085 * t
    if r_total < columella_min:
        r_total = columella_min + (r_total - columella_min) * 0.12

    x = r_total * cos_u
    y = r_total * sin_u
    z = z_center + local_z

    return x, y, z

# Create BMesh for procedural shell generation
bm = bmesh.new()

# Generate main shell surface grid
grid_verts = []
apex_x, apex_y, apex_z = get_volute_vertex(0.0, 0.0)
apex_vert = bm.verts.new((0.0, 0.0, apex_z + 0.015))

for i in range(N_U + 1):
    u = (i / N_U) * U_MAX
    row = []
    for j in range(N_V):
        v = (j / N_V) * 2.0 * math.pi
        pt = get_volute_vertex(u, v)
        v_mesh = bm.verts.new(pt)
        row.append(v_mesh)
    grid_verts.append(row)

# Cap apex with triangular fan
for j in range(N_V):
    j_next = (j + 1) % N_V
    bm.faces.new((apex_vert, grid_verts[0][j], grid_verts[0][j_next]))

# Connect quad mesh along spiral whorls
for i in range(N_U):
    for j in range(N_V):
        j_next = (j + 1) % N_V
        v00 = grid_verts[i][j]
        v10 = grid_verts[i + 1][j]
        v11 = grid_verts[i + 1][j_next]
        v01 = grid_verts[i][j_next]
        bm.faces.new((v00, v10, v11, v01))

# Generate central Columella pillar with diagonal plaits/folds inside aperture
N_COL_Z = 32
N_COL_THETA = 24
z_start = -0.62
z_end = 0.22

col_grid = []
for i in range(N_COL_Z + 1):
    tz = i / N_COL_Z
    z = z_start + tz * (z_end - z_start)
    r_spindle = 0.045 + 0.055 * (1.0 - tz)
    plait_strength = math.exp(-(((tz - 0.4) / 0.28) ** 2))

    row = []
    for j in range(N_COL_THETA):
        theta = (j / N_COL_THETA) * 2.0 * math.pi
        plait_angle = theta * 1.0 - z * 4.5
        plait_wave = max(0.0, math.sin(4.0 * plait_angle)) ** 2.5
        r_total = r_spindle + 0.022 * plait_strength * plait_wave

        cx = 0.03 * (1.0 - tz)
        cy = -0.02 * (1.0 - tz)

        x = cx + r_total * math.cos(theta)
        y = cy + r_total * math.sin(theta)

        v_mesh = bm.verts.new((x, y, z))
        row.append(v_mesh)
    col_grid.append(row)

# Cap columella base
bottom_cap_v = bm.verts.new((0.03, -0.02, z_start - 0.02))
for j in range(N_COL_THETA):
    j_next = (j + 1) % N_COL_THETA
    bm.faces.new((bottom_cap_v, col_grid[0][j_next], col_grid[0][j]))

# Connect columella quads
for i in range(N_COL_Z):
    for j in range(N_COL_THETA):
        j_next = (j + 1) % N_COL_THETA
        v00 = col_grid[i][j]
        v10 = col_grid[i + 1][j]
        v11 = col_grid[i + 1][j_next]
        v01 = col_grid[i][j_next]
        bm.faces.new((v00, v01, v11, v10))

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# Convert BMesh to Blender Object
mesh = bpy.data.meshes.new("VoluteShell_Mesh")
bm.to_mesh(mesh)
bm.free()

shell_obj = bpy.data.objects.new("VoluteShell", mesh)
bpy.context.collection.objects.link(shell_obj)

# Set active object for modifier application
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

# Add Solidify modifier to create hollow shell thickness and aperture rim
mod_solid = shell_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.016
mod_solid.offset = -1.0
mod_solid.use_rim = True

# Add Subdivision Surface modifier for smooth curved geometry
mod_subsurf = shell_obj.modifiers.new(name="Subdivision", type="SUBSURF")
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Apply modifiers
bpy.ops.object.modifier_apply(modifier="Solidify")
bpy.ops.object.modifier_apply(modifier="Subdivision")

# Enable smooth shading across all faces
bpy.ops.object.shade_smooth()

# Center object bounding box exactly at origin
bbox = [shell_obj.matrix_world @ mathutils.Vector(corner) for corner in shell_obj.bound_box]
min_b = mathutils.Vector((min(v[i] for v in bbox) for i in range(3)))
max_b = mathutils.Vector((max(v[i] for v in bbox) for i in range(3)))
center = (min_b + max_b) * 0.5

for v in shell_obj.data.vertices:
    v.co -= center

# Orient shell to showcase three-quarter perspective view of spire, body whorl, and columella aperture
shell_obj.rotation_euler = (math.radians(15), math.radians(-10), math.radians(-55))