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
    node_ramp.color_ramp.elements[0].color = (0.92, 0.35, 0.22, 1.0) # Soft peachy-pink
    node_ramp.color_ramp.elements[1].position = 0.75
    node_ramp.color_ramp.elements[1].color = (0.78, 0.04, 0.06, 1.0) # Deep salmon-red
    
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
    node_bsdf.inputs['Base Color'].default_value = (0.94, 0.90, 0.72, 1.0) # White-cream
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
    node_bsdf.inputs['Base Color'].default_value = (0.12, 0.50, 0.08, 1.0) # Bright green
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.40
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.10
        
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def strawberry_profile(x0, y0, z0):
    h = (z0 + 1.0) / 2.0
    h = max(0.0001, min(0.9999, h))
    
    # Parametric radius equation for classic strawberry silhouette
    R = 1.35 * (h ** 0.65) * ((1.0 - h) ** 0.38) * (1.0 + 0.4 * h)
    
    r_xy = math.sqrt(x0 * x0 + y0 * y0)
    if r_xy < 1e-6:
        dir_x, dir_y = 1.0, 0.0
    else:
        dir_x, dir_y = x0 / r_xy, y0 / r_xy
        
    px = dir_x * R
    py = dir_y * R
    
    H = 2.3
    pz = (h - 0.45) * H
    
    # Top crown central depression
    if h > 0.88:
        dep = ((h - 0.88) / 0.12) ** 2
        pz -= 0.15 * dep * (1.0 - 0.5 * min(1.0, r_xy))
        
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
        z_sph = 0.84 - 1.68 * t
        r_sph = math.sqrt(max(0.0, 1.0 - z_sph * z_sph))
        phi = 2.0 * math.pi * i / golden_ratio
        
        x_sph = r_sph * math.cos(phi)
        y_sph = r_sph * math.sin(phi)
        
        pos, normal = get_strawberry_point_and_normal(x_sph, y_sph, z_sph)
        seeds.append((pos, normal))
    return seeds

def build_strawberry_body(body_material, seed_transforms):
    bm = bmesh.new()
    # Create quad cube and subdivide for pure quad sphere topology (0 triangle poles)
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=19, use_grid_fill=True)
    
    # Deform quad sphere to strawberry shape
    for v in bm.verts:
        norm_v = v.co.normalized()
        v.co = strawberry_profile(norm_v.x, norm_v.y, norm_v.z)
        
    mesh = bpy.data.meshes.new("Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    # Apply procedural dimples near each seed center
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
            disp = -0.032 * (1.0 - 3.0*u*u + 2.0*u**3) + 0.025 * (u**2) * ((1.0 - u)**2)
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
    
    # Create quad-only teardrop template from subdivided cube (24 quads, 0 triangles)
    bm_template = bmesh.new()
    bmesh.ops.create_cube(bm_template, size=2.0)
    bmesh.ops.subdivide_edges(bm_template, edges=bm_template.edges, cuts=1, use_grid_fill=True)
    
    template_verts = []
    for v in bm_template.verts:
        norm = v.co.normalized()
        x, y, z = norm.x, norm.y, norm.z
        taper = 1.0 - 0.4 * (y + 1.0) / 2.0
        template_verts.append(Vector((x * 0.016 * taper, y * 0.028, z * 0.014 * taper)))
        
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
        
        new_verts = [bm_all.verts.new(rot_mat @ tv + seed_pos) for tv in template_verts]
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
    random.seed(101)
    
    # 10 prominent star sepals (alternating outer large and inner interstitial)
    sepals_config = []
    num_sepals = 10
    for k in range(num_sepals):
        angle = k * (2.0 * math.pi / num_sepals) + random.uniform(-0.03, 0.03)
        if k % 2 == 0:
            length = random.uniform(0.52, 0.62)
            width = random.uniform(0.24, 0.28)
            tier = 0
        else:
            length = random.uniform(0.38, 0.46)
            width = random.uniform(0.18, 0.22)
            tier = 1
        sepals_config.append((angle, length, width, tier))
        
    for angle, length, width, tier in sepals_config:
        rows, cols = 12, 5
        grid_verts = []
        
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        rad_dir = Vector((cos_a, sin_a, 0))
        tang_dir = Vector((-sin_a, cos_a, 0))
        
        for r in range(rows):
            v_frac = r / (rows - 1)
            r_dist = 0.04 + length * v_frac
            
            # Follow top strawberry profile curve outward across shoulder
            z_surf = z_top + 0.005 * (1 - tier) - 0.38 * (v_frac ** 1.65)
            # Tip upwards curling
            z_curl = 0.07 * (((v_frac - 0.65) / 0.35) ** 1.8) if v_frac > 0.65 else 0.0
            z_pos = z_surf + z_curl
            
            # Leaf width contour: narrow base, broad mid-leaf, sharp tip
            w_factor = math.sin(math.pi * (v_frac ** 0.55)) * (1.15 - 0.85 * v_frac)
            w_serration = 0.018 * math.sin(7.0 * math.pi * v_frac) * v_frac
            curr_width = width * (w_factor + w_serration)
            
            row_nodes = []
            for c in range(cols):
                u_frac = (c / (cols - 1)) * 2.0 - 1.0 # -1 to 1
                
                # Leaf crinkling and central vein fold
                v_fold = -0.015 * (1.0 - u_frac**2)
                wave = 0.012 * math.sin(4.5 * math.pi * v_frac + u_frac * 2.5)
                
                pos = rad_dir * r_dist + tang_dir * (u_frac * curr_width * 0.5)
                pos.z = z_pos + v_fold + wave
                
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
    mod_solid.thickness = 0.014
    mod_solid.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2
    
    return obj

def build_stem(z_top, stem_material):
    bm = bmesh.new()
    
    segments_h = 16
    grid_res = 4
    stem_height = 0.55
    
    grid_rings = []
    for i in range(segments_h + 1):
        t = i / segments_h
        
        x_center = 0.09 * (t ** 1.6) * math.cos(0.8)
        y_center = 0.09 * (t ** 1.6) * math.sin(0.8)
        z_center = z_top - 0.01 + stem_height * t
        
        if t < 0.15:
            r = 0.080 - 0.030 * (t / 0.15)
        elif t > 0.85:
            r = 0.045 + 0.012 * ((t - 0.85) / 0.15)
        else:
            r = 0.050 - 0.008 * math.sin(math.pi * (t - 0.15) / 0.70)
            
        ring_layer = []
        for gx in range(grid_res):
            u = (gx / (grid_res - 1)) * 2.0 - 1.0
            for gy in range(grid_res):
                v = (gy / (grid_res - 1)) * 2.0 - 1.0
                
                # Circle mapping squircle projection
                xu = u * math.sqrt(1.0 - (v*v)/2.0) if (abs(u) > 1e-5 or abs(v) > 1e-5) else 0.0
                yv = v * math.sqrt(1.0 - (u*u)/2.0) if (abs(u) > 1e-5 or abs(v) > 1e-5) else 0.0
                
                angle = math.atan2(yv, xu) if (xu*xu + yv*yv) > 1e-6 else 0.0
                ridge = 1.0 + 0.05 * math.sin(5.0 * angle)
                
                xr = x_center + r * ridge * xu
                yr = y_center + r * ridge * yv
                zr = z_center
                
                ring_layer.append(bm.verts.new((xr, yr, zr)))
        grid_rings.append(ring_layer)
        
    # Extrude outer quad wall faces along stem
    for i in range(segments_h):
        layer_curr = grid_rings[i]
        layer_next = grid_rings[i+1]
        for gx in range(grid_res - 1):
            for gy in range(grid_res - 1):
                idx00 = gx * grid_res + gy
                idx10 = (gx + 1) * grid_res + gy
                idx11 = (gx + 1) * grid_res + (gy + 1)
                idx01 = gx * grid_res + (gy + 1)
                
                if gx == 0:
                    bm.faces.new([layer_curr[idx00], layer_curr[idx01], layer_next[idx01], layer_next[idx00]])
                if gx == grid_res - 2:
                    bm.faces.new([layer_curr[idx11], layer_curr[idx10], layer_next[idx10], layer_next[idx11]])
                if gy == 0:
                    bm.faces.new([layer_curr[idx10], layer_curr[idx00], layer_next[idx00], layer_next[idx10]])
                if gy == grid_res - 2:
                    bm.faces.new([layer_curr[idx01], layer_curr[idx11], layer_next[idx11], layer_next[idx01]])

    # Quad grid cap at top end (0 n-gons)
    top_layer = grid_rings[-1]
    for gx in range(grid_res - 1):
        for gy in range(grid_res - 1):
            idx00 = gx * grid_res + gy
            idx10 = (gx + 1) * grid_res + gy
            idx11 = (gx + 1) * grid_res + (gy + 1)
            idx01 = gx * grid_res + (gy + 1)
            bm.faces.new([top_layer[idx00], top_layer[idx10], top_layer[idx11], top_layer[idx01]])
            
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