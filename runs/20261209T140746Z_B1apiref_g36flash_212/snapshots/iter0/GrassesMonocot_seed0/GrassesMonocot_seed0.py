import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_stem_frame(t):
    H = 1.3
    z = H * t
    x = 0.12 * (t ** 2) + 0.035 * math.sin(math.pi * t)
    y = 0.045 * (t ** 2.2)
    pos = Vector((x, y, z))
    
    dt = 0.001
    t2 = min(1.0, t + dt)
    z2 = H * t2
    x2 = 0.12 * (t2 ** 2) + 0.035 * math.sin(math.pi * t2)
    y2 = 0.045 * (t2 ** 2.2)
    pos2 = Vector((x2, y2, z2))
    
    tangent = (pos2 - pos).normalized()
    
    up_ref = Vector((0, 0, 1))
    if abs(tangent.dot(up_ref)) > 0.98:
        up_ref = Vector((1, 0, 0))
    
    normal = tangent.cross(up_ref).normalized()
    binormal = tangent.cross(normal).normalized()
    
    rot_mat = Matrix([normal, binormal, tangent]).transposed()
    return pos, rot_mat, tangent, normal, binormal

def get_stem_radius(t):
    base_r = 0.0055
    top_r = 0.0011
    r = base_r * (1.0 - t) + top_r * t
    nodes = [0.10, 0.21, 0.33, 0.46, 0.60, 0.73]
    for n_t in nodes:
        dist = abs(t - n_t)
        if dist < 0.025:
            factor = 1.0 + 0.28 * (0.5 + 0.5 * math.cos(dist / 0.025 * math.pi))
            r *= factor
            break
    return r

def create_stem_mesh(bm):
    num_stem_segs = 70
    radial_segs = 12
    
    rings_verts = []
    for j in range(num_stem_segs + 1):
        t = j / num_stem_segs
        pos, rot_mat, tangent, normal, binormal = get_stem_frame(t)
        r = get_stem_radius(t)
        
        ring = []
        for i in range(radial_segs):
            angle = i * (2.0 * math.pi / radial_segs)
            local_p = Vector((r * math.cos(angle), r * math.sin(angle), 0.0))
            world_p = pos + rot_mat @ local_p
            v = bm.verts.new(world_p)
            ring.append(v)
        rings_verts.append(ring)
        
    for j in range(num_stem_segs):
        for i in range(radial_segs):
            i_next = (i + 1) % radial_segs
            v0 = rings_verts[j][i]
            v1 = rings_verts[j][i_next]
            v2 = rings_verts[j+1][i_next]
            v3 = rings_verts[j+1][i]
            bm.faces.new((v0, v1, v2, v3))
            
    bm.faces.new(rings_verts[0])
    bm.faces.new(reversed(rings_verts[-1]))

def generate_leaf_path(p_start, t_start, d_azi, length, num_steps):
    points = []
    frames = []
    
    t_curr = (t_start * 0.75 + d_azi * 0.35).normalized()
    n_curr = (t_start * 0.35 - d_azi * 0.65).normalized()
    b_curr = t_curr.cross(n_curr).normalized()
    n_curr = b_curr.cross(t_curr).normalized()
    
    p_curr = p_start.copy()
    ds = length / num_steps
    droop_dir = (d_azi * 0.35 + Vector((0, 0, -0.85))).normalized()
    
    for j in range(num_steps + 1):
        s = j / num_steps
        points.append(p_curr.copy())
        frames.append((t_curr, b_curr, n_curr))
        
        bend = s ** 1.35
        t_next = (t_curr * (1.0 - 0.075) + droop_dir * (0.075 * bend + 0.015)).normalized()
        
        b_next = t_next.cross(n_curr).normalized()
        n_next = b_next.cross(t_next).normalized()
        
        t_curr, b_curr, n_curr = t_next, b_next, n_next
        p_curr += t_curr * ds
        
    return points, frames

def create_leaf_mesh(bm, p_start, t_start, d_azi, length, max_width):
    num_length_segs = 30
    num_cross_verts = 5
    
    points, frames = generate_leaf_path(p_start, t_start, d_azi, length, num_length_segs)
    grid_verts = []
    u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]
    
    for j in range(num_length_segs + 1):
        s = j / num_length_segs
        p_center = points[j]
        t_vec, b_vec, n_vec = frames[j]
        
        if s < 0.08:
            w = max_width * (0.35 + 0.65 * (s / 0.08))
        elif s <= 0.28:
            w = max_width
        else:
            w = max_width * math.pow(max(0.0, (1.0 - s) / 0.72), 0.85)
            
        row = []
        for u in u_vals:
            x_off = u * (w * 0.5)
            z_off = -0.16 * w * (1.0 - abs(u))
            vert_pos = p_center + b_vec * x_off + n_vec * z_off
            v = bm.verts.new(vert_pos)
            row.append(v)
            
        grid_verts.append(row)
        
    for j in range(num_length_segs):
        for c in range(num_cross_verts - 1):
            v0 = grid_verts[j][c]
            v1 = grid_verts[j][c+1]
            v2 = grid_verts[j+1][c+1]
            v3 = grid_verts[j+1][c]
            bm.faces.new((v0, v1, v2, v3))

def create_spikelet(bm, pos, dir_out, scale=1.0):
    pedicel_len = 0.014 * scale
    ped_end = pos + dir_out * pedicel_len
    
    num_husk_rings = 5
    num_husk_radial = 6
    husk_len = 0.018 * scale
    husk_width = 0.0038 * scale
    
    sp_tangent = (dir_out + Vector((0, 0, 0.65))).normalized()
    ref = Vector((0, 0, 1)) if abs(sp_tangent.z) < 0.9 else Vector((1, 0, 0))
    sp_norm = sp_tangent.cross(ref).normalized()
    sp_binorm = sp_tangent.cross(sp_norm).normalized()
    
    husk_grid = []
    for r in range(num_husk_rings):
        t_h = r / (num_husk_rings - 1)
        center = ped_end + sp_tangent * (t_h * husk_len)
        rad = max(0.0003 * scale, husk_width * math.sin(t_h * math.pi))
        
        ring = []
        for i in range(num_husk_radial):
            angle = i * (2.0 * math.pi / num_husk_radial)
            offset = sp_norm * (rad * math.cos(angle)) + sp_binorm * (rad * 0.55 * math.sin(angle))
            v = bm.verts.new(center + offset)
            ring.append(v)
        husk_grid.append(ring)
        
    for r in range(num_husk_rings - 1):
        for i in range(num_husk_radial):
            i_next = (i + 1) % num_husk_radial
            v0 = husk_grid[r][i]
            v1 = husk_grid[r][i_next]
            v2 = husk_grid[r+1][i_next]
            v3 = husk_grid[r+1][i]
            bm.faces.new((v0, v1, v2, v3))
            
    tip_pos = ped_end + sp_tangent * husk_len
    awn_len = 0.038 * scale
    awn_dir = (sp_tangent + Vector((0, 0, 0.35)) + dir_out * 0.25).normalized()
    awn_end = tip_pos + awn_dir * awn_len
    
    awn_w = 0.0005 * scale
    awn_v0 = bm.verts.new(tip_pos - sp_norm * awn_w)
    awn_v1 = bm.verts.new(tip_pos + sp_norm * awn_w)
    awn_v2 = bm.verts.new(awn_end + sp_norm * (awn_w * 0.2))
    awn_v3 = bm.verts.new(awn_end - sp_norm * (awn_w * 0.2))
    bm.faces.new((awn_v0, awn_v1, awn_v2, awn_v3))

def build_grass_stalk():
    clear_scene()
    
    bm = bmesh.new()
    
    create_stem_mesh(bm)
    
    leaf_t_list = [0.08, 0.17, 0.27, 0.39, 0.51, 0.63, 0.73]
    golden_angle = 137.5 * (math.pi / 180.0)
    
    for k, t_leaf in enumerate(leaf_t_list):
        pos, rot_mat, tangent, normal, binormal = get_stem_frame(t_leaf)
        phi = k * golden_angle + 0.2
        d_azi = (math.cos(phi) * normal + math.sin(phi) * binormal).normalized()
        
        r_stem = get_stem_radius(t_leaf)
        p_start = pos + d_azi * (r_stem * 0.85)
        
        length = 0.54 * (1.05 - 0.52 * t_leaf)
        max_width = 0.018 * (1.0 - 0.42 * t_leaf)
        
        create_leaf_mesh(bm, p_start, tangent, d_azi, length, max_width)
        
    num_spikelets = 34
    for m in range(num_spikelets):
        t_sp = 0.74 + (m / (num_spikelets - 1)) * 0.24
        pos, rot_mat, tangent, normal, binormal = get_stem_frame(t_sp)
        phi_sp = m * golden_angle
        d_out = (math.cos(phi_sp) * normal + math.sin(phi_sp) * binormal + tangent * 0.25).normalized()
        
        r_sp = get_stem_radius(t_sp)
        p_sp = pos + d_out * (r_sp * 0.9)
        scale = (1.0 - 0.45 * ((t_sp - 0.74) / 0.24)) * (0.8 + 0.45 * ((m % 4) / 3.0))
        
        create_spikelet(bm, p_sp, d_out, scale)
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("GrassStalkMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("GrassStalk", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.0004
    sol_mod.offset = 0
    
    sub_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2
    
    bpy.ops.object.shade_smooth()

build_grass_stalk()
