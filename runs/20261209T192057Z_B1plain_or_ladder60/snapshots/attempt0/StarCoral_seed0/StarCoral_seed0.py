import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in block:
            block.remove(item)

def deform_boulder_point(p):
    x, y, z = p.x, p.y, p.z
    rx, ry, rz = 1.35, 1.30, 0.90
    
    disp_x = 0.07 * math.sin(2.3 * y) * math.cos(1.9 * z)
    disp_y = 0.07 * math.cos(2.1 * x) * math.sin(2.2 * z)
    disp_z = 0.05 * math.sin(2.8 * x) * math.cos(2.5 * y)
    
    nx = (x + disp_x) * rx
    ny = (y + disp_y) * ry
    nz = (z + disp_z) * rz
    
    if nz < 0.18:
        factor = max(0.0, (nz - 0.02) / 0.16)
        nz = nz * factor
        if nz <= 0.02:
            nz = 0.0
            
    return Vector((nx, ny, nz))

def build_polyp_template():
    bm = bmesh.new()
    
    n_rings = 8
    n_sectors = 48
    
    profiles = [
        (0.000, -0.004),
        (0.016, -0.022),
        (0.036, -0.010),
        (0.058,  0.012),
        (0.078,  0.026),
        (0.096,  0.008),
        (0.112, -0.008),
        (0.124, -0.018),
    ]
    
    grid_verts = []
    v_center = bm.verts.new((0, 0, profiles[0][1]))
    
    for r_idx in range(1, n_rings):
        r_base, z_base = profiles[r_idx]
        ring_nodes = []
        for s_idx in range(n_sectors):
            angle = 2.0 * math.pi * s_idx / n_sectors
            
            cos_12 = math.cos(12 * angle)
            cos_12_sec = math.cos(12 * angle + math.pi)
            
            p_pri = max(0.0, cos_12) ** 4
            p_sec = max(0.0, cos_12_sec) ** 4
            p_filament = max(0.0, cos_12) ** 14
            
            r_mod = r_base
            z_mod = z_base
            
            if r_idx == 1:
                z_mod += 0.003 * math.cos(24 * angle)
            elif r_idx in (2, 3):
                z_mod += 0.016 * p_pri + 0.008 * p_sec
                r_mod -= 0.005 * p_pri
            elif r_idx == 4:
                z_mod += 0.015 * p_pri + 0.009 * p_sec + 0.007 * p_filament
                r_mod += 0.008 * p_pri + 0.004 * p_sec
            elif r_idx == 5:
                z_mod += 0.010 * p_pri + 0.005 * p_sec
                r_mod += 0.006 * p_pri
            elif r_idx in (6, 7):
                z_mod += 0.004 * p_pri
            
            x = r_mod * math.cos(angle)
            y = r_mod * math.sin(angle)
            v = bm.verts.new((x, y, z_mod))
            ring_nodes.append(v)
        grid_verts.append(ring_nodes)
        
    for s_idx in range(n_sectors):
        s_next = (s_idx + 1) % n_sectors
        bm.faces.new([v_center, grid_verts[0][s_idx], grid_verts[0][s_next]])
        
    for r_idx in range(n_rings - 2):
        r1 = grid_verts[r_idx]
        r2 = grid_verts[r_idx + 1]
        for s_idx in range(n_sectors):
            s_next = (s_idx + 1) % n_sectors
            v1 = r1[s_idx]
            v2 = r1[s_next]
            v3 = r2[s_next]
            v4 = r2[s_idx]
            bm.faces.new([v1, v2, v3, v4])
            
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm

def generate_polyp_transforms(count_target=480, min_dist=0.165):
    random.seed(42)
    transforms = []
    positions = []
    
    num_samples = count_target * 4
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    
    for i in range(num_samples):
        t = i / float(num_samples)
        z = 0.06 + t * 0.93
        rad = math.sqrt(max(0.0, 1.0 - z * z))
        theta = i * golden_angle
        
        p_unit = Vector((rad * math.cos(theta), rad * math.sin(theta), z))
        p_def = deform_boulder_point(p_unit)
        
        if p_def.z < 0.04:
            continue
            
        too_close = False
        for existing_p in positions:
            if (p_def - existing_p).length < min_dist:
                too_close = True
                break
                
        if not too_close:
            positions.append(p_def)
            
            eps = 0.008
            p_dx = deform_boulder_point(p_unit + Vector((eps, 0, 0)))
            p_dy = deform_boulder_point(p_unit + Vector((0, eps, 0)))
            tangent_x = (p_dx - p_def).normalized()
            tangent_y = (p_dy - p_def).normalized()
            normal = tangent_x.cross(tangent_y).normalized()
            if normal.z < 0:
                normal = -normal
                
            rand_angle = random.uniform(0, 2 * math.pi)
            scale_var = random.uniform(0.88, 1.12)
            
            z_axis = normal
            ref = Vector((1, 0, 0)) if abs(z_axis.x) < 0.8 else Vector((0, 1, 0))
            x_axis = z_axis.cross(ref).normalized()
            y_axis = z_axis.cross(x_axis).normalized()
            
            rot_mat = Matrix((x_axis, y_axis, z_axis)).transposed()
            rot_z = Matrix.Rotation(rand_angle, 3, z_axis)
            final_rot = rot_z @ rot_mat
            
            mat = final_rot.to_4x4()
            mat.translation = p_def
            mat = mat @ Matrix.Scale(scale_var, 4)
            
            transforms.append(mat)
            
    return transforms

def create_star_coral():
    clear_scene()
    
    main_bm = bmesh.new()
    
    dome_bm = bmesh.new()
    bmesh.ops.create_icosphere(dome_bm, subdivisions=4, radius=1.0)
    
    for v in dome_bm.verts:
        v.co = deform_boulder_point(v.co)
        
    for v in dome_bm.verts:
        if v.co.z > 0.02:
            coen_noise = 0.008 * math.sin(18 * v.co.x) * math.sin(18 * v.co.y) * math.cos(18 * v.co.z)
            v.co += v.co.normalized() * coen_noise
            
    vert_map = {}
    for v in dome_bm.verts:
        vert_map[v] = main_bm.verts.new(v.co)
    for f in dome_bm.faces:
        face_verts = [vert_map[v] for v in f.verts]
        try:
            main_bm.faces.new(face_verts)
        except ValueError:
            pass
            
    dome_bm.free()
    
    polyp_bm = build_polyp_template()
    transforms = generate_polyp_transforms(count_target=500, min_dist=0.16)
    
    for mat in transforms:
        p_map = {}
        for v in polyp_bm.verts:
            p_map[v] = main_bm.verts.new(mat @ v.co)
        for f in polyp_bm.faces:
            face_verts = [p_map[v] for v in f.verts]
            try:
                main_bm.faces.new(face_verts)
            except ValueError:
                pass
                
    polyp_bm.free()
    
    mesh = bpy.data.meshes.new("StarCoralMesh")
    main_bm.to_mesh(mesh)
    main_bm.free()
    
    mesh.calc_normals_split()
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    coral_obj = bpy.data.objects.new("Star_Coral", mesh)
    bpy.context.collection.objects.link(coral_obj)
    
    mat = bpy.data.materials.new(name="WarmSandyCoral")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (0.86, 0.78, 0.66, 1.0)
        principled.inputs["Roughness"].default_value = 0.75
        
    coral_obj.data.materials.append(mat)
    
    coral_obj.select_set(True)
    bpy.context.view_layer.objects.active = coral_obj

create_star_coral()