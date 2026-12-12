import bpy
import bmesh
import mathutils
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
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
    bm = create_quad_sphere(nu=12)
    
    base_radius = 0.12
    z_scale = 1.35
    
    # Deform base quad-sphere into durian fruit body
    for v in bm.verts:
        p = v.co.normalized()
        theta = math.atan2(p.y, p.x)
        phi = math.asin(max(-1.0, min(1.0, p.z)))
        
        egg_shape = 1.0 + 0.08 * math.cos(phi) - 0.05 * math.sin(phi)
        carpel_lobes = 1.0 + 0.045 * math.cos(5.0 * theta)
        organic_noise = 1.0 + 0.012 * math.sin(7.0 * theta + 5.0 * phi)
        
        R = base_radius * egg_shape * carpel_lobes * organic_noise
        
        v.co.x = p.x * R
        v.co.y = p.y * R
        v.co.z = p.z * R * z_scale
        
        # Stem attachment socket crater at top pole
        if phi > 1.10:
            socket_fac = (phi - 1.10) / (math.pi / 2.0 - 1.10)
            socket_fac = max(0.0, min(1.0, socket_fac))
            v.co.z -= socket_fac ** 2 * 0.028
            v.co.x *= (1.0 - socket_fac ** 2 * 0.22)
            v.co.y *= (1.0 - socket_fac ** 2 * 0.22)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    # --- STEP 2: Grow Pyramidal Spines ---
    spine_faces = []
    for f in list(bm.faces):
        c = f.calc_center_median()
        norm_z = c.z / (z_scale * base_radius)
        phi_f = math.asin(max(-1.0, min(1.0, norm_z)))
        
        # Exclude stem socket crater and extreme bottom point
        if -1.42 < phi_f < 1.12:
            spine_faces.append(f)
            
    if spine_faces:
        res_inset = bmesh.ops.inset_individual(
            bm, 
            faces=spine_faces, 
            thickness=0.002, 
            use_relative_offset=False
        )
        inner_faces = res_inset['faces']
        
        for f in inner_faces:
            c = f.calc_center_median()
            norm_z = c.z / (z_scale * base_radius)
            phi_f = math.asin(max(-1.0, min(1.0, norm_z)))
            
            lat_factor = math.sin((phi_f - (-1.42)) / (1.12 - (-1.42)) * math.pi)
            lat_factor = max(0.35, min(1.0, lat_factor))
            
            spine_h = (0.022 + 0.005 * math.sin(c.x * 40.0 + c.y * 30.0 + c.z * 20.0)) * lat_factor
            normal = f.normal.copy()
            
            # Extrude spine tip
            res_ext = bmesh.ops.extrude_face_region(bm, geom=[f])
            new_verts = [e for e in res_ext['geom'] if isinstance(e, bmesh.types.BMVert)]
            
            tip_center = c + normal * spine_h
            for v in new_verts:
                v.co = tip_center + (v.co - c) * 0.08

    body_mesh = bpy.data.meshes.new("DurianBodyMesh")
    bm.to_mesh(body_mesh)
    bm.free()
    
    body_obj = bpy.data.objects.new("DurianBody", body_mesh)
    bpy.context.collection.objects.link(body_obj)
    
    # --- STEP 3: Create Woody Stem Geometry ---
    bm_stem = bmesh.new()
    n_ring = 10
    n_seg = 12
    
    verts_grid = []
    z_start = 0.110
    z_end = 0.175
    
    for i in range(n_ring + 1):
        t = i / n_ring
        z = z_start + t * (z_end - z_start)
        
        x_off = 0.008 * (t ** 1.5)
        y_off = 0.005 * (t ** 2.0)
        
        if t < 0.2:
            r = 0.018 - t * 0.03
        elif t > 0.8:
            r = 0.012 + (t - 0.8) * 0.025
        else:
            r = 0.012
            
        ring = []
        for j in range(n_seg):
            angle = 2.0 * math.pi * j / n_seg
            bark_noise = 1.0 + 0.05 * math.cos(6.0 * angle)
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
    inner_ring = []
    x_top = 0.008
    y_top = 0.005
    z_top = z_end
    
    for j in range(n_seg):
        angle = 2.0 * math.pi * j / n_seg
        vx = x_top + 0.006 * math.cos(angle)
        vy = y_top + 0.006 * math.sin(angle)
        vz = z_top - 0.001
        inner_ring.append(bm_stem.verts.new((vx, vy, vz)))
        
    for j in range(n_seg):
        v1 = top_ring[j]
        v2 = top_ring[(j + 1) % n_seg]
        v3 = inner_ring[(j + 1) % n_seg]
        v4 = inner_ring[j]
        bm_stem.faces.new((v1, v2, v3, v4))
        
    # Pure quad fill inside inner ring (5 quads for 12 vertices)
    bm_stem.faces.new((inner_ring[0], inner_ring[1], inner_ring[10], inner_ring[11]))
    bm_stem.faces.new((inner_ring[1], inner_ring[2], inner_ring[9], inner_ring[10]))
    bm_stem.faces.new((inner_ring[2], inner_ring[3], inner_ring[8], inner_ring[9]))
    bm_stem.faces.new((inner_ring[3], inner_ring[4], inner_ring[7], inner_ring[8]))
    bm_stem.faces.new((inner_ring[4], inner_ring[5], inner_ring[6], inner_ring[7]))
        
    stem_mesh = bpy.data.meshes.new("DurianStemMesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()
    
    stem_obj = bpy.data.objects.new("DurianStem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)
    
    # --- STEP 4: Join Body and Stem ---
    bpy.ops.object.select_all(action='DESELECT')
    body_obj.select_set(True)
    stem_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()
    
    durian_obj = body_obj
    durian_obj.name = "Durian"
    durian_mesh = durian_obj.data
    
    for poly in durian_mesh.polygons:
        poly.use_smooth = True
        
    # --- STEP 5: Procedural Vertex Colors ---
    color_layer = durian_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
    
    dark_olive = (0.20, 0.26, 0.08, 1.0)
    mid_green = (0.46, 0.56, 0.19, 1.0)
    pale_yellow_green = (0.78, 0.85, 0.38, 1.0)
    woody_tan = (0.38, 0.28, 0.16, 1.0)
    woody_cut = (0.62, 0.50, 0.35, 1.0)
    
    for i, v in enumerate(durian_mesh.vertices):
        pos = v.co
        
        # Stem color logic
        if pos.z > 0.115 and math.sqrt(pos.x**2 + pos.y**2) < 0.035:
            if pos.z > 0.170:
                color_layer.data[i].color = woody_cut
            else:
                color_layer.data[i].color = woody_tan
            continue
            
        # Fruit body color logic (recesses vs spine tips)
        norm_z = pos.z / z_scale
        norm_r = math.sqrt(pos.x**2 + pos.y**2 + norm_z**2)
        
        d = norm_r - (base_radius * 0.98)
        fac = d / 0.024
        fac = max(0.0, min(1.0, fac))
        
        if fac < 0.35:
            t = fac / 0.35
            col = [dark_olive[c] * (1.0 - t) + mid_green[c] * t for c in range(4)]
        else:
            t = (fac - 0.35) / 0.65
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
    node_bsdf.inputs['Roughness'].default_value = 0.65
    
    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.location = (-300, 0)
    node_attr.attribute_name = "Col"
    
    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    durian_mesh.materials.append(mat)
    
    durian_obj.location = (0, 0, 0)

generate_durian()