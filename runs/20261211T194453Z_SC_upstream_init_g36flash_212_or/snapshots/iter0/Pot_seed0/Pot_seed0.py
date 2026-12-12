import bpy
import bmesh
import math

if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

profile = []

# 1. Base center to outer base edge
profile.append((0.0, 0.0))
N_base = 6
for i in range(1, N_base + 1):
    r = 0.86 * (i / N_base)
    profile.append((r, 0.0))

# 2. Bottom outer bevel curve (r: 0.86 -> 1.0, z: 0.0 -> 0.08)
N_bevel = 8
for i in range(1, N_bevel + 1):
    t = i / N_bevel
    angle = t * math.pi / 2
    r = 0.86 + 0.14 * math.sin(angle)
    z = 0.08 - 0.08 * math.cos(angle)
    profile.append((r, z))

# 3. Straight vertical outer wall (r = 1.0, z: 0.08 -> 1.12)
N_wall = 16
for i in range(1, N_wall):
    z = 0.08 + (1.12 - 0.08) * (i / N_wall)
    profile.append((1.0, z))

# 4. Smooth rounded top rim (semi-circle connecting outer wall r=1.0 to inner wall r=0.92)
N_rim = 12
for i in range(N_rim + 1):
    t = i / N_rim
    angle = t * math.pi
    r = 0.96 + 0.04 * math.cos(angle)
    z = 1.12 + 0.04 * math.sin(angle)
    profile.append((r, z))

# 5. Straight vertical inner wall (r = 0.92, z: 1.12 -> 0.12)
for i in range(1, N_wall):
    z = 1.12 - (1.12 - 0.12) * (i / N_wall)
    profile.append((0.92, z))

# 6. Inner bottom corner fillet (r: 0.92 -> 0.84, z: 0.12 -> 0.08)
N_fillet = 8
for i in range(1, N_fillet + 1):
    t = i / N_fillet
    angle = t * math.pi / 2
    r = 0.92 - 0.08 * math.sin(angle)
    z = 0.12 - 0.04 * (1.0 - math.cos(angle))
    profile.append((r, z))

# 7. Inner floor center (r: 0.84 -> 0.0, z = 0.08)
for i in range(1, N_base + 1):
    r = 0.84 * (1.0 - i / N_base)
    profile.append((max(0.0, r), 0.08))

N_seg = 96
verts = []
faces = []
grid = []

for p_idx, (r, z) in enumerate(profile):
    if abs(r) < 1e-6:
        v_idx = len(verts)
        verts.append((0.0, 0.0, z))
        grid.append([v_idx] * N_seg)
    else:
        ring = []
        for s in range(N_seg):
            angle = 2.0 * math.pi * s / N_seg
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v_idx = len(verts)
            verts.append((x, y, z))
            ring.append(v_idx)
        grid.append(ring)

for p in range(len(profile) - 1):
    r_curr = profile[p][0]
    r_next = profile[p+1][0]
    
    if abs(r_curr) < 1e-6 and abs(r_next) < 1e-6:
        continue
    elif abs(r_curr) < 1e-6:
        c_idx = grid[p][0]
        for s in range(N_seg):
            s_next = (s + 1) % N_seg
            v1 = grid[p+1][s]
            v2 = grid[p+1][s_next]
            faces.append((c_idx, v2, v1))
    elif abs(r_next) < 1e-6:
        c_idx = grid[p+1][0]
        for s in range(N_seg):
            s_next = (s + 1) % N_seg
            v0 = grid[p][s]
            v1 = grid[p][s_next]
            faces.append((v0, v1, c_idx))
    else:
        for s in range(N_seg):
            s_next = (s + 1) % N_seg
            v00 = grid[p][s]
            v01 = grid[p][s_next]
            v10 = grid[p+1][s]
            v11 = grid[p+1][s_next]
            faces.append((v00, v01, v11, v10))

mesh = bpy.data.meshes.new("CylindricalPotMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

obj = bpy.data.objects.new("CylindricalPot", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()
bm.from_mesh(mesh)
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

try:
    noise = nodes.new(type='ShaderNodeTexNoise')
except Exception:
    noise = nodes.new(type='ShaderNodeNoiseTexture')

color_ramp = nodes.new(type='ShaderNodeValToRGB')
tex_coord = nodes.new(type='ShaderNodeTexCoord')

if 'Scale' in noise.inputs:
    noise.inputs['Scale'].default_value = 14.0
if 'Detail' in noise.inputs:
    noise.inputs['Detail'].default_value = 3.0
if 'Roughness' in noise.inputs:
    noise.inputs['Roughness'].default_value = 0.6

color_ramp.color_ramp.elements[0].position = 0.2
color_ramp.color_ramp.elements[0].color = (0.03, 0.04, 0.06, 1.0)

color_ramp.color_ramp.elements[1].position = 0.8
color_ramp.color_ramp.elements[1].color = (0.08, 0.10, 0.14, 1.0)

links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
links.new(color_ramp.outputs['Color'], principled.inputs['Base Color'])

if 'Roughness' in principled.inputs:
    principled.inputs['Roughness'].default_value = 0.70
if 'Metallic' in principled.inputs:
    principled.inputs['Metallic'].default_value = 0.10

links.new(principled.outputs['BSDF'], output.inputs['Surface'])

obj.data.materials.append(mat)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
