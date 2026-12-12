import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_materials():
    # 1. Drupelet Material (Glossy, deep dark purple-black with subsurface glow)
    mat_berry = bpy.data.materials.new(name="Blackberry_Drupelets")
    mat_berry.use_nodes = True
    nodes = mat_berry.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.012, 0.003, 0.018, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.07
        
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.8
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.8
            
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.2
            if "Subsurface Color" in bsdf.inputs:
                bsdf.inputs["Subsurface Color"].default_value = (0.28, 0.01, 0.09, 1.0)
            elif "Subsurface Radius" in bsdf.inputs:
                bsdf.inputs["Subsurface Radius"].default_value = (0.25, 0.02, 0.09)
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.2
            if "Subsurface Color" in bsdf.inputs:
                bsdf.inputs["Subsurface Color"].default_value = (0.28, 0.01, 0.09, 1.0)

    # 2. Stem & Sepal Material (Pale organic green)
    mat_stem = bpy.data.materials.new(name="Blackberry_Stem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.16, 0.30, 0.09, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.45
        if "Subsurface Weight" in bsdf_stem.inputs:
            bsdf_stem.inputs["Subsurface Weight"].default_value = 0.15
        elif "Subsurface" in bsdf_stem.inputs:
            bsdf_stem.inputs["Subsurface"].default_value = 0.15

    # 3. Fine Hair / Style Material (Translucent pale hair filaments)
    mat_hair = bpy.data.materials.new(name="Blackberry_Hairs")
    mat_hair.use_nodes = True
    bsdf_hair = mat_hair.node_tree.nodes.get("Principled BSDF")
    if bsdf_hair:
        bsdf_hair.inputs["Base Color"].default_value = (0.75, 0.68, 0.55, 1.0)
        bsdf_hair.inputs["Roughness"].default_value = 0.3
        if "Transmission Weight" in bsdf_hair.inputs:
            bsdf_hair.inputs["Transmission Weight"].default_value = 0.4
        elif "Transmission" in bsdf_hair.inputs:
            bsdf_hair.inputs["Transmission"].default_value = 0.4

    return mat_berry, mat_stem, mat_hair

def get_berry_profile(z_norm):
    # z_norm: -1.0 (bottom tip) to +1.0 (top base)
    if z_norm < -1.0 or z_norm > 1.0:
        return 0.0
    base = math.sqrt(max(0.0, 1.0 - z_norm**2))
    # Asymmetric profile: slightly wider near upper-middle, tapering at tip
    profile = (base ** 0.65) * (1.0 + 0.12 * z_norm - 0.08 * (z_norm ** 2))
    return max(0.05, profile)

def add_drupelet_to_bmesh(bm, center_pos, normal_vec, scale_factor, drupelet_mat_idx, hair_mat_idx):
    up = normal_vec.normalized()
    ref = Vector((1, 0, 0)) if abs(up.z) > 0.9 else Vector((0, 0, 1))
    right = up.cross(ref).normalized()
    forward = right.cross(up).normalized()
    
    rot_mat = Matrix((
        (right.x, forward.x, up.x),
        (right.y, forward.y, up.y),
        (right.z, forward.z, up.z)
    ))
    
    r = 0.18 * scale_factor
    depth = 0.32 * scale_factor
    
    rings = 7
    sectors = 10
    d_verts = []
    
    for r_i in range(rings + 1):
        v_t = r_i / rings
        
        if v_t < 0.6:
            sub_t = v_t / 0.6
            z_loc = -depth * (1.0 - sub_t)
            r_loc = r * (0.3 + 0.7 * math.sin(sub_t * math.pi / 2.0))
        else:
            sub_t = (v_t - 0.6) / 0.4
            z_loc = (r * 0.6) * math.sin((1.0 - sub_t) * math.pi / 2.0)
            r_loc = r * math.cos(sub_t * math.pi / 2.0)
            
        ring_vlist = []
        if r_i == rings:
            p_local = Vector((0, 0, r * 0.6))
            p_world = center_pos + rot_mat @ p_local
            v_obj = bm.verts.new(p_world)
            ring_vlist.append(v_obj)
        else:
            for s_i in range(sectors):
                angle = s_i * (2.0 * math.pi / sectors)
                hex_mod = 1.0 + 0.04 * math.cos(6 * angle)
                x_loc = r_loc * math.cos(angle) * hex_mod
                y_loc = r_loc * math.sin(angle) * hex_mod
                
                p_local = Vector((x_loc, y_loc, z_loc))
                p_world = center_pos + rot_mat @ p_local
                v_obj = bm.verts.new(p_world)
                ring_vlist.append(v_obj)
        d_verts.append(ring_vlist)
        
    for r_i in range(rings):
        if r_i == rings - 1:
            apex_vert = d_verts[rings][0]
            curr_ring = d_verts[r_i]
            for s_i in range(sectors):
                s_next = (s_i + 1) % sectors
                face = bm.faces.new([curr_ring[s_i], curr_ring[s_next], apex_vert])
                face.material_index = drupelet_mat_idx
                face.smooth = True
        else:
            curr_ring = d_verts[r_i]
            next_ring = d_verts[r_i + 1]
            for s_i in range(sectors):
                s_next = (s_i + 1) % sectors
                face = bm.faces.new([curr_ring[s_i], curr_ring[s_next], next_ring[s_next], next_ring[s_i]])
                face.material_index = drupelet_mat_idx
                face.smooth = True

    # Style hair at apex of each drupelet
    apex_world = center_pos + rot_mat @ Vector((0, 0, r * 0.6))
    hair_len = random.uniform(0.18, 0.30)
    curl_angle = random.uniform(0, 2 * math.pi)
    curl_dir = rot_mat @ Vector((math.cos(curl_angle), math.sin(curl_angle), 0.5)).normalized()
    
    h_segs = 4
    h_prev_ring = []
    hair_base_r = 0.007 * scale_factor
    
    for h_i in range(h_segs + 1):
        ht = h_i / h_segs
        h_r = hair_base_r * (1.0 - ht * 0.6)
        h_pos = apex_world + (up * ht * hair_len) + (curl_dir * (ht ** 1.5) * hair_len * 0.35)
        
        h_ring = []
        for ha in range(3):
            hang = ha * (2.0 * math.pi / 3.0)
            offset = rot_mat @ Vector((h_r * math.cos(hang), h_r * math.sin(hang), 0))
            hv = bm.verts.new(h_pos + offset)
            h_ring.append(hv)
            
        if h_prev_ring:
            for ha in range(3):
                ha_next = (ha + 1) % 3
                h_face = bm.faces.new([h_prev_ring[ha], h_prev_ring[ha_next], h_ring[ha_next], h_ring[ha]])
                h_face.material_index = hair_mat_idx
                h_face.smooth = True
        h_prev_ring = h_ring
        
    h_tip = bm.faces.new(h_prev_ring)
    h_tip.material_index = hair_mat_idx

def add_inter_drupelet_hairs(bm, drupelet_positions, hair_mat_idx):
    num_extra_hairs = int(len(drupelet_positions) * 0.7)
    for _ in range(num_extra_hairs):
        idx = random.randint(0, len(drupelet_positions) - 1)
        p, n, _ = drupelet_positions[idx]
        
        gap_pos = p + Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), random.uniform(-0.04, 0.04)))
        out_norm = (n + Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), random.uniform(-0.1, 0.1)))).normalized()
        
        hair_len = random.uniform(0.12, 0.22)
        curl_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.5, 0.5))).normalized()
        
        h_segs = 3
        h_prev_ring = []
        hair_r = 0.005
        
        for h_i in range(h_segs + 1):
            ht = h_i / h_segs
            h_pos = gap_pos + (out_norm * ht * hair_len) + (curl_dir * (ht ** 2) * hair_len * 0.3)
            
            h_ring = []
            for ha in range(3):
                hang = ha * (2.0 * math.pi / 3.0)
                offset = Vector((hair_r * math.cos(hang), hair_r * math.sin(hang), 0))
                v = bm.verts.new(h_pos + offset)
                h_ring.append(v)
                
            if h_prev_ring:
                for ha in range(3):
                    ha_next = (ha + 1) % 3
                    f = bm.faces.new([h_prev_ring[ha], h_prev_ring[ha_next], h_ring[ha_next], h_ring[ha]])
                    f.material_index = hair_mat_idx
                    f.smooth = True
            h_prev_ring = h_ring
            
        f_cap = bm.faces.new(h_prev_ring)
        f_cap.material_index = hair_mat_idx

def add_inner_core(bm, z_min, z_max, drupelet_mat_idx):
    core_bm = bmesh.new()
    bmesh.ops.create_uvsphere(core_bm, u_segments=12, v_segments=10, radius=0.65)
    
    h = z_max - z_min
    center_z = (z_max + z_min) / 2.0
    for v in core_bm.verts:
        v.co.z = center_z + v.co.z * (h / 2.0 * 0.85)
        v.co.x *= 0.75
        v.co.y *= 0.75
        
    vert_map = {}
    for v in core_bm.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in core_bm.faces:
        new_face = bm.faces.new([vert_map[v] for v in f.verts])
        new_face.material_index = drupelet_mat_idx
        new_face.smooth = True
    core_bm.free()

def add_stem_and_calyx(bm, top_z, stem_mat_idx):
    rec_center = Vector((0, 0, top_z - 0.05))
    num_sepals = 5
    
    # 1. Sepals
    for i in range(num_sepals):
        angle = i * (2.0 * math.pi / num_sepals) + 0.2
        sepal_dir = Vector((math.cos(angle), math.sin(angle), 0))
        
        sepal_length = 0.72
        sepal_width = 0.22
        sepal_steps = 6
        prev_verts = None
        
        for s in range(sepal_steps + 1):
            st = s / sepal_steps
            w = sepal_width * math.sin((1.0 - (st ** 0.7)) * math.pi / 2.0) if st < 1.0 else 0.0
            
            r_dist = st * sepal_length
            z_drop = -0.25 * (st ** 1.5) if st > 0.2 else 0.04 * st
            curr_center = rec_center + sepal_dir * r_dist + Vector((0, 0, z_drop))
            
            perp = Vector((-sepal_dir.y, sepal_dir.x, 0)).normalized()
            
            if st == 1.0:
                tip_v = bm.verts.new(curr_center)
                p_left, p_mid, p_right = prev_verts
                f1 = bm.faces.new([p_left, p_mid, tip_v])
                f2 = bm.faces.new([p_mid, p_right, tip_v])
                f1.material_index = stem_mat_idx
                f2.material_index = stem_mat_idx
                f1.smooth = True
                f2.smooth = True
            else:
                midrib_z = 0.03 * math.sin(st * math.pi)
                v_left = bm.verts.new(curr_center + perp * (w / 2.0))
                v_right = bm.verts.new(curr_center - perp * (w / 2.0))
                v_mid = bm.verts.new(curr_center + Vector((0, 0, midrib_z)))
                
                if prev_verts is not None:
                    p_left, p_mid, p_right = prev_verts
                    f1 = bm.faces.new([p_left, p_mid, v_mid, v_left])
                    f2 = bm.faces.new([p_mid, p_right, v_right, v_mid])
                    f1.material_index = stem_mat_idx
                    f2.material_index = stem_mat_idx
                    f1.smooth = True
                    f2.smooth = True
                prev_verts = (v_left, v_mid, v_right)
                
    # 2. Curved Stem Cylinder
    stem_segments = 14
    sides = 10
    stem_prev_ring = []
    
    for s in range(stem_segments + 1):
        st = s / stem_segments
        z_pos = top_z - 0.05 + st * 1.25
        x_pos = 0.15 * (st ** 1.5)
        y_pos = 0.09 * math.sin(st * math.pi)
        
        center = Vector((x_pos, y_pos, z_pos))
        r_stem = 0.13 * (1.0 - 0.28 * st) if st > 0 else 0.15
        
        ring_v = []
        for a in range(sides):
            ang = a * (2.0 * math.pi / sides)
            r_mod = r_stem * (1.0 + 0.04 * math.cos(4 * ang))
            vx = center.x + r_mod * math.cos(ang)
            vy = center.y + r_mod * math.sin(ang)
            vz = center.z
            v = bm.verts.new((vx, vy, vz))
            ring_v.append(v)
            
        if stem_prev_ring:
            for a in range(sides):
                a_next = (a + 1) % sides
                f = bm.faces.new([stem_prev_ring[a], stem_prev_ring[a_next], ring_v[a_next], ring_v[a]])
                f.material_index = stem_mat_idx
                f.smooth = True
        stem_prev_ring = ring_v
        
    f_stem_top = bm.faces.new(stem_prev_ring)
    f_stem_top.material_index = stem_mat_idx

def generate_blackberry():
    random.seed(42)
    clear_scene()
    
    mat_berry, mat_stem, mat_hair = create_materials()
    
    bm = bmesh.new()
    
    # Calculate drupelet ring distribution
    num_layers = 15
    z_min = -1.15
    z_max = 0.95
    height = z_max - z_min
    R_max = 1.0
    
    drupelet_positions = []
    
    for i in range(num_layers):
        t = i / (num_layers - 1)
        z = z_min + t * height
        z_norm = (z - (z_min + z_max) / 2.0) / (height / 2.0)
        
        r_factor = get_berry_profile(z_norm)
        r_curr = R_max * r_factor
        
        if r_curr < 0.12:
            if z_norm < 0:
                drupelet_positions.append((Vector((0, 0, z)), Vector((0, 0, -1)), 0.85))
            continue
        
        circumference = 2.0 * math.pi * r_curr
        n_in_ring = max(3, int(round(circumference / 0.31)))
        phase = (i % 2) * (math.pi / n_in_ring) + random.uniform(-0.02, 0.02)
        
        for j in range(n_in_ring):
            angle = j * (2.0 * math.pi / n_in_ring) + phase
            r_jitter = r_curr * random.uniform(0.97, 1.03)
            z_jitter = z + random.uniform(-0.025, 0.025)
            
            x = r_jitter * math.cos(angle)
            y = r_jitter * math.sin(angle)
            pos = Vector((x, y, z_jitter))
            
            norm_xy = Vector((x, y, 0)).normalized()
            dz = 0.4 * z_norm
            norm = Vector((norm_xy.x * (1.0 - abs(dz)), norm_xy.y * (1.0 - abs(dz)), dz)).normalized()
            
            scale_val = random.uniform(0.88, 1.08)
            drupelet_positions.append((pos, norm, scale_val))

    # Add core inside to block interior light
    add_inner_core(bm, z_min, z_max, 0)

    # Build drupelets & apex styles
    for pos, norm, scale_val in drupelet_positions:
        add_drupelet_to_bmesh(bm, pos, norm, scale_val, 0, 2)
        
    # Build inter-drupelet hairs
    add_inter_drupelet_hairs(bm, drupelet_positions, 2)
    
    # Build stem & calyx
    add_stem_and_calyx(bm, z_max, 1)

    # Finalize Mesh Object
    mesh_data = bpy.data.meshes.new("Blackberry_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()
    
    berry_obj = bpy.data.objects.new("Blackberry", mesh_data)
    bpy.context.collection.objects.link(berry_obj)
    
    # Assign material slots
    berry_obj.data.materials.append(mat_berry) # Slot 0
    berry_obj.data.materials.append(mat_stem)  # Slot 1
    berry_obj.data.materials.append(mat_hair)  # Slot 2

    # Center object origin cleanly
    bpy.context.view_layer.objects.active = berry_obj
    berry_obj.select_set(True)

generate_blackberry()