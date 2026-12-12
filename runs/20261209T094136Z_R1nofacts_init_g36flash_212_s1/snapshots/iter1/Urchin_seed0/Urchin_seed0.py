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

def build_shell_bmesh(r_base=1.0, z_scale=0.62, seg_u=48, seg_v=24):
    """Builds the central body (test) as a flattened oblate sphere with 5-fold ambulacral symmetry."""
    bm = bmesh.new()
    grid_verts = []
    
    for iv in range(seg_v + 1):
        v_frac = iv / seg_v
        phi = -math.pi / 2 + math.pi * v_frac
        
        row = []
        for iu in range(seg_u):
            u_frac = iu / seg_u
            theta = 2 * math.pi * u_frac
            
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)
            
            # Subtle 5-fold ambulacral lobe modulation
            r_mod = 1.0 + 0.035 * math.cos(5 * theta)
            
            x = r_base * r_mod * cos_p * math.cos(theta)
            y = r_base * r_mod * cos_p * math.sin(theta)
            z = r_base * z_scale * sin_p
            
            # Fine plate surface detail
            bump = 0.008 * math.sin(12 * phi) * math.cos(10 * theta)
            pos = Vector((x, y, z))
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
                bm.faces.new((v1, v2, v3))
            elif iv == seg_v - 1:
                bm.faces.new((v1, v2, v4))
            else:
                bm.faces.new((v1, v2, v3, v4))
                
    for f in bm.faces:
        f.smooth = True
        
    return bm

def get_fibonacci_sphere_points(num_points, r_base=1.0, z_scale=0.62, z_min=-0.65, z_max=0.96):
    """Generates evenly distributed points across the central shell for spine placement."""
    points = []
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
    
    for i in range(num_points):
        t = i / float(max(1, num_points - 1))
        z_norm = z_max - t * (z_max - z_min)
        
        radius_at_z = math.sqrt(max(0.0, 1.0 - z_norm * z_norm))
        theta = 2.0 * math.pi * i / golden_ratio
        
        r_mod = 1.0 + 0.035 * math.cos(5 * theta)
        
        x = r_base * r_mod * radius_at_z * math.cos(theta)
        y = r_base * r_mod * radius_at_z * math.sin(theta)
        z = r_base * z_scale * z_norm
        
        pos = Vector((x, y, z))
        # Surface normal of an oblate spheroid pointing outward
        norm = Vector((x / (r_base * r_base), y / (r_base * r_base), z / (z_scale * z_scale))).normalized()
        
        points.append((pos, norm, z_norm))
        
    return points

def add_tubercle(bm, pos, normal, radius=0.045, height=0.02):
    """Creates a small raised tubercle base on the shell surface."""
    up = Vector((0, 0, 1))
    rot_quat = up.rotation_difference(normal)
    
    seg = 6
    rings = 3
    grid = []
    for r in range(rings):
        t = r / (rings - 1)
        rad = radius * math.cos(t * math.pi * 0.45)
        z = height * math.sin((1.0 - t) * math.pi * 0.5)
        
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
            bm.faces.new((grid[r][i], grid[r][i_next], grid[r+1][i_next], grid[r+1][i]))

def add_spine(bm, base_pos, direction, length, base_rad, tip_rad=0.003, ribs=6, is_secondary=False):
    """Generates a sharp, tapered spine extending along the given outward direction vector."""
    up = Vector((0, 0, 1))
    dir_norm = direction.normalized()
    rot_quat = up.rotation_difference(dir_norm)
    
    # Subtle organic curvature along length
    ortho = dir_norm.cross(Vector((0, 0, 1)))
    if ortho.length_squared < 1e-4:
        ortho = dir_norm.cross(Vector((1, 0, 0)))
    ortho.normalize()
    
    curve_dir = Quaternion(dir_norm, random.uniform(0, 2 * math.pi)) @ ortho
    curve_amount = (0.025 * length) if not is_secondary else 0.0
    
    num_rings = 7 if not is_secondary else 4
    rings_verts = []
    
    for r in range(num_rings):
        t = r / (num_rings - 1)
        
        if t < 0.08:
            # Swollen collar at base of spine
            r_factor = 1.0 + 0.35 * math.sin(t / 0.08 * math.pi)
        else:
            t_shaft = (t - 0.08) / 0.92
            r_factor = (1.0 - (t_shaft ** 0.85)) * (1.0 - tip_rad / base_rad) + (tip_rad / base_rad)
            
        cur_rad = base_rad * r_factor
        offset = curve_dir * (curve_amount * (t ** 1.5))
        local_z = t * length
        
        ring = []
        for i in range(ribs):
            angle = 2 * math.pi * i / ribs
            rib_mod = 1.0 + (0.04 * math.cos(ribs * angle) if not is_secondary else 0.0)
            
            lx = offset.x + cur_rad * rib_mod * math.cos(angle)
            ly = offset.y + cur_rad * rib_mod * math.sin(angle)
            lz = local_z
            
            p_world = base_pos + rot_quat @ Vector((lx, ly, lz))
            v = bm.verts.new(p_world)
            ring.append(v)
        rings_verts.append(ring)
        
    for r in range(num_rings - 1):
        for i in range(ribs):
            i_next = (i + 1) % ribs
            f = bm.faces.new((rings_verts[r][i], rings_verts[r][i_next], rings_verts[r+1][i_next], rings_verts[r+1][i]))
            f.smooth = True
            
    # Sharp tip vertex cap
    tip_world = base_pos + rot_quat @ Vector((offset.x, offset.y, length))
    tip_vert = bm.verts.new(tip_world)
    last_ring = rings_verts[-1]
    for i in range(ribs):
        i_next = (i + 1) % ribs
        f = bm.faces.new((last_ring[i], last_ring[i_next], tip_vert))
        f.smooth = True

def generate_sea_urchin():
    clear_scene()
    random.seed(42)
    
    r_base = 1.0
    z_scale = 0.62
    
    # 1. Build flattened sphere central body (shell)
    bm = build_shell_bmesh(r_base=r_base, z_scale=z_scale, seg_u=48, seg_v=24)
    
    # 2. Primary long sharp spines radiating omnidirectionally
    num_primary = 360
    primary_points = get_fibonacci_sphere_points(num_primary, r_base=r_base, z_scale=z_scale, z_min=-0.65, z_max=0.96)
    
    for pos, norm, z_norm in primary_points:
        # Length peaks near equator (z_norm ~ 0) and stays long on upper dome
        lat_scale = math.cos(z_norm * 0.9 * (math.pi / 2.0))
        length = random.uniform(2.3, 3.2) * (0.65 + 0.45 * lat_scale)
        base_rad = random.uniform(0.042, 0.055)
        
        # Slight organic orientation jitter while keeping omnidirectional outward vector
        jitter_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
        if jitter_axis.length_squared > 1e-4:
            jitter_axis.normalize()
            tilt_angle = math.radians(random.uniform(0.5, 5.0))
            dir_vec = Quaternion(jitter_axis, tilt_angle) @ norm
        else:
            dir_vec = norm
            
        add_tubercle(bm, pos, norm, radius=base_rad * 1.15, height=0.02)
        add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.003, ribs=6, is_secondary=False)

    # 3. Secondary dense shorter spines filling gaps across the shell
    num_secondary = 550
    secondary_points = get_fibonacci_sphere_points(num_secondary, r_base=r_base, z_scale=z_scale, z_min=-0.75, z_max=0.98)
    
    for pos, norm, z_norm in secondary_points:
        lat_scale = math.cos(z_norm * 0.9 * (math.pi / 2.0))
        length = random.uniform(0.6, 1.3) * (0.7 + 0.3 * lat_scale)
        base_rad = random.uniform(0.022, 0.034)
        
        jitter_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
        if jitter_axis.length_squared > 1e-4:
            jitter_axis.normalize()
            tilt_angle = math.radians(random.uniform(1.0, 8.0))
            dir_vec = Quaternion(jitter_axis, tilt_angle) @ norm
        else:
            dir_vec = norm
            
        add_spine(bm, pos, dir_vec, length, base_rad, tip_rad=0.002, ribs=5, is_secondary=True)

    # Convert BMesh to Mesh object
    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    urchin_obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.collection.objects.link(urchin_obj)
    
    urchin_obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = urchin_obj
    urchin_obj.select_set(True)

generate_sea_urchin()
