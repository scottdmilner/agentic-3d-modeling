import bpy
import bmesh
import math
from mathutils import Vector

def reset_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def fill_quad_cap(bm, ring_verts, type_layer, part_type_val, offset_fn=None):
    """
    Fills a closed loop of 4*N vertices with an N x N grid of 100% quad faces.
    Uses Coons patch interpolation to smoothly cap curved openings without tris or n-gons.
    """
    num_verts = len(ring_verts)
    N = num_verts // 4
    
    grid = [[None for _ in range(N + 1)] for _ in range(N + 1)]
    
    # Map perimeter
    for k in range(N):
        grid[0][k] = ring_verts[k]
        grid[k][N] = ring_verts[N + k]
        grid[N][N - k] = ring_verts[2 * N + k]
        grid[N - k][0] = ring_verts[3 * N + k]
        
    grid[0][N] = ring_verts[N]
    grid[N][N] = ring_verts[2 * N]
    grid[N][0] = ring_verts[3 * N]
    grid[0][0] = ring_verts[0]
    
    # Interpolate interior vertices
    for y in range(1, N):
        v_fac = y / N
        for x in range(1, N):
            u_fac = x / N
            
            p00 = grid[0][0].co
            p10 = grid[0][N].co
            p11 = grid[N][N].co
            p01 = grid[N][0].co
            
            pos_bilinear = (1 - u_fac) * (1 - v_fac) * p00 + u_fac * (1 - v_fac) * p10 + u_fac * v_fac * p11 + (1 - u_fac) * v_fac * p01
            pos_coons = (1 - v_fac) * grid[0][x].co + v_fac * grid[N][x].co + (1 - u_fac) * grid[y][0].co + u_fac * grid[y][N].co - pos_bilinear
            
            if offset_fn:
                pos_final = offset_fn(u_fac, v_fac, pos_coons)
            else:
                pos_final = pos_coons
                
            v = bm.verts.new(pos_final)
            v[type_layer] = part_type_val
            grid[y][x] = v
            
    # Create quad faces
    cap_faces = []
    for y in range(N):
        for x in range(N):
            v1 = grid[y][x]
            v2 = grid[y][x + 1]
            v3 = grid[y + 1][x + 1]
            v4 = grid[y + 1][x]
            f = bm.faces.new((v1, v2, v3, v4))
            cap_faces.append(f)
            
    return cap_faces

def build_green_coconut():
    reset_scene()
    
    bm = bmesh.new()
    type_layer = bm.verts.layers.int.new("part_type")
    
    # -------------------------------------------------------------
    # 1. MAIN COCONUT BODY
    # -------------------------------------------------------------
    height = 0.24  # 24 cm height
    r_max = 0.096  # 9.6 cm radius (~19.2 cm width)
    
    u_segments = 64  # Must be divisible by 4 for quad cap
    v_segments = 36  # Rings along height
    
    body_verts_grid = []
    for i in range(v_segments + 1):
        # Range v_fac slightly away from exact 0 and 1 poles to cap with quad grids
        v_fac = (i + 0.8) / (v_segments + 1.6)
        z_norm = -1.0 + 2.0 * v_fac
        
        # Profile shape equation for young coconut
        t = (z_norm + 1.0) / 2.0
        profile = (math.sin(t * math.pi) ** 0.55) * (1.0 - 0.16 * z_norm + 0.04 * (z_norm ** 2))
        
        ring = []
        for j in range(u_segments):
            u_fac = j / u_segments
            theta = u_fac * 2.0 * math.pi
            
            # Subtle 3-sided modulation (carpel structure)
            tri_mod = 1.0 + 0.03 * math.cos(3.0 * theta)
            r_curr = r_max * profile * tri_mod
            
            vx = math.cos(theta) * r_curr
            vy = math.sin(theta) * r_curr
            vz = z_norm * (height / 2.0)
            
            # Flatten bottom slightly
            if vz < -height * 0.4:
                dz = vz - (-height * 0.4)
                vz = -height * 0.4 + dz * 0.55
                
            # Transition near top crown
            if vz > height * 0.41:
                dz = vz - (height * 0.41)
                vz = height * 0.41 + dz * 0.35
                
            vert = bm.verts.new((vx, vy, vz))
            vert[type_layer] = 0  # Body
            ring.append(vert)
        body_verts_grid.append(ring)
        
    # Connect body grid quads
    for i in range(v_segments):
        for j in range(u_segments):
            j_next = (j + 1) % u_segments
            v1 = body_verts_grid[i][j]
            v2 = body_verts_grid[i][j_next]
            v3 = body_verts_grid[i + 1][j_next]
            v4 = body_verts_grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    z_crown = height * 0.41 + (height / 2.0 - height * 0.41) * 0.35
    
    # Cap bottom and top poles with quad grids (100% quads, no poles)
    def bottom_cap_offset(u, v, pos):
        dz = -0.012 * max(0.0, 1.0 - 4.0 * ((u - 0.5)**2 + (v - 0.5)**2))
        return Vector((pos.x, pos.y, pos.z + dz))
        
    def top_cap_offset(u, v, pos):
        dz = 0.006 * max(0.0, 1.0 - 4.0 * ((u - 0.5)**2 + (v - 0.5)**2))
        return Vector((pos.x, pos.y, pos.z + dz))
        
    fill_quad_cap(bm, body_verts_grid[0], type_layer, 0, offset_fn=bottom_cap_offset)
    fill_quad_cap(bm, body_verts_grid[-1], type_layer, 0, offset_fn=top_cap_offset)

    # -------------------------------------------------------------
    # 2. CROWN RAISED RING
    # -------------------------------------------------------------
    ring_r_outer = 0.024
    ring_h = 0.005
    ring_segs = 32
    
    ring_verts_bottom = []
    ring_verts_top = []
    for s in range(ring_segs):
        a = s * (2.0 * math.pi / ring_segs)
        ca, sa = math.cos(a), math.sin(a)
        
        v_b = bm.verts.new((ca * ring_r_outer, sa * ring_r_outer, z_crown))
        v_t = bm.verts.new((ca * (ring_r_outer * 0.88), sa * (ring_r_outer * 0.88), z_crown + ring_h))
        v_b[type_layer] = 1
        v_t[type_layer] = 1
        ring_verts_bottom.append(v_b)
        ring_verts_top.append(v_t)
        
    for s in range(ring_segs):
        s_next = (s + 1) % ring_segs
        bm.faces.new((ring_verts_bottom[s], ring_verts_bottom[s_next], ring_verts_top[s_next], ring_verts_top[s]))

    # -------------------------------------------------------------
    # 3. THREE-PART FLOWER SCAR & SEPALS (CALYX)
    # -------------------------------------------------------------
    # 3 Sepals
    for i in range(3):
        angle = i * (2.0 * math.pi / 3.0) + math.pi / 6.0
        num_rings = 8
        num_rad = 5
        
        sepal_grid = []
        for r in range(num_rings):
            u = r / (num_rings - 1)
            dist = 0.009 + u * 0.022
            width = math.sin(u * math.pi) * 0.011 * (1.0 - 0.45 * u)
            
            ring_v = []
            for w in range(num_rad):
                v_fac = (w / (num_rad - 1)) - 0.5
                offset_lat = v_fac * width
                
                h_curve = -16.0 * ((dist - 0.009) ** 2) + 0.0015 * math.sin(u * math.pi)
                
                dir_x, dir_y = math.cos(angle), math.sin(angle)
                perp_x, perp_y = -dir_y, dir_x
                
                vx = dir_x * dist + perp_x * offset_lat
                vy = dir_y * dist + perp_y * offset_lat
                vz = z_crown + 0.003 + h_curve
                
                vert = bm.verts.new((vx, vy, vz))
                vert[type_layer] = 2  # Sepal
                ring_v.append(vert)
            sepal_grid.append(ring_v)
            
        for r in range(num_rings - 1):
            for w in range(num_rad - 1):
                bm.faces.new((sepal_grid[r][w], sepal_grid[r][w+1], sepal_grid[r+1][w+1], sepal_grid[r+1][w]))

    # 3 Flower scar marks (quad-grid indented caps)
    for i in range(3):
        scar_angle = i * (2.0 * math.pi / 3.0) + math.pi * 0.5
        sc_r = 0.013
        sc_x = math.cos(scar_angle) * sc_r
        sc_y = math.sin(scar_angle) * sc_r
        sc_z = z_crown + 0.002
        
        sc_segs = 12  # Divisible by 4 (3x3 quad grid cap)
        sc_ring = []
        for s in range(sc_segs):
            a = s * (2.0 * math.pi / sc_segs)
            v = bm.verts.new((sc_x + math.cos(a) * 0.0035, sc_y + math.sin(a) * 0.0035, sc_z))
            v[type_layer] = 3
            sc_ring.append(v)
            
        def scar_offset(u, v, pos):
            dz = -0.0018 * max(0.0, 1.0 - 4.0 * ((u - 0.5)**2 + (v - 0.5)**2))
            return Vector((pos.x, pos.y, pos.z + dz))
            
        fill_quad_cap(bm, sc_ring, type_layer, 3, offset_fn=scar_offset)

    # -------------------------------------------------------------
    # 4. SHORT STALK / STEM
    # -------------------------------------------------------------
    stem_len = 0.040
    stem_rings = 12
    stem_segs = 16  # Divisible by 4
    stem_grid = []
    
    for r in range(stem_rings):
        t = r / (stem_rings - 1)
        vz = z_crown + ring_h * 0.5 + t * stem_len
        
        vx_off = 0.004 * math.sin(t * math.pi * 0.75)
        vy_off = 0.003 * (1.0 - math.cos(t * math.pi * 0.5))
        
        r_stem = 0.008 * (1.0 - 0.22 * t + 0.35 * (t ** 3.5))
        
        ring_v = []
        for s in range(stem_segs):
            a = s * (2.0 * math.pi / stem_segs)
            r_mod = r_stem * (1.0 + 0.03 * math.cos(5.0 * a))
            vx = vx_off + math.cos(a) * r_mod
            vy = vy_off + math.sin(a) * r_mod
            
            vert = bm.verts.new((vx, vy, vz))
            vert[type_layer] = 4
            ring_v.append(vert)
        stem_grid.append(ring_v)
        
    for r in range(stem_rings - 1):
        for s in range(stem_segs):
            s_next = (s + 1) % stem_segs
            bm.faces.new((stem_grid[r][s], stem_grid[r][s_next], stem_grid[r+1][s_next], stem_grid[r+1][s]))
            
    # Stem cut top quad cap (4x4 quad grid, no n-gon)
    def stem_cut_offset(u, v, pos):
        dz = -0.0018 * max(0.0, 1.0 - 4.0 * ((u - 0.5)**2 + (v - 0.5)**2))
        return Vector((pos.x, pos.y, pos.z + dz))
        
    fill_quad_cap(bm, stem_grid[-1], type_layer, 5, offset_fn=stem_cut_offset)

    # Update normals
    bm.normal_update()

    # -------------------------------------------------------------
    # 5. ASSIGN VERTEX COLORS IN BMESH
    # -------------------------------------------------------------
    color_layer = bm.loops.layers.color.new("Color")
    
    for face in bm.faces:
        for loop in face.loops:
            v = loop.vert
            ptype = v[type_layer]
            vz = v.co.z
            
            if ptype == 0:  # Body gradient transition
                t = (vz - (-height * 0.5)) / (z_crown - (-height * 0.5))
                t = max(0.0, min(1.0, t))
                
                if t < 0.32:
                    fac = t / 0.32
                    r = 0.72 * (1.0 - fac) + 0.22 * fac
                    g = 0.86 * (1.0 - fac) + 0.66 * fac
                    b = 0.62 * (1.0 - fac) + 0.16 * fac
                elif t < 0.72:
                    fac = (t - 0.32) / 0.40
                    r = 0.22 * (1.0 - fac) + 0.14 * fac
                    g = 0.66 * (1.0 - fac) + 0.58 * fac
                    b = 0.16 * (1.0 - fac) + 0.10 * fac
                else:
                    fac = (t - 0.72) / 0.28
                    r = 0.14 * (1.0 - fac) + 0.07 * fac
                    g = 0.58 * (1.0 - fac) + 0.42 * fac
                    b = 0.10 * (1.0 - fac) + 0.06 * fac
                    
                loop[color_layer] = (r, g, b, 1.0)
                
            elif ptype == 1:  # Crown ring
                loop[color_layer] = (0.22, 0.46, 0.14, 1.0)
            elif ptype == 2:  # Sepals
                loop[color_layer] = (0.46, 0.52, 0.26, 1.0)
            elif ptype == 3:  # Scar marks
                loop[color_layer] = (0.32, 0.26, 0.16, 1.0)
            elif ptype == 4:  # Stem body
                loop[color_layer] = (0.38, 0.64, 0.28, 1.0)
            elif ptype == 5:  # Stem cut top
                loop[color_layer] = (0.72, 0.68, 0.50, 1.0)

    # Convert to Blender Mesh
    mesh = bpy.data.meshes.new("Green_Coconut_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Green_Coconut", mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Subdivision Surface Modifier for glossy smooth husk
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # -------------------------------------------------------------
    # 6. PROCEDURAL MATERIAL SETUP
    # -------------------------------------------------------------
    mat = bpy.data.materials.new(name="Coconut_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    
    links.new(attr_node.outputs["Color"], bsdf_node.inputs["Base Color"])
    links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])
    
    def set_bsdf_val(name_list, val):
        for name in name_list:
            if name in bsdf_node.inputs:
                bsdf_node.inputs[name].default_value = val
                return

    set_bsdf_val(["Roughness"], 0.25)
    set_bsdf_val(["Coat Weight", "Coat"], 0.35)
    set_bsdf_val(["Coat Roughness"], 0.12)
    set_bsdf_val(["Subsurface Weight", "Subsurface"], 0.04)

    obj.data.materials.append(mat)
    
    # Center geometry at origin
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = Vector((0, 0, 0))

build_green_coconut()