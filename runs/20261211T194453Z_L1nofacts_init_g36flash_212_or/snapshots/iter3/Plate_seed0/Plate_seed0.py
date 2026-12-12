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

# Define 2D profile points in X-Z plane (Radius X, Height Z) in meters.
# Creates a distinct dinner plate profile: flat inner well floor, sloping well wall,
# raised outer rim flange, rounded lip, and a protruding foot ring base on underside.
profile_pts = [
    # Top Surface: Center Well Floor
    (0.0000, 0.0060),   # Center top floor
    (0.0400, 0.0060),   # Well floor inner
    (0.0750, 0.0065),   # Well floor outer edge
    (0.0780, 0.0070),   # Transition curve to well wall
    
    # Well Wall (Incline from well to rim)
    (0.0880, 0.0120),   # Shallow well incline
    (0.0950, 0.0180),   # Well inner rim corner fillet
    
    # Outer Raised Rim Border
    (0.0980, 0.0195),   # Rim start
    (0.1200, 0.0225),   # Rim mid flange
    (0.1360, 0.0245),   # Rim outer top edge
    
    # Outer Edge Lip
    (0.1390, 0.0235),   # Outer lip upper curve
    (0.1400, 0.0210),   # Rim apex outer radius
    (0.1390, 0.0185),   # Outer lip lower curve
    
    # Underside Rim & Base Transition
    (0.1360, 0.0175),   # Rim underside outer
    (0.1150, 0.0150),   # Rim underside mid
    (0.0950, 0.0120),   # Rim underside inner
    (0.0820, 0.0065),   # Well underside transition
    (0.0730, 0.0045),   # Foot ring outer shoulder start
    (0.0720, 0.0045),   # Foot ring outer top corner
    
    # Underside Foot Ring Base (Protruding Downward Ring)
    (0.0705, 0.0000),   # Foot ring bottom outer corner (resting base)
    (0.0675, 0.0000),   # Foot ring bottom inner corner
    (0.0660, 0.0040),   # Foot ring inner wall top corner
    (0.0640, 0.0040),   # Bottom central floor fillet
    
    # Underside Center Base Floor
    (0.0400, 0.0040),   # Bottom floor mid
    (0.0000, 0.0040),   # Center bottom floor
]

# Construct BMesh from 2D profile
bm = bmesh.new()

# Create profile vertices
verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Create connected profile edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve 360 degrees around Z axis (64 radial steps for smooth circumferential curvature)
bmesh.ops.spin(
    bm,
    geom=edges + verts,
    angle=math.pi * 2.0,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge redundant vertices along center axis and spin seam
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

# Calculate and update normals
bm.normal_update()

# Transfer BMesh to Blender Mesh data
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

# Create plate object and link to scene collection
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth ceramic surface quality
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
    bsdf.inputs['Base Color'].default_value = (0.012, 0.025, 0.065, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.15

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