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
    The stem starts at a tilted base and curves gracefully upward.
    """
    # Spine curve trajectory
    z = 2.3 * t
    # Tilted root base leaning out, straightening towards the top
    x = 0.42 * math.cos(t * math.pi * 0.5) - 0.42 * (1.0 - t) ** 1.8
    y = 0.18 * math.sin(t * math.pi * 0.85)
    pos = Vector((x, y, z))

    # Tangent via finite differences
    dt = 0.001
    t_next = min(1.0, t + dt)
    z_n = 2.3 * t_next
    x_n = 0.42 * math.cos(t_next * math.pi * 0.5) - 0.42 * (1.0 - t_next) ** 1.8
    y_n = 0.18 * math.sin(t_next * math.pi * 0.85)
    tangent = (Vector((x_n, y_n, z_n)) - pos).normalized()

    # Reference up vector matching tilted base orientation
    base_up = Vector((0.3, 0.1, 1.0)).normalized()
    if abs(tangent.dot(base_up)) > 0.92:
        ref = Vector((1.0, 0.0, 0.0))
    else:
        ref = base_up

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 64  # Shared radial resolution for clean quad topology
    num_stem_rings = 55

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Radial profile along stem length:
        # Tilted flaring root at base -> slender middle stem -> upper flare at cap attachment
        if t < 0.18:
            flare = (1.0 - (t / 0.18)) ** 2
            r = 0.22 * (1.0 + 1.4 * flare)
        elif t > 0.82:
            top_flare = (t - 0.82) / 0.18
            r = 0.16 + 0.09 * (top_flare ** 1.4)
        else:
            r = 0.16 + 0.02 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Bumpy pale surface displacement & vertical fibrous striations
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 8.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.025
            striae = math.sin(angle * 20.0 + t * 3.0) * 0.007
            
            r_disp = r + bump + striae
            
            # Additional root foot asymmetry at the tilted base
            if t < 0.12:
                r_disp *= (1.0 + 0.25 * cos_a * (1.0 - t / 0.12))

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

    # Ground soil clods / mycelial base elements
    num_clods = 12
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.15, 0.15)
        c_dist = random.uniform(0.24, 0.44)
        c_center = b_center_pos + Vector((math.cos(c_angle) * c_dist, math.sin(c_angle) * c_dist, random.uniform(-0.04, 0.06)))
        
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
    # 2. ANNULUS (RING / SKIRT ON STEM)
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.76)
    skirt_stem_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(0.76)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 24.0) * 0.012
        skirt_r = 0.35 + pleat
        skirt_z_drop = -0.14 + math.cos(angle * 10.0) * 0.015

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. MUSHROOM CAP & GILLS
    # ==========================================
    cap_top_pos, cap_tangent, cap_norm, cap_bin = get_stem_frame(1.0)
    
    # Orient cap matrix aligned with stem tip direction
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_trans = Matrix.Translation(cap_top_pos)
    cap_mat = cap_trans @ cap_rot

    num_cap_rings = 28
    cap_radius = 1.48

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        v_rad = (i + 1) / num_cap_rings  # Normalized radius 0.03 to 1.0
        
        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic rim wobble
            wobble = 1.0 + 0.038 * math.sin(5.0 * theta + 0.4) + 0.02 * math.sin(12.0 * theta) + 0.012 * math.cos(17.0 * theta)
            r_curr = v_rad * cap_radius * wobble

            # Broad umbrella dome shape with central umbo (bump)
            z_dome = 0.44 * (1.0 - (v_rad ** 2.1))
            z_umbo = 0.075 * math.exp(-((v_rad / 0.22) ** 2))
            
            # Organic surface radial wrinkles & micro bumps
            radial_wrinkles = 0.014 * (v_rad ** 1.2) * math.sin(28.0 * theta + 2.0 * math.sin(5.0 * theta))
            surface_noise = organic_noise(Vector((cos_t * r_curr, sin_t * r_curr, z_dome)), scale=2.2) * 0.025

            z_top = z_dome + z_umbo + radial_wrinkles + surface_noise

            # Thickness profile (thickest near stem junction, thin at outer rim)
            thickness = 0.075 * (1.0 - (v_rad ** 1.4)) + 0.016
            z_bot = z_top - thickness

            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_curr, sin_t * r_curr, z_top)))
            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_curr, sin_t * r_curr, z_bot)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Apex center cap for cap top
    top_apex_z = 0.44 + 0.075 + organic_noise(Vector((0, 0, 0.5)), scale=2.2) * 0.025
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

    # Outer margin rim (bridges cap top surface to cap underside surface)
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

    # Stitch stem top ring to cap underside inner ring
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
    # 4. HIGH-DETAIL PROCEDURAL RADIAL GILLS
    # ==========================================
    total_gills = 144
    gill_blade_segs = 12
    gill_thick = 0.0045

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if g % 4 == 0:
            r_start_frac, r_end_frac, max_depth = 0.16, 0.96, 0.21
        elif g % 2 == 0:
            r_start_frac, r_end_frac, max_depth = 0.40, 0.96, 0.15
        else:
            r_start_frac, r_end_frac, max_depth = 0.65, 0.96, 0.09

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        for k in range(gill_blade_segs):
            frac = k / (gill_blade_segs - 1)
            v_rad = r_start_frac + (r_end_frac - r_start_frac) * frac
            
            wobble = 1.0 + 0.038 * math.sin(5.0 * g_angle + 0.4) + 0.02 * math.sin(12.0 * g_angle)
            r_curr = v_rad * cap_radius * wobble

            z_dome = 0.44 * (1.0 - (v_rad ** 2.1))
            z_umbo = 0.075 * math.exp(-((v_rad / 0.22) ** 2))
            thickness = 0.075 * (1.0 - (v_rad ** 1.4)) + 0.016
            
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

    # Slight angle orientation for presentation perspective
    mushroom_obj.rotation_euler = (math.radians(6), math.radians(-10), math.radians(12))

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
