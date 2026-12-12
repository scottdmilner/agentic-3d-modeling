import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

def assign_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def add_bevel_modifier(obj, width=0.005, segments=3):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    return mod

def add_subsurf_modifier(obj, levels=2):
    mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = levels
    mod.render_levels = levels
    return mod

def create_post(name, location, total_height, is_headboard=True):
    bm = bmesh.new()
    
    z0, z1, z2 = 0.0, 0.25, total_height - 0.06
    w_bot, w_mid, w_top = 0.024, 0.038, 0.038
    
    v1 = bm.verts.new((-w_bot, -w_bot, z0))
    v2 = bm.verts.new(( w_bot, -w_bot, z0))
    v3 = bm.verts.new(( w_bot,  w_bot, z0))
    v4 = bm.verts.new((-w_bot,  w_bot, z0))
    f_bottom = bm.faces.new((v1, v2, v3, v4))
    
    res = bmesh.ops.extrude_face_region(bm, faces=[f_bottom])
    verts_mid = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in verts_mid:
        v.co.z = z1
        v.co.x = math.copysign(w_mid, v.co.x)
        v.co.y = math.copysign(w_mid, v.co.y)
        
    face_z1 = [f for f in bm.faces if abs(f.calc_center_median().z - z1) < 0.001][0]
    
    res2 = bmesh.ops.extrude_face_region(bm, faces=[face_z1])
    verts_top = [v for v in res2['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in verts_top:
        v.co.z = z2
        v.co.x = math.copysign(w_top, v.co.x)
        v.co.y = math.copysign(w_top, v.co.y)
        
    face_z2 = [f for f in bm.faces if abs(f.calc_center_median().z - z2) < 0.001][0]
    res3 = bmesh.ops.extrude_face_region(bm, faces=[face_z2])
    verts_cap1 = [v for v in res3['geom'] if isinstance(v, bmesh.types.BMVert)]
    w_cap = w_top + 0.008
    for v in verts_cap1:
        v.co.z = z2 + 0.02
        v.co.x = math.copysign(w_cap, v.co.x)
        v.co.y = math.copysign(w_cap, v.co.y)
        
    face_cap1 = [f for f in bm.faces if abs(f.calc_center_median().z - (z2 + 0.02)) < 0.001][0]
    res4 = bmesh.ops.extrude_face_region(bm, faces=[face_cap1])
    verts_cap2 = [v for v in res4['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in verts_cap2:
        v.co.z = total_height
        v.co.x *= 0.15
        v.co.y *= 0.15
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    add_bevel_modifier(obj, width=0.004, segments=2)
    return obj

def create_rail(name, start_pos, end_pos, width, height, material):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    p1 = Vector(start_pos)
    p2 = Vector(end_pos)
    center = (p1 + p2) / 2.0
    diff = p2 - p1
    length = diff.length
    
    for v in bm.verts:
        v.co.x *= width / 2.0
        v.co.y *= length / 2.0
        v.co.z *= height / 2.0
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    rot_angle = math.atan2(diff.x, diff.y)
    obj.rotation_euler.z = -rot_angle
    
    bpy.context.collection.objects.link(obj)
    add_bevel_modifier(obj, width=0.005, segments=2)
    if material:
        assign_material(obj, material)
    return obj

def create_headboard(name, location, material):
    bm = bmesh.new()
    width = 1.52
    height = 0.85
    depth = 0.04
    z_bottom = 0.32
    
    hw = width / 2.0
    hd = depth / 2.0
    arch_height = 0.12
    
    nx = 24
    nz = 14
    
    front_verts = []
    back_verts = []
    
    for j in range(nz + 1):
        fz = j / nz
        z_curr = z_bottom + fz * height
        
        row_f = []
        row_b = []
        for i in range(nx + 1):
            fx = i / nx
            x_curr = -hw + fx * width
            
            if j == nz:
                z_actual = z_curr + arch_height * (math.cos(fx * math.pi - math.pi/2))**2
            else:
                z_actual = z_curr
                
            vf = bm.verts.new((x_curr, hd, z_actual))
            vb = bm.verts.new((x_curr, -hd, z_actual))
            row_f.append(vf)
            row_b.append(vb)
        front_verts.append(row_f)
        back_verts.append(row_b)
        
    for j in range(nz):
        for i in range(nx):
            bm.faces.new((front_verts[j][i], front_verts[j+1][i], front_verts[j+1][i+1], front_verts[j][i+1]))
            bm.faces.new((back_verts[j][i], back_verts[j][i+1], back_verts[j+1][i+1], back_verts[j+1][i]))
            
    for j in range(nz):
        bm.faces.new((back_verts[j][0], front_verts[j][0], front_verts[j+1][0], back_verts[j+1][0]))
        bm.faces.new((front_verts[j][nx], back_verts[j][nx], back_verts[j+1][nx], front_verts[j+1][nx]))
        
    for i in range(nx):
        bm.faces.new((back_verts[0][i], back_verts[0][i+1], front_verts[0][i+1], front_verts[0][i]))
        bm.faces.new((front_verts[nz][i], front_verts[nz][i+1], back_verts[nz][i+1], back_verts[nz][i]))
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    add_bevel_modifier(obj, width=0.008, segments=3)
    if material:
        assign_material(obj, material)
        
    return obj

def add_board_mouldings(parent_location, material, is_headboard=True):
    panel_positions = [-0.46, 0.0, 0.46]
    panel_width = 0.36
    panel_height = 0.52 if is_headboard else 0.22
    panel_depth = 0.015
    z_center = 0.72 if is_headboard else 0.44
    
    for idx, px in enumerate(panel_positions):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= panel_width / 2.0
            v.co.y *= panel_depth / 2.0
            v.co.z *= panel_height / 2.0
            
        pname = f"{'HB' if is_headboard else 'FB'}_Panel_{idx}"
        mesh = bpy.data.meshes.new(pname)
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new(pname, mesh)
        y_offset = -0.015 if is_headboard else 0.015
        obj.location = (parent_location[0] + px, parent_location[1] + y_offset, z_center)
        bpy.context.collection.objects.link(obj)
        add_bevel_modifier(obj, width=0.005, segments=2)
        if material:
            assign_material(obj, material)

def create_footboard(name, location, material):
    bm = bmesh.new()
    width = 1.52
    height = 0.32
    depth = 0.04
    z_bottom = 0.28
    
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= width / 2.0
        v.co.y *= depth / 2.0
        v.co.z *= height / 2.0
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (location[0], location[1], z_bottom + height / 2.0)
    bpy.context.collection.objects.link(obj)
    
    add_bevel_modifier(obj, width=0.008, segments=3)
    if material:
        assign_material(obj, material)
        
    return obj

def create_mattress(name, material):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    w, l, h = 1.52, 1.96, 0.24
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= l / 2.0
        v.co.z *= h / 2.0
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (0, 0, 0.38)
    bpy.context.collection.objects.link(obj)
    
    add_bevel_modifier(obj, width=0.04, segments=4)
    if material:
        assign_material(obj, material)
        
    for z_off in [-0.105, 0.105]:
        pipe_bm = bmesh.new()
        pw, pl, ph = w + 0.01, l + 0.01, 0.014
        bmesh.ops.create_cube(pipe_bm, size=1.0)
        for v in pipe_bm.verts:
            v.co.x *= pw / 2.0
            v.co.y *= pl / 2.0
            v.co.z *= ph / 2.0
            
        pipe_mesh = bpy.data.meshes.new(f"Mattress_Piping_{z_off}")
        pipe_bm.to_mesh(pipe_mesh)
        pipe_bm.free()
        
        pipe_obj = bpy.data.objects.new(f"Mattress_Piping_{z_off}", pipe_mesh)
        pipe_obj.location = (0, 0, 0.38 + z_off)
        bpy.context.collection.objects.link(pipe_obj)
        add_bevel_modifier(pipe_obj, width=0.004, segments=2)
        if material:
            assign_material(pipe_obj, material)
            
    return obj

def create_pink_blanket(name, material):
    bm = bmesh.new()
    nx = 24
    ny = 36
    
    verts_grid = []
    for j in range(ny + 1):
        v_frac = j / ny
        y_pos = -1.00 + v_frac * 1.70
        
        row = []
        for i in range(nx + 1):
            u_frac = i / nx
            x_raw = -0.81 + u_frac * 1.62
            
            abs_x = abs(x_raw)
            z_pos = 0.505
            
            if abs_x > 0.74:
                drape = (abs_x - 0.74) / 0.07
                x_pos = math.copysign(0.74 + drape * 0.04, x_raw)
                z_pos -= drape * 0.22
            else:
                x_pos = x_raw
                
            if y_pos < -0.94:
                drape_y = (-0.94 - y_pos) / 0.06
                z_pos -= drape_y * 0.20
                y_pos_final = -0.94 - drape_y * 0.03
            else:
                y_pos_final = y_pos
                
            z_pos += 0.004 * math.sin(u_frac * math.pi * 8) * math.cos(v_frac * math.pi * 6)
            v = bm.verts.new((x_pos, y_pos_final, z_pos))
            row.append(v)
        verts_grid.append(row)
        
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((verts_grid[j][i], verts_grid[j][i+1], verts_grid[j+1][i+1], verts_grid[j+1][i]))
            
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.006
    sol.offset = 0.0
    
    add_subsurf_modifier(obj, levels=2)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        assign_material(obj, material)
        
    return obj

def create_comforter(name, material):
    bm = bmesh.new()
    nx = 30
    ny = 44
    
    verts_grid = []
    for j in range(ny + 1):
        v_frac = j / ny
        
        if v_frac <= 0.72:
            t = v_frac / 0.72
            y_pos = -0.96 + t * 1.18
            z_base = 0.525
            fold_normal_z = 1.0
        elif v_frac <= 0.84:
            t = (v_frac - 0.72) / 0.12
            angle = t * math.pi
            y_pos = 0.22 + 0.08 * math.sin(angle)
            z_base = 0.525 + 0.06 * math.sin(angle)
            fold_normal_z = math.cos(angle)
        else:
            t = (v_frac - 0.84) / 0.16
            y_pos = 0.22 - t * 0.25
            z_base = 0.568
            fold_normal_z = -1.0
            
        row = []
        for i in range(nx + 1):
            u_frac = i / nx
            x_raw = -0.83 + u_frac * 1.66
            
            abs_x = abs(x_raw)
            if abs_x > 0.74 and v_frac <= 0.75:
                drape_factor = (abs_x - 0.74) / 0.09
                x_pos = math.copysign(0.74 + drape_factor * 0.06, x_raw)
                z_pos = z_base - drape_factor * 0.18
            else:
                x_pos = x_raw
                z_pos = z_base
                
            num_pockets_x = 6
            num_pockets_y = 10
            pocket_u = (u_frac * num_pockets_x) % 1.0
            pocket_v = (v_frac * num_pockets_y) % 1.0
            
            puff = math.sin(pocket_u * math.pi) * math.sin(pocket_v * math.pi)
            stitch_depth = 0.010 * puff
            z_final = z_pos + stitch_depth * fold_normal_z
            
            v = bm.verts.new((x_pos, y_pos, z_final))
            row.append(v)
        verts_grid.append(row)
        
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((verts_grid[j][i], verts_grid[j][i+1], verts_grid[j+1][i+1], verts_grid[j+1][i]))
            
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.020
    sol.offset = 0.0
    
    add_subsurf_modifier(obj, levels=2)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        assign_material(obj, material)
        
    return obj

def create_pillow(name, width, depth, height, location, rotation=(0,0,0), material=None):
    bm = bmesh.new()
    subdiv_u, subdiv_v, subdiv_w = 10, 10, 4
    
    u_vals = [-1.0 + 2.0 * i / subdiv_u for i in range(subdiv_u + 1)]
    v_vals = [-1.0 + 2.0 * j / subdiv_v for j in range(subdiv_v + 1)]
    w_vals = [-1.0 + 2.0 * k / subdiv_w for k in range(subdiv_w + 1)]
    
    hw = width / 2.0
    hd = depth / 2.0
    hh = height / 2.0
    
    grid = {}
    for i, u in enumerate(u_vals):
        for j, v in enumerate(v_vals):
            for k, w in enumerate(w_vals):
                puff = (1.0 - u**4) * (1.0 - v**4)
                z_scale = puff if (abs(u) < 0.95 and abs(v) < 0.95) else puff * 0.5
                
                px = u * hw
                py = v * hd
                pz = w * hh * (0.15 + 0.85 * z_scale)
                pz += 0.005 * math.sin(u * math.pi * 2) * math.cos(v * math.pi * 2)
                
                grid[(i, j, k)] = bm.verts.new((px, py, pz))
                
    for i in range(subdiv_u):
        for j in range(subdiv_v):
            for k in range(subdiv_w):
                v000 = grid[(i, j, k)]
                v100 = grid[(i+1, j, k)]
                v110 = grid[(i+1, j+1, k)]
                v010 = grid[(i, j+1, k)]
                v001 = grid[(i, j, k+1)]
                v101 = grid[(i+1, j, k+1)]
                v111 = grid[(i+1, j+1, k+1)]
                v011 = grid[(i, j+1, k+1)]
                
                if k == 0:
                    bm.faces.new((v000, v010, v110, v100))
                if k == subdiv_w - 1:
                    bm.faces.new((v001, v101, v111, v011))
                if i == 0:
                    bm.faces.new((v000, v001, v011, v010))
                if i == subdiv_u - 1:
                    bm.faces.new((v100, v110, v111, v101))
                if j == 0:
                    bm.faces.new((v000, v100, v101, v001))
                if j == subdiv_v - 1:
                    bm.faces.new((v010, v011, v111, v110))
                    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
    add_subsurf_modifier(obj, levels=2)
    
    if material:
        assign_material(obj, material)
        
    return obj

def setup_camera():
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    cam_obj.location = (2.6, -3.2, 2.1)
    
    target = Vector((0.0, 0.0, 0.5))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj

def build_complete_bed():
    clear_scene()
    
    mat_wood = create_material("Wood_Frame", (0.18, 0.09, 0.04, 1.0), roughness=0.35)
    mat_green_mattress = create_material("Green_Mattress", (0.16, 0.38, 0.22, 1.0), roughness=0.7)
    mat_pink_blanket = create_material("Pink_Blanket", (0.88, 0.58, 0.65, 1.0), roughness=0.85)
    mat_comforter = create_material("Cream_Comforter", (0.92, 0.89, 0.82, 1.0), roughness=0.8)
    mat_pillow_white = create_material("Pillow_White", (0.95, 0.95, 0.95, 1.0), roughness=0.9)
    mat_pillow_accent = create_material("Pillow_Accent", (0.22, 0.45, 0.48, 1.0), roughness=0.75)
    
    head_left = create_post("Post_Head_Left", (-0.82, 1.02, 0.0), 1.30, is_headboard=True)
    head_right = create_post("Post_Head_Right", (0.82, 1.02, 0.0), 1.30, is_headboard=True)
    foot_left = create_post("Post_Foot_Left", (-0.82, -1.02, 0.0), 0.65, is_headboard=False)
    foot_right = create_post("Post_Foot_Right", (0.82, -1.02, 0.0), 0.65, is_headboard=False)
    
    for post in [head_left, head_right, foot_left, foot_right]:
        assign_material(post, mat_wood)
        
    create_rail("Rail_Side_Left", (-0.82, -1.02, 0.22), (-0.82, 1.02, 0.22), 0.03, 0.14, mat_wood)
    create_rail("Rail_Side_Right", (0.82, -1.02, 0.22), (0.82, 1.02, 0.22), 0.03, 0.14, mat_wood)
    create_rail("Rail_Foot", (-0.82, -1.02, 0.22), (0.82, -1.02, 0.22), 0.03, 0.14, mat_wood)
    
    for i in range(7):
        sy = -0.85 + i * (1.70 / 6.0)
        create_rail(f"Slat_{i}", (-0.78, sy, 0.25), (0.78, sy, 0.25), 0.08, 0.02, mat_wood)
        
    hb = create_headboard("Headboard", (0.0, 1.02, 0.0), mat_wood)
    add_board_mouldings((0.0, 1.02, 0.0), mat_wood, is_headboard=True)
    
    fb = create_footboard("Footboard", (0.0, -1.02, 0.0), mat_wood)
    add_board_mouldings((0.0, -1.02, 0.0), mat_wood, is_headboard=False)
    
    create_mattress("Mattress", mat_green_mattress)
    create_pink_blanket("Pink_Blanket", mat_pink_blanket)
    create_comforter("Comforter", mat_comforter)
    
    create_pillow("Pillow_Sleep_Left", 0.65, 0.42, 0.15, (-0.38, 0.68, 0.58), (math.radians(18), 0, 0), mat_pillow_white)
    create_pillow("Pillow_Sleep_Right", 0.65, 0.42, 0.15, (0.38, 0.68, 0.58), (math.radians(18), 0, 0), mat_pillow_white)
    
    create_pillow("Pillow_Accent_Left", 0.38, 0.38, 0.12, (-0.32, 0.48, 0.58), (math.radians(22), 0, math.radians(45)), mat_pillow_accent)
    create_pillow("Pillow_Accent_Right", 0.38, 0.38, 0.12, (0.32, 0.48, 0.58), (math.radians(22), 0, math.radians(-45)), mat_pillow_accent)
    
    create_pillow("Pillow_Lumbar", 0.42, 0.25, 0.10, (0.0, 0.40, 0.56), (math.radians(15), 0, 0), mat_pillow_white)
    
    setup_camera()

build_complete_bed()