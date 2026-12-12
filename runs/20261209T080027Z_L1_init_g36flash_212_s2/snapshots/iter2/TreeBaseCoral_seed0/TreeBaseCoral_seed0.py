import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def build_tree_coral():
    random.seed(42)
    
    curve_data = bpy.data.curves.new('CoralSkeletonCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 4
    
    coral_obj = bpy.data.objects.new('TreeCoral', curve_data)
    bpy.context.collection.objects.link(coral_obj)
    
    all_branches = []
    
    def add_branch_path(points, radii):
        all_branches.append((points, radii))
        
    def generate_branch(start_pos, direction, length, r_start, r_end, depth, max_depth):
        num_steps = 5
        step_len = length / num_steps
        
        path = [start_pos.copy()]
        radii = [r_start]
        
        curr_pos = start_pos.copy()
        curr_dir = direction.normalized()
        
        up = Vector((0, 0, 1))
        if abs(curr_dir.z) > 0.85:
            up = Vector((1, 0, 0))
            
        side1 = curr_dir.cross(up).normalized()
        side2 = curr_dir.cross(side1).normalized()
        
        for i in range(1, num_steps + 1):
            t = i / num_steps
            
            # Curve slightly upward and randomly outward
            upward_bias = Vector((0, 0, 0.06))
            noise_dir = (side1 * random.uniform(-0.07, 0.07) + side2 * random.uniform(-0.07, 0.07))
            curr_dir = (curr_dir + upward_bias + noise_dir).normalized()
            
            curr_pos = curr_pos + curr_dir * step_len
            r = r_start * (1.0 - t) + r_end * t
            
            path.append(curr_pos.copy())
            radii.append(r)
            
            # Spawn small lateral nodules/verrucae along the branch (with sturdy minimum radius)
            if depth >= 1 and random.random() < 0.4:
                nodule_angle = random.uniform(0, 2 * math.pi)
                nodule_vec = (side1 * math.cos(nodule_angle) + side2 * math.sin(nodule_angle) + curr_dir * 0.2).normalized()
                nodule_len = r * random.uniform(1.4, 2.5)
                nodule_end = curr_pos + nodule_vec * nodule_len
                add_branch_path([curr_pos.copy(), nodule_end], [max(0.014, r * 0.7), max(0.010, r * 0.35)])
                
        add_branch_path(path, radii)
        
        if depth < max_depth:
            if depth == 0:
                num_children = random.choice([3, 4])
            elif depth == 1:
                num_children = random.choice([3, 4])
            elif depth == 2:
                num_children = random.choice([2, 3])
            else:
                num_children = random.choice([2, 3])
                
            base_angle = math.radians(random.uniform(28, 48))
            
            for c in range(num_children):
                angle_offset = (2.0 * math.pi * c / num_children) + random.uniform(-0.3, 0.3)
                rot_axis = side1 * math.cos(angle_offset) + side2 * math.sin(angle_offset)
                rot_matrix = Matrix.Rotation(base_angle * random.uniform(0.85, 1.15), 3, rot_axis)
                
                child_dir = (rot_matrix @ curr_dir).normalized()
                
                # Push branches outward radially from center Z axis for sprawling footprint
                horiz_dist = Vector((curr_pos.x, curr_pos.y, 0))
                if horiz_dist.length > 0.02:
                    child_dir = (child_dir + horiz_dist.normalized() * 0.22).normalized()
                    
                child_len = length * random.uniform(0.72, 0.86)
                child_r_start = r_end * random.uniform(0.85, 0.95)
                child_r_end = max(0.014, child_r_start * random.uniform(0.55, 0.72))
                
                generate_branch(curr_pos, child_dir, child_len, child_r_start, child_r_end, depth + 1, max_depth)
        else:
            # Tip corallite cluster (ensuring tips are thick enough to fuse seamlessly)
            num_tips = random.choice([2, 3, 4])
            for _ in range(num_tips):
                tip_dir = (curr_dir + Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(0.1, 0.4)))).normalized()
                tip_len = r_end * random.uniform(1.8, 3.2)
                tip_end = curr_pos + tip_dir * tip_len
                add_branch_path([curr_pos.copy(), tip_end], [max(0.014, r_end * 0.75), 0.010])

    # 1. Base holdfast roots on the ground
    num_roots = 8
    for i in range(num_roots):
        angle = (2 * math.pi * i / num_roots) + random.uniform(-0.15, 0.15)
        dir_vec = Vector((math.cos(angle), math.sin(angle), 0.08)).normalized()
        p0 = Vector((0, 0, 0.02))
        p1 = p0 + dir_vec * 0.18 + Vector((0, 0, -0.01))
        p2 = p0 + dir_vec * 0.36 + Vector((0, 0, -0.02))
        add_branch_path([p0, p1, p2], [0.16, 0.11, 0.04])

    # 2. Main trunk branching structure
    num_trunks = 6
    for i in range(num_trunks):
        angle = (2 * math.pi * i / num_trunks) + random.uniform(-0.25, 0.25)
        tilt = math.radians(random.uniform(25, 45))
        dir_vec = Vector((math.sin(tilt) * math.cos(angle), math.sin(tilt) * math.sin(angle), math.cos(tilt))).normalized()
        
        generate_branch(
            start_pos=Vector((0, 0, 0.04)),
            direction=dir_vec,
            length=0.38,
            r_start=0.13,
            r_end=0.085,
            depth=0,
            max_depth=4
        )
        
    # Build curve splines
    for path, radii in all_branches:
        spline = curve_data.splines.new('POLY')
        spline.points.add(len(path) - 1)
        for i, (p, r) in enumerate(zip(path, radii)):
            spline.points[i].co = (p.x, p.y, p.z, 1.0)
            spline.points[i].radius = r

    # Select object
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    # Convert to mesh
    bpy.ops.object.convert(target='MESH')

    # Apply Voxel Remesh with high resolution to merge overlapping tubes into seamless coral geometry
    remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.009
    remesh_mod.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # Clean up any loose disconnected floating fragments via BMesh component analysis
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    islands = []
    visited_faces = set()

    for face in bm.faces:
        if face in visited_faces:
            continue
        island = []
        stack = [face]
        visited_faces.add(face)
        while stack:
            f = stack.pop()
            island.append(f)
            for edge in f.edges:
                for n_face in edge.link_faces:
                    if n_face not in visited_faces:
                        visited_faces.add(n_face)
                        stack.append(n_face)
        islands.append(island)

    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        faces_to_delete = []
        for isl in islands[1:]:
            faces_to_delete.extend(isl)
        bmesh.ops.delete(bm, geom=faces_to_delete, context='FACES')
        bm.to_mesh(coral_obj.data)
        coral_obj.data.update()

    bm.free()

    # Smooth pass
    smooth_mod = coral_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    # Subtle organic surface noise displacement
    disp_mod = coral_obj.modifiers.new(name="Displace", type='DISPLACE')
    tex = bpy.data.textures.new("CoralSurfaceNoise", type='CLOUDS')
    tex.noise_scale = 0.04
    tex.noise_depth = 3
    disp_mod.texture = tex
    disp_mod.strength = 0.005
    bpy.ops.object.modifier_apply(modifier=disp_mod.name)

    # Subdivision surface for high fidelity finish
    subsurf_mod = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 1
    bpy.ops.object.modifier_apply(modifier=subsurf_mod.name)

    # Shade smooth
    bpy.ops.object.shade_smooth()

def main():
    clear_scene()
    build_tree_coral()

if __name__ == '__main__':
    main()