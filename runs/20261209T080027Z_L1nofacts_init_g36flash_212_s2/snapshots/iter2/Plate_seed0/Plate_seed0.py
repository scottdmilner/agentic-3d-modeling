import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Define 2D profile points in X-Z plane (Radius X, Height Z) in meters
# High-contrast dinner plate cross-section featuring:
# 1. Recessed central well floor (Z ~ 6mm)
# 2. Pronounced upward well wall transition (Z ~ 6mm up to 24.5mm)
# 3. Wide angled outer rim border
# 4. Rounded outer lip rim
# 5. Defined foot ring base extending down to Z = 0.0m to elevate the plate bottom
profile_pts = [
    # --- Top Surface - Central Recessed Well Floor ---
    (0.0000, 0.0060),
    (0.0300, 0.0060),
    (0.0550, 0.0062),
    (0.0750, 0.0070),

    # --- Steep Transition Curve & Well Wall to Rim ---
    (0.0880, 0.0095),
    (0.0980, 0.0135),
    (0.1080, 0.0175),

    # --- Wide Angled Rim Border ---
    (0.1200, 0.0210),
    (0.1300, 0.0235),
    (0.1350, 0.0245),   # Inner lip peak

    # --- Outer Edge Rim Lip Profile ---
    (0.1370, 0.0240),   # Outer top lip corner
    (0.1380, 0.0215),   # Outer apex point
    (0.1365, 0.0190),   # Lower outer edge curve

    # --- Underside Rim Slope ---
    (0.1300, 0.0180),
    (0.1180, 0.0150),
    (0.1040, 0.0110),
    (0.0920, 0.0075),

    # --- Distinct Underside Circular Foot Ring Base ---
    (0.0840, 0.0055),   # Foot ring outer top shoulder
    (0.0810, 0.0010),   # Foot ring outer wall taper
    (0.0795, 0.0000),   # Foot ring outer bottom contact edge (table plane Z=0)
    (0.0740, 0.0000),   # Foot ring inner bottom contact edge
    (0.0725, 0.0010),   # Foot ring inner wall taper
    (0.0700, 0.0045),   # Foot ring inner top fillet

    # --- Underside Central Floor (Elevated 3.5mm above table surface) ---
    (0.0550, 0.0035),
    (0.0300, 0.0035),
    (0.0000, 0.0035),
]

# Construct BMesh from 2D profile
bm = bmesh.new()

# Create profile vertices
verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Create connected profile edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve 360 degrees around Z axis (128 radial steps for precise smoothness)
bmesh.ops.spin(
    bm,
    geom=edges + verts,
    angle=math.pi * 2.0,
    steps=128,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge redundant vertices at central axis poles and spin seam
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

# Calculate and update normals
bm.normal_update()

# Transfer BMesh to Blender Mesh data
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

# Create plate object and link to active collection
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Set smooth shading for all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for refined ceramic geometry
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2