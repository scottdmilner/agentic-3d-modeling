import bpy
import bmesh
import math
import random
from mathutils import Vector


def create_pot(bm, height=0.16, r_top=0.11, r_bot=0.075, rim_h=0.018, rim_w=0.008, segments=36):
    """Generates a clean plant pot geometry with a defined rim and inner cavity."""
    profile = [
        (0.0, 0.0),
        (r_bot - 0.006, 0.0),
        (r_bot, 0.006),
        (r_top - rim_w, height - rim_h),
        (r_top, height - rim_h),
        (r_top, height),
        (r_top - rim_w * 1.5, height),
        (r_top - rim_w * 1.5 - 0.004, height - rim_h - 0.008),
        (r_bot - 0.008, 0.015),
        (0.0, 0.015)
    ]
    
    rings_verts = []
    for r, z in profile:
        if r < 1e-5:
            v = bm.verts.new((0.0, 0.0, z))
            rings_verts.append([v])
        else:
            ring = []
            for seg in range(segments):
                angle = seg * 2.0 * math.pi / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            rings_verts.append(ring)
            
    for i in range(len(profile) - 1):
        ring1 = rings_verts[i]
        ring2 = rings_verts[i + 1]
        
        if len(ring1) == 1 and len(ring2) > 1:
            center_v = ring1[0]
            for seg in range(segments):
                v_curr = ring2[seg]
                v_next = ring2[(seg + 1) % segments]
                f = bm.faces.new((center_v, v_curr, v_next))
                f.smooth = True
        elif len(ring1) > 1 and len(ring2) == 1:
            center_v = ring2[0]
            for seg in range(segments):
                v_curr = ring1[seg]
                v_next = ring1[(seg + 1) % segments]
                f = bm.faces.new((center_v, v_next, v_curr))
                f.smooth = True
        elif len(ring1) > 1 and len(ring2) > 1:
            for seg in range(segments):
                seg_next = (seg + 1) % segments
                v1 = ring1[seg]
                v2 = ring1[seg_next]
                v3 = ring2[seg_next]
                v4 = ring2[seg]
                f = bm.faces.new((v1, v2, v3, v4))
                f.smooth = True


def create_soil(bm, z_level=0.14, radius=0.098, segments=32, rings=6):
    """Generates a soil mound inside the pot."""
    verts_grid = []
    for r_idx in range(rings + 1):
        r_frac = r_idx / rings
        r = radius * r_frac
        ring = []
        for s in range(segments):
            angle = s * 2.0 * math.pi / segments
            z_dome = 0.01 * (1.0 - r_frac**2)
            noise = 0.002 * math.sin(s * 5.0) * math.cos(r_idx * 3.0)
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            z = z_level + z_dome + noise
            v = bm.verts.new((x, y, z))
            ring.append(v)
        verts_grid.append(ring)
        
    for r_idx in range(rings):
        ring1 = verts_grid[r_idx]
        ring2 = verts_grid[r_idx + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = ring1[s]
            v2 = ring1[s_next]
            v3 = ring2[s_next]
            v4 = ring2[s]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True


def create_torus(bm, center, r_major, r_minor, seg_major=24, seg_minor=8):
    """Creates a smooth hanging ring."""
    all_rings = []
    for i in range(seg_major):
        a_maj = i * 2.0 * math.pi / seg_major
        dir_maj = Vector((math.cos(a_maj), math.sin(a_maj), 0.0))
        p_maj = center + dir_maj * r_major
        
        ring = []
        for j in range(seg_minor):
            a_min = j * 2.0 * math.pi / seg_minor
            off = dir_maj * (r_minor * math.cos(a_min)) + Vector((0, 0, r_minor * math.sin(a_min)))
            v = bm.verts.new(p_maj + off)
            ring.append(v)
        all_rings.append(ring)
        
    for i in range(seg_major):
        ring1 = all_rings[i]
        ring2 = all_rings[(i + 1) % seg_major]
        for j in range(seg_minor):
            j_next = (j + 1) % seg_minor
            v1 = ring1[j]
            v2 = ring1[j_next]
            v3 = ring2[j_next]
            v4 = ring2[j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True


def create_cord(bm, p_start, p_end, radius=0.002, segments=6, steps=10):
    """Creates a smooth thin hanging cord."""
    rings = []
    for i in range(steps + 1):
        u = i / steps
        p = p_start.lerp(p_end, u)
        p.z -= 0.012 * math.sin(u * math.pi)
        
        T = (p_end - p_start).normalized()
        ref = Vector((0, 0, 1))
        if abs(T.z) > 0.95:
            ref = Vector((0, 1, 0))
        S = T.cross(ref).normalized()
        U = S.cross(T).normalized()
        
        ring = []
        for s in range(segments):
            a = s * 2.0 * math.pi / segments
            off = S * (radius * math.cos(a)) + U * (radius * math.sin(a))
            v = bm.verts.new(p + off)
            ring.append(v)
        rings.append(ring)
        
    for i in range(steps):
        ring1 = rings[i]
        ring2 = rings[i + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = ring1[s]
            v2 = ring1[s_next]
            v3 = ring2[s_next]
            v4 = ring2[s]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True


def create_leaf(bm, origin, azimuth, length, max_width, theta_0_deg, theta_1_deg, bend_exp, trough_depth, roll_max, wave_amp, num_u=20, num_v=6):
    """Generates a realistic 3D blade leaf with V-shaped trough cross-section and graceful drooping curvature."""
    theta_0 = math.radians(theta_0_deg)
    theta_1 = math.radians(theta_1_deg)
    step_len = length / (num_u - 1)
    
    spine_pts = [origin.copy()]
    spine_tangents = []
    spine_sides = []
    spine_ups = []
    
    side_dir = Vector((-math.sin(azimuth), math.cos(azimuth), 0.0))
    
    # 1. Compute spine trajectory
    for i in range(num_u):
        u = i / (num_u - 1)
        theta = theta_0 + (theta_1 - theta_0) * (u ** bend_exp)
        
        dir_v = Vector((
            math.sin(theta) * math.cos(azimuth),
            math.sin(theta) * math.sin(azimuth),
            math.cos(theta)
        )).normalized()
        
        if i > 0:
            curr_pos = spine_pts[-1] + dir_v * step_len
            wave = side_dir * (wave_amp * math.sin(u * math.pi * 1.5))
            spine_pts.append(curr_pos + wave)
            
        spine_tangents.append(dir_v)
        
    # 2. Compute local reference frames along spine
    for i in range(num_u):
        u = i / (num_u - 1)
        T = spine_tangents[i]
        ref_up = Vector((0.0, 0.0, 1.0))
        if abs(T.z) > 0.98:
            ref_up = Vector((0.0, 1.0, 0.0))
            
        S = T.cross(ref_up).normalized()
        U = S.cross(T).normalized()
        
        roll = roll_max * (u ** 1.5)
        cos_r, sin_r = math.cos(roll), math.sin(roll)
        
        S_rot = S * cos_r + U * sin_r
        U_rot = -S * sin_r + U * cos_r
        
        spine_sides.append(S_rot)
        spine_ups.append(U_rot)
        
    # 3. Construct vertex grid with cross-sectional trough curvature
    verts_grid = []
    for i in range(num_u):
        u = i / (num_u - 1)
        row = []
        
        if u < 0.18:
            w_factor = 0.35 + 0.65 * (u / 0.18)
        else:
            w_factor = math.sin(math.pi * ((1.0 - u) / 0.82) ** 0.65)
            
        w = max(max_width * w_factor, 0.0008)
        t_depth = trough_depth * math.sin(math.pi * math.pow(u, 0.5)) * (1.0 - 0.45 * u)
        
        P_spine = spine_pts[i]
        S_rot = spine_sides[i]
        U_rot = spine_ups[i]
        
        for j in range(num_v):
            v = (j / (num_v - 1)) - 0.5
            trough_z = -t_depth * (1.0 - (2.0 * v) ** 2)
            v_pos = P_spine + S_rot * (v * w) + U_rot * trough_z
            row.append(bm.verts.new(v_pos))
            
        verts_grid.append(row)
        
    # 4. Generate quad faces
    for i in range(num_u - 1):
        for j in range(num_v - 1):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i + 1][j]
            v3 = verts_grid[i + 1][j + 1]
            v4 = verts_grid[i][j + 1]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True


def create_stolon(bm, origin, azimuth, length=0.7, num_pts=24, sides=6, radius=0.0022):
    """Generates an arching runner stem (stolon)."""
    spine_pts = []
    for i in range(num_pts):
        u = i / (num_pts - 1)
        r = u * length
        z_offset = 0.14 * math.sin(u * math.pi * 0.75) - 0.42 * (u ** 1.7)
        az_mod = azimuth + 0.25 * (u ** 1.2)
        
        x = origin.x + r * math.cos(az_mod)
        y = origin.y + r * math.sin(az_mod)
        z = origin.z + z_offset
        spine_pts.append(Vector((x, y, z)))
        
    rings = []
    for i in range(num_pts):
        P = spine_pts[i]
        if i == 0:
            T = (spine_pts[1] - spine_pts[0]).normalized()
        elif i == num_pts - 1:
            T = (spine_pts[-1] - spine_pts[-2]).normalized()
        else:
            T = (spine_pts[i+1] - spine_pts[i-1]).normalized()
            
        ref = Vector((0, 0, 1))
        if abs(T.z) > 0.95:
            ref = Vector((0, 1, 0))
        S = T.cross(ref).normalized()
        U = S.cross(T).normalized()
        
        r_curr = radius * (1.0 - 0.3 * (i / (num_pts - 1)))
        
        ring = []
        for s in range(sides):
            a = s * 2.0 * math.pi / sides
            offset = S * (r_curr * math.cos(a)) + U * (r_curr * math.sin(a))
            ring.append(bm.verts.new(P + offset))
        rings.append(ring)
        
    for i in range(num_pts - 1):
        for s in range(sides):
            s_next = (s + 1) % sides
            v1 = rings[i][s]
            v2 = rings[i][s_next]
            v3 = rings[i+1][s_next]
            v4 = rings[i+1][s]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True
            
    return spine_pts[-1]


def create_spiderette(bm, tip_origin, num_baby_leaves=16):
    """Generates a miniature spider plantlet rosette at the tip of a stolon."""
    for i in range(num_baby_leaves):
        frac = i / num_baby_leaves
        az = i * 2.39996 + random.uniform(-0.1, 0.1)
        
        l_len = random.uniform(0.08, 0.17) * (0.5 + 0.5 * frac)
        l_w = random.uniform(0.008, 0.013)
        th0 = random.uniform(15, 45)
        th1 = random.uniform(55, 120)
        
        leaf_origin = tip_origin + Vector((
            0.003 * math.cos(az),
            0.003 * math.sin(az),
            0.002 * (1.0 - frac)
        ))
        
        create_leaf(
            bm,
            origin=leaf_origin,
            azimuth=az,
            length=l_len,
            max_width=l_w,
            theta_0_deg=th0,
            theta_1_deg=th1,
            bend_exp=1.4,
            trough_depth=0.002,
            roll_max=random.uniform(-0.3, 0.3),
            wave_amp=random.uniform(-0.008, 0.008),
            num_u=12,
            num_v=5
        )


def build_spider_plant():
    # Clear scene safely
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)
    
    random.seed(42)
    bm = bmesh.new()

    # 1. Pot & Soil
    pot_h = 0.16
    pot_r_top = 0.11
    pot_r_bot = 0.075
    create_pot(bm, height=pot_h, r_top=pot_r_top, r_bot=pot_r_bot, rim_h=0.018, rim_w=0.008, segments=36)
    create_soil(bm, z_level=pot_h - 0.02, radius=pot_r_top - 0.012, segments=32, rings=6)

    # 2. Macrame / Hanging Cords & Ring
    ring_z = 0.65
    ring_r = 0.025
    create_torus(bm, center=Vector((0, 0, ring_z)), r_major=ring_r, r_minor=0.003, seg_major=24, seg_minor=8)
    
    num_cords = 3
    for c in range(num_cords):
        angle = c * (2.0 * math.pi / num_cords) + 0.2
        p_rim = Vector(((pot_r_top - 0.004) * math.cos(angle), (pot_r_top - 0.004) * math.sin(angle), pot_h - 0.005))
        p_ring = Vector((ring_r * math.cos(angle), ring_r * math.sin(angle), ring_z - 0.003))
        create_cord(bm, p_rim, p_ring, radius=0.002, segments=6, steps=10)

    # 3. Dense Rosette Foliage (115 blade leaves radiating in spherical volume)
    num_leaves = 115
    golden_angle = 2.3999632297286533

    for i in range(num_leaves):
        frac = i / (num_leaves - 1)
        azimuth = i * golden_angle + random.uniform(-0.08, 0.08)
        
        r_base = 0.002 + 0.042 * math.pow(frac, 0.65)
        z_base = (pot_h - 0.015) + 0.028 * math.cos(frac * math.pi * 0.45)
        
        origin = Vector((
            r_base * math.cos(azimuth),
            r_base * math.sin(azimuth),
            z_base
        ))
        
        leaf_len = (0.22 + 0.63 * math.pow(frac, 0.55)) * random.uniform(0.92, 1.08)
        max_w = (0.012 + 0.018 * math.sqrt(frac)) * random.uniform(0.93, 1.07)
        
        th0 = 10.0 + 62.0 * math.pow(frac, 0.75) + random.uniform(-3, 3)
        th1 = 35.0 + 115.0 * math.pow(frac, 0.6) + random.uniform(-5, 5)
        
        bend_e = 1.25 + 0.4 * frac
        trough_d = 0.003 + 0.004 * math.sin(frac * math.pi)
        roll_m = random.uniform(-0.4, 0.4) * (0.2 + 0.8 * frac)
        w_amp = random.uniform(-0.02, 0.02) * (0.1 + 0.9 * frac)
        
        nu = 14 if frac < 0.3 else (18 if frac < 0.7 else 22)
        nv = 5 if frac < 0.3 else 7
        
        create_leaf(
            bm,
            origin=origin,
            azimuth=azimuth,
            length=leaf_len,
            max_width=max_w,
            theta_0_deg=th0,
            theta_1_deg=th1,
            bend_exp=bend_e,
            trough_depth=trough_d,
            roll_max=roll_m,
            wave_amp=w_amp,
            num_u=nu,
            num_v=nv
        )

    # 4. Arching Stolons with Spiderette plantlets
    stolon_angles = [0.4, 1.6, 2.9, 4.3, 5.4]
    for st_az in stolon_angles:
        st_az_var = st_az + random.uniform(-0.15, 0.15)
        st_len = random.uniform(0.65, 0.85)
        st_origin = Vector((0.01 * math.cos(st_az_var), 0.01 * math.sin(st_az_var), pot_h - 0.005))
        
        tip_pos = create_stolon(bm, origin=st_origin, azimuth=st_az_var, length=st_len, num_pts=22, sides=6, radius=0.0022)
        create_spiderette(bm, tip_origin=tip_pos, num_baby_leaves=18)
        
        if random.random() > 0.4:
            mid_pos = st_origin + (tip_pos - st_origin) * 0.55 + Vector((0, 0, 0.04))
            create_spiderette(bm, tip_origin=mid_pos, num_baby_leaves=10)

    # Finalize BMesh geometry into Blender Object
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new("SpiderPlantMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("SpiderPlant", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    mesh.update()
    return obj


build_spider_plant()
