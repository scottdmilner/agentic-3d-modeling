import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion, noise

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    total = 0.0
    amp = 1.0
    freq = 1.0
    norm = 0.0
    for _ in range(octaves):
        total += noise.noise(p * freq) * amp
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / max(norm, 1e-5)

def create_mushroom_materials(obj):
    # Material 0: Broad Tan Cap
    mat_cap = bpy.data.materials.new(name="Mat_Mushroom_Cap")
    mat_cap.use_nodes = True
    bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
    if bsdf_cap:
        bsdf_cap.inputs["Base Color"].default_value = (0.52, 0.36, 0.22, 1.0)
        bsdf_cap.inputs["Roughness"].default_value = 0.55
    obj.data.materials.append(mat_cap)

    # Material 1: Pale Bumpy Stem
    mat_stem = bpy.data.materials.new(name="Mat_Mushroom_Stem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.88, 0.84, 0.75, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.80
    obj.data.materials.append(mat_stem)

    # Material 2: Underside Gills
    mat_gills = bpy.data.materials.new(name="Mat_Mushroom_Gills")
    mat_gills.use_nodes = True
    bsdf_gills = mat_gills.node_tree.nodes.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.75, 0.65, 0.53, 1.0)
        bsdf_gills.inputs["Roughness"].default_value = 0.70
    obj.data.materials.append(mat_gills)

    # Material 3: Annulus / Skirt
    mat_skirt = bpy.data.materials.new(name="Mat_Mushroom_Skirt")
    mat_skirt.use_nodes = True
    bsdf_skirt = mat_skirt.node_tree.nodes.get("Principled BSDF")
    if bsdf_skirt:
        bsdf_skirt.inputs["Base Color"].default_value = (0.84, 0.80, 0.71, 1.0)
        bsdf_skirt.inputs["Roughness"].default_value = 0.85
    obj.data.materials.append(mat_skirt)

def generate_mushroom():
    clear_scene()

    mesh = bpy.data.meshes.new("Mushroom_Mesh")
    obj = bpy.data.objects.new("Mushroom", mesh)
    bpy.context.collection.objects.link(obj)

    create_mushroom_materials(obj)
    bm = bmesh.new()

    # --- 1. Curved Stem Parameters ---
    n_stem_rings = 60
    n_stem_segs = 36

    # Bezier control points: Pronounced curve from a strongly tilted base
    p0 = Vector((-1.30, -0.40, 0.05))
    p1 = Vector((-1.65, -0.55, 0.75))
    p2 = Vector((-0.70, -0.20, 1.90))
    p3 = Vector((0.00, 0.00, 2.80))

    stem_pts = []
    stem_tangents = []
    for i in range(n_stem_rings):
        t = i / (n_stem_rings - 1)
        u = 1.0 - t
        pt = (u**3)*p0 + 3*(u**2)*t*p1 + 3*u*(t**2)*p2 + (t**3)*p3
        dt = 3*(u**2)*(p1 - p0) + 6*u*t*(p2 - p1) + 3*(t**2)*(p3 - p2)
        stem_pts.append(pt)
        stem_tangents.append(dt.normalized())

    # Parallel transport frames along curve
    frames = []
    up_ref = Vector((1, 0, 0)) if abs(stem_tangents[0].z) > 0.85 else Vector((0, 0, 1))
    n0 = stem_tangents[0].cross(up_ref).normalized()
    b0 = stem_tangents[0].cross(n0).normalized()
    frames.append((n0, b0))

    for i in range(1, n_stem_rings):
        t_prev = stem_tangents[i-1]
        t_curr = stem_tangents[i]
        n_prev, b_prev = frames[-1]
        v = t_prev.cross(t_curr)
        sin_a = v.length
        cos_a = t_prev.dot(t_curr)
        if sin_a > 1e-5:
            axis = v.normalized()
            angle = math.atan2(sin_a, cos_a)
            rot = Quaternion(axis, angle)
            n_c = rot @ n_prev
            b_c = rot @ b_prev
        else:
            n_c, b_c = n_prev.copy(), b_prev.copy()
        n_c.normalize()
        b_c.normalize()
        frames.append((n_c, b_c))

    def stem_radius(t):
        if t < 0.15:
            s = t / 0.15
            return 0.52 * (1.0 - s) + 0.32 * s
        elif t < 0.75:
            s = (t - 0.15) / 0.60
            return 0.32 * (1.0 - s) + 0.25 * s
        else:
            s = (t - 0.75) / 0.25
            return 0.25 * (1.0 - s) + 0.40 * s

    # Generate Stem Mesh Rings with heavy, bumpy displacement
    stem_grid = []
    for i in range(n_stem_rings):
        t = i / (n_stem_rings - 1)
        center = stem_pts[i]
        n_vec, b_vec = frames[i]
        r_base = stem_radius(t)
        ring = []

        for j in range(n_stem_segs):
            theta = 2.0 * math.pi * j / n_stem_segs
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            dir_vec = cos_t * n_vec + sin_t * b_vec
            world_pos = center + r_base * dir_vec

            # High-frequency and macro organic bumps on stem mesh
            p_macro = Vector((cos_t * 2.5, sin_t * 2.5, t * 5.0))
            macro_bump = (fbm(p_macro, octaves=4, lacunarity=2.0, gain=0.5) - 0.5) * 0.10

            p_fine = Vector((world_pos.x * 10.0, world_pos.y * 10.0, world_pos.z * 10.0))
            fine_bump = (noise.noise(p_fine) - 0.5) * 0.04

            p_nodule = Vector((cos_t * 4.0, sin_t * 4.0, t * 12.0))
            nodule = max(0.0, noise.noise(p_nodule) - 0.48) * 0.14

            striation = math.sin(theta * 14.0 + t * 8.0) * 0.015
            base_scales = (1.0 - min(t / 0.25, 1.0)) * 0.06 * math.sin(theta * 8.0)

            disp = (macro_bump + fine_bump + nodule + striation + base_scales) * (1.0 if t > 0.01 else t / 0.01)
            pos = world_pos + disp * dir_vec

            v = bm.verts.new(pos)
            ring.append(v)
        stem_grid.append(ring)

    # Connect Stem Rings into Faces
    for i in range(n_stem_rings - 1):
        r1 = stem_grid[i]
        r2 = stem_grid[i+1]
        for j in range(n_stem_segs):
            j_next = (j + 1) % n_stem_segs
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = 1

    # Tilted Base Cap (Bottom)
    b_center = bm.verts.new(stem_pts[0] - stem_tangents[0] * 0.12)
    b_ring = stem_grid[0]
    for j in range(n_stem_segs):
        j_next = (j + 1) % n_stem_segs
        f = bm.faces.new((b_center, b_ring[j_next], b_ring[j]))
        f.material_index = 1

    # --- 2. Upper Stem Ring / Skirt (Annulus) ---
    idx_skirt = int(n_stem_rings * 0.76)
    skirt_center = stem_pts[idx_skirt]
    n_vec_s, b_vec_s = frames[idx_skirt]
    r_stem_s = stem_radius(0.76)

    skirt_inner = stem_grid[idx_skirt]
    skirt_outer = []
    for j in range(n_stem_segs):
        theta = 2.0 * math.pi * j / n_stem_segs
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        dir_vec = cos_t * n_vec_s + sin_t * b_vec_s

        r_out = r_stem_s + 0.28 + 0.05 * math.sin(theta * 6.0) + 0.025 * math.cos(theta * 10.0)
        droop = -0.22 - 0.04 * math.sin(theta * 4.0 + 0.5)
        pos = skirt_center + r_out * dir_vec + stem_tangents[idx_skirt] * droop
        pos += dir_vec * (noise.noise(pos * 8.0) * 0.02)

        v = bm.verts.new(pos)
        skirt_outer.append(v)

    for j in range(n_stem_segs):
        j_next = (j + 1) % n_stem_segs
        f = bm.faces.new((skirt_inner[j], skirt_inner[j_next], skirt_outer[j_next], skirt_outer[j]))
        f.material_index = 3

    # --- 3. Broad Tan Cap Surface ---
    n_cap_rings = 32
    n_cap_segs = 64
    cap_top_center = p3

    def get_rim_radius(theta):
        return 2.10 + 0.07 * math.sin(5 * theta + 0.4) + 0.04 * math.cos(8 * theta + 1.2)

    cap_top_grid = []
    for i in range(n_cap_rings):
        u = i / (n_cap_rings - 1)
        ring = []
        for j in range(n_cap_segs):
            theta = 2.0 * math.pi * j / n_cap_segs
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            r_rim = get_rim_radius(theta)
            r = u * r_rim

            z_dome = 0.55 * (1.0 - (u**1.6))
            z_umbo = 0.12 * math.exp(-((u / 0.25)**2))
            z_rim_wave = 0.04 * math.sin(4 * theta + 0.8) * (u**3)

            p_cap = Vector((r * cos_t * 2.5, r * sin_t * 2.5, z_dome * 2.5))
            macro_bump = fbm(p_cap, octaves=3) * 0.035
            radial_wrinkle = math.sin(theta * 32.0 + noise.noise(p_cap * 2.0) * 4.0) * 0.008 * (u**1.2)

            z = cap_top_center.z + z_dome + z_umbo + z_rim_wave + macro_bump + radial_wrinkle
            x = cap_top_center.x + r * cos_t
            y = cap_top_center.y + r * sin_t

            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        cap_top_grid.append(ring)

    for i in range(n_cap_rings - 1):
        r1 = cap_top_grid[i]
        r2 = cap_top_grid[i+1]
        for j in range(n_cap_segs):
            j_next = (j + 1) % n_cap_segs
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = 0

    # --- 4. Cap Underside Mesh ---
    n_under_rings = 16
    cap_under_grid = []
    r_stem_top = stem_radius(1.0)
    stem_top_ring = stem_grid[-1]

    for i in range(n_under_rings):
        v_fac = i / (n_under_rings - 1)
        ring = []
        for j in range(n_cap_segs):
            theta = 2.0 * math.pi * j / n_cap_segs
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            r_rim = get_rim_radius(theta)
            r = r_stem_top * (1.0 - v_fac) + r_rim * v_fac

            z_rim = cap_top_grid[-1][j].co.z
            z_arch = cap_top_center.z + 0.10 + 0.35 * math.sin(math.pi * (v_fac**0.8))
            z_under = z_arch * (1.0 - v_fac) + (z_rim - 0.03) * v_fac

            x = cap_top_center.x + r * cos_t
            y = cap_top_center.y + r * sin_t

            if i == 0:
                v = stem_top_ring[int(j * n_stem_segs / n_cap_segs) % n_stem_segs]
            elif i == n_under_rings - 1:
                v = cap_top_grid[-1][j]
            else:
                v = bm.verts.new(Vector((x, y, z_under)))
            ring.append(v)
        cap_under_grid.append(ring)

    for i in range(n_under_rings - 1):
        r1 = cap_under_grid[i]
        r2 = cap_under_grid[i+1]
        for j in range(n_cap_segs):
            j_next = (j + 1) % n_cap_segs
            v_set = (r1[j], r1[j_next], r2[j_next], r2[j])
            if len(set(v_set)) == 4:
                try:
                    f = bm.faces.new(v_set)
                    f.material_index = 2
                except ValueError:
                    pass

    # --- 5. Organic Radial Gills (Lamellae) ---
    def build_gill(theta_angle, r_start, r_end, max_h, wave_freq):
        n_sub = 12
        cos_t = math.cos(theta_angle)
        sin_t = math.sin(theta_angle)
        perp_dir = Vector((-sin_t, cos_t, 0.0))

        tops = []
        bots = []

        for k in range(n_sub):
            s = k / (n_sub - 1)
            r = r_start * (1.0 - s) + r_end * s

            v_fac = max(0.0, min(1.0, (r - r_stem_top) / max(0.01, (get_rim_radius(theta_angle) - r_stem_top))))
            z_rim = cap_top_grid[-1][int(theta_angle * n_cap_segs / (2 * math.pi)) % n_cap_segs].co.z
            z_arch = cap_top_center.z + 0.10 + 0.35 * math.sin(math.pi * (v_fac**0.8))
            z_under = z_arch * (1.0 - v_fac) + (z_rim - 0.03) * v_fac

            h_gill = max_h * math.sin(math.pi * (s**0.70)) * (1.0 + 0.06 * math.sin(s * math.pi * 6.0))
            wave = 0.012 * math.sin(s * math.pi * wave_freq + theta_angle * 5.0) * perp_dir

            x = cap_top_center.x + r * cos_t
            y = cap_top_center.y + r * sin_t

            v_top = bm.verts.new(Vector((x, y, z_under)))
            v_bot = bm.verts.new(Vector((x, y, z_under - h_gill)) + wave)

            tops.append(v_top)
            bots.append(v_bot)

        for k in range(n_sub - 1):
            try:
                f = bm.faces.new((tops[k], tops[k+1], bots[k+1], bots[k]))
                f.material_index = 2
            except ValueError:
                pass

    n_gills = 48
    for g in range(n_gills):
        ang = 2.0 * math.pi * g / n_gills
        r_out = get_rim_radius(ang) - 0.04
        build_gill(ang, r_stem_top + 0.04, r_out, max_h=0.30, wave_freq=4.0)

    for g in range(n_gills):
        ang = 2.0 * math.pi * (g + 0.5) / n_gills
        r_out = get_rim_radius(ang) - 0.04
        build_gill(ang, 1.10, r_out, max_h=0.20, wave_freq=3.0)

    for g in range(n_gills * 2):
        ang = 2.0 * math.pi * (g + 0.25) / (n_gills * 2)
        r_out = get_rim_radius(ang) - 0.04
        build_gill(ang, 1.60, r_out, max_h=0.12, wave_freq=2.0)

    # --- Finalize Geometry ---
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.003)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

generate_mushroom()
