import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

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

def create_encrusting_base(radius=1.55, height=0.38, n_seg=36):
    """Creates a sturdy, flat-bottomed encrusting base plateau resting on Z=0."""
    bm = bmesh.new()
    
    n_rings = 10
    rings = []
    
    for r in range(n_rings):
        v = r / (n_rings - 1)
        # Base rests flat at Z=0 and domes gently upward to height
        z = height * (1.0 - (v ** 1.8))
        curr_r = radius * (0.35 + 0.65 * (v ** 0.65))
        
        ring = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            # Add organic perimeter variation
            r_noise = 1.0 + 0.08 * math.sin(5.0 * angle) + 0.05 * math.cos(3.0 * angle + r * 0.4)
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
            
    # Cap top surface
    top_v = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][sn], top_v))
        
    # Cap flat bottom at Z=0
    bot_v = bm.verts.new((0, 0, 0))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((rings[-1][sn], rings[-1][s], bot_v))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("CoralBase")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("CoralBase", mesh)
    return obj

def create_antler_branch(name, start_pos, fan_angle, tilt_angle, height=2.6, max_width=0.95, n_tines=5, seed=0):
    """Generates an upward-growing broad palmate antler branch with forked tines near the tip."""
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 28
    nv = 24
    
    rad_fan = math.radians(fan_angle)
    rad_tilt = math.radians(tilt_angle)
    
    # Growth vector (tilted slightly outward from vertical Z)
    growth_dir = Vector((
        math.sin(rad_tilt) * math.cos(rad_fan),
        math.sin(rad_tilt) * math.sin(rad_fan),
        math.cos(rad_tilt)
    )).normalized()
    
    # Local X vector: horizontal direction across blade width
    fan_x = Vector((-math.sin(rad_fan), math.cos(rad_fan), 0.0)).normalized()
    
    # Local Y vector: blade thickness direction
    fan_y = growth_dir.cross(fan_x).normalized()
    
    rings = []
    spine_positions = []
    
    # Loft the main trunk into broad palmate fan blade
    for i in range(nu):
        u = i / (nu - 1)
        
        # Organic curve along growth path
        curve_offset = fan_x * (0.10 * math.sin(u * math.pi * 1.3)) + fan_y * (0.05 * (u ** 2))
        pos = start_pos + growth_dir * (u * height) + curve_offset
        spine_positions.append(pos)
        
        # Width and thickness transition: thick trunk at base -> wide flattened palmate fan at top
        if u < 0.22:
            # Thick trunk rooted at base
            u_trunk = u / 0.22
            w = 0.26 + 0.08 * u_trunk
            th = 0.24 - 0.05 * u_trunk
        else:
            # Palmate expansion
            u_blade = (u - 0.22) / 0.78
            w = 0.34 + (max_width - 0.34) * math.sin(u_blade * math.pi * 0.5)
            th = 0.19 * (1.0 - 0.58 * u_blade) + 0.035
            
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            ca, sa = math.cos(angle), math.sin(angle)
            
            # Subtle edge ruffling along outer blade margins
            ruffle = 0.018 * (abs(ca) ** 2) * math.sin(7.0 * u * math.pi + angle * 2.0 + seed)
            
            offset = fan_x * (ca * w) + fan_y * (sa * th + ruffle)
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        rings.append(ring_verts)
        
    # Connect loft rings
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Cap bottom end
    v_bot = bm.verts.new(start_pos)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[0][jn], rings[0][j], v_bot))
        
    # Cap top end
    top_pos = spine_positions[-1]
    v_top = bm.verts.new(top_pos)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][jn], v_top))
        
    # Generate finger-like tines / prongs forking at top edge of blade
    w_top = max_width
    for k in range(n_tines):
        frac = k / max(1, n_tines - 1)
        tine_offset_x = (frac - 0.5) * 2.0 * w_top * 0.78
        tine_base_pos = top_pos + fan_x * tine_offset_x
        
        # Tines splay outward slightly and point strongly UPWARD (+Z)
        splay_angle = (frac - 0.5) * 0.38
        tine_dir = (growth_dir + fan_x * splay_angle + fan_y * random.uniform(-0.08, 0.08)).normalized()
        
        tine_len = random.uniform(0.55, 0.95) * height * 0.32
        tine_r_base = random.uniform(0.08, 0.12)
        tine_r_top = 0.03
        
        n_tine_seg = 8
        n_tine_rings = 7
        tine_rings = []
        
        for tri in range(n_tine_rings):
            tu = tri / (n_tine_rings - 1)
            t_pos = tine_base_pos + tine_dir * (tu * tine_len)
            tr = tine_r_base + (tine_r_top - tine_r_base) * tu
            
            t_ring = []
            for ts in range(n_tine_seg):
                tang = 2.0 * math.pi * ts / n_tine_seg
                t_off = fan_x * (math.cos(tang) * tr) + fan_y * (math.sin(tang) * tr)
                t_ring.append(bm.verts.new(t_pos + t_off))
            tine_rings.append(t_ring)
            
        for tri in range(n_tine_rings - 1):
            tr1 = tine_rings[tri]
            tr2 = tine_rings[tri+1]
            for ts in range(n_tine_seg):
                tsn = (ts + 1) % n_tine_seg
                bm.faces.new((tr1[ts], tr1[tsn], tr2[tsn], tr2[ts]))
                
        # Dome tip on each tine point
        tine_tip = bm.verts.new(tine_base_pos + tine_dir * (tine_len + tine_r_top * 0.8))
        for ts in range(n_tine_seg):
            tsn = (ts + 1) % n_tine_seg
            bm.faces.new((tine_rings[-1][ts], tine_rings[-1][tsn], tine_tip))
            
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def add_corallite_micro_nodes(bm, count=220, seed=101):
    """Scatters small tubular corallite bumps across faces for authentic raspy texture."""
    random.seed(seed)
    candidate_faces = [f for f in bm.faces if f.calc_area() > 0.0004]
    if not candidate_faces:
        return
        
    selected_faces = random.choices(candidate_faces, k=min(count, len(candidate_faces)))
    
    for f in selected_faces:
        center = f.calc_center_median()
        normal = f.normal.normalized()
        
        # Orient corallite tube slightly toward growth direction (+Z)
        dir_vec = (normal * 0.75 + Vector((0, 0, 0.35))).normalized()
        
        r_base = random.uniform(0.016, 0.026)
        h = random.uniform(0.025, 0.045)
        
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
            
        tip_v = bm.verts.new(center + dir_vec * (h * 0.8))
        for s in range(n_side):
            sn = (s + 1) % n_side
            bm.faces.new((top_v[sn], top_v[s], tip_v))

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Base mass resting flat on Z=0
    base_obj = create_encrusting_base(radius=1.55, height=0.38)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Main upward-fanning Elkhorn antler branch configuration
    # All branches root into the base and grow UPWARD with gentle splay angles (tilt 12-24 deg)
    branch_configs = [
        {"angle": 0,    "tilt": 18, "height": 2.8, "max_width": 1.05, "n_tines": 6, "pos": (0.22, 0.0, 0.20)},
        {"angle": 55,   "tilt": 22, "height": 2.5, "max_width": 0.90, "n_tines": 5, "pos": (0.12, 0.20, 0.20)},
        {"angle": 115,  "tilt": 19, "height": 2.9, "max_width": 1.15, "n_tines": 6, "pos": (-0.14, 0.18, 0.20)},
        {"angle": 170,  "tilt": 20, "height": 2.7, "max_width": 0.98, "n_tines": 5, "pos": (-0.22, 0.02, 0.20)},
        {"angle": 225,  "tilt": 24, "height": 2.4, "max_width": 0.85, "n_tines": 4, "pos": (-0.12, -0.18, 0.20)},
        {"angle": 285,  "tilt": 17, "height": 3.0, "max_width": 1.20, "n_tines": 7, "pos": (0.14, -0.16, 0.20)},
        # Central inner crown branches
        {"angle": 35,   "tilt": 12, "height": 2.2, "max_width": 0.75, "n_tines": 4, "pos": (0.05, 0.06, 0.25)},
        {"angle": 200,  "tilt": 14, "height": 2.3, "max_width": 0.80, "n_tines": 4, "pos": (-0.06, -0.05, 0.25)},
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_antler_branch(
            name=f"AntlerBranch_{idx}",
            start_pos=Vector(cfg["pos"]),
            fan_angle=cfg["angle"],
            tilt_angle=cfg["tilt"],
            height=cfg["height"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"],
            seed=idx * 23 + 7
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    # 3. Join all base and branch parts into a single mesh object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # Add tubular corallite bumps across the mesh surface before voxel remeshing
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_micro_nodes(bm, count=280, seed=77)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # 4. Apply Voxel Remesh modifier to seamlessly fuse base, trunks, blades, tines, and corallites
    remesh = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.026
    remesh.use_smooth_shade = True
    
    # 5. Apply Subsurf modifier for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    # 6. Apply procedural Displacement modifier for rough granular surface texture across all faces
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.025
    disp_tex.contrast = 1.3
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.014
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
