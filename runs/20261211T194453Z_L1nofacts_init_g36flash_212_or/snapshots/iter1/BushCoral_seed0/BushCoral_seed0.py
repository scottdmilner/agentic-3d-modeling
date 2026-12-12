import bpy
import bmesh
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
for tex in list(bpy.data.textures):
    bpy.data.textures.remove(tex, do_unlink=True)

# -----------------------------------------------------------------------------
# 2. Helper Functions for Mesh Cleanup
# -----------------------------------------------------------------------------
def clean_floating_geometry(obj, min_island_ratio=0.02, min_vert_count=150):
    """Removes disconnected floating geometry particles / loose vertices from object."""
    if obj.type != 'MESH' or not obj.data:
        return

    bm = bmesh.new()
    bm.from_mesh(obj.data)

    # Delete loose vertices and edges with no faces
    loose_verts = [v for v in bm.verts if not v.link_edges]
    bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')

    # Find connected components (islands)
    for v in bm.verts:
        v.tag = False

    islands = []
    for v in bm.verts:
        if not v.tag:
            island_verts = []
            stack = [v]
            v.tag = True
            while stack:
                curr = stack.pop()
                island_verts.append(curr)
                for edge in curr.link_edges:
                    other = edge.other_vert(curr)
                    if not other.tag:
                        other.tag = True
                        stack.append(other)
            islands.append(island_verts)

    if islands:
        max_size = max(len(isl) for isl in islands)
        threshold = max(min_vert_count, int(max_size * min_island_ratio))
        verts_to_delete = []
        for isl in islands:
            if len(isl) < threshold:
                verts_to_delete.extend(isl)
        if verts_to_delete:
            bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

# -----------------------------------------------------------------------------
# 3. Branching Coral Skeleton Generator
# -----------------------------------------------------------------------------
random.seed(42)

splines_data = []  # Holds tuples of (list_of_points, list_of_radii)

def grow_branch(start_pt, dir_vec, length, radius, depth):
    num_seg = 6
    pts = [start_pt]
    radii = [radius]
    
    curr_pt = start_pt.copy()
    curr_dir = dir_vec.normalized()
    seg_len = length / num_seg
    
    for i in range(1, num_seg + 1):
        t = i / num_seg
        # Organic wandering / upward bias
        jitter = Vector((
            random.uniform(-0.25, 0.25),
            random.uniform(-0.25, 0.25),
            random.uniform(0.1, 0.35)
        ))
        curr_dir = (curr_dir + jitter * 0.3).normalized()
        curr_pt = curr_pt + curr_dir * seg_len
        
        # Smooth tapering with slightly rounded finger tips
        r_factor = 1.0 - 0.4 * t + 0.1 * math.sin(t * math.pi)
        r = max(0.045, radius * r_factor)
        
        pts.append(curr_pt.copy())
        radii.append(r)
    
    splines_data.append((pts, radii))
    
    if depth > 0:
        num_splits = random.choice([2, 3])
        for s in range(num_splits):
            # Calculate divergent branching directions
            spread_angle = random.uniform(0.4, 0.7)
            rot_axis = Vector((
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-0.2, 0.2)
            )).normalized()
            
            if rot_axis.length < 0.1:
                rot_axis = Vector((1, 0, 0))
                
            rot_mat = Matrix.Rotation(spread_angle, 3, rot_axis)
            new_dir = (rot_mat @ curr_dir).normalized()
            
            # Ensure branches generally grow outward and upward
            new_dir.z = max(new_dir.z, 0.15)
            new_dir.normalize()
            
            new_len = length * random.uniform(0.72, 0.85)
            new_rad = radius * 0.72
            
            # Split off near the upper end of the branch
            branch_start = pts[-2] if len(pts) > 2 else pts[-1]
            grow_branch(branch_start, new_dir, new_len, new_rad, depth - 1)

# Generate main central base and surrounding bush structure
num_main_branches = 7
for m in range(num_main_branches):
    angle = (m / num_main_branches) * math.pi * 2.0 + random.uniform(-0.2, 0.2)
    elevation = random.uniform(0.4, 0.9)
    dir_vec = Vector((
        math.cos(angle) * (1.0 - elevation*0.5),
        math.sin(angle) * (1.0 - elevation*0.5),
        elevation
    )).normalized()
    
    base_pos = Vector((
        random.uniform(-0.04, 0.04),
        random.uniform(-0.04, 0.04),
        0.05
    ))
    grow_branch(base_pos, dir_vec, length=0.85, radius=0.14, depth=3)

# Add central vertical filling branches
for _ in range(3):
    dir_vec = Vector((
        random.uniform(-0.2, 0.2),
        random.uniform(-0.2, 0.2),
        1.0
    )).normalized()
    grow_branch(Vector((0, 0, 0.05)), dir_vec, length=0.9, radius=0.15, depth=3)

# -----------------------------------------------------------------------------
# 4. Create Curve Object & Convert to Mesh
# -----------------------------------------------------------------------------
curve_data = bpy.data.curves.new('CoralSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0  # Uses spline vertex radius as scalar
curve_data.bevel_resolution = 6
curve_data.use_fill_caps = True  # Cap branch tips cleanly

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

# Make active and convert curve to mesh
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# -----------------------------------------------------------------------------
# 5. Fusion & Surface Detailing (Voxel Remesh + Displacement)
# -----------------------------------------------------------------------------
# Unified mesh via Voxel Remesh
remesh_mod = coral_obj.modifiers.new('VoxelRemesh', 'REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.012
remesh_mod.adaptivity = 0.0
bpy.ops.object.modifier_apply(modifier='VoxelRemesh')

# Clean up any initial remesh fragments
clean_floating_geometry(coral_obj)

# Smooth out remesh step artifacts
smooth_mod = coral_obj.modifiers.new('InitialSmooth', 'SMOOTH')
smooth_mod.factor = 0.5
smooth_mod.iterations = 2
bpy.ops.object.modifier_apply(modifier='InitialSmooth')

# Macro organic deformation texture
tex_macro = bpy.data.textures.new('MacroNoise', type='CLOUDS')
tex_macro.noise_scale = 0.25
tex_macro.noise_depth = 3

disp_macro = coral_obj.modifiers.new('MacroDisplace', 'DISPLACE')
disp_macro.texture = tex_macro
disp_macro.strength = 0.02
bpy.ops.object.modifier_apply(modifier='MacroDisplace')

# Polyp bump texture (Smooth Voronoi bumps, scaled appropriately to avoid spikes)
tex_polyp = bpy.data.textures.new('PolypBumps', type='VORONOI')
tex_polyp.noise_scale = 0.18  # Scaled for well-defined, smooth polyp bumps
tex_polyp.intensity = 0.8
tex_polyp.distance_metric = 'DISTANCE'

disp_polyp = coral_obj.modifiers.new('PolypDisplace', 'DISPLACE')
disp_polyp.texture = tex_polyp
disp_polyp.strength = 0.008
disp_polyp.mid_level = 0.5
bpy.ops.object.modifier_apply(modifier='PolypDisplace')

# Final island cleanup to guarantee zero floating particles around branch tips
clean_floating_geometry(coral_obj)

# Final smooth shading setup
bpy.ops.object.shade_smooth()

# -----------------------------------------------------------------------------
# 6. Material Setup (Procedural Salmon-Pink to Sandy-Beige Gradient)
# -----------------------------------------------------------------------------
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new('ShaderNodeOutputMaterial')
node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')

# Geometry / Coordinates
node_texcoord = nodes.new('ShaderNodeTexCoord')
node_separate = nodes.new('ShaderNodeSeparateXYZ')

# Procedural noise for color variation
node_noise = nodes.new('ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 18.0
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.6

# Height and depth color gradient
node_ramp = nodes.new('ShaderNodeValToRGB')
# Sandy Beige Base
node_ramp.color_ramp.elements[0].position = 0.08
node_ramp.color_ramp.elements[0].color = (0.86, 0.72, 0.56, 1.0)
# Warm Pink-Salmon Tips
node_ramp.color_ramp.elements[1].position = 0.80
node_ramp.color_ramp.elements[1].color = (0.91, 0.42, 0.36, 1.0)

# Mix ramp color with noise variation
node_mix = nodes.new('ShaderNodeMix')
node_mix.data_type = 'RGBA'
node_mix.blend_type = 'SOFT_LIGHT'
node_mix.inputs['Factor'].default_value = 0.35

# Node Linkages
links.new(node_texcoord.outputs['Generated'], node_separate.inputs['Vector'])
links.new(node_separate.outputs['Z'], node_ramp.inputs['Factor'])

links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_ramp.outputs['Color'], node_mix.inputs['A'])
links.new(node_noise.outputs['Color'], node_mix.inputs['B'])

links.new(node_mix.outputs['Result'], node_bsdf.inputs['Base Color'])

# Principled BSDF Parameters for organic translucent calcified surface
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.25
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.25

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.04, 0.015, 0.01)

node_bsdf.inputs['Roughness'].default_value = 0.68

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# Assign Material
coral_obj.data.materials.append(mat)

# Align object base slightly above floor plane
coral_obj.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj
