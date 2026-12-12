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

def get_stem_frame(t):
    """
    Computes stem position and local coordinate frame for t in [0, 1].
    The stem starts at a tilted leaning base (t=0) and curves upward to t=1.
    """
    z = 2.10 * t
    # Leaning root base curving smoothly to vertical alignment at top
    x = 0.42 * ((1.0 - t) ** 1.8) - 0.05
    y = 0.15 * math.sin((1.0 - t) * math.pi * 0.85)
    pos = Vector((x, y, z))

    # Tangent calculation via finite differences
    dt = 0.001
    t_next = min(1.0, t + dt)
    z_n = 2.10 * t_next
    x_n = 0.42 * ((1.0 - t_next) ** 1.8) - 0.05
    y_n = 0.15 * math.sin((1.0 - t_next) * math.pi * 0.85)
    tangent = (Vector((x_n, y_n, z_n)) - pos).normalized()

    # Orthogonal reference frame
    ref = Vector((0.0, 1.0, 0.0))
    if abs(tangent.dot(ref)) > 0.9:
        ref = Vector((1.0, 0.0, 0.0))

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 40         # Radial segments
    num_stem_rings = 40   # Stem vertical resolution

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Profile: Swollen tilted base, slender mid-stem, flaring smoothly to cap base at top
        if t < 0.25:
            r = 0.22 + 0.08 * ((1.0 - (t / 0.25)) ** 2)
        elif t > 0.70:
            top_t = (t - 0.70) / 0.30
            r = 0.13 + 0.07 * (top_t ** 1.5)
        else:
            r = 0.13 - 0.01 * math.sin((t - 0.25) / 0.45 * math.pi)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Surface bumpiness & fine vertical striations on pale stem
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 8.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.016
            striae = math.sin(angle * 14.0 + t * 5.0) * 0.004
            
            r_disp = r + bump + striae
            
            # Root flare asymmetry at tilted base
            if t < 0.15:
                r_disp *= (1.0 + 0.18 * cos_a * (1.0 - t / 0.15))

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
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.02, 0.01, 0.04))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # ==========================================
    # 2. UPPER STEM SKIRT / ANNULUS
    # ==========================================
    skirt_t = 0.78
    skirt_idx = int(num_stem_rings * skirt_t)
    skirt_stem_ring = stem_ring_verts[skirt_idx]
    skirt_pos, skirt_tan, skirt_norm, skirt_bin = get_stem_frame(skirt_t)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 16.0) * 0.008
        skirt_r = 0.28 + pleat
        skirt_z_drop = -0.10 + math.cos(angle * 6.0) * 0.008

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + skirt_tan * skirt_z_drop
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD CONVEX MUSHROOM CAP
    # ==========================================
    # The cap sits atop the stem (t=1.0) and crowns it completely.
    cap_pos, cap_tan, cap_norm, cap_bin = get_stem_frame(1.0)
    
    # Cap coordinate transformation matrix (Local Z along stem top tangent)
    cap_rot = Matrix((cap_norm, cap_bin, cap_tan)).transposed().to_4x4()
    cap_mat = Matrix.Translation(cap_pos) @ cap_rot

    cap_radius = 1.42
    r_stem_top = 0.20
    u_stem = r_stem_top / cap_radius  # Normalized inner radius connecting to stem
    num_cap_rings = 22

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        frac = i / (num_cap_rings - 1)
        
        # Radial grid sampling
        u_top = 0.02 + 0.98 * frac
        u_bot = u_stem + (1.0 - u_stem) * frac

        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic asymmetrical rim scalloping
            rim_wobble = 1.0 + 0.032 * math.sin(5.0 * theta + 0.4) + 0.016 * math.sin(9.0 * theta)

            # --- UNDERSIDE PROFILE ---
            r_bot = u_bot * cap_radius * rim_wobble
            u_bot_rel = (u_bot - u_stem) / (1.0 - u_stem)
            z_bot_rel = -0.15 * (u_bot_rel ** 1.3)

            # --- TOP PROFILE (BROAD DOME) ---
            r_top = u_top * cap_radius * rim_wobble
            thick = 0.055 + 0.065 * ((1.0 - u_top) ** 1.4)
            u_top_eff = max(0.0, u_top - u_stem) / (1.0 - u_stem)
            z_top_base = -0.15 * (u_top_eff ** 1.3) + thick

            # Surface detail: subtle radial ridges and organic bumps
            rad_wrinkle = 0.008 * (u_top ** 1.5) * math.sin(20.0 * theta)
            noise_val = organic_noise(Vector((cos_t * r_top, sin_t * r_top, z_top_base)), scale=2.2) * 0.020
            z_top_final = z_top_base + rad_wrinkle + noise_val

            # Vertex creation in local cap frame
            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_top, sin_t * r_top, z_top_final)))
            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_bot, sin_t * r_bot, z_bot_rel)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Cap apex center vertex (top dome peak)
    z_apex_final = 0.12 + organic_noise(Vector((0, 0, 0.12)), scale=2.2) * 0.015
    top_apex = bm.verts.new(cap_mat @ Vector((0.0, 0.0, z_apex_final)))
    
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
    total_gills = 88
    gill_blade_segs = 8
    gill_thick = 0.003

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            u_start_g, u_end_g, max_depth = u_stem + 0.02, 0.95, 0.11
        elif g % 2 == 0:
            u_start_g, u_end_g, max_depth = u_stem + 0.25, 0.95, 0.08
        else:
            u_start_g, u_end_g, max_depth = u_stem + 0.48, 0.95, 0.05

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0.0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        rim_wobble = 1.0 + 0.032 * math.sin(5.0 * g_angle + 0.4) + 0.016 * math.sin(9.0 * g_angle)

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            u_g = u_start_g + (u_end_g - u_start_g) * frac
            r_g = u_g * cap_radius * rim_wobble

            u_bot_rel = (u_g - u_stem) / (1.0 - u_stem)
            z_attach = -0.15 * (u_bot_rel ** 1.3)

            depth_profile = math.sin(frac * math.pi) ** 0.65
            wavy_edge = 0.005 * math.sin(frac * math.pi * 3.0 + g_angle * 5.0)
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

    # Subdivision surface modifier for smooth curves
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
