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

def get_spine_point(t):
    """Spine trajectory from tilted root to stem top."""
    z = 2.4 * t
    x = 0.42 * math.cos(t * math.pi * 0.5) - 0.42 * ((1.0 - t) ** 1.8)
    y = 0.16 * math.sin(t * math.pi * 0.85)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Computes spine position and orthonormal coordinate frame at parameter t in [0, 1]."""
    pos = get_spine_point(t)
    dt = 0.001
    t_prev = max(0.0, t - dt)
    t_next = min(1.0, t + dt)
    tangent = (get_spine_point(t_next) - get_spine_point(t_prev)).normalized()

    base_up = Vector((0.2, 0.1, 1.0)).normalized()
    if abs(tangent.dot(base_up)) > 0.92:
        ref = Vector((1.0, 0.0, 0.0))
    else:
        ref = base_up

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 40
    num_stem_rings = 40

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Profile radius: flared root -> slender middle -> top flare
        if t < 0.20:
            flare = (1.0 - (t / 0.20)) ** 2.2
            r = 0.18 * (1.0 + 1.5 * flare)
        elif t > 0.80:
            top_flare = (t - 0.80) / 0.20
            r = 0.16 + 0.06 * (top_flare ** 1.3)
        else:
            r = 0.16 + 0.015 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Bumpy pale surface & vertical fibrous striations
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 6.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.02
            striae = math.sin(angle * 16.0 + t * 4.0) * 0.005
            
            r_disp = r + bump + striae
            
            # Root foot asymmetry at tilted base
            if t < 0.15:
                r_disp *= (1.0 + 0.22 * cos_a * (1.0 - t / 0.15))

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

    # Bottom cap (tilted root base)
    bottom_ring = stem_ring_verts[0]
    b_center_pos = get_stem_frame(0.0)[0] - Vector((0.02, 0.01, 0.05))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # Organic soil clods / mycelium around root base
    random.seed(42)
    num_clods = 8
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.2, 0.2)
        c_dist = random.uniform(0.24, 0.40)
        c_center = b_center_pos + Vector((math.cos(c_angle) * c_dist, math.sin(c_angle) * c_dist, random.uniform(-0.02, 0.03)))
        
        c_sub = 6
        c_rad = random.uniform(0.04, 0.07)
        c_ring = []
        for ci in range(c_sub):
            ca = (ci / c_sub) * math.pi * 2.0
            cp = c_center + Vector((math.cos(ca) * c_rad, math.sin(ca) * c_rad, random.uniform(-0.01, 0.02)))
            c_ring.append(bm.verts.new(cp))
            
        c_top = bm.verts.new(c_center + Vector((0, 0, c_rad * 0.8)))
        c_bot = bm.verts.new(c_center - Vector((0, 0, c_rad * 0.3)))
        for ci in range(c_sub):
            ci_next = (ci + 1) % c_sub
            bm.faces.new([c_top, c_ring[ci], c_ring[ci_next]])
            bm.faces.new([c_bot, c_ring[ci_next], c_ring[ci]])

    # ==========================================
    # 2. ANNULUS / SKIRT RING ON STEM
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.74)
    skirt_stem_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(0.74)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 18.0) * 0.008
        skirt_r = 0.30 + pleat
        skirt_z_drop = -0.11 + math.cos(angle * 8.0) * 0.01

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD MUSHROOM CAP
    # ==========================================
    pos_top, tangent_top, normal_top, binormal_top = get_stem_frame(1.0)
    
    cap_rot = Matrix((normal_top, binormal_top, tangent_top)).transposed().to_4x4()
    cap_trans = Matrix.Translation(pos_top)
    cap_mat = cap_trans @ cap_rot

    cap_radius = 1.40
    stem_top_ring = stem_ring_verts[-1]

    num_top_rings = 16
    num_under_rings = 12

    # --- TOP SURFACE OF CAP ---
    top_grid = []

    top_apex_z = 0.40 + 0.065
    top_apex = bm.verts.new(cap_mat @ Vector((0, 0, top_apex_z)))

    for i in range(1, num_top_rings + 1):
        v_rad = i / num_top_rings
        ring = []

        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            wobble = 1.0 + 0.032 * math.sin(5.0 * angle + 0.3) + 0.016 * math.sin(11.0 * angle)
            r_curr = v_rad * cap_radius * wobble

            z_dome = 0.40 * (1.0 - (v_rad ** 2.0))
            z_umbo = 0.065 * math.exp(-((v_rad / 0.25) ** 2))

            radial_wrinkles = 0.01 * (v_rad ** 1.3) * math.sin(18.0 * angle + math.sin(4.0 * angle))
            surface_noise = organic_noise(Vector((cos_a * r_curr, sin_a * r_curr, z_dome)), scale=2.0) * 0.018

            z_top = z_dome + z_umbo + radial_wrinkles + surface_noise

            v = bm.verts.new(cap_mat @ Vector((cos_a * r_curr, sin_a * r_curr, z_top)))
            ring.append(v)

        top_grid.append(ring)

    # Faces for top surface center apex
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_apex, top_grid[0][j], top_grid[0][j_next]])

    # Faces for top surface rings
    for i in range(num_top_rings - 1):
        r1 = top_grid[i]
        r2 = top_grid[i + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([r1[j], r2[j], r2[j_next], r1[j_next]])

    # --- UNDERSIDE OF CAP ---
    under_grid = []
    r_stem_top = 0.22

    for k in range(num_under_rings):
        u_frac = (k + 1) / num_under_rings

        if k == num_under_rings - 1:
            under_grid.append(stem_top_ring)
        else:
            ring = []
            for j in range(num_segs):
                angle = (j / num_segs) * math.pi * 2.0
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                wobble = 1.0 + 0.032 * math.sin(5.0 * angle + 0.3) + 0.016 * math.sin(11.0 * angle)
                r_outer = cap_radius * wobble

                r_curr = r_outer * (1.0 - u_frac) + r_stem_top * u_frac

                v_rad = r_curr / cap_radius
                z_top_ref = 0.40 * (1.0 - (v_rad ** 2.0)) + 0.065 * math.exp(-((v_rad / 0.25) ** 2))
                
                thickness = 0.03 + 0.08 * (u_frac ** 0.8)
                z_under = z_top_ref - thickness

                v = bm.verts.new(cap_mat @ Vector((cos_a * r_curr, sin_a * r_curr, z_under)))
                ring.append(v)

            under_grid.append(ring)

    # Cap Rim margin faces
    top_rim = top_grid[-1]
    under_rim = under_grid[0]
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_rim[j], top_rim[j_next], under_rim[j_next], under_rim[j]])

    # Underside surface quad faces
    for k in range(len(under_grid) - 1):
        u1 = under_grid[k]
        u2 = under_grid[k + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([u1[j], u1[j_next], u2[j_next], u2[j]])

    # ==========================================
    # 4. PROCEDURAL RADIAL GILLS
    # ==========================================
    num_gills = 72
    gill_blade_segs = 8
    gill_thick = 0.0035

    for g in range(num_gills):
        g_angle = (g / num_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        if g % 4 == 0:
            r_start_frac, r_end_frac, max_depth = 0.18, 0.94, 0.17
        elif g % 2 == 0:
            r_start_frac, r_end_frac, max_depth = 0.38, 0.94, 0.12
        else:
            r_start_frac, r_end_frac, max_depth = 0.60, 0.94, 0.075

        perp_x = -sin_g * gill_thick
        perp_y = cos_g * gill_thick
        off = Vector((perp_x, perp_y, 0))

        b_left_top, b_right_top = [], []
        b_left_bot, b_right_bot = [], []

        for seg in range(gill_blade_segs):
            frac = seg / (gill_blade_segs - 1)
            v_rad_norm = r_start_frac + (r_end_frac - r_start_frac) * frac
            
            wobble = 1.0 + 0.032 * math.sin(5.0 * g_angle + 0.3) + 0.016 * math.sin(11.0 * g_angle)
            r_curr = v_rad_norm * cap_radius * wobble

            u_frac = (r_curr - cap_radius) / (r_stem_top - cap_radius)
            u_frac = max(0.0, min(1.0, u_frac))

            z_top_ref = 0.40 * (1.0 - (v_rad_norm ** 2.0)) + 0.065 * math.exp(-((v_rad_norm / 0.25) ** 2))
            thickness = 0.03 + 0.08 * (u_frac ** 0.8)
            z_attach = z_top_ref - thickness

            depth_curve = math.sin(frac * math.pi) ** 0.8
            wavy_edge = 0.007 * math.sin(frac * math.pi * 4.0 + g_angle * 6.0)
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

        # Gill quad faces
        for seg in range(gill_blade_segs - 1):
            bm.faces.new([b_left_top[seg], b_left_top[seg + 1], b_left_bot[seg + 1], b_left_bot[seg]])
            bm.faces.new([b_right_top[seg + 1], b_right_top[seg], b_right_bot[seg], b_right_bot[seg + 1]])
            bm.faces.new([b_left_bot[seg], b_left_bot[seg + 1], b_right_bot[seg + 1], b_right_bot[seg]])

        # Gill end caps
        bm.faces.new([b_left_top[0], b_left_bot[0], b_right_bot[0], b_right_top[0]])
        bm.faces.new([b_left_top[-1], b_right_top[-1], b_right_bot[-1], b_left_bot[-1]])

    # Smooth all faces
    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output to Mesh / Object
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    # Subdivision surface modifier for organic curvature
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    # Natural tilt for presentation
    mushroom_obj.rotation_euler = (math.radians(8), math.radians(-12), math.radians(15))

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()