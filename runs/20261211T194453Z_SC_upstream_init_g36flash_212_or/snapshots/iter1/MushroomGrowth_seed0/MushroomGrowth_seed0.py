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

def organic_noise(x, y, z):
    """Multi-frequency trigonometric noise for organic surface bumpiness."""
    v1 = math.sin(x * 4.2 + z * 3.1) * math.cos(y * 3.8 - x * 2.1)
    v2 = 0.5 * math.sin(x * 9.3 - y * 7.1 + z * 5.4)
    v3 = 0.25 * math.sin(y * 18.2 + z * 16.5 - x * 11.1)
    return (v1 + v2 + v3) * 0.35

def get_stem_frame(t):
    """
    Computes stem center position and local orientation frame along height t in [0, 1].
    The stem starts at a tilted base leaning sideways and curves gracefully upward.
    """
    z = 2.2 * t
    # Tilted root leaning at base, straightening near top
    x = 0.32 * ((1.0 - t) ** 1.6) + 0.05 * math.sin(t * math.pi)
    y = -0.14 * ((1.0 - t) ** 1.6) + 0.06 * math.sin(t * math.pi * 1.2)
    pos = Vector((x, y, z))

    # Tangent via finite difference
    dt = 0.001
    t_next = min(1.0, t + dt)
    z_n = 2.2 * t_next
    x_n = 0.32 * ((1.0 - t_next) ** 1.6) + 0.05 * math.sin(t_next * math.pi)
    y_n = -0.14 * ((1.0 - t_next) ** 1.6) + 0.06 * math.sin(t_next * math.pi * 1.2)
    tangent = (Vector((x_n, y_n, z_n)) - pos).normalized()

    # Up/Normal frame alignment
    ref = Vector((0.0, 1.0, 0.0))
    if abs(tangent.dot(ref)) > 0.9:
        ref = Vector((1.0, 0.0, 0.0))

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 48         # Radial segments
    num_stem_rings = 42

    # ==========================================
    # 1. CURVED STEM WITH BUMPY PALE SURFACE
    # ==========================================
    stem_rings = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Radial profile: flared tilted foot at root -> slender middle -> top flare under cap
        if t < 0.16:
            flare = (1.0 - (t / 0.16)) ** 2
            r = 0.18 * (1.0 + 1.35 * flare)
        elif t > 0.85:
            top_flare = (t - 0.85) / 0.15
            r = 0.16 + 0.09 * (top_flare ** 1.5)
        else:
            r = 0.16 + 0.018 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Rough bumpy displacement + vertical fibrous striations
            n_val = organic_noise(cos_a * 2.5, sin_a * 2.5, t * 6.0)
            bump = n_val * 0.024
            fibers = 0.008 * math.sin(angle * 16.0 + t * 4.0)

            r_disp = r + bump + fibers

            # Base asymmetry at tilted foot
            if t < 0.12:
                r_disp *= (1.0 + 0.28 * cos_a * (1.0 - t / 0.12))

            offset = (normal * cos_a + binormal * sin_a) * r_disp
            v = bm.verts.new(pos + offset)
            ring.append(v)

        stem_rings.append(ring)

    # Stem quad faces
    for i in range(num_stem_rings - 1):
        r1 = stem_rings[i]
        r2 = stem_rings[i + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Tilted root base bottom face cap
    bottom_ring = stem_rings[0]
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.02, 0.01, 0.05))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # Ground dirt/mycelial soil clods around tilted base
    num_clods = 10
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.1, 0.1)
        c_dist = random.uniform(0.25, 0.42)
        c_pos = b_center_pos + Vector((math.cos(c_angle) * c_dist, math.sin(c_angle) * c_dist, random.uniform(-0.03, 0.04)))
        c_sub = 6
        c_rad = random.uniform(0.035, 0.075)
        c_ring = []
        for ci in range(c_sub):
            ca = (ci / c_sub) * math.pi * 2.0
            c_ring.append(bm.verts.new(c_pos + Vector((math.cos(ca) * c_rad, math.sin(ca) * c_rad, 0))))
        c_top = bm.verts.new(c_pos + Vector((0, 0, c_rad * 0.9)))
        c_bot = bm.verts.new(c_pos - Vector((0, 0, c_rad * 0.3)))
        for ci in range(c_sub):
            ci_next = (ci + 1) % c_sub
            bm.faces.new([c_top, c_ring[ci], c_ring[ci_next]])
            bm.faces.new([c_bot, c_ring[ci_next], c_ring[ci]])

    # ==========================================
    # 2. ANNULUS (RUFFLED SKIRT ON STEM)
    # ==========================================
    skirt_idx = int(num_stem_rings * 0.74)
    skirt_stem_ring = stem_rings[skirt_idx]
    skirt_pos, _, skirt_n, skirt_b = get_stem_frame(0.74)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = 0.015 * math.sin(angle * 20.0)
        r_skirt = 0.36 + pleat
        z_drop = -0.12 + 0.015 * math.cos(angle * 10.0)

        offset = (skirt_n * cos_a + skirt_b * sin_a) * r_skirt + Vector((0, 0, z_drop))
        skirt_outer_verts.append(bm.verts.new(skirt_pos + offset))

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD TAN CAP WITH ORGANIC SURFACE DETAIL
    # ==========================================
    stem_top_pos = get_stem_frame(1.0)[0]

    num_cap_rings = 22
    cap_radius = 1.28

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        v_rad = (i + 1) / num_cap_rings  # Normalized radius from 0.04 to 1.0

        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic rim wobble
            wobble = 1.0 + 0.038 * math.sin(5.0 * theta + 0.3) + 0.02 * math.sin(11.0 * theta)
            r_curr = v_rad * cap_radius * wobble

            # Broad umbrella dome profile + central umbo (center bump)
            z_dome = 0.46 * (1.0 - (v_rad ** 1.85))
            z_umbo = 0.065 * math.exp(-((v_rad / 0.22) ** 2))

            # Organic surface radial wrinkles & micro noise
            radial_wrinkles = 0.015 * (v_rad ** 1.1) * math.sin(24.0 * theta + 1.5 * math.sin(4.0 * theta))
            surface_noise = organic_noise(cos_t * r_curr, sin_t * r_curr, z_dome) * 0.02

            z_top = z_dome + z_umbo + radial_wrinkles + surface_noise

            # Cap thickness profile (thick near stem, thin at rim)
            thickness = 0.085 * (1.0 - (v_rad ** 1.3)) + 0.018
            z_bot = z_top - thickness

            v_t = bm.verts.new(stem_top_pos + Vector((cos_t * r_curr, sin_t * r_curr, z_top)))
            v_b = bm.verts.new(stem_top_pos + Vector((cos_t * r_curr, sin_t * r_curr, z_bot)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Apex center vert for top surface
    top_apex_pos = stem_top_pos + Vector((0, 0, 0.46 + 0.065 + 0.005))
    top_apex = bm.verts.new(top_apex_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_apex, top_grid[0][j], top_grid[0][j_next]])

    # Cap top surface quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([top_grid[i][j], top_grid[i + 1][j], top_grid[i + 1][j_next], top_grid[i][j_next]])

    # Outer margin rim (connects top cap to bottom cap)
    outer_i = num_cap_rings - 1
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_grid[outer_i][j], top_grid[outer_i][j_next], bot_grid[outer_i][j_next], bot_grid[outer_i][j]])

    # Cap underside surface quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([bot_grid[i][j], bot_grid[i][j_next], bot_grid[i + 1][j_next], bot_grid[i + 1][j]])

    # Bridge stem top ring to inner ring of cap underside
    stem_top_ring = stem_rings[-1]
    bot_inner_ring = bot_grid[0]
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([stem_top_ring[j], stem_top_ring[j_next], bot_inner_ring[j_next], bot_inner_ring[j]])

    # ==========================================
    # 4. UNDERSIDE RADIAL GILLS
    # ==========================================
    num_gills = 56
    gill_blade_segs = 10
    gill_thick = 0.005

    for g in range(num_gills):
        g_angle = (g / num_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Primary vs Secondary tiered gill lengths
        if g % 2 == 0:
            r_start_f, r_end_f, max_depth = 0.18, 0.95, 0.16
        else:
            r_start_f, r_end_f, max_depth = 0.42, 0.95, 0.11

        perp = Vector((-sin_g * gill_thick, cos_g * gill_thick, 0))

        v_top_l, v_top_r = [], []
        v_bot_l, v_bot_r = [], []

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            v_rad = r_start_f + (r_end_f - r_start_f) * frac

            wobble = 1.0 + 0.038 * math.sin(5.0 * g_angle + 0.3) + 0.02 * math.sin(11.0 * g_angle)
            r_curr = v_rad * cap_radius * wobble

            z_dome = 0.46 * (1.0 - (v_rad ** 1.85))
            z_umbo = 0.065 * math.exp(-((v_rad / 0.22) ** 2))
            thickness = 0.085 * (1.0 - (v_rad ** 1.3)) + 0.018

            z_attach = z_dome + z_umbo - thickness
            depth_curve = math.sin(frac * math.pi) ** 0.7
            wavy = 0.008 * math.sin(frac * math.pi * 4.0 + g_angle * 6.0)
            g_depth = max_depth * depth_curve + wavy
            z_free = z_attach - g_depth

            pos_attach = stem_top_pos + Vector((cos_g * r_curr, sin_g * r_curr, z_attach))
            pos_free = stem_top_pos + Vector((cos_g * r_curr, sin_g * r_curr, z_free))

            v_top_l.append(bm.verts.new(pos_attach + perp))
            v_top_r.append(bm.verts.new(pos_attach - perp))
            v_bot_l.append(bm.verts.new(pos_free + perp))
            v_bot_r.append(bm.verts.new(pos_free - perp))

        # Gill quad side faces & free bottom edge
        for k in range(gill_blade_segs - 1):
            bm.faces.new([v_top_l[k], v_top_l[k + 1], v_bot_l[k + 1], v_bot_l[k]])
            bm.faces.new([v_top_r[k + 1], v_top_r[k], v_bot_r[k], v_bot_r[k + 1]])
            bm.faces.new([v_bot_l[k], v_bot_l[k + 1], v_bot_r[k + 1], v_bot_r[k]])

        # Gill end caps
        bm.faces.new([v_top_l[0], v_bot_l[0], v_bot_r[0], v_top_r[0]])
        bm.faces.new([v_top_l[-1], v_top_r[-1], v_bot_r[-1], v_bot_l[-1]])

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

    # Subdivision surface modifier for organic smooth continuity
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    # Center object at origin slightly tilted for presentation
    mushroom_obj.rotation_euler = (math.radians(3), math.radians(-5), math.radians(8))

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()