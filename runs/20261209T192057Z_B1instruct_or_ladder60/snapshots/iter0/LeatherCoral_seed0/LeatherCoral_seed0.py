import bpy
import bmesh
import math

# ==========================================================
# 1. CLEAR SCENE
# ==========================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==========================================================
# 2. PARAMETRIC LEATHER CORAL GEOMETRY (QUAD TOPOLOGY)
# ==========================================================
bm = bmesh.new()

N = 44  # Grid resolution (44x44 quads for top & bottom)
SPIRE_HEIGHT = 0.52
CROWN_RADIUS = 1.15

top_verts = [[None] * (N + 1) for _ in range(N + 1)]
bot_verts = [[None] * (N + 1) for _ in range(N + 1)]

# Generate Top and Bottom Surface Grid
for i in range(N + 1):
    u = (i / N) * 2.0 - 1.0  # Normalized [-1, 1]
    for j in range(N + 1):
        v = (j / N) * 2.0 - 1.0  # Normalized [-1, 1]

        # Squircle mapping: map square grid to circular disc
        u2 = u * u
        v2 = v * v
        x0 = u * math.sqrt(max(0.0, 1.0 - v2 / 2.0))
        y0 = v * math.sqrt(max(0.0, 1.0 - u2 / 2.0))

        r0 = math.hypot(x0, y0)
        theta = math.atan2(y0, x0)

        # Multi-frequency radial lobed rim shaping ( broad radiating sections )
        lobe1 = 0.20 * math.sin(5.0 * theta + 0.3)
        lobe2 = 0.11 * math.cos(3.0 * theta - 0.6)
        lobe3 = 0.05 * math.sin(9.0 * theta + 1.2)
        lobe4 = 0.025 * math.cos(14.0 * theta)
        r_max = CROWN_RADIUS * (1.0 + lobe1 + lobe2 + lobe3 + lobe4)

        x_top = x0 * r_max
        y_top = y0 * r_max

        # Central upright spire (slightly asymmetrical for organic growth)
        dx_spire = x_top - 0.03
        dy_spire = y_top + 0.02
        dist_spire = math.hypot(dx_spire, dy_spire)
        z_spire = SPIRE_HEIGHT * math.exp(-((dist_spire / 0.22) ** 2))

        # Fleshy central dish depression and undulating rim folds
        z_dish = -0.14 * math.sin(math.pi * min(r0, 1.0))
        z_folds = (r0 ** 1.8) * (
            0.15 * math.sin(5.0 * theta + 0.3) +
            0.08 * math.cos(10.0 * theta - 0.4) +
            0.04 * math.sin(15.0 * theta)
        )

        # Densely granular polyp micro-textured bumps built into surface
        bump1 = 0.010 * math.sin(32.0 * x_top) * math.cos(32.0 * y_top)
        bump2 = 0.007 * math.sin(55.0 * x_top + 1.2) * math.sin(55.0 * y_top - 0.8)
        bump3 = 0.004 * math.cos(85.0 * r0 + 18.0 * theta)
        z_bumps = (bump1 + bump2 + bump3) * (0.2 + 0.8 * r0)

        z_top = 0.22 + z_spire + z_dish + z_folds + z_bumps

        v_top = bm.verts.new((x_top, y_top, z_top))
        top_verts[i][j] = v_top

        # Underside & Stalk tapering to base at Z=0
        w = max(0.0, min(1.0, (r0 - 0.25) / 0.65))
        t = w * w * (3.0 - 2.0 * w)  # Smoothstep transition

        stalk_scale = 0.32 + 0.04 * math.sin(5.0 * theta)
        xy_scale = stalk_scale * (1.0 - t) + 1.0 * t

        x_bot = x_top * xy_scale
        y_bot = y_top * xy_scale
        z_bot = 0.0 * (1.0 - t) + max(0.02, z_top - 0.07) * t

        v_bot = bm.verts.new((x_bot, y_bot, z_bot))
        bot_verts[i][j] = v_bot

# Construct Quad Faces for Top Surface
for i in range(N):
    for j in range(N):
        v1 = top_verts[i][j]
        v2 = top_verts[i + 1][j]
        v3 = top_verts[i + 1][j + 1]
        v4 = top_verts[i][j + 1]
        bm.faces.new((v1, v2, v3, v4))

# Construct Quad Faces for Bottom Surface
for i in range(N):
    for j in range(N):
        v1 = bot_verts[i][j]
        v2 = bot_verts[i][j + 1]
        v3 = bot_verts[i + 1][j + 1]
        v4 = bot_verts[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

# Extract perimeter boundary loops to stitch outer rim
top_loop = []
bot_loop = []

for j in range(N):
    top_loop.append(top_verts[0][j])
    bot_loop.append(bot_verts[0][j])
for i in range(N):
    top_loop.append(top_verts[i][N])
    bot_loop.append(bot_verts[i][N])
for j in range(N, 0, -1):
    top_loop.append(top_verts[N][j])
    bot_loop.append(bot_verts[N][j])
for i in range(N, 0, -1):
    top_loop.append(top_verts[i][0])
    bot_loop.append(bot_verts[i][0])

num_rim = len(top_loop)
for k in range(num_rim):
    k_next = (k + 1) % num_rim
    vt1 = top_loop[k]
    vt2 = top_loop[k_next]
    vb2 = bot_loop[k_next]
    vb1 = bot_loop[k]
    bm.faces.new((vt1, vt2, vb2, vb1))

# Reorient normals consistently facing outward
bmesh.ops.reorient_faces(bm, faces=bm.faces)
bm.normal_update()

# Finalize Mesh
mesh_data = bpy.data.meshes.new("LeatherCoralMesh")
bm.to_mesh(mesh_data)
bm.free()

coral_obj = bpy.data.objects.new("LeatherCoral", mesh_data)
bpy.context.collection.objects.link(coral_obj)
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

# Smooth Shading
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Subdivision Surface Modifier for organic fleshiness
subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# ==========================================================
# 3. BASE MATERIAL SETUP (WARM SANDY BROWN WITH OLIVE TONES)
# ==========================================================
mat = bpy.data.materials.new(name="LeatherCoralMaterial")
mat.use_nodes = True
coral_obj.data.materials.append(mat)

bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    # Warm sandy brown base color
    bsdf.inputs['Base Color'].default_value = (0.58, 0.46, 0.31, 1.0)
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.92

coral_obj.location = (0, 0, 0)