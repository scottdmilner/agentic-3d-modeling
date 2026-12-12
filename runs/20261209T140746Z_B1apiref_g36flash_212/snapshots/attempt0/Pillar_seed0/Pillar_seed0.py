import bpy
import bmesh
import math
import random

def create_weathered_pillar():
    # ---------------------------------------------------------
    # 1. Clear Default Scene
    # ---------------------------------------------------------
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    bpy.context.scene.cursor.location = (0, 0, 0)

    # ---------------------------------------------------------
    # 2. Geometric Helper Functions
    # ---------------------------------------------------------
    def get_square_point(theta, half_width):
        """Returns (x, y) on a square boundary of size 2*half_width at angle theta."""
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        abs_cos = abs(cos_t)
        abs_sin = abs(sin_t)
        if abs_cos > abs_sin:
            scale = half_width / (abs_cos if abs_cos > 1e-6 else 1e-6)
        else:
            scale = half_width / (abs_sin if abs_sin > 1e-6 else 1e-6)
        return cos_t * scale, sin_t * scale

    NUM_SEGS = 144  # High radial resolution for smooth circular & fluted shapes
    NUM_FLUTES = 24

    def build_ring_vertices(shape_type, z, p1, p2=0.0, blend_factor=0.0, flute_fade=0.0, entasis_r=0.5):
        """Generates a list of (x, y, z) 3D points for a cross-sectional ring."""
        verts = []
        for i in range(NUM_SEGS):
            theta = (i / NUM_SEGS) * 2.0 * math.pi
            
            if shape_type == 'SQUARE':
                x, y = get_square_point(theta, p1)
            elif shape_type == 'CIRCLE':
                r = p1
                x, y = r * math.cos(theta), r * math.sin(theta)
            elif shape_type == 'BLEND':
                sq_x, sq_y = get_square_point(theta, p1)
                cir_x, cir_y = p2 * math.cos(theta), p2 * math.sin(theta)
                x = (1.0 - blend_factor) * sq_x + blend_factor * cir_x
                y = (1.0 - blend_factor) * sq_y + blend_factor * cir_y
            elif shape_type == 'FLUTED_SHAFT':
                base_r = entasis_r
                flute_sector = (2.0 * math.pi) / NUM_FLUTES
                local_theta = ((theta + flute_sector / 2.0) % flute_sector) - (flute_sector / 2.0)
                groove_half_angle = (flute_sector / 2.0) * 0.78
                
                if abs(local_theta) < groove_half_angle:
                    phi = (local_theta / groove_half_angle) * (math.pi / 2.0)
                    depth = 0.032 * base_r * flute_fade * math.cos(phi)
                    r = base_r - depth
                else:
                    r = base_r
                x, y = r * math.cos(theta), r * math.sin(theta)
            else:
                x, y = 0.0, 0.0

            verts.append((x, y, z))
        return verts

    # ---------------------------------------------------------
    # 3. Define the Height & Profile Keyframes for the Pillar
    # ---------------------------------------------------------
    # Stack structure: list of ring definitions
    ring_defs = []

    # A. Stepped Plinth Base (Z = 0.00 to 0.44)
    ring_defs.append(('SQUARE', 0.00, 0.75))       # Bottom plinth base
    ring_defs.append(('SQUARE', 0.22, 0.75))       # Lower plinth top
    ring_defs.append(('SQUARE', 0.22, 0.66))       # Step in to upper plinth
    ring_defs.append(('SQUARE', 0.44, 0.66))       # Upper plinth top

    # B. Transition to Circular Base Mouldings (Attic Base, Z = 0.44 to 0.80)
    ring_defs.append(('BLEND', 0.47, 0.66, 0.63, 0.6))  # Blend square to circle
    
    # Revolve profile for Attic Base mouldings
    attic_profile = [
        (0.49, 0.62),   # Lower Torus base
        (0.54, 0.64),   # Lower Torus peak
        (0.59, 0.57),   # Lower Torus top fillet
        (0.64, 0.525),  # Scotia cove (concave recess)
        (0.70, 0.545),  # Upper Torus start
        (0.74, 0.575),  # Upper Torus peak
        (0.78, 0.525),  # Upper Torus top fillet
        (0.80, 0.50),   # Connection to shaft
    ]
    for z_val, r_val in attic_profile:
        ring_defs.append(('CIRCLE', z_val, r_val))

    # C. Fluted Shaft with Classical Entasis (Z = 0.80 to 5.20)
    SHAFT_SLICES = 48
    z_start, z_end = 0.80, 5.20
    for s in range(SHAFT_SLICES + 1):
        t = s / SHAFT_SLICES
        z_val = z_start + (z_end - z_start) * t
        
        # Entasis formula: subtle convex swell in lower third, narrowing gently near top
        entasis_r = 0.50 * (1.0 - 0.14 * (t ** 1.35))
        
        # Smooth fade-out of flutes at bottom and top ends of the shaft
        fade_t = math.sin(math.pi * max(0.0, min(1.0, (t - 0.035) / 0.93)))
        
        ring_defs.append(('FLUTED_SHAFT', z_val, 0.0, 0.0, 0.0, fade_t, entasis_r))

    # D. Capital Mouldings & Echinus (Z = 5.20 to 5.75)
    capital_profile = [
        (5.20, 0.43),   # Shaft top neck connection
        (5.22, 0.44),   # Astragal bead lower notch
        (5.26, 0.47),   # Astragal convex ring peak
        (5.30, 0.44),   # Astragal upper notch
        (5.36, 0.445),  # Necking band
        (5.40, 0.47),   # Echinus base moulding ring
        (5.44, 0.46),   # Notch
        (5.50, 0.53),   # Echinus flare lower curve
        (5.60, 0.63),   # Echinus flare middle curve
        (5.68, 0.68),   # Upper Echinus ovolo rim
        (5.72, 0.65),   # Moulding notch under abacus
    ]
    for z_val, r_val in capital_profile:
        ring_defs.append(('CIRCLE', z_val, r_val))

    # E. Transition & Square Abacus Top (Z = 5.75 to 6.02)
    ring_defs.append(('BLEND', 5.75, 0.63, 0.63, 0.3))  # Blend circle to abacus square
    ring_defs.append(('SQUARE', 5.78, 0.65))             # Abacus lower step
    ring_defs.append(('SQUARE', 5.84, 0.70))             # Cavetto flare
    ring_defs.append(('SQUARE', 5.88, 0.69))             # Step notch
    ring_defs.append(('SQUARE', 6.02, 0.69))             # Abacus top block face

    # ---------------------------------------------------------
    # 4. Construct BMesh Topology
    # ---------------------------------------------------------
    bm = bmesh.new()
    ring_bm_verts = []

    # Create all ring vertices
    for rdef in ring_defs:
        stype = rdef[0]
        z_v = rdef[1]
        p1_v = rdef[2]
        p2_v = rdef[3] if len(rdef) > 3 else 0.0
        b_fac = rdef[4] if len(rdef) > 4 else 0.0
        f_fade = rdef[5] if len(rdef) > 5 else 0.0
        e_r = rdef[6] if len(rdef) > 6 else 0.5

        coords = build_ring_vertices(stype, z_v, p1_v, p2_v, b_fac, f_fade, e_r)
        bm_ring = [bm.verts.new(pt) for pt in coords]
        ring_bm_verts.append(bm_ring)

    # Fill Bottom Cap (Z = 0.00)
    bottom_cap_center = bm.verts.new((0.0, 0.0, 0.0))
    bottom_ring = ring_bm_verts[0]
    for i in range(NUM_SEGS):
        i_next = (i + 1) % NUM_SEGS
        bm.faces.new([bottom_cap_center, bottom_ring[i_next], bottom_ring[i]])

    # Connect Rings with Quad Faces
    for r in range(len(ring_bm_verts) - 1):
        r1 = ring_bm_verts[r]
        r2 = ring_bm_verts[r + 1]
        for i in range(NUM_SEGS):
            i_next = (i + 1) % NUM_SEGS
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Fill Top Cap (Z = 6.02)
    top_ring = ring_bm_verts[-1]
    top_cap_center = bm.verts.new((0.0, 0.0, 6.02))
    for i in range(NUM_SEGS):
        i_next = (i + 1) % NUM_SEGS
        bm.faces.new([top_cap_center, top_ring[i], top_ring[i_next]])

    # ---------------------------------------------------------
    # 5. Weathering Perturbation & Clean-up
    # ---------------------------------------------------------
    random.seed(101)
    for v in bm.verts:
        # Organic edge noise simulating eroded/weathered stone structure
        noise_amp = 0.0022
        if v.co.z < 0.45 or v.co.z > 5.70:
            noise_amp = 0.004  # Higher chipping on base plinth & top abacus corners
        v.co.x += random.uniform(-noise_amp, noise_amp)
        v.co.y += random.uniform(-noise_amp, noise_amp)
        v.co.z += random.uniform(-noise_amp, noise_amp)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # ---------------------------------------------------------
    # 6. Finalize Mesh & Object in Blender
    # ---------------------------------------------------------
    mesh_data = bpy.data.meshes.new("WeatheredPillarMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    pillar_obj = bpy.data.objects.new("WeatheredClassicalPillar", mesh_data)
    bpy.context.collection.objects.link(pillar_obj)

    bpy.context.view_layer.objects.active = pillar_obj
    pillar_obj.select_set(True)

    # Smooth Shading
    bpy.ops.object.shade_smooth()

    # ---------------------------------------------------------
    # 7. Procedural Weathering Modifiers (Bevel + Stone Grain Displacement)
    # ---------------------------------------------------------
    # A. Bevel Modifier for slightly chipped/worn stone edges
    bevel_mod = pillar_obj.modifiers.new(name="StoneEdgeWear", type='BEVEL')
    bevel_mod.width = 0.007
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(34.0)

    # B. Procedural Stone Texture Displace
    stone_tex = bpy.data.textures.new("StoneSurfacePitting", type='CLOUDS')
    stone_tex.noise_scale = 0.09
    stone_tex.noise_depth = 4

    disp_mod = pillar_obj.modifiers.new(name="StoneWeathering", type='DISPLACE')
    disp_mod.texture = stone_tex
    disp_mod.strength = 0.006
    disp_mod.mid_level = 0.5

create_weathered_pillar()
