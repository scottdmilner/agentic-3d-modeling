import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for tex in list(bpy.data.textures):
        bpy.data.textures.remove(tex)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def build_corallite(bm, pos, normal, height, radius, segments=7):
    up = normal.normalized()
    if abs(up.z) < 0.95:
        u = up.cross(Vector((0, 0, 1))).normalized()
    else:
        u = up.cross(Vector((1, 0, 0))).normalized()
    v = up.cross(u).normalized()
    
    rings = 4
    ring_verts = []
    
    for i in range(rings + 1):
        frac = i / rings
        curr_h = height * frac
        
        if frac < 0.8:
            r = radius * (1.0 - 0.25 * frac)
        else:
            r = radius * (0.8 + 0.35 * ((frac - 0.8) / 0.2))
            
        wobble = Vector((
            0.008 * math.sin(curr_h * 20 + pos.x * 5),
            0.008 * math.cos(curr_h * 20 + pos.y * 5),
            0.0
        ))
        center = pos + up * curr_h + wobble
        
        row = []
        for s in range(segments):
            angle = (s / segments) * 2 * math.pi
            r_var = r * (1.0 + 0.08 * math.sin(4 * angle))
            p = center + (u * math.cos(angle) + v * math.sin(angle)) * r_var
            p += Vector((random.uniform(-0.001, 0.001), random.uniform(-0.001, 0.001), random.uniform(-0.001, 0.001)))
            row.append(bm.verts.new(p))
        ring_verts.append(row)
        
    for i in range(rings):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = ring_verts[i][s]
            v2 = ring_verts[i][s_next]
            v3 = ring_verts[i + 1][s_next]
            v4 = ring_verts[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    cup_center = pos + up * (height * 0.82)
    v_cup = bm.verts.new(cup_center)
    for s in range(segments):
        s_next = (s + 1) % segments
        v_rim1 = ring_verts[rings][s]
        v_rim2 = ring_verts[rings][s_next]
        bm.faces.new((v_rim1, v_rim2, v_cup))

def build_polyp_nodule(bm, pos, normal, radius):
    up = normal.normalized()
    if abs(up.z) < 0.95:
        u = up.cross(Vector((0, 0, 1))).normalized()
    else:
        u = up.cross(Vector((1, 0, 0))).normalized()
    v = up.cross(u).normalized()
    
    segs = 6
    ring = []
    for s in range(segs):
        angle = (s / segs) * 2 * math.pi
        p = pos + (u * math.cos(angle) + v * math.sin(angle)) * radius
        ring.append(bm.verts.new(p))
        
    tip = pos + up * (radius * 1.2)
    v_tip = bm.verts.new(tip)
    
    for s in range(segs):
        s_next = (s + 1) % segs
        bm.faces.new((ring[s], ring[s_next], v_tip))

def generate_table_coral():
    clear_scene()
    random.seed(42)
    
    bm = bmesh.new()

    # --- 1. PEDESTAL / BASE STEM ---
    stem_rings = 8
    stem_segs = 24
    z_min = -0.55
    z_max = 0.0
    
    stem_grid = []
    
    for i in range(stem_rings + 1):
        frac = i / stem_rings
        z = z_min + (z_max - z_min) * frac
        
        if frac < 0.35:
            r = 0.35 * (1.0 + 0.45 * ((0.35 - frac) / 0.35)**1.5)
        else:
            r = 0.35 * (1.0 - 0.30 * ((frac - 0.35) / 0.65))
            
        row = []
        for s in range(stem_segs):
            angle = (s / stem_segs) * 2 * math.pi
            flute = 1.0 + 0.12 * math.sin(6 * angle) * (1.0 - frac * 0.7)
            x = r * flute * math.cos(angle)
            y = r * flute * math.sin(angle)
            
            n_val = 0.003 * math.sin(12 * angle + frac * 20)
            v = bm.verts.new((x + n_val, y + n_val, z))
            row.append(v)
        stem_grid.append(row)
        
    for i in range(stem_rings):
        for s in range(stem_segs):
            s_next = (s + 1) % stem_segs
            v1 = stem_grid[i][s]
            v2 = stem_grid[i][s_next]
            v3 = stem_grid[i + 1][s_next]
            v4 = stem_grid[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    v_stem_bottom = bm.verts.new((0, 0, z_min))
    for s in range(stem_segs):
        s_next = (s + 1) % stem_segs
        bm.faces.new((stem_grid[0][s_next], stem_grid[0][s], v_stem_bottom))

    # --- 2. MAIN & SECONDARY CORAL PLATES ---
    plates_data = [
        (0.0, 0.0, 0.0, 1.80, 0.12, 0.0, 18, 96, True),
        (-0.30, 0.30, 0.06, 1.10, 0.07, 1.4, 14, 72, False),
        (0.35, -0.25, -0.04, 1.15, 0.08, 2.7, 14, 72, False),
        (-0.40, -0.35, -0.09, 0.80, 0.05, 4.2, 10, 60, False)
    ]
    
    corallite_spawns = []
    polyp_spawns = []

    for px, py, pz, R, bowl_depth, phase_off, p_rings, p_segs, is_main in plates_data:
        top_grid = []
        bot_grid = []
        
        zt_center = pz + 0.06
        zb_center = pz - 0.06
        vt_center = bm.verts.new((px, py, zt_center))
        vb_center = bm.verts.new((px, py, zb_center))
        
        for r_i in range(1, p_rings + 1):
            r_frac = r_i / p_rings
            row_t = []
            row_b = []
            
            for s_i in range(p_segs):
                angle = (s_i / p_segs) * 2 * math.pi + phase_off
                
                scallop = (
                    0.22 * math.sin(5 * angle) +
                    0.14 * math.sin(9 * angle + 1.2) +
                    0.08 * math.cos(14 * angle + 0.6) +
                    0.04 * math.sin(23 * angle + 2.0)
                )
                
                asym = 1.0 + 0.12 * math.cos(angle - 0.9)
                r_boundary = R * (1.0 + 0.65 * scallop) * asym
                r_boundary = max(0.35 * R, r_boundary)
                r = r_frac * r_boundary
                
                z_curve = bowl_depth * (r_frac ** 1.9) + 0.03 * math.sin(4 * angle) * r_frac
                thickness = 0.10 * (1.0 - 0.6 * r_frac) + 0.022
                ridge = 0.005 * math.cos(36 * angle) * r_frac
                
                n_t = 0.004 * math.sin(28 * r_frac + angle * 6)
                n_b = 0.004 * math.cos(24 * r_frac + angle * 8)
                
                x = px + r * math.cos(angle)
                y = py + r * math.sin(angle)
                
                zt = pz + z_curve + 0.5 * thickness + ridge + n_t
                zb = pz + z_curve - 0.5 * thickness + ridge + n_b
                
                vt = bm.verts.new((x, y, zt))
                vb = bm.verts.new((x, y, zb))
                
                row_t.append(vt)
                row_b.append(vb)
                
                if 0.18 < r_frac < 0.92:
                    norm = Vector((-0.12 * r_frac * math.cos(angle), -0.12 * r_frac * math.sin(angle), 1.0)).normalized()
                    corallite_spawns.append((Vector((x, y, zt)), norm, r_frac, is_main))
                
                if random.random() < 0.35:
                    p_norm = Vector((0.1 * math.cos(angle), 0.1 * math.sin(angle), -1.0)).normalized()
                    polyp_spawns.append((Vector((x, y, zb)), p_norm))
                    
            top_grid.append(row_t)
            bot_grid.append(row_b)
            
        for s_i in range(p_segs):
            s_next = (s_i + 1) % p_segs
            bm.faces.new((vt_center, top_grid[0][s_i], top_grid[0][s_next]))
            bm.faces.new((vb_center, bot_grid[0][s_next], bot_grid[0][s_i]))
            
        for r_i in range(p_rings - 1):
            for s_i in range(p_segs):
                s_next = (s_i + 1) % p_segs
                
                t1 = top_grid[r_i][s_i]
                t2 = top_grid[r_i][s_next]
                t3 = top_grid[r_i + 1][s_next]
                t4 = top_grid[r_i + 1][s_i]
                bm.faces.new((t1, t2, t3, t4))
                
                b1 = bot_grid[r_i][s_i]
                b2 = bot_grid[r_i][s_next]
                b3 = bot_grid[r_i + 1][s_next]
                b4 = bot_grid[r_i + 1][s_i]
                bm.faces.new((b1, b4, b3, b2))
                
        last_r = p_rings - 1
        for s_i in range(p_segs):
            s_next = (s_i + 1) % p_segs
            t1 = top_grid[last_r][s_i]
            t2 = top_grid[last_r][s_next]
            b1 = bot_grid[last_r][s_i]
            b2 = bot_grid[last_r][s_next]
            bm.faces.new((t1, t2, b2, b1))
            
            if random.random() < 0.4:
                rim_pos = (Vector(t1.co) + Vector(b1.co)) * 0.5
                ang = (s_i / p_segs) * 2 * math.pi + phase_off
                rim_norm = Vector((math.cos(ang), math.sin(ang), 0.1)).normalized()
                polyp_spawns.append((rim_pos, rim_norm))

    # --- 3. UPRIGHT CORALLITE PROJECTIONS ---
    random.shuffle(corallite_spawns)
    selected_corallites = corallite_spawns[::3]
    
    for pos, norm, r_frac, is_main in selected_corallites:
        h_base = 0.18 if is_main else 0.12
        h = h_base * (1.1 - 0.35 * r_frac) + random.uniform(-0.03, 0.04)
        h = max(0.06, h)
        rad = random.uniform(0.022, 0.038) * (1.0 - 0.2 * r_frac)
        
        xy_dist = Vector((pos.x, pos.y, 0)).length
        if xy_dist > 0.02:
            tilt_axis = Vector((pos.x, pos.y, 0)).cross(Vector((0, 0, 1))).normalized()
            tilt_ang = (0.10 + 0.30 * r_frac) * random.uniform(0.6, 1.1)
            tilt_quat = Quaternion(tilt_axis, tilt_ang)
            dir_vec = tilt_quat @ norm
        else:
            dir_vec = norm
            
        build_corallite(bm, pos, dir_vec, height=h, radius=rad, segments=7)

    # --- 4. GRANULAR POLYP BUMPS ON UNDERSIDE & MARGINS ---
    random.shuffle(polyp_spawns)
    for pos, norm in polyp_spawns[:400]:
        rad = random.uniform(0.012, 0.024)
        build_polyp_nodule(bm, pos, norm, rad)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # --- 5. MESH CREATION & OBJECT SETUP ---
    mesh = bpy.data.meshes.new("TableCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("TableCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)
    
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    bpy.ops.object.shade_smooth()

    # --- 6. MODIFIERS FOR FINE GRANULAR ROUGHNESS ---
    subd = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

    tex = bpy.data.textures.new(name="GranularClouds", type='CLOUDS')
    tex.noise_scale = 0.025
    tex.noise_depth = 3

    disp = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    disp.texture = tex
    disp.strength = 0.007
    disp.mid_level = 0.5

    coral_obj.location = (0, 0, 0)
    return coral_obj

generate_table_coral()