import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def get_frame(dir_norm):
    z_axis = dir_norm.normalized()
    ref = Vector((0, 0, 1)) if abs(z_axis.z) < 0.88 else Vector((1, 0, 0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    return x_axis, y_axis, z_axis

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
    
    # Surface normal via finite differences
    eps = 0.002
    cos_p_e = math.cos(phi)
    rad_e_u = r_base * (1.0 + 0.045 * math.cos(5 * (theta + eps)) + 0.015 * math.cos(10 * (theta + eps))) * cos_p_e
    p_u = Vector((rad_e_u * math.cos(theta + eps), rad_e_u * math.sin(theta + eps), z))
    
    sin_p_e = math.sin(phi + eps)
    cos_p_ev = math.cos(phi + eps)
    rad_e_v = r_base * r_mod * cos_p_ev
    p_v = Vector((rad_e_v * math.cos(theta), rad_e_v * math.sin(theta), r_base * z_scale * sin_p_e))
    
    dt = p_u - pos
    dp = p_v - pos
    normal = dt.cross(dp).normalized()
    if normal.dot(pos) < 0:
        normal = -normal
        
    return pos, normal

def build_shell_bmesh(r_base=1.0, z_scale=0.62, seg_u=64, seg_v=32):
    bm = bmesh.new()
    grid_verts = []
    
    for iv in range(seg_v + 1):
        v_frac = iv / seg_v
        phi = -math.pi / 2.1 + (math.pi / 1.05) * v_frac
        
        row = []
        for iu in range(seg_u):
            u_frac = iu / seg_u
            theta = 2 * math.pi * u_frac
            
            pos, _ = get_shell_point(theta, phi, r_base, z_scale)
            bump = 0.012 * (math.sin(18 * phi) * math.cos(10 * theta)) ** 2
            pos += pos.normalized() * bump
            
            v = bm.verts.new(pos)
            row.append(v)
        grid_verts.append(row)
        
    for iv in range(seg_v):
        for iu in range(seg_u):
            iu_next = (iu + 1) % seg_u
            v1 = grid_verts[iv][iu]
            v2 = grid_verts[iv][iu_next]
            v3 = grid_verts[iv + 1][iu_next]
            v4 = grid_verts[iv + 1][iu]
            
            if iv == 0:
                face = bm.faces.new((v1, v2, v3))
            elif iv == seg_v - 1:
                face = bm.faces.new((v1, v2, v4))
            else:
                face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 0
            face.smooth = True
            
    return bm

def add_tubercle(bm, pos, normal, radius=0.065, height=0.026):
    x_axis, y_axis, z_axis = get_frame(normal)
    rings, seg = 3, 8
    grid = []
    for r in range(rings):
        t = r / (rings - 1)
        rad = radius * math.cos(t * math.pi * 0.4)
        z = height * math.cos(t * math.pi * 0.5)
        
        ring = []
        for i in range(seg):
            angle = 2 * math.pi * i / seg
            lx = rad * math.cos(angle)
            ly = rad * math.sin(angle)
            lz = z
            p_world = pos + lx * x_axis + ly * y_axis + lz * z_axis
            v = bm.verts.new(p_world)
            ring.append(v)
        grid.append(ring)
        
    for r in range(rings - 1):
        for i in range(seg):
            i_next = (i + 1) % seg
            f = bm.faces.new((grid[r][i], grid[r][i_next], grid[r+1][i_next], grid[r+1][i]))
            f.material_index = 0
            f.smooth = True

def add_spine(bm, base_pos, direction, length, base_rad, tip_rad=0.0025, ribs=8, is_secondary=False):
    x_axis, y_axis, z_axis = get_frame(direction)
    
    curve_x = random.uniform(-0.015, 0.015) * length if not is_secondary else 0.0
    curve_y = random.uniform(-0.015, 0.015) * length if not is_secondary else 0.0
    
    num_rings = 9 if not is_secondary else 5
    rings_verts = []
    
    for r in range(num_rings):
        t = r / (num_rings - 1)
        
        if t < 0.08:
            r_factor = 1.0 + 0.38 * math.sin((t / 0.08) * math.pi)
        else:
            t_shaft = (t - 0.08) / 0.92
            r_factor = (1.0 - (t_shaft ** 0.85)) * (1.0 - tip_rad / base_rad) + (tip_rad / base_rad)
            
        cur_rad = base_rad * r_factor
        cx = curve_x * (t ** 1.5)
        cy = curve_y * (t ** 1.5)
        cz = t * length
        
        ring = []
        for i in range(ribs):
            angle = 2 * math.pi * i / ribs
            rib_mod = 1.0 + (0.05 * math.cos(ribs * angle) if not is_secondary else 0.0)
            
            lx = cx + cur_rad * rib_mod * math.cos(angle)
            ly = cy + cur_rad * rib_mod * math.sin(angle)
            lz = cz
            
            p_world = base_pos + lx * x_axis + ly * y_axis + lz * z_axis
            v = bm.verts.new(p_world)
            ring.append(v)
        rings_verts.append(ring)
        
    for r in range(num_rings - 1):
        for i in range(ribs):
            i_next = (i + 1) % ribs
            f = bm.faces.new((rings_verts[r][i], rings_verts[r][i_next], rings_verts[r+1][i_next], rings_verts[r+1][i]))
            f.material_index = 1
            f.smooth = True
            
    # Sharp tip vertex
    tip_world = base_pos + (curve_x * x_axis + curve_y * y_axis + length * z_axis)
    tip_vert = bm.verts.new(tip_world)
    last_ring = rings_verts[-1]
    for i in range(ribs):
        i_next = (i + 1) % ribs
        f = bm.faces.new((last_ring[i], last_ring[i_next], tip_vert))
        f.material_index = 1
        f.smooth = True

def add_aristotles_lantern(bm, center_z=-0.58, r_center=0.16):
    for i in range(5):
        angle = 2 * math.pi * i / 5
        angle_next = 2 * math.pi * (i + 0.35) / 5
        
        p1 = Vector((r_center * math.cos(angle), r_center * math.sin(angle), center_z))
        p2 = Vector((r_center * math.cos(angle_next), r_center * math.sin(angle_next), center_z))
        tip = Vector((0.03 * math.cos(angle + 0.17), 0.03 * math.sin(angle + 0.17), center_z - 0.09))
        top = Vector((0.5 * p1.x, 0.5 * p1.y, center_z + 0.06))
        
        v1, v2, vt, vtop = bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(tip), bm.verts.new(top)
        for tri in [(v1, v2, vt), (v1, vt, vtop), (v2, vtop, vt)]:
            f = bm.faces.new(tri)
            f.material_index = 0
            f.smooth = True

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
    
    bm = build_shell_bmesh(r_base=1.0, z_scale=0.62, seg_u=64, seg_v=32)
    
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0
    golden_angle = 2.0 * math.pi * (1.0 - 1.0 / golden_ratio)
    
    # 1. Primary long sharp spines fanning out radially in 3D space
    num_primary = 550
    for i in range(num_primary):
        frac = i / (num_primary - 1)
        y_val = 0.92 - frac * 1.64  # Range from top pole (+0.92) to lower body (-0.72)
        phi = math.asin(y_val)
        theta = i * golden_angle
        
        pos, norm = get_shell_point(theta, phi, r_base=1.0, z_scale=0.62)
        
        lat_factor = math.cos(phi * 0.7)
        length = random.uniform(2.8, 3.8) * lat_factor
        base_rad = random.uniform(0.045, 0.058)
        
        rad_dir = pos.normalized()
        base_dir = (0.65 * norm + 0.35 * rad_dir).normalized()
        
        x_ax, y_ax, z_ax = get_frame(base_dir)
        j_ang = math.radians(random.uniform(0, 5))
        j_rot = random.uniform(0, 2 * math.pi)
        dir_vec = (math.sin(j_ang)*math.cos(j_rot)*x_ax + math.sin(j_ang)*math.sin(j_rot)*y_ax + math.cos(j_ang)*z_ax).normalized()
        
        add_tubercle(bm, pos, norm, radius=base_rad * 1.25, height=0.026)
        add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.0025, ribs=8, is_secondary=False)

    # 2. Secondary shorter dense spines filling all remaining surface area
    num_secondary = 850
    for i in range(num_secondary):
        frac = i / (num_secondary - 1)
        y_val = 0.95 - frac * 1.70
        phi = math.asin(y_val)
        theta = (i + 0.5) * golden_angle + 1.234
        
        pos, norm = get_shell_point(theta, phi, r_base=1.0, z_scale=0.62)
        
        lat_factor = math.cos(phi * 0.7)
        length = random.uniform(0.6, 1.4) * lat_factor
        base_rad = random.uniform(0.022, 0.035)
        
        rad_dir = pos.normalized()
        base_dir = (0.65 * norm + 0.35 * rad_dir).normalized()
        
        x_ax, y_ax, z_ax = get_frame(base_dir)
        j_ang = math.radians(random.uniform(0, 8))
        j_rot = random.uniform(0, 2 * math.pi)
        dir_vec = (math.sin(j_ang)*math.cos(j_rot)*x_ax + math.sin(j_ang)*math.sin(j_rot)*y_ax + math.cos(j_ang)*z_ax).normalized()
        
        add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.002, ribs=6, is_secondary=True)

    # 3. Aristotle's Lantern detail on underside
    add_aristotles_lantern(bm)
    
    # Build Object from BMesh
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