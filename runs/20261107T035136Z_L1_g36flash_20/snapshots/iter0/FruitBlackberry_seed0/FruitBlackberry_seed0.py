import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def set_bsdf_prop(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val

def create_blackberry_material():
    mat = bpy.data.materials.new(name="M_Blackberry_Drupelet")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    
    set_bsdf_prop(bsdf, "Base Color", (0.008, 0.001, 0.012, 1.0))
    set_bsdf_prop(bsdf, "Roughness", 0.05)
    set_bsdf_prop(bsdf, "Subsurface Weight", 0.25)
    set_bsdf_prop(bsdf, "Subsurface Radius", (0.05, 0.005, 0.01))
    set_bsdf_prop(bsdf, "Coat Weight", 0.8)
    set_bsdf_prop(bsdf, "Coat Roughness", 0.02)
    set_bsdf_prop(bsdf, "IOR", 1.48)
    set_bsdf_prop(bsdf, "Specular IOR Level", 0.7)
    return mat

def create_stem_material():
    mat = bpy.data.materials.new(name="M_Stem_Calyx")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, "Base Color", (0.12, 0.22, 0.05, 1.0))
    set_bsdf_prop(bsdf, "Roughness", 0.45)
    set_bsdf_prop(bsdf, "Subsurface Weight", 0.15)
    return mat

def create_style_material():
    mat = bpy.data.materials.new(name="M_Pistil_Style")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, "Base Color", (0.35, 0.22, 0.12, 1.0))
    set_bsdf_prop(bsdf, "Roughness", 0.65)
    return mat

def add_drupelet_to_bmesh(bm, transform_mat):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8)
    verts = ret['verts']
    
    for v in verts:
        v.co *= 0.0022
        
    for v in verts:
        z = v.co.z
        dist_xy = math.sqrt(v.co.x**2 + v.co.y**2)
        
        # Outer apex dimple
        if z > 0.0012:
            factor = max(0.0, 1.0 - dist_xy / 0.0012)
            v.co.z -= factor * 0.00035
        
        # Inner side teardrop taper towards core
        if z < 0:
            t = (-z) / 0.0022
            scale = max(0.12, 1.0 - t * 0.55)
            v.co.x *= scale
            v.co.y *= scale
            v.co.z *= 1.25
            
    bmesh.ops.transform(bm, matrix=transform_mat, verts=verts)

def add_hair_to_bmesh(bm, transform_mat):
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=5,
        radius1=0.00014,
        radius2=0.00004,
        depth=0.0020
    )
    verts = ret['verts']
    
    for v in verts:
        v.co.z += 0.0010
        bend = (max(0.0, v.co.z) / 0.0020)**1.4 * 0.0005
        v.co.x += bend
        
    bmesh.ops.transform(bm, matrix=transform_mat, verts=verts)

def create_calyx_and_stem(parent_obj, green_mat, top_z):
    # Stem
    stem_bm = bmesh.new()
    bmesh.ops.create_cone(
        stem_bm,
        cap_ends=True,
        segments=12,
        radius1=0.0013,
        radius2=0.0009,
        depth=0.013
    )
    
    for v in stem_bm.verts:
        v.co.z += 0.0065
        bend = (max(0.0, v.co.z) / 0.013)**2 * 0.0025
        v.co.x += bend
        
    stem_mesh = bpy.data.meshes.new("StemMesh")
    stem_bm.to_mesh(stem_mesh)
    stem_bm.free()
    
    stem_obj = bpy.data.objects.new("Stem", stem_mesh)
    stem_obj.location = (0, 0, top_z - 0.001)
    stem_obj.data.materials.append(green_mat)
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.parent = parent_obj
    
    for f in stem_obj.data.polygons:
        f.use_smooth = True

    # Star Sepals (Calyx)
    num_sepals = 5
    for i in range(num_sepals):
        angle = i * (2 * math.pi / num_sepals) + random.uniform(-0.08, 0.08)
        sepal_bm = bmesh.new()
        
        res_x, res_y = 4, 8
        w, l = 0.0032, 0.0095
        
        for y_i in range(res_y):
            v_y = (y_i / (res_y - 1))
            w_factor = math.sin(v_y * math.pi)**0.65 * (1.15 - v_y * 0.45)
            for x_i in range(res_x):
                v_x = (x_i / (res_x - 1) - 0.5) * w * w_factor
                curr_l = v_y * l
                drop_z = - (v_y**1.7) * 0.0048
                v_z = drop_z - abs(v_x) * 0.35
                sepal_bm.verts.new((v_x, curr_l, v_z))
                
        sepal_bm.verts.ensure_lookup_table()
        
        for y_i in range(res_y - 1):
            for x_i in range(res_x - 1):
                i0 = y_i * res_x + x_i
                i1 = i0 + 1
                i2 = (y_i + 1) * res_x + x_i + 1
                i3 = (y_i + 1) * res_x + x_i
                sepal_bm.faces.new((
                    sepal_bm.verts[i0],
                    sepal_bm.verts[i1],
                    sepal_bm.verts[i2],
                    sepal_bm.verts[i3]
                ))
                
        sepal_mesh = bpy.data.meshes.new(f"SepalMesh_{i}")
        sepal_bm.to_mesh(sepal_mesh)
        sepal_bm.free()
        
        sepal_obj = bpy.data.objects.new(f"Sepal_{i}", sepal_mesh)
        sepal_obj.location = (0, 0, top_z - 0.0005)
        sepal_obj.rotation_euler = Euler((math.radians(68 + random.uniform(-4, 4)), 0, angle), 'XYZ')
        sepal_obj.data.materials.append(green_mat)
        
        mod = sepal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        mod.thickness = 0.00028
        
        bpy.context.collection.objects.link(sepal_obj)
        sepal_obj.parent = parent_obj
        
        for f in sepal_obj.data.polygons:
            f.use_smooth = True

def create_style_hairs(parent_obj, hair_points, style_mat):
    combined_bm = bmesh.new()
    
    for pt, normal in hair_points:
        z_axis = normal.normalized()
        rand_vec = Vector((random.uniform(-1,1), random.uniform(-1,1), random.uniform(-1,1))).normalized()
        x_axis = z_axis.cross(rand_vec).normalized()
        y_axis = z_axis.cross(x_axis).normalized()
        
        rot_mat = Matrix((
            (x_axis.x, y_axis.x, z_axis.x),
            (x_axis.y, y_axis.y, z_axis.y),
            (x_axis.z, y_axis.z, z_axis.z)
        )).to_4x4()
        
        tilt_mat = Matrix.Rotation(random.uniform(-0.35, 0.35), 4, 'X') @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z')
        trans_mat = Matrix.Translation(pt)
        
        mat = trans_mat @ rot_mat @ tilt_mat
        add_hair_to_bmesh(combined_bm, mat)
        
    final_hair_mesh = bpy.data.meshes.new("Blackberry_Styles")
    combined_bm.to_mesh(final_hair_mesh)
    combined_bm.free()
    
    hair_obj = bpy.data.objects.new("Blackberry_Styles", final_hair_mesh)
    hair_obj.data.materials.append(style_mat)
    bpy.context.collection.objects.link(hair_obj)
    hair_obj.parent = parent_obj
    
    for f in hair_obj.data.polygons:
        f.use_smooth = True

def build_blackberry():
    clear_scene()
    
    drupelet_mat = create_blackberry_material()
    stem_mat = create_stem_material()
    style_mat = create_style_material()
    
    root_obj = bpy.data.objects.new("Blackberry", None)
    bpy.context.collection.objects.link(root_obj)
    
    num_drupelets = 155
    H = 0.033
    R_max = 0.0122
    
    drupelet_bm = bmesh.new()
    hair_points = []
    
    for i in range(num_drupelets):
        t = 0.065 + 0.87 * (i / (num_drupelets - 1))
        z = (0.5 - t) * H
        
        norm_h = 1.0 - t
        envelope = math.sin(norm_h * math.pi)**0.65 * (0.4 + 0.6 * math.sin(norm_h * math.pi * 0.85))
        r = R_max * envelope
        
        theta = i * 2.39996322972865332
        
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        
        pos = Vector((x, y, z))
        
        norm = Vector((x / (R_max**2), y / (R_max**2), z / ((H/2)**2))).normalized()
        
        z_axis = norm
        up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
        x_axis = z_axis.cross(up).normalized()
        y_axis = z_axis.cross(x_axis).normalized()
        
        rot_mat = Matrix((
            (x_axis.x, y_axis.x, z_axis.x),
            (x_axis.y, y_axis.y, z_axis.y),
            (x_axis.z, y_axis.z, z_axis.z)
        )).to_4x4()
        
        roll = random.uniform(0, 2 * math.pi)
        jitter_rot = Matrix.Rotation(roll, 4, 'Z')
        
        scale_fac = (0.7 + 0.35 * envelope) * random.uniform(0.93, 1.07)
        scale_mat = Matrix.Scale(scale_fac, 4)
        
        trans_mat = Matrix.Translation(pos)
        
        transform_mat = trans_mat @ rot_mat @ jitter_rot @ scale_mat
        
        add_drupelet_to_bmesh(drupelet_bm, transform_mat)
        
        if random.random() < 0.72:
            hair_tip = pos + norm * (0.0019 * scale_fac)
            hair_points.append((hair_tip, norm))
            
    final_drupelets_mesh = bpy.data.meshes.new("Blackberry_Drupelets")
    drupelet_bm.to_mesh(final_drupelets_mesh)
    drupelet_bm.free()
    
    drupelets_obj = bpy.data.objects.new("Blackberry_Drupelets", final_drupelets_mesh)
    drupelets_obj.data.materials.append(drupelet_mat)
    bpy.context.collection.objects.link(drupelets_obj)
    drupelets_obj.parent = root_obj
    
    for f in drupelets_obj.data.polygons:
        f.use_smooth = True
        
    subsurf = drupelets_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    top_z = H * 0.435
    create_calyx_and_stem(root_obj, stem_mat, top_z)
    create_style_hairs(root_obj, hair_points, style_mat)

build_blackberry()