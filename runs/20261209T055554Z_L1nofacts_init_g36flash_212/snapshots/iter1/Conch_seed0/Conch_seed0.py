import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Logarithmic Conch Shell Parametric Functions
# ------------------------------------------------------------------------------

def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

N_theta = 160  # Resolution along spiral length
N_v = 44       # Resolution around cross-section
turns = 2.6
theta_max = turns * 2.0 * math.pi
k_growth = 0.145  # Exponential growth factor for logarithmic shell

def get_shell_point(t, v):
    """
    Computes 3D position and orientation vectors for shell surface at (t, v).
    t in [0, 1] goes from spire apex to siphonal canal base.
    v in [0, 2pi] goes around the tube cross-section.
    """
    theta = t * theta_max
    
    # 1. Logarithmic Spiral Path (Central axis of whorls)
    exp_factor = math.exp(k_growth * theta)
    R_center = 0.055 * exp_factor
    Z_center = 0.85 - 0.14 * (exp_factor - 1.0)
    
    cx = R_center * math.cos(theta)
    cy = R_center * math.sin(theta)
    cz = Z_center
    
    # Flare central axis outward near the body whorl for conch proportion
    if t > 0.70:
        s_flare = smoothstep((t - 0.70) / 0.30)
        cx += 0.22 * R_center * math.cos(theta) * s_flare
        cy += 0.22 * R_center * math.sin(theta) * s_flare
        cz -= 0.12 * R_center * s_flare

    center_pos = Vector((cx, cy, cz))
    
    # 2. Local Frame Construction
    rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0)).normalized()
    tangent = Vector((-math.sin(theta), math.cos(theta), -0.22)).normalized()
    binormal = tangent.cross(rad_dir).normalized()
    
    # 3. Whorl Overlap & Tube Sizing
    # Tube radius ratio ~0.58 ensures adjacent coils overlap to form a solid body whorl
    r_tube = 0.58 * R_center
    
    # Base elliptical cross-section (flattened on inner side near columella)
    r_shape = r_tube * (1.0 - 0.12 * math.cos(v))
    
    # 4. Prominent Shoulder Knobs / Spines along spire and body whorl
    knob_count = 8.0
    knob_signal = max(0.0, math.cos(knob_count * theta)) ** 3.0
    shoulder_mask = max(0.0, math.cos(v - 0.28 * math.pi)) ** 3.5
    knob_height = 0.45 * r_tube * knob_signal * shoulder_mask * (0.3 + 0.7 * t)
    r_shape += knob_height
    
    # 5. Surface Wavy Ridges (Axial & Spiral Cords)
    cords = 1.0 + 0.038 * math.cos(14.0 * v) + 0.02 * math.cos(28.0 * v) + 0.025 * math.sin(9.0 * theta + v)
    r_shape *= cords
    
    # 6. Wide Flared Outer Lip (Aperture region)
    if t > 0.65:
        s_lip = smoothstep((t - 0.65) / 0.35)
        # Broad outward flared wing of the outer lip
        lip_mask = max(0.0, math.cos(v - 0.12 * math.pi)) ** 1.2
        lip_flare = s_lip * r_tube * 1.45 * lip_mask
        
        # Upper shoulder expansion
        shoulder_lip_mask = max(0.0, math.cos(v - 0.42 * math.pi)) ** 2.0
        shoulder_lip_flare = s_lip * r_tube * 0.8 * shoulder_lip_mask
        
        r_shape += lip_flare + shoulder_lip_flare

    # Cross-section displacement vector
    cos_v = math.cos(v)
    sin_v = math.sin(v)
    disp = r_shape * (cos_v * rad_dir + sin_v * binormal)
    
    # 7. Siphonal Canal Extension at Base
    if t > 0.75:
        s_canal = smoothstep((t - 0.75) / 0.25)
        canal_mask = max(0.0, math.cos(v - 1.48 * math.pi)) ** 2.2
        
        disp += s_canal * canal_mask * Vector((
            0.15 * R_center * math.cos(theta),
            0.15 * R_center * math.sin(theta),
            -0.75 * r_tube
        ))

    final_pos = center_pos + disp
    return final_pos, tangent, rad_dir, binormal

# ------------------------------------------------------------------------------
# BMesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Apex closed tip vertex
apex_pos, _, _, _ = get_shell_point(0.0, 0.0)
apex_vert = bm.verts.new(apex_pos)

# Shell surface grid
grid = []
for i in range(1, N_theta):
    t = i / (N_theta - 1)
    row = []
    for j in range(N_v):
        v = (j / N_v) * 2.0 * math.pi
        pos, _, _, _ = get_shell_point(t, v)
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect apex triangle fan
for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect tube quad mesh
for i in range(len(grid) - 1):
    for j in range(N_v):
        j_next = (j + 1) % N_v
        v1 = grid[i][j]
        v2 = grid[i][j_next]
        v3 = grid[i + 1][j_next]
        v4 = grid[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

# ------------------------------------------------------------------------------
# Aperture Mouth Cavity & Thickened Lip Rim
# ------------------------------------------------------------------------------

last_row = grid[-1]
t_end = 1.0

# 1st Inset Ring: Thickened outer lip rim
rim_row = []
for j in range(N_v):
    v = (j / N_v) * 2.0 * math.pi
    pos, tangent, rad_dir, binormal = get_shell_point(t_end, v)
    radial_out = (pos - Vector((0, 0, pos.z))).normalized()
    inset_pos = pos - 0.035 * tangent - 0.06 * radial_out
    rim_vert = bm.verts.new(inset_pos)
    rim_row.append(rim_vert)

for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((last_row[j], last_row[j_next], rim_row[j_next], rim_row[j]))

# 2nd Inset Ring: Inner cavity wall going into the body whorl
cavity_row = []
for j in range(N_v):
    v = (j / N_v) * 2.0 * math.pi
    pos, tangent, rad_dir, binormal = get_shell_point(t_end, v)
    radial_out = (pos - Vector((0, 0, pos.z))).normalized()
    cavity_pos = pos - 0.26 * tangent - 0.18 * radial_out
    cavity_vert = bm.verts.new(cavity_pos)
    cavity_row.append(cavity_vert)

for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((rim_row[j], rim_row[j_next], cavity_row[j_next], cavity_row[j]))

# Interior cavity center cap
cavity_center_pos = get_shell_point(0.85, 0.0)[0] - Vector((0, 0, 0.12))
cavity_center_vert = bm.verts.new(cavity_center_pos)
for j in range(N_v):
    j_next = (j + 1) % N_v
    bm.faces.new((cavity_center_vert, cavity_row[j], cavity_row[j_next]))

# Set smooth shading across faces
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# Normals & Modifiers
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

# Center geometry origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Solidify for shell wall thickness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.02
mod_solid.offset = -0.5
mod_solid.use_rim = True

# Add Subdivision Surface for smooth organic curvature
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Set standard 3/4 perspective view orientation
obj.rotation_euler = (math.radians(22), math.radians(-32), math.radians(48))