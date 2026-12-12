import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

# Clear existing scene elements
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

random.seed(101)

def generate_coral_skeleton():
    branches = []

    def grow(start_pos, start_dir, start_radius, depth, max_depth):
        path = [(start_pos.copy(), start_radius)]
        curr_pos = start_pos.copy()
        curr_dir = start_dir.normalized()
        curr_rad = start_radius

        num_steps = random.randint(3, 5)
        step_len = random.uniform(0.035, 0.05)

        for step in range(num_steps):
            wobble = Vector((
                random.uniform(-0.22, 0.22),
                random.uniform(-0.22, 0.22),
                random.uniform(-0.08, 0.18)
            ))
            outward_xy = Vector((curr_pos.x, curr_pos.y, 0))
            if outward_xy.length > 0.001:
                outward = outward_xy.normalized()
            else:
                outward = Vector((1, 0, 0))
            upward = Vector((0, 0, 0.45))

            new_dir = (curr_dir + wobble * 0.25 + outward * 0.20 + upward * 0.20).normalized()
            curr_dir = new_dir

            curr_pos += curr_dir * step_len
            curr_rad *= 0.93
            curr_rad = max(curr_rad, 0.010)

            path.append((curr_pos.copy(), curr_rad))

        is_terminal = (depth == max_depth)
        branches.append((path, is_terminal))

        if depth < max_depth:
            num_children = random.choice([2, 3]) if depth < 2 else random.choice([2, 2, 1])

            for i in range(num_children):
                angle_offset = (i / float(num_children)) * math.pi * 2.0 + random.uniform(-0.35, 0.35)
                spread_angle = random.uniform(0.35, 0.62)

                up_ref = Vector((0, 0, 1)) if abs(curr_dir.z) < 0.9 else Vector((1, 0, 0))
                side = curr_dir.cross(up_ref).normalized()
                up_ortho = side.cross(curr_dir).normalized()

                child_dir = (
                    curr_dir * math.cos(spread_angle) +
                    (side * math.cos(angle_offset) + up_ortho * math.sin(angle_offset)) * math.sin(spread_angle)
                ).normalized()

                child_rad = curr_rad * random.uniform(0.78, 0.88)
                grow(curr_pos, child_dir, child_rad, depth + 1, max_depth)

    # Base flared trunk
    trunk_path = [
        (Vector((0, 0, 0.0)), 0.085),
        (Vector((0, 0, 0.02)), 0.070),
        (Vector((0, 0, 0.05)), 0.055),
        (Vector((0, 0, 0.08)), 0.045)
    ]
    branches.append((trunk_path, False))

    # Primary main branches extending outward and upward
    num_main = 8
    for i in range(num_main):
        angle = (i / float(num_main)) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
        tilt = random.uniform(0.55, 0.82)

        dir_x = math.cos(angle) * math.sin(tilt)
        dir_y = math.sin(angle) * math.sin(tilt)
        dir_z = math.cos(tilt)

        main_dir = Vector((dir_x, dir_y, dir_z)).normalized()
        grow(Vector((0, 0, 0.08)), main_dir, start_radius=0.038, depth=1, max_depth=4)

    return branches

def build_coral_mesh(branches):
    bm = bmesh.new()
    segments = 12

    for path, is_terminal in branches:
        if len(path) < 2:
            continue

        rings = []
        for i, (pos, rad) in enumerate(path):
            if i == 0:
                tangent = (path[1][0] - pos).normalized()
            elif i == len(path) - 1:
                tangent = (pos - path[i-1][0]).normalized()
            else:
                tangent = (path[i+1][0] - path[i-1][0]).normalized()

            up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
            normal = tangent.cross(up).normalized()
            binormal = tangent.cross(normal).normalized()

            ring_verts = []
            for s in range(segments):
                angle = (s / float(segments)) * math.pi * 2.0
                offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * rad
                v = bm.verts.new(pos + offset)
                ring_verts.append(v)
            rings.append(ring_verts)

        for r in range(len(rings) - 1):
            r1 = rings[r]
            r2 = rings[r+1]
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

        if is_terminal and len(rings) > 0:
            last_ring = rings[-1]
            last_pos, last_rad = path[-1]
            tangent = (path[-1][0] - path[-2][0]).normalized() if len(path) > 1 else Vector((0, 0, 1))

            tip_vert = bm.verts.new(last_pos + tangent * (last_rad * 1.1))
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([last_ring[s], last_ring[s_next], tip_vert])

        if path[0][0].z < 0.001:
            first_ring = rings[0]
            center_v = bm.verts.new(Vector((0, 0, 0)))
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([first_ring[s_next], first_ring[s], center_v])

    mesh = bpy.data.meshes.new("CoralBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Coral", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj

# Build structure
branches = generate_coral_skeleton()
coral_obj = build_coral_mesh(branches)

# Voxel remesh to seamlessly merge overlapping branch geometry
remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.0055
remesh_mod.adaptivity = 0.0
bpy.ops.object.modifier_apply(modifier="VoxelRemesh")

# Smooth voxel steps
smooth_mod = coral_obj.modifiers.new(name="Smooth", type='SMOOTH')
smooth_mod.iterations = 2
smooth_mod.factor = 0.5
bpy.ops.object.modifier_apply(modifier="Smooth")

# Apply fine granular surface & polyp bump displacement using BMesh
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.normal_update()

for v in bm.verts:
    p = v.co
    if p.z < 0.008:
        continue
    n = v.normal

    # Multi-scale procedural noise for polyp bumps and surface texture
    n_polyp1 = mathutils.noise.noise(p * 140.0)
    n_polyp2 = mathutils.noise.noise((p + Vector((5.2, 1.3, 2.7))) * 70.0)
    
    bump = math.pow(max(0.0, n_polyp1), 2.2) * 0.0028 + math.pow(max(0.0, n_polyp2), 3.0) * 0.0022
    grain = (mathutils.noise.noise(p * 420.0) - 0.5) * 0.0005

    v.co += n * (bump + grain)

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# Enable smooth shading
bpy.ops.object.shade_smooth()

# Create warm pink-salmon to sandy beige procedural shader
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

node_coord = nodes.new(type='ShaderNodeTexCoord')
node_sep = nodes.new(type='ShaderNodeSeparateXYZ')
links.new(node_coord.outputs['Object'], node_sep.inputs['Vector'])

node_map = nodes.new(type='ShaderNodeMapRange')
node_map.inputs['From Min'].default_value = 0.02
node_map.inputs['From Max'].default_value = 0.48
node_map.inputs['To Min'].default_value = 0.0
node_map.inputs['To Max'].default_value = 1.0
links.new(node_sep.outputs['Z'], node_map.inputs['Value'])

node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 16.0
node_noise.inputs['Detail'].default_value = 3.0

node_mult = nodes.new(type='ShaderNodeMath')
node_mult.operation = 'MULTIPLY'
node_mult.inputs[1].default_value = 0.15
links.new(node_noise.outputs['Factor'], node_mult.inputs[0])

node_add = nodes.new(type='ShaderNodeMath')
node_add.operation = 'ADD'
links.new(node_map.outputs['Result'], node_add.inputs[0])
links.new(node_mult.outputs['Value'], node_add.inputs[1])

node_ramp = nodes.new(type='ShaderNodeValToRGB')
node_ramp.color_ramp.elements[0].position = 0.05
node_ramp.color_ramp.elements[0].color = (0.86, 0.73, 0.58, 1.0)  # Sandy beige base

mid_elem = node_ramp.color_ramp.elements.new(0.42)
mid_elem.color = (0.91, 0.56, 0.46, 1.0)  # Transition salmon peach

node_ramp.color_ramp.elements[-1].position = 0.85
node_ramp.color_ramp.elements[-1].color = (0.93, 0.42, 0.36, 1.0)  # Warm pink-salmon tips

links.new(node_add.outputs['Value'], node_ramp.inputs['Factor'])

if 'Base Color' in node_bsdf.inputs:
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.80

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.18

if 'Subsurface Color' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.38, 0.32, 1.0)

coral_obj.data.materials.append(mat)
