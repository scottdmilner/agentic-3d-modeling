import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear default scene objects, meshes, and materials."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_mushroom_cluster():
    clear_scene()
    
    bm = bmesh.new()
    
    # Mushroom configuration parameters
    # (pos_x, pos_y, scale, height, stem_r_base, stem_r_top, cap_radius, cap_height, bend_x, bend_y, has_skirt, seed)
    mushrooms_config = [
        # Main Large Mushroom
        (0.0, 0.0, 1.0, 3.2, 0.38, 0.22, 1.65, 0.65, 0.25, -0.15, True, 101),
        # Companion Medium Mushroom
        (-1.1, 0.45, 0.75, 2.3, 0.26, 0.15, 1.05, 0.48, -0.32, 0.20, False, 202),
        # Companion Small Mushroom
        (0.85, -0.65, 0.5, 1.5, 0.18, 0.11, 0.68, 0.32, 0.28, -0.22, False, 303),
        # Tiny Companion Button/Pinhead
        (-0.45, -0.75, 0.32, 0.85, 0.12, 0.08, 0.38, 0.24, -0.12, -0.15, False, 404),
    ]
    
    for cfg in mushrooms_config:
        px, py, sc, h, r_base, r_top, cap_r, cap_h, bx, by, has_skirt, seed = cfg
        build_single_mushroom(
            bm, 
            origin=Vector((px, py, 0.0)),
            height=h,
            stem_radius_base=r_base,
            stem_radius_top=r_top,
            cap_radius=cap_r,
            cap_height=cap_h,
            bend=Vector((bx, by)),
            has_skirt=has_skirt,
            seed=seed
        )
        
    # Build shared organic base mound
    build_base_mound(bm, center=Vector((-0.1, -0.1, -0.15)), radius=2.3, height=0.5, seed=505)
    
    # Finalize BMesh into Object
    mesh = bpy.data.meshes.new("MushroomClusterMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    # Ensure smooth normals
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.update()
    
    obj = bpy.data.objects.new("MushroomCluster", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Recalculate normals via bmesh operator to ensure clean outward normals
    bm_clean = bmesh.new()
    bm_clean.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm_clean, faces=bm_clean.faces)
    bm_clean.to_mesh(mesh)
    bm_clean.free()
    mesh.update()

def build_single_mushroom(bm, origin, height, stem_radius_base, stem_radius_top, 
                           cap_radius, cap_height, bend, has_skirt=False, seed=0):
    random.seed(seed)
    
    # --- 1. STEM GEOMETRY ---
    n_stem_rings = 28
    n_stem_seg = 24
    stem_grid = []
    
    for r_idx in range(n_stem_rings):
        t = r_idx / (n_stem_rings - 1)
        
        # Stem profile radius (flared base, organic mid-taper, slight top flare)
        radius = stem_radius_base * (1.0 - 0.45 * t + 0.35 * ((1.0 - t) ** 4))
        if t > 0.85:
            radius += stem_radius_top * 0.25 * ((t - 0.85) / 0.15)
            
        # Curved stem path
        bend_factor = t ** 1.35
        center = origin + Vector((
            bend.x * bend_factor,
            bend.y * bend_factor,
            t * height
        ))
        
        # Organic wobble
        noise_x = math.sin(t * 11.0 + seed) * 0.018 * height
        noise_y = math.cos(t * 9.0 + seed) * 0.018 * height
        center.x += noise_x
        center.y += noise_y
        
        ring_verts = []
        for s_idx in range(n_stem_seg):
            angle = (2.0 * math.pi * s_idx) / n_stem_seg
            
            # Stem surface fiber texture (longitudinal ridges)
            fiber_noise = 1.0 + 0.035 * math.sin(angle * 10.0 + seed) + 0.015 * math.cos(angle * 18.0)
            r_eff = radius * fiber_noise
            
            vx = center.x + r_eff * math.cos(angle)
            vy = center.y + r_eff * math.sin(angle)
            vz = center.z
            
            v = bm.verts.new((vx, vy, vz))
            ring_verts.append(v)
            
        stem_grid.append(ring_verts)
        
    # Build stem quad faces
    for r_idx in range(n_stem_rings - 1):
        for s_idx in range(n_stem_seg):
            s_next = (s_idx + 1) % n_stem_seg
            v1 = stem_grid[r_idx][s_idx]
            v2 = stem_grid[r_idx][s_next]
            v3 = stem_grid[r_idx + 1][s_next]
            v4 = stem_grid[r_idx + 1][s_idx]
            f = bm.faces.new([v1, v2, v3, v4])
            f.smooth = True
            
    # Stem Skirt / Annulus (if enabled)
    if has_skirt:
        skirt_ring_idx = int(n_stem_rings * 0.75)
        skirt_base_ring = stem_grid[skirt_ring_idx]
        skirt_verts = []
        
        for s_idx in range(n_stem_seg):
            angle = (2.0 * math.pi * s_idx) / n_stem_seg
            base_v = skirt_base_ring[s_idx]
            
            # Skirt flares out and droops down
            flare_r = stem_radius_top * 1.6 * (1.0 + 0.1 * math.sin(angle * 6.0))
            skirt_pos = base_v.co + Vector((
                flare_r * math.cos(angle),
                flare_r * math.sin(angle),
                -height * 0.08
            ))
            v_skirt = bm.verts.new(skirt_pos)
            skirt_verts.append(v_skirt)
            
        for s_idx in range(n_stem_seg):
            s_next = (s_idx + 1) % n_stem_seg
            v1 = skirt_base_ring[s_idx]
            v2 = skirt_base_ring[s_next]
            v3 = skirt_verts[s_next]
            v4 = skirt_verts[s_idx]
            f = bm.faces.new([v1, v2, v3, v4])
            f.smooth = True

    # --- 2. CAP GEOMETRY ---
    cap_center = Vector((0, 0, 0))
    for v in stem_grid[-1]:
        cap_center += v.co
    cap_center /= len(stem_grid[-1])
    
    n_cap_rings = 22
    n_cap_seg = 36
    cap_grid = []
    
    # Random undulation parameters for broad cap rim
    w_freq1 = random.choice([3, 4, 5])
    w_freq2 = random.choice([6, 7, 8])
    w_amp1 = random.uniform(0.04, 0.07)
    w_amp2 = random.uniform(0.02, 0.035)
    w_phase = random.uniform(0.0, 6.28)
    
    for r_idx in range(n_cap_rings):
        u = r_idx / (n_cap_rings - 1)  # 0 (top apex) -> 0.65 (outer rim) -> 1.0 (inner underside)
        
        if u <= 0.65:
            # Upper dome profile (convex broad cap with smooth central dome)
            norm_u = u / 0.65
            angle_p = norm_u * (math.pi / 2.0)
            cur_r = cap_radius * math.sin(angle_p)
            # Smooth dome height decay
            cur_z = cap_height * (math.cos(angle_p) ** 0.65)
        else:
            # Underside profile curving back inward toward stem attachment
            norm_u = (u - 0.65) / 0.35
            cur_r = cap_radius * (1.0 - norm_u) + (stem_radius_top * 1.15) * norm_u
            # Concave underside cavity
            cur_z = -cap_height * 0.28 * math.sin(norm_u * math.pi)
            
        ring_verts = []
        if u == 0:
            # Top apex center vertex
            v_apex = bm.verts.new(cap_center + Vector((0, 0, cap_height)))
            ring_verts.append(v_apex)
        else:
            for s_idx in range(n_cap_seg):
                angle = (2.0 * math.pi * s_idx) / n_cap_seg
                
                # Undulating rim wave
                rim_wave = 1.0 + (w_amp1 * math.sin(w_freq1 * angle + w_phase) +
                                  w_amp2 * math.cos(w_freq2 * angle)) * math.sin(u * math.pi)
                
                # Micro surface bumps on cap
                surface_noise = 1.0 + 0.012 * math.sin(angle * 14.0 + u * 12.0 + seed)
                
                eff_r = cur_r * rim_wave * surface_noise
                
                vx = cap_center.x + eff_r * math.cos(angle)
                vy = cap_center.y + eff_r * math.sin(angle)
                vz = cap_center.z + cur_z
                
                v = bm.verts.new((vx, vy, vz))
                ring_verts.append(v)
                
        cap_grid.append(ring_verts)
        
    # Build cap apex triangles
    apex_v = cap_grid[0][0]
    for s_idx in range(n_cap_seg):
        s_next = (s_idx + 1) % n_cap_seg
        f = bm.faces.new([apex_v, cap_grid[1][s_idx], cap_grid[1][s_next]])
        f.smooth = True
        
    # Build cap quad rings
    for r_idx in range(1, n_cap_rings - 1):
        for s_idx in range(n_cap_seg):
            s_next = (s_idx + 1) % n_cap_seg
            v1 = cap_grid[r_idx][s_idx]
            v2 = cap_grid[r_idx][s_next]
            v3 = cap_grid[r_idx + 1][s_next]
            v4 = cap_grid[r_idx + 1][s_idx]
            f = bm.faces.new([v1, v2, v3, v4])
            f.smooth = True

    # --- 3. UNDER-CAP GILLS ---
    num_gills = int(40 * (cap_radius / 1.2))
    num_gills = max(24, num_gills)
    
    g_inner_r = stem_radius_top * 1.1
    g_outer_r = cap_radius * 0.94
    
    for g in range(num_gills):
        g_angle = (2.0 * math.pi * g) / num_gills
        is_minor = (g % 2 == 1)  # Alternating major and minor gills
        
        r_start = (g_inner_r + (g_outer_r - g_inner_r) * 0.45) if is_minor else g_inner_r
        r_end = g_outer_r
        
        cos_a = math.cos(g_angle)
        sin_a = math.sin(g_angle)
        
        gill_depth = cap_height * (0.16 if is_minor else 0.32)
        
        # Inner top/bottom points
        pt_in_top = cap_center + Vector((r_start * cos_a, r_start * sin_a, -cap_height * 0.12))
        pt_in_bot = pt_in_top + Vector((0, 0, -gill_depth))
        
        # Outer top/bottom points
        pt_out_top = cap_center + Vector((r_end * cos_a, r_end * sin_a, -cap_height * 0.02))
        pt_out_bot = pt_out_top + Vector((0, 0, -gill_depth * 0.35))
        
        v_g1 = bm.verts.new(pt_in_top)
        v_g2 = bm.verts.new(pt_out_top)
        v_g3 = bm.verts.new(pt_out_bot)
        v_g4 = bm.verts.new(pt_in_bot)
        
        f_g = bm.faces.new([v_g1, v_g2, v_g3, v_g4])
        f_g.smooth = True


def build_base_mound(bm, center, radius, height, seed=0):
    """Builds an organic soil/moss ground patch connecting all mushroom bases."""
    random.seed(seed)
    
    n_rings = 14
    n_seg = 32
    mound_grid = []
    
    for r_idx in range(n_rings):
        u = r_idx / (n_rings - 1)  # 0 (center apex) to 1 (outer perimeter edge)
        
        cur_r = radius * (u ** 0.7)
        # Smooth hemispherical mound drop-off
        cur_z = height * (1.0 - u * u)
        
        ring_verts = []
        if u == 0:
            v_center = bm.verts.new(center + Vector((0, 0, height)))
            ring_verts.append(v_center)
        else:
            for s_idx in range(n_seg):
                angle = (2.0 * math.pi * s_idx) / n_seg
                
                # Organic noise distortion for earthy terrain mound
                mound_noise = 1.0 + 0.12 * math.sin(angle * 4.0 + seed) + 0.06 * math.cos(angle * 7.0)
                z_noise = 0.04 * math.sin(angle * 9.0 + u * 8.0)
                
                vx = center.x + cur_r * mound_noise * math.cos(angle)
                vy = center.y + cur_r * mound_noise * math.sin(angle)
                vz = center.z + cur_z + z_noise
                
                v = bm.verts.new((vx, vy, vz))
                ring_verts.append(v)
                
        mound_grid.append(ring_verts)
        
    # Apex fan
    apex_v = mound_grid[0][0]
    for s_idx in range(n_seg):
        s_next = (s_idx + 1) % n_seg
        f = bm.faces.new([apex_v, mound_grid[1][s_idx], mound_grid[1][s_next]])
        f.smooth = True
        
    # Quad rings
    for r_idx in range(1, n_rings - 1):
        for s_idx in range(n_seg):
            s_next = (s_idx + 1) % n_seg
            v1 = mound_grid[r_idx][s_idx]
            v2 = mound_grid[r_idx][s_next]
            v3 = mound_grid[r_idx + 1][s_next]
            v4 = mound_grid[r_idx + 1][s_idx]
            f = bm.faces.new([v1, v2, v3, v4])
            f.smooth = True

# Execute generation script
create_mushroom_cluster()
