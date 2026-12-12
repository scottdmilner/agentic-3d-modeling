import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for tex in bpy.data.textures:
        bpy.data.textures.remove(tex)

def add_branchlet(bm, pos, normal, height=0.2, radius=0.035, segments=7):
    up = normal.normalized()
    if abs(up.z) < 0.9:
        u = up.cross(Vector((0, 0, 1))).normalized()
    else:
        u = up.cross(Vector((1, 0, 0))).normalized()
    v = up.cross(u).normalized()
    
    h_steps = 4
    ring_verts = []
    
    for i in range(h_steps + 1):
        h_frac = i / h_steps
        curr_h = height * h_frac
        
        if h_frac < 0.85:
            r = radius * (1.0 - 0.22 * h_frac)
        else:
            r = radius * (0.78 + 0.28 * ((h_frac - 0.85) / 0.15))
            
        wobble = Vector((
            0.012 * math.sin(curr_h * 18 + pos.x * 6),
            0.012 * math.cos(curr_h * 18 + pos.y * 6),
            0.0
        ))
        
        center = pos + up * curr_h + wobble
        
        row = []
        for s in range(segments):
            angle = (s / segments) * 2 * math.pi
            r_bump = r * (1.0 + 0.10 * math.sin(5 * angle + i))
            p = center + (u * math.cos(angle) + v * math.sin(angle)) * r_bump
            row.append(bm.verts.new(p))
        ring_verts.append(row)
        
    for i in range(h_steps):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = ring_verts[i][s]
            v2 = ring_verts[i][s_next]
            v3 = ring_verts[i + 1][s_next]
            v4 = ring_verts[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    tip_center = pos + up * (height * 0.84)
    v_tip_in = bm.verts.new(tip_center)
    for s in range(segments):
        s_next = (s + 1) % segments
        v_rim1 = ring_verts[h_steps][s]
        v_rim2 = ring_verts[h_steps][s_next]
        bm.faces.new((v_rim1, v_rim2, v_tip_in))

def add_polyp_bump(bm, pos, normal, radius=0.025):
    up = normal.normalized()
    if abs(up.z) < 0.9:
        u = up.cross(Vector((0, 0, 1))).normalized()
    else:
        u = up.cross(Vector((1, 0, 0))).normalized()
    v = up.cross(u).normalized()
    
    segs = 6
    base_ring = []
    for s in range(segs):
        ang = (s / segs) * 2 * math.pi
        p = pos + (u * math.cos(ang) + v * math.sin(ang)) * radius
        base_ring.append(bm.verts.new(p))
        
    tip_p = pos + up * (radius * 1.3)
    v_tip = bm.verts.new(tip_p)
    
    for s in range(segs):
        s_next = (s + 1) % segs
        bm.faces.new((base_ring[s], base_ring[s_next], v_tip))

def build_table_coral():
    clear_scene()
    random.seed(101)

    bm = bmesh.new()

    # --- 1. STEM / PEDESTAL BASE ---
    stem_rings = 10
    stem_segments = 32
    stem_height = 0.55
    z_bottom = -0.55
    
    stem_grid = []
    for i in range(stem_rings + 1):
        h_frac = i / stem_rings
        z = z_bottom + stem_height * h_frac
        
        if h_frac < 0.3:
            r = 0.42 * (1.0 + 0.5 * ((0.3 - h_frac) / 0.3)**1.5)
        else:
            r = 0.42 * (1.0 - 0.45 * ((h_frac - 0.3) / 0.7))
            
        row = []
        for s in range(stem_segments):
            angle = (s / stem_segments) * 2 * math.pi
            lobe = 1.0
            if h_frac < 0.4:
                lobe += 0.18 * math.sin(6 * angle) * (1.0 - h_frac / 0.4)
            
            x = r * lobe * math.cos(angle)
            y = r * lobe * math.sin(angle)
            v = bm.verts.new((x, y, z))
            row.append(v)
        stem_grid.append(row)
        
    for i in range(stem_rings):
        for s in range(stem_segments):
            s_next = (s + 1) % stem_segments
            v1 = stem_grid[i][s]
            v2 = stem_grid[i][s_next]
            v3 = stem_grid[i + 1][s_next]
            v4 = stem_grid[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    v_bot_center = bm.verts.new((0, 0, z_bottom))
    for s in range(stem_segments):
        s_next = (s + 1) % stem_segments
        bm.faces.new((stem_grid[0][s_next], stem_grid[0][s], v_bot_center))

    # --- 2. MAIN CORAL PLATE & SECONDARY SHELVES ---
    plates_config = [
        (0.0, 0.0, 0.0, 1.85, 0.14, 0.0, 24, 120, True),
        (-0.3, 0.35, 0.07, 1.15, 0.08, 1.2, 16, 80, False),
        (0.4, -0.25, -0.05, 1.25, 0.10, 2.5, 18, 90, False),
        (-0.45, -0.4, -0.11, 0.85, 0.05, 4.1, 14, 70, False)
    ]
    
    branchlet_spawn_points = []

    for px, py, pz, r_scale, z_bowl, th_off, p_rings, p_segs, is_main in plates_config:
        grid_top = []
        grid_bot = []
        
        for r_i in range(p_rings + 1):
            r_frac = r_i / p_rings
            row_top = []
            row_bot = []
            
            for s_i in range(p_segs):
                angle = (s_i / p_segs) * 2 * math.pi + th_off
                
                scallop = (
                    0.24 * math.sin(5 * angle) +
                    0.15 * math.sin(9 * angle + 1.1) +
                    0.09 * math.cos(14 * angle + 0.5) +
                    0.06 * math.sin(22 * angle + 2.1)
                )
                
                asym = 1.0 + 0.15 * math.cos(angle - 0.8)
                r_max = r_scale * (1.0 + 0.75 * scallop) * asym
                r_max = max(0.35 * r_scale, r_max)
                r = r_frac * r_max
                
                z_curve = z_bowl * (r_frac ** 2.0) + 0.035 * math.sin(4 * angle) * r_frac
                thickness = (0.11 * (1.0 - 0.55 * r_frac) + 0.025)
                
                rib = 0.008 * math.cos(48 * angle) * r_frac
                noise_t = 0.010 * math.sin(35 * r_frac + angle * 5)
                noise_b = 0.012 * math.cos(30 * r_frac + angle * 7)
                
                x = px + r * math.cos(angle)
                y = py + r * math.sin(angle)
                
                zt = pz + z_curve + thickness * 0.5 + rib + noise_t
                zb = pz + z_curve - thickness * 0.5 + rib + noise_b
                
                vt = bm.verts.new((x, y, zt))
                vb = bm.verts.new((x, y, zb))
                
                row_top.append(vt)
                row_bot.append(vb)
                
                if 0.15 < r_frac < 0.94:
                    normal = Vector((
                        -0.15 * r_frac * math.cos(angle),
                        -0.15 * r_frac * math.sin(angle),
                        1.0
                    )).normalized()
                    branchlet_spawn_points.append((Vector((x, y, zt)), normal, r_frac, is_main))
                    
            grid_top.append(row_top)
            grid_bot.append(row_bot)
            
        for r_i in range(p_rings):
            for s_i in range(p_segs):
                s_next = (s_i + 1) % p_segs
                
                vt1 = grid_top[r_i][s_i]
                vt2 = grid_top[r_i][s_next]
                vt3 = grid_top[r_i + 1][s_next]
                vt4 = grid_top[r_i + 1][r_i] if False else grid_top[r_i + 1][s_i]
                bm.faces.new((vt1, vt2, vt3, vt4))
                
                vb1 = grid_bot[r_i][s_i]
                vb2 = grid_bot[r_i][s_next]
                vb3 = grid_bot[r_i + 1][s_next]
                vb4 = grid_bot[r_i + 1][s_i]
                bm.faces.new((vb1, vb4, vb3, vb2))
                
        for s_i in range(p_segs):
            s_next = (s_i + 1) % p_segs
            vt1 = grid_top[p_rings][s_i]
            vt2 = grid_top[p_rings][s_next]
            vb1 = grid_bot[p_rings][s_i]
            vb2 = grid_bot[p_rings][s_next]
            bm.faces.new((vt1, vt2, vb2, vb1))

    # --- 3. UPRIGHT CORALLITE BRANCHLETS ---
    random.shuffle(branchlet_spawn_points)
    selected_spawns = branchlet_spawn_points[::3]
    
    for pos, norm, r_frac, is_main in selected_spawns:
        h_base = 0.22 if is_main else 0.16
        h = h_base * (1.1 - 0.4 * r_frac) + random.uniform(-0.04, 0.05)
        h = max(0.08, h)
        
        rad = random.uniform(0.028, 0.045) * (1.0 - 0.2 * r_frac)
        
        xy_len = Vector((pos.x, pos.y, 0)).length
        tilt_axis = Vector((pos.x, pos.y, 0)).cross(Vector((0,0,1))).normalized() if xy_len > 0.01 else Vector((1,0,0))
        
        tilt_angle = (0.15 + 0.35 * r_frac) * random.uniform(0.7, 1.2)
        tilt_quat = Quaternion(tilt_axis, tilt_angle)
        
        dir_vec = tilt_quat @ norm
        add_branchlet(bm, pos, dir_vec, height=h, radius=rad, segments=7)

    # --- 4. UNDERSIDE & MARGIN GRANULAR POLYP BUMPS ---
    num_polyps = 350
    for _ in range(num_polyps):
        ang = random.uniform(0, 2 * math.pi)
        rf = random.uniform(0.2, 0.98)
        plate = random.choice(plates_config)
        px, py, pz, r_scale, z_bowl, th_off, _, _, _ = plate
        
        scallop = 0.2 * math.sin(5 * ang) + 0.1 * math.cos(9 * ang)
        rm = r_scale * (1.0 + 0.75 * scallop)
        r = rf * rm
        
        x = px + r * math.cos(ang)
        y = py + r * math.sin(ang)
        z_curve = z_bowl * (rf ** 2.0)
        
        is_rim = random.random() < 0.3
        if is_rim:
            z = pz + z_curve + random.uniform(-0.03, 0.03)
            p_norm = Vector((math.cos(ang), math.sin(ang), random.uniform(-0.3, 0.3))).normalized()
        else:
            z = pz + z_curve - (0.05 * (1.0 - 0.5 * rf))
            p_norm = Vector((0.05 * math.cos(ang), 0.05 * math.sin(ang), -1.0)).normalized()
            
        p_pos = Vector((x, y, z))
        add_polyp_bump(bm, p_pos, p_norm, radius=random.uniform(0.018, 0.032))

    # --- 5. FINALIZE MESH & OBJECT ---
    mesh = bpy.data.meshes.new("TableCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("TableCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)
    
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    bpy.ops.object.shade_smooth()

    # --- 6. MODIFIERS FOR FINE GRANULAR SURFACE TEXTURE ---
    subd = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

    tex = bpy.data.textures.new(name="CoralGranularNoise", type='VORONOI')
    tex.noise_scale = 0.025
    tex.voronoi_scale = 0.03
    tex.intensity = 1.0

    disp = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    disp.texture = tex
    disp.strength = 0.012
    disp.mid_level = 0.5

    coral_obj.location = (0, 0, 0)
    return coral_obj

build_table_coral()
