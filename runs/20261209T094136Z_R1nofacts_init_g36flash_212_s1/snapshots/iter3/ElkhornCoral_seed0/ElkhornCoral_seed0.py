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

def create_encrusting_base(radius=2.0, height=0.5, n_seg=48):
    """Creates a solid, thick encrusting base plateau resting on Z=0."""
    bm = bmesh.new()
    
    n_rings = 14
    rings = []
    
    for r in range(n_rings):
        v = r / (n_rings - 1)
        z = height * (1.0 - (v ** 1.6))
        curr_r = radius * (0.30 + 0.70 * (v ** 0.6))
        
        ring = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.10 * math.sin(5.0 * angle) + 0.06 * math.cos(3.0 * angle + r * 0.3)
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

def create_palmate_branch(name, start_pos, azimuth, tilt, roll, length=3.2, max_width=1.5, n_tines=6, seed=0):
    """Generates a thick, volumetric, organic palmate blade that fans outward and branches into thick tines."""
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
    if abs(growth_dir.dot(ref_up)) > 0.90:
        ref_up = Vector((0, 1, 0))
        
    w_dir_0 = growth_dir.cross(ref_up).normalized()
    t_dir_0 = growth_dir.cross(w_dir_0).normalized()
    
    rot_mat = Matrix.Rotation(rad_roll, 3, growth_dir)
    x_dir = (rot_mat @ w_dir_0).normalized()  # Broad width axis
    y_dir = (rot_mat @ t_dir_0).normalized()  # Depth / thickness axis
    
    nu = 28
    nv = 24
    
    rings = []
    spine_positions = []
    spine_widths = []
    spine_thicks = []
    
    blade_length = length * 0.75
    
    # 1. Loft main thick palmate blade body
    for i in range(nu):
        u = i / (nu - 1)
        
        # Smooth organic path curvature
        curve_offset = (
            x_dir * (0.06 * length * math.sin(u * math.pi * 1.2)) +
            y_dir * (0.08 * length * (u ** 1.5))
        )
        pos = start_pos + growth_dir * (u * blade_length) + curve_offset
        spine_positions.append(pos)
        
        # Substantial volumetric width & thickness progression (NEVER flat)
        if u < 0.25:
            u_t = u / 0.25
            w = 0.38 + (0.55 - 0.38) * u_t
            th = 0.32 - 0.05 * u_t
        else:
            u_b = (u - 0.25) / 0.75
            w = 0.55 + (max_width - 0.55) * math.sin(u_b * math.pi * 0.5)
            # Maintain generous thickness throughout blade (0.18 to 0.27 range)
            th = 0.27 * (1.0 - 0.35 * u_b)
            
        spine_widths.append(w)
        spine_thicks.append(th)
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            ca, sa = math.cos(angle), math.sin(angle)
            
            # Smooth rounded cross-section with subtle surface ruffling along outer lateral margins
            ruffle = 0.02 * max_width * (abs(ca) ** 2) * math.sin(4.0 * u * math.pi + angle * 2.0 + seed)
            
            offset = x_dir * (ca * w) + y_dir * (sa * th + ruffle)
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        rings.append(ring_verts)
        
    # Connect blade rings
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Solid bottom cap
    v_bot = bm.verts.new(start_pos)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[0][jn], rings[0][j], v_bot))
        
    # Solid top rim cap
    top_pos = spine_positions[-1]
    w_top = spine_widths[-1]
    th_top = spine_thicks[-1]
    v_top = bm.verts.new(top_pos)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][jn], v_top))
        
    # 2. Add thick volumetric tines (finger-like antlers) extending from the upper blade rim
    for k in range(n_tines):
        t_factor = (k / max(1, n_tines - 1)) * 2.0 - 1.0  # -1.0 to 1.0 across blade top
        t_factor_j = t_factor + random.uniform(-0.05, 0.05)
        t_factor_j = max(-0.90, min(0.90, t_factor_j))
        
        x_pos_offset = t_factor_j * (w_top * 0.82)
        z_rim_arch = (1.0 - (t_factor_j ** 2)) * (0.15 * length)
        y_pos_offset = random.uniform(-0.02, 0.02) * th_top
        
        tine_root = top_pos + x_dir * x_pos_offset + y_dir * y_pos_offset + growth_dir * z_rim_arch
        
        splay_x = t_factor_j * random.uniform(0.35, 0.55)
        splay_y = random.uniform(-0.12, 0.12)
        up_bias = random.uniform(0.15, 0.35)
        
        tine_dir = (growth_dir + x_dir * splay_x + y_dir * splay_y + Vector((0, 0, up_bias))).normalized()
        
        tine_len = length * random.uniform(0.30, 0.52)
        tine_r_base = max_width * random.uniform(0.09, 0.13)
        tine_r_top = tine_r_base * 0.35
        
        n_tine_rings = 10
        n_tine_seg = 12
        tine_rings = []
        
        for tri in range(n_tine_rings):
            tv = tri / (n_tine_rings - 1)
            curve_x = x_dir * (0.05 * tine_len * math.sin(tv * math.pi))
            curve_y = y_dir * (0.04 * tine_len * (tv ** 1.3))
            
            t_pos = tine_root + tine_dir * (tv * tine_len) + curve_x + curve_y
            tr = tine_r_base * (1.0 - 0.65 * (tv ** 0.85)) + tine_r_top
            
            t_ring = []
            for ts in range(n_tine_seg):
                tang = 2.0 * math.pi * ts / n_tine_seg
                t_off = x_dir * (math.cos(tang) * tr) + y_dir * (math.sin(tang) * tr * 0.85)
                t_ring.append(bm.verts.new(t_pos + t_off))
            tine_rings.append(t_ring)
            
        for tri in range(n_tine_rings - 1):
            tr1 = tine_rings[tri]
            tr2 = tine_rings[tri+1]
            for ts in range(n_tine_seg):
                tsn = (ts + 1) % n_tine_seg
                bm.faces.new((tr1[ts], tr1[tsn], tr2[tsn], tr2[ts]))
                
        # Rounded solid dome cap for tine top
        tine_tip = bm.verts.new(tine_root + tine_dir * (tine_len + tine_r_top * 1.5))
        for ts in range(n_tine_seg):
            tsn = (ts + 1) % n_tine_seg
            bm.faces.new((tine_rings[-1][ts], tine_rings[-1][tsn], tine_tip))
            
    # 3. Add thick secondary lateral spurs along blade edges
    for side in [-1, 1]:
        n_spurs = random.randint(1, 2)
        for sp in range(n_spurs):
            u_spur = random.uniform(0.45, 0.70)
            spur_idx = int(u_spur * (nu - 1))
            spine_p = spine_positions[spur_idx]
            w_p = spine_widths[spur_idx]
            
            spur_root = spine_p + x_dir * (side * w_p * 0.85)
            spur_dir = (growth_dir * 0.45 + x_dir * (side * 0.80) + Vector((0, 0, 0.35))).normalized()
            spur_len = length * random.uniform(0.20, 0.32)
            spur_r_base = max_width * 0.08
            
            n_sp_rings = 6
            n_sp_seg = 10
            sp_rings = []
            for sri in range(n_sp_rings):
                sv = sri / (n_sp_rings - 1)
                sp_pos = spur_root + spur_dir * (sv * spur_len)
                sr = spur_r_base * (1.0 - 0.60 * sv) + 0.03
                sp_ring = []
                for ss in range(n_sp_seg):
                    sang = 2.0 * math.pi * ss / n_sp_seg
                    sp_off = x_dir * (math.cos(sang) * sr) + y_dir * (math.sin(sang) * sr * 0.85)
                    sp_ring.append(bm.verts.new(sp_pos + sp_off))
                sp_rings.append(sp_ring)
                
            for sri in range(n_sp_rings - 1):
                sr1 = sp_rings[sri]
                sr2 = sp_rings[sri+1]
                for ss in range(n_sp_seg):
                    ssn = (ss + 1) % n_sp_seg
                    bm.faces.new((sr1[ss], sr1[ssn], sr2[ssn], sr2[ss]))
                    
            sp_tip = bm.verts.new(spur_root + spur_dir * (spur_len + 0.04))
            for ss in range(n_sp_seg):
                ssn = (ss + 1) % n_sp_seg
                bm.faces.new((sp_rings[-1][ss], sp_rings[-1][ssn], sp_tip))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def cleanup_isolated_fragments(obj, min_verts=60):
    """Deletes any small isolated mesh components/particles to ensure clean manifold solid geometry."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    visited = set()
    to_delete = []
    
    for v in bm.verts:
        if v in visited:
            continue
        component = []
        queue = [v]
        visited.add(v)
        while queue:
            curr = queue.pop()
            component.append(curr)
            for edge in curr.link_edges:
                other = edge.other_vert(curr)
                if other not in visited:
                    visited.add(other)
                    queue.append(other)
        if len(component) < min_verts:
            to_delete.extend(component)
            
    if to_delete:
        bmesh.ops.delete(bm, geom=to_delete, context='VERTS')
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Broad encrusting base resting flat on Z=0
    base_obj = create_encrusting_base(radius=2.1, height=0.50)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Main broad, thick palmate antler branches spreading horizontally and diagonally outward
    branch_configs = [
        # Major outer palmate blades
        {"azimuth": 20,   "tilt": 42, "roll": 10,  "length": 3.4, "max_width": 1.60, "n_tines": 6, "pos": (0.30, 0.12, 0.18)},
        {"azimuth": 80,   "tilt": 50, "roll": -18, "length": 3.1, "max_width": 1.45, "n_tines": 5, "pos": (0.12, 0.35, 0.18)},
        {"azimuth": 145,  "tilt": 38, "roll": 25,  "length": 3.6, "max_width": 1.70, "n_tines": 7, "pos": (-0.28, 0.25, 0.18)},
        {"azimuth": 210,  "tilt": 48, "roll": -12, "length": 3.2, "max_width": 1.50, "n_tines": 6, "pos": (-0.35, -0.18, 0.18)},
        {"azimuth": 275,  "tilt": 36, "roll": 20,  "length": 3.5, "max_width": 1.65, "n_tines": 6, "pos": (0.05, -0.32, 0.18)},
        {"azimuth": 330,  "tilt": 45, "roll": -30, "length": 2.9, "max_width": 1.35, "n_tines": 5, "pos": (0.28, -0.22, 0.18)},
        # Inner secondary overlapping blades
        {"azimuth": 50,   "tilt": 28, "roll": 35,  "length": 2.7, "max_width": 1.25, "n_tines": 4, "pos": (0.18, 0.10, 0.32)},
        {"azimuth": 190,  "tilt": 30, "roll": -20, "length": 2.8, "max_width": 1.30, "n_tines": 4, "pos": (-0.18, -0.10, 0.32)},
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
            seed=idx * 31 + 17
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    # 3. Join base and volumetric palmate branches into one unified object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # 4. Voxel Remesh to seamlessly fuse all overlapping volumetric blades and tines into one manifold organic structure
    remesh = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.022
    remesh.use_smooth_shade = True
    
    # 5. Smooth / Subdivision for soft organic branching contours
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    # 6. Procedural Displacement for realistic granular, corallite surface bumpiness without loose geometry
    disp_tex = bpy.data.textures.new(name="GranularCoralliteTexture", type='VORONOI')
    disp_tex.noise_scale = 0.025
    disp_tex.noise_intensity = 0.8
    disp_tex.contrast = 1.2
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.022
    
    # 7. Clean up any loose floaters post-generation
    cleanup_isolated_fragments(coral_obj, min_verts=60)
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
