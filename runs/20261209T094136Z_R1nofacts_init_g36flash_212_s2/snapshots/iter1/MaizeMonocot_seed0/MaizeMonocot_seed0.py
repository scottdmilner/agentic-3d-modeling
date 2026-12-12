import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# Clear existing scene geometry
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

created_objects = []

# ---------------------------------------------------------
# 1. Main Stalk Generator
# ---------------------------------------------------------
def build_stalk(height=2.15, node_heights=None):
    if node_heights is None:
        node_heights = [0.0, 0.12, 0.30, 0.55, 0.85, 1.18, 1.50, 1.80, 2.15]
        
    bm = bmesh.new()
    segments_per_section = 6
    circ_res = 16
    
    all_rings = []
    
    for i in range(len(node_heights) - 1):
        z0 = node_heights[i]
        z1 = node_heights[i+1]
        
        r0 = 0.022 * (1.0 - 0.65 * (z0 / height))
        r1 = 0.022 * (1.0 - 0.65 * (z1 / height))
        
        num_segs = segments_per_section
        is_last_section = (i == len(node_heights) - 2)
        end_idx = num_segs + 1 if is_last_section else num_segs
        
        for s in range(end_idx):
            fac = s / num_segs
            z = z0 + (z1 - z0) * fac
            r = r0 + (r1 - r0) * fac
            
            # Bulge slightly at node rings
            if s == 0 or s == num_segs:
                r *= 1.20
            elif s == 1 or s == num_segs - 1:
                r *= 1.06
                
            # Subtle natural curvature along height
            center_x = 0.018 * math.sin(z * 1.8)
            center_y = 0.012 * math.cos(z * 1.4)
            
            ring_verts = []
            for c in range(circ_res):
                angle = 2 * math.pi * c / circ_res
                r_mod = r
                # Stem groove profile on one side
                if math.cos(angle) > 0.4:
                    r_mod -= r * 0.08 * (math.sin(angle * math.pi) ** 2)
                
                vx = center_x + r_mod * math.cos(angle)
                vy = center_y + r_mod * math.sin(angle)
                vz = z
                ring_verts.append(bm.verts.new((vx, vy, vz)))
            
            all_rings.append(ring_verts)

    for r in range(len(all_rings) - 1):
        ring1 = all_rings[r]
        ring2 = all_rings[r+1]
        for c in range(circ_res):
            c_next = (c + 1) % circ_res
            bm.faces.new([ring1[c], ring1[c_next], ring2[c_next], ring2[c]])
            
    bm.faces.new(reversed(all_rings[0]))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("StalkMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Stalk", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

# ---------------------------------------------------------
# 2. Arching Leaf Generator
# ---------------------------------------------------------
def build_leaf(node_z, attach_angle_rad, length, max_width, initial_tilt_deg, drop_deg, wave_amp, wave_freq, stalk_r):
    bm = bmesh.new()
    
    num_v = 24
    num_u = 7
    
    path_pts = []
    curr_x = 0.0
    curr_z = 0.0
    dt = 1.0 / num_v
    
    alpha_start = math.radians(initial_tilt_deg)
    alpha_end = math.radians(initial_tilt_deg - drop_deg)
    
    for i in range(num_v + 1):
        t = i / num_v
        alpha = alpha_start + (alpha_end - alpha_start) * (t ** 1.35)
        path_pts.append((curr_x, curr_z, alpha))
        step = length * dt
        curr_x += math.cos(alpha) * step
        curr_z += math.sin(alpha) * step
        
    grid_verts = []
    sheath_frac = 0.12
    
    for v in range(num_v + 1):
        t = v / num_v
        px, pz, alpha = path_pts[v]
        
        if t < sheath_frac:
            st = t / sheath_frac
            w = stalk_r * 1.35 * (1.0 - st) + max_width * st
            is_sheath = True
        else:
            st = (t - sheath_frac) / (1.0 - sheath_frac)
            w = max_width * math.sin(math.pi * (st ** 0.52))
            is_sheath = False
            
        row = []
        for u in range(num_u):
            u_norm = (u / (num_u - 1)) - 0.5
            
            if is_sheath and t < sheath_frac * 0.7:
                wrap_angle = u_norm * math.radians(210)
                r = stalk_r + 0.0015 + (1.0 - t / sheath_frac) * 0.0025
                vx = r * math.cos(wrap_angle)
                vy = r * math.sin(wrap_angle)
                vz = t * length * 0.75
            else:
                vy = u_norm * w
                v_depth = 0.012 * (1.0 - (2 * abs(u_norm)) ** 1.8) * (w / (max_width + 1e-5))
                
                edge_factor = (2 * abs(u_norm)) ** 2.2
                ripple = wave_amp * math.sin(t * wave_freq * 2 * math.pi) * edge_factor
                
                dz_total = v_depth + ripple
                norm_x = -math.sin(alpha)
                norm_z = math.cos(alpha)
                
                vx = px + norm_x * dz_total
                vz = pz + norm_z * dz_total
                
            row.append(bm.verts.new((vx, vy, vz)))
        grid_verts.append(row)
        
    for v in range(num_v):
        for u in range(num_u - 1):
            v1 = grid_verts[v][u]
            v2 = grid_verts[v][u+1]
            v3 = grid_verts[v+1][u+1]
            v4 = grid_verts[v+1][u]
            bm.faces.new([v1, v2, v3, v4])
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("LeafMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Leaf", mesh)
    bpy.context.collection.objects.link(obj)
    
    stalk_cx = 0.018 * math.sin(node_z * 1.8)
    stalk_cy = 0.012 * math.cos(node_z * 1.4)
    
    obj.location = (stalk_cx, stalk_cy, node_z)
    obj.rotation_euler = (0, 0, attach_angle_rad)
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0012
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2
    
    return obj

# ---------------------------------------------------------
# 3. Corn Ear Generator (Cob, Kernels, Husks, Silk)
# ---------------------------------------------------------
def build_corn_ear(is_open=True):
    bm_cob = bmesh.new()
    cob_length = 0.18
    cob_radius = 0.022
    
    num_rows_around = 14
    num_rows_length = 20
    
    # Generate individual kernel boxes
    for r in range(num_rows_length):
        st = r / (num_rows_length - 1)
        rad_fac = math.sin(math.pi * (0.08 + 0.84 * st)) ** 0.4
        curr_r = cob_radius * rad_fac
        z = st * cob_length
        
        kw = 2 * math.pi * curr_r / num_rows_around * 0.82
        kh = cob_length / num_rows_length * 0.82
        kd = 0.007
        
        for c in range(num_rows_around):
            angle = (c + (0.5 if r % 2 == 1 else 0.0)) * (2 * math.pi / num_rows_around)
            kx = curr_r * math.cos(angle)
            ky = curr_r * math.sin(angle)
            kz = z
            
            rot_m = Matrix.Rotation(angle, 4, 'Z')
            trans_m = Matrix.Translation((kx, ky, kz))
            scale_m = Matrix.Diagonal((kd, kw, kh, 1.0))
            transform = trans_m @ rot_m @ scale_m
            
            bmesh.ops.create_cube(bm_cob, size=1.0, matrix=transform)

    mesh_cob = bpy.data.meshes.new("EarKernels")
    bm_cob.to_mesh(mesh_cob)
    bm_cob.free()
    obj_kernels = bpy.data.objects.new("EarKernels", mesh_cob)
    bpy.context.collection.objects.link(obj_kernels)
    
    mod_subk = obj_kernels.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_subk.levels = 1

    # Generate Husks
    bm_husk = bmesh.new()
    num_husks = 7
    for i in range(num_husks):
        h_angle = i * (2 * math.pi / num_husks) + 0.25
        num_hu = 5
        num_hv = 14
        h_len = cob_length * (1.28 if is_open else 1.15)
        h_width = 0.034
        
        grid_verts = []
        for hv in range(num_hv + 1):
            t = hv / num_hv
            if is_open and t > 0.45 and (i % 2 == 0 or i == 0):
                flare = ((t - 0.45) ** 1.6) * 0.065
                r = cob_radius + 0.004 + flare
                z = t * h_len * 0.92
                w = h_width * math.sin(math.pi * (t ** 0.65))
            else:
                r = cob_radius + 0.003 + (1.0 - t) * 0.003
                z = t * h_len
                w = h_width * math.sin(math.pi * (t ** 0.5))
                
            row = []
            for hu in range(num_hu):
                u_norm = (hu / (num_hu - 1)) - 0.5
                curr_angle = h_angle + u_norm * (w / r)
                vx = r * math.cos(curr_angle)
                vy = r * math.sin(curr_angle)
                vz = z
                row.append(bm_husk.verts.new((vx, vy, vz)))
            grid_verts.append(row)
            
        for hv in range(num_hv):
            for hu in range(num_hu - 1):
                bm_husk.faces.new([grid_verts[hv][hu], grid_verts[hv][hu+1], grid_verts[hv+1][hu+1], grid_verts[hv+1][hu]])
                
    bmesh.ops.recalc_face_normals(bm_husk, faces=bm_husk.faces)
    mesh_husk = bpy.data.meshes.new("EarHusk")
    bm_husk.to_mesh(mesh_husk)
    bm_husk.free()
    obj_husk = bpy.data.objects.new("EarHusk", mesh_husk)
    bpy.context.collection.objects.link(obj_husk)
    
    mod_solh = obj_husk.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solh.thickness = 0.001
    
    # Generate Silks
    bm_silk = bmesh.new()
    num_silks = 36
    for s in range(num_silks):
        start_angle = random.uniform(0, 2 * math.pi)
        start_r = random.uniform(0.003, cob_radius * 0.75)
        sx = start_r * math.cos(start_angle)
        sy = start_r * math.sin(start_angle)
        sz = cob_length * 0.88
        
        silk_len = random.uniform(0.12, 0.18)
        droop_dir = random.uniform(0, 2 * math.pi)
        num_s_segs = 6
        
        for k in range(num_s_segs):
            st1 = k / num_s_segs
            st2 = (k + 1) / num_s_segs
            
            z1 = sz + st1 * silk_len * 0.25 - (st1 ** 2) * silk_len * 0.75
            x1 = sx + math.cos(droop_dir) * (st1 ** 1.3) * silk_len * 0.45
            y1 = sy + math.sin(droop_dir) * (st1 ** 1.3) * silk_len * 0.45
            
            z2 = sz + st2 * silk_len * 0.25 - (st2 ** 2) * silk_len * 0.75
            x2 = sx + math.cos(droop_dir) * (st2 ** 1.3) * silk_len * 0.45
            y2 = sy + math.sin(droop_dir) * (st2 ** 1.3) * silk_len * 0.45
            
            v1 = bm_silk.verts.new((x1, y1, z1))
            v2 = bm_silk.verts.new((x1 + 0.0008, y1, z1))
            v3 = bm_silk.verts.new((x2, y2, z2))
            v4 = bm_silk.verts.new((x2 + 0.0008, y2, z2))
            bm_silk.faces.new([v1, v2, v4, v3])

    mesh_silk = bpy.data.meshes.new("EarSilk")
    bm_silk.to_mesh(mesh_silk)
    bm_silk.free()
    obj_silk = bpy.data.objects.new("EarSilk", mesh_silk)
    bpy.context.collection.objects.link(obj_silk)

    # Shank Stem
    bm_shank = bmesh.new()
    bmesh.ops.create_cone(
        bm_shank,
        cap_ends=True,
        cap_tris=False,
        segments=10,
        radius1=0.006,
        radius2=0.009,
        depth=0.07
    )
    for v in bm_shank.verts:
        v.co.z += 0.035
    mesh_shank = bpy.data.meshes.new("EarShank")
    bm_shank.to_mesh(mesh_shank)
    bm_shank.free()
    obj_shank = bpy.data.objects.new("EarShank", mesh_shank)
    bpy.context.collection.objects.link(obj_shank)

    # Apply modifiers and join into one ear object
    for o in [obj_kernels, obj_husk, obj_silk, obj_shank]:
        bpy.context.view_layer.objects.active = o
        for mod in list(o.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                pass
            
    bpy.ops.object.select_all(action='DESELECT')
    for o in [obj_kernels, obj_husk, obj_silk, obj_shank]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj_kernels
    bpy.ops.object.join()
    
    ear_main = bpy.context.active_object
    ear_main.name = "Corn_Ear"
    return ear_main

# ---------------------------------------------------------
# 4. Top Tassel Generator
# ---------------------------------------------------------
def build_tassel(top_z):
    bm = bmesh.new()
    
    stem_h = 0.35
    num_stem_segs = 10
    circ_res = 8
    
    stem_rings = []
    for i in range(num_stem_segs + 1):
        t = i / num_stem_segs
        z = top_z + t * stem_h
        r = 0.006 * (1.0 - 0.55 * t)
        ring = []
        for c in range(circ_res):
            a = 2 * math.pi * c / circ_res
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        stem_rings.append(ring)
        
    for i in range(num_stem_segs):
        for c in range(circ_res):
            c_next = (c + 1) % circ_res
            bm.faces.new([stem_rings[i][c], stem_rings[i][c_next], stem_rings[i+1][c_next], stem_rings[i+1][c]])
            
    # Lateral branches
    num_branches = 12
    for b in range(num_branches):
        b_angle = b * (2 * math.pi / num_branches) + random.uniform(-0.12, 0.12)
        attach_t = random.uniform(0.04, 0.32)
        attach_z = top_z + attach_t * stem_h
        
        branch_len = random.uniform(0.18, 0.26)
        num_b_pts = 8
        
        prev_ring = None
        for p in range(num_b_pts + 1):
            pt = p / num_b_pts
            radial_dist = pt * branch_len * math.cos(math.radians(28 - 45 * pt))
            bz = attach_z + pt * branch_len * math.sin(math.radians(28 - 45 * pt)) - (pt ** 2) * 0.04
            
            bx = radial_dist * math.cos(b_angle)
            by = radial_dist * math.sin(b_angle)
            
            br_r = 0.0022 * (1.0 - 0.6 * pt)
            
            curr_ring = []
            for c in range(4):
                ca = 2 * math.pi * c / 4
                curr_ring.append(bm.verts.new((bx + br_r * math.cos(ca), by + br_r * math.sin(ca), bz)))
                
            if prev_ring:
                for c in range(4):
                    c_next = (c + 1) % 4
                    bm.faces.new([prev_ring[c], prev_ring[c_next], curr_ring[c_next], curr_ring[c]])
            prev_ring = curr_ring
            
            # Anther / Spikelet textured clusters
            if p >= 2:
                sp_matrix = Matrix.Translation((bx, by, bz))
                scale_m = Matrix.Diagonal((0.003, 0.003, 0.006, 1.0))
                bmesh.ops.create_cube(bm, size=1.0, matrix=sp_matrix @ scale_m)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("TasselMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Tassel", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

# ---------------------------------------------------------
# Assembly of Full Maize Plant
# ---------------------------------------------------------
node_heights = [0.0, 0.12, 0.30, 0.55, 0.85, 1.18, 1.50, 1.80, 2.15]

# 1. Main stalk
stalk_obj = build_stalk(height=2.15, node_heights=node_heights)
created_objects.append(stalk_obj)

# 2. Alternating Leaves
leaf_configs = [
    # (node_z, attach_angle_deg, length, max_width, tilt, drop, wave_amp, wave_freq)
    (node_heights[1], 0,    0.65, 0.065, 30, 70, 0.010, 2.5),
    (node_heights[2], 165,  0.80, 0.085, 38, 75, 0.014, 3.0),
    (node_heights[3], 335,  0.95, 0.105, 42, 80, 0.018, 3.2),
    (node_heights[4], 150,  1.10, 0.120, 48, 85, 0.022, 3.5),
    (node_heights[5], 325,  1.02, 0.110, 52, 75, 0.020, 3.5),
    (node_heights[6], 140,  0.88, 0.095, 58, 65, 0.016, 3.0),
    (node_heights[7], 310,  0.72, 0.075, 64, 55, 0.012, 2.5),
    (node_heights[8], 130,  0.50, 0.055, 70, 45, 0.008, 2.0),
]

for nz, angle_deg, l, w, tilt, drop, w_amp, w_freq in leaf_configs:
    r_at_z = 0.022 * (1.0 - 0.65 * (nz / 2.15))
    l_obj = build_leaf(nz, math.radians(angle_deg), l, w, tilt, drop, w_amp, w_freq, r_at_z)
    created_objects.append(l_obj)

# 3. Corn Ears (One open ear showing kernels, one smaller closed ear)
ear1 = build_corn_ear(is_open=True)
leaf4_angle = math.radians(150)
stalk_x1 = 0.018 * math.sin(0.85 * 1.8)
stalk_y1 = 0.012 * math.cos(0.85 * 1.4)
ear1.location = (stalk_x1, stalk_y1, 0.85)
ear1.rotation_euler = (math.radians(35) * math.sin(leaf4_angle), -math.radians(35) * math.cos(leaf4_angle), leaf4_angle)
created_objects.append(ear1)

ear2 = build_corn_ear(is_open=False)
ear2.scale = (0.8, 0.8, 0.8)
leaf3_angle = math.radians(335)
stalk_x2 = 0.018 * math.sin(0.55 * 1.8)
stalk_y2 = 0.012 * math.cos(0.55 * 1.4)
ear2.location = (stalk_x2, stalk_y2, 0.55)
ear2.rotation_euler = (math.radians(38) * math.sin(leaf3_angle), -math.radians(38) * math.cos(leaf3_angle), leaf3_angle)
created_objects.append(ear2)

# 4. Top Tassel
tassel_obj = build_tassel(top_z=2.15)
created_objects.append(tassel_obj)

# ---------------------------------------------------------
# Apply all modifiers and join into a single final mesh object
# ---------------------------------------------------------
for obj in created_objects:
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass

bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = stalk_obj
bpy.ops.object.join()

final_plant = bpy.context.active_object
final_plant.name = "Maize_Plant"
final_plant.location = (0, 0, 0)

# Smooth shading
bpy.ops.object.shade_smooth()