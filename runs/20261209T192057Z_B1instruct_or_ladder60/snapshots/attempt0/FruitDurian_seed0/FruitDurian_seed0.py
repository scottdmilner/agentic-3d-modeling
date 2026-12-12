import bpy
import bmesh
import mathutils
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_quad_sphere(nu=12):
    bm = bmesh.new()
    faces_dirs = [
        ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
        ((0, -1, 0), (0, 0, 1), (-1, 0, 0)),
        ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
        ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
        ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        ((1, 0, 0), (0, -1, 0), (0, 0, -1)),
    ]
    
    for u_dir, v_dir, n_dir in faces_dirs:
        u_vec = mathutils.Vector(u_dir)
        v_vec = mathutils.Vector(v_dir)
        n_vec = mathutils.Vector(n_dir)
        
        grid_verts = []
        for i in range(nu + 1):
            row = []
            u = -1.0 + 2.0 * i / nu
            for j in range(nu + 1):
                v = -1.0 + 2.0 * j / nu
                p = n_vec + u_vec * u + v_vec * v
                vert = bm.verts.new(p)
                row.append(vert)
            grid_verts.append(row)
            
        for i in range(nu):
            for j in range(nu):
                v1 = grid_verts[i][j]
                v2 = grid_verts[i+1][j]
                v3 = grid_verts[i+1][j+1]
                v4 = grid_verts[i][j+1]
                bm.faces.new((v1, v2, v3, v4))
                
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    return bm

def generate_durian():
    clear_scene()
    
    # --- STEP 1: Create Base Body Geometry ---
    bm = create_quad_sphere(nu=13)
    
    # Deform vertices into durian fruit shape (elongated ellipsoid with 5 carpel lobes and top stem socket)
    z_scale = 1.38
    for v in bm.verts:
        p = v.co.normalized()
        theta = math.atan2(p.y, p.x)
        phi = math.asin(max(-1.0, min(1.0, p.z)))
        
        r_base = 1.05
        egg_shape = 1.0 + 0.08 * math.cos(phi) - 0.05 * math.sin(phi)
        carpel_lobes = 1.0 + 0.045 * math.cos(5.0 * theta)
        organic_noise = 1.0 + 0.012 * math.sin(7.0 * theta + 5.0 * phi) + 0.008 * math.cos(11.0 * theta - 8.0 * phi)
        
        R = r_base * egg_shape * carpel_lobes * organic_noise
        
        v.co.x = p.x * R
        v.co.y = p.y * R
        v.co.z = p.z * R * z_scale
        
        # Stem attachment crater at top
        if phi > 1.05:
            socket_fac = (phi - 1.05) / (math.pi / 2.0 - 1.05)
            socket_fac = max(0.0, min(1.0, socket_fac))
            v.co.z -= socket_fac ** 2 * 0.30
            v.co.x *= (1.0 - socket_fac ** 2 * 0.28)
            v.co.y *= (1.0 - socket_fac ** 2 * 0.28)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    # --- STEP 2: Grow Sharp Pyramidal Spines ---
    initial_faces = list(bm.faces)
    
    for f in initial_faces:
        c = f.calc_center_median()
        norm_z = c.z / z_scale
        norm_r = math.sqrt(c.x**2 + c.y**2 + norm_z**2)
        phi_f = math.asin(max(-1.0, min(1.0, norm_z / (norm_r if norm_r > 0 else 1.0))))
        
        # Skip spines inside the stem socket crater or extreme bottom tip
        if phi_f > 1.10 or phi_f < -1.42:
            continue
            
        lat_factor = math.sin((phi_f - (-1.42)) / (1.10 - (-1.42)) * math.pi)
        lat_factor = max(0.2, min(1.0, lat_factor))
        
        base_h = 0.19 * lat_factor
        variation = 0.035 * math.sin(c.x * 11.0 + c.y * 7.0 + c.z * 4.0)
        spine_h = base_h + variation
        
        inset_res = bmesh.ops.inset_individual(bm, faces=[f], thickness=0.015, use_relative_offset=False)
        if not inset_res['faces']:
            continue
        top_f = inset_res['faces'][0]
        
        # Extrusion 1: Flared base socket
        bmesh.ops.extrude_face_region(bm, faces=[top_f])
        n1 = top_f.calc_normal()
        h1 = spine_h * 0.35
        for v in top_f.verts:
            v.co += n1 * h1
        c1 = top_f.calc_center_median()
        for v in top_f.verts:
            v.co = c1 + (v.co - c1) * 0.68
            
        # Extrusion 2: Sharp pyramidal tip
        bmesh.ops.extrude_face_region(bm, faces=[top_f])
        n2 = top_f.calc_normal()
        h2 = spine_h * 0.65
        for v in top_f.verts:
            v.co += n2 * h2
        c2 = top_f.calc_center_median()
        for v in top_f.verts:
            v.co = c2 + (v.co - c2) * 0.06

    body_mesh = bpy.data.meshes.new("DurianBodyMesh")
    bm.to_mesh(body_mesh)
    bm.free()
    
    body_obj = bpy.data.objects.new("DurianBody", body_mesh)
    bpy.context.collection.objects.link(body_obj)
    
    # --- STEP 3: Create Stem Geometry ---
    bm_stem = bmesh.new()
    n_ring = 12
    n_seg = 16
    
    verts_grid = []
    for i in range(n_ring + 1):
        t = i / n_ring
        z = 1.08 + t * 0.54
        
        x_off = 0.05 * (t ** 1.5)
        y_off = 0.035 * (t ** 1.8)
        
        if t < 0.15:
            r = 0.13 - t * 0.25
        elif t > 0.85:
            r = 0.082 + (t - 0.85) * 0.22
        else:
            r = 0.082
            
        ring = []
        for j in range(n_seg):
            angle = 2.0 * math.pi * j / n_seg
            bark_noise = 1.0 + 0.04 * math.sin(6.0 * angle) + 0.02 * math.cos(12.0 * angle)
            rx = r * bark_noise
            ry = r * bark_noise
            
            vx = x_off + rx * math.cos(angle)
            vy = y_off + ry * math.sin(angle)
            vz = z
            
            vert = bm_stem.verts.new((vx, vy, vz))
            ring.append(vert)
        verts_grid.append(ring)
        
    for i in range(n_ring):
        for j in range(n_seg):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][(j + 1) % n_seg]
            v3 = verts_grid[i + 1][(j + 1) % n_seg]
            v4 = verts_grid[i + 1][j]
            bm_stem.faces.new((v1, v2, v3, v4))
            
    # Quad cap for stem top
    top_ring = verts_grid[-1]
    inner_verts = []
    top_center_z = 1.08 + 0.54
    x_top_off = 0.05
    y_top_off = 0.035
    for j in range(n_seg):
        angle = 2.0 * math.pi * j / n_seg
        vx = x_top_off + 0.032 * math.cos(angle)
        vy = y_top_off + 0.032 * math.sin(angle)
        vz = top_center_z - 0.01
        inner_verts.append(bm_stem.verts.new((vx, vy, vz)))
        
    for j in range(n_seg):
        v1 = top_ring[j]
        v2 = top_ring[(j + 1) % n_seg]
        v3 = inner_verts[(j + 1) % n_seg]
        v4 = inner_verts[j]
        bm_stem.faces.new((v1, v2, v3, v4))
        
    for k in range(n_seg // 2 - 1):
        v1 = inner_verts[k]
        v2 = inner_verts[k + 1]
        v3 = inner_verts[n_seg - 2 - k]
        v4 = inner_verts[n_seg - 1 - k]
        bm_stem.faces.new((v1, v2, v3, v4))
        
    stem_mesh = bpy.data.meshes.new("DurianStemMesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()
    
    stem_obj = bpy.data.objects.new("DurianStem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)
    
    # --- STEP 4: Join Body and Stem into Single Object ---
    bpy.ops.object.select_all(action='DESELECT')
    body_obj.select_set(True)
    stem_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()
    
    durian_obj = body_obj
    durian_obj.name = "Durian"
    durian_mesh = durian_obj.data
    
    # Enable Smooth Shading across quads
    for poly in durian_mesh.polygons:
        poly.use_smooth = True
        
    # --- STEP 5: Procedural Vertex Colors ---
    color_layer = durian_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
    
    # Color palette
    dark_olive = (0.20, 0.27, 0.09, 1.0)
    mid_green = (0.42, 0.54, 0.18, 1.0)
    pale_yellow_green = (0.75, 0.84, 0.35, 1.0)
    woody_tan = (0.44, 0.33, 0.20, 1.0)
    woody_cut = (0.58, 0.47, 0.32, 1.0)
    
    for i, v in enumerate(durian_mesh.vertices):
        pos = v.co
        
        # Stem vertex coloring check
        if pos.z > 1.15 and math.sqrt(pos.x**2 + pos.y**2) < 0.28:
            if pos.z > 1.60:
                color_layer.data[i].color = woody_cut
            else:
                color_layer.data[i].color = woody_tan
            continue
            
        # Body vertex coloring (recesses vs spine tips gradient)
        norm_z = pos.z / z_scale
        norm_r = math.sqrt(pos.x**2 + pos.y**2 + norm_z**2)
        
        # Distance ratio relative to base skin layer (~1.0)
        fac = (norm_r - 0.98) / 0.22
        fac = max(0.0, min(1.0, fac))
        
        if fac < 0.45:
            t = fac / 0.45
            col = [dark_olive[c] * (1.0 - t) + mid_green[c] * t for c in range(4)]
        else:
            t = (fac - 0.45) / 0.55
            col = [mid_green[c] * (1.0 - t) + pale_yellow_green[c] * t for c in range(4)]
            
        color_layer.data[i].color = col

    # --- STEP 6: Shader Material Assignment ---
    mat = bpy.data.materials.new(name="DurianMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (300, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.68
    
    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.location = (-300, 0)
    node_attr.attribute_name = "Col"
    
    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    durian_mesh.materials.append(mat)
    
    # Ensure origin is cleanly at center of body
    durian_obj.location = (0, 0, 0)

generate_durian()
