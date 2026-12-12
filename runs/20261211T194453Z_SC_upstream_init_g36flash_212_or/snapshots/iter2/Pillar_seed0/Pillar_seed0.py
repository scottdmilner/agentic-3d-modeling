import math
import bmesh
import bpy
from mathutils import Vector


def create_weathered_pillar():
    # 1. Clear existing scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    bm = bmesh.new()

    # --- HELPER FUNCTIONS ---
    def add_box(center, size):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
        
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
        
        bm.faces.new([v[0], v[3], v[2], v[1]])  # Bottom
        bm.faces.new([v[4], v[5], v[6], v[7]])  # Top
        bm.faces.new([v[0], v[1], v[5], v[4]])  # Front
        bm.faces.new([v[1], v[2], v[6], v[5]])  # Right
        bm.faces.new([v[2], v[3], v[7], v[6]])  # Back
        bm.faces.new([v[3], v[0], v[4], v[7]])  # Left

    # --- 1. BASE PLINTHS ---
    add_box((0, 0, 0.125), (1.40, 1.40, 0.25))
    add_box((0, 0, 0.35), (1.18, 1.18, 0.20))

    # --- 2. REVOLVED PROFILE GENERATOR ---
    N_RAD = 96
    NUM_FLUTES = 24

    def flute_depth_at(z, z_start, z_end):
        if z < z_start or z > z_end:
            return 0.0
        rel = (z - z_start) / (z_end - z_start)
        fade = min(1.0, min(rel / 0.05, (1.0 - rel) / 0.05))
        return math.sin(fade * math.pi * 0.5)

    def generate_profile():
        pts = []
        
        # Base mouldings (z, radius, retains_flutes)
        pts.append((0.450, 0.54, False))
        pts.append((0.470, 0.54, False))
        
        # Lower Torus
        for i in range(7):
            a = math.pi * i / 6.0
            pts.append((0.470 + 0.08 * math.sin(a), 0.54 + 0.06 * math.sin(a), False))
            
        # Scotia (concave inward profile)
        for i in range(9):
            t = i / 8.0
            z_s = 0.55 + 0.14 * t
            r_s = 0.52 - 0.08 * math.sin(t * math.pi)
            pts.append((z_s, r_s, False))
            
        # Upper Torus
        for i in range(7):
            a = math.pi * i / 6.0
            pts.append((0.69 + 0.06 * math.sin(a), 0.48 + 0.04 * math.sin(a), False))
            
        # Transition into shaft
        pts.append((0.75, 0.44, False))
        pts.append((0.78, 0.42, True))

        # Fluted Shaft with Entasis
        z_shaft_start = 0.78
        z_shaft_end = 3.90
        n_shaft_steps = 42
        for i in range(1, n_shaft_steps):
            t = i / n_shaft_steps
            z_val = z_shaft_start + t * (z_shaft_end - z_shaft_start)
            entasis = 0.012 * math.sin(t * math.pi)
            r_val = 0.42 - 0.04 * (t ** 1.1) + entasis
            pts.append((z_val, r_val, True))

        pts.append((3.90, 0.38, True))
        pts.append((3.93, 0.38, False))

        # Capital: Astragal bead
        for i in range(7):
            a = math.pi * i / 6.0
            pts.append((3.93 + 0.04 * (1 - math.cos(a)), 0.38 + 0.035 * math.sin(a), False))

        # Necking band
        pts.append((4.00, 0.38, False))
        pts.append((4.08, 0.385, False))

        # Horizontal rings (Annulets)
        pts.append((4.09, 0.40, False))
        pts.append((4.11, 0.39, False))
        pts.append((4.12, 0.41, False))
        pts.append((4.14, 0.40, False))

        # Echinus flare
        for i in range(10):
            t = i / 9.0
            z_e = 4.14 + 0.22 * t
            r_e = 0.40 + 0.16 * math.sin(t * math.pi * 0.5)
            pts.append((z_e, r_e, False))

        # Capital top boundary
        pts.append((4.36, 0.56, False))
        pts.append((4.38, 0.56, False))

        return pts, z_shaft_start, z_shaft_end

    profile_pts, z_s_start, z_s_end = generate_profile()

    # Create radial rings
    rings = []
    for z_p, r_p, fluted in profile_pts:
        ring = []
        f_factor = flute_depth_at(z_p, z_s_start, z_s_end) if fluted else 0.0

        for s in range(N_RAD):
            angle = 2.0 * math.pi * s / N_RAD
            r = r_p

            if f_factor > 0.0:
                phase = (angle * NUM_FLUTES / (2.0 * math.pi)) % 1.0
                if 0.10 <= phase <= 0.90:
                    norm_p = (phase - 0.10) / 0.80
                    depth = 0.032 * math.sin(norm_p * math.pi) * f_factor
                    r -= depth

            x = r * math.cos(angle)
            y = r * math.sin(angle)
            ring.append(bm.verts.new((x, y, z_p)))
        rings.append(ring)

    # Bridge profile rings into quad strips
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for s in range(N_RAD):
            sn = (s + 1) % N_RAD
            bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])

    # Caps for solid revolved geometry
    bm.faces.new(rings[-1][::-1])  # Top cap of capital
    bm.faces.new(rings[0])         # Bottom cap of base moulding

    # --- 3. ABACUS (Square Capital Top) ---
    add_box((0, 0, 4.45), (1.14, 1.14, 0.14))
    add_box((0, 0, 4.54), (1.20, 1.20, 0.04))

    # --- 4. CLEANUP & NORMALS ---
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0001)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # --- 5. WEATHERING DISPLACEMENT ---
    def stone_noise(x, y, z):
        return (
            math.sin(x * 14.0 + z * 9.0) * 0.35 +
            math.cos(y * 16.0 - z * 11.0) * 0.35 +
            math.sin(x * 28.0 + y * 28.0 + z * 24.0) * 0.30
        )

    for v in bm.verts:
        p = v.co
        n = v.normal if v.normal.length > 0.001 else Vector((0, 0, 1))
        
        disp = stone_noise(p.x, p.y, p.z) * 0.0035
        
        # Weathering near top and bottom edges
        if p.z < 0.45 or p.z > 4.38:
            dist_center = math.sqrt(p.x * p.x + p.y * p.y)
            if dist_center > 0.4:
                disp += stone_noise(p.x * 3.0, p.y * 3.0, p.z * 3.0) * 0.004
                
        v.co += n * disp

    # Convert to mesh
    mesh = bpy.data.meshes.new("Weathered_Pillar_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    pillar_obj = bpy.data.objects.new("Weathered_Classical_Pillar", mesh)
    bpy.context.collection.objects.link(pillar_obj)

    # Shading and Edge Split for architectural definition
    pillar_obj.select_set(True)
    bpy.context.view_layer.objects.active = pillar_obj

    for poly in mesh.polygons:
        poly.use_smooth = True

    edge_split = pillar_obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    edge_split.split_angle = math.radians(35.0)

    # Position object origin at exact base bottom
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    bbox = [pillar_obj.matrix_world @ Vector(b) for b in pillar_obj.bound_box]
    min_z = min(b.z for b in bbox)
    pillar_obj.location = Vector((0, 0, -min_z))

    return pillar_obj


create_weathered_pillar()