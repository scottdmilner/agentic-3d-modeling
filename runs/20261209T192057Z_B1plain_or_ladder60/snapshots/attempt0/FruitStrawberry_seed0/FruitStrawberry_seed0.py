import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(force_3d_view=True)

def build_strawberry_body():
    n_rings = 80
    n_segments = 120
    
    mesh = bpy.data.meshes.new("Strawberry_Body_Mesh")
    obj = bpy.data.objects.new("Strawberry_Body", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Generate Fibonacci seed positions
    n_seeds = 210
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    seed_data = []
    
    for i in range(n_seeds):
        f = i / (n_seeds - 1)
        t = 0.08 + f * 0.77
        theta = i * golden_angle
        
        r = 0.62 * math.sin(math.pi * (t ** 0.72)) * (1.0 - 0.22 * (t ** 2))
        z = (t - 0.5) * 1.45
        
        if t > 0.8:
            indent = 0.10 * math.exp(-(((1.0 - t) / 0.2) ** 2))
            z -= indent
            
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        pos = Vector((x, y, z))
        
        dt = 0.001
        t_plus = min(0.99, t + dt)
        t_minus = max(0.01, t - dt)
        r_p = 0.62 * math.sin(math.pi * (t_plus ** 0.72)) * (1.0 - 0.22 * (t_plus ** 2))
        z_p = (t_plus - 0.5) * 1.45
        r_m = 0.62 * math.sin(math.pi * (t_minus ** 0.72)) * (1.0 - 0.22 * (t_minus ** 2))
        z_m = (t_minus - 0.5) * 1.45
        
        dr_dt = (r_p - r_m) / (2 * dt)
        dz_dt = (z_p - z_m) / (2 * dt)
        
        dir_u = Vector((dr_dt * math.cos(theta), dr_dt * math.sin(theta), dz_dt)).normalized()
        dir_v = Vector((-math.sin(theta), math.cos(theta), 0)).normalized()
        
        normal = dir_v.cross(dir_u).normalized()
        tangent_down = -dir_u
        binormal = normal.cross(tangent_down).normalized()
        
        seed_data.append({
            'pos': pos,
            'normal': normal,
            'tangent': tangent_down,
            'binormal': binormal
        })
        
    verts_matrix = []
    v_bottom = bm.verts.new(Vector((0, 0, -0.725)))
    
    for r_idx in range(1, n_rings):
        t = r_idx / n_rings
        r = 0.62 * math.sin(math.pi * (t ** 0.72)) * (1.0 - 0.22 * (t ** 2))
        z = (t - 0.5) * 1.45
        
        if t > 0.8:
            indent = 0.12 * ((t - 0.8) / 0.2) ** 2
            z -= indent
            
        ring_verts = []
        for s_idx in range(n_segments):
            theta = (s_idx / n_segments) * 2.0 * math.pi
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            pos = Vector((x, y, z))
            
            disp = 0.0
            for s in seed_data:
                d = (pos - s['pos']).length
                r_dimple = 0.042
                if d < r_dimple:
                    w = 0.5 * (1.0 + math.cos(math.pi * d / r_dimple))
                    disp += 0.015 * w
                    
            if disp > 0:
                inv_norm = Vector((-math.cos(theta), -math.sin(theta), -0.3)).normalized()
                pos += inv_norm * disp
                
            v = bm.verts.new(pos)
            ring_verts.append(v)
        verts_matrix.append(ring_verts)
        
    v_top = bm.verts.new(Vector((0, 0, 0.605)))
    
    for s_idx in range(n_segments):
        s_next = (s_idx + 1) % n_segments
        bm.faces.new([v_bottom, verts_matrix[0][s_next], verts_matrix[0][s_idx]])
        
    for r_idx in range(len(verts_matrix) - 1):
        r1 = verts_matrix[r_idx]
        r2 = verts_matrix[r_idx + 1]
        for s_idx in range(n_segments):
            s_next = (s_idx + 1) % n_segments
            bm.faces.new([r1[s_idx], r1[s_next], r2[s_next], r2[s_idx]])
            
    last_ring = verts_matrix[-1]
    for s_idx in range(n_segments):
        s_next = (s_idx + 1) % n_segments
        bm.faces.new([v_top, last_ring[s_idx], last_ring[s_next]])
        
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    return obj, seed_data

def create_seeds(seed_data):
    mesh = bpy.data.meshes.new("Seeds_Mesh")
    obj = bpy.data.objects.new("Strawberry_Seeds", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    offset_z = -0.003
    
    for s in seed_data:
        pos = s['pos']
        norm = s['normal']
        tangent = s['tangent']
        binormal = s['binormal']
        
        mat_rot = Matrix((
            (binormal.x, tangent.x, norm.x, pos.x),
            (binormal.y, tangent.y, norm.y, pos.y),
            (binormal.z, tangent.z, norm.z, pos.z),
            (0, 0, 0, 1)
        ))
        
        v_tip = bm.verts.new(mat_rot @ Vector((0, 0.020, 0.002 + offset_z)))
        
        ring_mid = []
        for a in range(6):
            ang = a * math.pi / 3.0
            lx = 0.011 * math.cos(ang)
            lz = 0.009 * math.sin(ang) + 0.005 + offset_z
            ring_mid.append(bm.verts.new(mat_rot @ Vector((lx, 0.002, lz))))
            
        ring_top = []
        for a in range(6):
            ang = a * math.pi / 3.0
            lx = 0.007 * math.cos(ang)
            lz = 0.006 * math.sin(ang) + 0.004 + offset_z
            ring_top.append(bm.verts.new(mat_rot @ Vector((lx, -0.014, lz))))
            
        v_top = bm.verts.new(mat_rot @ Vector((0, -0.018, 0.002 + offset_z)))
        
        for a in range(6):
            a_next = (a + 1) % 6
            bm.faces.new([v_tip, ring_mid[a], ring_mid[a_next]])
            bm.faces.new([ring_mid[a], ring_top[a], ring_top[a_next], ring_mid[a_next]])
            bm.faces.new([v_top, ring_top[a_next], ring_top[a]])
            
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def create_calyx_and_stem():
    mesh = bpy.data.meshes.new("Calyx_Stem_Mesh")
    obj = bpy.data.objects.new("Strawberry_Calyx", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Stem
    stem_segments = 16
    stem_rings = 12
    stem_height = 0.35
    stem_z_start = 0.58
    stem_ring_verts = []
    
    for r in range(stem_rings):
        f = r / (stem_rings - 1)
        z = stem_z_start + f * stem_height
        radius = 0.034 + 0.020 * (1.0 - f) ** 2.5 + 0.008 * (f ** 3)
        bend_x = 0.03 * math.sin(math.pi * f)
        bend_y = 0.015 * (1.0 - math.cos(math.pi * f))
        
        ring = []
        for s in range(stem_segments):
            ang = (s / stem_segments) * 2.0 * math.pi
            r_var = radius * (1.0 + 0.05 * math.sin(6 * ang))
            x = bend_x + r_var * math.cos(ang)
            y = bend_y + r_var * math.sin(ang)
            ring.append(bm.verts.new(Vector((x, y, z))))
        stem_ring_verts.append(ring)
        
    for r in range(stem_rings - 1):
        r1 = stem_ring_verts[r]
        r2 = stem_ring_verts[r + 1]
        for s in range(stem_segments):
            s_next = (s + 1) % stem_segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    top_center = bm.verts.new(Vector((0.03, 0.03, stem_z_start + stem_height - 0.005)))
    last_stem_ring = stem_ring_verts[-1]
    for s in range(stem_segments):
        s_next = (s + 1) % stem_segments
        bm.faces.new([top_center, last_stem_ring[s_next], last_stem_ring[s]])
        
    # Sepals
    num_primary = 7
    total_sepals = num_primary * 2
    
    for i in range(total_sepals):
        is_primary = (i % 2 == 0)
        base_angle = (i / total_sepals) * 2.0 * math.pi + (0.05 if not is_primary else 0.0)
        length = 0.42 if is_primary else 0.26
        max_width = 0.11 if is_primary else 0.065
        
        u_steps = 10
        v_steps = 4
        sepal_grid = []
        
        for u_i in range(u_steps + 1):
            u = u_i / u_steps
            r_dist = 0.04 + u * length
            z_offset = 0.58 - 0.18 * math.sin(1.1 * u) + 0.08 * (u ** 3)
            w = max_width * math.sin(math.pi * (u ** 0.6)) * (1.0 - 0.85 * (u ** 1.5))
            if u == 0:
                w = 0.02
                
            crinkle = 0.012 * math.sin(12 * u + i * 1.5) * u
            
            row = []
            for v_i in range(v_steps + 1):
                v_norm = (v_i / v_steps) - 0.5
                ang = base_angle + (v_norm * w) / (r_dist + 0.01)
                v_fold = 0.012 * (1.0 - 2.0 * abs(v_norm)) * math.sin(math.pi * u)
                
                x = r_dist * math.cos(ang)
                y = r_dist * math.sin(ang)
                z = z_offset + v_fold + (crinkle if abs(v_norm) > 0.25 else 0.0)
                
                v_top_node = bm.verts.new(Vector((x, y, z)))
                row.append(v_top_node)
            sepal_grid.append(row)
            
        for u_i in range(u_steps):
            for v_i in range(v_steps):
                v1 = sepal_grid[u_i][v_i]
                v2 = sepal_grid[u_i][v_i + 1]
                v3 = sepal_grid[u_i + 1][v_i + 1]
                v4 = sepal_grid[u_i + 1][v_i]
                bm.faces.new([v1, v2, v3, v4])
                
        thickness = 0.007
        thick_grid = []
        for u_i in range(u_steps + 1):
            thick_row = []
            for v_i in range(v_steps + 1):
                vt = sepal_grid[u_i][v_i]
                vb = bm.verts.new(vt.co - Vector((0, 0, thickness)))
                thick_row.append(vb)
            thick_grid.append(thick_row)
            
        for u_i in range(u_steps):
            for v_i in range(v_steps):
                v1 = thick_grid[u_i][v_i]
                v2 = thick_grid[u_i][v_i + 1]
                v3 = thick_grid[u_i + 1][v_i + 1]
                v4 = thick_grid[u_i + 1][v_i]
                bm.faces.new([v1, v4, v3, v2])
                
        for u_i in range(u_steps):
            bm.faces.new([sepal_grid[u_i][0], thick_grid[u_i][0], thick_grid[u_i+1][0], sepal_grid[u_i+1][0]])
            bm.faces.new([sepal_grid[u_i][v_steps], sepal_grid[u_i+1][v_steps], thick_grid[u_i+1][v_steps], thick_grid[u_i][v_steps]])
            
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    
    return obj

def setup_materials(body_obj, seeds_obj, calyx_obj):
    # Body Material
    mat_body = bpy.data.materials.new(name="M_Strawberry_Body")
    mat_body.use_nodes = True
    nodes_b = mat_body.node_tree.nodes
    links_b = mat_body.node_tree.links
    bsdf_b = nodes_b.get("Principled BSDF")
    
    if bsdf_b:
        bsdf_b.inputs['Roughness'].default_value = 0.18
        if 'Subsurface Weight' in bsdf_b.inputs:
            bsdf_b.inputs['Subsurface Weight'].default_value = 0.25
            if 'Subsurface Radius' in bsdf_b.inputs:
                bsdf_b.inputs['Subsurface Radius'].default_value = (0.8, 0.2, 0.1)
        elif 'Subsurface' in bsdf_b.inputs:
            bsdf_b.inputs['Subsurface'].default_value = 0.25
            
        tc = nodes_b.new(type='ShaderNodeTexCoord')
        sep = nodes_b.new(type='ShaderNodeSeparateXYZ')
        ramp = nodes_b.new(type='ShaderNodeValToRGB')
        
        links_b.new(tc.outputs['Object'], sep.inputs['Vector'])
        links_b.new(sep.outputs['Z'], ramp.inputs['Factor'])
        
        ramp.color_ramp.elements[0].position = 0.1
        ramp.color_ramp.elements[0].color = (0.88, 0.06, 0.12, 1.0)
        
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (0.92, 0.22, 0.18, 1.0)
        
        elem3 = ramp.color_ramp.elements.new(0.92)
        elem3.color = (0.65, 0.40, 0.14, 1.0)
        
        noise = nodes_b.new(type='ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 16.0
        
        mix = nodes_b.new(type='ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MIX'
        mix.inputs['Factor'].default_value = 0.25
        
        links_b.new(ramp.outputs['Color'], mix.inputs['A'])
        links_b.new(noise.outputs['Color'], mix.inputs['B'])
        links_b.new(mix.outputs['Result'], bsdf_b.inputs['Base Color'])
        
    body_obj.data.materials.append(mat_body)
    
    # Seed Material
    mat_seed = bpy.data.materials.new(name="M_Strawberry_Seed")
    mat_seed.use_nodes = True
    bsdf_s = mat_seed.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.92, 0.88, 0.68, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.22
    seeds_obj.data.materials.append(mat_seed)
    
    # Calyx Material
    mat_calyx = bpy.data.materials.new(name="M_Strawberry_Calyx")
    mat_calyx.use_nodes = True
    bsdf_c = mat_calyx.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.12, 0.52, 0.08, 1.0)
        bsdf_c.inputs['Roughness'].default_value = 0.40
        if 'Subsurface Weight' in bsdf_c.inputs:
            bsdf_c.inputs['Subsurface Weight'].default_value = 0.15
    calyx_obj.data.materials.append(mat_calyx)

def main():
    clear_scene()
    
    body_obj, seed_data = build_strawberry_body()
    seeds_obj = create_seeds(seed_data)
    calyx_obj = create_calyx_and_stem()
    
    seeds_obj.parent = body_obj
    calyx_obj.parent = body_obj
    
    setup_materials(body_obj, seeds_obj, calyx_obj)
    
    bpy.context.view_layer.objects.active = body_obj
    body_obj.select_set(True)

main()