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

def add_core_to_bmesh(bm, H, R_max):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    verts = ret['verts']
    for v in verts:
        v.co.x *= R_max * 0.55
        v.co.y *= R_max * 0.55
        v.co.z *= (H * 0.44)
        v.co.z += H * 0.02

def add_drupelet_geometry(bm, pos, norm, scale_fac):
    r_xy = 0.0034 * scale_fac
    r_z = 0.0032 * scale_fac
    
    z_axis = norm.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = z_axis.cross(up).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    roll = random.uniform(0, 2 * math.pi)
    rot_mat = Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z)
    )).to_4x4() @ Matrix.Rotation(roll, 4, 'Z')
    
    trans_mat = Matrix.Translation(pos)
    mat = trans_mat @ rot_mat
    
    ret = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=1.0)
    verts = ret['verts']
    
    for v in verts:
        v.co.x *= r_xy
        v.co.y *= r_xy
        v.co.z *= r_z
        
        # Outer apex dimple
        if v.co.z > 0.3 * r_z:
            dist_xy = math.sqrt(v.co.x**2 + v.co.y**2)
            factor = max(0.0, 1.0 - dist_xy / (r_xy * 0.7))
            v.co.z -= factor * (r_z * 0.18)
            
        # Inner teardrop taper toward core
        if v.co.z < 0:
            t = (-v.co.z) / r_z
            scale = max(0.3, 1.0 - t * 0.45)
            v.co.x *= scale
            v.co.y *= scale
            v.co.z *= 1.25
            
    bmesh.ops.transform(bm, matrix=mat, verts=verts)

def add_style_hair_to_bmesh(bm, base_pos, norm, scale=1.0):
    length = 0.0024 * scale
    r_base = 0.00015 * scale
    r_tip = 0.00004 * scale
    
    segments = 5
    rings = 5
    
    z_axis = norm.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = z_axis.cross(up).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    bend_angle = random.uniform(0, 2 * math.pi)
    bend_dir = x_axis * math.cos(bend_angle) + y_axis * math.sin(bend_angle)
    
    ring_verts = []
    for r in range(rings):
        t = r / (rings - 1)
        r_curr = r_base * (1.0 - t) + r_tip * t
        
        dist = t * length
        bend = (t ** 1.6) * 0.0005 * scale
        
        center = base_pos + z_axis * dist + bend_dir * bend
        
        ring = []
        for s in range(segments):
            angle = s * (2 * math.pi / segments)
            offset = (x_axis * math.cos(angle) + y_axis * math.sin(angle)) * r_curr
            v = bm.verts.new(center + offset)
            ring.append(v)
        ring_verts.append(ring)
        
    for r in range(rings - 1):
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new((
                ring_verts[r][s],
                ring_verts[r][s_next],
                ring_verts[r + 1][s_next],
                ring_verts[r + 1][s]
            ))
            
    bm.faces.new(reversed(ring_verts[-1]))

def create_calyx_and_stem(parent_obj, green_mat, top_z):
    # Stem
    stem_bm = bmesh.new()
    bmesh.ops.create_cone(
        stem_bm,
        cap_ends=True,
        segments=12,
        radius1=0.0015,
        radius2=0.0010,
        depth=0.014
    )
    
    for v in stem_bm.verts:
        v.co.z += 0.005
        bend = (max(0.0, v.co.z) / 0.014)**2 * 0.003
        v.co.x += bend
        
    stem_mesh = bpy.data.meshes.new("StemMesh")
    stem_bm.to_mesh(stem_mesh)
    stem_bm.free()
    
    stem_obj = bpy.data.objects.new("Stem", stem_mesh)
    stem_obj.location = (0, 0, top_z - 0.002)
    stem_obj.data.materials.append(green_mat)
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.parent = parent_obj
    
    for f in stem_obj.data.polygons:
        f.use_smooth = True

    # Calyx Sepals (5 star leaves)
    num_sepals = 5
    for i in range(num_sepals):
        angle = i * (2 * math.pi / num_sepals) + random.uniform(-0.06, 0.06)
        sepal_bm = bmesh.new()
        
        res_x, res_y = 4, 8
        w, l = 0.0035, 0.010
        
        for y_i in range(res_y):
            v_y = (y_i / (res_y - 1))
            w_factor = math.sin(v_y * math.pi)**0.65 * (1.15 - v_y * 0.45)
            for x_i in range(res_x):
                v_x = (x_i / (res_x - 1) - 0.5) * w * w_factor
                curr_l = v_y * l
                drop_z = - (v_y**1.5) * 0.0055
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
        sepal_obj.location = (0, 0, top_z - 0.001)
        sepal_obj.rotation_euler = Euler((math.radians(72 + random.uniform(-4, 4)), 0, angle), 'XYZ')
        sepal_obj.data.materials.append(green_mat)
        
        mod = sepal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        mod.thickness = 0.00035
        
        bpy.context.collection.objects.link(sepal_obj)
        sepal_obj.parent = parent_obj
        
        for f in sepal_obj.data.polygons:
            f.use_smooth = True

def build_blackberry():
    clear_scene()
    
    drupelet_mat = create_blackberry_material()
    stem_mat = create_stem_material()
    style_mat = create_style_material()
    
    root_obj = bpy.data.objects.new("Blackberry", None)
    bpy.context.collection.objects.link(root_obj)
    
    H = 0.028
    R_max = 0.0118
    num_drupelets = 115
    
    drupelet_bm = bmesh.new()
    style_bm = bmesh.new()
    
    # Core internal volume to anchor everything
    add_core_to_bmesh(drupelet_bm, H, R_max)
    
    # Fibonacci distribution of tightly overlapping drupelets
    for i in range(num_drupelets):
        t = (i + 0.5) / num_drupelets
        v = 0.04 + 0.90 * t
        z = (0.5 - v) * H
        
        v_norm = math.sin(v * math.pi)
        envelope = (v_norm ** 0.55) * (0.85 + 0.15 * math.sin(v * math.pi * 0.5))
        
        scale_fac = (0.78 + 0.28 * envelope) * random.uniform(0.94, 1.06)
        r_xy = 0.0034 * scale_fac
        
        r_center = max(0.0005, R_max * envelope - r_xy * 0.65)
        theta = i * 2.39996322972865332
        
        x = r_center * math.cos(theta)
        y = r_center * math.sin(theta)
        pos = Vector((x, y, z))
        
        if r_center > 0.001:
            norm = Vector((x, y, z * 0.4)).normalized()
        else:
            norm = Vector((0, 0, -1.0 if z < 0 else 1.0))
            
        add_drupelet_geometry(drupelet_bm, pos, norm, scale_fac)
        
        # Style hairs anchored deep inside the drupelet volume
        if random.random() < 0.78:
            hair_base = pos + norm * (r_xy * 0.3)
            add_style_hair_to_bmesh(style_bm, hair_base, norm, scale=scale_fac)

    # Finalize drupelets mesh
    drupelets_mesh = bpy.data.meshes.new("Blackberry_Drupelets")
    drupelet_bm.to_mesh(drupelets_mesh)
    drupelet_bm.free()
    
    drupelets_obj = bpy.data.objects.new("Blackberry_Drupelets", drupelets_mesh)
    drupelets_obj.data.materials.append(drupelet_mat)
    bpy.context.collection.objects.link(drupelets_obj)
    drupelets_obj.parent = root_obj
    
    for f in drupelets_obj.data.polygons:
        f.use_smooth = True
        
    subsurf = drupelets_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Finalize styles mesh
    styles_mesh = bpy.data.meshes.new("Blackberry_Styles")
    style_bm.to_mesh(styles_mesh)
    style_bm.free()
    
    styles_obj = bpy.data.objects.new("Blackberry_Styles", styles_mesh)
    styles_obj.data.materials.append(style_mat)
    bpy.context.collection.objects.link(styles_obj)
    styles_obj.parent = root_obj
    
    for f in styles_obj.data.polygons:
        f.use_smooth = True

    # Add stem and calyx sepals
    top_z = H * 0.42
    create_calyx_and_stem(root_obj, stem_mat, top_z)

build_blackberry()
