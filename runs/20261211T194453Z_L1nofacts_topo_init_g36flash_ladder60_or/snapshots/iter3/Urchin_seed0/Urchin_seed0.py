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

def get_shell_point_and_normal(ux, uy, uz, a=1.0, b=1.0, c=0.62):
    # ux, uy, uz is a point on the unit sphere
    theta = math.atan2(uy, ux)
    
    # 5-fold ambulacral lobe modulation + subtle secondary ridges
    r_mod = 1.0 + 0.045 * math.cos(5 * theta) + 0.015 * math.cos(10 * theta)
    
    # Peristome indentation at the very bottom
    peristome = 1.0
    if uz < -0.6:
        peristome = 1.0 - 0.12 * ((abs(uz) - 0.6) / 0.4) ** 2
        
    sx = a * r_mod * peristome * ux
    sy = b * r_mod * peristome * uy
    sz = c * peristome * uz
    
    # Subtle tubercle surface bump detail
    bump = 0.012 * (math.sin(18 * uz) * math.cos(10 * theta)) ** 2
    pos = Vector((sx, sy, sz)) + Vector((ux, uy, uz)) * bump
    
    # Outward surface normal for modulated oblate spheroid
    normal = Vector((ux / (a * r_mod), uy / (b * r_mod), uz / c)).normalized()
    
    return pos, normal

def build_quad_shell(bm, N=14, a=1.0, b=1.0, c=0.62):
    vert_map = {}
    
    def get_vert(px, py, pz):
        length = math.sqrt(px * px + py * py + pz * pz)
        ux, uy, uz = px / length, py / length, pz / length
        pos, _ = get_shell_point_and_normal(ux, uy, uz, a, b, c)
        
        key = (round(px, 5), round(py, 5), round(pz, 5))
        if key not in vert_map:
            vert_map[key] = bm.verts.new(pos)
        return vert_map[key]

    faces_def = [
        ('z',  1.0, 'x', 'y', False),
        ('z', -1.0, 'x', 'y', True),
        ('x',  1.0, 'y', 'z', False),
        ('x', -1.0, 'y', 'z', True),
        ('y',  1.0, 'z', 'x', False),
        ('y', -1.0, 'z', 'x', True),
    ]
    
    for axis, val, u_axis, v_axis, flip in faces_def:
        grid = []
        for iv in range(N + 1):
            v_val = -1.0 + 2.0 * iv / N
            row = []
            for iu in range(N + 1):
                u_val = -1.0 + 2.0 * iu / N
                
                coords = {}
                coords[axis] = val
                coords[u_axis] = u_val
                coords[v_axis] = v_val
                
                v = get_vert(coords['x'], coords['y'], coords['z'])
                row.append(v)
            grid.append(row)
            
        for iv in range(N):
            for iu in range(N):
                v00 = grid[iv][iu]
                v10 = grid[iv][iu + 1]
                v11 = grid[iv + 1][iu + 1]
                v01 = grid[iv + 1][iu]
                
                if flip:
                    bm.faces.new((v00, v01, v11, v10))
                else:
                    bm.faces.new((v00, v10, v11, v01))

def add_spine_quads(bm, base_pos, direction, length, base_rad, tip_rad=0.003, is_secondary=False):
    up = Vector((0, 0, 1))
    dir_norm = direction.normalized()
    rot_quat = up.rotation_difference(dir_norm)
    
    # Organic subtle curvature perpendicular to direction
    perp = dir_norm.cross(Vector((0, 0, 1)))
    if perp.length < 0.01:
        perp = dir_norm.cross(Vector((1, 0, 0)))
    perp.normalize()
    perp2 = dir_norm.cross(perp).normalized()
    
    curve_angle = random.uniform(0, 2 * math.pi)
    curve_max = (0.035 * length) if not is_secondary else (0.015 * length)
    curve_vec = (math.cos(curve_angle) * perp + math.sin(curve_angle) * perp2) * curve_max
    
    if not is_secondary:
        profile = [
            (0.00, 1.00),   # Base ring
            (0.04, 1.35),   # Milled collar bulge
            (0.10, 0.90),   # Neck constriction
            (0.35, 0.65),   # Mid shaft
            (0.70, 0.35),   # Upper shaft
            (0.95, 0.12),   # Pre-tip
            (1.00, tip_rad / base_rad) # Tip cap ring
        ]
    else:
        profile = [
            (0.00, 1.00),
            (0.06, 1.20),
            (0.18, 0.85),
            (0.60, 0.45),
            (1.00, tip_rad / base_rad)
        ]
        
    sides = 6
    rings_verts = []
    
    for t, r_fac in profile:
        cur_rad = base_rad * r_fac
        offset = curve_vec * (t ** 1.5)
        local_z = t * length
        
        ring = []
        for i in range(sides):
            angle = 2 * math.pi * i / sides
            rib_mod = 1.0 + (0.04 * math.cos(sides * angle) if not is_secondary else 0.0)
            
            lx = offset.x + cur_rad * rib_mod * math.cos(angle)
            ly = offset.y + cur_rad * rib_mod * math.sin(angle)
            lz = local_z
            
            p_world = base_pos + rot_quat @ Vector((lx, ly, lz))
            ring.append(bm.verts.new(p_world))
        rings_verts.append(ring)
        
    # Side quad faces
    for r in range(len(profile) - 1):
        r1 = rings_verts[r]
        r2 = rings_verts[r + 1]
        for i in range(sides):
            i_next = (i + 1) % sides
            bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))
            
    # Base quad cap (2 quads)
    r_base = rings_verts[0]
    bm.faces.new((r_base[0], r_base[5], r_base[4], r_base[3]))
    bm.faces.new((r_base[3], r_base[2], r_base[1], r_base[0]))
    
    # Tip quad cap (2 quads)
    r_tip = rings_verts[-1]
    bm.faces.new((r_tip[0], r_tip[1], r_tip[2], r_tip[5]))
    bm.faces.new((r_tip[5], r_tip[2], r_tip[3], r_tip[4]))

def add_aristotles_lantern_quads(bm, center_z=-0.58, r_center=0.14):
    for i in range(5):
        angle = 2 * math.pi * i / 5
        a_next = 2 * math.pi * (i + 0.35) / 5
        
        v0 = bm.verts.new(Vector((r_center * math.cos(angle), r_center * math.sin(angle), center_z)))
        v1 = bm.verts.new(Vector((r_center * math.cos(a_next), r_center * math.sin(a_next), center_z)))
        v2 = bm.verts.new(Vector((0.5 * r_center * math.cos(a_next), 0.5 * r_center * math.sin(a_next), center_z - 0.08)))
        v3 = bm.verts.new(Vector((0.5 * r_center * math.cos(angle), 0.5 * r_center * math.sin(angle), center_z - 0.08)))
        
        t0 = bm.verts.new(Vector((0.02 * math.cos(angle), 0.02 * math.sin(angle), center_z - 0.12)))
        t1 = bm.verts.new(Vector((0.02 * math.cos(a_next), 0.02 * math.sin(a_next), center_z - 0.12)))
        
        bm.faces.new((v0, v1, v2, v3))
        bm.faces.new((v0, v3, t0, t1))
        bm.faces.new((v3, v2, t1, t0))
        bm.faces.new((v2, v1, t1, t0))

def generate_sea_urchin():
    clear_scene()
    random.seed(42)
    
    bm = bmesh.new()
    
    # 1. Build rounded quad shell
    a_rad, b_rad, c_rad = 1.0, 1.0, 0.62
    build_quad_shell(bm, N=14, a=a_rad, b=b_rad, c=c_rad)
    
    # 2. Primary long sharp spines radiating outward in 3D
    num_primary = 240
    for i in range(num_primary):
        # Fibonacci sphere sampling for uniform distribution
        uz = 0.94 - 1.82 * (i + 0.5) / num_primary
        r_xy = math.sqrt(max(0.0, 1.0 - uz * uz))
        phi = i * math.pi * (3.0 - math.sqrt(5.0))
        
        ux = r_xy * math.cos(phi)
        uy = r_xy * math.sin(phi)
        
        pos, norm = get_shell_point_and_normal(ux, uy, uz, a_rad, b_rad, c_rad)
        
        # Jitter direction slightly for natural organic growth
        j_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        tilt = math.radians(random.uniform(1.5, 6.0))
        dir_vec = Quaternion(j_axis, tilt) @ norm
        
        # Length varies hemispherically (longest at equator and upper dome)
        lat_factor = math.cos(uz * 1.1)
        length = random.uniform(2.6, 3.6) * (0.65 + 0.45 * max(0.0, lat_factor))
        base_rad = random.uniform(0.042, 0.054)
        
        add_spine_quads(bm, pos, dir_vec, length, base_rad, tip_rad=0.0035, is_secondary=False)

    # 3. Secondary dense shorter spines filling all gaps
    num_secondary = 420
    for i in range(num_secondary):
        uz = 0.96 - 1.86 * (i + 0.5) / num_secondary
        r_xy = math.sqrt(max(0.0, 1.0 - uz * uz))
        phi = (i + 0.5) * math.pi * (3.0 - math.sqrt(5.0)) + 0.5
        
        ux = r_xy * math.cos(phi)
        uy = r_xy * math.sin(phi)
        
        pos, norm = get_shell_point_and_normal(ux, uy, uz, a_rad, b_rad, c_rad)
        
        j_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        tilt = math.radians(random.uniform(3.0, 12.0))
        dir_vec = Quaternion(j_axis, tilt) @ norm
        
        lat_factor = math.cos(uz * 1.1)
        length = random.uniform(0.7, 1.45) * (0.7 + 0.4 * max(0.0, lat_factor))
        base_rad = random.uniform(0.022, 0.032)
        
        add_spine_quads(bm, pos, dir_vec, length, base_rad, tip_rad=0.002, is_secondary=True)

    # 4. Aristotle's Lantern detail at the bottom center
    add_aristotles_lantern_quads(bm, center_z=-0.58)

    # Set smooth shading for all faces
    for f in bm.faces:
        f.smooth = True

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    urchin_obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.collection.objects.link(urchin_obj)
    
    urchin_obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = urchin_obj
    urchin_obj.select_set(True)

generate_sea_urchin()
