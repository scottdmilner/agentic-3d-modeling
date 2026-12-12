import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def get_shell_point(theta, phi, r_base=1.0, z_scale=0.62):
    cos_p = math.cos(phi)
    sin_p = math.sin(phi)
    
    # 5-fold ambulacral lobe modulation + secondary ridges
    r_mod = 1.0 + 0.045 * math.cos(5 * theta) + 0.015 * math.cos(10 * theta)
    rad = r_base * r_mod * cos_p
    
    x = rad * math.cos(theta)
    y = rad * math.sin(theta)
    z = r_base * z_scale * sin_p
    pos = Vector((x, y, z))
    
    # Normal via finite differences
    eps = 0.002
    x1 = (r_base * (1.0 + 0.045 * math.cos(5 * (theta + eps))) * math.cos(phi)) * math.cos(theta + eps)
    y1 = (r_base * (1.0 + 0.045 * math.cos(5 * (theta + eps))) * math.cos(phi)) * math.sin(theta + eps)
    z1 = r_base * z_scale * math.sin(phi)
    
    x2 = (r_base * (1.0 + 0.045 * math.cos(5 * theta)) * math.cos(phi + eps)) * math.cos(theta)
    y2 = (r_base * (1.0 + 0.045 * math.cos(5 * theta)) * math.cos(phi + eps)) * math.sin(theta)
    z2 = r_base * z_scale * math.sin(phi + eps)
    
    dt = Vector((x1, y1, z1)) - pos
    dp = Vector((x2, y2, z2)) - pos
    normal = dt.cross(dp).normalized()
    if normal.dot(pos) < 0:
        normal = -normal
        
    return pos, normal

def build_shell_cube_sphere(r_base=1.0, z_scale=0.62, N=16):
    """Generates a 100% quad-topology shell based on a subdivided cube sphere."""
    bm = bmesh.new()
    vert_map = {}
    
    def get_vert(x, y, z):
        key = (round(x, 5), round(y, 5), round(z, 5))
        if key in vert_map:
            return vert_map[key]
        
        p_cube = Vector((x, y, z)).normalized()
        theta = math.atan2(p_cube.y, p_cube.x)
        phi = math.asin(max(-1.0, min(1.0, p_cube.z)))
        
        pos, _ = get_shell_point(theta, phi, r_base, z_scale)
        bump = 0.012 * (math.sin(18 * phi) * math.cos(10 * theta)) ** 2
        pos += pos.normalized() * bump
        
        v = bm.verts.new(pos)
        vert_map[key] = v
        return v

    faces_def = [
        (0,  1, 1, 2),  # +X: u=Y, v=Z
        (0, -1, 2, 1),  # -X: u=Z, v=Y
        (1,  1, 2, 0),  # +Y: u=Z, v=X
        (1, -1, 0, 2),  # -Y: u=X, v=Z
        (2,  1, 0, 1),  # +Z: u=X, v=Y
        (2, -1, 1, 0),  # -Z: u=Y, v=X
    ]
    
    for fixed_axis, sign, u_axis, v_axis in faces_def:
        for iu in range(N):
            u0 = -1.0 + 2.0 * iu / N
            u1 = -1.0 + 2.0 * (iu + 1) / N
            for iv in range(N):
                v0 = -1.0 + 2.0 * iv / N
                v1 = -1.0 + 2.0 * (iv + 1) / N
                
                def make_p(u, v):
                    p = [0.0, 0.0, 0.0]
                    p[fixed_axis] = float(sign)
                    p[u_axis] = u
                    p[v_axis] = v
                    return p[0], p[1], p[2]
                
                v_00 = get_vert(*make_p(u0, v0))
                v_10 = get_vert(*make_p(u1, v0))
                v_11 = get_vert(*make_p(u1, v1))
                v_01 = get_vert(*make_p(u0, v1))
                
                f = bm.faces.new((v_00, v_10, v_11, v_01))
                f.material_index = 0
                f.smooth = True
                
    return bm

def add_tubercle(bm, pos, normal, radius=0.065, height=0.028):
    """Adds a 100% quad tubercle (truncated cone with quad cap)."""
    up = Vector((0, 0, 1))
    rot_quat = up.rotation_difference(normal)
    
    ring_bot = []
    ring_top = []
    
    for i in range(4):
        angle = 2 * math.pi * i / 4 + (math.pi / 4)
        xb = radius * math.cos(angle)
        yb = radius * math.sin(angle)
        vb = bm.verts.new(pos + rot_quat @ Vector((xb, yb, 0.0)))
        ring_bot.append(vb)
        
        xt = radius * 0.65 * math.cos(angle)
        yt = radius * 0.65 * math.sin(angle)
        vt = bm.verts.new(pos + rot_quat @ Vector((xt, yt, height)))
        ring_top.append(vt)
        
    for i in range(4):
        i_next = (i + 1) % 4
        f = bm.faces.new((ring_bot[i], ring_bot[i_next], ring_top[i_next], ring_top[i]))
        f.material_index = 0
        f.smooth = True
        
    fb = bm.faces.new((ring_bot[3], ring_bot[2], ring_bot[1], ring_bot[0]))
    fb.material_index = 0
    fb.smooth = True
    
    ft = bm.faces.new((ring_top[0], ring_top[1], ring_top[2], ring_top[3]))
    ft.material_index = 0
    ft.smooth = True

def add_spine(bm, base_pos, direction, length, base_rad, tip_rad=0.002, ribs=4, is_secondary=False):
    """Adds a spine with strictly quad topology (4-sided cross section, capped with 1 quad)."""
    up = Vector((0, 0, 1))
    dir_norm = direction.normalized()
    rot_quat = up.rotation_difference(dir_norm)
    
    curve_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.2, 0.2))).normalized()
    curve_amount = (0.04 * length) if not is_secondary else 0.0
    
    num_rings = 7 if not is_secondary else 4
    rings_verts = []
    
    for r in range(num_rings):
        t = r / (num_rings - 1)
        
        if t < 0.08:
            r_factor = 1.0 + 0.35 * math.sin(t / 0.08 * math.pi)
        else:
            t_shaft = (t - 0.08) / 0.92
            r_factor = (1.0 - t_shaft ** 0.8) * (1.0 - tip_rad / base_rad) + (tip_rad / base_rad)
            
        cur_rad = base_rad * r_factor
        offset = curve_dir * (curve_amount * (t ** 1.6))
        local_z = t * length
        
        ring = []
        for i in range(ribs):
            angle = 2 * math.pi * i / ribs + (math.pi / 4)
            x = offset.x + cur_rad * math.cos(angle)
            y = offset.y + cur_rad * math.sin(angle)
            z = local_z
            
            p_world = base_pos + rot_quat @ Vector((x, y, z))
            v = bm.verts.new(p_world)
            ring.append(v)
        rings_verts.append(ring)
        
    for r in range(num_rings - 1):
        for i in range(ribs):
            i_next = (i + 1) % ribs
            f = bm.faces.new((rings_verts[r][i], rings_verts[r][i_next], rings_verts[r+1][i_next], rings_verts[r+1][i]))
            f.material_index = 1
            f.smooth = True
            
    # Bottom cap quad
    f_bot = bm.faces.new((rings_verts[0][3], rings_verts[0][2], rings_verts[0][1], rings_verts[0][0]))
    f_bot.material_index = 1
    f_bot.smooth = True
    
    # Quad cap at tip (replaces triangle fan pole)
    f_top = bm.faces.new((rings_verts[-1][0], rings_verts[-1][1], rings_verts[-1][2], rings_verts[-1][3]))
    f_top.material_index = 1
    f_top.smooth = True

def add_aristotles_lantern(bm, center_z=-0.58, r_center=0.16):
    """Adds 5 teeth with 100% quad box topology."""
    for i in range(5):
        angle = 2 * math.pi * i / 5
        dir_v = Vector((math.cos(angle), math.sin(angle), 0))
        perp_v = Vector((-math.sin(angle), math.cos(angle), 0))
        
        base_pos = Vector((r_center * math.cos(angle), r_center * math.sin(angle), center_z))
        tip_pos = Vector((0.04 * math.cos(angle), 0.04 * math.sin(angle), center_z - 0.10))
        
        w, t = 0.025, 0.015
        
        b0 = bm.verts.new(base_pos - perp_v * w + dir_v * t)
        b1 = bm.verts.new(base_pos + perp_v * w + dir_v * t)
        b2 = bm.verts.new(base_pos + perp_v * w - dir_v * t)
        b3 = bm.verts.new(base_pos - perp_v * w - dir_v * t)
        
        t0 = bm.verts.new(tip_pos - perp_v * (w * 0.2) + dir_v * (t * 0.2))
        t1 = bm.verts.new(tip_pos + perp_v * (w * 0.2) + dir_v * (t * 0.2))
        t2 = bm.verts.new(tip_pos + perp_v * (w * 0.2) - dir_v * (t * 0.2))
        t3 = bm.verts.new(tip_pos - perp_v * (w * 0.2) - dir_v * (t * 0.2))
        
        quads = [
            (b0, b1, t1, t0),
            (b1, b2, t2, t1),
            (b2, b3, t3, t2),
            (b3, b0, t0, t3)
        ]
        for q in quads:
            f = bm.faces.new(q)
            f.material_index = 0
            f.smooth = True
            
        ftop = bm.faces.new((b0, b3, b2, b1))
        ftop.material_index = 0
        ftop.smooth = True
        
        fbot = bm.faces.new((t0, t1, t2, t3))
        fbot.material_index = 0
        fbot.smooth = True

def create_spine_material():
    mat = bpy.data.materials.new(name="UrchinSpineMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (150, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.32
    
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-150, 0)
    ramp = node_ramp.color_ramp
    ramp.interpolation = 'LINEAR'
    
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.03, 0.005, 0.04, 1.0)
    
    e1 = ramp.elements.new(0.38)
    e1.color = (0.12, 0.015, 0.10, 1.0)
    
    e2 = ramp.elements.new(0.72)
    e2.color = (0.38, 0.035, 0.18, 1.0)
    
    ramp.elements[1].position = 1.0
    ramp.elements[1].color = (0.62, 0.06, 0.26, 1.0)
    
    node_map = nodes.new(type='ShaderNodeMapRange')
    node_map.location = (-350, 0)
    node_map.inputs['From Min'].default_value = 0.95
    node_map.inputs['From Max'].default_value = 3.60
    node_map.inputs['To Min'].default_value = 0.0
    node_map.inputs['To Max'].default_value = 1.0
    node_map.clamp = True
    
    node_vec = nodes.new(type='ShaderNodeVectorMath')
    node_vec.operation = 'LENGTH'
    node_vec.location = (-550, 0)
    
    node_tex = nodes.new(type='ShaderNodeTexCoord')
    node_tex.location = (-750, 0)
    
    links.new(node_tex.outputs['Object'], node_vec.inputs[0])
    links.new(node_vec.outputs['Value'], node_map.inputs['Value'])
    links.new(node_map.outputs['Result'], node_ramp.inputs[0])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    
    return mat

def create_shell_material():
    mat = bpy.data.materials.new(name="UrchinShellMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (300, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)
    node_bsdf.inputs['Base Color'].default_value = (0.04, 0.01, 0.04, 1.0)
    node_bsdf.inputs['Roughness'].default_value = 0.65
    
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def generate_sea_urchin():
    clear_scene()
    random.seed(42)
    
    # 1. Base shell using 100% quad cube-sphere topology
    bm = build_shell_cube_sphere(r_base=1.0, z_scale=0.62, N=16)
    
    # 2. Primary long sharp spines + tubercles
    num_columns = 10
    for col in range(num_columns):
        base_theta = (col / num_columns) * 2 * math.pi
        for offset in [-0.07, 0.07]:
            theta_col = base_theta + offset
            num_lat = 19
            for i_lat in range(num_lat):
                t_lat = i_lat / (num_lat - 1)
                phi = -1.0 + t_lat * 2.22
                
                th = theta_col + random.uniform(-0.035, 0.035)
                ph = phi + random.uniform(-0.025, 0.025)
                
                pos, norm = get_shell_point(th, ph)
                
                lat_factor = math.cos(ph * 0.68)
                length = random.uniform(2.5, 3.5) * lat_factor
                base_rad = random.uniform(0.048, 0.062)
                
                jitter_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
                tilt_angle = math.radians(random.uniform(2, 9))
                rot_tilt = Quaternion(jitter_axis, tilt_angle)
                dir_vec = rot_tilt @ norm
                
                add_tubercle(bm, pos, norm, radius=base_rad * 1.2, height=0.028)
                add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.002, ribs=4, is_secondary=False)

    # 3. Secondary shorter dense spines
    num_secondary = 420
    for _ in range(num_secondary):
        th = random.uniform(0, 2 * math.pi)
        ph = random.uniform(-1.05, 1.25)
        
        pos, norm = get_shell_point(th, ph)
        lat_factor = math.cos(ph * 0.68)
        length = random.uniform(0.5, 1.35) * lat_factor
        base_rad = random.uniform(0.025, 0.038)
        
        jitter_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        tilt_angle = math.radians(random.uniform(4, 16))
        rot_tilt = Quaternion(jitter_axis, tilt_angle)
        dir_vec = rot_tilt @ norm
        
        add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.002, ribs=4, is_secondary=True)

    # 4. Aristotle's Lantern detail at the underside
    add_aristotles_lantern(bm)
    
    # Build Mesh Object
    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    urchin_obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.collection.objects.link(urchin_obj)
    
    # Assign Materials
    shell_mat = create_shell_material()
    spine_mat = create_spine_material()
    
    urchin_obj.data.materials.append(shell_mat)  # Slot 0: Shell / Tubercles
    urchin_obj.data.materials.append(spine_mat)  # Slot 1: Spines
    
    urchin_obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = urchin_obj
    urchin_obj.select_set(True)

generate_sea_urchin()