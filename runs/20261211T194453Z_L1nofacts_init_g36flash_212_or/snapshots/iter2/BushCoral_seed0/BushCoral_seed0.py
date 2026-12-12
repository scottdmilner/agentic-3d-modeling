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
def clean_floating_geometry(obj, min_island_ratio=0.015, min_vert_count=100):
    """Removes disconnected floating geometry particles / loose vertices from object."""
    if obj.type != 'MESH' or not obj.data:
        return

    bm = bmesh.new()
    bm.from_mesh(obj.data)

    loose_verts = [v for v in bm.verts if not v.link_edges]
    bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')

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
# 3. Branching Coral Skeleton Generator with Tapered Rounded Tips
# -----------------------------------------------------------------------------
random.seed(42)

splines_data = []  # Holds tuples of (list_of_points, list_of_radii)

def grow_branch(start_pt, dir_vec, length, radius, depth):
    num_seg = 7
    pts = [start_pt]
    radii = [radius]
    
    curr_pt = start_pt.copy()
    curr_dir = dir_vec.normalized()
    seg_len = length / num_seg
    
    for i in range(1, num_seg + 1):
        t = i / num_seg
        # Organic wandering / upward bias
        jitter = Vector((
            random.uniform(-0.22, 0.22),
            random.uniform(-0.22, 0.22),
            random.uniform(0.1, 0.32)
        ))
        curr_dir = (curr_dir + jitter * 0.35).normalized()
        curr_pt = curr_pt + curr_dir * seg_len
        
        # Smooth tapering along the length
        r_factor = (1.0 - 0.45 * t) * (1.0 + 0.08 * math.sin(t * math.pi))
        r = max(0.02, radius * r_factor)
        
        pts.append(curr_pt.copy())
        radii.append(r)
    
    # Smooth dome/hemispherical tip taper (eliminates flat cylinder caps)
    tip_dir = curr_dir.normalized()
    last_r = radii[-1]
    
    pts.append(curr_pt + tip_dir * (last_r * 0.6))
    radii.append(last_r * 0.45)
    
    pts.append(curr_pt + tip_dir * (last_r * 1.1))
    radii.append(0.001)  # Taper down to zero at extreme tip
    
    splines_data.append((pts, radii))
    
    if depth > 0:
        num_splits = random.choice([2, 3])
        # Branch split point occurs near upper portion before final tip taper
        split_idx = min(len(pts) - 3, int(num_seg * 0.75))
        branch_start = pts[split_idx]
        split_dir = (pts[split_idx] - pts[max(0, split_idx - 1)]).normalized() if split_idx > 0 else curr_dir
        
        for s in range(num_splits):
            spread_angle = random.uniform(0.38, 0.68)
            rot_axis = Vector((
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-0.2, 0.2)
            )).normalized()
            
            if rot_axis.length < 0.1:
                rot_axis = Vector((1, 0, 0))
                
            rot_mat = Matrix.Rotation(spread_angle, 3, rot_axis)
            new_dir = (rot_mat @ split_dir).normalized()
            
            new_dir.z = max(new_dir.z, 0.15)
            new_dir.normalize()
            
            new_len = length * random.uniform(0.7, 0.83)
            new_rad = radii[split_idx] * 0.72
            
            grow_branch(branch_start, new_dir, new_len, new_rad, depth - 1)

# Generate main bush structure
num_main_branches = 8
for m in range(num_main_branches):
    angle = (m / num_main_branches) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
    elevation = random.uniform(0.4, 0.85)
    dir_vec = Vector((
        math.cos(angle) * (1.0 - elevation * 0.5),
        math.sin(angle) * (1.0 - elevation * 0.5),
        elevation
    )).normalized()
    
    base_pos = Vector((
        random.uniform(-0.04, 0.04),
        random.uniform(-0.04, 0.04),
        0.05
    ))
    grow_branch(base_pos, dir_vec, length=0.85, radius=0.13, depth=3)

# Add central vertical filling branches
for _ in range(3):
    dir_vec = Vector((
        random.uniform(-0.25, 0.25),
        random.uniform(-0.25, 0.25),
        1.0
    )).normalized()
    grow_branch(Vector((0, 0, 0.05)), dir_vec, length=0.9, radius=0.14, depth=3)

# -----------------------------------------------------------------------------
# 4. Polyp Bump Mesh Generator
# -----------------------------------------------------------------------------
def generate_polyp_mesh(splines_data):
    """Generates thousands of small raised corallite polyp cups along branch surfaces."""
    bm = bmesh.new()
    
    n_sides = 6
    height = 0.012
    r_base = 0.011
    r_rim = 0.013
    r_inner = 0.006
    depth_inner = 0.005
    
    base_verts_local = []
    rim_verts_local = []
    inner_verts_local = []
    
    for i in range(n_sides):
        ang = i * (2.0 * math.pi / n_sides)
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        base_verts_local.append(Vector((r_base * cos_a, r_base * sin_a, 0.0)))
        rim_verts_local.append(Vector((r_rim * cos_a, r_rim * sin_a, height)))
        inner_verts_local.append(Vector((r_inner * cos_a, r_inner * sin_a, height - depth_inner)))
    
    center_inner_local = Vector((0, 0, height - depth_inner * 1.2))

    for pts, radii in splines_data:
        if len(pts) < 3:
            continue
        
        # Avoid the very base and extreme tip points
        for i in range(1, len(pts) - 2):
            p0 = pts[i]
            p1 = pts[i + 1]
            r0 = radii[i]
            r1 = radii[i + 1]
            
            if r0 < 0.015 or r0 > 0.12:
                continue
                
            seg_vec = p1 - p0
            seg_len = seg_vec.length
            if seg_len < 0.001:
                continue
            
            tangent = seg_vec.normalized()
            up = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((1, 0, 0))
            normal = tangent.cross(up).normalized()
            binormal = tangent.cross(normal).normalized()
            
            step_dist = 0.024
            num_steps = max(1, int(seg_len / step_dist))
            
            for s in range(num_steps):
                t = s / num_steps
                pos = p0.lerp(p1, t)
                r = r0 * (1.0 - t) + r1 * t
                
                num_around = max(3, int(2.0 * math.pi * r / 0.022))
                angle_offset = random.uniform(0, 2.0 * math.pi)
                
                for k in range(num_around):
                    ang = angle_offset + k * (2.0 * math.pi / num_around) + random.uniform(-0.15, 0.15)
                    rad_dir = (math.cos(ang) * normal + math.sin(ang) * binormal).normalized()
                    
                    polyp_dir = (rad_dir + tangent * random.uniform(0.08, 0.25)).normalized()
                    scale = random.uniform(0.75, 1.2) * min(1.0, r / 0.045)
                    if scale < 0.35:
                        continue
                        
                    polyp_pos = pos + rad_dir * (r * 0.88)
                    rot = Vector((0, 0, 1)).rotation_difference(polyp_dir).to_matrix().to_4x4()
                    trans = Matrix.Translation(polyp_pos) @ rot
                    
                    v_base = [bm.verts.new(trans @ (v * scale)) for v in base_verts_local]
                    v_rim = [bm.verts.new(trans @ (v * scale)) for v in rim_verts_local]
                    v_inner = [bm.verts.new(trans @ (v * scale)) for v in inner_verts_local]
                    v_center = bm.verts.new(trans @ (center_inner_local * scale))
                    
                    for f_idx in range(n_sides):
                        next_idx = (f_idx + 1) % n_sides
                        bm.faces.new([v_base[f_idx], v_base[next_idx], v_rim[next_idx], v_rim[f_idx]])
                        bm.faces.new([v_rim[f_idx], v_rim[next_idx], v_inner[next_idx], v_inner[f_idx]])
                        bm.faces.new([v_inner[f_idx], v_inner[next_idx], v_center])

    polyp_mesh = bpy.data.meshes.new('CoralPolypsMesh')
    bm.to_mesh(polyp_mesh)
    bm.free()
    return polyp_mesh

# -----------------------------------------------------------------------------
# 5. Create Curve Object & Convert to Mesh
# -----------------------------------------------------------------------------
curve_data = bpy.data.curves.new('CoralSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 5
curve_data.use_fill_caps = True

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

# Generate polyp bumps mesh and attach to coral base
polyp_mesh = generate_polyp_mesh(splines_data)
polyp_obj = bpy.data.objects.new('CoralPolyps', polyp_mesh)
bpy.context.collection.objects.link(polyp_obj)

bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
polyp_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj
bpy.ops.object.join()

# -----------------------------------------------------------------------------
# 6. Fusion & Surface Detailing (Voxel Remesh + Smooth + Displacement)
# -----------------------------------------------------------------------------
# Voxel remesh fuses branch skeleton and thousands of polyp bumps into a single organic skin
remesh_mod = coral_obj.modifiers.new('VoxelRemesh', 'REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.008
remesh_mod.adaptivity = 0.0
bpy.ops.object.modifier_apply(modifier='VoxelRemesh')

clean_floating_geometry(coral_obj)

# Smooth voxel transition
smooth_mod = coral_obj.modifiers.new('InitialSmooth', 'SMOOTH')
smooth_mod.factor = 0.35
smooth_mod.iterations = 1
bpy.ops.object.modifier_apply(modifier='InitialSmooth')

# Granular surface texture displacement
tex_grain = bpy.data.textures.new('GranularNoise', type='CLOUDS')
tex_grain.noise_scale = 0.06
tex_grain.noise_depth = 3

disp_grain = coral_obj.modifiers.new('GranularDisplace', 'DISPLACE')
disp_grain.texture = tex_grain
disp_grain.strength = 0.0035
disp_grain.mid_level = 0.5
bpy.ops.object.modifier_apply(modifier='GranularDisplace')

clean_floating_geometry(coral_obj)

bpy.ops.object.shade_smooth()

# -----------------------------------------------------------------------------
# 7. Material Setup (Procedural Salmon-Pink to Sandy-Beige Gradient)
# -----------------------------------------------------------------------------
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new('ShaderNodeOutputMaterial')
node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')

node_texcoord = nodes.new('ShaderNodeTexCoord')
node_separate = nodes.new('ShaderNodeSeparateXYZ')

node_noise = nodes.new('ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 18.0
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.6

node_ramp = nodes.new('ShaderNodeValToRGB')
node_ramp.color_ramp.elements[0].position = 0.08
node_ramp.color_ramp.elements[0].color = (0.86, 0.72, 0.56, 1.0)
node_ramp.color_ramp.elements[1].position = 0.80
node_ramp.color_ramp.elements[1].color = (0.91, 0.42, 0.36, 1.0)

node_mix = nodes.new('ShaderNodeMix')
node_mix.data_type = 'RGBA'
node_mix.blend_type = 'SOFT_LIGHT'
node_mix.inputs['Factor'].default_value = 0.35

links.new(node_texcoord.outputs['Generated'], node_separate.inputs['Vector'])
links.new(node_separate.outputs['Z'], node_ramp.inputs['Factor'])

links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_ramp.outputs['Color'], node_mix.inputs['A'])
links.new(node_noise.outputs['Color'], node_mix.inputs['B'])

links.new(node_mix.outputs['Result'], node_bsdf.inputs['Base Color'])

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.25
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.25

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.04, 0.015, 0.01)

node_bsdf.inputs['Roughness'].default_value = 0.68

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

coral_obj.data.materials.append(mat)

coral_obj.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj
