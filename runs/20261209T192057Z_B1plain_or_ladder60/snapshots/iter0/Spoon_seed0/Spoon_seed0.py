import bpy
import bmesh
import numpy as np
from scipy.interpolate import CubicSpline

# Clear all existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Define keyframes along the length of the spoon (Y-axis, in meters)
# Y spans from handle end (-0.100m) to bowl tip (+0.094m)
y_keys = np.array([
    -0.100,  # Handle end
    -0.096,  # Handle flared tail
    -0.080,  # Wide handle section
    -0.050,  # Mid handle
    -0.020,  # Upper handle
     0.000,  # Neck (narrowest)
     0.012,  # Neck to bowl transition
     0.030,  # Bowl lower section
     0.052,  # Bowl mid (maximum width)
     0.072,  # Bowl upper section
     0.086,  # Bowl tip taper
     0.094   # Bowl tip end
])

# Half-widths at keyframes (m)
w_keys = np.array([
    0.0012,  # Tip end
    0.0055,  # Flared tail
    0.0075,  # Wide handle
    0.0058,  # Mid handle
    0.0042,  # Upper handle
    0.0035,  # Neck
    0.0048,  # Transition
    0.0120,  # Bowl start
    0.0195,  # Bowl max width (3.9 cm total width)
    0.0165,  # Bowl upper
    0.0085,  # Taper
    0.0012   # Bowl tip
])

# Rim baseline height Z at keyframes (m) - produces continuous arch curve
z_keys = np.array([
    0.0030,  # Curved handle end
    0.0042,
    0.0062,
    0.0082,  # Upper arch in handle
    0.0080,
    0.0065,  # Neck height
    0.0040,  # Drop into bowl
    0.0012,
    0.0000,  # Bowl rim lowest point
    0.0018,
    0.0050,
    0.0070   # Elevated bowl tip
])

# Bowl depth (>0) or Handle crown (<0) (m)
depth_keys = np.array([
   -0.0003,  # Slight crown on handle
   -0.0004,
   -0.0005,
   -0.0005,
   -0.0004,
    0.0000,  # Flat neck
    0.0020,  # Concave bowl starts
    0.0068,
    0.0095,  # Deepest bowl center (9.5 mm)
    0.0070,
    0.0030,
    0.0002
])

# Thickness across profile keyframes (m)
thick_keys = np.array([
    0.0018,
    0.0022,
    0.0026,
    0.0028,
    0.0032,
    0.0036,  # Reinforced neck
    0.0028,
    0.0020,
    0.0016,  # Bowl base
    0.0015,
    0.0013,  # Fine rim
    0.0012
])

# Interpolate smooth continuous profile along Y
cs_w = CubicSpline(y_keys, w_keys)
cs_z = CubicSpline(y_keys, z_keys)
cs_depth = CubicSpline(y_keys, depth_keys)
cs_thick = CubicSpline(y_keys, thick_keys)

num_slices = 64
y_samples = np.linspace(y_keys[0], y_keys[-1], num_slices)

# Create mesh and object
mesh = bpy.data.meshes.new("SpoonMesh")
obj = bpy.data.objects.new("DiningSpoon", mesh)
bpy.context.scene.collection.objects.link(obj)

bm = bmesh.new()

# Grid subdivision across X (half-profile from center X=0 to rim X=w)
u_vals = [0.0, 0.25, 0.50, 0.75, 1.0]

top_verts = []
bot_verts = []

for y in y_samples:
    w = max(0.0005, float(cs_w(y)))
    z_rim = float(cs_z(y))
    depth = float(cs_depth(y))
    thick = float(cs_thick(y))

    top_row = []
    bot_row = []

    for u in u_vals:
        x = w * u
        if depth > 0:
            # Concave bowl shape
            zt = z_rim - depth * (1.0 - u**2)
            zb = zt - thick * (0.75 + 0.25 * (1.0 - u**2))
        else:
            # Rounded handle profile
            h_arch = -depth
            zt = z_rim + h_arch * (1.0 - u**2)
            zb = zt - thick * (0.85 + 0.15 * (1.0 - u**2))

        vt = bm.verts.new((x, y, zt))
        vb = bm.verts.new((x, y, zb))
        top_row.append(vt)
        bot_row.append(vb)

    top_verts.append(top_row)
    bot_verts.append(bot_row)

bm.verts.ensure_lookup_table()

# Create top surface quads (normals facing +Z)
for i in range(num_slices - 1):
    for j in range(len(u_vals) - 1):
        v1 = top_verts[i][j]
        v2 = top_verts[i][j + 1]
        v3 = top_verts[i + 1][j + 1]
        v4 = top_verts[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

# Create bottom surface quads (normals facing -Z)
for i in range(num_slices - 1):
    for j in range(len(u_vals) - 1):
        v1 = bot_verts[i][j]
        v2 = bot_verts[i + 1][j]
        v3 = bot_verts[i + 1][j + 1]
        v4 = bot_verts[i][j + 1]
        bm.faces.new((v1, v2, v3, v4))

# Create outer edge rim quads (normals facing +X)
for i in range(num_slices - 1):
    v1 = top_verts[i][-1]
    v2 = bot_verts[i][-1]
    v3 = bot_verts[i + 1][-1]
    v4 = top_verts[i + 1][-1]
    bm.faces.new((v1, v2, v3, v4))

# Create end cap at handle tip (i = 0)
for j in range(len(u_vals) - 1):
    v1 = top_verts[0][j]
    v2 = bot_verts[0][j]
    v3 = bot_verts[0][j + 1]
    v4 = top_verts[0][j + 1]
    bm.faces.new((v1, v2, v3, v4))

# Create end cap at bowl tip (i = num_slices - 1)
N = num_slices
for j in range(len(u_vals) - 1):
    v1 = top_verts[N - 1][j]
    v2 = top_verts[N - 1][j + 1]
    v3 = bot_verts[N - 1][j + 1]
    v4 = bot_verts[N - 1][j]
    bm.faces.new((v1, v2, v3, v4))

# Set face smoothing
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# Apply Mirror Modifier along X-axis to complete full symmetric spoon
mirror_mod = obj.modifiers.new(name="Mirror", type="MIRROR")
mirror_mod.use_axis[0] = True
mirror_mod.use_clip = True
mirror_mod.use_mirror_merge = True
mirror_mod.merge_threshold = 0.0002

# Apply Subdivision Surface Modifier for organic continuity
subsurf_mod = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 3

# Set polygon smooth flag
for poly in mesh.polygons:
    poly.use_smooth = True

# Assign Dark Blue-Gray Material
mat = bpy.data.materials.new(name="DarkBlueGray_SpoonMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Rich dark blue-gray satin metallic finish
    principled.inputs["Base Color"].default_value = (0.07, 0.10, 0.15, 1.0)
    principled.inputs["Metallic"].default_value = 0.85
    principled.inputs["Roughness"].default_value = 0.25

obj.data.materials.append(mat)