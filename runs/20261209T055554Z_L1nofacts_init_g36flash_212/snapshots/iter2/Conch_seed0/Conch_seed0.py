import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)


# ------------------------------------------------------------------------------
# Conical Logarithmic Conch Shell Parametric Functions
# ------------------------------------------------------------------------------


def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def get_shell_point(u, v):
    """Computes 3D position and orientation vectors for shell surface at (u, v).

    u in [0, 1] goes from spire apex tip (0.0) to aperture rim (1.0). v in [0,
    2pi] goes around cross-section.
    """
    turns = 2.65
    theta_max = turns * 2.0 * math.pi
    theta = u * theta_max

    # 1. Logarithmic Spiral Path (Tight conical spire expanding into body whorl)
    alpha = 0.115
    E = math.exp(alpha * theta)

    R_apex = 0.065
    R_c = R_apex * E

    Z_top = 2.1
    K_spire = 2.15
    Z_c = Z_top - K_spire * R_c

    # Expand radius rapidly at body whorl (u > 0.55) for bulbous volume
    if u > 0.55:
        s_body = smoothstep((u - 0.55) / 0.45)
        R_c *= 1.0 + 0.42 * s_body
        Z_c -= 0.28 * s_body * (E / math.exp(alpha * theta_max))

    center_pos = Vector((R_c * math.cos(theta), R_c * math.sin(theta), Z_c))

    # Local orientation vectors
    rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0)).normalized()
    tangent_xy = Vector((-math.sin(theta), math.cos(theta), 0.0)).normalized()
    up_dir = Vector((0.0, 0.0, 1.0))

    # 2. Base Tube Cross-Section Radius (High ratio ensures overlapping spire whorls)
    r_tube = 0.68 * R_c

    # Inner side flattening for columella overlap
    r_shape = r_tube * (1.0 - 0.16 * math.cos(v))

    # 3. Spire Shoulder Spines & Knobs
    n_knobs = 8.0
    knob_wave = max(0.0, math.cos(n_knobs * theta)) ** 3.0
    shoulder_mask = max(0.0, math.cos(v - 0.32 * math.pi)) ** 3.5
    knob_h = 0.45 * r_tube * knob_wave * shoulder_mask * (0.25 + 0.75 * u)
    r_shape += knob_h

    # 4. Surface Wavy Ridges (Axial Ribs & Spiral Cords)
    cords = 1.0 + 0.035 * math.cos(18.0 * v) + 0.018 * math.cos(36.0 * v)
    axial_ribs = 0.025 * math.sin(11.0 * theta + 2.0 * v)
    r_shape *= cords + axial_ribs

    # 5. Broad Flared Outer Lip (Conch Wing)
    if u > 0.62:
        s_lip = smoothstep((u - 0.62) / 0.38)

        # Broad outward flared wing
        lip_mask = max(0.0, math.cos((v - 0.1 * math.pi) / 1.3)) ** 1.4
        lip_flare = s_lip * r_tube * 1.7 * lip_mask

        # Upper wing extension reaching upward toward spire
        shoulder_lip_mask = max(0.0, math.cos(v - 0.45 * math.pi)) ** 2.2
        shoulder_lip_flare = s_lip * r_tube * 1.2 * shoulder_lip_mask

        r_shape += lip_flare + shoulder_lip_flare

    # Cross-section radial displacement
    cos_v = math.cos(v)
    sin_v = math.sin(v)
    disp = r_shape * (cos_v * rad_dir + sin_v * up_dir)

    # 6. Siphonal Canal Extension at Base
    if u > 0.72:
        s_canal = smoothstep((u - 0.72) / 0.28)
        canal_mask = max(0.0, math.cos(v - 1.45 * math.pi)) ** 2.5
        canal_disp = s_canal * canal_mask * (0.30 * R_c * rad_dir - 0.78 * r_tube * up_dir)
        disp += canal_disp

    final_pos = center_pos + disp
    return final_pos, rad_dir, tangent_xy, up_dir


# ------------------------------------------------------------------------------
# BMesh Generation
# ------------------------------------------------------------------------------

N_u = 180  # Grid resolution along spiral length
N_v = 48  # Resolution around tube cross-section

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Apex tip vertex
apex_pos, _, _, _ = get_shell_point(0.0, 0.0)
apex_vert = bm.verts.new(apex_pos)

# Shell surface grid
grid = []
for i in range(1, N_u):
    u = i / (N_u - 1)
    row = []
    for j in range(N_v):
        v = (j / N_v) * 2.0 * math.pi
        pos, _, _, _ = get_shell_point(u, v)
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect apex triangle fan
for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect main quad mesh
for i in range(len(grid) - 1):
    for j in range(N_v):
        j_next = (j + 1) % N_v
        v1 = grid[i][j]
        v2 = grid[i][j_next]
        v3 = grid[i + 1][j_next]
        v4 = grid[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

# ------------------------------------------------------------------------------
# Hollow Aperture Opening & Thickened Flared Lip
# ------------------------------------------------------------------------------

last_row = grid[-1]
u_end = 1.0

# 1st Inset: Thickened outer lip rim
rim_row = []
for j in range(N_v):
    v = (j / N_v) * 2.0 * math.pi
    pos, rad_dir, tangent_xy, up_dir = get_shell_point(u_end, v)
    inward = -(pos - Vector((0, 0, pos.z))).normalized()
    into_shell = -tangent_xy

    rim_pos = pos + 0.032 * into_shell + 0.028 * inward
    rim_vert = bm.verts.new(rim_pos)
    rim_row.append(rim_vert)

for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((last_row[j], last_row[j_next], rim_row[j_next], rim_row[j]))

# 2nd Inset: Deep interior throat cavity
throat_row = []
for j in range(N_v):
    v = (j / N_v) * 2.0 * math.pi
    pos, rad_dir, tangent_xy, up_dir = get_shell_point(u_end, v)
    inward = -(pos - Vector((0, 0, pos.z))).normalized()
    into_shell = -tangent_xy

    throat_pos = pos + 0.30 * into_shell + 0.14 * inward
    throat_vert = bm.verts.new(throat_pos)
    throat_row.append(throat_vert)

for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((rim_row[j], rim_row[j_next], throat_row[j_next], throat_row[j]))

# Seal interior cavity bottom (columella interior)
throat_center_pos = get_shell_point(0.82, 0.0)[0] - Vector((0, 0, 0.15))
throat_center_vert = bm.verts.new(throat_center_pos)

for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((throat_center_vert, throat_row[j], throat_row[j_next]))

# Set smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# Mesh Processing & Modifiers
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

# Recalculate consistent outward normals
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

# Center geometry origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Subdivision Surface Modifier for smooth organic curvature
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Set classic 3/4 perspective view showing spire, body whorl, flared lip, and aperture
obj.rotation_euler = (math.radians(18), math.radians(-24), math.radians(62))