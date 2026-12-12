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
    """Calculates central helicospiral axis position, analytical tangent, and angle for u in [0, 1]."""
    turns = 4.2
    theta = u * turns * 2.0 * math.pi

    # Height profile: spire apex at u=0, descending to base of main whorl at u=1
    z_top = 1.10
    h = 1.35
    z = z_top - h * (u ** 0.88)

    # Radial distance of spiral axis from Z-axis (starts strictly at 0 for a smooth apex)
    r_center = 0.42 * (u ** 1.30)

    x = r_center * math.cos(theta)
    y = r_center * math.sin(theta)

    # Analytical derivatives w.r.t parameter u for continuous smooth framing
    dr_du = 0.42 * 1.30 * (u ** 0.30) if u > 1e-5 else 0.0
    dz_du = -h * 0.88 * (u ** (-0.12)) if u > 1e-5 else -10.0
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
    """Computes local coordinate frame (Tangent, Normal, Binormal) along spiral path."""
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
    """Computes tube radius with shoulder spines, subtle organic ribs, and flared outer lip."""
    # Base tube radius expands smoothly from 0 at apex (u=0)
    r_tube = 0.32 * (u ** 1.25)

    # 1. Slightly oval cross-section shape
    r = r_tube * (1.0 + 0.12 * math.cos(v - 0.2 * math.pi))

    # 2. Subtle organic surface ribs (fine spiral cords & axial growth lines)
    spiral_cords = 1.0 + 0.010 * math.sin(16 * v) + 0.005 * math.cos(32 * v)
    r *= spiral_cords

    growth_lines = 1.0 + 0.008 * math.sin(42 * theta)
    r *= growth_lines

    # 3. Prominent shoulder spines (conical nodes along spire & upper body whorl)
    if u > 0.08:
        n_spines = 6.0
        spine_phase = math.cos(n_spines * theta)
        spine_signal = max(0.0, spine_phase) ** 3.5

        v_shoulder = 0.28 * math.pi
        shoulder_gauss = math.exp(-(((v - v_shoulder) / 0.35) ** 2))

        spine_weight = math.sin(min(1.0, u / 0.85) * math.pi) ** 0.6
        r += 0.45 * r_tube * spine_signal * shoulder_gauss * spine_weight

    # 4. Flared outer lip expansion on final body whorl
    if u > 0.65:
        u_lip = ((u - 0.65) / 0.35) ** 1.3
        v_lip = 0.65 * math.pi
        lip_gauss = math.exp(-(((v - v_lip) / 0.70) ** 2))
        r += 1.10 * r_tube * u_lip * lip_gauss

    return r

# ------------------------------------------------------------------------------
# BMesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Resolution along spiral length
Nv = 44   # Resolution around cross-section

# Apex tip vertex (u=0)
p0_apex, _, _ = shell_center_and_tangent(0.0)
apex_vert = bm.verts.new(p0_apex)

grid = []
for i in range(1, Nt):
    u = i / (Nt - 1)
    p0, T, N, B, theta = get_frame(u)

    # Curve siphonal canal spout downward and forward near the base
    if u > 0.80:
        u_c = (u - 0.80) / 0.20
        p0 += Vector((0.05 * (u_c ** 1.8), -0.04 * (u_c ** 1.8), -0.14 * (u_c ** 1.4)))

    row = []
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        r = cross_section_radius(u, v, theta)

        offset = r * (math.cos(v) * N + math.sin(v) * B)
        pos = p0 + offset

        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect conical apex tip with triangle fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect spiral body quads, leaving the ventral side open on the final whorl for the aperture
for i in range(len(grid) - 1):
    u_mid = (i + 1.5) / (Nt - 1)
    for j in range(Nv):
        j_next = (j + 1) % Nv
        v_mid = ((j + 0.5) / Nv) * 2.0 * math.pi

        # Cut out ventral sector on main whorl to create broad open aperture
        is_aperture_opening = False
        if u_mid > 0.68:
            open_factor = (u_mid - 0.68) / 0.32
            v_min = 1.35 * math.pi - 0.25 * math.pi * open_factor
            v_max = 1.65 * math.pi + 0.20 * math.pi * open_factor
            if v_min <= v_mid <= v_max:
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

# Solidify modifier gives shell wall thickness along flared lip & hollow interior
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.014
mod_solid.offset = -1.0
mod_solid.use_rim = True

# Subdivision Surface modifier for smooth organic curvature
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Orient in classic 3/4 perspective showing spire, flared lip, and open aperture
obj.rotation_euler = (math.radians(35), math.radians(-25), math.radians(50))