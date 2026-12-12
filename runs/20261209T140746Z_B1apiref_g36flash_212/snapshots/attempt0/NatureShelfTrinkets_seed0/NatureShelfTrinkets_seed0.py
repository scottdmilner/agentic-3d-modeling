import bpy
import bmesh
import math
import mathutils

def reset_scene():
    bpy.context.scene.cursor.location = (0, 0, 0)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def build_trinket():
    reset_scene()
    
    # -------------------------------------------------------------
    # 1. UPPER DISC (Light Cream/Beige Oval with Zen/Tree Ring Ridges)
    # -------------------------------------------------------------
    Rx_upper = 1.3
    Ry_upper = 0.95
    H_base_upper = 0.10
    H_dome_upper = 0.12
    A_ripple = 0.022
    
    N_rings_top = 140
    N_sectors = 160
    
    verts_u = []
    faces_u = []
    
    # Center vert of upper disc top surface
    cx_off, cy_off = 0.06, -0.04
    r_center = math.sqrt((cx_off / Rx_upper)**2 + (cy_off / Ry_upper)**2)
    w_center = math.sin(r_center * 2.0 * math.pi * 16.0)
    z_center = H_base_upper + H_dome_upper + A_ripple * w_center
    verts_u.append((0.0, 0.0, z_center))
    
    # Top surface concentric rings
    for i in range(1, N_rings_top + 1):
        u = i / N_rings_top
        dome = math.cos(u * math.pi * 0.46)
        
        # Fade out ripples near the center core and at outer edge rim
        fade_inner = min(1.0, u / 0.04)
        fade_outer = math.cos(u * math.pi * 0.5) ** 1.2
        ridge_fade = fade_inner * fade_outer
        
        for j in range(N_sectors):
            theta = 2.0 * math.pi * j / N_sectors
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            
            x = u * Rx_upper * cos_t
            y = u * Ry_upper * sin_t
            
            # Eccentric radius for subtle organic ring pattern
            dx = (x - cx_off) / Rx_upper
            dy = (y - cy_off) / Ry_upper
            r_ecc = math.sqrt(dx * dx + dy * dy)
            
            # Concentric ripples (primary + secondary harmonic)
            freq1 = 16.0
            freq2 = 32.0
            wave1 = math.sin(r_ecc * 2.0 * math.pi * freq1)
            wave2 = 0.25 * math.sin(r_ecc * 2.0 * math.pi * freq2)
            
            # Carved zen groove profile
            ridge = math.copysign(abs(wave1)**0.85, wave1) + wave2
            z = H_base_upper + H_dome_upper * dome + A_ripple * ridge * ridge_fade
            verts_u.append((x, y, z))
            
    # Connect top surface center
    for j in range(N_sectors):
        j_next = (j + 1) % N_sectors
        faces_u.append([0, 1 + j_next, 1 + j])
        
    # Connect top surface rings
    for i in range(1, N_rings_top):
        r1 = 1 + (i - 1) * N_sectors
        r2 = 1 + i * N_sectors
        for j in range(N_sectors):
            j_next = (j + 1) % N_sectors
            faces_u.append([r1 + j, r1 + j_next, r2 + j_next, r2 + j])
            
    # Rounded outer rim and bottom of upper disc
    rim_top_start = 1 + (N_rings_top - 1) * N_sectors
    z_bottom_upper = 0.08
    
    rim_profile = [
        (1.015, H_base_upper * 0.75),
        (1.025, H_base_upper * 0.40),
        (1.020, z_bottom_upper),
        (0.960, z_bottom_upper)
    ]
    
    prev_ring = rim_top_start
    curr_idx = len(verts_u)
    
    for r_scale, z_val in rim_profile:
        ring_start = curr_idx
        for j in range(N_sectors):
            theta = 2.0 * math.pi * j / N_sectors
            x = r_scale * Rx_upper * math.cos(theta)
            y = r_scale * Ry_upper * math.sin(theta)
            verts_u.append((x, y, z_val))
            
        for j in range(N_sectors):
            j_next = (j + 1) % N_sectors
            faces_u.append([prev_ring + j, prev_ring + j_next, ring_start + j_next, ring_start + j])
            
        prev_ring = ring_start
        curr_idx += N_sectors
        
    # Upper disc bottom cap center
    upper_bottom_center = len(verts_u)
    verts_u.append((0.0, 0.0, z_bottom_upper))
    for j in range(N_sectors):
        j_next = (j + 1) % N_sectors
        faces_u.append([prev_ring + j, prev_ring + j_next, upper_bottom_center])
        
    mesh_upper = bpy.data.meshes.new("UpperDiscMesh")
    mesh_upper.from_pydata(verts_u, [], faces_u)
    mesh_upper.update()
    
    obj_upper = bpy.data.objects.new("UpperDisc", mesh_upper)
    bpy.context.collection.objects.link(obj_upper)
    
    # -------------------------------------------------------------
    # 2. BASE DISC (Slightly Smaller Dark Base Oval)
    # -------------------------------------------------------------
    Rx_base = 1.15
    Ry_base = 0.84
    z_base_min = 0.0
    z_base_max = 0.085
    
    N_rings_base = 50
    verts_b = []
    faces_b = []
    
    # Top face center of base disc
    verts_b.append((0.0, 0.0, z_base_max))
    
    # Top surface of base disc
    for i in range(1, N_rings_base + 1):
        u = i / N_rings_base
        if u <= 0.85:
            z = z_base_max
        else:
            t = (u - 0.85) / 0.15
            z = z_base_max - 0.015 * (t * t)
            
        for j in range(N_sectors):
            theta = 2.0 * math.pi * j / N_sectors
            x = u * Rx_base * math.cos(theta)
            y = u * Ry_base * math.sin(theta)
            verts_b.append((x, y, z))
            
    # Connect top center
    for j in range(N_sectors):
        j_next = (j + 1) % N_sectors
        faces_b.append([0, 1 + j_next, 1 + j])
        
    # Connect top rings
    for i in range(1, N_rings_base):
        r1 = 1 + (i - 1) * N_sectors
        r2 = 1 + i * N_sectors
        for j in range(N_sectors):
            j_next = (j + 1) % N_sectors
            faces_b.append([r1 + j, r1 + j_next, r2 + j_next, r2 + j])
            
    # Side wall bevel down to base bottom
    rim_top_base = 1 + (N_rings_base - 1) * N_sectors
    base_side_profile = [
        (1.00, z_base_max - 0.02),
        (0.99, z_base_min + 0.015),
        (0.96, z_base_min),
        (0.85, z_base_min)
    ]
    
    prev_ring_b = rim_top_base
    curr_idx_b = len(verts_b)
    
    for r_scale, z_val in base_side_profile:
        ring_start = curr_idx_b
        for j in range(N_sectors):
            theta = 2.0 * math.pi * j / N_sectors
            x = r_scale * Rx_base * math.cos(theta)
            y = r_scale * Ry_base * math.sin(theta)
            verts_b.append((x, y, z_val))
            
        for j in range(N_sectors):
            j_next = (j + 1) % N_sectors
            faces_b.append([prev_ring_b + j, prev_ring_b + j_next, ring_start + j_next, ring_start + j])
            
        prev_ring_b = ring_start
        curr_idx_b += N_sectors
        
    # Base disc bottom cap center
    base_bottom_center = len(verts_b)
    verts_b.append((0.0, 0.0, z_base_min))
    for j in range(N_sectors):
        j_next = (j + 1) % N_sectors
        faces_b.append([prev_ring_b + j, prev_ring_b + j_next, base_bottom_center])
        
    mesh_base = bpy.data.meshes.new("BaseDiscMesh")
    mesh_base.from_pydata(verts_b, [], faces_b)
    mesh_base.update()
    
    obj_base = bpy.data.objects.new("BaseDisc", mesh_base)
    bpy.context.collection.objects.link(obj_base)
    
    # Apply smooth shading to both geometry components
    for poly in mesh_upper.polygons:
        poly.use_smooth = True
    for poly in mesh_base.polygons:
        poly.use_smooth = True
        
    mesh_upper.update()
    mesh_base.update()
    
    # Join into single trinket assembly object
    bpy.ops.object.select_all(action='DESELECT')
    obj_upper.select_set(True)
    obj_base.select_set(True)
    bpy.context.view_layer.objects.active = obj_upper
    bpy.ops.object.join()
    
    trinket = bpy.context.active_object
    trinket.name = "NatureTrinket"
    trinket.location = (0, 0, 0)

build_trinket()