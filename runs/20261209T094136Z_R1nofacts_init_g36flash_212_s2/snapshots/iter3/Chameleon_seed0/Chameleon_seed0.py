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
    mathutils.Vector((0.0, 1.35, 0.10)),   # Snout tip
    mathutils.Vector((0.0, 1.15, 0.18)),   # Snout base
    mathutils.Vector((0.0, 0.85, 0.26)),   # Casque / Head rear
    mathutils.Vector((0.0, 0.65, 0.22)),   # Neck
    mathutils.Vector((0.0, 0.25, 0.25)),   # Mid Torso
    mathutils.Vector((0.0, -0.25, 0.22)),  # Lower Torso
    mathutils.Vector((0.0, -0.70, 0.18)),  # Pelvis
    mathutils.Vector((0.05, -1.20, 0.14)), # Tail base
    mathutils.Vector((0.20, -1.80, 0.10)), # Tail curve right
    mathutils.Vector((0.05, -2.40, 0.07)), # Tail curve left
    mathutils.Vector((-0.20, -2.95, 0.04)),# Tail tip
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
    if u < 0.10:
        t = u / 0.10
        w = 0.05 + 0.14 * t
        h = 0.05 + 0.12 * t
        r = 0.01 * t
    elif u < 0.20:
        t = (u - 0.10) / 0.10
        w = 0.19 + 0.06 * t
        h = 0.17 + 0.11 * t
        r = 0.01 + 0.07 * math.sin(t * math.pi)
    elif u < 0.28:
        t = (u - 0.20) / 0.08
        w = 0.25 + 0.08 * t
        h = 0.28 - 0.04 * t
        r = 0.04 - 0.01 * t
    elif u < 0.55:
        t = (u - 0.28) / 0.27
        w = 0.33 + 0.17 * math.sin(t * math.pi)  # Wide compressed torso
        h = 0.24 + 0.08 * math.sin(t * math.pi)
        r = 0.03 + 0.025 * math.sin(t * math.pi) # Subtle spinal ridge
    elif u < 0.68:
        t = (u - 0.55) / 0.13
        w = 0.33 * (1.0 - 0.45 * t)
        h = 0.24 * (1.0 - 0.45 * t)
        r = 0.03 * (1.0 - t)
    else:
        t = (u - 0.68) / 0.32
        w = 0.18 * ((1.0 - t) ** 1.4) + 0.01
        h = 0.13 * ((1.0 - t) ** 1.4) + 0.01
        r = 0.0
    return w, h, r

# ---------------------------------------------------------
# Mesh Generation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ChameleonMesh")
obj = bpy.data.objects.new("Chameleon", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_U = 64
N_THETA = 20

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
        
        ridge_factor = math.exp(-(d_theta**2) / 0.15)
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

# Add Dorsal Ridge Scale Crests
top_j = N_THETA // 4
for i in range(10, 42, 2):
    u = i / (N_U - 1)
    w, h, r = get_dimensions(u)
    if r > 0.015:
        pos, tangent = get_spline_point(control_pts, u)
        up = mathutils.Vector((0, 0, 1))
        binormal = tangent.cross(up)
        if binormal.length < 0.001:
            binormal = mathutils.Vector((1, 0, 0))
        else:
            binormal.normalize()
        norm_dir = binormal.cross(tangent).normalized()

        top_v = rings_verts[i][top_j]
        top_co = top_v.co

        # Base center sunk well inside the main torso mesh along -norm_dir
        p_center = top_co - norm_dir * 0.020

        # Local base vertices relative to p_center using binormal and tangent
        s1 = bm.verts.new(p_center + binormal * 0.008 - tangent * 0.012)
        s2 = bm.verts.new(p_center - binormal * 0.008 - tangent * 0.012)
        s3 = bm.verts.new(p_center + tangent * 0.012)

        # Tip vertex extending above top_co along norm_dir
        tip_pos = top_co + norm_dir * (0.015 + 0.025 * (r / 0.03))
        tip = bm.verts.new(tip_pos)

        bm.faces.new((s1, s2, tip))
        bm.faces.new((s2, s3, tip))
        bm.faces.new((s3, s1, tip))
        bm.faces.new((s1, s3, s2))

# ---------------------------------------------------------
# Limbs & Zygodactyl Feet
# ---------------------------------------------------------
def build_leg(bm, side_sign, is_front):
    if is_front:
        hip = mathutils.Vector((side_sign * 0.22, 0.65, 0.20))
        knee = mathutils.Vector((side_sign * 0.48, 0.72, 0.12))
        ankle = mathutils.Vector((side_sign * 0.58, 0.55, 0.04))
    else:
        hip = mathutils.Vector((side_sign * 0.22, -0.42, 0.18))
        knee = mathutils.Vector((side_sign * 0.50, -0.32, 0.10))
        ankle = mathutils.Vector((side_sign * 0.58, -0.52, 0.04))

    N_LEG_RINGS = 12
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
            
        radius = 0.065 * (1.0 - 0.45 * u)
        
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
        
    # Feet toes
    foot_center = ankle + mathutils.Vector((side_sign * 0.02, -0.02, -0.02))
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
            toe_tip.z = 0.005
            
            t_r1, t_r2 = [], []
            rad1, rad2 = 0.020, 0.012
            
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
# Eye Turrets & Eyes
# ---------------------------------------------------------
eye_faces = []

def create_eye_turret(bm, side_sign):
    center = mathutils.Vector((side_sign * 0.18, 1.05, 0.24))
    direction = mathutils.Vector((side_sign * 0.8, 0.25, 0.2)).normalized()
    
    up = mathutils.Vector((0, 0, 1))
    side = direction.cross(up).normalized()
    up_dir = side.cross(direction).normalized()
    
    N_TURRET = 12
    turret_base, turret_mid = [], []
    r_base, r_mid = 0.10, 0.075
    
    for j in range(N_TURRET):
        th = 2.0 * math.pi * j / N_TURRET
        c, s = math.cos(th), math.sin(th)
        offset_base = (c * side + s * up_dir) * r_base
        offset_mid = (c * side + s * up_dir) * r_mid + direction * 0.05
        
        turret_base.append(bm.verts.new(center + offset_base))
        turret_mid.append(bm.verts.new(center + offset_mid))
        
    for j in range(N_TURRET):
        jn = (j + 1) % N_TURRET
        bm.faces.new((turret_base[j], turret_base[jn], turret_mid[jn], turret_mid[j]))
        
    eye_center = center + direction * 0.065
    r_eye = 0.055
    
    N_RING_EYE = 6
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
            f = bm.faces.new((grid[i][j], grid[i][jn], grid[i+1][jn], grid[i+1][j]))
            f.material_index = 1
            eye_faces.append(f)

create_eye_turret(bm, -1.0)
create_eye_turret(bm, 1.0)

# Set smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

mesh.update()

# ---------------------------------------------------------
# Modifiers (Subdivision + Bumpy Skin Displacement)
# ---------------------------------------------------------
subsurf_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

disp_mod = obj.modifiers.new(name="SkinBumps", type='DISPLACE')
skin_tex = bpy.data.textures.new("SkinVoronoi", type='VORONOI')
skin_tex.noise_scale = 0.025
skin_tex.distance_metric = 'DISTANCE'
disp_mod.texture = skin_tex
disp_mod.strength = 0.012

# ---------------------------------------------------------
# Procedural Materials (Olive-Green Skin & Yellow-Green Eyes)
# ---------------------------------------------------------
mat_skin = bpy.data.materials.new(name="Chameleon_Skin")
mat_skin.use_nodes = True
nodes_s = mat_skin.node_tree.nodes
links_s = mat_skin.node_tree.links
nodes_s.clear()

out_s = nodes_s.new(type='ShaderNodeOutputMaterial')
bsdf_s = nodes_s.new(type='ShaderNodeBsdfPrincipled')
bsdf_s.inputs['Base Color'].default_value = (0.22, 0.33, 0.08, 1.0)
bsdf_s.inputs['Roughness'].default_value = 0.52

if 'Subsurface Weight' in bsdf_s.inputs:
    bsdf_s.inputs['Subsurface Weight'].default_value = 0.15
    bsdf_s.inputs['Subsurface Radius'].default_value = (0.3, 0.45, 0.1)

noise_node = nodes_s.new(type='ShaderNodeTexNoise')
noise_node.inputs['Scale'].default_value = 32.0
noise_node.inputs['Detail'].default_value = 3.0

ramp_node = nodes_s.new(type='ShaderNodeValToRGB')
ramp_node.color_ramp.elements[0].position = 0.48
ramp_node.color_ramp.elements[0].color = (0.06, 0.09, 0.03, 1.0) # Dark speckles
ramp_node.color_ramp.elements[1].position = 0.58
ramp_node.color_ramp.elements[1].color = (0.24, 0.35, 0.08, 1.0) # Olive base

links_s.new(noise_node.outputs['Factor'], ramp_node.inputs['Factor'] if 'Factor' in ramp_node.inputs else ramp_node.inputs[0])
links_s.new(ramp_node.outputs['Color'], bsdf_s.inputs['Base Color'])
links_s.new(bsdf_s.outputs['BSDF'], out_s.inputs['Surface'])

mat_eye = bpy.data.materials.new(name="Chameleon_Eye")
mat_eye.use_nodes = True
nodes_e = mat_eye.node_tree.nodes
links_e = mat_eye.node_tree.links
nodes_e.clear()

out_e = nodes_e.new(type='ShaderNodeOutputMaterial')
bsdf_e = nodes_e.new(type='ShaderNodeBsdfPrincipled')
bsdf_e.inputs['Base Color'].default_value = (0.58, 0.78, 0.10, 1.0) # Yellow-Green
bsdf_e.inputs['Roughness'].default_value = 0.12
links_e.new(bsdf_e.outputs['BSDF'], out_e.inputs['Surface'])

obj.data.materials.append(mat_skin)
obj.data.materials.append(mat_eye)
