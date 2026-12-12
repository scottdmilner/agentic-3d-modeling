import math
import bpy
import bmesh
from mathutils import Vector

# Clear existing objects in default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def organic_noise(x, y, z):
    n1 = math.sin(x * 3.7 + y * 2.1) * math.cos(z * 3.1 + x * 1.7)
    n2 = math.sin(y * 7.3 - z * 4.9) * math.cos(x * 6.3 + y * 2.9)
    n3 = math.sin(x * 12.1 + z * 9.3) * math.cos(y * 11.7 - x * 5.3)
    return n1 * 0.50 + n2 * 0.35 + n3 * 0.15

def get_spine_pos(z):
    # Spine curves strongly at the tilted base and straightens upward toward cap
    t = max(0.0, min(1.0, (1.65 - z) / 1.65))
    dx = 0.55 * (t ** 2.2)
    dy = -0.32 * (t ** 2.2)
    return Vector((dx, dy, z))

def get_spine_frame(z):
    eps = 0.002
    p0 = get_spine_pos(max(0.0, z - eps))
    p1 = get_spine_pos(min(2.3, z + eps))
    tangent = (p1 - p0).normalized()
    
    # Construct orthogonal frame for ring alignment along spine
    up = Vector((0.0, 0.0, 1.0))
    if abs(tangent.dot(up)) > 0.98:
        up = Vector((1.0, 0.0, 0.0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()
    return tangent, normal, binormal

def stem_surface_bump(angle, z, x_c, y_c):
    # Multi-frequency rough bumpy surface detail for stem
    b_coarse = 0.035 * organic_noise(x_c * 4.0, y_c * 4.0, z * 3.5)
    b_medium = 0.022 * math.sin(angle * 9.0 + z * 14.0) * math.cos(angle * 4.0 - z * 8.0)
    b_fine = 0.012 * organic_noise(math.cos(angle) * 12.0, math.sin(angle) * 12.0, z * 18.0)
    # Extra root flaring / roughness near base
    root_rough = 0.025 * organic_noise(x_c * 8.0, y_c * 8.0, z * 20.0) * max(0.0, 1.0 - z / 0.35)
    return b_coarse + b_medium + b_fine + root_rough

def cap_surface_detail(r_base, angle, x_c, y_c, z_base):
    # Organic surface noise, radial grooves, and rim waviness for broad cap
    radial_grooves = 0.030 * math.sin(angle * 14.0) * ((r_base / 1.45) ** 1.6)
    macro_noise = 0.035 * organic_noise(x_c * 2.8, y_c * 2.8, z_base * 2.5)
    micro_bumps = 0.018 * organic_noise(x_c * 8.5, y_c * 8.5, z_base * 7.0) * (r_base / 1.2)
    rim_wobble = 0.040 * math.sin(angle * 5.0 + 0.8) * ((r_base / 1.45) ** 3.0)
    
    total_z_pert = (radial_grooves + macro_noise + micro_bumps + rim_wobble)
    
    # Central umbo bump on top of cap dome
    if z_base > 2.0:
        total_z_pert += 0.045 * math.exp(-((r_base / 0.30) ** 2))
        
    return total_z_pert

def generate_mushroom():
    mesh = bpy.data.meshes.new("MushroomMesh")
    obj = bpy.data.objects.new("Mushroom", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Continuous profile specs: (radius, height, is_cap)
    profile_data = [
        # Flared, tilted stem base to top stem
        (0.42, 0.00, False),
        (0.35, 0.06, False),
        (0.28, 0.16, False),
        (0.23, 0.35, False),
        (0.20, 0.60, False),
        (0.18, 0.90, False),
        (0.19, 1.20, False),
        (0.21, 1.45, False),
        (0.27, 1.63, False),
        # Flaring underside of cap
        (0.42, 1.71, True),
        (0.68, 1.75, True),
        (0.95, 1.74, True),
        (1.20, 1.67, True),
        (1.38, 1.57, True),
        # Cap outer rim lip
        (1.47, 1.48, True),
        (1.50, 1.52, True),
        (1.43, 1.63, True),
        # Cap upper dome surface
        (1.28, 1.76, True),
        (1.08, 1.88, True),
        (0.83, 2.00, True),
        (0.56, 2.10, True),
        (0.30, 2.17, True),
        (0.10, 2.22, True),
    ]

    N_CIRC = 48
    rings_verts = []
    rings_is_cap = []

    # 1. Build main mushroom body with aligned frame and noise
    for r_base, z_base, is_cap in profile_data:
        ring_v = []
        center_pos = get_spine_pos(z_base)
        tangent, normal, binormal = get_spine_frame(z_base)

        for j in range(N_CIRC):
            angle = (j / N_CIRC) * 2.0 * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            if is_cap:
                # Cap geometry with rich organic surface detail
                r_pert = r_base * (1.0 + 0.03 * math.sin(angle * 3.0) + 0.02 * math.cos(angle * 7.0))
                pt_x = center_pos.x + r_pert * cos_a
                pt_y = center_pos.y + r_pert * sin_a
                
                z_pert = z_base + cap_surface_detail(r_base, angle, pt_x, pt_y, z_base)
                pos = Vector((pt_x, pt_y, z_pert))
            else:
                # Rough bumpy stem geometry following curved spine frame
                dr_bump = stem_surface_bump(angle, z_base, center_pos.x, center_pos.y)
                r_tot = max(0.05, r_base + dr_bump)
                
                # Align ring radial offsets perpendicular to local curved spine
                radial_dir = cos_a * normal + sin_a * binormal
                pos = center_pos + r_tot * radial_dir

            v = bm.verts.new(pos)
            ring_v.append(v)

        rings_verts.append(ring_v)
        rings_is_cap.append(is_cap)

    # Top apex vertex
    apex_center = get_spine_pos(2.25)
    apex_pos = apex_center + Vector((0.0, 0.0, 0.02 + cap_surface_detail(0.0, 0.0, apex_center.x, apex_center.y, 2.25)))
    apex_v = bm.verts.new(apex_pos)

    # Fill base face at tilted stem root
    bm.faces.new(reversed(rings_verts[0]))

    # Connect ring quad strips
    for i in range(len(rings_verts) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i + 1]
        for j in range(N_CIRC):
            j_next = (j + 1) % N_CIRC
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    # Connect top apex fan
    r_last = rings_verts[-1]
    for j in range(N_CIRC):
        j_next = (j + 1) % N_CIRC
        bm.faces.new((apex_v, r_last[j], r_last[j_next]))

    # 2. Add pleated annulus skirt on upper stem
    N_SKIRT_RINGS = 5
    skirt_rings = []
    for k in range(N_SKIRT_RINGS):
        fk = k / (N_SKIRT_RINGS - 1)
        r_k = 0.21 + fk * 0.28
        z_k = 1.38 - fk * 0.18
        center_k = get_spine_pos(z_k)
        _, norm_k, binorm_k = get_spine_frame(z_k)
        
        s_verts = []
        for j in range(N_CIRC):
            angle = (j / N_CIRC) * 2.0 * math.pi
            pleat = 0.016 * math.sin(angle * 16.0) * fk
            r_tot = r_k + pleat
            radial_dir = math.cos(angle) * norm_k + math.sin(angle) * binorm_k
            pos = center_k + r_tot * radial_dir
            v = bm.verts.new(pos)
            s_verts.append(v)
        skirt_rings.append(s_verts)

    for k in range(N_SKIRT_RINGS - 1):
        r1 = skirt_rings[k]
        r2 = skirt_rings[k + 1]
        for j in range(N_CIRC):
            j_next = (j + 1) % N_CIRC
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    # 3. Add 3D radial gills underneath the cap
    N_GILLS = 60
    N_GILL_SEGS = 7
    for g in range(N_GILLS):
        angle = (g / N_GILLS) * 2.0 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        dir_w = Vector((-sin_a, cos_a, 0.0))
        
        is_short = (g % 2 == 1)
        r_start = 0.48 if is_short else 0.26
        r_end = 1.35
        hw = 0.0035
        max_h = 0.10 if is_short else 0.16

        top_l, top_r, bot_l, bot_r = [], [], [], []
        for k in range(N_GILL_SEGS + 1):
            fk = k / N_GILL_SEGS
            rk = r_start + fk * (r_end - r_start)
            z_top = 1.68 + 0.10 * (1.0 - ((rk - 0.26) / 1.15)**2)
            hk = max_h * (0.15 + 0.85 * math.sin(fk * math.pi))
            z_bot = z_top - hk

            spine_pt = get_spine_pos(z_top)
            pt_top = Vector((rk * cos_a + spine_pt.x, rk * sin_a + spine_pt.y, z_top))
            pt_bot = Vector((rk * cos_a + spine_pt.x, rk * sin_a + spine_pt.y, z_bot))

            top_l.append(bm.verts.new(pt_top + dir_w * hw))
            top_r.append(bm.verts.new(pt_top - dir_w * hw))
            bot_l.append(bm.verts.new(pt_bot + dir_w * hw))
            bot_r.append(bm.verts.new(pt_bot - dir_w * hw))

        for k in range(N_GILL_SEGS):
            bm.faces.new((top_l[k], top_l[k + 1], bot_l[k + 1], bot_l[k]))
            bm.faces.new((top_r[k + 1], top_r[k], bot_r[k], bot_r[k + 1]))
            bm.faces.new((bot_l[k], bot_l[k + 1], bot_r[k + 1], bot_r[k]))

        bm.faces.new((top_l[0], top_r[0], bot_r[0], bot_l[0]))
        bm.faces.new((top_r[-1], top_l[-1], bot_l[-1], bot_r[-1]))

    # Finalize BMesh geometry
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading across geometry
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

    # Add Subdivision Surface modifier for crisp organic curvature
    submod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    submod.levels = 1
    submod.render_levels = 2

generate_mushroom()
