import math
import random
import bpy
import bmesh
import mathutils
from mathutils import Vector

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Seed for reproducible organic structure
random.seed(42)

# Create Metaball container for organic lobe fusion
mball_data = bpy.data.metaballs.new("CauliflowerCoralMeta")
mball_obj = bpy.data.objects.new("CauliflowerCoral", mball_data)
bpy.context.collection.objects.link(mball_obj)

mball_data.resolution = 0.035
mball_data.render_resolution = 0.035

# 1. Core Base Mass: Compact central anchor sitting low and wide
for _ in range(35):
    rx = random.uniform(-0.45, 0.45)
    ry = random.uniform(-0.45, 0.45)
    rz = random.uniform(0.08, 0.30)
    elem = mball_data.elements.new(type='BALL')
    elem.co = (rx, ry, rz)
    elem.radius = random.uniform(0.28, 0.38)

# 2. Radiating Cauliflower Lobes (Fibonacci dome distribution)
num_lobes = 70
golden_ratio = (1 + 5**0.5) / 2
golden_angle = 2 * math.pi * (1 - 1 / golden_ratio)

for i in range(num_lobes):
    z_fac = 0.15 + 0.82 * (i / float(num_lobes))
    radius_xy = math.sqrt(max(0.0, 1.0 - z_fac**2))
    theta = i * golden_angle

    # Flattened dome profile: low and wide
    target_x = math.cos(theta) * radius_xy * 1.15
    target_y = math.sin(theta) * radius_xy * 1.05
    target_z = z_fac * 0.75 + 0.10

    # Lobe Stem
    steps = 6
    start_r = 0.25
    for s in range(steps):
        t = start_r + (1.0 - start_r) * (s / float(steps - 1))
        px = target_x * t
        py = target_y * t
        pz = target_z * t

        r = 0.22 - 0.04 * (t - start_r)
        elem = mball_data.elements.new(type='BALL')
        elem.co = (px, py, pz)
        elem.radius = max(0.14, r)

    # Floret cluster tips (knobby ends at each lobe)
    dir_vec = Vector((target_x, target_y, target_z)).normalized()
    up = Vector((0, 0, 1))
    side = dir_vec.cross(up)
    if side.length < 0.001:
        side = Vector((1, 0, 0))
    else:
        side.normalize()
    ortho_up = side.cross(dir_vec).normalized()

    num_knobs = 4
    for k in range(num_knobs):
        ang = (k / float(num_knobs)) * 2.0 * math.pi
        offset = (side * math.cos(ang) + ortho_up * math.sin(ang)) * 0.08
        tip_pos = Vector((target_x, target_y, target_z)) + offset + dir_vec * 0.04

        elem = mball_data.elements.new(type='BALL')
        elem.co = (tip_pos.x, tip_pos.y, tip_pos.z)
        elem.radius = random.uniform(0.12, 0.15)

# Convert Metaballs to Mesh object
bpy.context.view_layer.objects.active = mball_obj
mball_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"

# Apply procedural verrucae (granular polyp bumps) directly via BMesh
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.normal_update()

for v in bm.verts:
    p = v.co
    norm = v.normal

    # Multi-scale procedural bump pattern for crisp polyp texture
    freq = 42.0
    gx = math.sin(p.x * freq)
    gy = math.sin(p.y * freq)
    gz = math.sin(p.z * freq)
    verruca_grid = max(0.0, gx * gy * gz) ** 0.65

    n_macro = mathutils.noise.noise(p * 14.0)
    n_micro = mathutils.noise.noise(p * 45.0)

    disp = (verruca_grid * 0.020) + (n_macro * 0.010) + (n_micro * 0.006)

    # Flatten transition near ground contact
    ground_factor = min(1.0, max(0.0, p.z * 4.0))
    v.co += norm * (disp * ground_factor)

# Re-ground object so base rests precisely at Z=0
min_z = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z

bm.normal_update()
bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# Enable Smooth Shading
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.shade_smooth()

# Material Setup: Warm sandy beige, tan, green-gray undertones
mat = bpy.data.materials.new(name="CauliflowerCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 4.0
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.65

node_ramp = nodes.new(type='ShaderNodeValToRGB')
ramp = node_ramp.color_ramp

ramp.elements[0].position = 0.15
ramp.elements[0].color = (0.50, 0.40, 0.28, 1.0)  # Crevice tan/brown

elem1 = ramp.elements.new(0.45)
elem1.color = (0.78, 0.68, 0.54, 1.0)  # Main sandy beige

elem2 = ramp.elements.new(0.72)
elem2.color = (0.85, 0.77, 0.64, 1.0)  # Light tan floret highlights

ramp.elements[1].position = 0.92
ramp.elements[1].color = (0.48, 0.54, 0.46, 1.0)  # Faint green-gray undertones

links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.85

coral_obj.data.materials.append(mat)
