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
    # Top Surface (Center to Outer Rim)
    (0.0000, 0.0050),   # Center top floor
    (0.0200, 0.0050),   # Inner well floor
    (0.0450, 0.0053),   # Mid well floor
    (0.0650, 0.0058),   # Outer well floor
    (0.0800, 0.0068),   # Well incline start
    (0.0920, 0.0088),   # Well transition curve
    (0.1050, 0.0118),   # Rim inner slope
    (0.1180, 0.0150),   # Rim mid slope
    (0.1280, 0.0175),   # Rim outer slope
    (0.1330, 0.0185),   # Rim lip peak inner
    (0.1350, 0.0188),   # Rim outer edge top
    
    # Outer Edge Lip
    (0.1360, 0.0178),   # Edge apex
    (0.1340, 0.0162),   # Edge bottom curve
    
    # Bottom Surface (Rim Underside to Foot Ring)
    (0.1250, 0.0142),   # Underside outer slope
    (0.1100, 0.0112),   # Underside mid slope
    (0.0950, 0.0080),   # Underside inner slope
    (0.0820, 0.0055),   # Foot ring outer shoulder
    (0.0760, 0.0030),   # Foot ring outer wall
    (0.0740, 0.0000),   # Foot ring bottom contact outer
    (0.0710, 0.0000),   # Foot ring bottom contact inner
    (0.0690, 0.0030),   # Foot ring inner wall
    (0.0640, 0.0042),   # Foot ring inner fillet
    
    # Underside Center Floor
    (0.0450, 0.0038),   # Central base underside
    (0.0200, 0.0035),   # Central base inner
    (0.0000, 0.0035),   # Center bottom floor
]

# Construct BMesh from 2D profile
bm = bmesh.new()

# Create vertices
verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Create connected profile edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve 360 degrees around Z axis (64 radial steps for smooth roundness)
bmesh.ops.spin(
    bm,
    geom=edges + verts,
    angle=math.pi * 2.0,
    steps=64,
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

# Add Subdivision Surface modifier for refined smooth ceramic geometry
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
    # Set dark navy-blue base color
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
