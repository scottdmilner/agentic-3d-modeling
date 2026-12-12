import math
import bmesh
import bpy

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Create mesh and object
mesh = bpy.data.meshes.new("DiningForkMesh")
obj = bpy.data.objects.new("DiningFork", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Profile definition along the longitudinal Y axis:
# (Y_pos, Z_height, Total_Width, Thickness_Weight)
y_data = [
    (-0.105, 0.0030, 0.0060, 0.70),   # Handle tail tip
    (-0.100, 0.0045, 0.0135, 0.75),   # Handle tail widest
    (-0.085, 0.0065, 0.0130, 0.80),   # Upper handle tail
    (-0.065, 0.0085, 0.0115, 0.85),   # Mid handle arch peak
    (-0.045, 0.0080, 0.0098, 0.90),   # Handle taper
    (-0.025, 0.0060, 0.0082, 0.95),   # Lower handle
    (-0.005, 0.0035, 0.0072, 1.00),   # Neck (narrowest, thickest)
    (0.010,  0.0005, 0.0085, 0.95),   # Neck to palm transition
    (0.025, -0.0025, 0.0120, 0.85),   # Palm start
    (0.040, -0.0045, 0.0175, 0.75),   # Palm bowl center (lowest drop)
    (0.050, -0.0035, 0.0216, 0.70),   # Slot roots / Tine base
    (0.060, -0.0015, 0.0218, 0.65),   # Tines lower
    (0.075,  0.0020, 0.0220, 0.60),   # Tines mid
    (0.090,  0.0065, 0.0218, 0.50),   # Tines upper curve
    (0.100,  0.0105, 0.0205, 0.40),   # Tines near tips
    (0.105,  0.0125, 0.0160, 0.30),   # Tine tips point
]

num_rows = len(y_data)
num_cols = 12

grid_verts = []

for r in range(num_rows):
    y, z_base, w_total, weight = y_data[r]
    row_verts = []
    x_pos = [0.0] * num_cols

    if r < 10:
        # Uniform X distribution for solid handle and neck
        half_w = w_total / 2.0
        for c in range(num_cols):
            t = c / (num_cols - 1)
            x_pos[c] = (t - 0.5) * 2.0 * half_w
    else:
        # Parametric tine and slot X coordinates for symmetry across X=0
        scale = w_total / 0.0216
        if r < 15:
            x_pos[6]  = 0.0010 * scale
            x_pos[7]  = 0.0031 * scale
            x_pos[8]  = 0.0052 * scale
            x_pos[9]  = 0.0066 * scale
            x_pos[10] = 0.0087 * scale
            x_pos[11] = 0.0108 * scale
        else:
            # Tapered tips for individual tines at the end
            t3_mid = 0.0031 * scale
            t4_mid = 0.0087 * scale
            tip_w = 0.0006
            x_pos[6]  = t3_mid - tip_w
            x_pos[7]  = t3_mid
            x_pos[8]  = t3_mid + tip_w
            x_pos[9]  = t4_mid - tip_w
            x_pos[10] = t4_mid
            x_pos[11] = t4_mid + tip_w

        # Mirror positive X coordinates to negative X side
        for c in range(6):
            x_pos[c] = -x_pos[11 - c]

    # Calculate Z coordinates with concave palm curvature
    for c in range(num_cols):
        x = x_pos[c]
        z = z_base

        if 7 <= r <= 10:
            fac = math.sin((r - 7) / 3.0 * math.pi)
            half_w = w_total / 2.0
            norm_x = x / half_w if half_w > 0 else 0
            norm_x = max(-1.0, min(1.0, norm_x))
            z += -0.0020 * fac * (1.0 - norm_x**2)

        v = bm.verts.new((x, y, z))
        row_verts.append(v)

    grid_verts.append(row_verts)

# Construct quad face topology (omitting slot gap cells in tine area)
for r in range(num_rows - 1):
    for c in range(num_cols - 1):
        if r >= 10 and c in (2, 5, 8):
            continue  # Creates the 3 slots separating the 4 tines

        v1 = grid_verts[r][c]
        v2 = grid_verts[r + 1][c]
        v3 = grid_verts[r + 1][c + 1]
        v4 = grid_verts[r][c + 1]

        bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(mesh)
bm.free()

# Vertex group setup for solidifying variable thickness
vg = obj.vertex_groups.new(name="Thickness")
for idx, vert in enumerate(mesh.vertices):
    r = idx // num_cols
    weight = y_data[r][3]
    vg.add([idx], weight, 'REPLACE')

# Add Solidify modifier to create 3D volume
solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid.thickness = 0.0028
solid.thickness_vertex_group = 0.2
solid.vertex_group = "Thickness"
solid.use_even_offset = True
solid.use_quality_thickness = True
solid.offset = 0

# Add Subdivision Surface modifier for smooth organic curvature
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 3
subsurf.render_levels = 3

# Make active and apply smooth shading
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()

# Uniform dark blue-gray material
mat = bpy.data.materials.new(name="DarkBlueGrayUtensil")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Rich dark blue-gray tint
    principled.inputs["Base Color"].default_value = (0.025, 0.045, 0.075, 1.0)
    principled.inputs["Metallic"].default_value = 0.85
    principled.inputs["Roughness"].default_value = 0.25

obj.data.materials.append(mat)
