import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

def stem_profile(z, H):
    t = z / H
    x = 0.045 * (t ** 1.5) + 0.015 * math.sin(math.pi * t)
    y = 0.025 * (t ** 2.0) + 0.012 * math.sin(2.0 * math.pi * t)
    return Vector((x, y, z))

def get_stem_frame(z, H, R_base):
    p = stem_profile(z, H)
    dz = 0.001
    p_next = stem_profile(min(z + dz, H), H)
    tangent = (p_next - p).normalized()
    if tangent.length < 0.5:
        tangent = Vector((0, 0, 1))
        
    ref = Vector((0, 1, 0)) if abs(tangent.y) < 0.8 else Vector((1, 0, 0))
    binormal = tangent.cross(ref).normalized()
    normal = binormal.cross(tangent).normalized()
    
    t = z / H
    radius = R_base * (1.0 - 0.72 * (t ** 0.85))
    return p, tangent, normal, binormal, radius

def build_leaf(bm, attach_pos, dir_vec, perp_vec, up_vec, length, max_width, arch_factor, curl_factor):
    N_steps = 22
    top_grid = []
    bot_grid = []
    
    for s_idx in range(N_steps):
        s = s_idx / (N_steps - 1)
        
        r_dist = length * s * (1.0 - 0.08 * s)
        z_disp = length * (0.35 * s - arch_factor * (s ** 1.85))
        side_disp = curl_factor * length * (s ** 2)
        
        pos = attach_pos + dir_vec * r_dist + perp_vec * side_disp + up_vec * z_disp
        
        dr_ds = length * (1.0 - 0.16 * s)
        dz_ds = length * (0.35 - arch_factor * 1.85 * (s ** 0.85))
        dside_ds = 2.0 * curl_factor * length * s
        
        tangent = (dir_vec * dr_ds + perp_vec * dside_ds + up_vec * dz_ds).normalized()
        
        binormal = tangent.cross(up_vec)
        if binormal.length < 1e-4:
            binormal = perp_vec
        else:
            binormal.normalize()
            
        normal = binormal.cross(tangent).normalized()
        
        if s < 0.08:
            w = max_width * (s / 0.08)
        else:
            w = max_width * math.pow((1.0 - s) / 0.92, 1.15)
            
        th = 0.0006 * (1.0 - 0.75 * s) + 0.00015
        
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]
        depth_vals = [0.12 * w, -0.06 * w, -0.22 * w, -0.06 * w, 0.12 * w]
        
        if s_idx == N_steps - 1:
            v_tip = bm.verts.new(pos)
            top_grid.append([v_tip] * 5)
            bot_grid.append([v_tip] * 5)
        else:
            top_row = []
            bot_row = []
            for k in range(5):
                u = u_vals[k]
                depth = depth_vals[k]
                
                v_top_pos = pos + binormal * (u * w) + normal * depth
                v_bot_pos = v_top_pos - normal * th
                
                v_top = bm.verts.new(v_top_pos)
                v_bot = bm.verts.new(v_bot_pos)
                
                top_row.append(v_top)
                bot_row.append(v_bot)
                
            top_grid.append(top_row)
            bot_grid.append(bot_row)

    for s_idx in range(N_steps - 2):
        t_curr = top_grid[s_idx]
        t_next = top_grid[s_idx + 1]
        b_curr = bot_grid[s_idx]
        b_next = bot_grid[s_idx + 1]
        
        for k in range(4):
            bm.faces.new((t_curr[k], t_next[k], t_next[k+1], t_curr[k+1]))
            bm.faces.new((b_curr[k+1], b_next[k+1], b_next[k], b_curr[k]))
            
        bm.faces.new((b_curr[0], b_next[0], t_next[0], t_curr[0]))
        bm.faces.new((t_curr[4], t_next[4], b_next[4], b_curr[4]))

    s_pen = N_steps - 2
    t_pen = top_grid[s_pen]
    b_pen = bot_grid[s_pen]
    v_tip = top_grid[-1][0]
    
    for k in range(4):
        bm.faces.new((t_pen[k], v_tip, t_pen[k+1]))
        bm.faces.new((b_pen[k+1], v_tip, b_pen[k]))
        
    bm.faces.new((b_pen[0], v_tip, t_pen[0]))
    bm.faces.new((t_pen[4], v_tip, b_pen[4]))

    t_base = top_grid[0]
    b_base = bot_grid[0]
    for k in range(4):
        bm.faces.new((t_base[k], t_base[k+1], b_base[k+1], b_base[k]))

def generate_reed_mesh():
    bm = bmesh.new()
    
    H = 2.1
    R_base = 0.009
    N_slices = 110
    N_radial = 16
    
    node_z = [0.18, 0.42, 0.70, 1.02, 1.38, 1.72]
    
    rings = []
    for i in range(N_slices + 1):
        z = H * (i / N_slices)
        p, tangent, normal, binormal, r_base = get_stem_frame(z, H, R_base)
        
        r = r_base
        for nz in node_z:
            dist = abs(z - nz)
            if dist < 0.025:
                swell = math.cos((dist / 0.025) * (math.pi / 2.0)) ** 2
                r += r_base * 0.38 * swell
                
        ring_verts = []
        for j in range(N_radial):
            angle = 2.0 * math.pi * (j / N_radial)
            radial_dir = math.cos(angle) * normal + math.sin(angle) * binormal
            vpos = p + radial_dir * r
            v = bm.verts.new(vpos)
            ring_verts.append(v)
            
        rings.append(ring_verts)
        
    for i in range(N_slices):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(N_radial):
            j_next = (j + 1) % N_radial
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    bm.faces.new(reversed(rings[0]))
    bm.faces.new(rings[-1])
    
    random.seed(42)
    
    for idx, nz in enumerate(node_z):
        p_node, tangent_node, normal_node, binormal_node, r_node = get_stem_frame(nz, H, R_base)
        
        sheath_height = 0.075
        sheath_slices = 10
        s_rings = []
        for si in range(sheath_slices + 1):
            sz = nz + sheath_height * (si / sheath_slices)
            sp, st, sn, sb, sr_base = get_stem_frame(sz, H, R_base)
            sr = sr_base * (1.28 - 0.12 * (si / sheath_slices))
            if si == 0:
                sr = sr_base * 1.38
            
            s_ring = []
            for j in range(N_radial):
                angle = 2.0 * math.pi * (j / N_radial)
                r_dir = math.cos(angle) * sn + math.sin(angle) * sb
                v = bm.verts.new(sp + r_dir * sr)
                s_ring.append(v)
            s_rings.append(s_ring)
            
        for si in range(sheath_slices):
            sr1 = s_rings[si]
            sr2 = s_rings[si + 1]
            for j in range(N_radial):
                j_next = (j + 1) % N_radial
                bm.faces.new((sr1[j], sr1[j_next], sr2[j_next], sr2[j]))
                
        sheath_top_p, sheath_top_t, sheath_top_n, sheath_top_b, sheath_top_r = get_stem_frame(nz + sheath_height, H, R_base)
        
        base_angle = idx * 77.0 + random.uniform(-8.0, 8.0)
        h_factor = idx / (len(node_z) - 1)
        
        leaf_len = 0.46 * (1.0 - 0.48 * h_factor) + random.uniform(-0.02, 0.02)
        leaf_w = 0.015 * (1.0 - 0.38 * h_factor)
        arch = 0.72 - 0.28 * h_factor + random.uniform(-0.04, 0.04)
        
        for l_idx in range(2):
            angle_deg = base_angle + l_idx * 180.0 + random.uniform(-12.0, 12.0)
            rad = math.radians(angle_deg)
            
            dir_vec = (math.cos(rad) * sheath_top_n + math.sin(rad) * sheath_top_b).normalized()
            perp_vec = sheath_top_t.cross(dir_vec).normalized()
            
            attach_pos = sheath_top_p + dir_vec * (sheath_top_r * 1.08)
            curl = random.uniform(-0.06, 0.06)
            build_leaf(bm, attach_pos, dir_vec, perp_vec, sheath_top_t, leaf_len, leaf_w, arch, curl)

    top_z_start = 1.78
    top_z_end = 2.08
    num_top_bracts = 12
    for tb in range(num_top_bracts):
        tz = top_z_start + (top_z_end - top_z_start) * (tb / num_top_bracts)
        tp, tt, tn, tb_vec, tr = get_stem_frame(tz, H, R_base)
        angle_deg = tb * 137.5 + random.uniform(-8, 8)
        rad = math.radians(angle_deg)
        dir_vec = (math.cos(rad) * tn + math.sin(rad) * tb_vec).normalized()
        perp_vec = tt.cross(dir_vec).normalized()
        
        bract_len = 0.14 * (1.0 - (tz - top_z_start) / (top_z_end - top_z_start)) + 0.035
        bract_w = 0.0055
        bract_arch = 0.22
        attach_pos = tp + dir_vec * tr
        build_leaf(bm, attach_pos, dir_vec, perp_vec, tt, bract_len, bract_w, bract_arch, 0.015)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

bm = generate_reed_mesh()

mesh = bpy.data.meshes.new("ReedStemMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("ReedStem", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

for poly in mesh.polygons:
    poly.use_smooth = True

mat = bpy.data.materials.new(name="MutedGreenReed")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.26, 0.36, 0.21, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.50

obj.data.materials.append(mat)
