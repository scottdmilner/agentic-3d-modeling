import bpy
import bmesh
import math
from mathutils import Vector
import random

# Set seed for reproducible organic variation
random.seed(42)

def clear_scene():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)

def add_spine(bm, base_pos, direction, length, r_base, r_tip=0.0006, segs_circle=5, segs_length=3, curve_vec=None, curve_mag=0.0):
    dir_norm = direction.normalized()
    if abs(dir_norm.z) < 0.9:
        x_axis = dir_norm.cross(Vector((0, 0, 1))).normalized()
    else:
        x_axis = dir_norm.cross(Vector((1, 0, 0))).normalized()
    y_axis = dir_norm.cross(x_axis).normalized()
    
    rings_verts = []
    for i in range(segs_length + 1):
        t = i / segs_length
        r = r_base * ((1.0 - t) ** 0.7) + r_tip * (t ** 0.7)
        pos = base_pos + dir_norm * (length * t)
        if curve_vec and curve_mag > 0:
            pos += curve_vec * (curve_mag * (t ** 2) * length)
            
        ring = []
        for j in range(segs_circle):
            angle = 2.0 * math.pi * j / segs_circle
            offset = (x_axis * math.cos(angle) + y_axis * math.sin(angle)) * r
            v = bm.verts.new(pos + offset)
            ring.append(v)
        rings_verts.append(ring)
        
    tip_pos = base_pos + dir_norm * length
    if curve_vec and curve_mag > 0:
        tip_pos += curve_vec * (curve_mag * length)
    v_tip = bm.verts.new(tip_pos)
    
    # Side faces
    for i in range(segs_length):
        r1 = rings_verts[i]
        r2 = rings_verts[i+1]
        for j in range(segs_circle):
            j_next = (j + 1) % segs_circle
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = True
            
    # Tip faces
    r_last = rings_verts[-1]
    for j in range(segs_circle):
        j_next = (j + 1) % segs_circle
        f = bm.faces.new([r_last[j], r_last[j_next], v_tip])
        f.smooth = True
        
    # Base face cap
    f_base = bm.faces.new(list(reversed(rings_verts[0])))
    f_base.smooth = True

def add_areole_tuft(bm, pos, normal, radius=0.038, height=0.016):
    dir_norm = normal.normalized()
    if abs(dir_norm.z) < 0.9:
        x_axis = dir_norm.cross(Vector((0, 0, 1))).normalized()
    else:
        x_axis = dir_norm.cross(Vector((1, 0, 0))).normalized()
    y_axis = dir_norm.cross(x_axis).normalized()
    
    segs = 8
    center_v = bm.verts.new(pos + dir_norm * height)
    ring_verts = []
    for j in range(segs):
        angle = 2.0 * math.pi * j / segs
        offset = (x_axis * math.cos(angle) + y_axis * math.sin(angle)) * radius
        v = bm.verts.new(pos + offset)
        ring_verts.append(v)
        
    for j in range(segs):
        j_next = (j + 1) % segs
        f = bm.faces.new([ring_verts[j], ring_verts[j_next], center_v])
        f.smooth = True

def build_cactus():
    clear_scene()
    bm = bmesh.new()
    
    # Cactus Body Parameters
    N_ribs = 16
    num_sectors = N_ribs * 10  # 160 horizontal divisions
    num_rings = 40            # 40 vertical divisions
    H = 1.35                   # total height
    R_max = 1.05               # max radius (squat barrel profile)
    A_rib = 0.12               # rib depth amplitude
    
    # Profile height function
    def profile_r(u):
        base_r = math.sin(math.pi * u)**0.38
        if u < 0.08:
            base_r *= (u / 0.08)**0.5
        if u > 0.94:
            base_r *= ((1.0 - u) / 0.06)**0.4
        return R_max * max(0.01, base_r)

    def profile_z(u):
        z_linear = (u - 0.5) * H
        # apical depression at center top
        if u > 0.82:
            dip = 0.14 * ((u - 0.82) / 0.18)**2
            return z_linear - dip
        return z_linear

    # Generate body vertex grid
    grid_verts = []
    for i in range(num_rings + 1):
        u = i / num_rings
        r_prof = profile_r(u)
        z = profile_z(u)
        
        ring = []
        for j in range(num_sectors):
            theta = 2.0 * math.pi * j / num_sectors
            # Rib shape with sharp crests and deep valleys
            cos_rib = math.cos(N_ribs * theta)
            rib_factor = cos_rib + 0.18 * math.cos(2 * N_ribs * theta)
            r = r_prof * (1.0 + A_rib * rib_factor)
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            
            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid_verts.append(ring)
        
    # Top and bottom center vertices
    v_bottom_center = bm.verts.new((0, 0, profile_z(0.0)))
    v_top_center = bm.verts.new((0, 0, profile_z(1.0) - 0.02))
    
    # Body Quads
    for i in range(num_rings):
        r1 = grid_verts[i]
        r2 = grid_verts[i+1]
        for j in range(num_sectors):
            j_next = (j + 1) % num_sectors
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = True
            
    # Cap bottom and top
    r_first = grid_verts[0]
    r_last = grid_verts[-1]
    for j in range(num_sectors):
        j_next = (j + 1) % num_sectors
        f_b = bm.faces.new([v_bottom_center, r_first[j_next], r_first[j]])
        f_t = bm.faces.new([v_top_center, r_last[j], r_last[j_next]])
        f_b.smooth = True
        f_t.smooth = True
        
    # Areoles and Spines Generation along Ribs
    num_areoles_per_rib = 14
    for k in range(N_ribs):
        theta_k = k * 2.0 * math.pi / N_ribs
        
        for a_idx in range(num_areoles_per_rib):
            u = 0.14 + (0.79 * a_idx / (num_areoles_per_rib - 1))
            
            r_prof = profile_r(u)
            z_pos = profile_z(u)
            
            rib_factor = 1.0 + 0.18
            r_peak = r_prof * (1.0 + A_rib * rib_factor)
            
            x_a = r_peak * math.cos(theta_k)
            y_a = r_peak * math.sin(theta_k)
            pos_a = Vector((x_a, y_a, z_pos))
            
            # Surface Normal vector calculation
            u_eps = 0.01
            r_plus = profile_r(u + u_eps) * (1.0 + A_rib * rib_factor)
            r_minus = profile_r(u - u_eps) * (1.0 + A_rib * rib_factor)
            dr_du = (r_plus - r_minus) / (2.0 * u_eps * H)
            
            rad_dir = Vector((math.cos(theta_k), math.sin(theta_k), 0.0))
            norm_vec = (rad_dir - Vector((0, 0, dr_du))).normalized()
            
            up_dir = Vector((0, 0, 1))
            t_up = (up_dir - up_dir.dot(norm_vec) * norm_vec).normalized()
            t_side = norm_vec.cross(t_up).normalized()
            
            # Woolly Areole Tuft Pad
            add_areole_tuft(bm, pos_a, norm_vec, radius=0.035, height=0.015)
            
            # 1. Primary Central Spine
            sp_dir = (norm_vec - t_up * 0.2 + (random.random() - 0.5) * 0.1 * t_side).normalized()
            add_spine(bm, pos_a, sp_dir, length=0.28, r_base=0.014, segs_circle=5, segs_length=3, curve_vec=-t_up, curve_mag=0.15)
            
            # 2. Secondary Upper Central Spine
            sp_dir_up = (norm_vec + t_up * 0.35 + (random.random() - 0.5) * 0.1 * t_side).normalized()
            add_spine(bm, pos_a, sp_dir_up, length=0.22, r_base=0.012, segs_circle=5, segs_length=3, curve_vec=t_up, curve_mag=0.1)

            # 3. Radial Spines Cluster
            num_radials = 9
            for r_i in range(num_radials):
                phi = 2.0 * math.pi * r_i / num_radials + (random.random() - 0.5) * 0.15
                rad_tangent = math.cos(phi) * t_side + math.sin(phi) * t_up
                spine_dir = (rad_tangent * 0.9 + norm_vec * 0.25).normalized()
                sp_len = 0.16 + 0.08 * random.random()
                add_spine(bm, pos_a, spine_dir, length=sp_len, r_base=0.0085, segs_circle=4, segs_length=3, curve_vec=-norm_vec, curve_mag=0.08)

    # Dense Apical Crown Spines (Top Center)
    crown_center = Vector((0.0, 0.0, profile_z(0.96)))
    num_crown_spines = 60
    for c_i in range(num_crown_spines):
        r_c = 0.18 * math.sqrt(random.random())
        phi_c = 2.0 * math.pi * random.random()
        pos_c = crown_center + Vector((r_c * math.cos(phi_c), r_c * math.sin(phi_c), random.random() * 0.03))
        
        dir_c = (Vector((0, 0, 1)) + 0.45 * Vector((math.cos(phi_c), math.sin(phi_c), 0))).normalized()
        sp_len = 0.22 + 0.14 * random.random()
        add_spine(bm, pos_c, dir_c, length=sp_len, r_base=0.011, segs_circle=4, segs_length=3, curve_vec=Vector((math.cos(phi_c), math.sin(phi_c), 0)), curve_mag=0.1)

    # Recalculate Normals & Finalize Mesh
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("GlobularBarrelCactusMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("GlobularBarrelCactus", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

build_cactus()