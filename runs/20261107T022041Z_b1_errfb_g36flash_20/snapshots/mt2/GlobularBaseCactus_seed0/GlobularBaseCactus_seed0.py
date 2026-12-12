import bpy
import bmesh
import math

# Clear existing objects in the scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Create mesh and object for the globular cactus
mesh = bpy.data.meshes.new("GlobularCactusMesh")
obj = bpy.data.objects.new("GlobularCactus", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Parameters for the globular ribbed cactus geometry
num_ribs = 13            # Natural odd number of vertical ribs
rings_v = 140            # Vertical resolution
rings_theta = num_ribs * 16  # Angular resolution (16 quads per rib for smooth profile)

height = 1.4
max_radius = 0.8
rib_depth = 0.18         # Depth of furrows between ribs
twist_amount = 0.45      # Spiral twist wrapping around form (in radians)
lobe_freq = 16           # Number of horizontal lobed undulations along ribs
lobe_depth = 0.035       # Amplitude of lobed bumps along ribs

grid = []

for i in range(rings_v + 1):
    v = i / rings_v  # Normalized vertical coordinate [0, 1]
    
    # Vertical profile curve Z(v) with a apical crown depression at the top
    if v < 0.90:
        z = v * height
    else:
        # Concave depression at top apex
        t_top = (v - 0.90) / 0.10
        z = 0.90 * height + 0.10 * height * math.sin(t_top * math.pi * 0.5) - 0.07 * (t_top ** 2)

    # Base radial envelope (ovoid / globular melon-like shape)
    if v == 0:
        rad_envelope = 0.005
    elif v == 1.0:
        rad_envelope = 0.03
    else:
        # Slightly flattened bottom, bulbous midsection, tapering top
        sin_shape = math.sin(v * math.pi)
        rad_envelope = max_radius * (sin_shape ** 0.65) * (1.0 + 0.12 * math.sin(v * math.pi * 0.85))

    row = []
    for j in range(rings_theta):
        u = j / rings_theta
        angle = u * 2.0 * math.pi

        # Helical twist along the height for a twisted ribbed silhouette
        twisted_angle = angle + (v - 0.5) * twist_amount

        # Rib cross-section profile: rounded protruding ribs with sharper furrows
        rib_angle = num_ribs * twisted_angle
        cos_val = math.cos(rib_angle)
        sign = 1.0 if cos_val >= 0 else -1.0
        shaped_rib = sign * (abs(cos_val) ** 0.6)  # Bulges rib tops, sharpens valleys

        # Lobed undulation along the length of each rib
        lobe_val = math.cos(v * math.pi * lobe_freq)

        # Smooth attenuation of rib depth near poles
        pole_fade = math.sin(v * math.pi) ** 0.5

        # Calculate final radius for this vertex
        total_rib_mod = (rib_depth * shaped_rib) + (lobe_depth * lobe_val * shaped_rib)
        r_eff = rad_envelope * (1.0 + total_rib_mod * pole_fade)

        x = r_eff * math.cos(angle)
        y = r_eff * math.sin(angle)

        vert = bm.verts.new((x, y, z))
        row.append(vert)

    grid.append(row)

# Create quad faces across grid
for i in range(rings_v):
    for j in range(rings_theta):
        j_next = (j + 1) % rings_theta
        v1 = grid[i][j]
        v2 = grid[i][j_next]
        v3 = grid[i+1][j_next]
        v4 = grid[i+1][j]
        bm.faces.new((v1, v2, v3, v4))

# Close bottom pole with a triangle fan
bottom_center = bm.verts.new((0.0, 0.0, 0.0))
for j in range(rings_theta):
    j_next = (j + 1) % rings_theta
    bm.faces.new((bottom_center, grid[0][j_next], grid[0][j]))

# Close top apex depression pole with a triangle fan
top_z = grid[rings_v][0].co.z
top_center = bm.verts.new((0.0, 0.0, top_z))
for j in range(rings_theta):
    j_next = (j + 1) % rings_theta
    bm.faces.new((top_center, grid[rings_v][j], grid[rings_v][j_next]))

# Ensure correct normal orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh)
bm.free()

# Set smooth shading on all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for clean base mesh representation
subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Create and assign a clean untextured plain white material
mat = bpy.data.materials.new(name="PlainWhiteBase")
mat.use_nodes = True
nodes = mat.node_tree.nodes

# Reset shader tree to clean Principled BSDF setup
nodes.clear()
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_output = nodes.new(type='ShaderNodeOutputMaterial')
mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Set standard matte white properties
node_bsdf.inputs['Base Color'].default_value = (0.95, 0.95, 0.95, 1.0)
node_bsdf.inputs['Roughness'].default_value = 0.35

obj.data.materials.append(mat)

# Select final object and place active focus on it
bpy.context.view_layer.objects.active = obj
obj.select_set(True)