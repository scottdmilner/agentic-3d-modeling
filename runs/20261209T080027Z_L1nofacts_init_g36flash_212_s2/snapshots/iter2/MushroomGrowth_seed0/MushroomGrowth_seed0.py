import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)

def organic_noise(pos, scale=1.0):
    """Procedural multi-frequency organic noise."""
    x, y, z = pos.x * scale, pos.y * scale, pos.z * scale
    val = math.sin(x * 2.3 + z * 1.7) * math.cos(y * 2.1 + x * 1.1)
    val += 0.5 * math.sin(x * 4.7 - y * 3.3 + z * 2.9)
    val += 0.25 * math.sin(y * 8.5 + z * 9.1 - x * 4.3)
    val += 0.125 * math.sin(x * 17.1 + y * 15.3 + z * 13.7)
    return val * 0.35

def bumpy_stem_noise(pos, scale=3.5):
    """3D noise for a rough, bumpy, nodular stem surface."""
    x, y, z = pos.x * scale, pos.y * scale, pos.z * scale
    n1 = math.sin(x * 2.1 + z * 4.3) * math.cos(y * 2.4 - z * 3.1)
    n2 = math.sin(x * 5.2 - y * 4.8 + z * 2.7) * 0.5
    n3 = math.cos(x * 11.3 + y * 10.7 + z * 12.1) * 0.25
    n4 = math.sin(x * 23.1 - y * 21.5 + z * 24.3) * 0.12
    raw = n1 + n2 + n3 + n4
    # Nodular bumps (voronoi-like response)
    bump = math.pow(max(0.0, raw * 0.4 + 0.5), 2.0) - 0.25
    return bump * 0.035

def eval_stem_pos(t):
    """Computes spine center position along normalized length t in [0, 1]."""
    z = 2.3 * t
    # Leaning root leaning out at tilted base, straightening gracefully near cap
    x = 0.45 * math.cos(t * math.pi * 0.5) - 0.45 * math.pow(max(0.0, 1.0 - t), 1.8)
    y = 0.20 * math.sin(t * math.pi * 0.85)
    return Vector((x, y, z))

def get_stem_frame(t):
    """
    Computes spine position and robust local coordinate frame for t in [0, 1].
    Uses centered finite differences to guarantee non-zero valid vectors.
    """
    pos = eval_stem_pos(t)

    t1 = max(0.0, t - 0.002)
    t2 = min(1.0, t + 0.002)
    p1 = eval_stem_pos(t1)
    p2 = eval_stem_pos(t2)
    
    tangent = (p2 - p1).normalized()
    if tangent.length < 1e-4:
        tangent = Vector((0.0, 0.0, 1.0))

    if abs(tangent.z) > 0.92:
        ref = Vector((1.0, 0.0, 0.0))
    else:
        ref = Vector((0.0, 0.0, 1.0))

    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 64        # Radial resolution for clean quad topology
    num_stem_rings = 50

    # ==========================================
    # 1. CURVED STEM WITH ROUGH BUMPY SURFACE
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Radial profile along stem length:
        # Flared root base -> slender middle stem -> upper flare cap junction
        if t < 0.20:
            flare = math.pow(1.0 - (t / 0.20), 2.0)
            r = 0.20 * (1.0 + 1.35 * flare)
        elif t > 0.80:
            top_flare = (t - 0.80) / 0.20
            r = 0.15 + 0.09 * math.pow(top_flare, 1.3)
        else:
            r = 0.15 + 0.02 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Rough, bumpy, pale surface displacement (no heavy longitudinal ridges)
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 7.0))
            bump = bumpy_stem_noise(noise_pos, scale=2.8)
            
            # Subtle organic variation around circumference
            micro_bump = organic_noise(Vector((cos_a * 5.0, sin_a * 5.0, t * 12.0)), scale=1.5) * 0.012

            r_disp = r + bump + micro_bump
            
            # Additional asymmetry at tilted base root foot
            if t < 0.12:
                r_disp *= (1.0 + 0.22 * cos_a * (1.0 - t / 0.12))

            offset = (normal * cos_a + binormal * sin_a) * r_disp
            v = bm.verts.new(pos + offset)
            ring.append(v)
            
        stem_ring_verts.append(ring)

    # Stem quad faces
    for i in range(num_stem_rings - 1):
        r1 = stem_ring_verts[i]
        r2 = stem_ring_verts[i + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Tilted root base bottom cap
    bottom_ring = stem_ring_verts[0]
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.02, 0.01, 0.06))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # Soil / mycelial elements around tilted base root
    num_clods = 14
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
        c_dist = random.uniform(0.25, 0.46)
        c_center = b_center_pos + Vector((math.cos(c_angle) * c_dist, math.sin(c_angle) * c_dist, random.uniform(-0.04, 0.05)))
        
        c_sub = 8
        c_rad = random.uniform(0.04, 0.09)
        c_ring = []
        for ci in range(c_sub):
            ca = (ci / c_sub) * math.pi * 2.0
            cp = c_center + Vector((math.cos(ca) * c_rad, math.sin(ca) * c_rad, random.uniform(-0.01, 0.04)))
            c_ring.append(bm.verts.new(cp))
            
        c_top = bm.verts.new(c_center + Vector((0, 0, c_rad * 1.1)))
        c_bot = bm.verts.new(c_center - Vector((0, 0, c_rad * 0.4)))
        for ci in range(c_sub):
            ci_next = (ci + 1) % c_sub
            bm.faces.new([c_top, c_ring[ci], c_ring[ci_next]])
            bm.faces.new([c_bot, c_ring[ci_next], c_ring[ci]])

    # ==========================================
    # 2. ANNULUS (RING / SKIRT ON UPPER STEM)
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.74)
    skirt_stem_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(0.74)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 20.0) * 0.014
        skirt_r = 0.36 + pleat
        skirt_z_drop = -0.13 + math.cos(angle * 8.0) * 0.016

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD TAN MUSHROOM CAP
    # ==========================================
    stem_top_pos, stem_top_tan, stem_top_norm, stem_top_bin = get_stem_frame(1.0)
    
    # Coordinate frame at top of stem for cap orientation
    cap_mat = Matrix.Translation(stem_top_pos) @ Matrix((stem_top_norm, stem_top_bin, stem_top_tan)).transposed().to_4x4()

    stem_top_ring = stem_ring_verts[-1]
    r_stem_top = 0.24

    num_cap_rings = 24
    cap_radius = 1.48

    bot_grid = []
    top_grid = []

    for i in range(num_cap_rings):
        frac = (i + 1) / num_cap_rings
        r_base = r_stem_top + (cap_radius - r_stem_top) * frac
        
        bot_ring = []
        top_ring = []

        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Organic rim wobble / undulating cap margin
            wobble = 1.0 + 0.035 * math.sin(5.0 * angle + 0.4) + 0.018 * math.sin(11.0 * angle) + 0.012 * math.cos(17.0 * angle)
            r_curr = r_base * wobble

            # Cap underside profile
            z_bot = 0.16 * math.sin(frac * math.pi * 0.5)

            # Umbrella dome profile with central umbo peak
            z_dome = 0.42 * (1.0 - math.pow(frac, 1.9))
            z_umbo = 0.08 * math.exp(-math.pow(frac / 0.28, 2.0))

            # Organic cap surface noise & radial micro wrinkles
            radial_wrinkles = 0.015 * math.pow(frac, 1.2) * math.sin(26.0 * angle + 2.0 * math.sin(4.0 * angle))
            surf_noise = organic_noise(Vector((cos_a * r_curr, sin_a * r_curr, z_dome * 2.0)), scale=2.5) * 0.022

            thickness = 0.065 * (1.0 - frac) + 0.018
            z_top = z_bot + thickness + z_dome + z_umbo + radial_wrinkles + surf_noise

            v_bot_pos = cap_mat @ Vector((cos_a * r_curr, sin_a * r_curr, z_bot))
            v_top_pos = cap_mat @ Vector((cos_a * r_curr, sin_a * r_curr, z_top))

            bot_ring.append(bm.verts.new(v_bot_pos))
            top_ring.append(bm.verts.new(v_top_pos))

        bot_grid.append(bot_ring)
        top_grid.append(top_ring)

    # Stitch stem top ring seamlessly to innermost cap underside ring
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            stem_top_ring[j],
            stem_top_ring[j_next],
            bot_grid[0][j_next],
            bot_grid[0][j]
        ])

    # Cap underside surface quads
    for i in range(num_cap_rings - 1):
        r1 = bot_grid[i]
        r2 = bot_grid[i + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Outer margin rim bridging cap underside to cap top surface
    last_i = num_cap_rings - 1
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            bot_grid[last_i][j],
            bot_grid[last_i][j_next],
            top_grid[last_i][j_next],
            top_grid[last_i][j]
        ])

    # Cap top surface quads
    for i in range(num_cap_rings - 1):
        r1 = top_grid[i]
        r2 = top_grid[i + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([r2[j], r2[j_next], r1[j_next], r1[j]])

    # Cap top apex center cap
    z_apex_top = 0.065 + 0.42 + 0.08 + organic_noise(Vector((0, 0, 1.0)), scale=2.5) * 0.022
    top_apex_pos = cap_mat @ Vector((0.0, 0.0, z_apex_top))
    top_apex_vert = bm.verts.new(top_apex_pos)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_grid[0][j], top_grid[0][j_next], top_apex_vert])

    # ==========================================
    # 4. HIGH-DETAIL PROCEDURAL RADIAL GILLS
    # ==========================================
    total_gills = 136
    gill_blade_segs = 11
    gill_thick = 0.004

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            frac_start, frac_end, max_depth = 0.05, 0.95, 0.20
        elif g % 2 == 0:
            frac_start, frac_end, max_depth = 0.35, 0.95, 0.14
        else:
            frac_start, frac_end, max_depth = 0.60, 0.95, 0.085

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0.0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        for k in range(gill_blade_segs):
            k_frac = k / (gill_blade_segs - 1)
            c_frac = frac_start + (frac_end - frac_start) * k_frac

            r_base = r_stem_top + (cap_radius - r_stem_top) * c_frac
            wobble = 1.0 + 0.035 * math.sin(5.0 * g_angle + 0.4) + 0.018 * math.sin(11.0 * g_angle)
            r_curr = r_base * wobble

            z_attach = 0.16 * math.sin(c_frac * math.pi * 0.5)
            
            depth_curve = math.sin(k_frac * math.pi) ** 0.8
            wavy_edge = 0.010 * math.sin(k_frac * math.pi * 4.0 + g_angle * 7.0)
            g_depth = max_depth * depth_curve + wavy_edge
            z_free = z_attach - g_depth

            pos_attach = Vector((cos_g * r_curr, sin_g * r_curr, z_attach))
            pos_free = Vector((cos_g * r_curr, sin_g * r_curr, z_free))

            v_lt = bm.verts.new(cap_mat @ (pos_attach + off))
            v_rt = bm.verts.new(cap_mat @ (pos_attach - off))
            v_lb = bm.verts.new(cap_mat @ (pos_free + off))
            v_rb = bm.verts.new(cap_mat @ (pos_free - off))

            b_left_top.append(v_lt)
            b_right_top.append(v_rt)
            b_left_bot.append(v_lb)
            b_right_bot.append(v_rb)

        # Gill quad side faces & bottom edge
        for k in range(gill_blade_segs - 1):
            bm.faces.new([b_left_top[k], b_left_top[k + 1], b_left_bot[k + 1], b_left_bot[k]])
            bm.faces.new([b_right_top[k + 1], b_right_top[k], b_right_bot[k], b_right_bot[k + 1]])
            bm.faces.new([b_left_bot[k], b_left_bot[k + 1], b_right_bot[k + 1], b_right_bot[k]])

        # Gill end caps
        bm.faces.new([b_left_top[0], b_left_bot[0], b_right_bot[0], b_right_top[0]])
        bm.faces.new([b_left_top[-1], b_right_top[-1], b_right_bot[-1], b_left_bot[-1]])

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output to Object
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    # Enable smooth shading across polygons
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Subdivision surface for organic continuity
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    # Presentation view orientation
    mushroom_obj.rotation_euler = (math.radians(7), math.radians(-9), math.radians(14))

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
