import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def build_leaf_bmesh(scale=1.0, length=1.4, width_mult=1.05, wave_amp=0.03, seed=0.0):
    bm = bmesh.new()
    
    num_rings = 24
    num_sectors = 56
    grid = []
    
    vein_angles = [0.0, 0.42, -0.42, 0.90, -0.90, 1.45, -1.45, 2.20, -2.20]
    
    for r_idx in range(num_rings + 1):
        r_frac = r_idx / num_rings
        row = []
        
        for s_idx in range(num_sectors):
            theta = (s_idx / num_sectors) * 2.0 * math.pi - math.pi
            abs_t = abs(theta)
            
            if abs_t < math.pi * 0.68:
                t_norm = abs_t / (math.pi * 0.68)
                r_base = 1.35 * (1.0 - t_norm**1.5) + 0.82 * (t_norm**1.1) + 0.22 * math.sin(t_norm * math.pi)
                drip_tip = 0.35 * math.exp(-((theta / 0.18)**2))
                r_leaf = (r_base + drip_tip) * length
            else:
                t_norm = (abs_t - math.pi * 0.68) / (math.pi * 0.32)
                r_base = 0.82 * (1.0 - t_norm**1.6) + 0.24 * (t_norm**1.3) - 0.10 * math.sin(t_norm * math.pi)
                r_leaf = r_base * length
                
            r_leaf *= width_mult
            r_curr = r_frac * r_leaf
            
            x = r_curr * math.sin(theta)
            y = r_curr * math.cos(theta)
            
            z_arch = -0.22 * ((r_curr / length)**1.5) * (0.8 + 0.4 * math.cos(theta))
            
            min_vein_dist = min(abs(theta - va) for va in vein_angles)
            v_factor = math.sin(min(min_vein_dist / 0.28, 1.0) * math.pi * 0.5)
            
            z_cup = -0.035 * (r_frac**1.3) * v_factor
            z_vein = 0.012 * (1.0 - v_factor) * r_frac
            
            z_lobe = 0.0
            if abs_t > math.pi * 0.6:
                t_l = (abs_t - math.pi * 0.6) / (math.pi * 0.4)
                z_lobe = 0.16 * (r_frac**1.4) * math.sin(t_l * math.pi)
                
            z_wave = 0.0
            if r_frac > 0.5:
                w_fac = (r_frac - 0.5) / 0.5
                z_wave = wave_amp * w_fac * math.sin(theta * 9.0 + seed)
                
            z = z_arch + z_cup + z_vein + z_lobe + z_wave
            
            v = bm.verts.new(Vector((x * scale, y * scale, z * scale)))
            row.append(v)
            
        grid.append(row)
        
    center_v = grid[0][0]
    for v in grid[0][1:]:
        bm.verts.remove(v)
    for s_idx in range(num_sectors):
        grid[0][s_idx] = center_v
        
    for r_idx in range(num_rings):
        r0 = grid[r_idx]
        r1 = grid[r_idx + 1]
        for s_idx in range(num_sectors):
            s_next = (s_idx + 1) % num_sectors
            v0 = r0[s_idx]
            v1 = r0[s_next]
            v2 = r1[s_next]
            v3 = r1[s_idx]
            
            if r_idx == 0:
                if v0 != v2 and v2 != v3 and v3 != v0:
                    bm.faces.new([v0, v2, v3])
            else:
                bm.faces.new([v0, v1, v2, v3])
                
    bm.normal_update()
    return bm

def add_leaf_veins_to_bmesh(bm_leaf, length=1.4, scale=1.0):
    num_pts = 14
    midrib_verts = []
    
    for i in range(num_pts + 1):
        t = i / num_pts
        y = t * length * 1.15
        r_curr = y
        z = -0.20 * ((r_curr / length)**1.5) * 1.1
        
        rad = scale * (0.024 * (1.0 - 0.85 * t) + 0.002)
        
        ring = []
        for a_idx in range(5):
            ang = (a_idx / 4.0) * math.pi - math.pi * 0.5
            nx = math.sin(ang) * rad
            nz = -math.cos(ang) * rad
            
            v = bm_leaf.verts.new(Vector((scale * nx, scale * y, scale * z + nz)))
            ring.append(v)
        midrib_verts.append(ring)
        
    for i in range(num_pts):
        r0 = midrib_verts[i]
        r1 = midrib_verts[i + 1]
        for j in range(4):
            bm_leaf.faces.new([r0[j], r0[j+1], r1[j+1], r1[j]])

def build_petiole_bmesh(start_pt, end_pt, start_dir, end_dir, radius_base=0.06, radius_top=0.025, num_segments=22, num_sides=16):
    bm = bmesh.new()
    
    p0 = Vector(start_pt)
    p3 = Vector(end_pt)
    dist = (p3 - p0).length
    p1 = p0 + Vector(start_dir).normalized() * (dist * 0.42)
    p2 = p3 - Vector(end_dir).normalized() * (dist * 0.32)
    
    def bezier(t):
        u = 1.0 - t
        return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3
        
    def bezier_tangent(t):
        u = 1.0 - t
        d = 3 * (u**2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t**2) * (p3 - p2)
        return d.normalized()
        
    ring_verts = []
    up_ref = Vector((0, 0, 1))
    
    for i in range(num_segments + 1):
        t = i / num_segments
        pos = bezier(t)
        tangent = bezier_tangent(t)
        
        if abs(tangent.dot(up_ref)) > 0.95:
            ref = Vector((1, 0, 0))
        else:
            ref = up_ref
            
        normal = tangent.cross(ref).normalized()
        binormal = tangent.cross(normal).normalized()
        
        rot_mat = Matrix([normal, binormal, tangent]).transposed()
        r = radius_base * (1.0 - t) + radius_top * t
        
        ring = []
        for j in range(num_sides):
            angle = (j / num_sides) * 2.0 * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            rx = r
            ry = r
            if t < 0.35:
                sheath_factor = (1.0 - t / 0.35)
                if cos_a < 0:
                    rx *= (1.0 - 0.35 * sheath_factor * abs(cos_a))
                    
            local_p = Vector((rx * cos_a, ry * sin_a, 0))
            world_p = pos + rot_mat @ local_p
            
            v = bm.verts.new(world_p)
            ring.append(v)
            
        ring_verts.append(ring)
        
    for i in range(num_segments):
        r0 = ring_verts[i]
        r1 = ring_verts[i + 1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm.faces.new([r0[j], r0[j_next], r1[j_next], r1[j]])
            
    bm.normal_update()
    return bm

def create_taro_plant():
    clear_scene()
    
    master_bm = bmesh.new()
    
    # Material setup using Blender 5.0 compatible BSDF input checks
    mat_leaf = bpy.data.materials.new(name="Taro_Leaf_Material")
    mat_leaf.use_nodes = True
    nodes = mat_leaf.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        def set_bsdf_input(name, val):
            if name in bsdf.inputs:
                bsdf.inputs[name].default_value = val
                
        set_bsdf_input('Base Color', (0.24, 0.55, 0.16, 1.0))
        set_bsdf_input('Roughness', 0.32)
        set_bsdf_input('Specular IOR Level', 0.5)
        set_bsdf_input('Subsurface Weight', 0.18)
        set_bsdf_input('Subsurface Radius', (0.25, 0.55, 0.12))

    leaf_configs = [
        # Central upright young leaves
        {
            'start': (0.01, 0.01, 0.20),
            'end': (0.15, 0.12, 2.65),
            'start_dir': (0.1, 0.1, 1.0),
            'end_dir': (0.2, 0.2, 0.8),
            'scale': 0.88,
            'pitch': math.radians(28),
            'roll': math.radians(0),
            'yaw': math.radians(30),
            'r_base': 0.055, 'r_top': 0.026,
            'seed': 1.0
        },
        {
            'start': (-0.01, -0.01, 0.20),
            'end': (-0.18, 0.15, 2.50),
            'start_dir': (-0.1, 0.1, 1.0),
            'end_dir': (-0.2, 0.2, 0.85),
            'scale': 0.85,
            'pitch': math.radians(25),
            'roll': math.radians(-10),
            'yaw': math.radians(-35),
            'r_base': 0.052, 'r_top': 0.024,
            'seed': 2.0
        },
        # Mid-tier lush spreading leaves
        {
            'start': (0.03, -0.02, 0.16),
            'end': (0.95, -0.45, 2.15),
            'start_dir': (0.5, -0.2, 0.9),
            'end_dir': (0.7, -0.3, 0.4),
            'scale': 1.15,
            'pitch': math.radians(48),
            'roll': math.radians(12),
            'yaw': math.radians(-20),
            'r_base': 0.065, 'r_top': 0.028,
            'seed': 3.0
        },
        {
            'start': (-0.03, -0.02, 0.16),
            'end': (-0.90, -0.50, 2.10),
            'start_dir': (-0.5, -0.2, 0.9),
            'end_dir': (-0.7, -0.3, 0.4),
            'scale': 1.12,
            'pitch': math.radians(45),
            'roll': math.radians(-15),
            'yaw': math.radians(15),
            'r_base': 0.062, 'r_top': 0.027,
            'seed': 4.0
        },
        {
            'start': (0.02, 0.04, 0.15),
            'end': (0.75, 0.80, 2.20),
            'start_dir': (0.4, 0.4, 0.9),
            'end_dir': (0.5, 0.6, 0.45),
            'scale': 1.08,
            'pitch': math.radians(50),
            'roll': math.radians(8),
            'yaw': math.radians(130),
            'r_base': 0.060, 'r_top': 0.027,
            'seed': 5.0
        },
        {
            'start': (-0.02, 0.04, 0.15),
            'end': (-0.80, 0.75, 2.15),
            'start_dir': (-0.4, 0.4, 0.9),
            'end_dir': (-0.5, 0.6, 0.45),
            'scale': 1.10,
            'pitch': math.radians(46),
            'roll': math.radians(-10),
            'yaw': math.radians(-135),
            'r_base': 0.062, 'r_top': 0.027,
            'seed': 6.0
        },
        # Low mature drooping leaves
        {
            'start': (0.0, -0.05, 0.10),
            'end': (0.15, -1.40, 1.40),
            'start_dir': (0.1, -0.6, 0.8),
            'end_dir': (0.1, -0.9, 0.1),
            'scale': 1.28,
            'pitch': math.radians(65),
            'roll': math.radians(5),
            'yaw': math.radians(-85),
            'r_base': 0.070, 'r_top': 0.030,
            'seed': 7.0
        },
        {
            'start': (0.0, 0.06, 0.08),
            'end': (-0.20, 1.45, 1.35),
            'start_dir': (-0.1, 0.6, 0.8),
            'end_dir': (-0.1, 0.9, 0.1),
            'scale': 1.22,
            'pitch': math.radians(68),
            'roll': math.radians(-8),
            'yaw': math.radians(95),
            'r_base': 0.068, 'r_top': 0.029,
            'seed': 8.0
        }
    ]
    
    for cfg in leaf_configs:
        # Build Petiole
        bm_stem = build_petiole_bmesh(
            start_pt=cfg['start'],
            end_pt=cfg['end'],
            start_dir=cfg['start_dir'],
            end_dir=cfg['end_dir'],
            radius_base=cfg['r_base'],
            radius_top=cfg['r_top'],
            num_segments=22,
            num_sides=16
        )
        
        tmp_mesh = bpy.data.meshes.new("tmp_stem")
        bm_stem.to_mesh(tmp_mesh)
        bm_stem.free()
        master_bm.from_mesh(tmp_mesh)
        bpy.data.meshes.remove(tmp_mesh)
        
        # Build Leaf Blade
        bm_leaf = build_leaf_bmesh(
            scale=cfg['scale'],
            length=1.4,
            width_mult=1.05,
            wave_amp=0.03,
            seed=cfg['seed']
        )
        
        add_leaf_veins_to_bmesh(bm_leaf, length=1.4, scale=cfg['scale'])
        
        rot_eul = Euler((cfg['pitch'], cfg['roll'], cfg['yaw']), 'XYZ')
        mat_rot = rot_eul.to_matrix().to_4x4()
        mat_trans = Matrix.Translation(Vector(cfg['end']))
        
        mat_leaf_transform = mat_trans @ mat_rot
        bmesh.ops.transform(bm_leaf, matrix=mat_leaf_transform, verts=bm_leaf.verts)
        
        tmp_mesh = bpy.data.meshes.new("tmp_leaf")
        bm_leaf.to_mesh(tmp_mesh)
        bm_leaf.free()
        master_bm.from_mesh(tmp_mesh)
        bpy.data.meshes.remove(tmp_mesh)

    # Build Central Base / Corm Sheath
    bm_base = bmesh.new()
    num_rings = 10
    num_sides = 20
    base_verts = []
    
    for i in range(num_rings + 1):
        t = i / num_rings
        z = -0.05 + t * 0.35
        r = 0.12 * math.sin(t * math.pi * 0.85) + 0.06 * (1.0 - t) + 0.04
        
        ring = []
        for j in range(num_sides):
            angle = (j / num_sides) * 2.0 * math.pi
            r_var = r * (1.0 + 0.08 * math.sin(angle * 3.0) + 0.05 * math.cos(angle * 5.0))
            x = r_var * math.cos(angle)
            y = r_var * math.sin(angle)
            v = bm_base.verts.new(Vector((x, y, z)))
            ring.append(v)
        base_verts.append(ring)
        
    for i in range(num_rings):
        r0 = base_verts[i]
        r1 = base_verts[i + 1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm_base.faces.new([r0[j], r0[j_next], r1[j_next], r1[j]])
            
    bm_base.faces.new(base_verts[0])
    
    tmp_mesh = bpy.data.meshes.new("tmp_base")
    bm_base.to_mesh(tmp_mesh)
    bm_base.free()
    master_bm.from_mesh(tmp_mesh)
    bpy.data.meshes.remove(tmp_mesh)

    bmesh.ops.remove_doubles(master_bm, verts=master_bm.verts, dist=0.001)
    master_bm.normal_update()

    mesh = bpy.data.meshes.new("Taro_Plant_Mesh")
    master_bm.to_mesh(mesh)
    master_bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Taro_Plant", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_leaf)

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj

create_taro_plant()
