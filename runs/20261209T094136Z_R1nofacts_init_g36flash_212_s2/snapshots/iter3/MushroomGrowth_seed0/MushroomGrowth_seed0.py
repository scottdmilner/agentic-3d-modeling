import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)

def organic_noise(pos, scale=1.0):
    """Procedural multi-frequency noise for organic surface detailing."""
    x, y, z = pos.x * scale, pos.y * scale, pos.z * scale
    val = math.sin(x * 2.3 + z * 1.7) * math.cos(y * 2.1 + x * 1.1)
    val += 0.5 * math.sin(x * 4.7 - y * 3.3 + z * 2.9)
    val += 0.25 * math.sin(y * 8.5 + z * 9.1 - x * 4.3)
    val += 0.125 * math.sin(x * 17.1 + y * 15.3 + z * 13.7)
    return val * 0.35

def stem_curve_pos(t):
    """3D space curve of the stem from tilted base (t=0) to top (t=1)."""
    z = 2.20 * t
    x = 0.42 * ((1.0 - t) ** 1.8) - 0.05
    y = 0.12 * math.sin((1.0 - t) * math.pi * 0.85)
    return Vector((x, y, z))

def get_stem_frame(t):
    """
    Computes stem position and robust local coordinate frame for t in [0, 1].
    Uses central differences to ensure non-zero tangent at boundaries t=0 and t=1.
    """
    pos = stem_curve_pos(t)

    dt = 0.005
    t0 = max(0.0, t - dt)
    t1 = min(1.0, t + dt)
    tangent = (stem_curve_pos(t1) - stem_curve_pos(t0)).normalized()

    # Orthogonal reference frame
    ref = Vector((0.0, 1.0, 0.0))
    if abs(tangent.dot(ref)) > 0.9:
        ref = Vector((1.0, 0.0, 0.0))

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def get_stem_radius(t):
    """
    Smooth, organic stem radius profile:
    Bulbous root base at bottom smoothly transitioning to slender stem and flaring into cap top.
    """
    bulb = 0.18 * math.exp(-((t / 0.16) ** 2))
    flare = 0.06 * (t ** 2.2)
    return 0.125 + bulb + flare

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 44         # Radial resolution
    num_stem_rings = 40   # Stem vertical resolution

    # ==========================================
    # 1. STEM GEOMETRY WITH ORGANIC BULBOUS BASE
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)
        r = get_stem_radius(t)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Surface bumpiness & fine vertical striations on pale stem
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 8.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.015
            striae = math.sin(angle * 12.0 + t * 4.0) * 0.003
            
            r_disp = r + bump + striae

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

    # Smooth, rounded bulbous root base bottom cap
    bottom_ring = stem_ring_verts[0]
    b_pos0, b_tan0, _, _ = get_stem_frame(0.0)
    root_bottom_center = bm.verts.new(b_pos0 - b_tan0 * 0.06)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([root_bottom_center, bottom_ring[j_next], bottom_ring[j]])

    # ==========================================
    # 2. UPPER STEM SKIRT / ANNULUS
    # ==========================================
    skirt_t = 0.74
    skirt_idx = int(num_stem_rings * skirt_t)
    skirt_stem_ring = stem_ring_verts[skirt_idx]
    skirt_pos, skirt_tan, skirt_norm, skirt_bin = get_stem_frame(skirt_t)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 16.0) * 0.006
        skirt_r = 0.26 + pleat
        skirt_z_drop = -0.08 + math.cos(angle * 6.0) * 0.006

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + skirt_tan * skirt_z_drop
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD UMBRELLA-LIKE MUSHROOM CAP
    # ==========================================
    cap_pos, cap_tan, cap_norm, cap_bin = get_stem_frame(1.0)
    
    # Cap local coordinate transformation matrix (Local Z aligns with top stem tangent)
    cap_rot = Matrix((cap_norm, cap_bin, cap_tan)).transposed().to_4x4()
    cap_mat = Matrix.Translation(cap_pos) @ cap_rot

    cap_radius = 1.45
    cap_height = 0.44
    r_stem_top = get_stem_radius(1.0)
    u_stem = r_stem_top / cap_radius  # Inner radius fraction connecting to stem

    num_cap_rings = 22

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        u_top = (i + 1) / num_cap_rings
        u_bot = u_stem + (1.0 - u_stem) * (i / (num_cap_rings - 1))

        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic asymmetrical rim scalloping
            rim_wobble = 1.0 + 0.03 * math.sin(5.0 * theta + 0.4) + 0.015 * math.sin(9.0 * theta)

            # --- UNDERSIDE PROFILE ---
            r_bot = u_bot * cap_radius * rim_wobble
            u_bot_rel = (u_bot - u_stem) / (1.0 - u_stem)
            z_bot = 0.05 * math.sin(u_bot_rel * math.pi) - 0.10 * (u_bot_rel ** 1.4)

            # --- TOP PROFILE (BROAD CONVEX DOME) ---
            r_top = u_top * cap_radius * rim_wobble
            z_top_base = cap_height * (1.0 - (u_top ** 1.6)) - 0.06 * (u_top ** 3.0)

            # Surface detail: subtle radial wrinkles and organic bumps
            rad_wrinkle = 0.007 * (u_top ** 1.5) * math.sin(18.0 * theta)
            noise_val = organic_noise(Vector((cos_t * r_top, sin_t * r_top, z_top_base)), scale=2.0) * 0.018
            z_top = z_top_base + rad_wrinkle + noise_val

            # Vertex creation in local cap frame
            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_top, sin_t * r_top, z_top)))
            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_bot, sin_t * r_bot, z_bot)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Cap apex center vertex (top dome peak)
    apex_z = cap_height + organic_noise(Vector((0, 0, cap_height)), scale=2.0) * 0.01
    top_apex = bm.verts.new(cap_mat @ Vector((0.0, 0.0, apex_z)))
    
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_apex, top_grid[0][j], top_grid[0][j_next]])

    # Cap top surface quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([
                top_grid[i][j],
                top_grid[i + 1][j],
                top_grid[i + 1][j_next],
                top_grid[i][j_next]
            ])

    # Cap underside surface quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([
                bot_grid[i][j],
                bot_grid[i][j_next],
                bot_grid[i + 1][j_next],
                bot_grid[i + 1][j]
            ])

    # Outer margin rim (connects top rim edge to bottom rim edge)
    outer_i = num_cap_rings - 1
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            top_grid[outer_i][j],
            top_grid[outer_i][j_next],
            bot_grid[outer_i][j_next],
            bot_grid[outer_i][j]
        ])

    # Connect stem top ring seamlessly to cap underside inner ring
    stem_top_ring = stem_ring_verts[-1]
    bot_inner_ring = bot_grid[0]
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            stem_top_ring[j],
            stem_top_ring[j_next],
            bot_inner_ring[j_next],
            bot_inner_ring[j]
        ])

    # ==========================================
    # 4. UNDERSIDE RADIAL GILLS
    # ==========================================
    total_gills = 80
    gill_blade_segs = 7
    gill_thick = 0.003

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            u_start_g, u_end_g, max_depth = u_stem + 0.02, 0.94, 0.10
        elif g % 2 == 0:
            u_start_g, u_end_g, max_depth = u_stem + 0.22, 0.94, 0.075
        else:
            u_start_g, u_end_g, max_depth = u_stem + 0.45, 0.94, 0.05

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0.0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        rim_wobble = 1.0 + 0.03 * math.sin(5.0 * g_angle + 0.4) + 0.015 * math.sin(9.0 * g_angle)

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            u_g = u_start_g + (u_end_g - u_start_g) * frac
            r_g = u_g * cap_radius * rim_wobble

            u_bot_rel = (u_g - u_stem) / (1.0 - u_stem)
            z_attach = 0.05 * math.sin(u_bot_rel * math.pi) - 0.10 * (u_bot_rel ** 1.4)

            depth_profile = math.sin(frac * math.pi) ** 0.65
            wavy_edge = 0.004 * math.sin(frac * math.pi * 3.0 + g_angle * 5.0)
            g_depth = max_depth * depth_profile + wavy_edge
            z_free = z_attach - g_depth

            pos_attach = Vector((cos_g * r_g, sin_g * r_g, z_attach))
            pos_free = Vector((cos_g * r_g, sin_g * r_g, z_free))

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

    # Recalculate face normals for consistent orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output to Object
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    # Smooth shading across polygons
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth organic curves
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
