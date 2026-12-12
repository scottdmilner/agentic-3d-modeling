import math
import bmesh
import bpy
from mathutils import Vector, Euler

def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_screen_material(name="Display_Screen_Mat"):
    """Procedural gray cloud-textured display surface material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_texcoord = nodes.new(type='ShaderNodeTexCoord')
    
    node_out.location = (400, 0)
    node_bsdf.location = (100, 0)
    node_ramp.location = (-150, 0)
    node_noise.location = (-400, 0)
    node_texcoord.location = (-650, 0)
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 14.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 5.0
    if 'Roughness' in node_noise.inputs:
        node_noise.inputs['Roughness'].default_value = 0.6
    
    node_ramp.color_ramp.elements[0].position = 0.2
    node_ramp.color_ramp.elements[0].color = (0.15, 0.16, 0.18, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.8
    node_ramp.color_ramp.elements[1].color = (0.35, 0.38, 0.42, 1.0)
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.3
    if 'Metallic' in node_bsdf.inputs:
        node_bsdf.inputs['Metallic'].default_value = 0.0
    
    links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def create_bezel_material(name="Tan_Silver_Bezel_Mat"):
    """Light tan-and-silver metallic bezel material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    
    node_out.location = (300, 0)
    node_bsdf.location = (0, 0)
    node_ramp.location = (-250, 0)
    node_noise.location = (-500, 0)
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 20.0
        
    node_ramp.color_ramp.elements[0].position = 0.35
    node_ramp.color_ramp.elements[0].color = (0.78, 0.74, 0.68, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.65
    node_ramp.color_ramp.elements[1].color = (0.85, 0.86, 0.88, 1.0)
    
    if 'Metallic' in node_bsdf.inputs:
        node_bsdf.inputs['Metallic'].default_value = 0.85
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.25
        
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def create_dark_material(name="Dark_Mat"):
    """Dark charcoal matte material for stand base and rear housing."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.06, 1.0)
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 0.15
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.4
    return mat

def create_silver_material(name="Silver_Metal_Mat"):
    """Brushed silver metallic material for stand arm accents."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.75, 0.77, 0.80, 1.0)
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 0.95
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_led_material(name="LED_Accent_Mat"):
    """Emissive status indicator LED material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.1, 0.7, 1.0, 1.0)
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (0.1, 0.7, 1.0, 1.0)
        if 'Emission Strength' in bsdf.inputs:
            bsdf.inputs['Emission Strength'].default_value = 4.0
    return mat

def create_quad_cylinder_obj(name, radius, depth, grid_n=2, location=(0,0,0), rotation=(0,0,0), mat=None):
    """Creates a cylinder capped with quad grids (100% quads, no n-gons or triangle fans)."""
    bm = bmesh.new()
    rot_euler = Euler(rotation, 'XYZ')
    
    bot_verts = []
    top_verts = []
    
    for j in range(grid_n + 1):
        bot_row = []
        top_row = []
        y_raw = -1.0 + 2.0 * j / grid_n
        for i in range(grid_n + 1):
            x_raw = -1.0 + 2.0 * i / grid_n
            x_c = x_raw * math.sqrt(1.0 - 0.5 * y_raw * y_raw) * radius
            y_c = y_raw * math.sqrt(1.0 - 0.5 * x_raw * x_raw) * radius
            
            p_bot = Vector((x_c, y_c, -depth / 2.0))
            p_top = Vector((x_c, y_c, depth / 2.0))
            
            p_bot.rotate(rot_euler)
            p_top.rotate(rot_euler)
            
            p_bot += Vector(location)
            p_top += Vector(location)
            
            bot_row.append(bm.verts.new(p_bot))
            top_row.append(bm.verts.new(p_top))
        bot_verts.append(bot_row)
        top_verts.append(top_row)
        
    for j in range(grid_n):
        for i in range(grid_n):
            bm.faces.new([bot_verts[j][i], bot_verts[j+1][i], bot_verts[j+1][i+1], bot_verts[j][i+1]])
            bm.faces.new([top_verts[j][i], top_verts[j][i+1], top_verts[j+1][i+1], top_verts[j+1][i]])
            
    perimeter = []
    for i in range(grid_n):
        perimeter.append((0, i))
    for j in range(grid_n):
        perimeter.append((j, grid_n))
    for i in range(grid_n, 0, -1):
        perimeter.append((grid_n, i))
    for j in range(grid_n, 0, -1):
        perimeter.append((j, 0))
        
    num_p = len(perimeter)
    for k in range(num_p):
        k_next = (k + 1) % num_p
        p1 = perimeter[k]
        p2 = perimeter[k_next]
        bm.faces.new([
            bot_verts[p1[0]][p1[1]],
            bot_verts[p2[0]][p2[1]],
            top_verts[p2[0]][p2[1]],
            top_verts[p1[0]][p1[1]]
        ])
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj

def build_base_stand(mat_dark, mat_silver):
    """Construct the wide rectangular dark base stand with 100% clean quad grid topology."""
    bm = bmesh.new()
    
    w_bot, d_bot = 0.26, 0.18
    w_top, d_top = 0.246, 0.166
    z0, z1 = 0.003, 0.015
    y_center = 0.01
    
    nx, ny = 8, 8
    bot_grid = []
    top_grid = []
    p_exponent = 3.5
    
    for j in range(ny + 1):
        bot_row = []
        top_row = []
        v_raw = -1.0 + 2.0 * j / ny
        for i in range(nx + 1):
            u_raw = -1.0 + 2.0 * i / nx
            
            u_abs, v_abs = abs(u_raw), abs(v_raw)
            norm = (u_abs**p_exponent + v_abs**p_exponent)**(1.0 / p_exponent) if (u_abs > 0 or v_abs > 0) else 0.0
            if norm > 1e-6:
                max_val = max(u_abs, v_abs)
                factor = max_val / norm
                u_c = u_raw * factor
                v_c = v_raw * factor
            else:
                u_c, v_c = u_raw, v_raw
                
            x_b = u_c * (w_bot / 2.0)
            y_b = y_center + v_c * (d_bot / 2.0)
            
            x_t = u_c * (w_top / 2.0)
            y_t = y_center + v_c * (d_top / 2.0)
            
            edge_factor = (u_c**4 + v_c**4)
            z_t_val = z1 - 0.0015 * edge_factor
            
            bot_row.append(bm.verts.new((x_b, y_b, z0)))
            top_row.append(bm.verts.new((x_t, y_t, z_t_val)))
            
        bot_grid.append(bot_row)
        top_grid.append(top_row)
        
    for j in range(ny):
        for i in range(nx):
            bm.faces.new([
                bot_grid[j][i],
                bot_grid[j+1][i],
                bot_grid[j+1][i+1],
                bot_grid[j][i+1]
            ])
            
    for j in range(ny):
        for i in range(nx):
            bm.faces.new([
                top_grid[j][i],
                top_grid[j][i+1],
                top_grid[j+1][i+1],
                top_grid[j+1][i]
            ])
            
    perimeter = []
    for i in range(nx):
        perimeter.append((0, i))
    for j in range(ny):
        perimeter.append((j, nx))
    for i in range(nx, 0, -1):
        perimeter.append((ny, i))
    for j in range(ny, 0, -1):
        perimeter.append((j, 0))
        
    num_p = len(perimeter)
    for k in range(num_p):
        k_next = (k + 1) % num_p
        p1 = perimeter[k]
        p2 = perimeter[k_next]
        bm.faces.new([
            bot_grid[p1[0]][p1[1]],
            bot_grid[p2[0]][p2[1]],
            top_grid[p2[0]][p2[1]],
            top_grid[p1[0]][p1[1]]
        ])
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Base_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_base = bpy.data.objects.new("Monitor_Base", mesh)
    bpy.context.collection.objects.link(obj_base)
    obj_base.data.materials.append(mat_dark)
    
    feet_positions = [
        (-w_bot*0.42, y_center - d_bot*0.40, z0/2),
        ( w_bot*0.42, y_center - d_bot*0.40, z0/2),
        (-w_bot*0.42, y_center + d_bot*0.40, z0/2),
        ( w_bot*0.42, y_center + d_bot*0.40, z0/2),
    ]
    for i, pos in enumerate(feet_positions):
        foot = create_quad_cylinder_obj(
            f"Rubber_Foot_{i+1}", radius=0.009, depth=z0, grid_n=2,
            location=pos, mat=mat_dark
        )
        foot.parent = obj_base
        
    collar = create_quad_cylinder_obj(
        "Arm_Attachment_Collar", radius=0.024, depth=0.004, grid_n=2,
        location=(0, y_center + 0.04, z1 + 0.002), mat=mat_silver
    )
    collar.parent = obj_base
    
    return obj_base

def build_pedestal_arm(mat_silver, mat_dark):
    """Construct the slim central pedestal arm with quad end-caps and continuous edge loops."""
    bm = bmesh.new()
    
    p1 = Vector((0, 0.050, 0.015))
    p2 = Vector((0, 0.068, 0.330))
    steps = 18
    w_bottom, d_bottom = 0.038, 0.028
    w_top, d_top = 0.032, 0.022
    
    grid_n = 4
    num_ring = 4 * grid_n
    
    rings = []
    for i in range(steps + 1):
        t = i / steps
        pos = p1.lerp(p2, t)
        w = w_bottom + (w_top - w_bottom) * t
        d = d_bottom + (d_top - d_bottom) * t
        
        current_ring = []
        for r in range(num_ring):
            angle = 2 * math.pi * r / num_ring
            rx = math.cos(angle)
            ry = math.sin(angle)
            x = (abs(rx)**0.65) * math.copysign(1, rx) * (w / 2)
            y = (abs(ry)**0.65) * math.copysign(1, ry) * (d / 2)
            v = bm.verts.new((pos.x + x, pos.y + y, pos.z))
            current_ring.append(v)
        rings.append(current_ring)
        
    for i in range(steps):
        r1 = rings[i]
        r2 = rings[i+1]
        for r in range(num_ring):
            r_next = (r + 1) % num_ring
            bm.faces.new([r1[r], r1[r_next], r2[r_next], r2[r]])
            
    bot_grid_verts = [[None]*(grid_n+1) for _ in range(grid_n+1)]
    top_grid_verts = [[None]*(grid_n+1) for _ in range(grid_n+1)]
    
    perimeter = []
    for k in range(grid_n):
        perimeter.append((0, k))
    for j in range(grid_n):
        perimeter.append((j, grid_n))
    for k in range(grid_n, 0, -1):
        perimeter.append((grid_n, k))
    for j in range(grid_n, 0, -1):
        perimeter.append((j, 0))
        
    for idx, (j, k) in enumerate(perimeter):
        bot_grid_verts[j][k] = rings[0][idx]
        top_grid_verts[j][k] = rings[-1][idx]
        
    for j in range(1, grid_n):
        for k in range(1, grid_n):
            u_raw = -1.0 + 2.0 * k / grid_n
            v_raw = -1.0 + 2.0 * j / grid_n
            
            x_b = (abs(u_raw)**0.65) * math.copysign(1, u_raw) * (w_bottom / 2)
            y_b = (abs(v_raw)**0.65) * math.copysign(1, v_raw) * (d_bottom / 2)
            bot_grid_verts[j][k] = bm.verts.new((p1.x + x_b, p1.y + y_b, p1.z))
            
            x_t = (abs(u_raw)**0.65) * math.copysign(1, u_raw) * (w_top / 2)
            y_t = (abs(v_raw)**0.65) * math.copysign(1, v_raw) * (d_top / 2)
            top_grid_verts[j][k] = bm.verts.new((p2.x + x_t, p2.y + y_t, p2.z))
            
    for j in range(grid_n):
        for k in range(grid_n):
            bm.faces.new([
                bot_grid_verts[j][k],
                bot_grid_verts[j+1][k],
                bot_grid_verts[j+1][k+1],
                bot_grid_verts[j][k+1]
            ])
            bm.faces.new([
                top_grid_verts[j][k],
                top_grid_verts[j][k+1],
                top_grid_verts[j+1][k+1],
                top_grid_verts[j+1][k]
            ])
            
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Arm_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_arm = bpy.data.objects.new("Monitor_Arm", mesh)
    bpy.context.collection.objects.link(obj_arm)
    obj_arm.data.materials.append(mat_silver)
    
    cutter = create_quad_cylinder_obj(
        "Arm_Hole_Cutter", radius=0.011, depth=0.06, grid_n=2,
        location=(0, 0.056, 0.115), rotation=(math.radians(90), 0, 0)
    )
    cutter.hide_viewport = True
    cutter.hide_render = True
    
    bool_mod = obj_arm.modifiers.new(name="CablePassThrough", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = cutter
    
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.012, minor_radius=0.002,
        location=(0, 0.056, 0.115),
        major_segments=24, minor_segments=12
    )
    clip = bpy.context.active_object
    clip.name = "Cable_Grommet"
    clip.rotation_euler = (math.radians(90), 0, 0)
    clip.data.materials.append(mat_dark)
    clip.parent = obj_arm
    
    hinge = create_quad_cylinder_obj(
        "Tilt_Hinge_Joint", radius=0.016, depth=0.048, grid_n=2,
        location=(0, 0.068, 0.33), rotation=(0, math.radians(90), 0),
        mat=mat_silver
    )
    hinge.parent = obj_arm
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.050, 0.33))
    bracket = bpy.context.active_object
    bracket.name = "VESA_Mount_Neck"
    bracket.scale = (0.042, 0.024, 0.042)
    bracket.data.materials.append(mat_dark)
    bracket.parent = obj_arm
    
    return obj_arm

def build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led):
    """Construct the monitor head assembly: screen, tan/silver bezel, rear cover with 100% quads."""
    head_center = Vector((0, 0.020, 0.350))
    
    w_outer, h_outer = 0.540, 0.318
    w_inner, h_inner = 0.528, 0.296
    d_bezel = 0.016
    chin_h = 0.016
    
    z_min_out = head_center.z - h_outer/2
    z_max_out = head_center.z + h_outer/2
    x_min_out = -w_outer/2
    x_max_out = w_outer/2
    
    z_min_in = head_center.z - h_outer/2 + chin_h
    z_max_in = head_center.z + h_outer/2 - 0.006
    x_min_in = -w_inner/2
    x_max_in = w_inner/2
    
    y_front = head_center.y - d_bezel/2
    y_front_bevel = y_front + 0.0015
    y_back = head_center.y + d_bezel/2
    
    bm_bezel = bmesh.new()
    
    v_out_b = [
        bm_bezel.verts.new((x_min_out, y_back, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_back, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_back, z_max_out)),
        bm_bezel.verts.new((x_min_out, y_back, z_max_out))
    ]
    v_out_f = [
        bm_bezel.verts.new((x_min_out, y_front_bevel, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_front_bevel, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_front_bevel, z_max_out)),
        bm_bezel.verts.new((x_min_out, y_front_bevel, z_max_out))
    ]
    b_off = 0.0015
    v_out_bv = [
        bm_bezel.verts.new((x_min_out + b_off, y_front, z_min_out + b_off)),
        bm_bezel.verts.new((x_max_out - b_off, y_front, z_min_out + b_off)),
        bm_bezel.verts.new((x_max_out - b_off, y_front, z_max_out - b_off)),
        bm_bezel.verts.new((x_min_out + b_off, y_front, z_max_out - b_off))
    ]
    v_in_f = [
        bm_bezel.verts.new((x_min_in, y_front + 0.002, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_front + 0.002, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_front + 0.002, z_max_in)),
        bm_bezel.verts.new((x_min_in, y_front + 0.002, z_max_in))
    ]
    v_in_b = [
        bm_bezel.verts.new((x_min_in, y_back, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_back, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_back, z_max_in)),
        bm_bezel.verts.new((x_min_in, y_back, z_max_in))
    ]
    
    bm_bezel.faces.new([v_out_bv[0], v_out_bv[1], v_in_f[1], v_in_f[0]])
    bm_bezel.faces.new([v_out_bv[1], v_out_bv[2], v_in_f[2], v_in_f[1]])
    bm_bezel.faces.new([v_out_bv[2], v_out_bv[3], v_in_f[3], v_in_f[2]])
    bm_bezel.faces.new([v_out_bv[3], v_out_bv[0], v_in_f[0], v_in_f[3]])
    
    bm_bezel.faces.new([v_out_f[0], v_out_f[1], v_out_bv[1], v_out_bv[0]])
    bm_bezel.faces.new([v_out_f[1], v_out_f[2], v_out_bv[2], v_out_bv[1]])
    bm_bezel.faces.new([v_out_f[2], v_out_f[3], v_out_bv[3], v_out_bv[2]])
    bm_bezel.faces.new([v_out_f[3], v_out_f[0], v_out_bv[0], v_out_bv[3]])

    bm_bezel.faces.new([v_out_b[0], v_out_b[1], v_out_f[1], v_out_f[0]])
    bm_bezel.faces.new([v_out_b[1], v_out_b[2], v_out_f[2], v_out_f[1]])
    bm_bezel.faces.new([v_out_b[2], v_out_b[3], v_out_f[3], v_out_f[2]])
    bm_bezel.faces.new([v_out_b[3], v_out_b[0], v_out_f[0], v_out_f[3]])
    
    bm_bezel.faces.new([v_in_f[0], v_in_f[1], v_in_b[1], v_in_b[0]])
    bm_bezel.faces.new([v_in_f[1], v_in_f[2], v_in_b[2], v_in_b[1]])
    bm_bezel.faces.new([v_in_f[2], v_in_f[3], v_in_b[3], v_in_b[2]])
    bm_bezel.faces.new([v_in_f[3], v_in_f[0], v_in_b[0], v_in_b[3]])

    bm_bezel.faces.new([v_in_b[0], v_in_b[1], v_out_b[1], v_out_b[0]])
    bm_bezel.faces.new([v_in_b[1], v_in_b[2], v_out_b[2], v_out_b[1]])
    bm_bezel.faces.new([v_in_b[2], v_in_b[3], v_out_b[3], v_out_b[2]])
    bm_bezel.faces.new([v_in_b[3], v_in_b[0], v_out_b[0], v_out_b[3]])
        
    for f in bm_bezel.faces:
        f.smooth = True

    bezel_mesh = bpy.data.meshes.new("Bezel_Mesh")
    bm_bezel.to_mesh(bezel_mesh)
    bm_bezel.free()
    
    obj_bezel = bpy.data.objects.new("Monitor_Bezel", bezel_mesh)
    bpy.context.collection.objects.link(obj_bezel)
    obj_bezel.data.materials.append(mat_bezel)
    
    bm_screen = bmesh.new()
    y_screen_front = y_front - 0.0005
    y_screen_back = y_front + 0.003
    
    vs = [
        bm_screen.verts.new((x_min_in, y_screen_front, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_front, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_front, z_max_in)),
        bm_screen.verts.new((x_min_in, y_screen_front, z_max_in)),
        bm_screen.verts.new((x_min_in, y_screen_back, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_back, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_back, z_max_in)),
        bm_screen.verts.new((x_min_in, y_screen_back, z_max_in)),
    ]
    
    bm_screen.faces.new([vs[3], vs[2], vs[1], vs[0]])
    bm_screen.faces.new([vs[4], vs[5], vs[6], vs[7]])
    bm_screen.faces.new([vs[0], vs[1], vs[5], vs[4]])
    bm_screen.faces.new([vs[1], vs[2], vs[6], vs[5]])
    bm_screen.faces.new([vs[2], vs[3], vs[7], vs[6]])
    bm_screen.faces.new([vs[3], vs[0], vs[4], vs[7]])
            
    screen_mesh = bpy.data.meshes.new("Screen_Mesh")
    bm_screen.to_mesh(screen_mesh)
    bm_screen.free()
    
    obj_screen = bpy.data.objects.new("Monitor_Screen", screen_mesh)
    bpy.context.collection.objects.link(obj_screen)
    obj_screen.data.materials.append(mat_screen)
    obj_screen.parent = obj_bezel

    bm_back = bmesh.new()
    w_housing, h_housing = 0.44, 0.26
    y_housing_max = y_back + 0.028
    grid_n = 4
    
    rear_grid = []
    for j in range(grid_n + 1):
        row = []
        v_frac = -1.0 + 2.0 * j / grid_n
        for i in range(grid_n + 1):
            u_frac = -1.0 + 2.0 * i / grid_n
            x = u_frac * (w_housing / 2.0)
            z = head_center.z + v_frac * (h_housing / 2.0)
            row.append(bm_back.verts.new((x, y_housing_max, z)))
        rear_grid.append(row)
        
    for j in range(grid_n):
        for i in range(grid_n):
            bm_back.faces.new([
                rear_grid[j][i],
                rear_grid[j][i+1],
                rear_grid[j+1][i+1],
                rear_grid[j+1][i]
            ])
            
    bevel_ring = []
    for j in range(grid_n + 1):
        row = []
        v_frac = -1.0 + 2.0 * j / grid_n
        for i in range(grid_n + 1):
            u_frac = -1.0 + 2.0 * i / grid_n
            b_factor = 1.05
            x = u_frac * (w_housing / 2.0) * b_factor
            z = head_center.z + v_frac * (h_housing / 2.0) * b_factor
            y = y_housing_max - 0.005
            row.append(bm_back.verts.new((x, y, z)))
        bevel_ring.append(row)
        
    perimeter = []
    for i in range(grid_n):
        perimeter.append((0, i))
    for j in range(grid_n):
        perimeter.append((j, grid_n))
    for i in range(grid_n, 0, -1):
        perimeter.append((grid_n, i))
    for j in range(grid_n, 0, -1):
        perimeter.append((j, 0))
        
    num_p = len(perimeter)
    for k in range(num_p):
        k_next = (k + 1) % num_p
        p1 = perimeter[k]
        p2 = perimeter[k_next]
        bm_back.faces.new([
            rear_grid[p1[0]][p1[1]],
            rear_grid[p2[0]][p2[1]],
            bevel_ring[p2[0]][p2[1]],
            bevel_ring[p1[0]][p1[1]]
        ])
        
    outer_verts = []
    for i in range(grid_n):
        frac = i / grid_n
        x = x_min_out + frac * w_outer
        outer_verts.append(bm_back.verts.new((x, y_back, z_min_out)))
    for j in range(grid_n):
        frac = j / grid_n
        z = z_min_out + frac * h_outer
        outer_verts.append(bm_back.verts.new((x_max_out, y_back, z)))
    for i in range(grid_n, 0, -1):
        frac = i / grid_n
        x = x_min_out + frac * w_outer
        outer_verts.append(bm_back.verts.new((x, y_back, z_max_out)))
    for j in range(grid_n, 0, -1):
        frac = j / grid_n
        z = z_min_out + frac * h_outer
        outer_verts.append(bm_back.verts.new((x_min_out, y_back, z)))
        
    for k in range(num_p):
        k_next = (k + 1) % num_p
        p1 = perimeter[k]
        p2 = perimeter[k_next]
        bm_back.faces.new([
            bevel_ring[p1[0]][p1[1]],
            bevel_ring[p2[0]][p2[1]],
            outer_verts[k_next],
            outer_verts[k]
        ])
        
    for f in bm_back.faces:
        f.smooth = True

    back_mesh = bpy.data.meshes.new("BackHousing_Mesh")
    bm_back.to_mesh(back_mesh)
    bm_back.free()
    
    obj_back = bpy.data.objects.new("Monitor_BackHousing", back_mesh)
    bpy.context.collection.objects.link(obj_back)
    obj_back.data.materials.append(mat_dark)
    obj_back.parent = obj_bezel

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_housing_max, head_center.z))
    vesa_plate = bpy.context.active_object
    vesa_plate.name = "VESA_Plate"
    vesa_plate.scale = (0.115, 0.004, 0.115)
    vesa_plate.data.materials.append(mat_dark)
    vesa_plate.parent = obj_back

    vesa_offsets = [(-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05)]
    for i, (vx, vz) in enumerate(vesa_offsets):
        bolt = create_quad_cylinder_obj(
            f"VESA_Bolt_{i+1}", radius=0.004, depth=0.005, grid_n=2,
            location=(vx, y_housing_max + 0.002, head_center.z + vz),
            rotation=(math.radians(90), 0, 0), mat=mat_silver
        )
        bolt.parent = vesa_plate

    vent_y = y_housing_max - 0.004
    vent_z_start = head_center.z + 0.08
    for i in range(12):
        vz = vent_z_start + i * 0.0045
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, vent_y, vz))
        slat = bpy.context.active_object
        slat.name = f"Cooling_Vent_{i+1}"
        slat.scale = (0.18, 0.002, 0.0015)
        slat.rotation_euler = (math.radians(-15), 0, 0)
        slat.data.materials.append(mat_dark)
        slat.parent = obj_back

    port_bay_y = y_housing_max - 0.010
    port_bay_z = head_center.z - 0.098
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, port_bay_y, port_bay_z))
    port_bay = bpy.context.active_object
    port_bay.name = "IO_Port_Bay"
    port_bay.scale = (0.14, 0.015, 0.018)
    port_bay.data.materials.append(mat_dark)
    port_bay.parent = obj_back

    ports = [
        ("Port_HDMI_1", -0.045, (0.007, 0.003, 0.004), mat_silver),
        ("Port_HDMI_2", -0.025, (0.007, 0.003, 0.004), mat_silver),
        ("Port_DisplayPort", -0.005, (0.008, 0.003, 0.004), mat_silver),
        ("Port_USB_Hub", 0.020, (0.009, 0.004, 0.005), mat_silver),
        ("Port_AC_Power", 0.045, (0.012, 0.005, 0.008), mat_dark),
    ]
    for p_name, px, p_scale, p_mat in ports:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, port_bay_y + 0.005, port_bay_z))
        port_obj = bpy.context.active_object
        port_obj.name = p_name
        port_obj.scale = p_scale
        port_obj.data.materials.append(p_mat)
        port_obj.parent = port_bay

    joystick = create_quad_cylinder_obj(
        "OSD_Joystick", radius=0.006, depth=0.008, grid_n=2,
        location=(0.18, y_housing_max - 0.004, head_center.z - 0.088),
        rotation=(math.radians(90), 0, 0), mat=mat_dark
    )
    joystick.parent = obj_back

    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, y_front - 0.0005, z_min_out + chin_h/2)
    )
    logo_badge = bpy.context.active_object
    logo_badge.name = "Brand_Logo_Badge"
    logo_badge.scale = (0.022, 0.001, 0.004)
    logo_badge.data.materials.append(mat_silver)
    logo_badge.parent = obj_bezel

    led_dot = create_quad_cylinder_obj(
        "Status_LED", radius=0.0015, depth=0.002, grid_n=2,
        location=(x_max_out - 0.025, y_front - 0.0005, z_min_out + chin_h/2),
        rotation=(math.radians(90), 0, 0), mat=mat_led
    )
    led_dot.parent = obj_bezel

    return obj_bezel

def generate_flat_panel_monitor():
    """Build complete procedural 3D model of the computer monitor with clean quad topology."""
    clear_scene()
    
    mat_screen = create_screen_material()
    mat_bezel = create_bezel_material()
    mat_dark = create_dark_material()
    mat_silver = create_silver_material()
    mat_led = create_led_material()
    
    base_obj = build_base_stand(mat_dark, mat_silver)
    arm_obj = build_pedestal_arm(mat_silver, mat_dark)
    head_obj = build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led)
    
    root_obj = bpy.data.objects.new("Computer_Monitor", None)
    bpy.context.collection.objects.link(root_obj)
    
    base_obj.parent = root_obj
    arm_obj.parent = root_obj
    head_obj.parent = root_obj
    
    root_obj.rotation_euler = (math.radians(2), math.radians(0), math.radians(-25))

generate_flat_panel_monitor()