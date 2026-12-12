import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing objects and data blocks from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for tex in list(bpy.data.textures):
        bpy.data.textures.remove(tex)

def generate_tine_tube(bm, root_pos, direction, w_dir, n_dir, length, base_radius, will_fork=False, seed=0):
    """Generates a tapering finger-like tine cylinder that can optionally fork into secondary prongs."""
    random.seed(seed)
    nu_tine = 10
    nv_tine = 8
    
    t_dir = direction.normalized()
    u_dir = w_dir - t_dir * w_dir.dot(t_dir)
    if u_dir.length < 1e-4:
        u_dir = Vector((1, 0, 0)) - t_dir * t_dir.x
    u_dir.normalize()
    v_dir = t_dir.cross(u_dir).normalized()
    
    tine_rings = []
    fork_u = 0.65 if will_fork else 1.0
    
    for i in range(nu_tine):
        u = i / (nu_tine - 1)
        if u > fork_u:
            break
            
        curve_offset = 0.04 * math.sin(u * math.pi) * u_dir + 0.03 * (u ** 1.5) * v_dir
        curr_pos = root_pos + t_dir * (u * length) + curve_offset
        
        r_u = base_radius * (1.0 - 0.72 * u)
        rx = r_u * random.uniform(1.1, 1.3)
        ry = r_u * random.uniform(0.7, 0.9)
        
        ring_verts = []
        for j in range(nv_tine):
            phi = 2.0 * math.pi * j / nv_tine
            cp, sp = math.cos(phi), math.sin(phi)
            vert_pos = curr_pos + u_dir * (cp * rx) + v_dir * (sp * ry)
            ring_verts.append(bm.verts.new(vert_pos))
            
        tine_rings.append((ring_verts, curr_pos))
        
    for i in range(len(tine_rings) - 1):
        r1 = tine_rings[i][0]
        r2 = tine_rings[i+1][0]
        for j in range(nv_tine):
            j_next = (j + 1) % nv_tine
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    r0 = tine_rings[0][0]
    v_bot = bm.verts.new(tine_rings[0][1])
    for j in range(nv_tine):
        j_next = (j + 1) % nv_tine
        bm.faces.new((r0[j_next], r0[j], v_bot))
        
    if not will_fork:
        rt = tine_rings[-1][0]
        v_tip = bm.verts.new(tine_rings[-1][1] + t_dir * 0.02)
        for j in range(nv_tine):
            j_next = (j + 1) % nv_tine
            bm.faces.new((rt[j], rt[j_next], v_tip))
    else:
        fork_pos = tine_rings[-1][1]
        sub_len = length * (1.0 - fork_u) * 1.25
        sub_rad = base_radius * (1.0 - 0.72 * fork_u) * 0.8
        
        dir1 = (t_dir + u_dir * 0.38 + v_dir * 0.12).normalized()
        dir2 = (t_dir - u_dir * 0.38 - v_dir * 0.12).normalized()
        
        generate_tine_tube(bm, fork_pos, dir1, u_dir, v_dir, sub_len, sub_rad, will_fork=False, seed=seed+101)
        generate_tine_tube(bm, fork_pos, dir2, u_dir, v_dir, sub_len, sub_rad, will_fork=False, seed=seed+202)

def create_palmate_branch(name, base_angle, tilt_angle, length=3.0, max_width=2.0, max_thickness=0.16, n_tines=5, seed=0):
    """
    Generates a horizontally spreading, flattened palmate elkhorn blade that splits
    into multiple distinct finger-like tines and irregular antler points.
    """
    random.seed(seed)
    bm = bmesh.new()
    
    rad_dir = Vector((math.cos(base_angle), math.sin(base_angle), 0.0))
    tang_dir = Vector((-math.sin(base_angle), math.cos(base_angle), 0.0))
    
    r_start = 0.25 + 0.1 * random.random()
    base_pos = Vector((r_start * rad_dir.x, r_start * rad_dir.y, 0.08))
    
    nu_palm = 18
    nv = 18
    palm_rings = []
    
    cos_t = math.cos(tilt_angle)
    sin_t = math.sin(tilt_angle)
    growth_dir = Vector((rad_dir.x * cos_t, rad_dir.y * cos_t, sin_t)).normalized()
    n_dir_base = Vector((-rad_dir.x * sin_t, -rad_dir.y * sin_t, cos_t)).normalized()
    w_dir_base = tang_dir.copy()
    
    for i in range(nu_palm):
        u = (i / (nu_palm - 1)) * 0.55
        
        outward = u * length * 1.1 * cos_t
        upward = u * length * 1.1 * sin_t + 0.08 * math.sin(u * math.pi)
        side = 0.05 * math.sin(u * math.pi * 2 + seed)
        
        center_pos = base_pos + rad_dir * outward + tang_dir * side + Vector((0, 0, upward))
        
        w_dir = w_dir_base.copy()
        n_dir = n_dir_base.copy()
        
        rel_u = u / 0.55
        w_u = 0.35 + (max_width - 0.35) * (rel_u ** 1.2)
        th_u = max_thickness * (1.3 - 0.5 * rel_u)
        
        ring_verts = []
        for j in range(nv):
            phi = 2.0 * math.pi * j / nv
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)
            
            x_val = cos_p * (w_u * 0.5)
            y_val = sin_p * (th_u * 0.5)
            z_cup = 0.08 * (1.0 - (cos_p ** 2)) * w_u * rel_u
            
            vert_pos = center_pos + w_dir * x_val + n_dir * (y_val + z_cup)
            ring_verts.append(bm.verts.new(vert_pos))
            
        palm_rings.append((ring_verts, center_pos, w_dir, n_dir, w_u, th_u))
        
    for i in range(nu_palm - 1):
        r1 = palm_rings[i][0]
        r2 = palm_rings[i+1][0]
        for j in range(nv):
            j_next = (j + 1) % nv
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    r0 = palm_rings[0][0]
    v_bot = bm.verts.new(palm_rings[0][1])
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((r0[j_next], r0[j], v_bot))
        
    r_top = palm_rings[-1][0]
    top_center_pos = palm_rings[-1][1]
    top_w_dir = palm_rings[-1][2]
    top_n_dir = palm_rings[-1][3]
    top_width = palm_rings[-1][4]
    
    v_top_palm = bm.verts.new(top_center_pos)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((r_top[j], r_top[j_next], v_top_palm))
        
    tine_offsets = []
    if n_tines <= 1:
        tine_offsets = [0.0]
    else:
        for k in range(n_tines):
            frac = k / (n_tines - 1)
            jitter = (random.random() - 0.5) * 0.08
            pos_x = (-0.42 + 0.84 * frac + jitter) * top_width
            tine_offsets.append(pos_x)
            
    for k, offset_x in enumerate(tine_offsets):
        tine_root = top_center_pos + top_w_dir * offset_x
        
        fan_angle = (offset_x / (top_width * 0.5 + 1e-4)) * 0.35
        tine_dir = (growth_dir + top_w_dir * math.sin(fan_angle) + top_n_dir * (0.1 + 0.1 * random.random())).normalized()
        
        tine_len = length * random.uniform(0.38, 0.58)
        tine_base_r = max_thickness * random.uniform(0.65, 0.85)
        
        will_fork = (random.random() < 0.45) and (k > 0 and k < n_tines - 1)
        
        generate_tine_tube(bm, tine_root, tine_dir, top_w_dir, top_n_dir, tine_len, tine_base_r, will_fork=will_fork, seed=seed+k*17)
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def create_encrusting_base(name="CoralBase", radius=1.1, height=0.22):
    """Generates a low-profile encrusting basal mass that ties the branches to the origin base."""
    bm = bmesh.new()
    
    n_rings = 7
    n_seg = 24
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.8))
        curr_rad = radius * (0.2 + 0.8 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.08 * math.sin(5.0 * angle + r * 0.5)
            x = math.cos(angle) * curr_rad * r_noise
            y = math.sin(angle) * curr_rad * r_noise
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    top_center = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][s_next], top_center))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def add_corallite_tubes(bm, density=0.15):
    """Scatters tubular corallite cups over outer face normals for authentic rough coral texture."""
    random.seed(42)
    
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.6 and f.calc_area() > 0.0001]
    num_to_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_to_sample, len(candidate_faces)))
    
    tube_data = [(f.calc_center_median(), f.normal.normalized()) for f in selected_faces]
    
    c_r_base = 0.014
    c_r_top = 0.009
    c_height = 0.024
    n_sides = 6
    
    for center, normal in tube_data:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
            
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
        dir_vec = (normal + Vector((0, 0, 0.2))).normalized()
        rot_mat = Matrix((tangent, bitangent, dir_vec)).transposed()
        scale = random.uniform(0.75, 1.25)
        
        base_verts = []
        top_verts = []
        inner_verts = []
        
        for i in range(n_sides):
            ang = 2.0 * math.pi * i / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            
            p_base = center + rot_mat @ Vector((ca * c_r_base * scale, sa * c_r_base * scale, 0))
            p_top = center + rot_mat @ Vector((ca * c_r_top * scale, sa * c_r_top * scale, c_height * scale))
            p_inner = center + rot_mat @ Vector((ca * c_r_top * 0.5 * scale, sa * c_r_top * 0.5 * scale, c_height * 0.4 * scale))
            
            base_verts.append(bm.verts.new(p_base))
            top_verts.append(bm.verts.new(p_top))
            inner_verts.append(bm.verts.new(p_inner))
            
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((base_verts[i], base_verts[i_next], top_verts[i_next], top_verts[i]))
            bm.faces.new((top_verts[i], top_verts[i_next], inner_verts[i_next], inner_verts[i]))
            
        v_in_bot = bm.verts.new(center + rot_mat @ Vector((0, 0, c_height * 0.2 * scale)))
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((inner_verts[i_next], inner_verts[i], v_in_bot))

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    base_obj = create_encrusting_base("CoralBase", radius=1.1, height=0.22)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # Horizontal/diagonal radial fan layout creating the wide iconic Elkhorn antler silhouette
    branch_configs = [
        {"angle": math.radians(0),   "tilt": math.radians(22), "length": 3.2, "max_width": 2.2, "n_tines": 5, "seed": 10},
        {"angle": math.radians(55),  "tilt": math.radians(30), "length": 3.5, "max_width": 2.4, "n_tines": 6, "seed": 25},
        {"angle": math.radians(115), "tilt": math.radians(24), "length": 3.0, "max_width": 2.0, "n_tines": 4, "seed": 40},
        {"angle": math.radians(175), "tilt": math.radians(34), "length": 3.4, "max_width": 2.3, "n_tines": 5, "seed": 55},
        {"angle": math.radians(235), "tilt": math.radians(20), "length": 3.1, "max_width": 2.1, "n_tines": 5, "seed": 70},
        {"angle": math.radians(295), "tilt": math.radians(28), "length": 3.3, "max_width": 2.2, "n_tines": 6, "seed": 85},
        
        # Overlapping interior shelf blades
        {"angle": math.radians(30),  "tilt": math.radians(42), "length": 2.2, "max_width": 1.4, "n_tines": 3, "seed": 100},
        {"angle": math.radians(200), "tilt": math.radians(48), "length": 2.4, "max_width": 1.5, "n_tines": 4, "seed": 115},
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_palmate_branch(
            name=f"PalmateBranch_{idx}",
            base_angle=cfg["angle"],
            tilt_angle=cfg["tilt"],
            length=cfg["length"],
            max_width=cfg["max_width"],
            max_thickness=0.15,
            n_tines=cfg["n_tines"],
            seed=cfg["seed"]
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_tubes(bm, density=0.15)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.025
    disp_tex.contrast = 1.2
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.014
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
