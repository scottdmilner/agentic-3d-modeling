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
# Creates a distinct depressed center well, sloped upper rim, and protruding foot ring base.
profile_pts = [
    # Top Surface - Central Depressed Well
    (0.0000, 0.0040),   # Center top floor
    (0.0400, 0.0040),   # Inner well floor
    (0.0750, 0.0045),   # Outer well floor transition
    
    # Upper Well Wall Slope
    (0.0820, 0.0055),   # Well incline curve start
    (0.0870, 0.0090),   # Well wall midpoint
    (0.0920, 0.0140),   # Well wall upper curve
    (0.0960, 0.0175),   # Well-to-rim transition break
    
    # Raised Slanted Outer Rim Border
    (0.1150, 0.0210),   # Rim mid surface
    (0.1320, 0.0245),   # Rim outer top slope
    (0.1360, 0.0250),   # Rim outer peak
    
    # Outer Rim Rounded Edge Lip
    (0.1375, 0.0240),   # Edge apex top
    (0.1375, 0.0215),   # Edge apex bottom
    (0.1350, 0.0200),   # Rim underside outer corner
    
    # Underside Rim Surface (sloping inward)
    (0.1200, 0.0170),   # Underside outer slope
    (0.1000, 0.0130),   # Underside mid slope
    (0.0870, 0.0100),   # Underside inner slope before foot ring
    
    # Underside Protruding Foot Ring Base
    (0.0840, 0.0080),   # Foot ring outer top shoulder
    (0.0820, 0.0040),   # Foot ring outer wall drop
    (0.0800, 0.0000),   # Foot ring bottom contact outer edge
    (0.0750, 0.0000),   # Foot ring bottom contact inner edge
    (0.0730, 0.0040),   # Foot ring inner wall rise
    (0.0710, 0.0060),   # Foot ring inner top shoulder
    
    # Underside Central Base Floor
    (0.0500, 0.0055),   # Central base underside outer
    (0.0250, 0.0050),   # Central base underside inner
    (0.0000, 0.0050),   # Center bottom floor
]

# Construct BMesh from 2D profile
bm = bmesh.new()

# Create profile vertices
verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Create connected profile edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve profile 360 degrees around Z axis (64 radial steps for smooth circular shape)
bmesh.ops.spin(
    bm,
    geom=edges + verts,
    angle=math.pi * 2.0,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Weld redundant central axis vertices and duplicate spin seams
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

# Update surface normals
bm.normal_update()

# Transfer BMesh to new Blender Mesh data
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

# Create object and link to current collection
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Set smooth shading on all polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth ceramic curvature
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2