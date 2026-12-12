import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Logarithmic Helicospiral Math for Conch Shell
# ------------------------------------------------------------------------------

def shell_path(u):
    """Calculates the central spiral axis position and angle for parameter u in [0, 1]."""
    turns = 4.3
    theta = u * turns * 2.0 * math.pi

    # Height profile: apex at top (u=0), descending to base of main body whorl (u=1)
    z = 1.15 * (1.0 - (u ** 0.75))

    # Radial expansion of spiral center from Z-axis
    r_center = 0.015 + 0.46 * (u ** 1.4)

    x = r_center * math.cos(theta)
    y = r_center * math.sin(theta)

    return Vector((x, y, z)), theta

def get_frame(u, du=1e-4):
    """Computes local coordinate frame (Tangent, Normal, Binormal) along spiral path."""
    u_prev = max(0.0, u - du)
    u_next = min(1.0, u + du)
    p_prev, _ = shell_path(u_prev)
    p_next, _ = shell_path(u_next)

    p0, theta = shell_path(u)

    T = p_next - p_prev
    if T.length_squared < 1e-10:
        T = Vector((0, 0, -1))
    else:
        T = T.normalized()

    # Radial outward vector from central axis
    radial = Vector((math.cos(theta), math.sin(theta), 0.0))

    # Normal orthogonal to Tangent pointing outward
    N = radial - radial.dot(T) * T
    if N.length_squared < 1e-10:
        N = Vector((1, 0, 0))
    else:
        N = N.normalized()

    # Binormal vector completing right-hand coordinate system
    B = T.cross(N).normalized()

    return p0, T, N, B, theta

def cross_section_radius(u, v, theta):
    """Computes cross-sectional radius with spiral cords, shoulder spines, and flared aperture."""
    # Base tube radius expanding logarithmically towards main body whorl
    r_tube = 0.012 + 0.35 * (u ** 1.35)

    # 1. Base cross-section shape (slightly flattened along inner wall near columella)
    inner_flattening = 1.0 - 0.25 * (0.5 + 0.5 * math.cos(v - math.pi)) ** 2
    r = r_tube * inner_flattening

    # 2. Wavy spiral ridges (cords running continuously around the whorls)
    spiral_cords = 1.0 + 0.038 * math.sin(14 * v) + 0.018 * math.cos(28 * v)
    r *= spiral_cords

    # 3. Fine longitudinal growth lines / ribs along the shell body
    growth_ribs = 1.0 + 0.016 * math.sin(48 * theta)
    r *= growth_ribs

    # 4. Prominent shoulder spines / nodal bumps (characteristic of conch spire & whorls)
    n_spines = 7.0
    spine_phase = math.cos(n_spines * theta)
    spine_signal = max(0.0, spine_phase) ** 3.5  # Sharp conical spine shape

    # Spines located along upper shoulder (v around 0.38 * pi)
    v_shoulder = 0.38 * math.pi
    shoulder_gaussian = math.exp(-(((v - v_shoulder) / 0.32) ** 2))

    # Spines active along spire and upper body whorl
    spine_weight = math.sin(min(1.0, u / 0.88) * math.pi) ** 0.7
    spine_height = 0.52 * r_tube * spine_signal * shoulder_gaussian * spine_weight
    r += spine_height

    # Secondary row of smaller body nodes on lower whorl
    v_lower_knob = -0.05 * math.pi
    lower_gaussian = math.exp(-(((v - v_lower_knob) / 0.25) ** 2))
    lower_signal = max(0.0, math.cos(n_spines * theta - 0.6)) ** 4.0
    r += 0.18 * r_tube * lower_signal * lower_gaussian * spine_weight

    # 5. Broad flared aperture outer lip (dramatic expansion on final whorl)
    if u > 0.62:
        u_flare = ((u - 0.62) / 0.38) ** 1.6
        v_lip = 0.05 * math.pi
        lip_gaussian = math.exp(-(((v - v_lip) / 0.65) ** 2))
        r += 0.95 * r_tube * u_flare * lip_gaussian

    # 6. Siphonal Canal extension spout at base
    if u > 0.75:
        u_canal = ((u - 0.75) / 0.25) ** 1.8
        v_canal = -0.45 * math.pi
        canal_gaussian = math.exp(-(((v - v_canal) / 0.38) ** 2))
        r += 0.45 * r_tube * u_canal * canal_gaussian

    return r

# ------------------------------------------------------------------------------
# Mesh Generation via BMesh
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 200  # Steps along spiral length
Nv = 48   # Steps around cross-section

# Apex tip vertex
p0_apex, _, _, _, _ = get_frame(0.0)
apex_vert = bm.verts.new(p0_apex)

grid = []
for i in range(1, Nt):
    u = i / (Nt - 1)
    p0, T, N, B, theta = get_frame(u)

    # Curve siphonal canal tip downward and forward near the base
    if u > 0.78:
        u_c = (u - 0.78) / 0.22
        p0 = p0 + Vector((0.08 * (u_c ** 2), -0.04 * u_c, -0.18 * (u_c ** 1.4)))

    row = []
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        r = cross_section_radius(u, v, theta)

        # Coordinate offset in local Normal-Binormal cross-sectional plane
        offset = r * (math.cos(v) * N + math.sin(v) * B)
        pos = p0 + offset

        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect conical apex tip with triangle fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect continuous spiral tube quad mesh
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

# ------------------------------------------------------------------------------
# Mesh Cleanup, Normals & Modifiers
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

# Center geometry to origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Solidify modifier to give realistic shell wall thickness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.016
mod_solid.offset = -1.0
mod_solid.use_rim = True

# Add Subdivision Surface modifier for smooth organic curvature and spine contours
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Orient object in classic 3/4 perspective view showing spire, body whorl, and flared aperture
obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))
