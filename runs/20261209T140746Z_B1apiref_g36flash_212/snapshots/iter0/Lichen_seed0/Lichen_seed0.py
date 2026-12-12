import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_lobe_template(length, width, nu=9, nv=13, 
                        ruffle_amp=0.1, ruffle_freq=3.0, 
                        curl=0.15, notch_depth=0.15, notch_freq=2.0,
                        seed=0):
    lrng = random.Random(seed)
    p1 = lrng.uniform(0, math.tau)
    p2 = lrng.uniform(0, math.tau)
    
    verts = []
    grid = []
    for i in range(nu):
        u = i / (nu - 1)
        row = []
        for j in range(nv):
            v_norm = (j / (nv - 1)) * 2.0 - 1.0
            
            # Fan expansion out from base stem (u=0)
            w_factor = math.pow(u, 0.65) * (0.25 + 0.75 * math.sin(u * math.pi * 0.75))
            # Notches/lobing along outer margin
            edge_notch = 1.0 - notch_depth * math.pow(u, 1.4) * (0.5 + 0.5 * math.cos(v_norm * math.pi * notch_freq))
            
            x = v_norm * (width * 0.5) * w_factor * edge_notch
            y = u * length
            
            # Z displacement: arching, edge curl, and organic undulation/ruffles
            z_arch = math.sin(u * math.pi * 0.5) * 0.08 * length
            z_curl = (v_norm ** 2) * curl * u * length
            z_wave = ruffle_amp * length * math.pow(u, 0.7) * (
                math.sin(v_norm * math.pi * ruffle_freq + p1) +
                0.4 * math.sin(u * math.pi * 3.5 + v_norm * 2.5 + p2)
            )
            z = z_arch + z_curl + z_wave + (lrng.uniform(-0.01, 0.01) * u * length)
            
            idx = len(verts)
            verts.append(Vector((x, y, z)))
            row.append(idx)
        grid.append(row)
        
    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append([
                grid[i][j],
                grid[i+1][j],
                grid[i+1][j+1],
                grid[i][j+1]
            ])
    return verts, faces

def build_cup_template(radius, height, segs=12):
    verts = []
    faces = []
    # 0: center inside disc
    verts.append(Vector((0, 0, height * 0.2))) 
    
    # Ring 1: Inner cup base
    for s in range(segs):
        a = (s / segs) * math.tau
        r = radius * 0.65
        verts.append(Vector((r * math.cos(a), r * math.sin(a), height * 0.3)))
        
    # Ring 2: Rim top
    for s in range(segs):
        a = (s / segs) * math.tau
        r = radius
        verts.append(Vector((r * math.cos(a), r * math.sin(a), height)))
        
    # Ring 3: Outer base stem
    for s in range(segs):
        a = (s / segs) * math.tau
        r = radius * 0.45
        verts.append(Vector((r * math.cos(a), r * math.sin(a), 0)))
        
    # Faces: inner floor fan
    for s in range(segs):
        s_next = (s + 1) % segs
        faces.append([0, 1 + s, 1 + s_next])
        
    # Inner wall: Ring 1 to Ring 2
    for s in range(segs):
        s_next = (s + 1) % segs
        v1 = 1 + s
        v2 = 1 + s_next
        v3 = (1 + segs) + s_next
        v4 = (1 + segs) + s
        faces.append([v1, v2, v3, v4])
        
    # Outer wall: Ring 2 to Ring 3
    for s in range(segs):
        s_next = (s + 1) % segs
        v1 = (1 + segs) + s
        v2 = (1 + segs) + s_next
        v3 = (1 + 2 * segs) + s_next
        v4 = (1 + 2 * segs) + s
        faces.append([v1, v2, v3, v4])
        
    # Bottom cap
    verts.append(Vector((0, 0, -0.01)))
    b_idx = len(verts) - 1
    for s in range(segs):
        s_next = (s + 1) % segs
        v1 = (1 + 2 * segs) + s
        v2 = (1 + 2 * segs) + s_next
        faces.append([b_idx, v2, v1])
        
    return verts, faces

def build_granule_template(radius, segs=6):
    verts = [Vector((0, 0, radius)), Vector((0, 0, -radius))]
    faces = []
    for s in range(segs):
        a = (s / segs) * math.tau
        r = radius * (0.85 + 0.3 * math.sin(s * 3))
        z = radius * 0.25 * math.cos(s * 2)
        verts.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    top = 0
    bot = 1
    for s in range(segs):
        s_n = (s + 1) % segs
        faces.append([top, 2 + s, 2 + s_n])
        faces.append([bot, 2 + s_n, 2 + s])
    return verts, faces

def create_lichen_model():
    clear_scene()
    
    bm = bmesh.new()
    rng = random.Random(101)

    def add_transformed_patch(bm_target, verts_local, faces_local, transform_mat):
        v_map = {}
        for idx, v_co in enumerate(verts_local):
            world_co = transform_mat @ v_co
            v_map[idx] = bm_target.verts.new(world_co)
        for face_indices in faces_local:
            bm_target.faces.new([v_map[i] for i in face_indices])

    # Concentric rings of ruffled thallus lobes forming a rosette
    layers = [
        # (r_min, r_max, count, len_range, width_range, tilt_deg_range, ruffle_amp_range)
        (1.25, 1.85, 28, (1.0, 1.4), (0.65, 0.95), (8, 22), (0.08, 0.16)),   # Outer ring
        (0.75, 1.30, 30, (0.75, 1.1), (0.55, 0.80), (16, 32), (0.10, 0.18)),  # Mid-outer ring
        (0.35, 0.80, 26, (0.55, 0.85), (0.45, 0.65), (24, 42), (0.12, 0.20)),  # Mid-inner ring
        (0.08, 0.42, 20, (0.38, 0.60), (0.35, 0.50), (32, 58), (0.15, 0.24)),  # Center core
    ]

    lobe_id = 0
    for r_min, r_max, count, (l_min, l_max), (w_min, w_max), (t_min, t_max), (rf_min, rf_max) in layers:
        base_angles = [(i / count) * math.tau for i in range(count)]
        for angle_base in base_angles:
            lobe_id += 1
            angle = angle_base + rng.uniform(-0.14, 0.14)
            dist = rng.uniform(r_min, r_max)
            
            pos_x = math.cos(angle) * dist
            pos_y = math.sin(angle) * dist
            pos_z = rng.uniform(0.0, 0.08) * (2.0 - dist)
            
            length = rng.uniform(l_min, l_max)
            width = rng.uniform(w_min, w_max)
            ruffle_amp = rng.uniform(rf_min, rf_max)
            ruffle_freq = rng.uniform(2.5, 4.2)
            notch_depth = rng.uniform(0.12, 0.26)
            
            verts_loc, faces_loc = build_lobe_template(
                length=length, width=width, nu=9, nv=13,
                ruffle_amp=ruffle_amp, ruffle_freq=ruffle_freq,
                curl=rng.uniform(0.12, 0.28), notch_depth=notch_depth,
                notch_freq=rng.choice([1.5, 2.0, 2.5]), seed=lobe_id
            )
            
            tilt = math.radians(rng.uniform(t_min, t_max))
            roll = math.radians(rng.uniform(-14, 14))
            yaw = angle - math.pi * 0.5
            
            rot_mat = Euler((tilt, roll, yaw), 'XZY').to_matrix().to_4x4()
            trans_mat = Matrix.Translation(Vector((pos_x, pos_y, pos_z)))
            matrix = trans_mat @ rot_mat
            
            add_transformed_patch(bm, verts_loc, faces_loc, matrix)

    # Fruiting bodies (Apothecia cups)
    for c_i in range(50):
        dist = rng.uniform(0.1, 1.05)
        angle = rng.uniform(0, math.tau)
        cup_r = rng.uniform(0.045, 0.13) * (1.15 - dist * 0.45)
        cup_h = cup_r * rng.uniform(0.6, 0.85)
        
        pos_x = math.cos(angle) * dist
        pos_y = math.sin(angle) * dist
        pos_z = rng.uniform(0.04, 0.18) * (1.1 - dist * 0.4)
        
        c_verts, c_faces = build_cup_template(cup_r, cup_h, segs=12)
        
        tilt_x = math.radians(rng.uniform(-25, 25))
        tilt_y = math.radians(rng.uniform(-25, 25))
        rot_z = rng.uniform(0, math.tau)
        
        rot_mat = Euler((tilt_x, tilt_y, rot_z), 'XYZ').to_matrix().to_4x4()
        trans_mat = Matrix.Translation(Vector((pos_x, pos_y, pos_z)))
        
        add_transformed_patch(bm, c_verts, c_faces, trans_mat @ rot_mat)

    # Isidia / Soredia granules
    for g_i in range(140):
        dist = rng.uniform(0.05, 0.75)
        angle = rng.uniform(0, math.tau)
        g_r = rng.uniform(0.012, 0.026)
        
        pos_x = math.cos(angle) * dist + rng.uniform(-0.04, 0.04)
        pos_y = math.sin(angle) * dist + rng.uniform(-0.04, 0.04)
        pos_z = rng.uniform(0.03, 0.16)
        
        g_verts, g_faces = build_granule_template(g_r)
        trans_mat = Matrix.Translation(Vector((pos_x, pos_y, pos_z)))
        add_transformed_patch(bm, g_verts, g_faces, trans_mat)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh_data = bpy.data.meshes.new("Lichen_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()
    
    obj = bpy.data.objects.new("Lichen_Growth", mesh_data)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Modifiers for organic sheet volume & smooth curvature
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.026
    sol_mod.offset = -0.4
    sol_mod.use_rim = True
    
    sub_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2
    
    bpy.ops.object.shade_smooth()

create_lichen_model()