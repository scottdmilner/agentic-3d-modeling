import bpy
import bmesh
import math
import random
import numpy as np
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_strawberry_body_material():
    mat = bpy.data.materials.new(name="M_Strawberry_Body")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    node_texcoord = nodes.new('ShaderNodeTexCoord')
    node_separate = nodes.new('ShaderNodeSeparateXYZ')
    
    # Noise for organic mottling
    node_noise = nodes.new('ShaderNodeTexNoise')
    node_noise.inputs['Scale'].default_value = 15.0
    node_noise.inputs['Detail'].default_value = 3.0
    node_noise.inputs['Roughness'].default_value = 0.5
    
    # Blend Z coordinate with Noise
    node_math_scale_noise = nodes.new('ShaderNodeMath')
    node_math_scale_noise.operation = 'MULTIPLY'
    node_math_scale_noise.inputs[1].default_value = 0.18
    
    node_math_add = nodes.new('ShaderNodeMath')
    node_math_add.operation = 'ADD'
    
    # Color Ramp for height + mottling transition
    node_color_ramp = nodes.new('ShaderNodeValToRGB')
    elements = node_color_ramp.color_ramp.elements
    
    # Bottom: Rich Vibrant Red
    elements[0].position = 0.08
    elements[0].color = (0.85, 0.04, 0.08, 1.0)
    
    # Mid-lower: Salmon Red
    elements.new(0.40)
    elements[1].position = 0.40
    elements[1].color = (0.92, 0.18, 0.22, 1.0)
    
    # Upper body: Soft Peachy-Pink
    elements.new(0.78)
    elements[2].position = 0.78
    elements[2].color = (0.96, 0.42, 0.38, 1.0)
    
    # Crown near stem: Brown-Orange Mottled Patches
    elements.new(0.92)
    elements[3].position = 0.92
    elements[3].color = (0.48, 0.28, 0.12, 1.0)
    
    # Connections
    links.new(node_texcoord.outputs['Generated'], node_separate.inputs['Vector'])
    links.new(node_texcoord.outputs['Generated'], node_noise.inputs['Vector'])
    
    links.new(node_noise.outputs['Fac'], node_math_scale_noise.inputs[0])
    links.new(node_separate.outputs['Z'], node_math_add.inputs[0])
    links.new(node_math_scale_noise.outputs['Value'], node_math_add.inputs[1])
    
    links.new(node_math_add.outputs['Value'], node_color_ramp.inputs['Fac'])
    links.new(node_color_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.16
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.25
    if 'Subsurface Color' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Color'].default_value = (0.9, 0.1, 0.1, 1.0)
        
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_seed_material():
    mat = bpy.data.materials.new(name="M_Strawberry_Seed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.92, 0.88, 0.62, 1.0)
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.35
        
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_calyx_material():
    mat = bpy.data.materials.new(name="M_Strawberry_Calyx")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.12, 0.42, 0.08, 1.0)
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.40
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.12
        
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def strawberry_profile(x0, y0, z0):
    h = (z0 + 1.0) / 2.0
    h = max(0.0001, min(0.9999, h))
    
    # Smooth iconic strawberry shape tapering to bottom tip
    R = 1.28 * (h ** 0.58) * ((1.0 - h) ** 0.40) * (1.0 + 0.30 * h)
    
    r_xy = math.sqrt(x0 * x0 + y0 * y0)
    if r_xy < 1e-6:
        dir_x, dir_y = 1.0, 0.0
    else:
        dir_x, dir_y = x0 / r_xy, y0 / r_xy
        
    px = dir_x * R
    py = dir_y * R
    
    H = 2.2
    pz = (h - 0.48) * H
    
    # Indentation at stem crown
    if h > 0.88:
        dep = ((h - 0.88) / 0.12) ** 2
        pz -= 0.14 * dep
        
    return Vector((px, py, pz))

def get_strawberry_point_and_normal(x0, y0, z0, eps=1e-4):
    theta = math.acos(max(-1.0, min(1.0, z0)))
    phi = math.atan2(y0, x0)
    
    p = strawberry_profile(x0, y0, z0)
    
    t1 = max(0.0001, theta - eps)
    t2 = min(math.pi - 0.0001, theta + eps)
    p_t1 = strawberry_profile(math.sin(t1)*math.cos(phi), math.sin(t1)*math.sin(phi), math.cos(t1))
    p_t2 = strawberry_profile(math.sin(t2)*math.cos(phi), math.sin(t2)*math.sin(phi), math.cos(t2))
    v_theta = p_t2 - p_t1
    
    p_p1 = strawberry_profile(math.sin(theta)*math.cos(phi - eps), math.sin(theta)*math.sin(phi - eps), math.cos(theta))
    p_p2 = strawberry_profile(math.sin(theta)*math.cos(phi + eps), math.sin(theta)*math.sin(phi + eps), math.cos(theta))
    v_phi = p_p2 - p_p1
    
    normal = v_phi.cross(v_theta)
    if normal.length < 1e-6:
        normal = Vector((x0, y0, z0))
    else:
        normal.normalize()
        
    return p, normal

def generate_seed_transforms(num_seeds=220):
    seeds = []
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0
    for i in range(num_seeds):
        t = (i + 0.5) / num_seeds
        # Avoid placing seeds at the extreme tip to prevent ugly clumping
        z_sph = 0.80 - 1.62 * t
        if z_sph < -0.88:
            continue
            
        r_sph = math.sqrt(max(0.0, 1.0 - z_sph * z_sph))
        phi = 2.0 * math.pi * i / golden_ratio
        
        x_sph = r_sph * math.cos(phi)
        y_sph = r_sph * math.sin(phi)
        
        pos, normal = get_strawberry_point_and_normal(x_sph, y_sph, z_sph)
        seeds.append((pos, normal))
    return seeds

def build_strawberry_body(body_material, seed_transforms):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=64, radius=1.0)
    
    for v in bm.verts:
        norm_v = v.co.normalized()
        v.co = strawberry_profile(norm_v.x, norm_v.y, norm_v.z)
        
    mesh = bpy.data.meshes.new("Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    verts = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get('co', verts.ravel())
    
    seed_positions = np.array([s[0] for s in seed_transforms], dtype=np.float32)
    seed_normals = np.array([s[1] for s in seed_transforms], dtype=np.float32)
    
    dimple_r = 0.082
    dimple_r_sq = dimple_r * dimple_r
    new_verts = verts.copy()
    
    for i in range(len(verts)):
        v = verts[i]
        dists_sq = np.sum((seed_positions - v)**2, axis=1)
        min_idx = np.argmin(dists_sq)
        min_d_sq = dists_sq[min_idx]
        
        if min_d_sq < dimple_r_sq:
            d = math.sqrt(min_d_sq)
            u = d / dimple_r
            disp = -0.026 * (1.0 - 3.0*u*u + 2.0*u**3) + 0.015 * (u**2) * ((1.0 - u)**2)
            sn = seed_normals[min_idx]
            new_verts[i] += sn * disp
            
    mesh.vertices.foreach_set('co', new_verts.ravel())
    mesh.update()
    
    obj = bpy.data.objects.new("Strawberry_Body", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(body_material)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2
    
    return obj

def build_seeds_object(seed_transforms, seed_material):
    bm_all = bmesh.new()
    
    bm_template = bmesh.new()
    bmesh.ops.create_uvsphere(bm_template, u_segments=10, v_segments=8, radius=1.0)
    template_verts = []
    for v in bm_template.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        taper = 1.0 - 0.35 * (y + 1.0) / 2.0
        template_verts.append(Vector((x * 0.014 * taper, y * 0.024, z * 0.012)))
        
    template_faces = [[v.index for v in f.verts] for f in bm_template.faces]
    bm_template.free()
    
    for pos, norm in seed_transforms:
        N = norm.normalized()
        up = Vector((0, 0, 1))
        up_tangent = up - up.dot(N) * N
        if up_tangent.length < 1e-5:
            up_tangent = Vector((0, 1, 0))
        else:
            up_tangent.normalize()
        side_tangent = up_tangent.cross(N).normalized()
        
        rot_mat = Matrix([
            [side_tangent.x, up_tangent.x, N.x],
            [side_tangent.y, up_tangent.y, N.y],
            [side_tangent.z, up_tangent.z, N.z]
        ])
        
        seed_pos = pos - N * 0.005
        
        new_verts = []
        for tv in template_verts:
            co = rot_mat @ tv + seed_pos
            new_verts.append(bm_all.verts.new(co))
            
        for tf in template_faces:
            try:
                bm_all.faces.new([new_verts[idx] for idx in tf])
            except ValueError:
                pass
                
    mesh = bpy.data.meshes.new("Strawberry_Seeds_Mesh")
    bm_all.to_mesh(mesh)
    bm_all.free()
    
    obj = bpy.data.objects.new("Strawberry_Seeds", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(seed_material)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def build_calyx(z_top, calyx_material):
    bm_calyx = bmesh.new()
    random.seed(42)
    
    num_major = 7
    num_minor = 7
    sepals = []
    
    for i in range(num_major):
        angle = i * (2 * math.pi / num_major) + random.uniform(-0.06, 0.06)
        length = random.uniform(0.68, 0.82)
        width = random.uniform(0.32, 0.38)
        curl = random.uniform(0.12, 0.22)
        sepals.append((angle, length, width, curl, 0))
        
    for i in range(num_minor):
        angle = (i + 0.5) * (2 * math.pi / num_minor) + random.uniform(-0.06, 0.06)
        length = random.uniform(0.42, 0.55)
        width = random.uniform(0.20, 0.26)
        curl = random.uniform(0.06, 0.14)
        sepals.append((angle, length, width, curl, 1))
        
    rows, cols = 14, 8
    for angle, length, width, curl, tier in sepals:
        grid_verts = []
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        rad_dir = Vector((cos_a, sin_a, 0))
        tang_dir = Vector((-sin_a, cos_a, 0))
        
        for r in range(rows):
            v_frac = r / (rows - 1)
            dist = 0.03 + length * v_frac
            
            z_surf = z_top - 0.36 * (dist ** 1.5)
            z_lift = curl * (v_frac ** 2.2)
            z_pos = z_surf + z_lift + (0.010 if tier == 0 else 0.004)
            
            w_factor = math.sin(math.pi * (v_frac ** 0.45)) * (1.0 - 0.82 * (v_frac ** 1.1))
            w_serration = 0.09 * math.sin(8.0 * math.pi * v_frac) * v_frac
            curr_width = width * max(0.02, w_factor + w_serration)
            
            row_nodes = []
            for c in range(cols):
                u_frac = (c / (cols - 1)) * 2.0 - 1.0
                v_fold = 0.03 * (1.0 - abs(u_frac))
                crinkle = 0.012 * math.sin(6.0 * math.pi * v_frac + u_frac * 4.0)
                
                pos = rad_dir * dist + tang_dir * (u_frac * curr_width * 0.5)
                pos.z = z_pos + v_fold + crinkle
                
                row_nodes.append(bm_calyx.verts.new(pos))
            grid_verts.append(row_nodes)
            
        for r in range(rows - 1):
            for c in range(cols - 1):
                v1 = grid_verts[r][c]
                v2 = grid_verts[r][c+1]
                v3 = grid_verts[r+1][c+1]
                v4 = grid_verts[r+1][c]
                bm_calyx.faces.new([v1, v2, v3, v4])
                
    mesh = bpy.data.meshes.new("Calyx_Mesh")
    bm_calyx.to_mesh(mesh)
    bm_calyx.free()
    
    obj = bpy.data.objects.new("Strawberry_Calyx", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(calyx_material)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.018
    mod_solid.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2
    
    return obj

def build_stem(z_top, stem_material):
    bm = bmesh.new()
    
    segments_h = 16
    segments_r = 12
    stem_height = 0.48
    
    grid_rings = []
    for i in range(segments_h + 1):
        t = i / segments_h
        
        x_center = 0.08 * (t ** 1.5)
        y_center = 0.05 * (t ** 1.5)
        z_center = z_top - 0.02 + stem_height * t
        
        r = 0.058 * (1.0 - 0.20 * t + 0.25 * (t ** 3))
            
        ring_verts = []
        for j in range(segments_r):
            angle = j * (2 * math.pi / segments_r)
            ridge = 1.0 + 0.06 * math.sin(5.0 * angle)
            xr = x_center + r * ridge * math.cos(angle)
            yr = y_center + r * ridge * math.sin(angle)
            zr = z_center
            ring_verts.append(bm.verts.new((xr, yr, zr)))
        grid_rings.append(ring_verts)
        
    for i in range(segments_h):
        for j in range(segments_r):
            j_next = (j + 1) % segments_r
            v1 = grid_rings[i][j]
            v2 = grid_rings[i][j_next]
            v3 = grid_rings[i+1][j_next]
            v4 = grid_rings[i+1][j]
            bm.faces.new([v1, v2, v3, v4])
            
    top_ring = grid_rings[-1]
    bm.faces.new(top_ring)
    
    mesh = bpy.data.meshes.new("Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Strawberry_Stem", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(stem_material)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2
    
    return obj

def main():
    clear_scene()
    
    mat_body = create_strawberry_body_material()
    mat_seed = create_seed_material()
    mat_calyx = create_calyx_material()
    
    seed_transforms = generate_seed_transforms(num_seeds=220)
    
    body_obj = build_strawberry_body(mat_body, seed_transforms)
    seeds_obj = build_seeds_object(seed_transforms, mat_seed)
    
    top_pos, _ = get_strawberry_point_and_normal(0, 0, 0.999)
    z_top = top_pos.z
    
    calyx_obj = build_calyx(z_top, mat_calyx)
    stem_obj = build_stem(z_top, mat_calyx)
    
    seeds_obj.parent = body_obj
    calyx_obj.parent = body_obj
    stem_obj.parent = body_obj
    
    bpy.context.view_layer.objects.active = body_obj
    body_obj.select_set(True)

main()