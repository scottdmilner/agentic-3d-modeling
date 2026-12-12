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

def get_stem_frame(t):
    """
    Computes spine position and coordinate frame for t in [0, 1].
    The stem starts at a tilted, leaning base at t=0 and curves upward to t=1.
    """
    z = 2.25 * t
    # Leaning root curving smoothly to an upright apex
    x = 0.38 * ((1.0 - t) ** 1.7) - 0.05
    y = 0.16 * math.sin((1.0 - t) * math.pi * 0.85)
    pos = Vector((x, y, z))

    # Tangent via finite differences
    dt = 0.001
    t_next = min(1.0, t + dt)
    z_n = 2.25 * t_next
    x_n = 0.38 * ((1.0 - t_next) ** 1.7) - 0.05
    y_n = 0.16 * math.sin((1.0 - t_next) * math.pi * 0.85)
    tangent = (Vector((x_n, y_n, z_n)) - pos).normalized()

    # Perpendicular reference frame
    ref = Vector((0.0, 1.0, 0.0))
    if abs(tangent.dot(ref)) > 0.9:
        ref = Vector((1.0, 0.0, 0.0))

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 48         # Radial segment count for quad loops
    num_stem_rings = 45   # Stem vertical resolution

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Proportions: Slender stem tapering from tilted base, expanding slightly at cap attachment
        if t < 0.2:
            r = 0.18 + 0.06 * ((1.0 - (t / 0.2)) ** 2)
        elif t > 0.75:
            top_t = (t - 0.75) / 0.25
            r = 0.13 + 0.05 * (top_t ** 1.5)
        else:
            r = 0.13 - 0.01 * math.sin(t * math.pi)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Surface bumpiness & fine vertical striations on pale stem
            noise_pos = Vector((cos_a * 2.5, sin_a * 2.5, t * 10.0))
            bump = organic_noise(noise_pos, scale=1.6) * 0.018
            striae = math.sin(angle * 16.0 + t * 4.0) * 0.005
            
            r_disp = r + bump + striae
            
            # Root flare asymmetry at tilted base
            if t < 0.12:
                r_disp *= (1.0 + 0.2 * cos_a * (1.0 - t / 0.12))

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

    # Tilted root base bottom closure
    bottom_ring = stem_ring_verts[0]
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.02, 0.01, 0.04))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # ==========================================
    # 2. ANNULUS (RING / SKIRT ON UPPER STEM)
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.72)
    skirt_stem_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(0.72)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 20.0) * 0.01
        skirt_r = 0.32 + pleat
        skirt_z_drop = -0.12 + math.cos(angle * 8.0) * 0.012

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD CONVEX MUSHROOM CAP
    # ==========================================
    cap_top_pos, cap_tangent, cap_norm, cap_bin = get_stem_frame(1.0)
    
    # Cap coordinate space: local Z aligns with stem tangent pointing upward
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_trans = Matrix.Translation(cap_top_pos)
    cap_mat = cap_trans @ cap_rot

    cap_radius = 1.35
    u_stem = 0.133  # Normalized radius matching stem top attachment (~0.18 / 1.35)
    num_cap_rings = 24

    # Profile functions in cap local space
    def get_cap_profile(u):
        """Returns (z_top_base, z_bot_base) for normalized radial distance u in [0, 1]."""
        # Umbrella dome shape curving downwards toward rim
        z_dome = 0.52 * (1.0 - (u ** 1.7))
        z_umbo = 0.065 * math.exp(-((u / 0.24) ** 2))
        z_top_base = z_dome + z_umbo

        # Cap thickness (thicker near stem, thin at margin)
        thickness = 0.018 + 0.075 * ((1.0 - u) ** 1.4)
        z_bot_base = z_top_base - thickness

        return z_top_base, z_bot_base

    # Offset Z so that underside at u=u_stem sits EXACTLY at local Z=0 (stem tip junction)
    _, z_bot_stem = get_cap_profile(u_stem)
    z_offset = z_bot_stem

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        frac = i / (num_cap_rings - 1)
        
        # Top grid spans full cap radius from apex (u=0.03) to rim (u=1.0)
        u_top = 0.03 + 0.97 * frac
        # Bot grid spans from stem attachment (u=u_stem) to rim (u=1.0)
        u_bot = u_stem + (1.0 - u_stem) * frac

        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic rim distortion & scalloping
            rim_wobble = 1.0 + 0.035 * math.sin(5.0 * theta + 0.3) + 0.018 * math.sin(9.0 * theta) + 0.01 * math.cos(14.0 * theta)

            # --- TOP VERTEX ---
            r_top = u_top * cap_radius * rim_wobble
            z_t_base, _ = get_cap_profile(u_top)
            rad_wrinkle_top = 0.012 * (u_top ** 1.2) * math.sin(24.0 * theta + math.sin(4.0 * theta))
            noise_top = organic_noise(Vector((cos_t * r_top, sin_t * r_top, z_t_base)), scale=2.5) * 0.022
            z_top_final = (z_t_base + rad_wrinkle_top + noise_top) - z_offset

            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_top, sin_t * r_top, z_top_final)))
            top_ring.append(v_t)

            # --- BOTTOM VERTEX ---
            r_bot = u_bot * cap_radius * rim_wobble
            _, z_b_base = get_cap_profile(u_bot)
            rad_wrinkle_bot = 0.008 * (u_bot ** 1.2) * math.sin(24.0 * theta)
            z_bot_final = (z_b_base + rad_wrinkle_bot) - z_offset

            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_bot, sin_t * r_bot, z_bot_final)))
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Cap apex center vertex (closing top center)
    z_apex_base, _ = get_cap_profile(0.0)
    z_apex_final = z_apex_base + organic_noise(Vector((0, 0, z_apex_base)), scale=2.5) * 0.02 - z_offset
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

    # Cap outer margin rim (connects top rim to bottom rim)
    outer_i = num_cap_rings - 1
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            top_grid[outer_i][j],
            top_grid[outer_i][j_next],
            bot_grid[outer_i][j_next],
            bot_grid[outer_i][j]
        ])

    # Seamlessly bridge stem top ring to cap underside inner ring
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
    total_gills = 112
    gill_blade_segs = 10
    gill_thick = 0.0035

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Multi-tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            u_start_g, u_end_g, max_depth = 0.15, 0.96, 0.18
        elif g % 2 == 0:
            u_start_g, u_end_g, max_depth = 0.38, 0.96, 0.13
        else:
            u_start_g, u_end_g, max_depth = 0.62, 0.96, 0.08

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0.0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        rim_wobble = 1.0 + 0.035 * math.sin(5.0 * g_angle + 0.3) + 0.018 * math.sin(9.0 * g_angle)

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            u_g = u_start_g + (u_end_g - u_start_g) * frac
            r_g = u_g * cap_radius * rim_wobble

            _, z_b_base = get_cap_profile(u_g)
            rad_wrinkle_bot = 0.008 * (u_g ** 1.2) * math.sin(24.0 * g_angle)
            z_attach = (z_b_base + rad_wrinkle_bot) - z_offset

            depth_profile = math.sin(frac * math.pi) ** 0.7
            wavy_edge = 0.008 * math.sin(frac * math.pi * 4.0 + g_angle * 6.0)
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

    # Recalculate mesh face normals for consistent orientation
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

    # Subdivision surface for high quality organic curves
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
