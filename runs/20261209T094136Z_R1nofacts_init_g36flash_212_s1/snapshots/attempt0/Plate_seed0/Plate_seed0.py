import bpy
import bmesh
import math

# Clear default scene objects and orphan data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(no_unlink=True)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Define 2D cross-section profile points (Radius X, Height Z) in meters
# Creates a realistic ~28cm diameter dinner plate with central well, outer rim lip, and foot ring base.
profile_pts = [
    # Top Surface (Center to Outer Rim Lip)
    (0.0005, 0.0068),  # Center top floor
    (0.0030, 0.0068),
    (0.0150, 0.0069),
    (0.0350, 0.0072),  # Shallow well inner slope
    (0.0600, 0.0080),  # Shallow well outer floor
    (0.0800, 0.0092),
    (0.0950, 0.0108),  # Well transition to raised rim
    (0.1080, 0.0133),  # Rim upward incline
    (0.1220, 0.0168),  # Rim upper slope
    (0.1340, 0.0200),  # Outer rim flat
    (0.1390, 0.0208),  # Rim lip top crest
    (0.1410, 0.0196),  # Rim outer edge convex lip
    
    # Bottom Surface (Outer Rim Lip to Center)
    (0.1400, 0.0180),  # Rim lip underside
    (0.1360, 0.0160),  # Underside outer rim
    (0.1220, 0.0136),
    (0.1050, 0.0106),  # Underside curve towards base
    (0.0880, 0.0076),
    (0.0770, 0.0053),  # Foot ring outer top fillet
    (0.0730, 0.0020),  # Foot ring outer wall
    (0.0700, 0.0000),  # Foot ring lowest contact point (rests at Z=0)
    (0.0660, 0.0020),  # Foot ring inner wall
    (0.0630, 0.0043),  # Foot ring inner top fillet
    (0.0450, 0.0041),  # Underside central base
    (0.0250, 0.0039),
    (0.0030, 0.0038),
    (0.0005, 0.0038),  # Center bottom
]

bm = bmesh.new()

# Create profile vertices in X-Z plane
profile_verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]

# Connect profile vertices with edges
profile_edges = []
for i in range(len(profile_verts) - 1):
    e = bm.edges.new((profile_verts[i], profile_verts[i + 1]))
    profile_edges.append(e)

# Revolve profile 360 degrees around Z axis (64 segments for circular smoothness)
spin_result = bmesh.ops.spin(
    bm,
    geom=profile_edges + profile_verts,
    angle=2.0 * math.pi,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge seam vertices created by 360-degree rotation
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)

# Find boundary loops at the center opening (R = 0.0005 m)
boundary_edges = [e for e in bm.edges if e.is_boundary]
top_b_verts = list({v for e in boundary_edges for v in e.verts if v.co.z > 0.005})
bot_b_verts = list({v for e in boundary_edges for v in e.verts if v.co.z <= 0.005})

# Cap top and bottom central openings cleanly with central vertices
v_top_center = bm.verts.new((0.0, 0.0, 0.0068))
v_bot_center = bm.verts.new((0.0, 0.0, 0.0038))

top_b_edges = [e for e in boundary_edges if e.verts[0] in top_b_verts and e.verts[1] in top_b_verts]
bot_b_edges = [e for e in boundary_edges if e.verts[0] in bot_b_verts and e.verts[1] in bot_b_verts]

for e in top_b_edges:
    bm.faces.new((e.verts[0], e.verts[1], v_top_center))

for e in bot_b_edges:
    bm.faces.new((e.verts[1], e.verts[0], v_bot_center))

# Orient normals consistently outwards
bmesh.ops.reorient_face_normals(bm, faces=bm.faces)
bm.normal_update()

# Finalize mesh data
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

# Create scene object
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for smooth ceramic curves
subsurf_mod = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# Create Dark Navy Blue Ceramic Material with subtle procedural surface variation
mat = bpy.data.materials.new(name="DarkNavyCeramic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_output.location = (400, 0)

node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.location = (100, 0)
# Dark navy-blue color
node_bsdf.inputs['Base Color'].default_value = (0.012, 0.025, 0.065, 1.0)
node_bsdf.inputs['Roughness'].default_value = 0.16

# Procedural noise for subtle ceramic glaze surface variation
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_tex_coord.location = (-600, 0)

node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.location = (-400, 0)
node_noise.inputs['Scale'].default_value = 45.0
node_noise.inputs['Detail'].default_value = 3.0
node_noise.inputs['Roughness'].default_value = 0.5

node_bump = nodes.new(type='ShaderNodeBump')
node_bump.location = (-150, -150)
node_bump.inputs['Strength'].default_value = 0.0025
node_bump.inputs['Distance'].default_value = 0.005

links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

plate_obj.data.materials.append(mat)
