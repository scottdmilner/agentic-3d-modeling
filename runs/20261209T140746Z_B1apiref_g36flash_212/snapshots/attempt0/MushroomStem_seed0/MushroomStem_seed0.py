import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.object:
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

def generate_mushroom_stem():
    clear_scene()

    mesh = bpy.data.meshes.new("MushroomStemMesh")
    obj = bpy.data.objects.new("MushroomStem", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()

    num_rings = 140
    num_radial = 72
    height = 3.6
    
    noise_seed1 = Vector((1.7, 3.1, 4.5))
    noise_seed2 = Vector((8.2, 5.4, 2.9))
    noise_seed3 = Vector((4.1, 9.6, 7.3))

    ring_verts = []

    for i in range(num_rings):
        t = i / (num_rings - 1)
        z = t * height
        
        # Center curve (elongated curved cylindrical form)
        cx = 0.35 * math.sin(t * math.pi * 0.85) + 0.08 * math.sin(t * math.pi * 2.3)
        cy = 0.15 * (1.0 - math.cos(t * math.pi * 0.9)) + 0.06 * math.sin(t * math.pi * 1.7)
        
        # Radius profile: flared base, tapered top
        base_flare = 0.42 * math.exp(-z * 2.8) + 0.18 * math.exp(-z * 1.1)
        taper = 1.0 - 0.28 * (t ** 0.85)
        
        # Annulus skirt flare remnant
        t_ring = 0.68
        ring_dist = abs(t - t_ring)
        if ring_dist < 0.07:
            skirt_shape = math.cos((t - t_ring) / 0.07 * math.pi * 0.5) ** 2
            skirt_flare = 0.11 * skirt_shape
        else:
            skirt_shape = 0.0
            skirt_flare = 0.0
            
        top_flare = 0.05 * math.exp(-(1.0 - t) * 14.0)
        
        r_base = (0.36 + base_flare + skirt_flare + top_flare) * taper
        
        current_ring = []
        for j in range(num_radial):
            theta = (j / num_radial) * 2.0 * math.pi
            
            # Cross-section asymmetry
            elliptical = 1.0 + 0.05 * math.sin(2 * theta + 0.4) + 0.03 * math.cos(3 * theta)
            
            # Skirt ruffled rim
            if skirt_shape > 0:
                ruffle = 1.0 + skirt_shape * 0.22 * math.sin(10 * theta + math.sin(4 * theta))
            else:
                ruffle = 1.0
                
            # Radial noise displacement (bumpy surface texture)
            nx = math.cos(theta) * r_base
            ny = math.sin(theta) * r_base
            
            p_sample1 = Vector((nx * 4.0, ny * 4.0, z * 2.5)) + noise_seed1
            p_sample2 = Vector((nx * 8.0, ny * 8.0, z * 6.0)) + noise_seed2
            
            # Multi-frequency organic noise
            lump_noise = noise.fractal(p_sample1, 2.0, 0.5, 4) * 0.038
            detail_noise = noise.noise(p_sample2) * 0.016
            
            # Vertical fibrous striations
            fibers = 0.014 * math.sin(18 * theta + cx * 2.5) * (0.6 + 0.4 * math.sin(36 * theta))
            
            # Scabrous scales and bumps
            p_scaber = Vector((nx * 5.5, ny * 5.5, z * 4.0)) + noise_seed3
            scaber = max(0.0, noise.noise(p_scaber) - 0.18) * 0.07
            
            # Base rootlet bumps near soil line
            if z < 0.6:
                root_factor = (1.0 - z / 0.6) ** 1.4
                rootlet = root_factor * 0.05 * max(0.0, noise.noise(Vector((nx * 7.0, ny * 7.0, z * 9.0))) - 0.1)
            else:
                rootlet = 0.0
                
            r_total = (r_base * elliptical * ruffle) + lump_noise + detail_noise + fibers + scaber + rootlet
            
            vx = cx + r_total * math.cos(theta)
            vy = cy + r_total * math.sin(theta)
            vz = z
            
            v = bm.verts.new((vx, vy, vz))
            current_ring.append(v)
            
        ring_verts.append(current_ring)
        
    # Connect cylinder faces
    for i in range(num_rings - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(num_radial):
            jn = (j + 1) % num_radial
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Rounded base bottom cap
    base_center_x = sum(v.co.x for v in ring_verts[0]) / num_radial
    base_center_y = sum(v.co.y for v in ring_verts[0]) / num_radial
    bottom_center = bm.verts.new((base_center_x, base_center_y, -0.14))
    
    for j in range(num_radial):
        jn = (j + 1) % num_radial
        bm.faces.new((bottom_center, ring_verts[0][jn], ring_verts[0][j]))
        
    # Broken stem fibrous top cap
    top_center_x = sum(v.co.x for v in ring_verts[-1]) / num_radial
    top_center_y = sum(v.co.y for v in ring_verts[-1]) / num_radial
    
    inner_top_verts = []
    for j in range(num_radial):
        v_outer = ring_verts[-1][j]
        theta = (j / num_radial) * 2.0 * math.pi
        r_inner = (v_outer.co - Vector((top_center_x, top_center_y, height))).length * 0.55
        
        fiber_z = height - 0.07 + 0.035 * noise.noise(Vector((math.cos(theta) * 5, math.sin(theta) * 5, 12.0)))
        v_in = bm.verts.new((top_center_x + r_inner * math.cos(theta), top_center_y + r_inner * math.sin(theta), fiber_z))
        inner_top_verts.append(v_in)
        
        jn = (j + 1) % num_radial
        bm.faces.new((v_outer, ring_verts[-1][jn], inner_top_verts[jn], v_in))
        
    top_center = bm.verts.new((top_center_x, top_center_y, height - 0.12))
    for j in range(num_radial):
        jn = (j + 1) % num_radial
        bm.faces.new((top_center, inner_top_verts[j], inner_top_verts[jn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Subdivision modifier for smooth high-res finish
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    bpy.ops.object.shade_smooth()

generate_mushroom_stem()