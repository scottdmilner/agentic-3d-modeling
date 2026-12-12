import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing objects, meshes, materials, and textures from the scene."""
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

def create_encrusting_base(radius=1.85, height=0.42, n_seg=40):
    """Creates an organic, flat-bottomed encrusting base plateau resting on Z=0."""
    bm = bmesh.new()
    
    n_rings = 12
    rings = []
    
    for r in range(n_rings):
        v = r / (n_rings - 1)
        z = height * (1.0 - (v ** 1.8))
        curr_r = radius * (0.28 + 0.72 * (v ** 0.65))
        
        ring = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.12 * math.sin(5.0 * angle) + 0.07 * math.cos(3.0 * angle + r * 0.4)
            x = math.cos(angle) * curr_r * r_noise
            y = math.sin(angle) * curr_r * r_noise
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[sn], r2[sn], r2[s]))
            
    top_v = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][sn], top_v))
        
    bot_v = bm.verts.new((0, 0, 0))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((rings[-1][sn], rings[-1][s], bot_v))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("CoralBase")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("CoralBase", mesh)

def create_palmate_branch(name, start_pos, azimuth, tilt, roll, length=3.0, max_width=1.4, n_tines=6, seed=0):
    """Generates a broad, flattened palmate elkhorn blade that fans outward diagonally and branches into finger-like tines."""
    random.seed(seed)
    bm = bmesh.new()
    
    # Orientation math
    rad_az = math.radians(azimuth)
    rad_tilt = math.radians(tilt)
    rad_roll = math.radians(roll)
    
    growth_dir = Vector((
        math.sin(rad_tilt) * math.cos(rad_az),
        math.sin(rad_tilt) * math.sin(rad_az),
        math.cos(rad_tilt)
    )).normalized()
    
    ref_up = Vector((0, 0, 1))
    if abs(growth_dir.dot(ref_up)) > 0.92:
        ref_up = Vector((0, 1, 0))
        
    w_dir_0 = growth_dir.cross(ref_up).normalized()
    t_dir_0 = growth_dir.cross(w_dir_0).normalized()
    
    rot_mat = Matrix.Rotation(rad_roll, 3, growth_dir)
    x_dir = (rot_mat @ w_dir_0).normalized()  # Width axis
    y_dir = (rot_mat @ t_dir_0).normalized()  # Thickness axis
    
    nu = 24
    nv = 20
    
    rings = []
    spine_positions = []
    spine_widths = []
    spine_thicks = []
    
    # 1. Loft main flattened blade trunk
    blade_length = length * 0.72
    for i in range(nu):
        u = i / (nu - 1)
        
        # Organic sweeping curve along path
        curve_offset = (
            x_dir * (0.08 * length * math.sin(u * math.pi * 1.1)) +
            y_dir * (0.05 * length * (u ** 1.6))
        )
        pos = start_pos + growth_dir * (u * blade_length) + curve_offset
        spine_positions.append(pos)
        
        # Profile width & thickness progression
        if u < 0.20:
            u_t = u / 0.20
            w = 0.28 + (0.42 - 0.28) * u_t
            th = 0.25 - 0.06 * u_t
        else:
            u_b = (u - 0.20) / 0.80
            w = 0.42 + (max_width - 0.42) * math.sin(u_b * math.pi * 0.5)
            th = 0.19 * (1.0 - 0.65 * u_b) + 0.045
            
        spine_widths.append(w)
        spine_thicks.append(th)
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            ca, sa = math.cos(angle), math.sin(angle)
            
            # Surface ruffling along outer lateral margins
            ruffle = 0.035 * max_width * (abs(ca) ** 2.5) * math.sin(5.0 * u * math.pi + angle * 2.0 + seed)
            
            offset = x_dir * (ca * w) + y_dir * (sa * th + ruffle)
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        rings.append(ring_verts)
        
    # Connect blade loft faces
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Cap root end
    v_bot = bm.verts.new(start_pos)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[0][jn], rings[0][j], v_bot))
        
    # Cap blade top end
    top_pos = spine_positions[-1]
    w_top = spine_widths[-1]
    max_thick = spine_thicks[-1]
    v_top = bm.verts.new(top_pos)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][jn], v_top))
        
    # 2. Organic digitations / tines flaring from top rim
    for k in range(n_tines):
        t_factor = (k / max(1, n_tines - 1)) * 2.0 - 1.0  # -1.0 to 1.0 across blade top
        t_factor_j = t_factor + random.uniform(-0.06, 0.06)
        t_factor_j = max(-0.92, min(0.92, t_factor_j))
        
        x_pos_offset = t_factor_j * (w_top * 0.85)
        # Arch top rim so center digitations lead higher
        z_rim_arch = (1.0 - (t_factor_j ** 2)) * (0.12 * length)
        y_pos_offset = random.uniform(-0.03, 0.03) * max_thick
        
        tine_root = top_pos + x_dir * x_pos_offset + y_dir * y_pos_offset + growth_dir * z_rim_arch
        
        # Splay direction: outer tines fan outward sideways, inner tines point upward
        splay_x = t_factor_j * random.uniform(0.35, 0.60)
        splay_y = random.uniform(-0.15, 0.15)
        up_bias = random.uniform(0.12, 0.32)
        
        tine_dir = (growth_dir + x_dir * splay_x + y_dir * splay_y + Vector((0, 0, up_bias))).normalized()
        
        tine_len = length * random.uniform(0.26, 0.48)
        tine_r_base = max_width * random.uniform(0.07, 0.11)
        tine_r_top = 0.025
        
        n_tine_rings = 8
        n_tine_seg = 8
        tine_rings = []
        
        for tri in range(n_tine_rings):
            tv = tri / (n_tine_rings - 1)
            curve_x = x_dir * (0.04 * tine_len * math.sin(tv * math.pi))
            curve_y = y_dir * (0.03 * tine_len * (tv ** 1.4))
            
            t_pos = tine_root + tine_dir * (tv * tine_len) + curve_x + curve_y
            tr = tine_r_base * (1.0 - 0.75 * (tv ** 0.85)) + tine_r_top
            
            t_ring = []
            for ts in range(n_tine_seg):
                tang = 2.0 * math.pi * ts / n_tine_seg
                t_off = x_dir * (math.cos(tang) * tr) + y_dir * (math.sin(tang) * tr)
                t_ring.append(bm.verts.new(t_pos + t_off))
            tine_rings.append(t_ring)
            
        for tri in range(n_tine_rings - 1):
            tr1 = tine_rings[tri]
            tr2 = tine_rings[tri+1]
            for ts in range(n_tine_seg):
                tsn = (ts + 1) % n_tine_seg
                bm.faces.new((tr1[ts], tr1[tsn], tr2[tsn], tr2[ts]))
                
        # Rounded dome tip for tine
        tine_tip = bm.verts.new(tine_root + tine_dir * (tine_len + tine_r_top * 1.2))
        for ts in range(n_tine_seg):
            tsn = (ts + 1) % n_tine_seg
            bm.faces.new((tine_rings[-1][ts], tine_rings[-1][tsn], tine_tip))
            
    # 3. Lateral margin spurs / secondary buds along blade edges
    for side in [-1, 1]:
        n_spurs = random.randint(1, 2)
        for sp in range(n_spurs):
            u_spur = random.uniform(0.48, 0.72)
            spur_idx = int(u_spur * (nu - 1))
            spine_p = spine_positions[spur_idx]
            w_p = spine_widths[spur_idx]
            
            spur_root = spine_p + x_dir * (side * w_p * 0.88)
            spur_dir = (growth_dir * 0.5 + x_dir * (side * 0.85) + Vector((0, 0, 0.3))).normalized()
            spur_len = length * random.uniform(0.18, 0.30)
            spur_r_base = max_width * 0.065
            
            n_sp_rings = 5
            n_sp_seg = 6
            sp_rings = []
            for sri in range(n_sp_rings):
                sv = sri / (n_sp_rings - 1)
                sp_pos = spur_root + spur_dir * (sv * spur_len)
                sr = spur_r_base * (1.0 - 0.72 * sv) + 0.02
                sp_ring = []
                for ss in range(n_sp_seg):
                    sang = 2.0 * math.pi * ss / n_sp_seg
                    sp_off = x_dir * (math.cos(sang) * sr) + y_dir * (math.sin(sang) * sr)
                    sp_ring.append(bm.verts.new(sp_pos + sp_off))
                sp_rings.append(sp_ring)
                
            for sri in range(n_sp_rings - 1):
                sr1 = sp_rings[sri]
                sr2 = sp_rings[sri+1]
                for ss in range(n_sp_seg):
                    ssn = (ss + 1) % n_sp_seg
                    bm.faces.new((sr1[ss], sr1[ssn], sr2[ssn], sr2[ss]))
                    
            sp_tip = bm.verts.new(spur_root + spur_dir * (spur_len + 0.025))
            for ss in range(n_sp_seg):
                ssn = (ss + 1) % n_sp_seg
                bm.faces.new((sp_rings[-1][ss], sp_rings[-1][ssn], sp_tip))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def add_corallite_micro_nodes(bm, count=380, seed=101):
    """Scatters small tubular corallite bumps across mesh faces for realistic raspy surface texture."""
    random.seed(seed)
    candidate_faces = [f for f in bm.faces if f.calc_area() > 0.0003]
    if not candidate_faces:
        return
        
    selected_faces = random.choices(candidate_faces, k=min(count, len(candidate_faces)))
    
    for f in selected_faces:
        center = f.calc_center_median()
        normal = f.normal.normalized()
        
        dir_vec = (normal * 0.75 + Vector((0, 0, 0.35))).normalized()
        
        r_base = random.uniform(0.018, 0.028)
        h = random.uniform(0.025, 0.048)
        
        up = Vector((0, 0, 1))
        if abs(dir_vec.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        tx = dir_vec.cross(up).normalized()
        ty = tx.cross(dir_vec).normalized()
        
        n_side = 6
        base_v = []
        top_v = []
        for s in range(n_side):
            ang = 2.0 * math.pi * s / n_side
            ca, sa = math.cos(ang), math.sin(ang)
            bp = center + tx * (ca * r_base) + ty * (sa * r_base)
            tp = center + dir_vec * h + tx * (ca * r_base * 0.6) + ty * (sa * r_base * 0.6)
            base_v.append(bm.verts.new(bp))
            top_v.append(bm.verts.new(tp))
            
        for s in range(n_side):
            sn = (s + 1) % n_side
            bm.faces.new((base_v[s], base_v[sn], top_v[sn], top_v[s]))
            
        tip_v = bm.verts.new(center + dir_vec * (h * 0.85))
        for s in range(n_side):
            sn = (s + 1) % n_side
            bm.faces.new((top_v[sn], top_v[s], tip_v))

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Base mass resting flat on Z=0
    base_obj = create_encrusting_base(radius=1.85, height=0.42)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Main broad palmate antler branches fanning outward horizontally and diagonally
    branch_configs = [
        {"azimuth": 15,   "tilt": 44, "roll": 15,  "length": 3.3, "max_width": 1.50, "n_tines": 6, "pos": (0.28, 0.10, 0.15)},
        {"azimuth": 75,   "tilt": 54, "roll": -20, "length": 3.0, "max_width": 1.35, "n_tines": 5, "pos": (0.10, 0.32, 0.15)},
        {"azimuth": 140,  "tilt": 40, "roll": 30,  "length": 3.5, "max_width": 1.65, "n_tines": 7, "pos": (-0.25, 0.22, 0.15)},
        {"azimuth": 205,  "tilt": 52, "roll": -15, "length": 3.1, "max_width": 1.40, "n_tines": 5, "pos": (-0.32, -0.15, 0.15)},
        {"azimuth": 270,  "tilt": 38, "roll": 25,  "length": 3.4, "max_width": 1.55, "n_tines": 6, "pos": (0.02, -0.30, 0.15)},
        {"azimuth": 325,  "tilt": 48, "roll": -35, "length": 2.8, "max_width": 1.25, "n_tines": 5, "pos": (0.25, -0.20, 0.15)},
        # Upper overlapping secondary tier
        {"azimuth": 45,   "tilt": 30, "roll": 40,  "length": 2.6, "max_width": 1.15, "n_tines": 4, "pos": (0.15, 0.08, 0.28)},
        {"azimuth": 180,  "tilt": 32, "roll": -25, "length": 2.7, "max_width": 1.20, "n_tines": 4, "pos": (-0.15, -0.08, 0.28)},
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_palmate_branch(
            name=f"PalmateBranch_{idx}",
            start_pos=Vector(cfg["pos"]),
            azimuth=cfg["azimuth"],
            tilt=cfg["tilt"],
            roll=cfg["roll"],
            length=cfg["length"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"],
            seed=idx * 29 + 11
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    # 3. Join base and palmate branch objects into a single mesh
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # 4. Add corallite micro-tubes across faces
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_micro_nodes(bm, count=360, seed=88)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # 5. Apply Voxel Remesh modifier to seamlessly fuse all blades, base, digitations, and corallites
    remesh = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.024
    remesh.use_smooth_shade = True
    
    # 6. Apply Subsurf modifier for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    # 7. Apply procedural Displacement modifier for rough granular surface texture across all faces
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.03
    disp_tex.contrast = 1.35
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.015
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
