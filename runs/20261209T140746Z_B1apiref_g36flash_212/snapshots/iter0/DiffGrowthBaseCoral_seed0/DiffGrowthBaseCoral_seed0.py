import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Removes all existing objects and resets 3D cursor."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def add_coral_lobe(bm, origin, rotation, r_min, r_max, angle_span,
                   rings=28, segs=80, wave_freq=8.0, wave_amp=0.28,
                   curl=0.4, rib_freq=60, seed=0):
    """
    Generates a single ruffled foliose coral lobe/leaf with hyperbolic edge folding
    and subtle surface costae (ribs).
    """
    rng = random.Random(seed)
    phase_offset = rng.uniform(0, math.pi * 2.0)
    wave_freq_2 = wave_freq * 1.73
    
    mat_rot = rotation.to_matrix().to_4x4()
    vert_grid = []
    
    is_closed = math.isclose(angle_span, math.pi * 2.0, rel_tol=1e-3)
    actual_segs = segs if not is_closed else segs
    
    for i in range(rings):
        u = i / (rings - 1)
        # Quadratic spacing gives higher geometric density towards the outer ruffled edge
        u_eff = math.pow(u, 0.85)
        r = r_min + u_eff * (r_max - r_min)
        
        ring_verts = []
        for j in range(actual_segs):
            if is_closed and j == actual_segs - 1:
                continue
                
            v = j / (actual_segs - 1 if not is_closed else actual_segs)
            theta = (v - 0.5) * angle_span
            
            # Non-linear theta warping for organic irregularity
            theta_warp = theta + 0.18 * math.sin(2.0 * theta + phase_offset)
            
            # Hyperbolic growth: fold amplitude increases exponentially towards the rim
            fold_growth = math.pow(u_eff, 1.45)
            arc_expansion = wave_amp * fold_growth * (1.0 + 0.25 * math.sin(3.0 * theta_warp + phase_offset))
            
            # Layered sinusoidal harmonics for organic lettuce-like ruffling
            w1 = math.sin(wave_freq * theta_warp + phase_offset)
            w2 = 0.45 * math.sin(wave_freq_2 * theta_warp - phase_offset * 1.4)
            w3 = 0.22 * math.cos(wave_freq * 0.4 * theta_warp + 0.8)
            combined_wave = w1 + w2 + w3
            
            # Radial & tangential displacement (produces overlapping curled folds)
            r_perturbed = r + arc_expansion * 0.45 * math.cos(wave_freq * theta_warp + phase_offset)
            tangent_shift = (arc_expansion / (r + 0.15)) * 0.3 * combined_wave
            theta_perturbed = theta + tangent_shift
            
            # Upward cupping curve + ruffled height offset
            z_cup = curl * math.pow(u_eff, 1.5) * (r_max - r_min)
            z_ruffle = arc_expansion * combined_wave
            
            # Fine radial costae / septa lines along the sheet surface
            z_rib = 0.005 * u_eff * math.sin(rib_freq * theta)
            
            # Compute local 3D position
            x_local = r_perturbed * math.cos(theta_perturbed)
            y_local = r_perturbed * math.sin(theta_perturbed)
            z_local = z_cup + z_ruffle + z_rib
            
            pos_local = Vector((x_local, y_local, z_local))
            pos_world = origin + (mat_rot @ pos_local)
            
            v_mesh = bm.verts.new(pos_world)
            ring_verts.append(v_mesh)
            
        vert_grid.append(ring_verts)
        
    # Construct quad faces between concentric rings
    for i in range(rings - 1):
        r1 = vert_grid[i]
        r2 = vert_grid[i+1]
        n_v = len(r1)
        
        for j in range(n_v):
            if not is_closed and j == n_v - 1:
                break
            j_next = (j + 1) % n_v
            
            v1 = r1[j]
            v2 = r1[j_next]
            v3 = r2[j_next]
            v4 = r2[j]
            
            face = bm.faces.new((v1, v2, v3, v4))
            face.smooth = True

def add_base_substrate(bm, radius=0.65, height=0.45, segments=48, rings=16):
    """Creates a low central organic core anchoring all the lobe roots together."""
    base_verts = []
    for i in range(rings):
        v_factor = i / (rings - 1)
        z = v_factor * height - 0.05
        r_curr = radius * (1.0 - 0.55 * math.pow(v_factor, 1.4))
        
        ring = []
        for j in range(segments):
            angle = (j / segments) * math.pi * 2.0
            # Organic noise displacement for the core base
            wobble = 1.0 + 0.14 * math.sin(5.0 * angle) + 0.09 * math.cos(3.0 * angle + z * 5.0)
            x = r_curr * wobble * math.cos(angle)
            y = r_curr * wobble * math.sin(angle)
            
            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        base_verts.append(ring)
        
    for i in range(rings - 1):
        for j in range(segments):
            j_next = (j + 1) % segments
            v1 = base_verts[i][j]
            v2 = base_verts[i][j_next]
            v3 = base_verts[i+1][j_next]
            v4 = base_verts[i+1][j]
            face = bm.faces.new((v1, v2, v3, v4))
            face.smooth = True

    # Top cap dome
    top_center = bm.verts.new(Vector((0.0, 0.0, height - 0.05)))
    for j in range(segments):
        j_next = (j + 1) % segments
        face = bm.faces.new((top_center, base_verts[-1][j_next], base_verts[-1][j]))
        face.smooth = True

def generate_coral_structure():
    clear_scene()
    
    bm = bmesh.new()
    
    # 1. Base Core Substrate
    add_base_substrate(bm, radius=0.7, height=0.4, segments=40, rings=14)
    
    # 2. Tier 1: Inner upright core ruffles (tight, intricate central cluster)
    num_inner = 5
    for i in range(num_inner):
        angle = (i / num_inner) * math.pi * 2.0 + 0.2
        dist = 0.12
        origin = Vector((dist * math.cos(angle), dist * math.sin(angle), 0.15))
        
        rot = Euler((
            math.radians(15.0 + random.uniform(-5, 5)),
            math.radians(random.uniform(-10, 10)),
            angle + math.radians(90.0 + random.uniform(-15, 15))
        ))
        
        add_coral_lobe(
            bm, origin=origin, rotation=rot,
            r_min=0.08, r_max=0.75 + random.uniform(-0.05, 0.1),
            angle_span=math.pi * 1.6,
            rings=24, segs=64,
            wave_freq=9.0 + random.uniform(-1.0, 1.5),
            wave_amp=0.22, curl=0.55,
            rib_freq=50, seed=i*10 + 1
        )

    # 3. Tier 2: Mid-layer spreading lobes (interweaving, cupped upwards)
    num_mid = 7
    for i in range(num_mid):
        angle = (i / num_mid) * math.pi * 2.0 + 0.45
        dist = 0.28
        origin = Vector((dist * math.cos(angle), dist * math.sin(angle), 0.08))
        
        tilt_outward = 35.0 + random.uniform(-5.0, 10.0)
        rot = Euler((
            math.radians(tilt_outward),
            math.radians(random.uniform(-12.0, 12.0)),
            angle + math.radians(80.0 + random.uniform(-15.0, 15.0))
        ))
        
        add_coral_lobe(
            bm, origin=origin, rotation=rot,
            r_min=0.12, r_max=1.25 + random.uniform(-0.1, 0.15),
            angle_span=math.pi * 1.45,
            rings=28, segs=72,
            wave_freq=8.0 + random.uniform(-0.8, 1.2),
            wave_amp=0.28, curl=0.42,
            rib_freq=65, seed=i*20 + 2
        )

    # 4. Tier 3: Outer low-spreading broad ruffled sheets (wide lettuce plates)
    num_outer = 6
    for i in range(num_outer):
        angle = (i / num_outer) * math.pi * 2.0 + 0.1
        dist = 0.45
        origin = Vector((dist * math.cos(angle), dist * math.sin(angle), 0.02))
        
        tilt_outward = 52.0 + random.uniform(-6.0, 8.0)
        rot = Euler((
            math.radians(tilt_outward),
            math.radians(random.uniform(-15.0, 15.0)),
            angle + math.radians(85.0 + random.uniform(-10.0, 10.0))
        ))
        
        add_coral_lobe(
            bm, origin=origin, rotation=rot,
            r_min=0.18, r_max=1.75 + random.uniform(-0.15, 0.2),
            angle_span=math.pi * 1.35,
            rings=30, segs=80,
            wave_freq=7.5 + random.uniform(-0.5, 1.0),
            wave_amp=0.34, curl=0.30,
            rib_freq=75, seed=i*30 + 3
        )

    # Create Object and Mesh
    mesh = bpy.data.meshes.new("Coral_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Organic_Coral_Structure", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Apply Solidify Modifier to turn thin sheets into dimensional organic plates
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.028
    mod_solid.offset = 0.0
    mod_solid.use_rim = True
    mod_solid.use_even_offset = True

    # Apply Subdivision Surface Modifier for smooth curled ribbon geometry
    mod_sub = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 2

    # Smooth shading operator call
    bpy.ops.object.shade_smooth()

generate_coral_structure()
