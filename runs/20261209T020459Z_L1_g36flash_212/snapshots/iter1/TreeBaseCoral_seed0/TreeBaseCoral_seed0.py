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

def remove_disconnected_islands(obj):
    """Remove any isolated floating geometry components, keeping only the main connected body."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    
    visited = set()
    islands = []
    
    for v in bm.verts:
        if v not in visited:
            island = []
            queue = [v]
            visited.add(v)
            while queue:
                curr = queue.pop()
                island.append(curr)
                for edge in curr.link_edges:
                    other = edge.other_vert(curr)
                    if other not in visited:
                        visited.add(other)
                        queue.append(other)
            islands.append(island)
            
    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        verts_to_delete = []
        for island in islands[1:]:
            verts_to_delete.extend(island)
            
        bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()

def build_tree_coral():
    random.seed(42)
    
    curve_data = bpy.data.curves.new('CoralSkeletonCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 1.0
    curve_data.bevel_resolution = 5
    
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
            
            upward_bias = Vector((0, 0, 0.05))
            noise_dir = (side1 * random.uniform(-0.06, 0.06) + side2 * random.uniform(-0.06, 0.06))
            curr_dir = (curr_dir + upward_bias + noise_dir).normalized()
            
            curr_pos = curr_pos + curr_dir * step_len
            r = r_start * (1.0 - t) + r_end * t
            
            path.append(curr_pos.copy())
            radii.append(r)
            
            # Spawn lateral nodules safely embedded in parent volume
            if depth >= 1 and random.random() < 0.35:
                nodule_angle = random.uniform(0, 2 * math.pi)
                nodule_vec = (side1 * math.cos(nodule_angle) + side2 * math.sin(nodule_angle) + curr_dir * 0.2).normalized()
                nodule_len = r * random.uniform(1.4, 2.2)
                nodule_start = curr_pos - nodule_vec * (r * 0.4)
                nodule_end = curr_pos + nodule_vec * nodule_len
                r_n_base = max(0.012, r * 0.7)
                r_n_tip = max(0.008, r * 0.35)
                add_branch_path([nodule_start, nodule_end], [r_n_base, r_n_tip])
                
        add_branch_path(path, radii)
        
        if depth < max_depth:
            if depth == 0:
                num_children = random.choice([3, 4])
            elif depth == 1:
                num_children = random.choice([3, 4])
            else:
                num_children = random.choice([2, 3])
                
            base_angle = math.radians(random.uniform(28, 46))
            
            for c in range(num_children):
                angle_offset = (2.0 * math.pi * c / num_children) + random.uniform(-0.3, 0.3)
                rot_axis = side1 * math.cos(angle_offset) + side2 * math.sin(angle_offset)
                rot_matrix = Matrix.Rotation(base_angle * random.uniform(0.85, 1.15), 3, rot_axis)
                
                child_dir = (rot_matrix @ curr_dir).normalized()
                
                horiz_dist = Vector((curr_pos.x, curr_pos.y, 0))
                if horiz_dist.length > 0.02:
                    child_dir = (child_dir + horiz_dist.normalized() * 0.22).normalized()
                    
                child_len = length * random.uniform(0.72, 0.86)
                child_r_start = max(0.015, r_end * random.uniform(0.88, 1.0))
                child_r_end = max(0.010, child_r_start * random.uniform(0.6, 0.75))
                # Start child slightly inside parent joint volume
                child_start = curr_pos - child_dir * (r_end * 0.3)
                
                generate_branch(child_start, child_dir, child_len, child_r_start, child_r_end, depth + 1, max_depth)
        else:
            num_tips = random.choice([2, 3, 4])
            for _ in range(num_tips):
                tip_dir = (curr_dir + Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(0.1, 0.4)))).normalized()
                tip_len = r_end * random.uniform(1.8, 3.0)
                tip_start = curr_pos - tip_dir * (r_end * 0.4)
                tip_end = curr_pos + tip_dir * tip_len
                add_branch_path([tip_start, tip_end], [max(0.014, r_end * 0.8), max(0.009, r_end * 0.35)])

    # 1. Base holdfast roots on ground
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
        
    for path, radii in all_branches:
        spline = curve_data.splines.new('POLY')
        spline.points.add(len(path) - 1)
        for i, (p, r) in enumerate(zip(path, radii)):
            spline.points[i].co = (p.x, p.y, p.z, 1.0)
            spline.points[i].radius = r

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    bpy.ops.object.convert(target='MESH')

    # Remesh to fuse all overlapping branch geometry into a single smooth manifold volume
    remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.008
    remesh_mod.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # Clean up any potential floating islands
    remove_disconnected_islands(coral_obj)

    # Post-process smoothing and displacement for organic look
    smooth_mod = coral_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    disp_mod = coral_obj.modifiers.new(name="Displace", type='DISPLACE')
    tex = bpy.data.textures.new("CoralSurfaceNoise", type='CLOUDS')
    tex.noise_scale = 0.04
    tex.noise_depth = 3
    disp_mod.texture = tex
    disp_mod.strength = 0.005
    bpy.ops.object.modifier_apply(modifier=disp_mod.name)

    subsurf_mod = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 1
    bpy.ops.object.modifier_apply(modifier=subsurf_mod.name)

    bpy.ops.object.shade_smooth()

def main():
    clear_scene()
    build_tree_coral()

if __name__ == '__main__':
    main()