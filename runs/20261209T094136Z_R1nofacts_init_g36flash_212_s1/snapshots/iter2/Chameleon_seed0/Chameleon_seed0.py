import bpy
import bmesh
import mathutils
import math

# Clear existing objects and data in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

for tex in list(bpy.data.textures):
    bpy.data.textures.remove(tex, do_unlink=True)

# ---------------------------------------------------------
# Spine Curve & Dimensions
# ---------------------------------------------------------
control_pts = [
    mathutils.Vector((0.0, 1.30, 0.08)),   # Snout tip
    mathutils.Vector((0.0, 1.10, 0.15)),   # Mid head / Snout base
    mathutils.Vector((0.0, 0.85, 0.24)),   # Casque crest / Rear head
    mathutils.Vector((0.0, 0.65, 0.18)),   # Neck pinch
    mathutils.Vector((0.0, 0.30, 0.22)),   # Upper Torso
    mathutils.Vector((0.0, -0.15, 0.20)),  # Lower Torso
    mathutils.Vector((0.0, -0.55, 0.16)),  # Pelvis
    mathutils.Vector((0.05, -1.00, 0.13)), # Tail base
    mathutils.Vector((0.20, -1.60, 0.09)), # Tail curve right
    mathutils.Vector((0.05, -2.20, 0.06)), # Tail curve left
    mathutils.Vector((-0.20, -2.80, 0.03)),# Tail tip
]

def get_spline_point(pts, u):
    u = max(0.0, min(1.0, u))
    n = len(pts) - 1
    val = u * n
    idx = int(val)
    if idx >= n:
        idx = n - 1
        t = 1.0
    else:
        t = val - idx

    p0 = pts[max(0, idx - 1)]
    p1 = pts[idx]
    p2 = pts[min(n, idx + 1)]
    p3 = pts[min(n, idx + 2)]

    t2 = t * t
    t3 = t2 * t

    f0 = -0.5 * t3 + t2 - 0.5 * t
    f1 = 1.5 * t3 - 2.5 * t2 + 1.0
    f2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
    f3 = 0.5 * t3 - 0.5 * t2

    pos = p0 * f0 + p1 * f1 + p2 * f2 + p3 * f3

    df0 = -1.5 * t2 + 2.0 * t - 0.5
    df1 = 4.5 * t2 - 5.0 * t
    df2 = -4.5 * t2 + 4.0 * t + 0.5
    df3 = 1.5 * t2 - 1.0 * t

    tangent = p0 * df0 + p1 * df1 + p2 * df2 + p3 * df3
    if tangent.length > 0:
        tangent.normalize()
    else:
        tangent = mathutils.Vector((0, 1, 0))

    return pos, tangent

def get_dimensions(u):
    u = max(0.0, min(1.0, u))
    if u < 0.10: # Snout tip to mid head
        t = u / 0.10
        w = 0.035 + 0.115 * t
        h = 0.035 + 0.105 * t
        r = 0.0
    elif u < 0.20: # Mid head to Casque
        t = (u - 0.10) / 0.10
        t = max(0.0, min(1.0, t))
        w = 0.15 + 0.04 * math.sin(t * math.pi * 0.5)
        h = 0.14 + 0.10 * (t ** 1.5)
        r = 0.01 * t
    elif u < 0.27: # Casque to Neck
        t = (u - 0.20) / 0.07
        t = max(0.0, min(1.0, t))
        w = 0.19 - 0.05 * math.sin(t * math.pi)
        h = 0.24 - 0.08 * t
        r = 0.01 - 0.01 * t
    elif u < 0.58: # Torso
        t = (u - 0.27) / 0.31
        t = max(0.0, min(1.0, t))
        w = 0.14 + 0.13 * math.sin(t * math.pi)
        h = 0.16 + 0.06 * math.sin(t * math.pi)
        r = 0.025 * math.sin(t * math.pi)
    elif u < 0.70: # Torso to Pelvis / Tail base
        t = (u - 0.58) / 0.12
        t = max(0.0, min(1.0, t))
        w = 0.14 * (1.0 - 0.35 * t)
        h = 0.16 * (1.0 - 0.35 * t)
        r = 0.025 * (1.0 - t)
    else: # Tail
        t = (u - 0.70) / 0.30
        t = max(0.0, min(1.0, t))
        rem = max(0.0, 1.0 - t)
        w = 0.091 * (rem ** 1.3) + 0.008
        h = 0.104 * (rem ** 1.3) + 0.008
        r = 0.0
    return w, h, r

def get_cross_section_offset(u, theta):
    w, h, r = get_dimensions(u)
    
    x = w * math.cos(theta)
    y = h * math.sin(theta)
    
    d_top = theta - math.pi / 2.0
    while d_top > math.pi: d_top -= 2 * math.pi
    while d_top < -math.pi: d_top += 2 * math.pi
    
    d_bot = theta - (-math.pi / 2.0)
    while d_bot > math.pi: d_bot -= 2 * math.pi
    while d_bot < -math.pi: d_bot += 2 * math.pi

    if u < 0.25: # Head & Casque styling
        if 0.08 < u < 0.23:
            casque_weight = math.exp(-(((u - 0.18) / 0.05) ** 2))
            if abs(d_top) < 0.8:
                y += 0.07 * casque_weight * math.cos(d_top * math.pi / 1.6)
        
        if u > 0.03:
            if abs(d_bot) < 0.9:
                y += 0.015 * math.cos(d_bot * math.pi / 1.8)
            lat_dist = abs(abs(theta) - math.pi / 2.0) - math.pi / 2.0
            lat_weight = math.exp(-(lat_dist**2) / 0.15)
            x *= (1.0 + 0.18 * lat_weight)
    else:
        ridge_factor = math.exp(-(d_top**2) / 0.15)
        y += r * ridge_factor

    return x, y

# ---------------------------------------------------------
# Mesh Generation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ChameleonMesh")
obj = bpy.data.objects.new("Chameleon", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_U = 80
N_THETA = 24

rings_verts = []

for i in range(N_U):
    u = i / (N_U - 1)
    pos, tangent = get_spline_point(control_pts, u)
    
    up = mathutils.Vector((0, 0, 1))
    binormal = tangent.cross(up)
    if binormal.length < 0.001:
        binormal = mathutils.Vector((1, 0, 0))
    else:
        binormal.normalize()
    normal = binormal.cross(tangent).normalized()
    
    ring = []
    for j in range(N_THETA):
        theta = 2.0 * math.pi * j / N_THETA
        x_loc, y_loc = get_cross_section_offset(u, theta)
        
        v_pos = pos + x_loc * binormal + y_loc * normal
        v = bm.verts.new(v_pos)
        ring.append(v)
    
    rings_verts.append(ring)

# Connect body rings with quad faces
for i in range(N_U - 1):
    r1 = rings_verts[i]
    r2 = rings_verts[i+1]
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

# Cap snout
snout_center = bm.verts.new(control_pts[0])
for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new((snout_center, rings_verts[0][j_next], rings_verts[0][j]))

# Cap tail tip
tail_center = bm.verts.new(control_pts[-1])
for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new((tail_center, rings_verts[-1][j], rings_verts[-1][j_next]))

# Add Dorsal Ridge Scale Crests along the spine
top_j = N_THETA // 4
for i in range(16, 52, 2):
    u = i / (N_U - 1)
    w, h, r = get_dimensions(u)
    if r > 0.008 or (0.12 < u < 0.22):
        pos, tangent = get_spline_point(control_pts, u)
        up = mathutils.Vector((0, 0, 1))
        binormal = tangent.cross(up)
        if binormal.length < 0.001:
            binormal = mathutils.Vector((1, 0, 0))
        else:
            binormal.normalize()
        normal = binormal.cross(tangent).normalized()

        top_v = rings_verts[i][top_j]
        p_base = top_v.co

        sink_depth = 0.02
        tip_height = 0.025 if (0.12 < u < 0.22) else 0.02 * (r / 0.025)
        p_sink = p_base - normal * sink_depth
        pos_spine = p_base + normal * tip_height

        s1 = bm.verts.new(p_sink + binormal * 0.008 - tangent * 0.012)
        s2 = bm.verts.new(p_sink - binormal * 0.008 - tangent * 0.012)
        s3 = bm.verts.new(p_sink + tangent * 0.012)
        tip = bm.verts.new(pos_spine)

        bm.faces.new((s1, s2, tip))
        bm.faces.new((s2, s3, tip))
        bm.faces.new((s3, s1, tip))
        bm.faces.new((s1, s3, s2))

# ---------------------------------------------------------
# Limbs & Zygodactyl Feet
# ---------------------------------------------------------
def build_leg(bm, side_sign, is_front):
    u_attach = 0.29 if is_front else 0.63
    pos_att, tangent_att = get_spline_point(control_pts, u_attach)
    up = mathutils.Vector((0, 0, 1))
    binorm_att = tangent_att.cross(up)
    if binorm_att.length < 0.001:
        binorm_att = mathutils.Vector((1, 0, 0))
    else:
        binorm_att.normalize()
    norm_att = binorm_att.cross(tangent_att).normalized()

    if is_front:
        hip = pos_att + binorm_att * (side_sign * 0.14) - norm_att * 0.02
        knee = hip + binorm_att * (side_sign * 0.18) + tangent_att * 0.06 + norm_att * 0.03
        ankle = knee + binorm_att * (side_sign * 0.06) - tangent_att * 0.10 - norm_att * 0.10
    else:
        hip = pos_att + binorm_att * (side_sign * 0.12) - norm_att * 0.02
        knee = hip + binorm_att * (side_sign * 0.18) + tangent_att * 0.06 + norm_att * 0.03
        ankle = knee + binorm_att * (side_sign * 0.06) - tangent_att * 0.12 - norm_att * 0.09

    N_LEG_RINGS = 10
    N_LEG_THETA = 8
    
    leg_rings = []
    for i in range(N_LEG_RINGS):
        u = i / (N_LEG_RINGS - 1)
        if u < 0.5:
            t = u / 0.5
            pos = hip.lerp(knee, t)
            tangent = (knee - hip).normalized() if (knee - hip).length > 0 else mathutils.Vector((0, 1, 0))
        else:
            t = (u - 0.5) / 0.5
            pos = knee.lerp(ankle, t)
            tangent = (ankle - knee).normalized() if (ankle - knee).length > 0 else mathutils.Vector((0, 1, 0))
            
        radius = 0.048 * (1.0 - 0.40 * u)
        
        binorm = tangent.cross(up)
        if binorm.length < 0.001: binorm = mathutils.Vector((1, 0, 0))
        else: binorm.normalize()
        norm = binorm.cross(tangent).normalized()
        
        ring = []
        for j in range(N_LEG_THETA):
            th = 2.0 * math.pi * j / N_LEG_THETA
            v_p = pos + radius * math.cos(th) * binorm + radius * math.sin(th) * norm
            ring.append(bm.verts.new(v_p))
        leg_rings.append(ring)
        
    for i in range(N_LEG_RINGS - 1):
        r1, r2 = leg_rings[i], leg_rings[i+1]
        for j in range(N_LEG_THETA):
            jn = (j + 1) % N_LEG_THETA
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    hip_cap = bm.verts.new(hip)
    for j in range(N_LEG_THETA):
        jn = (j + 1) % N_LEG_THETA
        bm.faces.new((hip_cap, leg_rings[0][j], leg_rings[0][jn]))
        
    # Feet toes (Zygodactyl fused pads)
    foot_center = ankle + mathutils.Vector((side_sign * 0.015, -0.01, -0.01))
    toe_configs = [
        (math.pi * 0.25, 0.09, 2 if is_front else 3),
        (-math.pi * 0.65, 0.08, 3 if is_front else 2),
    ]
    
    for base_angle, toe_len, count in toe_configs:
        for t_idx in range(count):
            spread = (t_idx - (count - 1) / 2.0) * 0.25
            ang = base_angle + spread
            
            toe_vec = mathutils.Vector((
                math.cos(ang) * side_sign,
                math.sin(ang),
                -0.10
            )).normalized()
            
            toe_start = foot_center
            toe_mid = foot_center + toe_vec * (toe_len * 0.6)
            toe_tip = foot_center + toe_vec * toe_len
            toe_tip.z = 0.005
            
            t_r1, t_r2 = [], []
            rad1, rad2 = 0.015, 0.009
            
            perpendicular = mathutils.Vector((-toe_vec.y, toe_vec.x, 0))
            if perpendicular.length < 0.001: perpendicular = mathutils.Vector((1, 0, 0))
            else: perpendicular.normalize()
            up_vec = perpendicular.cross(toe_vec).normalized()
            
            for j in range(6):
                th = 2.0 * math.pi * j / 6
                c, s = math.cos(th), math.sin(th)
                v1 = bm.verts.new(toe_start + (c*perpendicular + s*up_vec)*rad1)
                v2 = bm.verts.new(toe_mid + (c*perpendicular + s*up_vec)*rad2)
                t_r1.append(v1)
                t_r2.append(v2)
                
            for j in range(6):
                jn = (j + 1) % 6
                bm.faces.new((t_r1[j], t_r1[jn], t_r2[jn], t_r2[j]))
                
            claw_tip_v = bm.verts.new(toe_tip)
            for j in range(6):
                jn = (j + 1) % 6
                bm.faces.new((t_r2[j], t_r2[jn], claw_tip_v))

build_leg(bm, -1.0, True)
build_leg(bm, 1.0, True)
build_leg(bm, -1.0, False)
build_leg(bm, 1.0, False)

# ---------------------------------------------------------
# Conical Eye Turrets & Eyes
# ---------------------------------------------------------
def create_eye_turret(bm, side_sign):
    u_eye = 0.13
    pos, tangent = get_spline_point(control_pts, u_eye)
    up = mathutils.Vector((0, 0, 1))
    binorm = tangent.cross(up)
    if binorm.length < 0.001:
        binorm = mathutils.Vector((1, 0, 0))
    else:
        binorm.normalize()
    norm = binorm.cross(tangent).normalized()
    
    center = pos + binorm * (side_sign * 0.12) + norm * 0.02
    direction = (binorm * side_sign * 0.85 + tangent * 0.35 + norm * 0.25).normalized()
    
    side = direction.cross(up).normalized()
    up_dir = side.cross(direction).normalized()
    
    N_TURRET = 12
    turret_base, turret_mid = [], []
    r_base, r_mid = 0.075, 0.055
    
    for j in range(N_TURRET):
        th = 2.0 * math.pi * j / N_TURRET
        c, s = math.cos(th), math.sin(th)
        offset_base = (c * side + s * up_dir) * r_base
        offset_mid = (c * side + s * up_dir) * r_mid + direction * 0.04
        
        turret_base.append(bm.verts.new(center + offset_base))
        turret_mid.append(bm.verts.new(center + offset_mid))
        
    for j in range(N_TURRET):
        jn = (j + 1) % N_TURRET
        bm.faces.new((turret_base[j], turret_base[jn], turret_mid[jn], turret_mid[j]))
        
    eye_center = center + direction * 0.05
    r_eye = 0.042
    
    N_RING_EYE = 5
    N_SEG_EYE = 10
    grid = []
    
    for i in range(N_RING_EYE):
        phi = (math.pi / 2.0) * (i / (N_RING_EYE - 1))
        r_p = r_eye * math.cos(phi)
        d_p = r_eye * math.sin(phi)
        
        ring = []
        for j in range(N_SEG_EYE):
            th = 2.0 * math.pi * j / N_SEG_EYE
            c, s = math.cos(th), math.sin(th)
            p = eye_center + direction * d_p + (c * side + s * up_dir) * r_p
            v = bm.verts.new(p)
            ring.append(v)
        grid.append(ring)
        
    for i in range(N_RING_EYE - 1):
        for j in range(N_SEG_EYE):
            jn = (j + 1) % N_SEG_EYE
            bm.faces.new((grid[i][j], grid[i][jn], grid[i+1][jn], grid[i+1][j]))

create_eye_turret(bm, -1.0)
create_eye_turret(bm, 1.0)

# Recalculate face normals and enable smooth shading
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

mesh.update()

# ---------------------------------------------------------
# Modifiers (Subdivision + Leathery Bumpy Skin Texture)
# ---------------------------------------------------------
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

disp_mod = obj.modifiers.new(name="SkinBumps", type='DISPLACE')
skin_tex = bpy.data.textures.new("SkinVoronoi", type='VORONOI')
if hasattr(skin_tex, 'noise_scale'):
    skin_tex.noise_scale = 0.02
disp_mod.texture = skin_tex
disp_mod.strength = 0.008