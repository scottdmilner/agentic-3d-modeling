import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

def create_mushroom_mesh(
    name="Mushroom",
    cap_radius=1.2,
    cap_height=0.45,
    stem_height=2.2,
    stem_r_base=0.2,
    stem_r_top=0.13,
    tilt=(0.15, 0.05),
    num_gills=72,
    has_ring=True,
    ring_pos=0.8,
    seed=1
):
    random.seed(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    stem_steps = 24
    stem_rings_verts = []
    
    # 1. Stem creation
    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * stem_height
        
        bend = math.sin(t * math.pi * 0.85)
        cx = tilt[0] * bend
        cy = tilt[1] * bend
        
        r = stem_r_base * (1.0 - t) + stem_r_top * t
        if t < 0.2:
            r += (0.2 - t) * stem_r_base * 0.9
        elif t > 0.85:
            r += (t - 0.85) * stem_r_top * 1.5
            
        n_seg = 24
        ring = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            stria = 0.02 * r * math.sin(10 * ang + z * 3) + 0.01 * r * math.cos(18 * ang)
            r_c = r + stria
            vx = cx + r_c * math.cos(ang)
            vy = cy + r_c * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, z)))
        stem_rings_verts.append(ring)

    for i in range(stem_steps):
        for j in range(24):
            j_next = (j + 1) % 24
            bm.faces.new((
                stem_rings_verts[i][j],
                stem_rings_verts[i][j_next],
                stem_rings_verts[i + 1][j_next],
                stem_rings_verts[i + 1][j]
            ))

    # Ring / Skirt on stem
    if has_ring:
        r_idx = int(stem_steps * ring_pos)
        t_ring = r_idx / stem_steps
        z_ring = t_ring * stem_height
        bend_r = math.sin(t_ring * math.pi * 0.85)
        cx = tilt[0] * bend_r
        cy = tilt[1] * bend_r
        
        skirt_verts = []
        skirt_r = stem_r_base * 2.2
        for j in range(24):
            ang = 2.0 * math.pi * j / 24
            wavy = 0.03 * math.sin(5 * ang) + 0.02 * math.cos(9 * ang)
            vx = cx + (skirt_r + wavy) * math.cos(ang)
            vy = cy + (skirt_r + wavy) * math.sin(ang)
            vz = z_ring - 0.15 * stem_height + wavy
            skirt_verts.append(bm.verts.new((vx, vy, vz)))
            
        for j in range(24):
            j_next = (j + 1) % 24
            bm.faces.new((
                stem_rings_verts[r_idx][j],
                stem_rings_verts[r_idx][j_next],
                skirt_verts[j_next],
                skirt_verts[j]
            ))

    # 2. Cap creation
    apex_bend = math.sin(0.85 * math.pi)
    cap_cx = tilt[0] * apex_bend
    cap_cy = tilt[1] * apex_bend
    cap_z_base = stem_height
    
    cap_rings = 14
    cap_segs = 48
    
    apex_z = cap_z_base + cap_height
    apex_v = bm.verts.new((cap_cx, cap_cy, apex_z))
    
    cap_grid = []
    for i in range(1, cap_rings + 1):
        u = i / cap_rings
        r = cap_radius * u
        
        umbo = 0.08 * cap_height * math.exp(-((u / 0.3)**2))
        h_factor = (1.0 - math.pow(u, 1.6))
        z = cap_z_base + cap_height * h_factor + umbo
        
        edge_wave_amp = 0.0
        if u > 0.4:
            edge_wave_amp = ((u - 0.4) / 0.6)**2 * 0.06 * cap_radius
            
        ring = []
        for j in range(cap_segs):
            ang = 2.0 * math.pi * j / cap_segs
            w = edge_wave_amp * (math.sin(5 * ang + seed) + 0.5 * math.sin(9 * ang))
            r_c = r + w * 0.5
            z_c = z + w
            
            vx = cap_cx + r_c * math.cos(ang)
            vy = cap_cy + r_c * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, z_c)))
        cap_grid.append(ring)

    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        bm.faces.new((apex_v, cap_grid[0][j], cap_grid[0][j_next]))
        
    for i in range(cap_rings - 1):
        for j in range(cap_segs):
            j_next = (j + 1) % cap_segs
            bm.faces.new((
                cap_grid[i][j],
                cap_grid[i][j_next],
                cap_grid[i + 1][j_next],
                cap_grid[i + 1][j]
            ))

    margin_verts = cap_grid[-1]
    under_ring = []
    under_r = stem_r_top * 1.15
    for j in range(cap_segs):
        ang = 2.0 * math.pi * j / cap_segs
        vx = cap_cx + under_r * math.cos(ang)
        vy = cap_cy + under_r * math.sin(ang)
        vz = cap_z_base - 0.02
        under_ring.append(bm.verts.new((vx, vy, vz)))
        
    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        bm.faces.new((
            margin_verts[j],
            margin_verts[j_next],
            under_ring[j_next],
            under_ring[j]
        ))

    # 3. Gills
    for g in range(num_gills):
        ang = 2.0 * math.pi * g / num_gills
        
        if g % 4 == 0:
            r_in_fac = 0.16
        elif g % 4 == 2:
            r_in_fac = 0.42
        else:
            r_in_fac = 0.70
            
        r_in = cap_radius * r_in_fac
        r_out = cap_radius * 0.95
        
        z_top_in = cap_z_base + cap_height * (1.0 - math.pow(r_in_fac, 1.6))
        z_top_out = cap_z_base + cap_height * (1.0 - math.pow(0.95, 1.6))
        
        depth = 0.14 * cap_height * (1.0 - 0.4 * r_in_fac)
        
        p_ti = (cap_cx + r_in * math.cos(ang), cap_cy + r_in * math.sin(ang), z_top_in)
        p_to = (cap_cx + r_out * math.cos(ang), cap_cy + r_out * math.sin(ang), z_top_out)
        p_bo = (cap_cx + r_out * math.cos(ang), cap_cy + r_out * math.sin(ang), z_top_out - 0.03)
        p_bi = (cap_cx + r_in * math.cos(ang), cap_cy + r_in * math.sin(ang), z_top_in - depth)
        
        v1 = bm.verts.new(p_ti)
        v2 = bm.verts.new(p_to)
        v3 = bm.verts.new(p_bo)
        v4 = bm.verts.new(p_bi)
        bm.faces.new((v1, v2, v3, v4))

    # Cap scales for texture
    if cap_radius > 0.8:
        num_spots = 32
        for s in range(num_spots):
            s_r = cap_radius * (0.12 + 0.75 * math.sqrt(random.random()))
            s_ang = random.random() * 2 * math.pi
            s_u = s_r / cap_radius
            s_z = cap_z_base + cap_height * (1.0 - math.pow(s_u, 1.6)) + 0.006
            
            s_cx = cap_cx + s_r * math.cos(s_ang)
            s_cy = cap_cy + s_r * math.sin(s_ang)
            
            scale_r = 0.035 + random.random() * 0.045
            scale_verts = []
            for k in range(5):
                k_ang = 2 * math.pi * k / 5
                kx = s_cx + scale_r * math.cos(k_ang)
                ky = s_cy + scale_r * math.sin(k_ang)
                kz = s_z + 0.012 * (1.0 - (k % 2) * 0.3)
                scale_verts.append(bm.verts.new((kx, ky, kz)))
            bm.faces.new(scale_verts)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

def create_base_mound(name="SharedBase", radius=1.75, height=0.4, seed=7):
    random.seed(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    rings = 16
    segs = 36
    
    center_v = bm.verts.new((0, 0, height))
    
    grid = []
    for i in range(1, rings + 1):
        u = i / rings
        r = radius * u
        z = height * (1.0 - u * u)
        
        ring = []
        for j in range(segs):
            ang = 2.0 * math.pi * j / segs
            noise1 = 0.08 * radius * math.sin(4 * ang + u * 5)
            noise2 = 0.05 * radius * math.cos(7 * ang - u * 3)
            r_c = max(0.01, r + noise1 + noise2)
            z_c = max(-0.05, z + 0.5 * (noise1 + noise2))
            
            vx = r_c * math.cos(ang)
            vy = r_c * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, z_c)))
        grid.append(ring)

    for j in range(segs):
        j_next = (j + 1) % segs
        bm.faces.new((center_v, grid[0][j], grid[0][j_next]))

    for i in range(rings - 1):
        for j in range(segs):
            j_next = (j + 1) % segs
            bm.faces.new((
                grid[i][j],
                grid[i][j_next],
                grid[i + 1][j_next],
                grid[i + 1][j]
            ))
            
    bot_v = bm.verts.new((0, 0, -0.05))
    last_ring = grid[-1]
    for j in range(segs):
        j_next = (j + 1) % segs
        bm.faces.new((bot_v, last_ring[j_next], last_ring[j]))

    for p in range(40):
        p_ang = random.random() * 2 * math.pi
        p_dist = random.random() * radius * 0.85
        px = p_dist * math.cos(p_ang)
        py = p_dist * math.sin(p_ang)
        pz = height * (1.0 - (p_dist / radius)**2) + 0.02
        
        pr = 0.03 + random.random() * 0.05
        pv0 = bm.verts.new((px, py, pz + pr * 0.8))
        pv1 = bm.verts.new((px + pr, py, pz))
        pv2 = bm.verts.new((px, py + pr, pz))
        pv3 = bm.verts.new((px - pr, py, pz))
        pv4 = bm.verts.new((px, py - pr, pz))
        bm.faces.new((pv0, pv1, pv2))
        bm.faces.new((pv0, pv2, pv3))
        bm.faces.new((pv0, pv3, pv4))
        bm.faces.new((pv0, pv4, pv1))

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

# Build cluster components
m1 = create_mushroom_mesh(
    name="Main_Mushroom",
    cap_radius=1.35,
    cap_height=0.5,
    stem_height=2.5,
    stem_r_base=0.24,
    stem_r_top=0.15,
    tilt=(0.2, 0.08),
    num_gills=80,
    has_ring=True,
    ring_pos=0.82,
    seed=12
)

m2 = create_mushroom_mesh(
    name="Companion_Medium",
    cap_radius=0.75,
    cap_height=0.4,
    stem_height=1.6,
    stem_r_base=0.16,
    stem_r_top=0.10,
    tilt=(-0.25, -0.1),
    num_gills=56,
    has_ring=True,
    ring_pos=0.78,
    seed=45
)
m2.location = (0.9, -0.35, 0.05)
m2.rotation_euler = (math.radians(12), math.radians(-15), math.radians(25))

m3 = create_mushroom_mesh(
    name="Companion_Small",
    cap_radius=0.45,
    cap_height=0.35,
    stem_height=0.95,
    stem_r_base=0.11,
    stem_r_top=0.07,
    tilt=(0.15, -0.2),
    num_gills=40,
    has_ring=False,
    seed=88
)
m3.location = (-0.75, 0.5, 0.02)
m3.rotation_euler = (math.radians(-10), math.radians(18), math.radians(-40))

base = create_base_mound(name="Base_Mound", radius=1.75, height=0.4, seed=99)

col = bpy.context.collection
for o in [m1, m2, m3, base]:
    col.objects.link(o)

bpy.ops.object.select_all(action='DESELECT')
for o in [m1, m2, m3, base]:
    o.select_set(True)

bpy.context.view_layer.objects.active = m1
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Mushroom_Cluster"

for poly in final_obj.data.polygons:
    poly.use_smooth = True

subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2