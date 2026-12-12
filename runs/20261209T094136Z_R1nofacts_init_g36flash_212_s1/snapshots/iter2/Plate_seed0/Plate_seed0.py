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
# Incorporates a clear break line / inset step at ~75% radius (r=0.098m-0.101m)
profile_pts = [
    # Flat Central Well Floor
    (0.0000, 0.0040),   # Center top floor
    (0.0300, 0.0040),   # Inner well floor
    (0.0600, 0.0042),   # Mid well floor
    (0.0850, 0.0045),   # Outer well floor
    (0.0960, 0.0048),   # Well floor boundary edge (~71% radius)

    # Inset Step / Rim Break Ring (~75% radius)
    (0.0980, 0.0055),   # Step inner fillet start
    (0.1000, 0.0075),   # Steeper rim break line delineating well from rim
    (0.1030, 0.0105),   # Flared rim inner transition

    # Raised Outer Rim Surface
    (0.1150, 0.0145),   # Rim main slope
    (0.1280, 0.0175),   # Rim outer slope
    (0.1330, 0.0185),   # Rim lip peak inner
    (0.1350, 0.0188),   # Rim outer edge top
    
    # Outer Edge Lip Profile
    (0.1360, 0.0178),   # Rim edge apex
    (0.1340, 0.0160),   # Rim edge underside curve
    
    # Underside Geometry & Foot Ring
    (0.1250, 0.0140),   # Underside outer slope
    (0.1100, 0.0110),   # Underside mid slope
    (0.0950, 0.0080),   # Underside inner slope
    (0.0820, 0.0055),   # Foot ring outer shoulder
    (0.0760, 0.0030),   # Foot ring outer wall
    (0.0740, 0.0000),   # Foot ring bottom contact outer
    (0.0710, 0.0000),   # Foot ring bottom contact inner
    (0.0690, 0.0030),   # Foot ring inner wall
    (0.0640, 0.0040),   # Foot ring inner fillet
    
    # Underside Base Center Floor
    (0.0450, 0.0035),   # Central base underside
    (0.0200, 0.0032),   # Central base inner
    (0.0000, 0.0032),   # Center bottom floor
]

# Construct BMesh from 2D profile
bm = bmesh.new()

# Create profile vertices
verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Create connected profile edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve 360 degrees around Z axis (64 radial steps for precise circular symmetry)
bmesh.ops.spin(
    bm,
    geom=edges + verts,
    angle=math.pi * 2.0,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge redundant vertices at the Z-axis center and along the revolve seam
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

# Update surface normal calculations
bm.normal_update()

# Transfer BMesh to Blender Mesh object
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

# Create plate object and add to current collection
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Set smooth shading on all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth ceramic contours while preserving the step ring
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Create Dark Navy Blue Ceramic Material with subtle procedural glaze surface variation
mat = bpy.data.materials.new(name="DarkNavyCeramic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

bsdf = None
for node in nodes:
    if node.type == 'BSDF_PRINCIPLED':
        bsdf = node
        break

if bsdf:
    # Set dark navy-blue color and glossy specular response
    bsdf.inputs['Base Color'].default_value = (0.012, 0.025, 0.065, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.15

    # Procedural glaze variation nodes
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.location = (-400, 0)
    noise.inputs['Scale'].default_value = 50.0
    noise.inputs['Detail'].default_value = 2.0

    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-200, 0)
    bump.inputs['Strength'].default_value = 0.002
    bump.inputs['Distance'].default_value = 0.001

    links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

plate_obj.data.materials.append(mat)
