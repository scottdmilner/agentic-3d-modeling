import math
import bmesh
import bpy
from mathutils import Vector


def create_weathered_pillar():
    # 1. Clear existing scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    bm = bmesh.new()

    # Settings
    r_shaft_bot = 0.45
    r_shaft_top = 0.38
    z_base_top = 0.85
    z_shaft_top = 4.25
    z_cap_top = 4.60
    z_abacus_top = 4.85
    num_flutes = 24
    r_res = 96  # radial resolution

    # Helper function for adding quad rings
    def add_profile_ring(radius, z, profile_shape=None):
        ring = []
        for s in range(r_res):
            angle = 2.0 * math.pi * s / r_res
            r = radius

            if profile_shape:
                r += profile_shape(angle, z)

            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        return ring

    def bridge_rings(ring1, ring2, smooth=True):
        faces = []
        for s in range(r_res):
            sn = (s + 1) % r_res
            f = bm.faces.new([ring1[s], ring1[sn], ring2[sn], ring2[s]])
            f.smooth = smooth
            faces.append(f)
        return faces

    # --- 1. BASE PLINTHS (Stepped Rectangular Base) ---
    def add_box(center, size):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
        
        # 8 corners
        v = [
            bm.verts.new((cx - sx, cy - sy, cz - sz)),
            bm.verts.new((cx + sx, cy - sy, cz - sz)),
            bm.verts.new((cx + sx, cy + sy, cz - sz)),
            bm.verts.new((cx - sx, cy + sy, cz - sz)),
            bm.verts.new((cx - sx, cy - sy, cz + sz)),
            bm.verts.new((cx + sx, cy - sy, cz + sz)),
            bm.verts.new((cx + sx, cy + sy, cz + sz)),
            bm.verts.new((cx - sx, cy + sy, cz + sz)),
        ]
        
        # 6 faces
        faces = [
            bm.faces.new([v[0], v[3], v[2], v[1]]), # Bottom
            bm.faces.new([v[4], v[5], v[6], v[7]]), # Top
            bm.faces.new([v[0], v[1], v[5], v[4]]), # Front
            bm.faces.new([v[1], v[2], v[6], v[5]]), # Right
            bm.faces.new([v[2], v[3], v[7], v[6]]), # Back
            bm.faces.new([v[3], v[0], v[4], v[7]]), # Left
        ]
        for f in faces:
            f.smooth = False

    # Lower Plinth
    add_box((0, 0, 0.125), (1.45, 1.45, 0.25))
    # Upper Plinth
    add_box((0, 0, 0.325), (1.25, 1.25, 0.15))

    # --- 2. BASE MOULDINGS (Torus & Scotia) ---
    base_profile_pts = [
        (0.40, 0.60), # Lower fillet
        (0.42, 0.60),
        (0.50, 0.58), # Lower Torus
        (0.58, 0.52),
        (0.62, 0.47), # Scotia
        (0.70, 0.49),
        (0.78, 0.53), # Upper Torus
        (0.85, 0.45), # Top fillet
    ]

    prev_ring = None
    for z_p, r_p in base_profile_pts:
        curr_ring = add_profile_ring(r_p, z_p)
        if prev_ring:
            bridge_rings(prev_ring, curr_ring, smooth=True)
        prev_ring = curr_ring

    # Cap base moulding top
    base_top_ring = prev_ring

    # --- 3. FLUTED SHAFT ---
    v_shaft_layers = 48
    shaft_rings = []

    def flute_shape(angle, z):
        # Normalized Z along shaft
        t = (z - z_base_top) / (z_shaft_top - z_base_top)
        
        # Fade out flutes near top and bottom ends
        fade = min(1.0, min(t / 0.05, (1.0 - t) / 0.05))
        fade = math.sin(fade * math.pi * 0.5)

        # Flute channel profile
        phase = (angle * num_flutes / (2.0 * math.pi)) % 1.0
        if 0.12 <= phase <= 0.88:
            norm_p = (phase - 0.12) / 0.76
            depth = 0.042 * math.sin(norm_p * math.pi) * fade
            return -depth
        return 0.0

    for i in range(v_shaft_layers + 1):
        t = i / v_shaft_layers
        z = z_base_top + t * (z_shaft_top - z_base_top)
        
        # Entasis (slight swelling in middle)
        entasis = 0.015 * math.sin(t * math.pi)
        r_curr = r_shaft_bot + (r_shaft_top - r_shaft_bot) * (t ** 1.1) + entasis
        
        ring = add_profile_ring(r_curr, z, profile_shape=flute_shape)
        shaft_rings.append(ring)

    # Bridge shaft to base
    bridge_rings(base_top_ring, shaft_rings[0], smooth=True)

    # Bridge shaft segments
    for i in range(v_shaft_layers):
        bridge_rings(shaft_rings[i], shaft_rings[i + 1], smooth=True)

    # --- 4. CAPITAL (Astragal, Necking, Echinus) ---
    cap_profile_pts = [
        (4.25, r_shaft_top),
        (4.29, r_shaft_top + 0.04), # Astragal bead
        (4.33, r_shaft_top),
        (4.42, r_shaft_top + 0.01), # Necking
        (4.55, r_shaft_top + 0.18), # Echinus flare
        (4.60, r_shaft_top + 0.20), # Echinus top lip
    ]

    prev_ring = shaft_rings[-1]
    for z_p, r_p in cap_profile_pts:
        curr_ring = add_profile_ring(r_p, z_p)
        bridge_rings(prev_ring, curr_ring, smooth=True)
        prev_ring = curr_ring

    cap_top_ring = prev_ring

    # --- 5. SQUARE ABACUS ---
    abacus_w1 = 1.22
    abacus_w2 = 1.30
    
    # Abacus bottom corners
    hw1 = abacus_w1 / 2.0
    hw2 = abacus_w2 / 2.0
    
    # Transition ring from round capital top to square abacus base
    abacus_bot_ring = []
    for s in range(r_res):
        angle = 2.0 * math.pi * s / r_res
        # Square mapping
        max_c = max(abs(math.cos(angle)), abs(math.sin(angle)))
        r_sq = hw1 / max(max_c, 1e-5)
        r_interp = r_sq * 0.92
        x = r_interp * math.cos(angle)
        y = r_interp * math.sin(angle)
        v = bm.verts.new((x, y, 4.60))
        abacus_bot_ring.append(v)

    bridge_rings(cap_top_ring, abacus_bot_ring, smooth=True)

    # Molded Abacus Box
    add_box((0, 0, 4.725), (abacus_w1, abacus_w1, 0.10))
    add_box((0, 0, 4.80), (abacus_w2, abacus_w2, 0.05))

    # --- 6. WEATHERING DISPLACEMENT & NOISE ---
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0005)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    def stone_noise(x, y, z):
        return (
            math.sin(x * 12.0 + z * 8.0) * 0.4 +
            math.cos(y * 15.0 - z * 10.0) * 0.3 +
            math.sin(x * 35.0 + y * 25.0 + z * 30.0) * 0.3
        )

    # Apply subtle organic weathering / chipping
    for v in bm.verts:
        p = v.co
        n = v.normal if v.normal.length > 0.001 else Vector((0, 0, 1))
        
        # Base subtle displacement
        disp = stone_noise(p.x, p.y, p.z) * 0.004
        
        # Wear at corners of plinth and top abacus
        if p.z < 0.4 or p.z > 4.65:
            disp += stone_noise(p.x * 2.0, p.y * 2.0, p.z * 2.0) * 0.005
            
        v.co += n * disp

    # Convert to mesh
    mesh = bpy.data.meshes.new("PillarMesh")
    bm.to_mesh(mesh)
    bm.free()

    pillar_obj = bpy.data.objects.new("Weathered_Classical_Pillar", mesh)
    bpy.context.collection.objects.link(pillar_obj)

    # Edge sharpness / Auto Smooth for architectural look
    pillar_obj.select_set(True)
    bpy.context.view_layer.objects.active = pillar_obj
    
    # Enable Auto Smooth on the mesh modifier/attribute level for Blender 5.0
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Edge Split / Smooth modifier for clean geometric architectural edges
    edge_split = pillar_obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    edge_split.split_angle = math.radians(35.0)

    # Center origin to ground center
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    bbox = [pillar_obj.matrix_world @ Vector(b) for b in pillar_obj.bound_box]
    min_z = min(b.z for b in bbox)
    pillar_obj.location = Vector((0, 0, -min_z))

    return pillar_obj


create_weathered_pillar()