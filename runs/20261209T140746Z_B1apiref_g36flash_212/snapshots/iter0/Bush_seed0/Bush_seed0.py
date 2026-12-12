import bpy
import math
import random
from mathutils import Vector, Matrix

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
    random.seed(101)
    
    curve_data = bpy.data.curves.new('BushCurveData', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 1.0  # Scales with point radius
    curve_data.bevel_resolution = 3  # 8 sides around tube
    curve_data.resolution_u = 3      # Smoothness along Bezier spline
    
    bush_obj = bpy.data.objects.new('BareDeciduousBush_Curve', curve_data)
    bpy.context.collection.objects.link(bush_obj)
    
    def add_branch_spline(p0_co, p1_co, dir0, dir1, r0, r1):
        spline = curve_data.splines.new('BEZIER')
        spline.bezier_points.add(1)
        
        dist = (p1_co - p0_co).length
        handle_len = dist * 0.38
        
        bp0 = spline.bezier_points[0]
        bp0.co = p0_co
        bp0.handle_right = p0_co + dir0 * handle_len
        bp0.handle_left = p0_co - dir0 * handle_len
        bp0.radius = r0
        
        bp1 = spline.bezier_points[1]
        bp1.co = p1_co
        bp1.handle_left = p1_co - dir1 * handle_len
        bp1.handle_right = p1_co + dir1 * handle_len
        bp1.radius = r1

    def grow(p_start, dir_start, length, r_start, r_end, depth, max_depth):
        wiggle = Vector((
            random.uniform(-0.14, 0.14),
            random.uniform(-0.14, 0.14),
            random.uniform(-0.04, 0.10)
        ))
        dir_end = (dir_start + wiggle).normalized()
        p_end = p_start + dir_end * length
        
        add_branch_spline(p_start, p_end, dir_start, dir_end, r_start, r_end)
        
        if depth >= max_depth:
            return
            
        num_children = 2
        if depth < 3 and random.random() < 0.45:
            num_children = 3
            
        z_ref = Vector((0, 0, 1))
        if abs(dir_end.dot(z_ref)) > 0.9:
            u_axis = Vector((1, 0, 0))
        else:
            u_axis = dir_end.cross(z_ref).normalized()
        v_axis = dir_end.cross(u_axis).normalized()
        
        angle_step = (2.0 * math.pi) / num_children
        phase = random.uniform(0, 2.0 * math.pi)
        
        for i in range(num_children):
            phi = phase + i * angle_step + random.uniform(-0.3, 0.3)
            theta = math.radians(random.uniform(20, 44))
            
            c_dir = (dir_end * math.cos(theta) + (u_axis * math.cos(phi) + v_axis * math.sin(phi)) * math.sin(theta)).normalized()
            
            # Form a dense, rounded dome crown
            radial = Vector((p_end.x, p_end.y, 0))
            dist_xy = radial.length
            if dist_xy > 0.55 and depth >= 2:
                c_dir.z -= 0.14
            else:
                c_dir.z += 0.08
            c_dir = c_dir.normalized()
            
            len_next = length * random.uniform(0.72, 0.84)
            r_next_start = r_end
            r_next_end = max(r_end * random.uniform(0.65, 0.78), 0.001)
            
            grow(p_end, c_dir, len_next, r_next_start, r_next_end, depth + 1, max_depth)
            
            # Fine lateral twigs for extra intricate detail
            if depth >= 2 and random.random() < 0.35:
                side_dir = (c_dir + Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(-0.2, 0.3)))).normalized()
                grow(p_end, side_dir, len_next * 0.5, r_next_start * 0.6, 0.001, max_depth, max_depth)

    # Main multi-stem trunks rising from ground base
    num_trunks = 18
    max_depth = 5
    
    for i in range(num_trunks):
        ang = (2.0 * math.pi * i / num_trunks) + random.uniform(-0.15, 0.15)
        r_offset = random.uniform(0.02, 0.14)
        p_start = Vector((math.cos(ang) * r_offset, math.sin(ang) * r_offset, random.uniform(0.0, 0.05)))
        
        spread = math.radians(random.uniform(15, 52))
        dir_start = Vector((
            math.cos(ang) * math.sin(spread),
            math.sin(ang) * math.sin(spread),
            math.cos(spread)
        )).normalized()
        
        trunk_len = random.uniform(0.35, 0.48)
        r_start = random.uniform(0.035, 0.05)
        r_end = r_start * random.uniform(0.7, 0.78)
        
        grow(p_start, dir_start, trunk_len, r_start, r_end, 0, max_depth)
        
        # Root anchors into ground level
        root_dir = Vector((-dir_start.x * 0.7, -dir_start.y * 0.7, -0.3)).normalized()
        grow(p_start, root_dir, trunk_len * 0.3, r_start * 0.85, 0.004, max_depth - 1, max_depth)

    # Convert evaluated curve geometry into a clean unified Mesh object
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bush_eval = bush_obj.evaluated_get(depsgraph)
    mesh_data = bpy.data.meshes.new_from_object(bush_eval)
    
    mesh_obj = bpy.data.objects.new("BareDeciduousBush", mesh_data)
    bpy.context.collection.objects.link(mesh_obj)
    
    # Remove intermediate curve object
    bpy.data.objects.remove(bush_obj, do_unlink=True)
    
    # Enable smooth shading on all generated polygons
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True
        
    mesh_obj.matrix_world = Matrix.Identity(4)
    
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)

create_bare_deciduous_bush()
