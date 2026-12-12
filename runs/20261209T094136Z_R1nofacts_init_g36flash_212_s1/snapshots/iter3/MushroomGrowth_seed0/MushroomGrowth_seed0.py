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
    """Procedural multi-frequency organic noise for surface displacement."""
    x, y, z = pos.x * scale, pos.y * scale, pos.z * scale
    val = math.sin(x * 2.3 + z * 1.7) * math.cos(y * 2.1 + x * 1.1)
    val += 0.5 * math.sin(x * 4.7 - y * 3.3 + z * 2.9)
    val += 0.25 * math.sin(y * 8.5 + z * 9.1 - x * 4.3)
    val += 0.125 * math.sin(x * 17.1 + y * 15.3 + z * 13.7)
    return val * 0.35

def get_stem_frame(t):
    """
    Computes stem spine position and orthonormal coordinate frame for t in [0, 1].
    t=0 is the tilted base anchored near ground; t=1 is the top meeting the cap.
    """
    height = 2.5
    z = height * t
    # Leaning upward curve starting from a tilted root base
    x = 0.35 * math.sin(t * math.pi * 0.7) - 0.25 * ((1.0 - t) ** 1.5)
    y = 0.18 * math.cos(t * math.pi * 0.6) - 0.18
    pos = Vector((x, y, z))

    # Exact analytical tangent
    dz = height
    dx = 0.35 * (math.pi * 0.7) * math.cos(t * math.pi * 0.7) + 0.25 * 1.5 * ((1.0 - t) ** 0.5)
    dy = -0.18 * (math.pi * 0.6) * math.sin(t * math.pi * 0.6)
    tangent = Vector((dx, dy, dz)).normalized()

    # Reference vector for smooth frame construction
    ref = Vector((0.0, 1.0, 0.0))
    if abs(tangent.dot(ref)) > 0.88:
        ref = Vector((1.0, 0.0, 0.0))

    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def get_cap_top_z(frac, theta):
    """Computes height offset of the cap top surface relative to cap local origin."""
    wobble = 1.0 + 0.035 * math.sin(5.0 * theta + 0.3) + 0.018 * math.sin(11.0 * theta)
    u = frac * wobble
    z_dome = 0.52 * (1.0 - (u ** 2.0))
    z_umbo = 0.08 * math.exp(-((u / 0.25) ** 2))
    radial_wrinkles = 0.014 * (u ** 1.3) * math.sin(24.0 * theta + math.sin(4.0 * theta))
    noise_val = organic_noise(Vector((math.cos(theta) * u * 2.0, math.sin(theta) * u * 2.0, z_dome)), scale=2.0) * 0.02
    return z_dome + z_umbo + radial_wrinkles + noise_val

def get_cap_bot_z(frac, theta, r_inner, cap_radius):
    """Computes height offset of the cap underside surface relative to cap local origin."""
    wobble = 1.0 + 0.035 * math.sin(5.0 * theta + 0.3) + 0.018 * math.sin(11.0 * theta)
    u_top = (r_inner + (cap_radius - r_inner) * frac) / cap_radius * wobble
    z_top_rim = get_cap_top_z(1.0, theta)
    rim_gap = 0.025
    # Smooth arch from stem junction (frac=0, z=0) to cap rim edge
    base_z = (frac ** 1.3) * (z_top_rim - rim_gap)
    curve_arch = 0.10 * math.sin(frac * math.pi)
    return base_z + curve_arch

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 64
    num_stem_rings = 50

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Profile: Tilted root base flare -> slender body -> top flare at cap junction
        if t < 0.15:
            flare = (1.0 - (t / 0.15)) ** 2
            r = 0.16 * (1.0 + 1.2 * flare)
        elif t > 0.78:
            top_flare = (t - 0.78) / 0.22
            r = 0.15 + 0.09 * (top_flare ** 1.3)
        else:
            r = 0.14 + 0.015 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Surface bumpiness and longitudinal fibrous striations
            bump = organic_noise(Vector((cos_a * 1.5, sin_a * 1.5, t * 6.0)), scale=1.5) * 0.02
            striae = math.sin(angle * 16.0 + t * 4.0) * 0.005
            r_disp = r + bump + striae

            # Extra root asymmetry near base
            if t < 0.10:
                r_disp *= (1.0 + 0.20 * cos_a * (1.0 - t / 0.10))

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

    # Bottom root cap
    bottom_ring = stem_ring_verts[0]
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.02, 0.0, 0.05))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # Base soil / mycelial clods surrounding root foot
    num_clods = 10
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.2, 0.2)
        c_dist = random.uniform(0.22, 0.40)
        c_center = b_center_pos + Vector((math.cos(c_angle) * c_dist, math.sin(c_angle) * c_dist, random.uniform(-0.02, 0.04)))
        c_sub = 7
        c_rad = random.uniform(0.04, 0.08)
        c_ring = []
        for ci in range(c_sub):
            ca = (ci / c_sub) * math.pi * 2.0
            cp = c_center + Vector((math.cos(ca) * c_rad, math.sin(ca) * c_rad, random.uniform(-0.01, 0.03)))
            c_ring.append(bm.verts.new(cp))
        c_top = bm.verts.new(c_center + Vector((0, 0, c_rad * 0.9)))
        c_bot = bm.verts.new(c_center - Vector((0, 0, c_rad * 0.3)))
        for ci in range(c_sub):
            ci_next = (ci + 1) % c_sub
            bm.faces.new([c_top, c_ring[ci], c_ring[ci_next]])
            bm.faces.new([c_bot, c_ring[ci_next], c_ring[ci]])

    # ==========================================
    # 2. ANNULUS (STEM SKIRT)
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.74)
    skirt_stem_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(0.74)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        pleat = math.sin(angle * 20.0) * 0.01
        skirt_r = 0.34 + pleat
        skirt_z_drop = -0.12 + math.cos(angle * 8.0) * 0.012

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. MUSHROOM CAP (DOMED umbrella TOP)
    # ==========================================
    cap_top_pos, cap_tangent, cap_norm, cap_bin = get_stem_frame(1.0)

    # Local frame matrix aligning cap Z with upper stem direction
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_mat = Matrix.Translation(cap_top_pos) @ cap_rot

    num_cap_rings = 30
    cap_radius = 1.60
    r_inner = 0.24  # Stem flare top radius

    top_grid = []
    bot_grid = []

    # Cap Top Apex vertex
    z_apex = get_cap_top_z(0.0, 0.0)
    v_apex = bm.verts.new(cap_mat @ Vector((0, 0, z_apex)))

    # Cap Top rings
    for i in range(num_cap_rings):
        frac = (i + 1) / num_cap_rings
        ring = []
        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            wobble = 1.0 + 0.035 * math.sin(5.0 * theta + 0.3) + 0.018 * math.sin(11.0 * theta)
            r_curr = frac * cap_radius * wobble
            z_t = get_cap_top_z(frac, theta)
            v = bm.verts.new(cap_mat @ Vector((math.cos(theta) * r_curr, math.sin(theta) * r_curr, z_t)))
            ring.append(v)
        top_grid.append(ring)

    # Cap Underside rings
    for i in range(num_cap_rings):
        frac = i / (num_cap_rings - 1)
        ring = []
        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            wobble = 1.0 + 0.035 * math.sin(5.0 * theta + 0.3) + 0.018 * math.sin(11.0 * theta)
            r_curr = (r_inner + (cap_radius - r_inner) * frac) * wobble
            z_b = get_cap_bot_z(frac, theta, r_inner, cap_radius)
            v = bm.verts.new(cap_mat @ Vector((math.cos(theta) * r_curr, math.sin(theta) * r_curr, z_b)))
            ring.append(v)
        bot_grid.append(ring)

    # Apex triangles
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([v_apex, top_grid[0][j], top_grid[0][j_next]])

    # Cap Top quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([top_grid[i][j], top_grid[i + 1][j], top_grid[i + 1][j_next], top_grid[i][j_next]])

    # Cap Underside quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([bot_grid[i][j], bot_grid[i][j_next], bot_grid[i + 1][j_next], bot_grid[i + 1][j]])

    # Outer margin rim
    outer_top = top_grid[-1]
    outer_bot = bot_grid[-1]
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([outer_top[j], outer_top[j_next], outer_bot[j_next], outer_bot[j]])

    # Seamless bridge between stem top ring and cap underside inner ring
    stem_top_ring = stem_ring_verts[-1]
    bot_inner_ring = bot_grid[0]
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([stem_top_ring[j], stem_top_ring[j_next], bot_inner_ring[j_next], bot_inner_ring[j]])

    # ==========================================
    # 4. HIGH-DETAIL RADIAL GILLS UNDER CAP
    # ==========================================
    total_gills = 120
    gill_blade_segs = 10
    gill_thick = 0.004

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            r_start_f, r_end_f, max_depth = 0.04, 0.95, 0.18
        elif g % 2 == 0:
            r_start_f, r_end_f, max_depth = 0.28, 0.95, 0.13
        else:
            r_start_f, r_end_f, max_depth = 0.52, 0.95, 0.08

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0))

        b_lt, b_rt = [], []
        b_lb, b_rb = [], []

        for k in range(gill_blade_segs):
            k_frac = k / (gill_blade_segs - 1)
            bot_frac = r_start_f + (r_end_f - r_start_f) * k_frac

            wobble = 1.0 + 0.035 * math.sin(5.0 * g_angle + 0.3) + 0.018 * math.sin(11.0 * g_angle)
            r_curr = (r_inner + (cap_radius - r_inner) * bot_frac) * wobble

            z_attach = get_cap_bot_z(bot_frac, g_angle, r_inner, cap_radius)
            depth_profile = math.sin(k_frac * math.pi) ** 0.8
            wavy = 0.010 * math.sin(k_frac * math.pi * 4.0 + g_angle * 6.0)
            depth = max_depth * depth_profile + wavy
            z_free = z_attach - depth

            pos_att = Vector((cos_g * r_curr, sin_g * r_curr, z_attach))
            pos_fr = Vector((cos_g * r_curr, sin_g * r_curr, z_free))

            v_lt = bm.verts.new(cap_mat @ (pos_att + off))
            v_rt = bm.verts.new(cap_mat @ (pos_att - off))
            v_lb = bm.verts.new(cap_mat @ (pos_fr + off))
            v_rb = bm.verts.new(cap_mat @ (pos_fr - off))

            b_lt.append(v_lt)
            b_rt.append(v_rt)
            b_lb.append(v_lb)
            b_rb.append(v_rb)

        # Gill blade quad faces
        for k in range(gill_blade_segs - 1):
            bm.faces.new([b_lt[k], b_lt[k + 1], b_lb[k + 1], b_lb[k]])
            bm.faces.new([b_rt[k + 1], b_rt[k], b_rb[k], b_rb[k + 1]])
            bm.faces.new([b_lb[k], b_lb[k + 1], b_rb[k + 1], b_rb[k]])

        # Gill end caps
        bm.faces.new([b_lt[0], b_lb[0], b_rb[0], b_rt[0]])
        bm.faces.new([b_lt[-1], b_rt[-1], b_rb[-1], b_lb[-1]])

    # Recalculate face normals for consistent outward orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output to Object
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    # Enable smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for organic smoothness
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
