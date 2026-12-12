import bpy
import math
from mathutils import Vector

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam, do_unlink=True)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light, do_unlink=True)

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

def make_object(name, verts, faces, material=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj

def set_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True

def add_bevel_modifier(obj, width=0.005, segments=2):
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

def create_box(name, cx, cy, cz, dx, dy, dz, material=None):
    hw, hd, hh = dx / 2.0, dy / 2.0, dz / 2.0
    verts = [
        (cx - hw, cy - hd, cz - hh),
        (cx + hw, cy - hd, cz - hh),
        (cx + hw, cy + hd, cz - hh),
        (cx - hw, cy + hd, cz - hh),
        (cx - hw, cy - hd, cz + hh),
        (cx + hw, cy - hd, cz + hh),
        (cx + hw, cy + hd, cz + hh),
        (cx - hw, cy + hd, cz + hh)
    ]
    faces = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7)
    ]
    return make_object(name, verts, faces, material)

def create_post_with_cap(name, cx, cy, z0, z1, w_bot, w_top, cap_h=0.06, material=None):
    verts = []
    faces = []
    
    # Bottom tapered leg
    verts.append((cx - w_bot/2, cy - w_bot/2, z0))
    verts.append((cx + w_bot/2, cy - w_bot/2, z0))
    verts.append((cx + w_bot/2, cy + w_bot/2, z0))
    verts.append((cx - w_bot/2, cy + w_bot/2, z0))
    
    # Post main top
    verts.append((cx - w_top/2, cy - w_top/2, z1))
    verts.append((cx + w_top/2, cy - w_top/2, z1))
    verts.append((cx + w_top/2, cy + w_top/2, z1))
    verts.append((cx - w_top/2, cy + w_top/2, z1))
    
    # Cap flared base
    w_cap = w_top + 0.016
    z_cap1 = z1 + 0.018
    verts.append((cx - w_cap/2, cy - w_cap/2, z_cap1))
    verts.append((cx + w_cap/2, cy - w_cap/2, z_cap1))
    verts.append((cx + w_cap/2, cy + w_cap/2, z_cap1))
    verts.append((cx - w_cap/2, cy + w_cap/2, z_cap1))
    
    # Cap peak top
    w_peak = 0.008
    z_cap2 = z1 + cap_h
    verts.append((cx - w_peak/2, cy - w_peak/2, z_cap2))
    verts.append((cx + w_peak/2, cy - w_peak/2, z_cap2))
    verts.append((cx + w_peak/2, cy + w_peak/2, z_cap2))
    verts.append((cx - w_peak/2, cy + w_peak/2, z_cap2))
    
    faces.append((0, 3, 2, 1))
    faces.extend([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    faces.extend([(4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11)])
    faces.extend([(8, 9, 13, 12), (9, 10, 14, 13), (10, 11, 15, 14), (11, 8, 12, 15)])
    faces.append((12, 13, 14, 15))
    
    obj = make_object(name, verts, faces, material)
    add_bevel_modifier(obj, width=0.003, segments=2)
    return obj

def create_arched_headboard(name, cx, cy, z_base, z_top, width, depth, arch_h, material=None):
    nx = 24
    nz = 12
    hw = width / 2.0
    hd = depth / 2.0
    
    verts = []
    faces = []
    front_indices = []
    back_indices = []
    
    for j in range(nz + 1):
        fz = j / nz
        z_curr = z_base + fz * (z_top - z_base)
        row_f = []
        row_b = []
        for i in range(nx + 1):
            fx = i / nx
            x_curr = cx - hw + fx * width
            
            if j == nz:
                norm_x = (fx - 0.5) * 2.0
                z_actual = z_curr + arch_h * max(0.0, (1.0 - norm_x**2))
            else:
                z_actual = z_curr
                
            idx_f = len(verts)
            verts.append((x_curr, cy - hd, z_actual))
            row_f.append(idx_f)
            
            idx_b = len(verts)
            verts.append((x_curr, cy + hd, z_actual))
            row_b.append(idx_b)
            
        front_indices.append(row_f)
        back_indices.append(row_b)
        
    for j in range(nz):
        for i in range(nx):
            faces.append((front_indices[j][i], front_indices[j][i+1], front_indices[j+1][i+1], front_indices[j+1][i]))
            faces.append((back_indices[j][i], back_indices[j+1][i], back_indices[j+1][i+1], back_indices[j][i+1]))
            
    for j in range(nz):
        faces.append((back_indices[j][0], front_indices[j][0], front_indices[j+1][0], back_indices[j+1][0]))
        faces.append((front_indices[j][nx], back_indices[j][nx], back_indices[j+1][nx], front_indices[j+1][nx]))
        
    for i in range(nx):
        faces.append((front_indices[0][i], back_indices[0][i], back_indices[0][i+1], front_indices[0][i+1]))
        faces.append((front_indices[nz][i], front_indices[nz][i+1], back_indices[nz][i+1], back_indices[nz][i]))
        
    obj = make_object(name, verts, faces, material)
    add_bevel_modifier(obj, width=0.005, segments=2)
    return obj

def create_mattress(name, cx, cy, cz, width, length, height, material=None):
    obj = create_box(name, cx, cy, cz, width, length, height, material)
    add_bevel_modifier(obj, width=0.035, segments=4)
    
    # Piping trim details around top and bottom perimeter
    for offset_z in [-height/2 + 0.012, height/2 - 0.012]:
        pipe = create_box(f"{name}_Piping_{offset_z:.2f}", cx, cy, cz + offset_z, width + 0.012, length + 0.012, 0.014, material)
        add_bevel_modifier(pipe, width=0.004, segments=2)
    return obj

def create_pink_blanket(name, material=None):
    nx = 28
    ny = 38
    
    verts = []
    grid = []
    
    for j in range(ny + 1):
        v_frac = j / ny
        y_pos = -0.98 + v_frac * 1.25
        row = []
        for i in range(nx + 1):
            u_frac = i / nx
            x_raw = -0.73 + u_frac * 1.46
            
            abs_x = abs(x_raw)
            z_pos = 0.555
            x_pos = x_raw
            y_pos_final = y_pos
            
            # Side drapes
            if abs_x > 0.67:
                drape = (abs_x - 0.67) / 0.06
                x_pos = math.copysign(0.67 + drape * 0.04, x_raw)
                z_pos -= drape * 0.22
                
            # Foot drape
            if y_pos < -0.92:
                drape_y = (-0.92 - y_pos) / 0.06
                z_pos -= drape_y * 0.22
                y_pos_final = -0.92 - drape_y * 0.03
                
            # Subtle fabric ripples
            z_pos += 0.004 * math.sin(u_frac * math.pi * 6) * math.cos(v_frac * math.pi * 5)
            
            idx = len(verts)
            verts.append((x_pos, y_pos_final, z_pos))
            row.append(idx)
        grid.append(row)
        
    faces = []
    for j in range(ny):
        for i in range(nx):
            faces.append((grid[j][i], grid[j][i+1], grid[j+1][i+1], grid[j+1][i]))
            
    obj = make_object(name, verts, faces, material)
    
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.007
    
    set_smooth(obj)
    add_subsurf_modifier(obj, levels=2)
    return obj

def create_folded_comforter(name, material=None):
    nx = 30
    ny = 44
    
    verts = []
    grid = []
    
    for j in range(ny + 1):
        v_frac = j / ny
        
        # Folded shape parameterization
        if v_frac <= 0.70:
            t = v_frac / 0.70
            y_pos = -0.95 + t * 1.15
            z_base = 0.575
            normal_z = 1.0
        elif v_frac <= 0.85:
            t = (v_frac - 0.70) / 0.15
            angle = t * math.pi
            y_pos = 0.20 + 0.08 * math.sin(angle)
            z_base = 0.575 + 0.065 * math.sin(angle)
            normal_z = math.cos(angle)
        else:
            t = (v_frac - 0.85) / 0.15
            y_pos = 0.20 - t * 0.24
            z_base = 0.615
            normal_z = -1.0
            
        row = []
        for i in range(nx + 1):
            u_frac = i / nx
            x_raw = -0.74 + u_frac * 1.48
            abs_x = abs(x_raw)
            
            if abs_x > 0.67 and v_frac <= 0.72:
                drape = (abs_x - 0.67) / 0.07
                x_pos = math.copysign(0.67 + drape * 0.05, x_raw)
                z_pos = z_base - drape * 0.20
            else:
                x_pos = x_raw
                z_pos = z_base
                
            # Quilted puff pattern
            puff_u = math.sin((u_frac * 6 % 1.0) * math.pi)
            puff_v = math.sin((v_frac * 10 % 1.0) * math.pi)
            quilt_puff = 0.012 * puff_u * puff_v
            
            z_final = z_pos + quilt_puff * normal_z
            
            idx = len(verts)
            verts.append((x_pos, y_pos, z_final))
            row.append(idx)
        grid.append(row)
        
    faces = []
    for j in range(ny):
        for i in range(nx):
            faces.append((grid[j][i], grid[j][i+1], grid[j+1][i+1], grid[j+1][i]))
            
    obj = make_object(name, verts, faces, material)
    
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.018
    
    set_smooth(obj)
    add_subsurf_modifier(obj, levels=2)
    return obj

def create_pillow(name, width, depth, height, location, rotation=(0, 0, 0), material=None):
    nu, nv, nw = 12, 10, 4
    hw, hd, hh = width / 2.0, depth / 2.0, height / 2.0
    
    verts = []
    grid = {}
    
    for i in range(nu + 1):
        u = -1.0 + 2.0 * i / nu
        for j in range(nv + 1):
            v = -1.0 + 2.0 * j / nv
            for k in range(nw + 1):
                w = -1.0 + 2.0 * k / nw
                
                puff = max(0.0, (1.0 - u**4) * (1.0 - v**4))
                z = w * hh * (0.2 + 0.8 * puff)
                x = u * hw * (0.95 + 0.05 * (1.0 - w**2))
                y = v * hd * (0.95 + 0.05 * (1.0 - w**2))
                
                z += 0.003 * math.sin(u * math.pi * 3) * math.cos(v * math.pi * 3)
                
                idx = len(verts)
                verts.append((x, y, z))
                grid[(i, j, k)] = idx
                
    faces = []
    for i in range(nu):
        for j in range(nv):
            for k in range(nw):
                if k == 0:
                    faces.append((grid[(i, j, 0)], grid[(i, j+1, 0)], grid[(i+1, j+1, 0)], grid[(i+1, j, 0)]))
                if k == nw - 1:
                    faces.append((grid[(i, j, nw)], grid[(i+1, j, nw)], grid[(i+1, j+1, nw)], grid[(i, j+1, nw)]))
                if i == 0:
                    faces.append((grid[(0, j, k)], grid[(0, j, k+1)], grid[(0, j+1, k+1)], grid[(0, j+1, k)]))
                if i == nu - 1:
                    faces.append((grid[(nu, j, k)], grid[(nu, j+1, k)], grid[(nu, j+1, k+1)], grid[(nu, j, k+1)]))
                if j == 0:
                    faces.append((grid[(i, 0, k)], grid[(i+1, 0, k)], grid[(i+1, 0, k+1)], grid[(i, 0, k+1)]))
                if j == nv - 1:
                    faces.append((grid[(i, nv, k)], grid[(i, nv, k+1)], grid[(i+1, nv, k+1)], grid[(i+1, nv, k)]))
                    
    obj = make_object(name, verts, faces, material)
    obj.location = location
    obj.rotation_euler = rotation
    set_smooth(obj)
    add_subsurf_modifier(obj, levels=2)
    return obj

def setup_camera_and_lighting():
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    cam_obj.location = (2.7, -3.3, 2.2)
    target = Vector((0.0, 0.0, 0.45))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    bpy.context.scene.camera = cam_obj

    # Key light
    key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
    key_light_data.energy = 250.0
    key_light_data.size = 2.0
    key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
    key_light_obj.location = (3.0, -2.0, 4.0)
    key_light_obj.rotation_euler = (math.radians(35), math.radians(20), math.radians(-30))
    bpy.context.collection.objects.link(key_light_obj)

    # Fill light
    fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_light_data.energy = 90.0
    fill_light_data.size = 3.0
    fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light_obj.location = (-2.5, -2.5, 3.0)
    bpy.context.collection.objects.link(fill_light_obj)

def build_bed():
    clear_scene()
    
    # Materials
    mat_wood = create_material("Wood_Frame", (0.22, 0.12, 0.05, 1.0), roughness=0.35)
    mat_green_mattress = create_material("Green_Mattress", (0.18, 0.38, 0.24, 1.0), roughness=0.7)
    mat_pink_blanket = create_material("Pink_Blanket", (0.88, 0.62, 0.68, 1.0), roughness=0.85)
    mat_comforter = create_material("Cream_Comforter", (0.92, 0.90, 0.84, 1.0), roughness=0.8)
    mat_pillow_white = create_material("Pillow_White", (0.96, 0.96, 0.96, 1.0), roughness=0.9)
    mat_pillow_accent = create_material("Pillow_Accent", (0.82, 0.48, 0.55, 1.0), roughness=0.8)
    
    # Posts with tapered legs and decorative caps
    head_left = create_post_with_cap("Post_Head_Left", -0.74, 0.98, 0.0, 1.25, 0.040, 0.065, cap_h=0.06, material=mat_wood)
    head_right = create_post_with_cap("Post_Head_Right", 0.74, 0.98, 0.0, 1.25, 0.040, 0.065, cap_h=0.06, material=mat_wood)
    foot_left = create_post_with_cap("Post_Foot_Left", -0.74, -0.98, 0.0, 0.62, 0.040, 0.065, cap_h=0.05, material=mat_wood)
    foot_right = create_post_with_cap("Post_Foot_Right", 0.74, -0.98, 0.0, 0.62, 0.040, 0.065, cap_h=0.05, material=mat_wood)
    
    # Frame side and end rails
    create_box("Rail_Side_Left", -0.74, 0.0, 0.27, 0.035, 1.96, 0.14, mat_wood)
    create_box("Rail_Side_Right", 0.74, 0.0, 0.27, 0.035, 1.96, 0.14, mat_wood)
    create_box("Rail_Foot", 0.0, -0.98, 0.27, 1.48, 0.035, 0.14, mat_wood)
    create_box("Rail_Head", 0.0, 0.98, 0.27, 1.48, 0.035, 0.14, mat_wood)
    
    # Support Slats
    for i in range(8):
        sy = -0.85 + i * (1.70 / 7.0)
        create_box(f"Slat_{i}", 0.0, sy, 0.31, 1.42, 0.08, 0.02, mat_wood)
        
    # Decorative Headboard
    create_arched_headboard("Headboard_Main", 0.0, 0.98, 0.35, 1.15, 1.41, 0.038, 0.12, mat_wood)
    # Headboard decorative panels
    for idx, px in enumerate([-0.42, 0.0, 0.42]):
        p = create_box(f"HB_Panel_{idx}", px, 0.965, 0.72, 0.34, 0.015, 0.52, mat_wood)
        add_bevel_modifier(p, width=0.004, segments=2)
        
    # Decorative Footboard
    create_box("Footboard_Main", 0.0, -0.98, 0.48, 1.41, 0.038, 0.28, mat_wood)
    for idx, px in enumerate([-0.42, 0.0, 0.42]):
        p = create_box(f"FB_Panel_{idx}", px, -0.965, 0.48, 0.34, 0.015, 0.20, mat_wood)
        add_bevel_modifier(p, width=0.004, segments=2)
        
    # Green Mattress
    create_mattress("Mattress", 0.0, 0.0, 0.44, 1.42, 1.90, 0.22, mat_green_mattress)
    
    # Layered Bedding
    create_pink_blanket("Pink_Blanket", mat_pink_blanket)
    create_folded_comforter("Folded_Comforter", mat_comforter)
    
    # Pillows arranged at head
    # Back sleeping pillows
    create_pillow("Pillow_Main_Left", 0.62, 0.42, 0.15, (-0.36, 0.70, 0.62), (math.radians(20), 0, math.radians(2)), mat_pillow_white)
    create_pillow("Pillow_Main_Right", 0.62, 0.42, 0.15, (0.36, 0.70, 0.62), (math.radians(20), 0, math.radians(-2)), mat_pillow_white)
    
    # Front accent pillows
    create_pillow("Pillow_Accent_Left", 0.38, 0.38, 0.13, (-0.32, 0.52, 0.60), (math.radians(25), 0, math.radians(35)), mat_pillow_accent)
    create_pillow("Pillow_Accent_Right", 0.38, 0.38, 0.13, (0.30, 0.52, 0.60), (math.radians(25), 0, math.radians(-35)), mat_pillow_accent)
    
    # Center lumbar pillow
    create_pillow("Pillow_Lumbar", 0.44, 0.25, 0.11, (0.0, 0.44, 0.57), (math.radians(15), 0, 0), mat_pillow_white)
    
    setup_camera_and_lighting()

build_bed()
