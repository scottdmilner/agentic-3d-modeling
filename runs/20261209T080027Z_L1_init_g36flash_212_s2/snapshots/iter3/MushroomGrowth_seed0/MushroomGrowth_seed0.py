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
    """Procedural multi-frequency organic noise for natural surface roughness."""
    x, y, z = pos.x * scale, pos.y * scale, pos.z * scale
    val = math.sin(x * 2.3 + z * 1.7) * math.cos(y * 2.1 + x * 1.1)
    val += 0.5 * math.sin(x * 4.7 - y * 3.3 + z * 2.9)
    val += 0.25 * math.sin(y * 8.5 + z * 9.1 - x * 4.3)
    val += 0.125 * math.sin(x * 17.1 + y * 15.3 + z * 13.7)
    return val * 0.35

def spine_pos(t):
    """Spine curve trajectory: tilted base curving gracefully upward."""
    z = 1.65 * t
    x = 0.28 * math.cos(t * math.pi * 0.5) - 0.28 * ((1.0 - t) ** 1.8)
    y = 0.12 * math.sin(t * math.pi * 0.85)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Computes spine position and local coordinate frame for t in [0, 1]."""
    pos = spine_pos(t)
    dt = 0.002
    if t >= 1.0 - dt:
        tangent = (pos - spine_pos(t - dt)).normalized()
    else:
        tangent = (spine_pos(t + dt) - pos).normalized()
        
    ref = Vector((1.0, 0.0, 0.0)) if abs(tangent.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 64
    num_stem_rings = 45

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []
    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Flared tilted base -> sturdy mid stem -> cap junction flare
        if t < 0.2:
            flare = (1.0 - (t / 0.2)) ** 2
            r = 0.20 * (1.0 + 1.2 * flare)
        elif t > 0.8:
            top_flare = (t - 0.8) / 0.2
            r = 0.17 + 0.10 * (top_flare ** 1.3)
        else:
            r = 0.17 + 0.015 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Surface bumps and vertical striations
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 6.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.02
            striae = math.sin(angle * 20.0 + t * 3.0) * 0.005
            
            r_disp = r + bump + striae
            if t < 0.15:
                r_disp *= (1.0 + 0.2 * cos_a * (1.0 - t / 0.15))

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

    # Bottom root closure (solid base attached directly to stem)
    bottom_ring = stem_ring_verts[0]
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.01, 0.01, 0.04))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # ==========================================
    # 2. ANNULUS (STEM RING / SKIRT)
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.75)
    skirt_stem_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(0.75)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 24.0) * 0.012
        skirt_r = 0.36 + pleat
        skirt_z_drop = -0.12 + math.cos(angle * 8.0) * 0.01

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD MUSHROOM CAP
    # ==========================================
    cap_top_pos, cap_tangent, cap_norm, cap_bin = get_stem_frame(1.0)
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_trans = Matrix.Translation(cap_top_pos)
    cap_mat = cap_trans @ cap_rot

    num_cap_rings = 24
    cap_radius = 1.45  # Dominant broad cap radius relative to stem height

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        v_rad = (i + 1) / num_cap_rings
        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            wobble = 1.0 + 0.035 * math.sin(5.0 * theta + 0.4) + 0.018 * math.sin(11.0 * theta)
            r_curr = v_rad * cap_radius * wobble

            # Broad umbrella dome profile with subtle central umbo
            z_dome = 0.42 * (1.0 - (v_rad ** 1.9))
            z_umbo = 0.07 * math.exp(-((v_rad / 0.22) ** 2))
            
            radial_wrinkles = 0.012 * (v_rad ** 1.2) * math.sin(24.0 * theta + 2.0 * math.sin(4.0 * theta))
            surface_noise = organic_noise(Vector((cos_t * r_curr, sin_t * r_curr, z_dome)), scale=2.0) * 0.02

            z_top = z_dome + z_umbo + radial_wrinkles + surface_noise
            thickness = 0.07 * (1.0 - (v_rad ** 1.4)) + 0.015
            z_bot = z_top - thickness

            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_curr, sin_t * r_curr, z_top)))
            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_curr, sin_t * r_curr, z_bot)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Top apex vertex
    top_apex_z = 0.42 + 0.07 + organic_noise(Vector((0, 0, 0.5)), scale=2.0) * 0.02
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

    # Outer margin rim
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

    # Continuous mesh bridge: stem top ring to cap underside inner ring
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
    # 4. RADIAL GILLS UNDER CAP
    # ==========================================
    total_gills = 96
    gill_blade_segs = 10
    gill_thick = 0.004

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            r_start_frac, r_end_frac, max_depth = 0.18, 0.95, 0.18
        elif g % 2 == 0:
            r_start_frac, r_end_frac, max_depth = 0.42, 0.95, 0.13
        else:
            r_start_frac, r_end_frac, max_depth = 0.65, 0.95, 0.08

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            v_rad = r_start_frac + (r_end_frac - r_start_frac) * frac
            
            wobble = 1.0 + 0.035 * math.sin(5.0 * g_angle + 0.4) + 0.018 * math.sin(11.0 * g_angle)
            r_curr = v_rad * cap_radius * wobble

            z_dome = 0.42 * (1.0 - (v_rad ** 1.9))
            z_umbo = 0.07 * math.exp(-((v_rad / 0.22) ** 2))
            thickness = 0.07 * (1.0 - (v_rad ** 1.4)) + 0.015
            
            z_attach = z_dome + z_umbo - thickness
            
            depth_curve = math.sin(frac * math.pi) ** 0.75
            wavy_edge = 0.01 * math.sin(frac * math.pi * 5.0 + g_angle * 8.0)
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

        for k in range(gill_blade_segs - 1):
            bm.faces.new([b_left_top[k], b_left_top[k + 1], b_left_bot[k + 1], b_left_bot[k]])
            bm.faces.new([b_right_top[k + 1], b_right_top[k], b_right_bot[k], b_right_bot[k + 1]])
            bm.faces.new([b_left_bot[k], b_left_bot[k + 1], b_right_bot[k + 1], b_right_bot[k]])

        bm.faces.new([b_left_top[0], b_left_bot[0], b_right_bot[0], b_right_top[0]])
        bm.faces.new([b_left_top[-1], b_right_top[-1], b_right_bot[-1], b_left_bot[-1]])

    # Recalculate face normals cleanly
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output to single object
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    for poly in mesh_data.polygons:
        poly.use_smooth = True

    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()