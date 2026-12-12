import math
import bmesh
import bpy
import mathutils
import numpy as np

# 1. Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)


# 2. Cubic Hermite Spline for smooth profile curves
def spline_interp(x, control_points):
    n = len(control_points)
    if x <= control_points[0][0]:
        return control_points[0][1]
    if x >= control_points[-1][0]:
        return control_points[-1][1]

    m = [0.0] * n
    for i in range(n):
        if i == 0:
            m[i] = (control_points[1][1] - control_points[0][1]) / (
                control_points[1][0] - control_points[0][0]
            )
        elif i == n - 1:
            m[i] = (control_points[-1][1] - control_points[-2][1]) / (
                control_points[-1][0] - control_points[-2][0]
            )
        else:
            dx1 = control_points[i][0] - control_points[i - 1][0]
            dy1 = control_points[i][1] - control_points[i - 1][1]
            dx2 = control_points[i + 1][0] - control_points[i][0]
            dy2 = control_points[i + 1][1] - control_points[i][0]
            m[i] = 0.5 * (dy1 / dx1 + dy2 / dx2)

    for i in range(n - 1):
        x0, y0 = control_points[i]
        x1, y1 = control_points[i + 1]
        if x0 <= x <= x1:
            h = x1 - x0
            u = (x - x0) / h
            u2 = u * u
            u3 = u2 * u

            h00 = 2 * u3 - 3 * u2 + 1
            h10 = u3 - 2 * u2 + u
            h01 = -2 * u3 + 3 * u2
            h11 = u3 - u2

            return h00 * y0 + h10 * h * m[i] + h01 * y1 + h11 * h * m[i + 1]

    return control_points[-1][1]


# 3. Knife geometry profile control points (in meters)
spine_points = [
    (-0.130, 0.0070),  # Handle butt top
    (-0.090, 0.0130),  # Palm swell top
    (-0.040, 0.0120),  # Grip front top
    (-0.010, 0.0115),  # Seamless transition start
    (0.000, 0.0110),  # Blade base top
    (0.080, 0.0090),  # Mid blade spine
    (0.140, 0.0065),  # Blade spine taper
    (0.180, 0.0035),  # Spine slope to tip
    (0.205, 0.0015),  # Tip approach
    (0.210, 0.0010),  # Sharp tip
]

edge_points = [
    (-0.130, -0.0070),  # Handle butt bottom
    (-0.090, -0.0140),  # Palm swell bottom
    (-0.040, -0.0110),  # Finger choil dip
    (-0.015, -0.0180),  # Flare to heel
    (0.000, -0.0280),  # Heel drop (wide blade base)
    (0.070, -0.0270),  # Flat edge region
    (0.130, -0.0220),  # Belly curve start
    (0.170, -0.0130),  # Belly curve rise
    (0.198, -0.0040),  # Edge near tip
    (0.210, 0.0010),  # Tip apex (meets spine Z)
]

max_width_points = [
    (-0.130, 0.0055),  # Butt half-thickness
    (-0.090, 0.0080),  # Ergonomic palm swell half-thickness
    (-0.040, 0.0060),  # Grip front half-thickness
    (-0.010, 0.0035),  # Transition taper
    (0.000, 0.0014),  # Blade spine half-thickness (2.8mm total)
    (0.080, 0.0011),  # Mid blade spine
    (0.150, 0.0008),  # Forward blade spine
    (0.190, 0.0005),  # Tip spine
    (0.210, 0.0002),  # Tip apex
]


def handle_blade_blend(x):
    """Smoothstep factor morphing handle cross-section into blade cross-section."""
    if x <= -0.035:
        return 1.0
    elif x >= 0.015:
        return 0.0
    else:
        u = (x - (-0.035)) / (0.015 - (-0.035))
        return 1.0 - (u * u * (3.0 - 2.0 * u))


def y_handle_norm(t):
    """Rounded ergonomic oval cross-section for handle."""
    return math.sin(math.pi * t) ** 0.55


def y_blade_norm(t):
    """Sleek blade cross-section with rounded spine, flat face, and edge grind."""
    if t < 0.05:
        return math.sin((t / 0.05) * math.pi * 0.5)
    elif t < 0.55:
        return 1.0
    elif t < 0.94:
        u = (t - 0.55) / (0.94 - 0.55)
        return 1.0 - 0.88 * u
    else:
        u = (t - 0.94) / (1.0 - 0.94)
        return 0.12 * (1.0 - u)


# 4. Generate X slice coordinates with high density in key curvature zones
x_list = []
for x in np.linspace(-0.130, -0.040, 20):
    x_list.append(float(x))
for x in np.linspace(-0.038, 0.018, 25):
    x_list.append(float(x))
for x in np.linspace(0.020, 0.140, 20):
    x_list.append(float(x))
for x in np.linspace(0.142, 0.208, 25):
    x_list.append(float(x))

x_list = sorted(list(set(x_list)))
N_x = len(x_list)
N_t = 24  # Vertical resolution per slice

# 5. Build half-mesh using BMesh
bm = bmesh.new()
grid_verts = []

for i, x in enumerate(x_list):
    sz = spline_interp(x, spine_points)
    ez = spline_interp(x, edge_points)
    mw = spline_interp(x, max_width_points)
    b = handle_blade_blend(x)

    row = []
    for j in range(N_t):
        t = j / (N_t - 1)
        z = sz * (1.0 - t) + ez * t

        if j == 0 or j == N_t - 1:
            y = 0.0  # Centerline on symmetry plane
        else:
            y_shape = b * y_handle_norm(t) + (1.0 - b) * y_blade_norm(t)
            y = max(0.0, mw * y_shape)

        v = bm.verts.new((x, y, z))
        row.append(v)
    grid_verts.append(row)

# Tip vertex & Pommel cap vertex
v_tip = bm.verts.new((0.210, 0.0, 0.0010))
butt_z = (spine_points[0][1] + edge_points[0][1]) * 0.5
v_butt = bm.verts.new((-0.136, 0.0, butt_z))

# Construct quad faces along grid
for i in range(N_x - 1):
    for j in range(N_t - 1):
        v0 = grid_verts[i][j]
        v1 = grid_verts[i + 1][j]
        v2 = grid_verts[i + 1][j + 1]
        v3 = grid_verts[i][j + 1]
        bm.faces.new((v0, v3, v2, v1))

# Construct tip fan faces
for j in range(N_t - 1):
    v0 = grid_verts[-1][j]
    v1 = grid_verts[-1][j + 1]
    bm.faces.new((v0, v1, v_tip))

# Construct pommel cap fan faces
for j in range(N_t - 1):
    v0 = grid_verts[0][j]
    v1 = grid_verts[0][j + 1]
    bm.faces.new((v0, v_butt, v1))

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# 6. Convert to Blender Mesh Object
mesh = bpy.data.meshes.new("KnifeMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Knife", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# 7. Apply Mirror Modifier for full 3D symmetry
mod_mirror = obj.modifiers.new(name="Mirror", type="MIRROR")
mod_mirror.use_axis[0] = False
mod_mirror.use_axis[1] = True
mod_mirror.use_clip = True
mod_mirror.merge_threshold = 0.0002
bpy.ops.object.modifier_apply(modifier=mod_mirror.name)

# 8. Apply Subdivision Surface for high fidelity smooth curvature
mod_subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2
bpy.ops.object.modifier_apply(modifier=mod_subsurf.name)

# Smooth shading
bpy.ops.object.shade_smooth()

# 9. Center geometry cleanly at the origin
bbox = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box]
min_x = min(v.x for v in bbox)
max_x = max(v.x for v in bbox)
min_z = min(v.z for v in bbox)
max_z = max(v.z for v in bbox)

center_x = (min_x + max_x) * 0.5
center_z = (min_z + max_z) * 0.5

for v in obj.data.vertices:
    v.co.x -= center_x
    v.co.z -= center_z

obj.data.update()

# 10. Material creation: Uniform deep navy blue-gray satin finish
mat = bpy.data.materials.new(name="DeepNavyBlueGray")
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Deep navy blue-gray in linear RGB space
    bsdf.inputs["Base Color"].default_value = (0.012, 0.022, 0.045, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.82
    bsdf.inputs["Roughness"].default_value = 0.28
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.5

obj.data.materials.append(mat)
