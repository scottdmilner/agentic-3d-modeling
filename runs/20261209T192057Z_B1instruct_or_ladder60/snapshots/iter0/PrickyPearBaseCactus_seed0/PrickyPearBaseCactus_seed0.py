import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in list(block):
            block.remove(item)

def get_white_material():
    mat = bpy.data.materials.new(name="WhiteBaseMesh")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
    return mat

def create_pad_object(name, length, width, thickness, bend_x, bend_y):
    # Start from a unit cube and apply subdivision surface to obtain a smooth quad spherical cage
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    pad_obj = bpy.context.active_object
    pad_obj.name = name
    
    subsurf = pad_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=subsurf.name)
    
    mesh = pad_obj.data
    z_coords = [v.co.z for v in mesh.vertices]
    min_z, max_z = min(z_coords), max(z_coords)
    z_range = max_z - min_z if max_z != min_z else 1.0
    
    # Mathematically deform quad cage into a smooth, pinched elliptical cladode (pad)
    for v in mesh.vertices:
        zn = (v.co.z - min_z) / z_range
        zn = max(0.0, min(1.0, zn))
        
        x0 = max(-1.0, min(1.0, v.co.x))
        y0 = max(-1.0, min(1.0, v.co.y))
        
        # Profile width factor along pad height (narrow base joint, wide body, smooth rounded top)
        fw = (0.22 + 0.78 * math.sin(math.pi * (zn ** 0.75))) * math.sqrt(max(0.001, 1.0 - (zn ** 3.2)))
        
        # Profile thickness factor along pad height
        ft = (0.35 + 0.65 * math.sin(math.pi * (zn ** 0.8))) * math.sqrt(max(0.001, 1.0 - (zn ** 3.2)))
        
        # Edge pinching: squish thickness near lateral margins (x0 = +/- 1)
        edge_pinch = math.sqrt(max(0.08, 1.0 - 0.65 * (x0 ** 2)))
        
        nx = x0 * (width * 0.5) * fw
        ny = y0 * (thickness * 0.5) * ft * edge_pinch
        nz = zn * length
        
        # Organic curvature along height
        nx += bend_x * (zn ** 2) * length
        ny += bend_y * (zn ** 2) * length
        
        v.co = Vector((nx, ny, nz))
        
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return pad_obj

def create_fruit_object(name):
    # Create small fruit/bud geometry for upper pad rims
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    fruit_obj = bpy.context.active_object
    fruit_obj.name = name
    
    subsurf = fruit_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=subsurf.name)
    
    mesh = fruit_obj.data
    z_coords = [v.co.z for v in mesh.vertices]
    min_z, max_z = min(z_coords), max(z_coords)
    z_range = max_z - min_z if max_z != min_z else 1.0
    
    f_length = 0.22
    f_radius = 0.08
    
    for v in mesh.vertices:
        zn = (v.co.z - min_z) / z_range
        x0, y0 = v.co.x, v.co.y
        
        r_factor = math.sin(math.pi * (zn ** 0.6)) * 0.85 + 0.15
        if zn > 0.85:
            r_factor *= (1.0 - 0.25 * ((zn - 0.85) / 0.15))
            
        nx = x0 * f_radius * r_factor
        ny = y0 * f_radius * r_factor
        nz = zn * f_length
        v.co = Vector((nx, ny, nz))
        
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return fruit_obj

def build_prickly_pear():
    clear_scene()
    random.seed(42)
    
    mat = get_white_material()
    all_objects = []
    
    def spawn_branch(depth, parent_matrix, parent_length, parent_width, attach_u):
        scale = (0.86 ** depth) * random.uniform(0.92, 1.08)
        length = 1.4 * scale
        width = 0.75 * scale
        thickness = 0.13 * scale
        
        bend_x = random.uniform(-0.04, 0.04)
        bend_y = random.uniform(-0.05, 0.05)
        
        pad_obj = create_pad_object(f"Pad_d{depth}", length, width, thickness, bend_x, bend_y)
        
        if parent_matrix is None:
            local_matrix = Matrix.Identity(4)
        else:
            zn_att = 0.88
            fw = (0.22 + 0.78 * math.sin(math.pi * (zn_att ** 0.75))) * math.sqrt(max(0.001, 1.0 - (zn_att ** 3.2)))
            
            x_loc = attach_u * (parent_width * 0.5) * fw
            y_loc = random.uniform(-0.01, 0.01)
            z_loc = parent_length * (zn_att - 0.05 * (attach_u ** 2))
            
            local_pos = Vector((x_loc, y_loc, z_loc))
            
            roll = attach_u * math.radians(36) + math.radians(random.uniform(-4, 4))
            pitch = math.radians(random.uniform(-12, 12))
            yaw = math.radians(random.uniform(-15, 15))
            
            local_rot = Euler((pitch, roll, yaw), 'XYZ').to_matrix().to_4x4()
            local_matrix = Matrix.Translation(local_pos) @ local_rot
            
        world_matrix = parent_matrix @ local_matrix if parent_matrix else local_matrix
        pad_obj.matrix_world = world_matrix
        all_objects.append(pad_obj)
        
        # Recursive branching
        if depth < 3:
            if depth == 0:
                children_u = [-0.5, 0.0, 0.5]
            elif depth == 1:
                children_u = [-0.45, 0.45] if random.random() < 0.4 else [-0.48, 0.0, 0.48]
            else:
                children_u = [-0.35, 0.35] if random.random() < 0.6 else [random.choice([-0.25, 0.25])]
                
            for u in children_u:
                spawn_branch(depth + 1, world_matrix, length, width, u)
        
        # Attach fruits to upper pads
        if depth >= 2 and random.random() < 0.55:
            num_fruits = random.randint(1, 3)
            fruit_u_list = random.sample([-0.4, -0.15, 0.15, 0.4], num_fruits)
            for fu in fruit_u_list:
                fruit_obj = create_fruit_object("TunaFruit")
                zn_att = 0.94
                fw = (0.22 + 0.78 * math.sin(math.pi * (zn_att ** 0.75))) * math.sqrt(max(0.001, 1.0 - (zn_att ** 3.2)))
                fx = fu * (width * 0.5) * fw
                fy = 0.0
                fz = length * (zn_att - 0.03 * (fu ** 2))
                
                f_pos = Vector((fx, fy, fz))
                f_roll = fu * math.radians(40)
                f_pitch = math.radians(random.uniform(-10, 10))
                f_rot = Euler((f_pitch, f_roll, 0), 'XYZ').to_matrix().to_4x4()
                
                f_world = world_matrix @ (Matrix.Translation(f_pos) @ f_rot)
                fruit_obj.matrix_world = f_world
                all_objects.append(fruit_obj)

    spawn_branch(0, None, 0, 0, 0)
    
    for obj in all_objects:
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
            
    # Combine all pad segments into a single unified object with clean topology
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objects:
        obj.select_set(True)
        
    main_obj = all_objects[0]
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.join()
    
    main_obj.name = "PricklyPearCactus"
    
    # Align base joint to origin level
    bbox = [main_obj.matrix_world @ Vector(corner) for corner in main_obj.bound_box]
    min_z = min(b.z for b in bbox)
    main_obj.location.z -= min_z
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    
    for poly in main_obj.data.polygons:
        poly.use_smooth = True

build_prickly_pear()