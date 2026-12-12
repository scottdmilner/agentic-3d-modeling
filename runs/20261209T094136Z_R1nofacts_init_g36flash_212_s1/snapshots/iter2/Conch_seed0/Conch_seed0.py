import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Helicospiral Shell Surface Calculation
# ------------------------------------------------------------------------------

def get_conch_point(u, v):
    """Calculates 3D vertex position for parameter u in [0, 1] along spiral
    and v in [0, 2*pi] around cross-section. Recreates iconic Queen Conch form:
    compact tapering spire with sharp shoulder spikes, bulbous body whorl,
    broad flared outer lip wing with smooth lip roll, stromboid notch, and curved siphonal canal.
    """
    u = max(0.0, min(1.0, u))
    turns = 4.0
    theta = u * turns * 2.0 * math.pi

    # Helical central axis trajectory (compact conical spire tapering to apex)
    z_center = 1.35 * math.pow(1.0 - u, 0.90) - 0.25 * u
    r_center = 0.48 * math.pow(u, 1.30)

    cx = r_center * math.cos(theta)
    cy = r_center * math.sin(theta)
    cz = z_center

    # Tube cross-section base radius (strictly 0 at apex u=0)
    r_tube = 0.32 * math.pow(u, 1.10)

    # Stable local frame anchored to central axis
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    rad_dir = Vector((cos_t, sin_t, 0.0))

    # Derivative estimates for tangent
    dz_du = -1.35 * 0.90 * math.pow(max(1.0 - u, 1e-4), -0.10) - 0.25
    dr_du = 0.48 * 1.30 * math.pow(max(u, 1e-4), 0.30)

    tx = dr_du * cos_t - r_center * sin_t * turns * 2.0 * math.pi
    ty = dr_du * sin_t + r_center * cos_t * turns * 2.0 * math.pi
    tz = dz_du

    tangent = Vector((tx, ty, tz)).normalized()

    # Stable normal orthogonal to tangent
    normal = (rad_dir - rad_dir.dot(tangent) * tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    cos_v = math.cos(v)
    sin_v = math.sin(v)

    # Smooth blending factor to ensure pristine conical apex without squiggles (u < 0.15)
    apex_blend = math.pow(min(1.0, u / 0.15), 2.0)

    # Base section asymmetry: flattened on columella side, rounded on outer side
    r_section = r_tube * (1.0 + apex_blend * (0.16 * cos_v - 0.10 * sin_v))

    # --- 1. Shoulder Spines / Knobs ---
    v_shoulder = math.pi * 0.30
    v_diff_s = math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder))
    shoulder_mask = math.exp(-((v_diff_s / 0.28) ** 2))

    spike_freq = 6.0
    spike_signal = math.pow(max(0.0, math.sin(spike_freq * theta - 0.15)), 3.5)
    spike_height = 0.48 * r_tube * spike_signal * shoulder_mask * apex_blend

    # --- 2. Surface Wavy Ridges (Spiral Cords & Axial Growth Ribs) ---
    spiral_cords = 0.035 * math.sin(24.0 * v) + 0.015 * math.sin(48.0 * v)
    axial_ribs = 0.025 * math.sin(14.0 * theta)

    r_total = r_section * (1.0 + apex_blend * (spiral_cords + axial_ribs)) + spike_height

    # Radial displacement in local profile plane
    disp = r_total * (cos_v * normal + sin_v * binormal)

    # --- 3. Broad Flared Wing & Curved Outer Lip ---
    if u > 0.60:
        u_flare = (u - 0.60) / 0.40

        v_lip_center = 0.15 * math.pi
        v_diff_l = math.atan2(math.sin(v - v_lip_center), math.cos(v - v_lip_center))
        lip_mask = math.exp(-((v_diff_l / 1.10) ** 2))

        # Flared wing extension with smooth arching contour
        flare_factor = math.pow(math.sin(u_flare * math.pi * 0.85), 1.4)
        flare_mag = flare_factor * r_tube * 3.1 * lip_mask

        # Curved lip roll along the outer margin for realistic rounded edge curvature
        lip_roll = 0.14 * r_tube * math.sin(u_flare * math.pi) * math.cos(v_diff_l * 1.4)

        wing_dir = (normal * 0.75 - tangent * 0.50 + binormal * 0.30).normalized()

        # Stromboid notch near lower edge of flared outer lip
        v_notch_diff = math.atan2(math.sin(v - (-0.30 * math.pi)), math.cos(v - (-0.30 * math.pi)))
        notch_mask = math.exp(-((v_notch_diff / 0.35) ** 2)) * math.exp(-(((u_flare - 0.70) / 0.20) ** 2))
        notch_depth = 0.42 * flare_mag * notch_mask

        disp += wing_dir * (flare_mag - notch_depth) + normal * lip_roll

    # --- 4. Siphonal Canal Base Curve ---
    if u > 0.80:
        u_canal = (u - 0.80) / 0.20
        v_canal_diff = math.atan2(math.sin(v - (1.45 * math.pi)), math.cos(v - (1.45 * math.pi)))
        canal_mask = math.exp(-((v_canal_diff / 0.70) ** 2))
        canal_bend = Vector((0.14 * (u_canal ** 1.8), -0.05 * (u_canal ** 1.8), -0.35 * (u_canal ** 1.8)))
        disp += canal_bend * canal_mask

    return Vector((cx, cy, cz)) + disp

# ------------------------------------------------------------------------------
# Mesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Resolution along spiral
Nv = 48   # Resolution around cross-section

# Clean conical apex tip vertex
p0 = get_conch_point(0.0, 0.0)
apex_vert = bm.verts.new(p0)

grid = []
for i in range(1, Nt):
    u = i / (Nt - 1)
    row = []
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        pos = get_conch_point(u, v)
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect apex triangle fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect main quad mesh
for i in range(len(grid) - 1):
    for j in range(Nv):
        j_next = (j + 1) % Nv
        v1 = grid[i][j]
        v2 = grid[i][j_next]
        v3 = grid[i + 1][j_next]
        v4 = grid[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(mesh)
bm.free()

# Make normals consistent and set smooth shading
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in mesh.polygons:
    poly.use_smooth = True

# Center object geometry
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Modifiers for physical shell wall thickness and smooth organic curvature
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.032
mod_solid.offset = -0.2
mod_solid.use_rim = True
mod_solid.use_even_offset = True

mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position in a clear three-quarter perspective view
obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))
