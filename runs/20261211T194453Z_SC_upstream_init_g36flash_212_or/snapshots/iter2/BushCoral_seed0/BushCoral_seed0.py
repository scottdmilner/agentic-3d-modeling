import bpy
import math
import random
from mathutils import Vector, Matrix

# -----------------------------------------------------------------------------
# 1. Clear Default Scene
# -----------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# -----------------------------------------------------------------------------
# 2. Branching Coral Skeleton Generator
# -----------------------------------------------------------------------------
random.seed(101)

splines_data = []  # Holds (points, radii)

def grow_branch(start_pt, dir_vec, length, radius, depth):
    num_seg = 6
    pts = [start_pt]
    radii = [radius]
    
    curr_pt = start_pt.copy()
    curr_dir = dir_vec.normalized()
    seg_len = length / num_seg
    
    for i in range(1, num_seg + 1):
        t = i / num_seg
        # Outward and slight upward organic curvature
        jitter = Vector((
            random.uniform(-0.2, 0.2),
            random.uniform(-0.2, 0.2),
            random.uniform(0.05, 0.25)
        ))
        curr_dir = (curr_dir + jitter * 0.3).normalized()
        curr_pt = curr_pt + curr_dir * seg_len
        
        # Smooth taper ending in thick finger-like tips (never too thin)
        r_factor = 1.0 - 0.4 * t + 0.15 * math.sin(t * math.pi)
        r = max(0.05, radius * r_factor)
        
        pts.append(curr_pt.copy())
        radii.append(r)
    
    splines_data.append((pts, radii))
    
    if depth > 0:
        num_splits = random.choice([2, 3])
        for s in range(num_splits):
            # Spread outward with wider radial angles
            spread_angle = random.uniform(0.45, 0.8)
            rot_axis = Vector((
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-0.3, 0.3)
            )).normalized()
            
            if rot_axis.length < 0.1:
                rot_axis = Vector((1, 0, 0))
                
            rot_mat = Matrix.Rotation(spread_angle, 3, rot_axis)
            new_dir = (rot_mat @ curr_dir).normalized()
            
            # Ensure branches spread outwards as well as up
            new_dir.z = max(new_dir.z, 0.1)
            new_dir.normalize()
            
            new_len = length * random.uniform(0.75, 0.88)
            new_rad = radius * 0.72
            
            # Branch off from upper segment
            branch_start = pts[-2] if len(pts) > 2 else pts[-1]
            grow_branch(branch_start, new_dir, new_len, new_rad, depth - 1)

# Main outward spreading branches from central base
num_main = 8
for m in range(num_main):
    angle = (m / num_main) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
    # Flatter elevation for wider bush spread
    elevation = random.uniform(0.3, 0.65)
    dir_vec = Vector((
        math.cos(angle),
        math.sin(angle),
        elevation
    )).normalized()
    
    base_pos = Vector((
        math.cos(angle) * 0.08,
        math.sin(angle) * 0.08,
        0.02
    ))
    grow_branch(base_pos, dir_vec, length=0.75, radius=0.13, depth=2)

# Inner vertical filling branches
for _ in range(4):
    dir_vec = Vector((
        random.uniform(-0.4, 0.4),
        random.uniform(-0.4, 0.4),
        1.0
    )).normalized()
    grow_branch(Vector((0, 0, 0.02)), dir_vec, length=0.8, radius=0.14, depth=2)

# Base trunk anchor
grow_branch(Vector((0, 0, -0.15)), Vector((0, 0, 1)), length=0.35, radius=0.22, depth=0)

# -----------------------------------------------------------------------------
# 3. Create Curve Object & Convert to Mesh
# -----------------------------------------------------------------------------
curve_data = bpy.data.curves.new('CoralSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0  # Scaled by vertex radius
curve_data.bevel_resolution = 6

for pts, radii in splines_data:
    spline = curve_data.splines.new('BEZIER')
    spline.use_cyclic_u = False
    spline.bezier_points.add(len(pts) - 1)
    for i, (p, r) in enumerate(zip(pts, radii)):
        bp = spline.bezier_points[i]
        bp.co = p
        bp.radius = r
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

coral_obj = bpy.data.objects.new('BushCoral', curve_data)
bpy.context.collection.objects.link(coral_obj)

bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# -----------------------------------------------------------------------------
# 4. Mesh Fusion via Voxel Remesh & Smooth Shaping
# -----------------------------------------------------------------------------
remesh_mod = coral_obj.modifiers.new('VoxelRemesh', 'REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.015
remesh_mod.adaptivity = 0.0
bpy.ops.object.modifier_apply(modifier='VoxelRemesh')

smooth_mod = coral_obj.modifiers.new('OrganicSmooth', 'SMOOTH')
smooth_mod.factor = 0.6
smooth_mod.iterations = 3
bpy.ops.object.modifier_apply(modifier='OrganicSmooth')

# Subtle macro surface irregularity (mild, non-destructive)
tex_macro = bpy.data.textures.new('MacroUndulation', type='CLOUDS')
tex_macro.noise_scale = 0.35
tex_macro.noise_depth = 2

disp_macro = coral_obj.modifiers.new('MacroDisplace', 'DISPLACE')
disp_macro.texture = tex_macro
disp_macro.strength = 0.012
bpy.ops.object.modifier_apply(modifier='MacroDisplace')

bpy.ops.object.shade_smooth()

# -----------------------------------------------------------------------------
# 5. Material & Shader Setup (Salmon-Pink / Sandy Beige + Polyp Bump Map)
# -----------------------------------------------------------------------------
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new('ShaderNodeOutputMaterial')
node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')

# Position-based height gradient (Sandy Beige base to Warm Pink-Salmon tips)
node_texcoord = nodes.new('ShaderNodeTexCoord')
node_separate = nodes.new('ShaderNodeSeparateXYZ')

node_ramp = nodes.new('ShaderNodeValToRGB')
# Sandy Beige Base
node_ramp.color_ramp.elements[0].position = 0.12
node_ramp.color_ramp.elements[0].color = (0.88, 0.74, 0.58, 1.0)
# Warm Pink-Salmon Tips
node_ramp.color_ramp.elements[1].position = 0.75
node_ramp.color_ramp.elements[1].color = (0.92, 0.44, 0.38, 1.0)

# Noise texture for organic color patchiness
node_noise_col = nodes.new('ShaderNodeTexNoise')
node_noise_col.inputs['Scale'].default_value = 14.0
node_noise_col.inputs['Detail'].default_value = 3.0

node_mix = nodes.new('ShaderNodeMix')
node_mix.data_type = 'RGBA'
node_mix.blend_type = 'SOFT_LIGHT'
node_mix.inputs['Factor'].default_value = 0.3

# Procedural Polyp Bumps (Voronoi F1 + Noise for granular polyp surface)
node_voronoi = nodes.new('ShaderNodeTexVoronoi')
node_voronoi.feature = 'F1'
node_voronoi.inputs['Scale'].default_value = 120.0

node_noise_fine = nodes.new('ShaderNodeTexNoise')
node_noise_fine.inputs['Scale'].default_value = 180.0
node_noise_fine.inputs['Detail'].default_value = 4.0

node_add_bump = nodes.new('ShaderNodeMath')
node_add_bump.operation = 'ADD'

node_bump = nodes.new('ShaderNodeBump')
node_bump.inputs['Strength'].default_value = 0.35
node_bump.inputs['Distance'].default_value = 0.02

# Node Connections
links.new(node_texcoord.outputs['Generated'], node_separate.inputs['Vector'])
links.new(node_separate.outputs['Z'], node_ramp.inputs['Factor'])

links.new(node_texcoord.outputs['Object'], node_noise_col.inputs['Vector'])
links.new(node_ramp.outputs['Color'], node_mix.inputs['A'])
links.new(node_noise_col.outputs['Color'], node_mix.inputs['B'])
links.new(node_mix.outputs['Result'], node_bsdf.inputs['Base Color'])

# Polyp Bump texture wiring
links.new(node_texcoord.outputs['Object'], node_voronoi.inputs['Vector'])
links.new(node_texcoord.outputs['Object'], node_noise_fine.inputs['Vector'])
links.new(node_voronoi.outputs['Distance'], node_add_bump.inputs[0])
links.new(node_noise_fine.outputs['Fac'], node_add_bump.inputs[1])
links.new(node_add_bump.outputs['Value'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

# Material Surface Properties
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.22
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.22

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.05, 0.02, 0.01)

node_bsdf.inputs['Roughness'].default_value = 0.65

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

coral_obj.data.materials.append(mat)
coral_obj.location = (0, 0, 0)