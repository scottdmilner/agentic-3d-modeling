import bpy
import math
import random
from mathutils import Vector

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in list(collection):
            collection.remove(item)
            
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_bare_deciduous_bush():
    clear_scene()
    random.seed(42)
    
    # Create Curve Data and Object
    curve_data = bpy.data.curves.new('BushCurveData', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 1.0  # Scales with point.radius
    curve_data.bevel_resolution = 2  # 6-sided cross section for efficiency
    curve_data.resolution_u = 3      # 3 sub-segments per Bezier spline
    
    bush_obj = bpy.data.objects.new('BareDeciduousBush_Curve', curve_data)
    bpy.context.collection.objects.link(bush_obj)
    
    def grow_branch(p_start, dir_start, length, r_start, r_end, depth, max_depth):
        # Calculate mid perturbation for realistic organic curvature
        wiggle = Vector((
            random.uniform(-0.12, 0.12),
            random.uniform(-0.12, 0.12),
            random.uniform(-0.05, 0.10)
        ))
        dir_mid = (dir_start + wiggle).normalized()
        
        # Calculate end direction and position
        end_wiggle = Vector((
            random.uniform(-0.15, 0.15),
            random.uniform(-0.15, 0.15),
            random.uniform(-0.08, 0.08)
        ))
        dir_end = (dir_mid + end_wiggle).normalized()
        p_end = p_start + (dir_start * 0.4 + dir_mid * 0.3 + dir_end * 0.3).normalized() * length
        
        # Add Bezier Spline
        spline = curve_data.splines.new('BEZIER')
        spline.bezier_points.add(1)
        
        handle_len = length * 0.35
        
        p0 = spline.bezier_points[0]
        p0.co = p_start
        p0.handle_right = p_start + dir_start * handle_len
        p0.handle_left = p_start - dir_start * handle_len
        p0.radius = r_start
        
        p1 = spline.bezier_points[1]
        p1.co = p_end
        p1.handle_left = p_end - dir_end * handle_len
        p1.handle_right = p_end + dir_end * handle_len
        p1.radius = r_end
        
        if depth >= max_depth:
            return
            
        # Branching logic (Bifurcation / Trifurcation)
        num_children = 2
        if depth < 3 and random.random() < 0.5:
            num_children = 3
            
        # Construct orthogonal coordinate frame for branching angles
        z_axis = Vector((0, 0, 1))
        if abs(dir_end.dot(z_axis)) > 0.9:
            ref = Vector((1, 0, 0))
        else:
            ref = z_axis
        u = dir_end.cross(ref).normalized()
        w = dir_end.cross(u).normalized()
        
        angle_step = (2.0 * math.pi) / num_children
        base_phase = random.uniform(0, 2.0 * math.pi)
        
        for i in range(num_children):
            phi = base_phase + i * angle_step + random.uniform(-0.25, 0.25)
            theta = math.radians(random.uniform(22, 42))
            
            # Spread vector relative to parent end direction
            child_dir = (dir_end * math.cos(theta) + (u * math.cos(phi) + w * math.sin(phi)) * math.sin(theta)).normalized()
            
            # Attract slightly toward outward radial vector from bush Z-axis for a full rounded crown
            radial = Vector((p_end.x, p_end.y, 0))
            if radial.length > 0.05:
                child_dir = (child_dir + radial.normalized() * 0.22).normalized()
            
            # Phototropism / Gravity adjustments based on bush envelope
            dist_from_center = math.sqrt(p_end.x**2 + p_end.y**2)
            if dist_from_center > 0.7 and depth >= 3:
                child_dir.z -= 0.12  # Droop outer fine twigs
            else:
                child_dir.z += 0.08  # Growth toward sky
            child_dir = child_dir.normalized()
            
            len_decay = random.uniform(0.72, 0.84)
            r_decay = random.uniform(0.65, 0.78)
            
            grow_branch(
                p_end, child_dir,
                length * len_decay,
                r_end, max(r_end * r_decay, 0.0008),
                depth + 1, max_depth
            )

    # 1. Main Stem Network (Trunks originating near origin base)
    num_trunks = 16
    max_depth = 5
    
    for i in range(num_trunks):
        angle = (2.0 * math.pi * i / num_trunks) + random.uniform(-0.15, 0.15)
        dist_from_origin = random.uniform(0.02, 0.12)
        
        p_start = Vector((
            math.cos(angle) * dist_from_origin,
            math.sin(angle) * dist_from_origin,
            random.uniform(0.0, 0.06)
        ))
        
        # Outward spread angle from center vertical axis
        spread_angle = math.radians(random.uniform(15, 55))
        dir_start = Vector((
            math.cos(angle) * math.sin(spread_angle),
            math.sin(angle) * math.sin(spread_angle),
            math.cos(spread_angle)
        )).normalized()
        
        trunk_length = random.uniform(0.35, 0.48)
        r_start = random.uniform(0.035, 0.05)
        r_end = r_start * random.uniform(0.68, 0.75)
        
        grow_branch(p_start, dir_start, trunk_length, r_start, r_end, 0, max_depth)
        
        # Add root flares anchoring into ground level
        root_dir = Vector((-dir_start.x, -dir_start.y, -0.4)).normalized()
        grow_branch(p_start, root_dir, trunk_length * 0.35, r_start * 0.9, 0.005, max_depth - 1, max_depth)

    # Convert evaluated curve geometry to a clean single Mesh object
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bush_eval = bush_obj.evaluated_get(depsgraph)
    mesh_data = bpy.data.meshes.new_from_object(bush_eval)
    
    mesh_obj = bpy.data.objects.new("BareDeciduousBush", mesh_data)
    bpy.context.collection.objects.link(mesh_obj)
    
    # Clean up intermediate curve object
    bpy.data.objects.remove(bush_obj, do_unlink=True)
    
    # Ensure all face normals are smooth
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True
        
    mesh_obj.matrix_world = Matrix.Identity(4)
    
    # Set as active and selected object
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)

create_bare_deciduous_bush()