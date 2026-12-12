import bpy
import bmesh
import mathutils
import math

# Clear existing objects in scene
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
    mathutils.Vector((0.00, 1.45, 0.22)),   # Snout tip
    mathutils.Vector((0.00, 1.25, 0.30)),   # Snout base
    mathutils.Vector((0.00, 0.95, 0.54)),   # Casque peak (raised helmet structure)
    mathutils.Vector((0.00, 0.70, 0.42)),   # Neck drop behind casque
    mathutils.Vector((0.00, 0.35, 0.48)),   # Upper back arch peak
    mathutils.Vector((0.00, -0.10, 0.44)),  # Mid back arch
    mathutils.Vector((0.00, -0.55, 0.36)),  # Lower back / lumbar
    mathutils.Vector((0.00, -0.95, 0.28)),  # Pelvis / tail base
    mathutils.Vector((0.15, -1.55, 0.22)),  # Tail curve right
    mathutils.Vector((0.05, -2.25, 0.16)),  # Tail curve left
    mathutils.Vector((-0.20, -2.95, 0.10)), # Tail S-bend
    mathutils.Vector((-0.05, -3.65, 0.05)), # Tail tip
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
    if u < 0.08: # Snout
        t = u / 0.08
        w = 0.05 + 0.09 * t
        h = 0.05 + 0.12 * t
        r = 0.01 * t
    elif u < 0.18: # Head & High Casque
        t = (u - 0.08) / 0.10
        w = 0.14 + 0.04 * math.sin(t * math.pi)
        h = 0.17 + 0.18 * math.sin(t * math.pi)
        r = 0.04 + 0.05 * math.sin(t * math.pi)
    elif u < 0.26: # Neck behind casque
        t = (u - 0.18) / 0.08
        w = 0.17 + 0.03 * t
        h = 0.32 - 0.06 * t
        r = 0.06 - 0.02 * t
    elif u < 0.60: # Torso (Laterally compressed & tall)
        t = (u - 0.26) / 0.34
        w = 0.18 + 0.05 * math.sin(t * math.pi)
        h = 0.26 + 0.12 * math.sin(t * math.pi)
        r = 0.04 + 0.03 * math.sin(t * math.pi)
    elif u < 0.72: # Pelvis / Tail base transition
        t = (u - 0.60) / 0.12
        w = 0.21 * (1.0 - 0.45 * t)
        h = 0.31 * (1.0 - 0.45 * t)
        r = 0.04 * (1.0 - t)
    else: # Tail (Long, tapered prehensile tail)
        t = (u - 0.72) / 0.28
        w = 0.115 * ((1.0 - t) ** 1.3) + 0.006
        h = 0.115 * ((1.0 - t) ** 1.3) + 0.006
        r = 0.0
    return w, h, r

# ---------------------------------------------------------
# Mesh Generation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ChameleonMesh")
obj = bpy.data.objects.new("Chameleon", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_U = 96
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
    
    w, h, r = get_dimensions(u)
    
    ring = []
    for j in range(N_THETA):
        theta = 2.0 * math.pi * j / N_THETA
        c_th = math.cos(theta)
        s_th = math.sin(theta)
        
        # Teardrop laterally compressed profile
        x_loc = w * c_th
        if s_th > 0:
            x_loc *= (1.0 - 0.22 * s_th)
            y_loc = h * s_th + r * (s_th ** 2)
        else:
            y_loc = h * s_th
            
        v_pos = pos + x_loc * binormal + y_loc * normal
        v = bm.verts.new(v_pos)
        ring.append(v)
    
    rings_verts.append(ring)

# Connect rings with quad faces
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

# Add Dorsal Ridge Scale Crests along spine and casque
top_j = N_THETA // 4
for i in range(6, 82, 2):
    u = i / (N_U - 1)
    w, h, r = get_dimensions(u)
    top_v = rings_verts[i][top_j]
    p_base = top_v.co
    
    if u < 0.20:
        spike_h = 0.028 + 0.018 * math.sin((u - 0.08) / 0.12 * math.pi)
        spike_w = 0.012
        spike_l = 0.016
    elif u < 0.65:
        spike_h = 0.024 + 0.018 * math.sin((u - 0.22) / 0.43 * math.pi)
        spike_w = 0.010
        spike_l = 0.014
    else:
        spike_h = 0.014 * (1.0 - (u - 0.65) / 0.20)
        spike_w = 0.007
        spike_l = 0.010
        
    pos_spine = p_base + mathutils.Vector((0, 0, spike_h))
    s1 = bm.verts.new(p_base + mathutils.Vector((spike_w, -spike_l, 0)))
    s2 = bm.verts.new(p_base + mathutils.Vector((-spike_w, -spike_l, 0)))
    s3 = bm.verts.new(p_base + mathutils.Vector((0, spike_l, 0)))
    tip = bm.verts.new(pos_spine)
    
    bm.faces.new((s1, s2, tip))
    bm.faces.new((s2, s3, tip))
    bm.faces.new((s3, s1, tip))
    bm.faces.new((s1, s3, s2))

# ---------------------------------------------------------
# Limbs & Zygodactyl Feet
# ---------------------------------------------------------
def build_leg(bm, side_sign, is_front):
    if is_front:
        hip = mathutils.Vector((side_sign * 0.16, 0.70, 0.36))
        knee = mathutils.Vector((side_sign * 0.44, 0.76, 0.32))
        ankle = mathutils.Vector((side_sign * 0.48, 0.62, 0.06))
        inner_count, outer_count = 3, 2
    else:
        hip = mathutils.Vector((side_sign * 0.16, -0.45, 0.32))
        knee = mathutils.Vector((side_sign * 0.46, -0.38, 0.30))
        ankle = mathutils.Vector((side_sign * 0.50, -0.58, 0.06))
        inner_count, outer_count = 2, 3

    N_LEG_RINGS = 14
    N_LEG_THETA = 10
    leg_rings = []
    
    for i in range(N_LEG_RINGS):
        u = i / (N_LEG_RINGS - 1)
        if u < 0.5:
            t = u / 0.5
            pos = hip.lerp(knee, t)
            tangent = (knee - hip).normalized()
        else:
            t = (u - 0.5) / 0.5
            pos = knee.lerp(ankle, t)
            tangent = (ankle - knee).normalized()
            
        radius = 0.062 * (1.0 - 0.40 * u)
        
        up = mathutils.Vector((0, 0, 1))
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

    # Zygodactylous feet: 2 opposing grasping bundles
    foot_center = ankle + mathutils.Vector((0, 0, -0.02))
    bundles = [
        (-side_sign * 0.7, -0.3, inner_count),
        (side_sign * 0.7, -0.3, outer_count),
    ]
    
    for main_dx, main_dy, count in bundles:
        base_dir = mathutils.Vector((main_dx, main_dy, -0.3)).normalized()
        
        for t_idx in range(count):
            spread = (t_idx - (count - 1) / 2.0) * 0.35
            cos_s, sin_s = math.cos(spread), math.sin(spread)
            toe_dir = mathutils.Vector((
                base_dir.x * cos_s - base_dir.y * sin_s,
                base_dir.x * sin_s + base_dir.y * cos_s,
                base_dir.z
            )).normalized()
            
            toe_len = 0.14
            p0 = foot_center
            p1 = foot_center + toe_dir * (toe_len * 0.5) + mathutils.Vector((0, 0, 0.01))
            p2 = foot_center + toe_dir * toe_len
            p2.z = 0.005
            
            rad0, rad1, rad2 = 0.020, 0.014, 0.008
            
            perp1 = mathutils.Vector((-toe_dir.y, toe_dir.x, 0))
            if perp1.length < 0.001: perp1 = mathutils.Vector((1, 0, 0))
            else: perp1.normalize()
            perp2 = perp1.cross(toe_dir).normalized()
            
            N_TOE = 6
            r0_v, r1_v, r2_v = [], [], []
            for j in range(N_TOE):
                th = 2.0 * math.pi * j / N_TOE
                c, s = math.cos(th), math.sin(th)
                off0 = (c * perp1 + s * perp2) * rad0
                off1 = (c * perp1 + s * perp2) * rad1
                off2 = (c * perp1 + s * perp2) * rad2
                
                r0_v.append(bm.verts.new(p0 + off0))
                r1_v.append(bm.verts.new(p1 + off1))
                r2_v.append(bm.verts.new(p2 + off2))
                
            for j in range(N_TOE):
                jn = (j + 1) % N_TOE
                bm.faces.new((r0_v[j], r0_v[jn], r1_v[jn], r1_v[j]))
                bm.faces.new((r1_v[j], r1_v[jn], r2_v[jn], r2_v[j]))
                
            claw_tip = foot_center + toe_dir * (toe_len + 0.025) + mathutils.Vector((0, 0, -0.005))
            claw_v = bm.verts.new(claw_tip)
            for j in range(N_TOE):
                jn = (j + 1) % N_TOE
                bm.faces.new((r2_v[j], r2_v[jn], claw_v))

build_leg(bm, -1.0, True)
build_leg(bm, 1.0, True)
build_leg(bm, -1.0, False)
build_leg(bm, 1.0, False)

# ---------------------------------------------------------
# Eye Turrets (Conical Protruding Turrets)
# ---------------------------------------------------------
def create_eye_turret(bm, side_sign):
    center = mathutils.Vector((side_sign * 0.12, 1.08, 0.34))
    direction = mathutils.Vector((side_sign * 0.9, 0.15, 0.15)).normalized()
    
    up = mathutils.Vector((0, 0, 1))
    side = direction.cross(up).normalized()
    up_dir = side.cross(direction).normalized()
    
    N_TURRET = 16
    r_base = 0.12
    r_mid = 0.09
    r_tip = 0.065
    
    ring_base = []
    ring_mid = []
    ring_tip = []
    
    for j in range(N_TURRET):
        th = 2.0 * math.pi * j / N_TURRET
        c, s = math.cos(th), math.sin(th)
        
        v_b = bm.verts.new(center + (c * side + s * up_dir) * r_base)
        v_m = bm.verts.new(center + direction * 0.05 + (c * side + s * up_dir) * r_mid)
        v_t = bm.verts.new(center + direction * 0.09 + (c * side + s * up_dir) * r_tip)
        
        ring_base.append(v_b)
        ring_mid.append(v_m)
        ring_tip.append(v_t)
        
    for j in range(N_TURRET):
        jn = (j + 1) % N_TURRET
        bm.faces.new((ring_base[j], ring_base[jn], ring_mid[jn], ring_mid[j]))
        bm.faces.new((ring_mid[j], ring_mid[jn], ring_tip[jn], ring_tip[j]))
        
    eye_v = bm.verts.new(center + direction * 0.12)
    for j in range(N_TURRET):
        jn = (j + 1) % N_TURRET
        bm.faces.new((ring_tip[j], ring_tip[jn], eye_v))

create_eye_turret(bm, -1.0)
create_eye_turret(bm, 1.0)

# Set smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

mesh.update()

# ---------------------------------------------------------
# Modifiers (Subdivision Surface & Leathery Skin Bumps)
# ---------------------------------------------------------
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

disp_mod = obj.modifiers.new(name="SkinBumps", type='DISPLACE')
skin_tex = bpy.data.textures.new("SkinVoronoi", type='VORONOI')
skin_tex.noise_scale = 0.020
skin_tex.distance_metric = 'DISTANCE'
disp_mod.texture = skin_tex
disp_mod.strength = 0.010
