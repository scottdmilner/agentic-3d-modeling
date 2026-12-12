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
# Catmull-Rom control points shaping the chameleon profile
control_pts = [
    mathutils.Vector((0.0, 1.05, 0.12)),   # Blunt snout tip
    mathutils.Vector((0.0, 0.90, 0.19)),   # Mid head / Eyes position
    mathutils.Vector((0.0, 0.72, 0.32)),   # High Casque crest peak
    mathutils.Vector((0.0, 0.55, 0.20)),   # Neck pinch
    mathutils.Vector((0.0, 0.25, 0.26)),   # Upper Torso
    mathutils.Vector((0.0, -0.20, 0.24)),  # Lower Torso
    mathutils.Vector((0.0, -0.60, 0.18)),  # Pelvis
    mathutils.Vector((0.05, -1.05, 0.14)), # Tail base
    mathutils.Vector((0.22, -1.65, 0.09)), # Tail curve right
    mathutils.Vector((0.05, -2.25, 0.05)), # Tail curve left
    mathutils.Vector((-0.20, -2.85, 0.02)),# Tail tip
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
    if u < 0.10: # Blunt Snout
        t = u / 0.10
        w = 0.075 + 0.065 * t
        h = 0.075 + 0.075 * t
        r = 0.0
    elif u < 0.22: # Head to Casque
        t = (u - 0.10) / 0.12
        w = 0.14 + 0.02 * math.sin(t * math.pi)
        h = 0.15 + 0.15 * (t ** 1.3)
        r = 0.01 + 0.02 * t
    elif u < 0.30: # Casque slope to Neck
        t = (u - 0.22) / 0.08
        w = 0.14 - 0.03 * t
        h = 0.30 - 0.10 * t
        r = 0.03 - 0.01 * t
    elif u < 0.62: # Torso (Laterally compressed: tall and narrow)
        t = (u - 0.30) / 0.32
        w = 0.11 + 0.06 * math.sin(t * math.pi)
        h = 0.20 + 0.13 * math.sin(t * math.pi)
        r = 0.045 * math.sin(t * math.pi)
    elif u < 0.72: # Pelvis to Tail base
        t = (u - 0.62) / 0.10
        w = 0.15 * (1.0 - 0.4 * t)
        h = 0.24 * (1.0 - 0.4 * t)
        r = 0.02 * (1.0 - t)
    else: # Extremely long tapered tail
        t = (u - 0.72) / 0.28
        rem = max(0.0, 1.0 - t)
        w = 0.085 * (rem ** 1.2) + 0.006
        h = 0.10 * (rem ** 1.2) + 0.006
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
        if 0.08 < u < 0.24:
            # Triangular helmet crest peak along top of skull
            casque_weight = math.exp(-(((u - 0.18) / 0.06) ** 2))
            top_crest = math.exp(-(d_top**2) / 0.18)
            y += 0.06 * casque_weight * top_crest
        
        if u > 0.04:
            if abs(d_bot) < 0.9:
                y += 0.015 * math.cos(d_bot * math.pi / 1.8)
    else:
        # Sharp spine ridge along back
        ridge_factor = math.exp(-(d_top**2) / 0.08)
        y += r * ridge_factor * 1.4

    return x, y

# ---------------------------------------------------------
# Body Mesh Generation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ChameleonMesh")
obj = bpy.data.objects.new("Chameleon", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_U = 90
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

# Cap blunt snout
snout_center = bm.verts.new(control_pts[0])
for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new((snout_center, rings_verts[0][j_next], rings_verts[0][j]))

# Cap tail tip
tail_center = bm.verts.new(control_pts[-1])
for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new((tail_center, rings_verts[-1][j], rings_verts[-1][j_next]))

# Add Dorsal Ridge Scales / Spines along top of back
top_j = N_THETA // 4  # top vertex index at theta = pi/2
for i in range(11, 62):
    u = i / (N_U - 1)
    w, h, r = get_dimensions(u)
    if u < 0.24 or r > 0.005:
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

        scale_h = 0.024 if (0.12 <= u <= 0.24) else (0.012 + r * 0.5)
        scale_len = 0.012
        scale_w = 0.006

        p_tip = p_base + normal * scale_h

        v1 = bm.verts.new(p_base + binormal * scale_w - tangent * scale_len)
        v2 = bm.verts.new(p_base - binormal * scale_w - tangent * scale_len)
        v3 = bm.verts.new(p_base + tangent * scale_len)
        v_tip = bm.verts.new(p_tip)

        bm.faces.new((v1, v2, v_tip))
        bm.faces.new((v2, v3, v_tip))
        bm.faces.new((v3, v1, v_tip))
        bm.faces.new((v1, v3, v2))

# ---------------------------------------------------------
# Prominent Conical Eye Turrets
# ---------------------------------------------------------
def create_eye_turret(bm, side_sign):
    u_eye = 0.14
    pos, tangent = get_spline_point(control_pts, u_eye)
    up = mathutils.Vector((0, 0, 1))
    binorm = tangent.cross(up).normalized()
    norm = binorm.cross(tangent).normalized()
    
    # Position on side of head
    base_center = pos + binorm * (side_sign * 0.13) + norm * 0.03
    direction = (binorm * side_sign * 0.85 + tangent * 0.25 + norm * 0.35).normalized()
    
    side_vec = direction.cross(up).normalized()
    up_vec = side_vec.cross(direction).normalized()
    
    # Domed turret cone structure
    N_TURRET = 16
    turret_rings = []
    ring_radii = [0.095, 0.082, 0.065, 0.048, 0.038]
    ring_offsets = [0.00, 0.035, 0.065, 0.085, 0.095]
    
    for r_idx in range(len(ring_radii)):
        rad = ring_radii[r_idx]
        off = ring_offsets[r_idx]
        c_p = base_center + direction * off
        ring = []
        for j in range(N_TURRET):
            th = 2.0 * math.pi * j / N_TURRET
            c, s = math.cos(th), math.sin(th)
            v_pos = c_p + (c * side_vec + s * up_vec) * rad
            ring.append(bm.verts.new(v_pos))
        turret_rings.append(ring)
        
    for i in range(len(turret_rings) - 1):
        r1 = turret_rings[i]
        r2 = turret_rings[i+1]
        for j in range(N_TURRET):
            jn = (j + 1) % N_TURRET
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Eye pupil center protruding slightly from apex
    pupil_center = base_center + direction * 0.096
    pupil_tip = pupil_center + direction * 0.015
    pupil_tip_v = bm.verts.new(pupil_tip)
    
    r_last = turret_rings[-1]
    for j in range(N_TURRET):
        jn = (j + 1) % N_TURRET
        bm.faces.new((r_last[j], r_last[jn], pupil_tip_v))

create_eye_turret(bm, -1.0)
create_eye_turret(bm, 1.0)

# ---------------------------------------------------------
# Limbs & Zygodactyl Feet
# ---------------------------------------------------------
def build_leg(bm, side_sign, is_front):
    u_attach = 0.33 if is_front else 0.60
    pos_att, tangent_att = get_spline_point(control_pts, u_attach)
    up = mathutils.Vector((0, 0, 1))
    binorm_att = tangent_att.cross(up).normalized()
    norm_att = binorm_att.cross(tangent_att).normalized()

    if is_front:
        hip = pos_att + binorm_att * (side_sign * 0.12) - norm_att * 0.04
        knee = hip + binorm_att * (side_sign * 0.18) + tangent_att * 0.05 + norm_att * 0.02
        ankle = knee + binorm_att * (side_sign * 0.05) - tangent_att * 0.08 - norm_att * 0.12
    else:
        hip = pos_att + binorm_att * (side_sign * 0.11) - norm_att * 0.04
        knee = hip + binorm_att * (side_sign * 0.18) - tangent_att * 0.04 + norm_att * 0.02
        ankle = knee + binorm_att * (side_sign * 0.05) - tangent_att * 0.10 - norm_att * 0.11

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
            
        radius = 0.046 * (1.0 - 0.38 * u)
        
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
        
    # Feet toes (Zygodactyl fused grasping pads)
    foot_center = ankle + mathutils.Vector((side_sign * 0.015, -0.01, -0.01))
    toe_configs = [
        (math.pi * 0.25, 0.085, 2 if is_front else 3),
        (-math.pi * 0.65, 0.075, 3 if is_front else 2),
    ]
    
    for base_angle, toe_len, count in toe_configs:
        for t_idx in range(count):
            spread = (t_idx - (count - 1) / 2.0) * 0.26
            ang = base_angle + spread
            
            toe_vec = mathutils.Vector((
                math.cos(ang) * side_sign,
                math.sin(ang),
                -0.08
            )).normalized()
            
            toe_start = foot_center
            toe_mid = foot_center + toe_vec * (toe_len * 0.6)
            toe_tip = foot_center + toe_vec * toe_len
            toe_tip.z = 0.005
            
            t_r1, t_r2 = [], []
            rad1, rad2 = 0.014, 0.008
            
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
    skin_tex.noise_scale = 0.025
disp_mod.texture = skin_tex
disp_mod.strength = 0.007