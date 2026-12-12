import bpy
import bmesh
import math

if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

profile = []

# Base center to bottom edge
profile.append((0.001, 0.0))
profile.append((0.95, 0.0))

# Bottom heat ring / indentation detail
profile.append((0.98, 0.004))
profile.append((1.06, 0.004))
profile.append((1.09, 0.0))

# Outer bottom chamfer / curve
N_bevel = 8
for i in range(N_bevel + 1):
    t = i / N_bevel
    x = 1.20 - 0.10 * (1.0 - math.cos(t * math.pi / 2))
    z = 0.06 - 0.06 * math.cos(t * math.pi / 2)
    profile.append((x, z))

# Straight vertical outer wall
N_wall = 16
for i in range(1, N_wall):
    z = 0.06 + (1.22 - 0.06) * (i / N_wall)
    profile.append((1.20, z))

# Smooth rounded top rim
N_rim = 16
for i in range(N_rim + 1):
    t = i / N_rim
    angle = t * math.pi
    x = 1.155 + 0.045 * math.cos(angle) + 0.015 * math.sin(angle)
    z = 1.22 + 0.08 * math.sin(angle)
    profile.append((x, z))

# Straight vertical inner wall
for i in range(1, N_wall):
    z = 1.22 - (1.22 - 0.12) * (i / N_wall)
    profile.append((1.11, z))

# Inner bottom fillet
N_fillet = 8
for i in range(N_fillet + 1):
    t = i / N_fillet
    x = 1.11 - 0.08 * (1.0 - math.cos(t * math.pi / 2))
    z = 0.12 - 0.05 * math.sin(t * math.pi / 2)
    profile.append((x, z))

# Inner floor center
profile.append((0.001, 0.07))

mesh = bpy.data.meshes.new("CylindricalPotMesh")
obj = bpy.data.objects.new("CylindricalPot", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

verts = [bm.verts.new((p[0], 0.0, p[1])) for p in profile]
for i in range(len(verts) - 1):
    bm.edges.new((verts[i], verts[i+1]))

bmesh.ops.spin(
    bm,
    geom=bm.verts[:] + bm.edges[:],
    angle=math.pi * 2,
    steps=128,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.005)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh)
bm.free()

for poly in mesh.polygons:
    poly.use_smooth = True

mat = bpy.data.materials.new(name="DarkMatteBlueGray")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output = nodes.new(type='ShaderNodeOutputMaterial')
principled = nodes.new(type='ShaderNodeBsdfPrincipled')

tex_coord = nodes.new(type='ShaderNodeTexCoord')
noise = nodes.new(type='ShaderNodeNoiseTexture')
color_ramp = nodes.new(type='ShaderNodeValToRGB')

noise.inputs['Scale'].default_value = 15.0
noise.inputs['Detail'].default_value = 3.0
noise.inputs['Roughness'].default_value = 0.65

color_ramp.color_ramp.elements[0].position = 0.25
color_ramp.color_ramp.elements[0].color = (0.04, 0.05, 0.07, 1.0)

color_ramp.color_ramp.elements[1].position = 0.75
color_ramp.color_ramp.elements[1].color = (0.08, 0.10, 0.13, 1.0)

links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
links.new(color_ramp.outputs['Color'], principled.inputs['Base Color'])

principled.inputs['Roughness'].default_value = 0.70
principled.inputs['Metallic'].default_value = 0.15

links.new(principled.outputs['BSDF'], output.inputs['Surface'])

obj.data.materials.append(mat)