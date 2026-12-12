import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Helicospiral Math & Framing for Conch Shell
# ------------------------------------------------------------------------------

def shell_center_and_tangent(u):
    """
    Calculates central helicospiral axis position and analytical tangent vector.
    Parameters are smoothly regularized near u=0 to ensure a perfectly smooth cone spire.
    """
    turns = 4.8
    theta = u * turns * 2.0 * math.pi

    # Height profile: spire apex at u=0, descending linearly to base
    z_top = 1.20
    h = 1.35
    z = z_top - h * u

    # Radial distance of spiral center from Z-axis
    r_max = 0.45
    r_center = r_max * (u ** 1.05)

    x = r_center * math.cos(theta)
    y = r_center * math.sin(theta)

    # Analytical derivatives w.r.t parameter u for clean continuous framing
    dr_du = r_max * 1.05 * (u ** 0.05) if u > 1e-6 else 0.0
    dz_du = -h
    dtheta_du = turns * 2.0 * math.pi

    dx_du = dr_du * math.cos(theta) - r_center * dtheta_du * math.sin(theta)
    dy_du = dr_du * math.sin(theta) + r_center * dtheta_du * math.cos(theta)

    T = Vector((dx_du, dy_du, dz_du))
    if T.length_squared < 1e-10:
        T = Vector((0.0, 0.0, -1.0))
    else:
        T = T.normalized()

    return Vector((x, y, z)), T, theta

def get_frame(u):
    """Computes stable, non-twisting local coordinate frame (Tangent, Normal, Binormal)."""
    p0, T, theta = shell_center_and_tangent(u)

    # Outward radial direction relative to central Z axis
    radial = Vector((math.cos(theta), math.sin(theta), 0.0))

    # Normal orthogonal to Tangent pointing outward
    N = radial - radial.dot(T) * T
    if N.length_squared < 1e-8:
        N = Vector((math.cos(theta), math.sin(theta), 0.0))
    else:
        N = N.normalized()

    # Binormal completing right-handed local frame
    B = T.cross(N).normalized()

    return p0, T, N, B, theta

def cross_section_radius(u, v, theta):
    """
    Computes cross-sectional profile radius with:
    1. Overlapping whorl shape (d-shaped/asymmetric to prevent gaps between turns)
    2. Prominent wavy axial ridges & growth ribs
    3. Sharp conical shoulder spines along spire and body whorl
    4. Wide flared outer lip on final whorl
    """
    # Base tube radius expands generously to ensure adjacent whorls overlap tightly on the back
    r_tube = 0.38 * (u ** 1.05)

    # 1. Asymmetric cross-section: expanded upward & inward to weld seamlessly to upper whorl
    shape_mod = 1.0 + 0.15 * math.cos(v - 0.25 * math.pi) + 0.08 * math.sin(2.0 * v)
    r = r_tube * shape_mod

    # 2. Prominent wavy axial ridges (growth ribs across shell body)
    rib_freq = 32.0
    rib_amplitude = 0.055 * r_tube * (0.2 + 0.8 * u)
    rib_wave = math.cos(rib_freq * theta + 1.5 * math.sin(v))
    r += rib_amplitude * rib_wave

    # Fine spiral cords (concentric surface striations)
    cord_wave = math.sin(16.0 * v) + 0.5 * math.cos(32.0 * v)
    r += 0.02 * r_tube * cord_wave

    # 3. Prominent shoulder spines (conical knobs along spire & main body whorl)
    if u > 0.06:
        spine_freq = 7.0
        spine_phase = (math.cos(spine_freq * theta) + 1.0) * 0.5
        spine_signal = spine_phase ** 3.5  # Sharp conical peak

        v_shoulder = 0.28 * math.pi
        shoulder_mask = math.exp(-(((v - v_shoulder) / 0.32) ** 2))

        spine_weight = (u ** 0.75)
        r += 0.55 * r_tube * spine_signal * shoulder_mask * spine_weight

    # 4. Flared outer lip expansion on final body whorl
    if u > 0.65:
        u_lip = ((u - 0.65) / 0.35) ** 1.4
        v_lip = 0.32 * math.pi
        lip_gauss = math.exp(-(((v - v_lip) / 0.65) ** 2))
        r += 1.25 * r_tube * u_lip * lip_gauss

    return r

# ------------------------------------------------------------------------------
# BMesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 200  # Resolution along spiral length
Nv = 48   # Resolution around cross-section

# Apex tip vertex (u=0) - starts smooth sharp conical spire tip
p0_apex, _, _ = shell_center_and_tangent(0.0)
apex_vert = bm.verts.new(p0_apex)

grid = []
u_start = 0.008  # Small offset for clean apex point transition

for i in range(Nt):
    u = u_start + (1.0 - u_start) * (i / (Nt - 1))
    p0, T, N, B, theta = get_frame(u)

    # Curve siphonal canal spout downward and forward near the base
    if u > 0.82:
        u_c = (u - 0.82) / 0.18
        p0 += Vector((0.06 * (u_c ** 1.8), -0.05 * (u_c ** 1.8), -0.16 * (u_c ** 1.4)))

    row = []
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        r = cross_section_radius(u, v, theta)

        offset = r * (math.cos(v) * N + math.sin(v) * B)
        pos = p0 + offset

        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect conical apex tip with triangle fan for smooth cone tip
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect spiral body quads with solid overlapping whorl wall
for i in range(len(grid) - 1):
    u_mid = u_start + (1.0 - u_start) * ((i + 0.5) / (Nt - 1))
    for j in range(Nv):
        j_next = (j + 1) % Nv
        v_mid = ((j + 0.5) / Nv) * 2.0 * math.pi

        # Cut out ventral sector on main whorl to form wide open aperture
        is_aperture_opening = False
        if u_mid > 0.70:
            open_factor = (u_mid - 0.70) / 0.30
            v_center = 1.45 * math.pi
            v_half_width = (0.18 + 0.28 * open_factor) * math.pi
            if abs(v_mid - v_center) < v_half_width:
                is_aperture_opening = True

        if not is_aperture_opening:
            v1 = grid[i][j]
            v2 = grid[i][j_next]
            v3 = grid[i + 1][j_next]
            v4 = grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# Post-Processing, Modifiers & Orientation
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in mesh.polygons:
    poly.use_smooth = True

# Center geometry to local origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Solidify modifier gives double-walled shell thickness along flared lip & hollow interior
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.022
mod_solid.offset = -1.0
mod_solid.use_rim = True

# Subdivision Surface modifier for smooth organic curvature
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Orient in classic 3/4 perspective showing spire, flared lip, wavy ridges, and open aperture
obj.rotation_euler = (math.radians(30), math.radians(-20), math.radians(45))