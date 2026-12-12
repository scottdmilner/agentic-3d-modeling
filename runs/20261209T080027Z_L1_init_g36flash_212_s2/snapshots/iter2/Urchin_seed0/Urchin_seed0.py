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

def get_shell_point(theta, phi, r_base=1.0, z_scale=0.52):
    cos_p = math.cos(phi)
    sin_p = math.sin(phi)
    
    # 5-fold ambulacral lobe modulation + subtle secondary ridges
    r_mod = 1.0 + 0.04 * math.cos(5 * theta) + 0.012 * math.cos(10 * theta)
    rad = r_base * r_mod * cos_p
    
    x = rad * math.cos(theta)
    y = rad * math.sin(theta)
    
    # Slightly flatter underside (oral pole)
    z_fac = z_scale if sin_p >= 0 else z_scale * 0.6
    z = r_base * z_fac * sin_p
    pos = Vector((x, y, z))
    
    # Approximate geometric surface normal
    nx = cos_p * math.cos(theta)
    ny = cos_p * math.sin(theta)
    nz = sin_p / (z_scale ** 2)
    normal = Vector((nx, ny, nz)).normalized()
    
    return pos, normal

def build_shell_bmesh(r_base=1.0, z_scale=0.52, seg_u=64, seg_v=32):
    bm = bmesh.new()
    grid_verts = []
    
    for iv in range(seg_v + 1):
        v_frac = iv / seg_v
        phi = -math.pi / 2.05 + (math.pi / 1.025) * v_frac
        
        row = []
        for iu in range(seg_u):
            u_frac = iu / seg_u
            theta = 2 * math.pi * u_frac
            
            pos, _ = get_shell_point(theta, phi, r_base, z_scale)
            
            # Subtle tubercle surface bump detail
            bump = 0.01 * (math.sin(18 * phi) * math.cos(10 * theta)) ** 2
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

def add_tubercle(bm, pos, normal, radius=0.055, height=0.025):
    up = Vector((0, 0, 1))
    rot_quat = up.rotation_difference(normal)
    
    rings, seg = 3, 8
    grid = []
    for r in range(rings):
        t = r / (rings - 1)
        rad = radius * math.cos(t * math.pi * 0.4)
        z = height * math.cos(t * math.pi * 0.5)
        
        ring = []
        for i in range(seg):
            angle = 2 * math.pi * i / seg
            p_local = Vector((rad * math.cos(angle), rad * math.sin(angle), z))
            p_world = pos + rot_quat @ p_local
            v = bm.verts.new(p_world)
            ring.append(v)
        grid.append(ring)
        
    for r in range(rings - 1):
        for i in range(seg):
            i_next = (i + 1) % seg
            f = bm.faces.new((grid[r][i], grid[r][i_next], grid[r+1][i_next], grid[r+1][i]))
            f.material_index = 0
            f.smooth = True

def add_spine(bm, base_pos, direction, length, base_rad, tip_rad=0.003, ribs=8, is_secondary=False):
    up = Vector((0, 0, 1))
    dir_norm = direction.normalized()
    rot_quat = up.rotation_difference(dir_norm)
    
    # Slight organic curvature along long spines
    curve_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.2, 0.2))).normalized()
    curve_amount = (0.03 * length) if not is_secondary else 0.0
    
    num_rings = 8 if not is_secondary else 4
    rings_verts = []
    
    for r in range(num_rings):
        t = r / (num_rings - 1)
        
        if t < 0.08:
            # Swollen base collar (milled ring)
            r_factor = 1.0 + 0.35 * math.sin(t / 0.08 * math.pi)
        else:
            t_shaft = (t - 0.08) / 0.92
            r_factor = (1.0 - t_shaft ** 0.85) * (1.0 - tip_rad / base_rad) + (tip_rad / base_rad)
            
        cur_rad = base_rad * r_factor
        offset = curve_dir * (curve_amount * (t ** 1.5))
        local_z = t * length
        
        ring = []
        for i in range(ribs):
            angle = 2 * math.pi * i / ribs
            rib_mod = 1.0 + (0.04 * math.cos(ribs * angle) if not is_secondary else 0.0)
            
            x = offset.x + cur_rad * rib_mod * math.cos(angle)
            y = offset.y + cur_rad * rib_mod * math.sin(angle)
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
            
    # Sharp tip cap
    tip_world = base_pos + rot_quat @ Vector((offset.x, offset.y, length))
    tip_vert = bm.verts.new(tip_world)
    last_ring = rings_verts[-1]
    for i in range(ribs):
        i_next = (i + 1) % ribs
        f = bm.faces.new((last_ring[i], last_ring[i_next], tip_vert))
        f.material_index = 1
        f.smooth = True

def add_aristotles_lantern(bm, center_z=-0.30, r_center=0.16):
    for i in range(5):
        angle = 2 * math.pi * i / 5
        angle_next = 2 * math.pi * (i + 0.35) / 5
        
        p1 = Vector((r_center * math.cos(angle), r_center * math.sin(angle), center_z))
        p2 = Vector((r_center * math.cos(angle_next), r_center * math.sin(angle_next), center_z))
        tip = Vector((0.03 * math.cos(angle + 0.17), 0.03 * math.sin(angle + 0.17), center_z - 0.08))
        top = Vector((0.5 * p1.x, 0.5 * p1.y, center_z + 0.05))
        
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
    
    # Color gradient: Dark purple core -> Deep reddish-purple -> Bright reddish tips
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
    node_map.inputs['From Min'].default_value = 0.80
    node_map.inputs['From Max'].default_value = 2.80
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
    
    r_base = 1.0
    z_scale = 0.52
    
    bm = build_shell_bmesh(r_base=r_base, z_scale=z_scale, seg_u=64, seg_v=32)
    
    center_offset = Vector((0, 0, -0.05))
    
    # 1. Primary long sharp spines radiating outward radially
    num_columns = 10
    for col in range(num_columns):
        base_theta = (col / num_columns) * 2 * math.pi
        for offset in [-0.08, 0.08]:
            theta_col = base_theta + offset
            num_lat = 18
            for i_lat in range(num_lat):
                t_lat = i_lat / (num_lat - 1)
                phi = -1.1 + t_lat * 2.4
                
                th = theta_col + random.uniform(-0.03, 0.03)
                ph = phi + random.uniform(-0.02, 0.02)
                
                pos, norm = get_shell_point(th, ph, r_base=r_base, z_scale=z_scale)
                
                # Radial outward direction from urchin body center
                dir_radial = (pos - center_offset).normalized()
                
                # Blend radial vector with surface normal for true spherical radiation
                dir_vec = (0.72 * dir_radial + 0.28 * norm).normalized()
                
                # Subtle jitter for organic variance
                jitter_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
                rot_tilt = Quaternion(jitter_axis, math.radians(random.uniform(1, 6)))
                dir_vec = (rot_tilt @ dir_vec).normalized()
                
                # Length varies by latitude (longest near equator, shorter on bottom)
                lat_cos = math.cos(ph * 0.5)
                length = random.uniform(1.65, 2.15) * lat_cos
                if ph < -0.4:
                    length *= 0.65
                    
                base_rad = random.uniform(0.04, 0.052)
                
                add_tubercle(bm, pos, norm, radius=base_rad * 1.25, height=0.025)
                add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.003, ribs=8, is_secondary=False)

    # 2. Secondary shorter dense spines filling gaps
    num_secondary = 450
    for _ in range(num_secondary):
        th = random.uniform(0, 2 * math.pi)
        ph = random.uniform(-1.15, 1.3)
        
        pos, norm = get_shell_point(th, ph, r_base=r_base, z_scale=z_scale)
        
        dir_radial = (pos - center_offset).normalized()
        dir_vec = (0.72 * dir_radial + 0.28 * norm).normalized()
        
        jitter_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        rot_tilt = Quaternion(jitter_axis, math.radians(random.uniform(3, 12)))
        dir_vec = (rot_tilt @ dir_vec).normalized()
        
        lat_cos = math.cos(ph * 0.5)
        length = random.uniform(0.45, 0.95) * lat_cos
        if ph < -0.4:
            length *= 0.6
            
        base_rad = random.uniform(0.02, 0.032)
        
        add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.002, ribs=6, is_secondary=True)

    # 3. Aristotle's Lantern detail at the underside
    add_aristotles_lantern(bm, center_z=-0.30, r_center=0.16)
    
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
    urchin_obj.data.materials.append(spine_mat)  # Slot 1: Radiating Spines
    
    # Center object at origin
    urchin_obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = urchin_obj
    urchin_obj.select_set(True)

generate_sea_urchin()
