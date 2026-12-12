import bpy
import bmesh
import math

# Clear existing scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.read_factory_settings(use_empty=True)

# -----------------------------------------------------------------------------
# 1. GENERATE PROFILE FOR HEMISPHERICAL POT
# -----------------------------------------------------------------------------
# Reconstruct profile from bottom center to inner floor center

profile_pts = []

# Recessed bottom center
profile_pts.append((0.0, 0.005))
profile_pts.append((0.06, 0.005))

# Base / foot ring resting flat on grid
profile_pts.append((0.075, 0.000))
profile_pts.append((0.090, 0.000))
profile_pts.append((0.098, 0.008))

# Outer hemispherical curve profile
# Broad, smooth bowl shape
R_outer = 0.22
Z_center = 0.18
num_outer_pts = 24
phi_start = math.radians(28)
phi_end = math.radians(90)

for i in range(num_outer_pts):
    t = i / (num_outer_pts - 1)
    phi = phi_start + t * (phi_end - phi_start)
    r = R_outer * math.sin(phi)
    z = Z_center - R_outer * math.cos(phi)
    profile_pts.append((r, z))

# Wide smooth top rim profile (rounded lip)
wall_thickness = 0.016
R_inner = R_outer - wall_thickness
r_rim_mid = (R_outer + R_inner) / 2.0
rim_radius = wall_thickness / 2.0
num_rim_pts = 10

for i in range(1, num_rim_pts):
    angle = (i / num_rim_pts) * math.pi
    r = r_rim_mid + rim_radius * math.cos(angle)
    z = Z_center + rim_radius * math.sin(angle)
    profile_pts.append((r, z))

# Inner hemispherical wall profile
num_inner_pts = 20
phi_in_start = math.radians(90)
phi_in_end = math.radians(32)

for i in range(num_inner_pts):
    t = i / (num_inner_pts - 1)
    phi = phi_in_start + t * (phi_in_end - phi_in_start)
    r = R_inner * math.sin(phi)
    z = Z_center - R_inner * math.cos(phi)
    profile_pts.append((r, z))

# Inner floor
profile_pts.append((0.05, 0.018))
profile_pts.append((0.0, 0.018))

# -----------------------------------------------------------------------------
# 2. CONSTRUCT MESH VIA BMESH SPIN
# -----------------------------------------------------------------------------

mesh = bpy.data.meshes.new("PlantPotMesh")
pot_obj = bpy.data.objects.new("PlantPot", mesh)
bpy.context.scene.collection.objects.link(pot_obj)

bm = bmesh.new()

verts = [bm.verts.new((r, 0.0, z)) for r, z in profile_pts]

for i in range(len(verts) - 1):
    bm.edges.new((verts[i], verts[i + 1]))

bmesh.ops.spin(
    bm,
    geom=bm.verts[:] + bm.edges[:],
    angle=2.0 * math.pi,
    steps=64,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

for face in bm.faces:
    face.smooth = True

bm.to_mesh(mesh)
bm.free()

# Subdivision surface for smooth curvature
subsurf = pot_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# -----------------------------------------------------------------------------
# 3. GLOSSY DEEP PURPLE-BLUE MATERIAL SETUP
# -----------------------------------------------------------------------------

mat = bpy.data.materials.new(name="DeepPurpleBlueGlossy")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
output = nodes.new(type='ShaderNodeOutputMaterial')
mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

# Set rich deep purple-blue color (linear space)
if 'Base Color' in bsdf.inputs:
    bsdf.inputs['Base Color'].default_value = (0.05, 0.015, 0.28, 1.0)

# Glossy ceramic finish parameters
if 'Roughness' in bsdf.inputs:
    bsdf.inputs['Roughness'].default_value = 0.15

if 'Coat Weight' in bsdf.inputs:
    bsdf.inputs['Coat Weight'].default_value = 0.4
elif 'Coat' in bsdf.inputs:
    bsdf.inputs['Coat'].default_value = 0.4

if 'Coat Roughness' in bsdf.inputs:
    bsdf.inputs['Coat Roughness'].default_value = 0.05

pot_obj.data.materials.append(mat)

# Select object as active
bpy.context.view_layer.objects.active = pot_obj
pot_obj.select_set(True)