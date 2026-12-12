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

def get_stem_pos(t):
    """Trajectory of the curved mushroom stem from tilted base to top."""
    z = 2.4 * t
    x = 0.38 * math.cos(t * math.pi * 0.5) - 0.38 * ((1.0 - t) ** 1.8)
    y = 0.16 * math.sin(t * math.pi * 0.85)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Computes spine position and clean coordinate frame for t in [0, 1]."""
    pos = get_stem_pos(t)
    dt = 0.005
    t0 = max(0.0, t - dt)
    t1 = min(1.0, t + dt)
    tangent = (get_stem_pos(t1) - get_stem_pos(t0)).normalized()

    up = Vector((0.0, 0.0, 1.0))
    if abs(tangent.dot(up)) > 0.92:
        ref = Vector((1.0, 0.0, 0.0))
    else:
        ref = up

    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 64  # Shared radial resolution for clean quad topology
    num_stem_rings = 50

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Flaring tilted root base -> slender mid-stem -> flaring apex
        if t < 0.20:
            flare = (1.0 - (t / 0.20)) ** 2
            r = 0.20 * (1.0 + 1.5 * flare)
        elif t > 0.80:
            top_flare = (t - 0.80) / 0.20
            r = 0.15 + 0.10 * (top_flare ** 1.3)
        else:
            r = 0.15 + 0.02 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Bumpy pale surface displacement & vertical striations
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 8.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.022
            striae = math.sin(angle * 20.0 + t * 3.0) * 0.006

            r_disp = r + bump + striae

            # Asymmetric root foot at tilted base
            if t < 0.15:
                r_disp *= (1.0 + 0.3 * cos_a * (1.0 - t / 0.15))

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

    # Base organic soil elements
    random.seed(42)
    num_clods = 14
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
        c_dist = random.uniform(0.25, 0.48)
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
    # 2. ANNULUS / SKIRT ON UPPER STEM
    # ==========================================
    skirt_t = 0.74
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(skirt_t)
    skirt_stem_ring = stem_ring_verts[int(num_stem_rings * skirt_t)]

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 24.0) * 0.012
        skirt_r = 0.36 + pleat
        skirt_z_drop = -0.15 + math.cos(angle * 8.0) * 0.015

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

    # Orient cap alignment with top of stem
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_trans = Matrix.Translation(cap_top_pos)
    cap_mat = cap_trans @ cap_rot

    num_cap_rings = 26
    cap_radius = 1.45

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        u = (i + 1) / num_cap_rings  # Normalized radius from center to rim

        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic outer rim wobble & wavelike edge
            wobble = 1.0 + 0.04 * math.sin(5.0 * theta + 0.3) + 0.02 * math.sin(11.0 * theta) + 0.012 * math.cos(17.0 * theta)
            r_curr = u * cap_radius * wobble

            # Convex umbrella dome shape curving smoothly downward at edges
            # Dome height peaks at center and drops below 0 at the margin
            z_dome = 0.45 * math.cos(u * math.pi * 0.55)
            z_umbo = 0.07 * math.exp(-((u / 0.22) ** 2))  # Central umbo bump

            # Fine organic surface micro-details
            surface_noise = organic_noise(Vector((cos_t * r_curr, sin_t * r_curr, z_dome)), scale=2.5) * 0.022
            radial_ridges = 0.01 * (u ** 1.5) * math.sin(32.0 * theta)

            z_top = z_dome + z_umbo + surface_noise + radial_ridges

            # Cap thickness profile (thicker near stem, thin at margin)
            thickness = 0.08 * (1.0 - (u ** 1.2)) + 0.015
            z_bot = z_top - thickness

            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_curr, sin_t * r_curr, z_top)))
            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_curr, sin_t * r_curr, z_bot)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Cap apex center top point
    top_apex_z = 0.45 + 0.07 + organic_noise(Vector((0, 0, 0.5)), scale=2.5) * 0.022
    top_apex = bm.verts.new(cap_mat @ Vector((0, 0, top_apex_z)))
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

    # Outer cap rim bridge
    outer_i = num_cap_rings - 1
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            top_grid[outer_i][j],
            top_grid[outer_i][j_next],
            bot_grid[outer_i][j_next],
            bot_grid[outer_i][j]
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

    # Seamlessly connect top stem ring to cap underside inner ring
    stem_top_ring = stem_ring_verts[-1]
    bot_inner_ring = bot_grid[2]  # Connect to inner ring for natural transition
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            stem_top_ring[j],
            stem_top_ring[j_next],
            bot_inner_ring[j_next],
            bot_inner_ring[j]
        ])

    # ==========================================
    # 4. HIGH-DETAIL PROCEDURAL RADIAL GILLS
    # ==========================================
    total_gills = 112
    gill_blade_segs = 12
    gill_thick = 0.004

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            u_start, u_end, max_depth = 0.18, 0.96, 0.22
        elif g % 2 == 0:
            u_start, u_end, max_depth = 0.42, 0.96, 0.16
        else:
            u_start, u_end, max_depth = 0.65, 0.96, 0.10

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            u = u_start + (u_end - u_start) * frac

            wobble = 1.0 + 0.04 * math.sin(5.0 * g_angle + 0.3) + 0.02 * math.sin(11.0 * g_angle)
            r_curr = u * cap_radius * wobble

            z_dome = 0.45 * math.cos(u * math.pi * 0.55)
            z_umbo = 0.07 * math.exp(-((u / 0.22) ** 2))
            thickness = 0.08 * (1.0 - (u ** 1.2)) + 0.015
            z_attach = z_dome + z_umbo - thickness

            depth_curve = math.sin(frac * math.pi) ** 0.75
            wavy_edge = 0.012 * math.sin(frac * math.pi * 5.0 + g_angle * 8.0)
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

    # Smooth shading on all faces
    for face in bm.faces:
        face.smooth = True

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

    # Subdivision surface for high organic smoothness
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
