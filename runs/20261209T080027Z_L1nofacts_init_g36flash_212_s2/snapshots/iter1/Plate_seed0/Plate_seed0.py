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
profile_pts = [
    # Top Surface - Central Recessed Well Floor
    (0.0000, 0.0040),
    (0.0350, 0.0040),
    (0.0700, 0.0042),
    (0.0760, 0.0046),

    # Deep Well Wall & Transition Curve to Rim
    (0.0820, 0.0070),
    (0.0880, 0.0115),
    (0.0940, 0.0165),

    # Wide Angled Rim Border
    (0.1050, 0.0195),
    (0.1200, 0.0225),
    (0.1320, 0.0242),
    (0.1355, 0.0248),   # Rim lip inner peak

    # Outer Edge Rim Lip Profile
    (0.1370, 0.0245),   # Outer top edge
    (0.1375, 0.0220),   # Outer apex edge
    (0.1365, 0.0195),   # Outer bottom curve

    # Underside Outer Slope (Rim Bottom)
    (0.1330, 0.0180),
    (0.1180, 0.0150),
    (0.0980, 0.0105),
    (0.0870, 0.0070),   # Underside transition to foot ring base

    # Outer Foot Ring Base (Extruded circular ring contact)
    (0.0830, 0.0055),   # Foot ring outer shoulder
    (0.0815, 0.0020),   # Foot ring outer wall
    (0.0805, 0.0000),   # Foot ring outer bottom corner
    (0.0800, 0.0000),   # Foot ring outer contact face
    (0.0750, 0.0000),   # Foot ring inner contact face
    (0.0745, 0.0000),   # Foot ring inner bottom corner
    (0.0735, 0.0025),   # Foot ring inner wall
    (0.0715, 0.0050),   # Foot ring inner fillet

    # Underside Central Floor (Elevated above table surface)
    (0.0600, 0.0052),
    (0.0350, 0.0050),
    (0.0000, 0.0050),
]

# Construct BMesh from 2D profile
bm = bmesh.new()

# Create vertices
verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Create connected profile edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve 360 degrees around Z axis (128 radial steps for precise roundness)
bmesh.ops.spin(
    bm,
    geom=edges + verts,
    angle=math.pi * 2.0,
    steps=128,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge redundant vertices at center axis and along circumferential seam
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

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for refined ceramic geometry
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2