import bpy
import bmesh
import math
import random
from mathutils import Vector

def create_mushroom_cap():
    # 1. Clear default scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    
    # Reset 3D cursor position
    bpy.context.scene.cursor.location = (0, 0, 0)
    
    # Dimensions
    CAP_RADIUS = 1.3
    CAP_HEIGHT = 0.65
    STEM_RADIUS = 0.22
    
    # Helper: Top cap position given radial fraction (0..1) and angle theta
    def get_cap_top_pos(r_norm, theta):
        # Irregular wavy margin profile for an organic rim
        w_margin = (0.04 * math.sin(3.0 * theta + 0.4) +
                    0.025 * math.sin(7.0 * theta + 1.2) +
                    0.015 * math.cos(11.0 * theta))
        
        r_eff = CAP_RADIUS * r_norm * (1.0 + w_margin * (r_norm ** 1.8))
        
        # Smooth rounded dome profile
        z_dome = CAP_HEIGHT * math.pow(max(0.0, 1.0 - (r_norm ** 2.2)), 0.55)
        
        # Organic wavy line patterns and fine surface texture on upper cap surface
        wave_radial = math.sin(theta * 28.0 + math.sin(r_norm * 12.0) * 2.5) * 0.008 * (r_norm ** 0.6)
        wave_concentric = math.sin(r_norm * 38.0 + math.cos(theta * 6.0) * 1.5) * 0.005 * r_norm
        wave_macro = (math.sin(theta * 4.0 + 0.5) * 0.018 + math.cos(theta * 9.0) * 0.01) * (r_norm ** 1.2)
        bump = 0.003 * math.sin(theta * 45.0 + r_norm * 50.0) * (r_norm ** 0.5)
        
        # Central depression / umbo variation
        z_center_dep = -0.018 * math.exp(-((r_norm / 0.28) ** 2))
        
        z = z_dome + wave_radial + wave_concentric + wave_macro + bump + z_center_dep
        return Vector((r_eff * math.cos(theta), r_eff * math.sin(theta), z))

    # Helper: Underside ceiling position given progression v (0=outer rim, 1=stem attachment)
    def get_underside_pos(v, theta):
        w_margin = (0.04 * math.sin(3.0 * theta + 0.4) +
                    0.025 * math.sin(7.0 * theta + 1.2) +
                    0.015 * math.cos(11.0 * theta))
        
        r_outer = CAP_RADIUS * (1.0 + w_margin)
        r = r_outer * (1.0 - v) + STEM_RADIUS * v
        
        z_rim = -0.04 + 0.01 * math.sin(3.0 * theta)
        z_stem_top = CAP_HEIGHT * 0.32
        
        z_arch = 0.16 * math.sin(math.pi * (v ** 0.8))
        z = z_rim * (1.0 - v) + z_stem_top * v + z_arch + 0.006 * math.sin(theta * 5.0)
        return Vector((r * math.cos(theta), r * math.sin(theta), z))

    bm = bmesh.new()

    N_RINGS = 36
    N_SEGS = 120

    # --- TOP CAP SURFACE ---
    top_verts = []
    
    # Center vertex
    v_center = bm.verts.new(get_cap_top_pos(0.0, 0.0))
    top_verts.append([v_center] * N_SEGS)

    # Concentric rings
    for i in range(1, N_RINGS + 1):
        r_norm = i / N_RINGS
        ring = []
        for j in range(N_SEGS):
            theta = 2.0 * math.pi * j / N_SEGS
            ring.append(bm.verts.new(get_cap_top_pos(r_norm, theta)))
        top_verts.append(ring)

    # Top center fan faces
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        bm.faces.new([top_verts[0][0], top_verts[1][j_next], top_verts[1][j]])

    # Top ring quads
    for i in range(1, N_RINGS):
        for j in range(N_SEGS):
            j_next = (j + 1) % N_SEGS
            bm.faces.new([
                top_verts[i][j],
                top_verts[i][j_next],
                top_verts[i+1][j_next],
                top_verts[i+1][j]
            ])

    # --- ROLLED MARGIN LIP ---
    ring_lip = []
    for j in range(N_SEGS):
        theta = 2.0 * math.pi * j / N_SEGS
        top_pos = get_cap_top_pos(1.0, theta)
        norm_approx = Vector((math.cos(theta), math.sin(theta), -0.4)).normalized()
        lip_pos = top_pos + norm_approx * 0.02
        ring_lip.append(bm.verts.new(lip_pos))

    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        bm.faces.new([top_verts[N_RINGS][j], top_verts[N_RINGS][j_next], ring_lip[j_next], ring_lip[j]])

    # --- UNDERSIDE CEILING ---
    N_UNDER_RINGS = 20
    under_verts = [ring_lip]

    for k in range(1, N_UNDER_RINGS + 1):
        v = k / N_UNDER_RINGS
        ring = []
        for j in range(N_SEGS):
            theta = 2.0 * math.pi * j / N_SEGS
            ring.append(bm.verts.new(get_underside_pos(v, theta)))
        under_verts.append(ring)

    for k in range(len(under_verts) - 1):
        for j in range(N_SEGS):
            j_next = (j + 1) % N_SEGS
            bm.faces.new([
                under_verts[k][j],
                under_verts[k][j_next],
                under_verts[k+1][j_next],
                under_verts[k+1][j]
            ])

    # --- STEM STUB ---
    Z_STEM_BOTTOM = -0.35
    stem_bottom_ring = []
    for j in range(N_SEGS):
        theta = 2.0 * math.pi * j / N_SEGS
        r_flute = STEM_RADIUS * 0.86 + 0.006 * math.sin(theta * 14.0)
        pos = Vector((r_flute * math.cos(theta), r_flute * math.sin(theta), Z_STEM_BOTTOM))
        stem_bottom_ring.append(bm.verts.new(pos))

    stem_top_ring = under_verts[-1]
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        bm.faces.new([stem_top_ring[j], stem_top_ring[j_next], stem_bottom_ring[j_next], stem_bottom_ring[j]])

    # Close stem base
    v_stem_center = bm.verts.new(Vector((0, 0, Z_STEM_BOTTOM - 0.015)))
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        bm.faces.new([v_stem_center, stem_bottom_ring[j], stem_bottom_ring[j_next]])

    # --- GILLS (LAMELLAE) GEOMETRY ---
    def build_gill(theta_gill, v_start, v_end, max_depth, thickness):
        N_GILL_SAMPLES = 10
        top_left_verts = []
        top_right_verts = []
        bot_left_verts = []
        bot_right_verts = []

        perp = Vector((-math.sin(theta_gill), math.cos(theta_gill), 0))

        for s in range(N_GILL_SAMPLES):
            t = s / (N_GILL_SAMPLES - 1)
            v = v_start * (1.0 - t) + v_end * t
            
            pos_ceiling = get_underside_pos(v, theta_gill)
            
            depth_factor = math.sin(math.pi * t) ** 0.65
            wavy_edge = 0.005 * math.sin(t * 16.0 + theta_gill * 9.0)
            depth = max(0.003, max_depth * depth_factor + wavy_edge)
            
            pos_bot = pos_ceiling - Vector((0, 0, depth))

            half_t_top = thickness * 0.5
            half_t_bot = thickness * 0.25

            top_left_verts.append(bm.verts.new(pos_ceiling + perp * half_t_top))
            top_right_verts.append(bm.verts.new(pos_ceiling - perp * half_t_top))
            bot_left_verts.append(bm.verts.new(pos_bot + perp * half_t_bot))
            bot_right_verts.append(bm.verts.new(pos_bot - perp * half_t_bot))

        # Build quad strips for 3D gill blade
        for s in range(N_GILL_SAMPLES - 1):
            s_next = s + 1
            # Left blade face
            bm.faces.new([top_left_verts[s], bot_left_verts[s], bot_left_verts[s_next], top_left_verts[s_next]])
            # Right blade face
            bm.faces.new([top_right_verts[s], top_right_verts[s_next], bot_right_verts[s_next], bot_right_verts[s]])
            # Lower edge strip
            bm.faces.new([bot_left_verts[s], bot_right_verts[s], bot_right_verts[s_next], bot_left_verts[s_next]])

        # End caps
        bm.faces.new([top_left_verts[0], top_right_verts[0], bot_right_verts[0], bot_left_verts[0]])
        last = N_GILL_SAMPLES - 1
        bm.faces.new([top_left_verts[last], bot_left_verts[last], bot_right_verts[last], top_right_verts[last]])

    # Construct tiered radial gills
    N_PRIMARY = 56
    N_SECONDARY = 56
    N_TERTIARY = 112

    # Primary Gills (spanning from near stem to outer margin)
    for m in range(N_PRIMARY):
        theta = 2.0 * math.pi * m / N_PRIMARY
        build_gill(theta, v_start=0.96, v_end=0.06, max_depth=0.15, thickness=0.006)

    # Secondary Gills (mid-span to outer margin)
    for m in range(N_SECONDARY):
        theta = 2.0 * math.pi * (m + 0.5) / N_SECONDARY
        build_gill(theta, v_start=0.55, v_end=0.06, max_depth=0.11, thickness=0.005)

    # Tertiary Gills (outer region density)
    for m in range(N_TERTIARY):
        theta = 2.0 * math.pi * (m + 0.25) / N_TERTIARY
        build_gill(theta, v_start=0.30, v_end=0.06, max_depth=0.07, thickness=0.004)

    # Convert BMesh to Mesh object
    mesh = bpy.data.meshes.new("MushroomCapMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    mesh.update()

    obj = bpy.data.objects.new("MushroomCap", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Activate object and apply smooth shading
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

create_mushroom_cap()