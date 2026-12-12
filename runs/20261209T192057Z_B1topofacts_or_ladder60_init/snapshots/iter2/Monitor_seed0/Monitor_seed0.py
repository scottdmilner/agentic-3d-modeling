import math
import bmesh
import bpy
from mathutils import Vector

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

def create_quad_cylinder(name, radius, height, grid_divs=4, location=(0,0,0), rotation=(0,0,0), scale=(1,1,1), parent=None, mat=None):
    """Helper to build a 100% pure quad-topology capped cylinder via squircle mapping."""
    bm = bmesh.new()
    n = grid_divs
    hz = height / 2.0
    
    layers = []
    for z in [-hz, hz]:
        layer = []
        for i in range(n + 1):
            u = -1.0 + 2.0 * i / n
            row = []
            for j in range(n + 1):
                v = -1.0 + 2.0 * j / n
                x = radius * u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
                y = radius * v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
                vert = bm.verts.new((x, y, z))
                row.append(vert)
            layer.append(row)
        layers.append(layer)
        
    for i in range(n):
        for j in range(n):
            bm.faces.new([layers[0][i][j+1], layers[0][i+1][j+1], layers[0][i+1][j], layers[0][i][j]])
            
    for i in range(n):
        for j in range(n):
            bm.faces.new([layers[1][i][j], layers[1][i+1][j], layers[1][i+1][j+1], layers[1][i][j+1]])

    perim = []
    for i in range(n): perim.append((i, 0))
    for j in range(n): perim.append((n, j))
    for i in range(n, 0, -1): perim.append((i, n))
    for j in range(n, 0, -1): perim.append((0, j))
    
    for p in range(len(perim)):
        p_next = (p + 1) % len(perim)
        i1, j1 = perim[p]
        i2, j2 = perim[p_next]
        bm.faces.new([layers[0][i1][j1], layers[0][i2][j2], layers[1][i2][j2], layers[1][i1][j1]])
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

def build_base_stand(mat_dark, mat_silver):
    """Construct wide rectangular dark base stand with pure quad topology and soft corners."""
    bm = bmesh.new()
    
    nx, ny = 10, 8
    w_bot, d_bot = 0.26, 0.18
    w_top, d_top = 0.24, 0.16
    r_corner = 0.025
    
    def get_pos(u, v, scale_w, scale_d, z):
        x = (u * scale_w / 2.0)
        y = (v * scale_d / 2.0)
        cx = scale_w / 2.0 - r_corner
        cy = scale_d / 2.0 - r_corner
        ax, ay = abs(x), abs(y)
        if ax > cx and ay > cy:
            dx, dy = ax - cx, ay - cy
            dist = math.sqrt(dx*dx + dy*dy)
            if dist > 0:
                factor = r_corner / dist
                nx_c = cx + dx * min(1.0, factor)
                ny_c = cy + dy * min(1.0, factor)
                x = math.copysign(nx_c, x)
                y = math.copysign(ny_c, y)
        return Vector((x, y, z))

    z_levels = [0.0, 0.003, 0.013, 0.015]
    scales = [(w_bot, d_bot), (w_bot, d_bot), (w_top, d_top), (w_top - 0.006, d_top - 0.006)]
    
    grid_layers = []
    for z, (sw, sd) in zip(z_levels, scales):
        layer = []
        for i in range(nx + 1):
            u = -1.0 + 2.0 * i / nx
            row = []
            for j in range(ny + 1):
                v = -1.0 + 2.0 * j / ny
                pos = get_pos(u, v, sw, sd, z)
                row.append(bm.verts.new(pos))
            layer.append(row)
        grid_layers.append(layer)
        
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([
                grid_layers[0][i][j+1],
                grid_layers[0][i+1][j+1],
                grid_layers[0][i+1][j],
                grid_layers[0][i][j]
            ])
            
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([
                grid_layers[-1][i][j],
                grid_layers[-1][i+1][j],
                grid_layers[-1][i+1][j+1],
                grid_layers[-1][i][j+1]
            ])
            
    perim = []
    for i in range(nx): perim.append((i, 0))
    for j in range(ny): perim.append((nx, j))
    for i in range(nx, 0, -1): perim.append((i, ny))
    for j in range(ny, 0, -1): perim.append((0, j))
    
    for l_idx in range(len(z_levels) - 1):
        l1 = grid_layers[l_idx]
        l2 = grid_layers[l_idx + 1]
        for p in range(len(perim)):
            p_next = (p + 1) % len(perim)
            i1, j1 = perim[p]
            i2, j2 = perim[p_next]
            bm.faces.new([l1[i1][j1], l1[i2][j2], l2[i2][j2], l2[i1][j1]])

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Base_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj_base = bpy.data.objects.new("Monitor_Base", mesh)
    bpy.context.collection.objects.link(obj_base)
    if mat_dark:
        obj_base.data.materials.append(mat_dark)
        
    feet_pos = [
        (-w_bot*0.42, -d_bot*0.38, -0.0015),
        ( w_bot*0.42, -d_bot*0.38, -0.0015),
        (-w_bot*0.42,  d_bot*0.38, -0.0015),
        ( w_bot*0.42,  d_bot*0.38, -0.0015),
    ]
    for i, pos in enumerate(feet_pos):
        create_quad_cylinder(
            name=f"Rubber_Foot_{i+1}", radius=0.009, height=0.003, grid_divs=4,
            location=pos, parent=obj_base, mat=mat_dark
        )

    create_quad_cylinder(
        name="Arm_Attachment_Collar", radius=0.024, height=0.004, grid_divs=4,
        location=(0, 0.04, 0.017), parent=obj_base, mat=mat_silver
    )

    return obj_base

def build_pedestal_arm(mat_silver, mat_dark):
    """Construct slim central pedestal arm with pure quad topology."""
    bm = bmesh.new()
    
    p1 = Vector((0, 0.050, 0.018))
    p2 = Vector((0, 0.068, 0.330))
    steps = 16
    w_bottom, d_bottom = 0.038, 0.028
    w_top, d_top = 0.032, 0.022
    
    n = 4
    layers = []
    for i in range(steps + 1):
        t = i / steps
        pos = p1.lerp(p2, t)
        w = w_bottom + (w_top - w_bottom) * t
        d = d_bottom + (d_top - d_bottom) * t
        
        layer_verts = []
        for gx in range(n + 1):
            u = -1.0 + 2.0 * gx / n
            row = []
            for gy in range(n + 1):
                v = -1.0 + 2.0 * gy / n
                x = (w / 2.0) * u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
                y = (d / 2.0) * v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
                vert = bm.verts.new((pos.x + x, pos.y + y, pos.z))
                row.append(vert)
            layer_verts.append(row)
        layers.append(layer_verts)
        
    for i in range(n):
        for j in range(n):
            bm.faces.new([layers[0][i][j+1], layers[0][i+1][j+1], layers[0][i+1][j], layers[0][i][j]])
            
    for i in range(n):
        for j in range(n):
            bm.faces.new([layers[-1][i][j], layers[-1][i+1][j], layers[-1][i+1][j+1], layers[-1][i][j+1]])

    perim = []
    for i in range(n): perim.append((i, 0))
    for j in range(n): perim.append((n, j))
    for i in range(n, 0, -1): perim.append((i, n))
    for j in range(n, 0, -1): perim.append((0, j))
    
    num_p = len(perim)
    for s in range(steps):
        l1 = layers[s]
        l2 = layers[s + 1]
        for p in range(num_p):
            p_next = (p + 1) % num_p
            i1, j1 = perim[p]
            i2, j2 = perim[p_next]
            bm.faces.new([l1[i1][j1], l1[i2][j2], l2[i2][j2], l2[i1][j1]])
            
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Arm_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_arm = bpy.data.objects.new("Monitor_Arm", mesh)
    bpy.context.collection.objects.link(obj_arm)
    if mat_silver:
        obj_arm.data.materials.append(mat_silver)

    create_quad_cylinder(
        name="Cable_Grommet", radius=0.012, height=0.032, grid_divs=4,
        location=(0, 0.056, 0.115), rotation=(math.radians(90), 0, 0),
        parent=obj_arm, mat=mat_dark
    )
    
    create_quad_cylinder(
        name="Tilt_Hinge_Joint", radius=0.016, height=0.048, grid_divs=4,
        location=(0, 0.068, 0.33), rotation=(0, math.radians(90), 0),
        parent=obj_arm, mat=mat_silver
    )
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.050, 0.33))
    bracket = bpy.context.active_object
    bracket.name = "VESA_Mount_Neck"
    bracket.scale = (0.042, 0.024, 0.042)
    if mat_dark:
        bracket.data.materials.append(mat_dark)
    bracket.parent = obj_arm

    return obj_arm

def build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led):
    """Construct monitor head assembly: screen, tan/silver bezel, rear cover with 100% quads."""
    head_center = Vector((0, 0.020, 0.350))
    
    w_outer, h_outer = 0.540, 0.318
    w_inner, h_inner = 0.528, 0.296
    d_bezel = 0.016
    
    y_front = head_center.y - d_bezel / 2.0
    y_back = head_center.y + d_bezel / 2.0
    
    # 1. Bezel (100% Quads frame)
    bm_bezel = bmesh.new()
    
    xo, xi = w_outer / 2.0, w_inner / 2.0
    zo, zi = h_outer / 2.0, h_inner / 2.0
    cy = head_center.z
    
    xs = [-xo, -xi, xi, xo]
    zs = [cy - zo, cy - zi, cy + zi, cy + zo]
    
    verts_f = {}
    verts_b = {}
    for ix in range(4):
        for iz in range(4):
            verts_f[(ix, iz)] = bm_bezel.verts.new((xs[ix], y_front, zs[iz]))
            verts_b[(ix, iz)] = bm_bezel.verts.new((xs[ix], y_back, zs[iz]))
            
    for ix in range(3):
        for iz in range(3):
            if ix == 1 and iz == 1:
                continue
            v0 = verts_f[(ix, iz)]
            v1 = verts_f[(ix+1, iz)]
            v2 = verts_f[(ix+1, iz+1)]
            v3 = verts_f[(ix, iz+1)]
            bm_bezel.faces.new([v0, v1, v2, v3])
            
    for ix in range(3):
        for iz in range(3):
            if ix == 1 and iz == 1:
                continue
            v0 = verts_b[(ix, iz)]
            v1 = verts_b[(ix+1, iz)]
            v2 = verts_b[(ix+1, iz+1)]
            v3 = verts_b[(ix, iz+1)]
            bm_bezel.faces.new([v3, v2, v1, v0])

    perim_outer = []
    for ix in range(3): perim_outer.append((ix, 0))
    for iz in range(3): perim_outer.append((3, iz))
    for ix in range(3, 0, -1): perim_outer.append((ix, 3))
    for iz in range(3, 0, -1): perim_outer.append((0, iz))
    
    for p in range(len(perim_outer)):
        p_next = (p + 1) % len(perim_outer)
        k1 = perim_outer[p]
        k2 = perim_outer[p_next]
        bm_bezel.faces.new([verts_f[k1], verts_f[k2], verts_b[k2], verts_b[k1]])
        
    inner_perimeter = [(1,1), (2,1), (2,2), (1,2)]
    for p in range(4):
        p_next = (p + 1) % 4
        k1 = inner_perimeter[p]
        k2 = inner_perimeter[p_next]
        bm_bezel.faces.new([verts_b[k1], verts_b[k2], verts_f[k2], verts_f[k1]])
        
    for f in bm_bezel.faces:
        f.smooth = True
        
    bezel_mesh = bpy.data.meshes.new("Bezel_Mesh")
    bm_bezel.to_mesh(bezel_mesh)
    bm_bezel.free()
    
    obj_bezel = bpy.data.objects.new("Monitor_Bezel", bezel_mesh)
    bpy.context.collection.objects.link(obj_bezel)
    if mat_bezel:
        obj_bezel.data.materials.append(mat_bezel)
        
    # 2. Display Screen (Quad Grid Box)
    bm_screen = bmesh.new()
    nx_s, nz_s = 8, 5
    y_screen = y_front + 0.001
    
    v_grid_f = []
    v_grid_b = []
    for i in range(nx_s + 1):
        x = -xi + (2.0 * xi * i / nx_s)
        row_f, row_b = [], []
        for j in range(nz_s + 1):
            z = (cy - zi) + (2.0 * zi * j / nz_s)
            row_f.append(bm_screen.verts.new((x, y_screen - 0.002, z)))
            row_b.append(bm_screen.verts.new((x, y_screen + 0.004, z)))
        v_grid_f.append(row_f)
        v_grid_b.append(row_b)
        
    for i in range(nx_s):
        for j in range(nz_s):
            bm_screen.faces.new([
                v_grid_f[i][j+1], v_grid_f[i+1][j+1], v_grid_f[i+1][j], v_grid_f[i][j]
            ])
            bm_screen.faces.new([
                v_grid_b[i][j], v_grid_b[i+1][j], v_grid_b[i+1][j+1], v_grid_b[i][j+1]
            ])
            
    perim_s = []
    for i in range(nx_s): perim_s.append((i, 0))
    for j in range(nz_s): perim_s.append((nx_s, j))
    for i in range(nx_s, 0, -1): perim_s.append((i, nz_s))
    for j in range(nz_s, 0, -1): perim_s.append((0, j))
    
    for p in range(len(perim_s)):
        p_next = (p + 1) % len(perim_s)
        i1, j1 = perim_s[p]
        i2, j2 = perim_s[p_next]
        bm_screen.faces.new([
            v_grid_f[i1][j1], v_grid_f[i2][j2], v_grid_b[i2][j2], v_grid_b[i1][j1]
        ])

    for f in bm_screen.faces:
        f.smooth = True

    screen_mesh = bpy.data.meshes.new("Screen_Mesh")
    bm_screen.to_mesh(screen_mesh)
    bm_screen.free()
    
    obj_screen = bpy.data.objects.new("Monitor_Screen", screen_mesh)
    bpy.context.collection.objects.link(obj_screen)
    if mat_screen:
        obj_screen.data.materials.append(mat_screen)
    obj_screen.parent = obj_bezel

    # 3. Rear Housing (Closed Quad Shell with curvature)
    bm_back = bmesh.new()
    w_h, h_h = 0.44, 0.26
    y_h_max = y_back + 0.028
    
    xs_b = [-xo, -w_h/2.0, w_h/2.0, xo]
    zs_b = [cy - zo, cy - h_h/2.0, cy + h_h/2.0, cy + zo]
    
    v_f_back = []
    v_b_back = []
    for ix in range(4):
        rf, rb = [], []
        for iz in range(4):
            dx = abs(xs_b[ix]) / xo
            dz = abs(zs_b[iz] - cy) / zo
            edge_factor = max(dx, dz)
            y_val = y_h_max - (y_h_max - y_back) * (edge_factor**1.5)
            rf.append(bm_back.verts.new((xs_b[ix], y_back, zs_b[iz])))
            rb.append(bm_back.verts.new((xs_b[ix], y_val, zs_b[iz])))
        v_f_back.append(rf)
        v_b_back.append(rb)
        
    for ix in range(3):
        for iz in range(3):
            bm_back.faces.new([
                v_f_back[ix][iz+1], v_f_back[ix+1][iz+1], v_f_back[ix+1][iz], v_f_back[ix][iz]
            ])
            bm_back.faces.new([
                v_b_back[ix][iz], v_b_back[ix+1][iz], v_b_back[ix+1][iz+1], v_b_back[ix][iz+1]
            ])

    perim_b = []
    for ix in range(3): perim_b.append((ix, 0))
    for iz in range(3): perim_b.append((3, iz))
    for ix in range(3, 0, -1): perim_b.append((ix, 3))
    for iz in range(3, 0, -1): perim_b.append((0, iz))
    
    for p in range(len(perim_b)):
        p_next = (p + 1) % len(perim_b)
        i1, j1 = perim_b[p]
        i2, j2 = perim_b[p_next]
        bm_back.faces.new([
            v_f_back[i1][j1], v_f_back[i2][j2], v_b_back[i2][j2], v_b_back[i1][j1]
        ])

    for f in bm_back.faces:
        f.smooth = True
        
    back_mesh = bpy.data.meshes.new("BackHousing_Mesh")
    bm_back.to_mesh(back_mesh)
    bm_back.free()
    
    obj_back = bpy.data.objects.new("Monitor_BackHousing", back_mesh)
    bpy.context.collection.objects.link(obj_back)
    if mat_dark:
        obj_back.data.materials.append(mat_dark)
    obj_back.parent = obj_bezel

    # VESA Mount Plate
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_h_max + 0.003, cy))
    vesa_plate = bpy.context.active_object
    vesa_plate.name = "VESA_Plate"
    vesa_plate.scale = (0.115, 0.004, 0.115)
    if mat_dark:
        vesa_plate.data.materials.append(mat_dark)
    vesa_plate.parent = obj_back

    # VESA Bolts
    vesa_offsets = [(-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05)]
    for i, (vx, vz) in enumerate(vesa_offsets):
        create_quad_cylinder(
            name=f"VESA_Bolt_{i+1}", radius=0.004, height=0.005, grid_divs=2,
            location=(vx, y_h_max + 0.007, cy + vz), rotation=(math.radians(90), 0, 0),
            parent=vesa_plate, mat=mat_silver
        )

    # Cooling Vent Slats
    vent_y = y_h_max - 0.002
    vent_z_start = cy + 0.06
    for i in range(10):
        vz = vent_z_start + i * 0.005
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, vent_y, vz))
        slat = bpy.context.active_object
        slat.name = f"Cooling_Vent_{i+1}"
        slat.scale = (0.18, 0.002, 0.0015)
        slat.rotation_euler = (math.radians(-15), 0, 0)
        if mat_dark:
            slat.data.materials.append(mat_dark)
        slat.parent = obj_back

    # I/O Ports
    port_bay_y = y_h_max - 0.008
    port_bay_z = cy - 0.098
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, port_bay_y, port_bay_z))
    port_bay = bpy.context.active_object
    port_bay.name = "IO_Port_Bay"
    port_bay.scale = (0.14, 0.015, 0.018)
    if mat_dark:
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
        if p_mat:
            port_obj.data.materials.append(p_mat)
        port_obj.parent = port_bay

    # Controls & Accents
    create_quad_cylinder(
        name="OSD_Joystick", radius=0.006, height=0.008, grid_divs=2,
        location=(0.18, y_h_max - 0.002, cy - 0.088), rotation=(math.radians(90), 0, 0),
        parent=obj_back, mat=mat_dark
    )

    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, y_front - 0.0015, cy - zo + 0.008)
    )
    logo_badge = bpy.context.active_object
    logo_badge.name = "Brand_Logo_Badge"
    logo_badge.scale = (0.022, 0.001, 0.004)
    if mat_silver:
        logo_badge.data.materials.append(mat_silver)
    logo_badge.parent = obj_bezel

    create_quad_cylinder(
        name="Status_LED", radius=0.0015, height=0.002, grid_divs=2,
        location=(xo - 0.025, y_front - 0.0015, cy - zo + 0.008), rotation=(math.radians(90), 0, 0),
        parent=obj_bezel, mat=mat_led
    )

    return obj_bezel

def generate_flat_panel_monitor():
    """Build complete procedural 3D model of the computer monitor."""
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
