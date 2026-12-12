import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def create_drupelet_material():
    mat = bpy.data.materials.new(name="Drupelet_Material")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.008, 0.002, 0.012, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.05
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.18
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.18
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.15, 0.005, 0.03, 1.0)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.5
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.75
    return mat

def create_stem_material():
    mat = bpy.data.materials.new(name="Stem_Material")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.10, 0.18, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.40
    return mat

def create_hair_material():
    mat = bpy.data.materials.new(name="Hair_Material")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.35, 0.28, 0.15, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
    return mat

def add_hair(bm, root_pos, direction, length=0.14, radius_base=0.010, mat_idx=2):
    """Generates a visible fine pistil/style remnant hair structure directly into bmesh."""
    steps = 4
    seg_verts_count = 5
    
    dir_norm = direction.normalized()
    up = Vector((0, 0, 1))
    if abs(dir_norm.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    side = dir_norm.cross(up).normalized()
    up_frame = side.cross(dir_norm).normalized()

    curl_angle = random.uniform(0, 2 * math.pi)
    curl_dir = (side * math.cos(curl_angle) + up_frame * math.sin(curl_angle)) * 0.45

    pts = []
    curr_p = root_pos.copy()
    curr_d = dir_norm.copy()
    step_len = length / steps

    for s in range(steps + 1):
        pts.append(curr_p.copy())
        t = s / steps
        curr_d = (curr_d + curl_dir * (t ** 1.2)).normalized()
        curr_p += curr_d * step_len

    rings = []
    for s, p in enumerate(pts):
        t = s / steps
        r = max(0.002, radius_base * (1.0 - 0.82 * t))
        ring = []
        for i in range(seg_verts_count):
            ang = i * (2 * math.pi / seg_verts_count)
            offset = side * (math.cos(ang) * r) + up_frame * (math.sin(ang) * r)
            v = bm.verts.new(p + offset)
            ring.append(v)
        rings.append(ring)

    for s in range(steps):
        for i in range(seg_verts_count):
            i_next = (i + 1) % seg_verts_count
            v1 = rings[s][i]
            v2 = rings[s][i_next]
            v3 = rings[s+1][i_next]
            v4 = rings[s+1][i]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx
            f.smooth = True

    f_tip = bm.faces.new(rings[-1][::-1])
    f_tip.material_index = mat_idx
    f_tip.smooth = True

def build_receptacle_core(bm, z_min=-1.05, z_max=0.65, mat_idx=1):
    """Creates a solid internal receptacle core ensuring zero floating drupelets."""
    rings = 12
    segments = 14
    core_verts = []
    
    for r_i in range(rings):
        t = r_i / (rings - 1)
        z = z_min + t * (z_max - z_min)
        
        if t < 0.2:
            rad = 0.20 * ((t / 0.2) ** 0.5)
        elif t < 0.8:
            rad = 0.28 + 0.05 * math.sin((t - 0.2) / 0.6 * math.pi)
        else:
            rad = 0.33 * (1.0 - (t - 0.8) / 0.2 * 0.4)
            
        ring = []
        for s_i in range(segments):
            ang = s_i * (2 * math.pi / segments)
            vx = rad * math.cos(ang)
            vy = rad * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, z)))
        core_verts.append(ring)
        
    for r_i in range(rings - 1):
        for s_i in range(segments):
            s_next = (s_i + 1) % segments
            v1 = core_verts[r_i][s_i]
            v2 = core_verts[r_i][s_next]
            v3 = core_verts[r_i+1][s_next]
            v4 = core_verts[r_i+1][s_i]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx
            f.smooth = True

def build_drupelets(bm, N=175, mat_idx=0):
    """Constructs tightly clustered drupelets with pistils and inter-drupelet hair spicules."""
    random.seed(42)
    
    z_min = -1.15
    z_max = 0.62
    total_h = z_max - z_min
    golden_angle = 2.3999632297286533
    
    drupelet_centers = []
    
    for i in range(N):
        t = i / (N - 1)
        z = z_min + t * total_h
        
        if t < 0.25:
            rel_t = t / 0.25
            r_env = 0.58 * (math.sin(rel_t * math.pi / 2) ** 0.65)
        elif t <= 0.75:
            rel_t = (t - 0.25) / 0.50
            r_env = 0.58 + 0.07 * math.sin(rel_t * math.pi)
        else:
            rel_t = (t - 0.75) / 0.25
            r_env = 0.58 * math.cos(rel_t * math.pi * 0.44)
            
        r_env = max(0.15, r_env)
        angle = i * golden_angle
        
        x = r_env * math.cos(angle)
        y = r_env * math.sin(angle)
        pos = Vector((x, y, z))
        
        dt = 0.005
        t2 = min(1.0, max(0.0, t + dt))
        if t2 < 0.25:
            r_env2 = 0.58 * (math.sin((t2/0.25) * math.pi / 2) ** 0.65)
        elif t2 <= 0.75:
            r_env2 = 0.58 + 0.07 * math.sin(((t2-0.25)/0.50) * math.pi)
        else:
            r_env2 = 0.58 * math.cos(((t2-0.75)/0.25) * math.pi * 0.44)
            
        drdz = (r_env2 - r_env) / (dt * total_h)
        rad_vec = Vector((x, y, 0)).normalized() if (x*x + y*y) > 1e-5 else Vector((1, 0, 0))
        normal = (rad_vec - Vector((0, 0, drdz))).normalized()
        
        drupelet_centers.append((pos, normal))
        
        res = bmesh.ops.create_uvsphere(
            bm,
            u_segments=12,
            v_segments=8,
            radius=1.0
        )
        d_verts = res["verts"]
        
        r_scale = 0.185 + 0.02 * math.sin(t * math.pi)
        sx = r_scale * random.uniform(0.96, 1.04)
        sy = r_scale * random.uniform(0.96, 1.04)
        sz = r_scale * random.uniform(1.10, 1.20)
        
        rot = Vector((0, 0, 1)).rotation_difference(normal)
        spin = Quaternion(normal, random.uniform(0, 2 * math.pi))
        total_rot = spin @ rot
        rot_mat = total_rot.to_matrix().to_4x4()
        
        for v in d_verts:
            co = v.co.copy()
            if co.z > 0.4:
                dimple = (co.z - 0.4) / 0.6
                co.z -= 0.12 * (dimple ** 2)
            co.x *= sx
            co.y *= sy
            co.z *= sz
            v.co = pos + (rot_mat @ co)

        sphere_faces = set()
        for v in d_verts:
            for f in v.link_faces:
                sphere_faces.add(f)
        for f in sphere_faces:
            f.material_index = mat_idx
            f.smooth = True

        # Style / hair remnant on outer tip of each drupelet
        hair_root = pos + normal * (sz * 0.88)
        hair_dir = (normal + Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), random.uniform(-0.15, 0.15)))).normalized()
        add_hair(bm, hair_root, hair_dir, length=random.uniform(0.12, 0.20), radius_base=random.uniform(0.009, 0.013), mat_idx=2)
            
    # Additional hairs in inter-drupelet crevices
    for i in range(len(drupelet_centers) - 1):
        if random.random() < 0.65:
            p1, n1 = drupelet_centers[i]
            p2, n2 = drupelet_centers[i+1]
            if (p1 - p2).length < 0.38:
                mid_p = (p1 + p2) * 0.5
                mid_n = (n1 + n2).normalized()
                hair_root = mid_p + mid_n * 0.08
                add_hair(bm, hair_root, mid_n, length=random.uniform(0.10, 0.18), radius_base=random.uniform(0.007, 0.011), mat_idx=2)

def build_calyx(bm, z_center=0.60, num_sepals=6, mat_idx=1):
    """Creates a prominent 3D star-shaped calyx with volumetric leaf sepals around stem base."""
    random.seed(101)
    
    for s in range(num_sepals):
        angle = s * (2 * math.pi / num_sepals) + random.uniform(-0.05, 0.05)
        sepal_len = random.uniform(0.50, 0.65)
        thickness = 0.028
        
        rows = 7
        cols = 5
        
        top_verts = []
        bot_verts = []
        
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        dir_radial = Vector((cos_a, sin_a, 0))
        dir_tan = Vector((-sin_a, cos_a, 0))
        
        for r_i in range(rows):
            row_t = r_i / (rows - 1)
            dist = 0.10 + row_t * sepal_len
            
            # Curve sepal outwards over top drupelets, with curling tip
            z_offset = z_center - (row_t ** 1.3) * 0.22 + math.sin(row_t * math.pi) * 0.06
            if row_t > 0.65:
                z_offset += ((row_t - 0.65) ** 1.2) * 0.25
                
            w = 0.22 * math.sin((row_t ** 0.75) * math.pi) if row_t > 0 else 0.06
            w = max(0.01, w)
            
            top_row = []
            bot_row = []
            for c_i in range(cols):
                col_t = (c_i / (cols - 1)) - 0.5
                c_arch = (0.25 - col_t**2) * 0.05
                th = thickness * (1.0 - 0.6 * row_t)
                
                pos_center = dir_radial * dist + Vector((0, 0, z_offset))
                pos = pos_center + dir_tan * (col_t * w)
                
                v_top = bm.verts.new(pos + Vector((0, 0, c_arch + th * 0.5)))
                v_bot = bm.verts.new(pos + Vector((0, 0, c_arch - th * 0.5)))
                top_row.append(v_top)
                bot_row.append(v_bot)
            top_verts.append(top_row)
            bot_verts.append(bot_row)
            
        for r_i in range(rows - 1):
            for c_i in range(cols - 1):
                f_top = bm.faces.new([
                    top_verts[r_i][c_i],
                    top_verts[r_i][c_i+1],
                    top_verts[r_i+1][c_i+1],
                    top_verts[r_i+1][c_i]
                ])
                f_top.material_index = mat_idx
                f_top.smooth = True
                
                f_bot = bm.faces.new([
                    bot_verts[r_i][c_i],
                    bot_verts[r_i+1][c_i],
                    bot_verts[r_i+1][c_i+1],
                    bot_verts[r_i][c_i+1]
                ])
                f_bot.material_index = mat_idx
                f_bot.smooth = True
                
        for r_i in range(rows - 1):
            f_l = bm.faces.new([
                top_verts[r_i][0],
                top_verts[r_i+1][0],
                bot_verts[r_i+1][0],
                bot_verts[r_i][0]
            ])
            f_l.material_index = mat_idx
            f_l.smooth = True
            
            f_r = bm.faces.new([
                top_verts[r_i][-1],
                bot_verts[r_i][-1],
                bot_verts[r_i+1][-1],
                top_verts[r_i+1][-1]
            ])
            f_r.material_index = mat_idx
            f_r.smooth = True
            
        for c_i in range(cols - 1):
            f_tip = bm.faces.new([
                top_verts[-1][c_i],
                top_verts[-1][c_i+1],
                bot_verts[-1][c_i+1],
                bot_verts[-1][c_i]
            ])
            f_tip.material_index = mat_idx
            f_tip.smooth = True

def build_stem(bm, z_start=0.58, stem_height=1.25, mat_idx=1):
    """Creates a curved pale green stem with a flared attachment base."""
    stem_steps = 18
    seg_count = 12
    stem_rings = []
    
    curve_dir_x = random.uniform(-0.15, 0.15)
    curve_dir_y = random.uniform(-0.15, 0.15)
    
    for st in range(stem_steps):
        t = st / (stem_steps - 1)
        z = z_start + t * stem_height
        
        cx = (t ** 1.4) * curve_dir_x
        cy = (t ** 1.4) * curve_dir_y
        
        if t < 0.12:
            rel = t / 0.12
            rad = 0.22 * (1.0 - rel) + 0.085 * rel
        else:
            rel = (t - 0.12) / 0.88
            rad = 0.085 * (1.0 - 0.30 * rel)
            
        ring = []
        for sg in range(seg_count):
            ang = sg * (2 * math.pi / seg_count)
            ridge = 1.0 + 0.04 * math.sin(sg * 4) + random.uniform(-0.01, 0.01)
            vx = cx + math.cos(ang) * rad * ridge
            vy = cy + math.sin(ang) * rad * ridge
            ring.append(bm.verts.new((vx, vy, z)))
        stem_rings.append(ring)

    for st in range(stem_steps - 1):
        for sg in range(seg_count):
            sg_next = (sg + 1) % seg_count
            v1 = stem_rings[st][sg]
            v2 = stem_rings[st][sg_next]
            v3 = stem_rings[st+1][sg_next]
            v4 = stem_rings[st+1][sg]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx
            f.smooth = True

    top_cap = bm.faces.new(stem_rings[-1])
    top_cap.material_index = mat_idx
    top_cap.smooth = True

def generate_blackberry():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    mat_drupelet = create_drupelet_material()
    mat_stem = create_stem_material()
    mat_hair = create_hair_material()

    main_mesh = bpy.data.meshes.new("Blackberry_Geometry")
    main_object = bpy.data.objects.new("Blackberry", main_mesh)
    bpy.context.collection.objects.link(main_object)

    main_object.data.materials.append(mat_drupelet)
    main_object.data.materials.append(mat_stem)
    main_object.data.materials.append(mat_hair)

    bm = bmesh.new()

    build_receptacle_core(bm, mat_idx=1)
    build_drupelets(bm, N=175, mat_idx=0)
    build_calyx(bm, z_center=0.60, num_sepals=6, mat_idx=1)
    build_stem(bm, z_start=0.58, stem_height=1.25, mat_idx=1)

    bm.to_mesh(main_mesh)
    bm.free()

    subd = main_object.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

generate_blackberry()
