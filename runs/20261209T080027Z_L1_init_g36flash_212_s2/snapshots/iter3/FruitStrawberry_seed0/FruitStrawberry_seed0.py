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
    node_noise = nodes.new('ShaderNodeTexNoise')
    node_noise.inputs['Scale'].default_value = 8.0
    node_noise.inputs['Detail'].default_value = 3.0
    
    node_ramp = nodes.new('ShaderNodeValToRGB')
    node_ramp.color_ramp.elements[0].position = 0.15
    node_ramp.color_ramp.elements[0].color = (0.92, 0.35, 0.22, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.75
    node_ramp.color_ramp.elements[1].color = (0.78, 0.04, 0.06, 1.0)
    
    links.new(node_texcoord.outputs['Generated'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Fac'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.18
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.12
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.12
        
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_seed_material():
    mat = bpy.data.materials.new(name="M_Strawberry_Seed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.94, 0.90, 0.72, 1.0)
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
    node_bsdf.inputs['Base Color'].default_value = (0.12, 0.50, 0.08, 1.0)
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.40
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.10
        
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def strawberry_profile(x0, y0, z0):
    h = (z0 + 1.0) * 0.5
    h = max(0.0001, min(0.9999, h))
    
    if h <= 0.75:
        r_factor = (h / 0.75) ** 0.60
        R = 1.25 * r_factor * (1.0 - 0.25 * h)
    else:
        t_top = (h - 0.75) / 0.25
        R_shoulder = 1.25 * (1.0 - 0.25 * 0.75)
        R = R_shoulder * math.sqrt(max(0.0, 1.0 - t_top ** 1.8))
        
    r_xy = math.sqrt(x0 * x0 + y0 * y0)
    if r_xy < 1e-6:
        dir_x, dir_y = 1.0, 0.0
    else:
        dir_x, dir_y = x0 / r_xy, y0 / r_xy
        
    px = dir_x * R
    py = dir_y * R
    
    H = 2.2
    pz = (h - 0.45) * H
    
    dist_from_axis = math.sqrt(px * px + py * py)
    if h > 0.65:
        dip = 0.20 * math.exp(- (dist_from_axis / 0.35) ** 2)
        pz -= dip
        
    return Vector((px, py, pz))

def get_strawberry_point_and_normal(x0, y0, z0, eps=1e-4):
    p0 = Vector((x0, y0, z0)).normalized()
    p_center = strawberry_profile(p0.x, p0.y, p0.z)
    
    up = Vector((0, 0, 1)) if abs(p0.z) < 0.9 else Vector((1, 0, 0))
    t1 = p0.cross(up).normalized()
    t2 = p0.cross(t1).normalized()
    
    p1 = (p0 + t1 * eps).normalized()
    p2 = (p0 + t2 * eps).normalized()
    
    pos1 = strawberry_profile(p1.x, p1.y, p1.z)
    pos2 = strawberry_profile(p2.x, p2.y, p2.z)
    
    v1 = pos1 - p_center
    v2 = pos2 - p_center
    
    normal = v1.cross(v2)
    if normal.length < 1e-6:
        normal = p0
    else:
        normal.normalize()
        if normal.dot(p0) < 0:
            normal = -normal
            
    return p_center, normal

def generate_seed_transforms(num_seeds=230):
    seeds = []
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0
    for i in range(num_seeds):
        t = (i + 0.5) / num_seeds
        z_sph = 0.76 - 1.62 * t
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
    
    dimple_r = 0.085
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
            disp = -0.035 * (1.0 - 3.0*u*u + 2.0*u**3) + 0.025 * (u**2) * ((1.0 - u)**2)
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
        template_verts.append(Vector((x * 0.016 * taper, y * 0.028, z * 0.014)))
        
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
        
        seed_pos = pos - N * 0.008
        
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

def build_calyx(calyx_material):
    bm_calyx = bmesh.new()
    random.seed(42)
    
    num_main = 6
    num_sec = 6
    sepals_config = []
    
    for i in range(num_main):
        angle = i * (2.0 * math.pi / num_main) + random.uniform(-0.05, 0.05)
        length = random.uniform(0.80, 0.95)
        width = random.uniform(0.48, 0.56)
        curl = random.uniform(0.12, 0.20)
        sepals_config.append((angle, length, width, curl, 0))
        
    for i in range(num_sec):
        angle = (i + 0.5) * (2.0 * math.pi / num_sec) + random.uniform(-0.05, 0.05)
        length = random.uniform(0.55, 0.70)
        width = random.uniform(0.32, 0.40)
        curl = random.uniform(0.08, 0.15)
        sepals_config.append((angle, length, width, curl, 1))
        
    for angle, length, width, curl, tier in sepals_config:
        rows, cols = 16, 9
        grid_verts = []
        
        for r in range(rows):
            u_frac = r / (rows - 1)
            dist_r = 0.03 + length * u_frac
            
            w_shape = math.sin((u_frac ** 0.55) * math.pi)
            serration = 0.07 * math.sin(7.0 * math.pi * u_frac) * (1.0 - u_frac) * u_frac
            curr_width = max(0.015, width * w_shape + serration)
            
            row_nodes = []
            for c in range(cols):
                v_frac = (c / (cols - 1)) * 2.0 - 1.0
                
                cos_a, sin_a = math.cos(angle), math.sin(angle)
                px = cos_a * dist_r - sin_a * (v_frac * curr_width * 0.5)
                py = sin_a * dist_r + cos_a * (v_frac * curr_width * 0.5)
                
                r_2d = math.sqrt(px * px + py * py)
                r_max = 1.20
                r_norm = min(0.999, r_2d / r_max)
                z_sph = math.sqrt(max(0.001, 1.0 - r_norm * r_norm))
                
                dir_x = (px / r_2d) * r_norm if r_2d > 1e-6 else 0.0
                dir_y = (py / r_2d) * r_norm if r_2d > 1e-6 else 0.0
                
                surf_pos, surf_norm = get_strawberry_point_and_normal(dir_x, dir_y, z_sph)
                
                crease = -0.012 * (1.0 - v_frac * v_frac)
                offset = 0.014 - 0.005 * tier + crease
                
                curl_offset = Vector((0, 0, 0))
                if u_frac > 0.6:
                    t_c = (u_frac - 0.6) / 0.4
                    curl_dir = (surf_norm + Vector((0, 0, 0.6))).normalized()
                    curl_offset = curl_dir * (curl * (t_c ** 1.8))
                    
                pos = surf_pos + surf_norm * offset + curl_offset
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
    mod_solid.thickness = 0.015
    mod_solid.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2
    
    return obj

def build_stem(z_top_pit, stem_material):
    bm = bmesh.new()
    
    segments_h = 16
    segments_r = 12
    stem_height = 0.55
    
    grid_rings = []
    for i in range(segments_h + 1):
        t = i / segments_h
        
        x_center = 0.06 * (t ** 1.4)
        y_center = 0.04 * (t ** 1.4)
        z_center = z_top_pit - 0.02 + stem_height * t
        
        if t < 0.15:
            r = 0.075 - 0.020 * (t / 0.15)
        elif t > 0.85:
            r = 0.045 + 0.015 * ((t - 0.85) / 0.15)
        else:
            r = 0.055 - 0.010 * math.sin(math.pi * (t - 0.15) / 0.70)
            
        ring_verts = []
        for j in range(segments_r):
            angle = j * (2 * math.pi / segments_r)
            ridge = 1.0 + 0.05 * math.sin(5.0 * angle)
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
    
    collar_verts = []
    r_collar = 0.11
    z_collar = z_top_pit - 0.02
    for j in range(segments_r):
        angle = j * (2 * math.pi / segments_r)
        collar_verts.append(bm.verts.new((r_collar * math.cos(angle), r_collar * math.sin(angle), z_collar)))
        
    for j in range(segments_r):
        j_next = (j + 1) % segments_r
        v1 = collar_verts[j]
        v2 = collar_verts[j_next]
        v3 = grid_rings[0][j_next]
        v4 = grid_rings[0][j]
        bm.faces.new([v1, v2, v3, v4])
        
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
    
    seed_transforms = generate_seed_transforms(num_seeds=230)
    
    body_obj = build_strawberry_body(mat_body, seed_transforms)
    seeds_obj = build_seeds_object(seed_transforms, mat_seed)
    
    calyx_obj = build_calyx(mat_calyx)
    
    top_pos, _ = get_strawberry_point_and_normal(0, 0, 0.999)
    z_top_pit = top_pos.z
    stem_obj = build_stem(z_top_pit, mat_calyx)
    
    seeds_obj.parent = body_obj
    calyx_obj.parent = body_obj
    stem_obj.parent = body_obj
    
    bpy.context.view_layer.objects.active = body_obj
    body_obj.select_set(True)

main()