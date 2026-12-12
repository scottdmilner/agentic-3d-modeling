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
# Extended Spine Curve (Seamless Head to Long Tapered Tail)
# ---------------------------------------------------------
control_pts = [
    mathutils.Vector((0.0, 1.45, 0.08)),    # Snout tip
    mathutils.Vector((0.0, 1.30, 0.14)),    # Snout / Jowl
    mathutils.Vector((0.0, 1.05, 0.26)),    # Casque top (back of head)
    mathutils.Vector((0.0, 0.80, 0.22)),    # Neck transition
    mathutils.Vector((0.0, 0.45, 0.25)),    # Upper Torso
    mathutils.Vector((0.0, 0.00, 0.26)),    # Mid Torso
    mathutils.Vector((0.0, -0.45, 0.23)),   # Lower Torso
    mathutils.Vector((0.0, -0.85, 0.18)),   # Pelvis
    mathutils.Vector((0.08, -1.35, 0.14)),  # Tail base
    mathutils.Vector((0.30, -1.95, 0.10)),  # Tail curve right
    mathutils.Vector((0.55, -2.60, 0.07)),  # Tail curve right further
    mathutils.Vector((0.35, -3.20, 0.04)),  # Tail curl inward
    mathutils.Vector((-0.05, -3.65, 0.02)), # Tail curl left
    mathutils.Vector((-0.30, -3.95, 0.01)), # Tail tip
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
    # Smooth continuous width, height, and spinal crest parameters
    if u < 0.08:
        t = u / 0.08
        w = 0.04 + 0.12 * (t ** 0.8)
        h = 0.04 + 0.14 * (t ** 0.8)
        r = 0.01 * t
    elif u < 0.18:
        t = (u - 0.08) / 0.10
        w = 0.16 + 0.06 * math.sin(t * math.pi)
        h = 0.18 + 0.08 * math.sin(t * math.pi * 0.8)
        r = 0.01 + 0.04 * math.sin(t * math.pi)
    elif u < 0.28:
        t = (u - 0.18) / 0.10
        w = 0.22 + 0.10 * (t ** 1.2)
        h = 0.24 - 0.02 * t
        r = 0.05 - 0.02 * t
    elif u < 0.52:
        t = (u - 0.28) / 0.24
        w = 0.32 + 0.12 * math.sin(t * math.pi)
        h = 0.22 + 0.06 * math.sin(t * math.pi)
        r = 0.03 + 0.02 * math.sin(t * math.pi * 2.0) * (1.0 + 0.3 * math.sin(u * 150.0))
    elif u < 0.62:
        t = (u - 0.52) / 0.10
        w = 0.32 * (1.0 - 0.55 * t)
        h = 0.22 * (1.0 - 0.45 * t)
        r = 0.03 * (1.0 - t)
    else:
        t = (u - 0.62) / 0.38
        fade = (1.0 - t) ** 1.8
        w = max(0.003, 0.144 * fade)
        h = max(0.003, 0.121 * fade)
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
        x_loc = w * math.cos(theta)
        
        d_theta = theta - math.pi / 2.0
        while d_theta > math.pi: d_theta -= 2 * math.pi
        while d_theta < -math.pi: d_theta += 2 * math.pi
        
        # Continuous seamless spinal crest along top
        ridge_factor = math.exp(-(d_theta**2) / 0.12)
        y_loc = h * math.sin(theta) + r * ridge_factor
        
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

# ---------------------------------------------------------
# Conical Eye Turrets with Eye Spheres
# ---------------------------------------------------------
def create_eye_turret(bm, side_sign):
    center = mathutils.Vector((side_sign * 0.17, 1.12, 0.20))
    direction = mathutils.Vector((side_sign * 0.85, 0.32, 0.20)).normalized()
    
    up = mathutils.Vector((0, 0, 1))
    side = direction.cross(up).normalized()
    up_dir = side.cross(direction).normalized()
    
    N_CIRC = 16
    radii_offsets = [
        (0.11, 0.00),    # Base flange blending to head
        (0.09, 0.04),    # Lower turret cone
        (0.065, 0.08),   # Upper turret peak
        (0.040, 0.075),  # Constricted eyelid aperture
    ]
    
    rings = []
    for r_val, dist in radii_offsets:
        ring = []
        for j in range(N_CIRC):
            th = 2.0 * math.pi * j / N_CIRC
            c, s = math.cos(th), math.sin(th)
            pos = center + direction * dist + (c * side + s * up_dir) * r_val
            ring.append(bm.verts.new(pos))
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(N_CIRC):
            jn = (j + 1) % N_CIRC
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    base_center = bm.verts.new(center - direction * 0.02)
    for j in range(N_CIRC):
        jn = (j + 1) % N_CIRC
        bm.faces.new((base_center, rings[0][jn], rings[0][j]))
        
    # Pupil / Eyeball Sphere
    pupil_center = center + direction * 0.078
    r_pupil = 0.036
    N_PUPIL_RINGS = 6
    N_PUPIL_SEGS = 12
    
    pupil_grid = []
    for i in range(N_PUPIL_RINGS):
        phi = (math.pi / 2.0) * (i / (N_PUPIL_RINGS - 1))
        r_p = r_pupil * math.cos(phi)
        d_p = r_pupil * math.sin(phi)
        ring = []
        for j in range(N_PUPIL_SEGS):
            th = 2.0 * math.pi * j / N_PUPIL_SEGS
            c, s = math.cos(th), math.sin(th)
            pos = pupil_center + direction * d_p + (c * side + s * up_dir) * r_p
            ring.append(bm.verts.new(pos))
        pupil_grid.append(ring)
        
    for i in range(N_PUPIL_RINGS - 1):
        for j in range(N_PUPIL_SEGS):
            jn = (j + 1) % N_PUPIL_SEGS
            bm.faces.new((pupil_grid[i][j], pupil_grid[i][jn], pupil_grid[i+1][jn], pupil_grid[i+1][j]))
            
    pupil_tip = bm.verts.new(pupil_center + direction * r_pupil)
    for j in range(N_PUPIL_SEGS):
        jn = (j + 1) % N_PUPIL_SEGS
        bm.faces.new((pupil_tip, pupil_grid[-1][jn], pupil_grid[-1][j]))

create_eye_turret(bm, -1.0)
create_eye_turret(bm, 1.0)

# ---------------------------------------------------------
# Limbs & Zygodactyl Grasping Feet
# ---------------------------------------------------------
def build_leg(bm, side_sign, is_front):
    if is_front:
        hip = mathutils.Vector((side_sign * 0.24, 0.50, 0.18))
        knee = mathutils.Vector((side_sign * 0.48, 0.58, 0.10))
        ankle = mathutils.Vector((side_sign * 0.56, 0.42, 0.03))
    else:
        hip = mathutils.Vector((side_sign * 0.22, -0.45, 0.16))
        knee = mathutils.Vector((side_sign * 0.48, -0.38, 0.09))
        ankle = mathutils.Vector((side_sign * 0.56, -0.56, 0.03))

    N_LEG_RINGS = 14
    N_LEG_THETA = 8
    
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
            
        radius = 0.062 * (1.0 - 0.42 * u)
        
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
        
    # Zygodactyl toes
    foot_center = ankle + mathutils.Vector((side_sign * 0.02, -0.01, -0.01))
    toe_configs = [
        (math.pi * 0.2, 0.12, 2 if is_front else 3),
        (-math.pi * 0.7, 0.11, 3 if is_front else 2),
    ]
    
    for base_angle, toe_len, count in toe_configs:
        for t_idx in range(count):
            spread = (t_idx - (count - 1) / 2.0) * 0.28
            ang = base_angle + spread
            
            toe_vec = mathutils.Vector((
                math.cos(ang) * side_sign,
                math.sin(ang),
                -0.12
            )).normalized()
            
            toe_start = foot_center
            toe_mid = foot_center + toe_vec * (toe_len * 0.6)
            toe_tip = foot_center + toe_vec * toe_len
            toe_tip.z = 0.004
            
            t_r1, t_r2 = [], []
            rad1, rad2 = 0.018, 0.010
            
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

# Smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

mesh.update()

# ---------------------------------------------------------
# Subsurf & Bumpy Leathery Skin Modifiers
# ---------------------------------------------------------
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

disp_mod = obj.modifiers.new(name="SkinBumps", type='DISPLACE')
skin_tex = bpy.data.textures.new("SkinVoronoi", type='VORONOI')
skin_tex.noise_scale = 0.02
skin_tex.distance_metric = 'DISTANCE'
disp_mod.texture = skin_tex
disp_mod.strength = 0.008
