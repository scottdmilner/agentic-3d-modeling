import math
import bmesh
import bpy

# Clear existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create object and mesh
mesh = bpy.data.meshes.new("SpatulaMesh")
obj = bpy.data.objects.new("Spatula", mesh)
bpy.context.scene.collection.objects.link(obj)

bm = bmesh.new()

# Geometric parameters (centered at origin along Z axis)
Z_offset = -0.16
Z_hole = 0.30 + Z_offset      # Center of hanging hole
R_hole = 0.005                 # Hole radius (10mm diameter)
R_mid = 0.008                  # Intermediate topology ring radius
R_top = 0.013                  # Top dome radius
W_top = 0.012                  # Handle top half-width
Y_head = 0.005                 # Handle top half-thickness (10mm depth)
Z_top_base = 0.28 + Z_offset   # Transition level to handle shaft

N = 12
in_front = []
in_back = []
mid_front = []
mid_back = []
out_front = []
out_back = []

# Construct 2D pattern for handle top head (+Y and -Y layers)
for i in range(N):
    angle = math.pi / 2.0 - i * (2.0 * math.pi / N)
    ux = math.cos(angle)
    uz = math.sin(angle)

    # Inner circular hole ring
    x_in = R_hole * ux
    z_in = Z_hole + R_hole * uz
    in_front.append(bm.verts.new((x_in, Y_head, z_in)))
    in_back.append(bm.verts.new((x_in, -Y_head, z_in)))

    # Mid ring
    x_mid = R_mid * ux
    z_mid = Z_hole + R_mid * uz
    mid_front.append(bm.verts.new((x_mid, Y_head, z_mid)))
    mid_back.append(bm.verts.new((x_mid, -Y_head, z_mid)))

    # Outer contour ring
    if i in [11, 0, 1]:  # Top rounded dome
        x_out = R_top * ux
        z_out = Z_hole + R_top * uz
    elif i in [2, 3]:    # Upper right
        x_out = W_top
        z_out = Z_hole + R_mid * uz
    elif i == 4:         # Lower right corner
        x_out = W_top
        z_out = Z_top_base
    elif i == 5:         # Bottom right-mid
        x_out = W_top * 0.5
        z_out = Z_top_base
    elif i == 6:         # Bottom center
        x_out = 0.0
        z_out = Z_top_base
    elif i == 7:         # Bottom left-mid
        x_out = -W_top * 0.5
        z_out = Z_top_base
    elif i == 8:         # Lower left corner
        x_out = -W_top
        z_out = Z_top_base
    elif i in [9, 10]:   # Upper left
        x_out = -W_top
        z_out = Z_hole + R_mid * uz

    out_front.append(bm.verts.new((x_out, Y_head, z_out)))
    out_back.append(bm.verts.new((x_out, -Y_head, z_out)))

# 1. Front and Back face rings surrounding hole
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([in_front[i], in_front[ni], mid_front[ni], mid_front[i]])
    bm.faces.new([in_back[ni], in_back[i], mid_back[i], mid_back[ni]])

for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([mid_front[i], mid_front[ni], out_front[ni], out_front[i]])
    bm.faces.new([mid_back[ni], mid_back[i], out_back[i], out_back[ni]])

# 2. Inner hole cylinder wall
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([in_front[i], in_front[ni], in_back[ni], in_back[i]])

# 3. Outer side walls of handle top
outer_wall_indices = [8, 9, 10, 11, 0, 1, 2, 3]
for idx in outer_wall_indices:
    ni = (idx + 1) % N
    bm.faces.new([out_front[idx], out_front[ni], out_back[ni], out_back[idx]])

# Bottom boundary loop of handle head (10 vertices)
ring_prev = [
    out_front[4], out_front[5], out_front[6], out_front[7], out_front[8],
    out_back[8],  out_back[7],  out_back[6],  out_back[5],  out_back[4]
]

# Stations defining handle shaft, neck transition, and rectangular blade
stations = [
    # Handle shaft (straight ergonomic grip)
    (0.220 + Z_offset, 0.0100, 0.0045),
    (0.160 + Z_offset, 0.0090, 0.0040),
    (0.110 + Z_offset, 0.0110, 0.0035),
    # Neck transition
    (0.085 + Z_offset, 0.0250, 0.0022),
    (0.070 + Z_offset, 0.0350, 0.0015),
    # Rectangular blade body
    (0.050 + Z_offset, 0.0350, 0.0015),
    (0.025 + Z_offset, 0.0350, 0.0015),
    (0.005 + Z_offset, 0.0350, 0.0012),
    # Scraping tip
    (0.000 + Z_offset, 0.0345, 0.0006),
]

# Extrude body along stations
for z_val, w, t in stations:
    ring_next = [
        bm.verts.new(( w,        t, z_val)),
        bm.verts.new(( w * 0.5,  t, z_val)),
        bm.verts.new(( 0.0,      t, z_val)),
        bm.verts.new((-w * 0.5,  t, z_val)),
        bm.verts.new((-w,        t, z_val)),
        bm.verts.new((-w,       -t, z_val)),
        bm.verts.new((-w * 0.5, -t, z_val)),
        bm.verts.new(( 0.0,     -t, z_val)),
        bm.verts.new(( w * 0.5, -t, z_val)),
        bm.verts.new(( w,       -t, z_val)),
    ]

    for j in range(10):
        nj = (j + 1) % 10
        bm.faces.new([ring_prev[j], ring_prev[nj], ring_next[nj], ring_next[j]])

    ring_prev = ring_next

# Cap bottom blade tip with clean quads
bm.faces.new([ring_prev[0], ring_prev[1], ring_prev[8], ring_prev[9]])
bm.faces.new([ring_prev[1], ring_prev[2], ring_prev[7], ring_prev[8]])
bm.faces.new([ring_prev[2], ring_prev[3], ring_prev[6], ring_prev[7]])
bm.faces.new([ring_prev[3], ring_prev[4], ring_prev[5], ring_prev[6]])

# Recalculate face normals for consistent manifold orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer to mesh and cleanup bmesh
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()

# Add Subdivision Surface modifier for clean curves
subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Create dark brown material
mat = bpy.data.materials.new(name="SpatulaDarkBrown")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")
if principled:
    # Uniform dark brown color (RGB: 0.12, 0.06, 0.03)
    principled.inputs["Base Color"].default_value = (0.12, 0.06, 0.03, 1.0)
    principled.inputs["Roughness"].default_value = 0.35

obj.data.materials.append(mat)