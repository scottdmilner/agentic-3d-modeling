import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def strawberry_profile(t):
    """Returns (radius, z) for normalized t from 0.0 (top) to 1.0 (bottom tip)."""
    z = 0.55 - 1.25 * t
    r = 0.60 * math.sin(math.pi * (t ** 0.68)) * (1.0 - 0.22 * (t ** 2))
    if t < 0.08:
        # Subtle indentation at the stem attachment point
        z -= 0.045 * ((1.0 - t / 0.08) ** 2)
    return r, z

def generate_seed_data(n_seeds=190):
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    seed_data = []
    
    for i in range(n_seeds):
        f = (i + 0.5) / n_seeds
        t = 0.07 + f * 0.86  # Keep away from extreme top and tip
        theta = i * golden_angle
        
        r, z = strawberry_profile(t)
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        pos = Vector((x, y, z))
        
        dt = 0.001
        r_p, z_p = strawberry_profile(min(1.0, t + dt))
        r_m, z_m = strawberry_profile(max(0.0, t - dt))
        dr = (r_p - r_m) / (2 * dt)
        dz = (z_p - z_m) / (2 * dt)
        
        tangent_down = Vector((dr * math.cos(theta), dr * math.sin(theta), dz)).normalized()
        tangent_phi = Vector((-math.sin(theta), math.cos(theta), 0)).normalized()
        normal = tangent_phi.cross(tangent_down).normalized()
        
        seed_data.append({
            'pos': pos,
            'normal': normal,
            'tangent': tangent_down,
            'binormal': tangent_phi
        })
        
    return seed_data

def build_strawberry_body(seed_data):
    n_rings = 70
    n_segments = 90
    
    mesh = bpy.data.meshes.new("Strawberry_Body_Mesh")
    obj = bpy.data.objects.new("Strawberry_Body", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    verts_matrix = []
    
    v_bottom = bm.verts.new(Vector((0, 0, -0.70)))
    
    for r_idx in range(1, n_rings):
        t = r_idx / n_rings
        r, z = strawberry_profile(t)
        
        ring_verts = []
        for s_idx in range(n_segments):
            theta = (s_idx / n_segments) * 2.0 * math.pi
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            pos = Vector((x, y, z))
            
            # Dimple displacement calculation
            disp = 0.0
            dimple_radius = 0.046
            for s in seed_data:
                dist = (pos - s['pos']).length
                if dist < dimple_radius:
                    w = 0.5 * (1.0 + math.cos(math.pi * dist / dimple_radius))
                    disp += 0.015 * w
                    
            if disp > 0:
                dir_in = Vector((-math.cos(theta), -math.sin(theta), -0.2)).normalized()
                pos += dir_in * disp
                
            ring_verts.append(bm.verts.new(pos))
        verts_matrix.append(ring_verts)
        
    v_top = bm.verts.new(Vector((0, 0, 0.505)))
    
    # Bottom pole faces
    for s_idx in range(n_segments):
        s_next = (s_idx + 1) % n_segments
        bm.faces.new([v_bottom, verts_matrix[0][s_next], verts_matrix[0][s_idx]])
        
    # Grid faces
    for r_idx in range(len(verts_matrix) - 1):
        r1 = verts_matrix[r_idx]
        r2 = verts_matrix[r_idx + 1]
        for s_idx in range(n_segments):
            s_next = (s_idx + 1) % n_segments
            bm.faces.new([r1[s_idx], r1[s_next], r2[s_next], r2[s_idx]])
            
    # Top pole faces
    last_ring = verts_matrix[-1]
    for s_idx in range(n_segments):
        s_next = (s_idx + 1) % n_segments
        bm.faces.new([v_top, last_ring[s_idx], last_ring[s_next]])
        
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return obj

def create_seeds(seed_data):
    mesh = bpy.data.meshes.new("Seeds_Mesh")
    obj = bpy.data.objects.new("Strawberry_Seeds", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    for s in seed_data:
        pos = s['pos']
        norm = s['normal']
        tangent = s['tangent']
        binormal = s['binormal']
        
        # Slight shift inward so seeds sit neatly inside dimples
        center = pos - norm * 0.003
        
        mat_rot = Matrix((
            (binormal.x, tangent.x, norm.x, center.x),
            (binormal.y, tangent.y, norm.y, center.y),
            (binormal.z, tangent.z, norm.z, center.z),
            (0, 0, 0, 1)
        ))
        
        # Teardrop seed shape
        v_top = bm.verts.new(mat_rot @ Vector((0, -0.012, 0.001)))
        v_bot = bm.verts.new(mat_rot @ Vector((0, 0.014, 0.002)))
        
        mid_ring = []
        n_sides = 6
        for a in range(n_sides):
            ang = a * 2.0 * math.pi / n_sides
            lx = 0.0075 * math.cos(ang)
            lz = 0.006 * math.sin(ang) + 0.003
            ly = 0.002 * math.cos(ang * 2)
            mid_ring.append(bm.verts.new(mat_rot @ Vector((lx, ly, lz))))
            
        for a in range(n_sides):
            a_next = (a + 1) % n_sides
            bm.faces.new([v_top, mid_ring[a_next], mid_ring[a]])
            bm.faces.new([v_bot, mid_ring[a], mid_ring[a_next]])
            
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
    
    # --- Stem Construction ---
    stem_segments = 16
    stem_rings = 14
    stem_height = 0.32
    z_start = 0.50
    stem_verts = []
    
    for r in range(stem_rings):
        f = r / (stem_rings - 1)
        z = z_start + f * stem_height
        rad = 0.032 + 0.018 * ((1.0 - f) ** 2) + 0.006 * (f ** 2)
        
        # Gentle curved sweep
        bend_x = 0.025 * math.sin(math.pi * f)
        bend_y = 0.012 * (1.0 - math.cos(math.pi * f))
        
        ring = []
        for s in range(stem_segments):
            ang = (s / stem_segments) * 2.0 * math.pi
            r_var = rad * (1.0 + 0.04 * math.sin(5 * ang))
            x = bend_x + r_var * math.cos(ang)
            y = bend_y + r_var * math.sin(ang)
            ring.append(bm.verts.new(Vector((x, y, z))))
        stem_verts.append(ring)
        
    for r in range(stem_rings - 1):
        r1 = stem_verts[r]
        r2 = stem_verts[r + 1]
        for s in range(stem_segments):
            s_next = (s + 1) % stem_segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            
    # Cap the top of the stem
    top_center = bm.verts.new(Vector((bend_x, bend_y, z_start + stem_height)))
    last_ring = stem_verts[-1]
    for s in range(stem_segments):
        s_next = (s + 1) % stem_segments
        bm.faces.new([top_center, last_ring[s_next], last_ring[s]])
        
    # --- Sepal Leaves Construction ---
    n_primary = 7
    total_sepals = n_primary * 2
    
    for i in range(total_sepals):
        is_primary = (i % 2 == 0)
        base_angle = (i / total_sepals) * 2.0 * math.pi
        length = 0.38 if is_primary else 0.24
        max_width = 0.10 if is_primary else 0.06
        
        u_steps = 8
        v_steps = 4
        sepal_top_grid = []
        
        for u_i in range(u_steps + 1):
            u = u_i / u_steps
            dist = 0.035 + u * length
            z_off = z_start - 0.14 * math.sin(1.2 * u) + 0.06 * (u ** 2.5)
            w = max_width * math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.85 * (u ** 1.6))
            if u == 0:
                w = 0.018
                
            crinkle = 0.010 * math.sin(10 * u + i) * u
            
            row = []
            for v_i in range(v_steps + 1):
                v_norm = (v_i / v_steps) - 0.5
                ang = base_angle + (v_norm * w) / (dist + 0.01)
                v_fold = 0.010 * (1.0 - 2.0 * abs(v_norm)) * math.sin(math.pi * u)
                
                x = dist * math.cos(ang)
                y = dist * math.sin(ang)
                z = z_off + v_fold + (crinkle if abs(v_norm) > 0.2 else 0.0)
                
                row.append(bm.verts.new(Vector((x, y, z))))
            sepal_top_grid.append(row)
            
        # Top faces of sepal
        for u_i in range(u_steps):
            for v_i in range(v_steps):
                v1 = sepal_top_grid[u_i][v_i]
                v2 = sepal_top_grid[u_i][v_i + 1]
                v3 = sepal_top_grid[u_i + 1][v_i + 1]
                v4 = sepal_top_grid[u_i + 1][v_i]
                bm.faces.new([v1, v2, v3, v4])
                
        # Thickened bottom layer
        thickness = 0.006
        sepal_bot_grid = []
        for u_i in range(u_steps + 1):
            row = []
            for v_i in range(v_steps + 1):
                vt = sepal_top_grid[u_i][v_i]
                vb = bm.verts.new(vt.co - Vector((0, 0, thickness)))
                row.append(vb)
            sepal_bot_grid.append(row)
            
        for u_i in range(u_steps):
            for v_i in range(v_steps):
                v1 = sepal_bot_grid[u_i][v_i]
                v2 = sepal_bot_grid[u_i][v_i + 1]
                v3 = sepal_bot_grid[u_i + 1][v_i + 1]
                v4 = sepal_bot_grid[u_i + 1][v_i]
                bm.faces.new([v1, v4, v3, v2])
                
        # Side rim stitching
        for u_i in range(u_steps):
            bm.faces.new([sepal_top_grid[u_i][0], sepal_bot_grid[u_i][0], sepal_bot_grid[u_i+1][0], sepal_top_grid[u_i+1][0]])
            bm.faces.new([sepal_top_grid[u_i][v_steps], sepal_top_grid[u_i+1][v_steps], sepal_bot_grid[u_i+1][v_steps], sepal_bot_grid[u_i][v_steps]])
            
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    
    return obj

def setup_materials(body_obj, seeds_obj, calyx_obj):
    def safe_set_input(node, name, val):
        if name in node.inputs:
            node.inputs[name].default_value = val

    # --- Strawberry Body Material ---
    mat_body = bpy.data.materials.new(name="M_Strawberry_Body")
    mat_body.use_nodes = True
    nodes_b = mat_body.node_tree.nodes
    links_b = mat_body.node_tree.links
    
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        safe_set_input(bsdf_b, 'Roughness', 0.16)
        safe_set_input(bsdf_b, 'Subsurface Weight', 0.3)
        safe_set_input(bsdf_b, 'Subsurface Radius', (0.85, 0.2, 0.1))
        
        tc = nodes_b.new(type='ShaderNodeTexCoord')
        sep = nodes_b.new(type='ShaderNodeSeparateXYZ')
        ramp = nodes_b.new(type='ShaderNodeValToRGB')
        
        links_b.new(tc.outputs['Object'], sep.inputs['Vector'])
        links_b.new(sep.outputs['Z'], ramp.inputs['Factor'])
        
        # Gradient stops along strawberry height (Z)
        ramp.color_ramp.elements[0].position = 0.05
        ramp.color_ramp.elements[0].color = (0.85, 0.04, 0.08, 1.0) # Bottom rich red
        
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (0.92, 0.18, 0.14, 1.0) # Upper peachy salmon-red
        
        e2 = ramp.color_ramp.elements.new(0.88)
        e2.color = (0.75, 0.38, 0.12, 1.0) # Subtle mottled brown-orange patch near stem
        
        e3 = ramp.color_ramp.elements.new(0.97)
        e3.color = (0.40, 0.52, 0.15, 1.0) # Soft greenish tint right around calyx core
        
        noise = nodes_b.new(type='ShaderNodeTexNoise')
        safe_set_input(noise, 'Scale', 14.0)
        
        mix = nodes_b.new(type='ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MIX'
        safe_set_input(mix, 'Factor', 0.18)
        
        links_b.new(ramp.outputs['Color'], mix.inputs['A'])
        links_b.new(noise.outputs['Color'], mix.inputs['B'])
        links_b.new(mix.outputs['Result'], bsdf_b.inputs['Base Color'])
        
    body_obj.data.materials.append(mat_body)
    
    # --- Seed Material ---
    mat_seed = bpy.data.materials.new(name="M_Strawberry_Seed")
    mat_seed.use_nodes = True
    bsdf_s = mat_seed.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        safe_set_input(bsdf_s, 'Base Color', (0.92, 0.88, 0.65, 1.0)) # Soft raised white-cream seed
        safe_set_input(bsdf_s, 'Roughness', 0.25)
    seeds_obj.data.materials.append(mat_seed)
    
    # --- Calyx & Stem Material ---
    mat_calyx = bpy.data.materials.new(name="M_Strawberry_Calyx")
    mat_calyx.use_nodes = True
    bsdf_c = mat_calyx.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        safe_set_input(bsdf_c, 'Base Color', (0.12, 0.50, 0.08, 1.0)) # Bright green sepals
        safe_set_input(bsdf_c, 'Roughness', 0.38)
        safe_set_input(bsdf_c, 'Subsurface Weight', 0.15)
    calyx_obj.data.materials.append(mat_calyx)

def main():
    clear_scene()
    
    seed_data = generate_seed_data(n_seeds=190)
    body_obj = build_strawberry_body(seed_data)
    seeds_obj = create_seeds(seed_data)
    calyx_obj = create_calyx_and_stem()
    
    seeds_obj.parent = body_obj
    calyx_obj.parent = body_obj
    
    setup_materials(body_obj, seeds_obj, calyx_obj)
    
    bpy.context.view_layer.objects.active = body_obj
    body_obj.select_set(True)

main()