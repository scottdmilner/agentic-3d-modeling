import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# 1. Clear Default Scene
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ---------------------------------------------------------
# 2. Setup Materials
# ---------------------------------------------------------
def make_material(name, color, roughness=0.7, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

mat_head            = make_material("Mat_Head", (0.95, 0.95, 0.92, 1.0), roughness=0.85)
mat_beak            = make_material("Mat_Beak", (0.95, 0.62, 0.05, 1.0), roughness=0.3)
mat_eye             = make_material("Mat_Eye", (0.02, 0.02, 0.02, 1.0), roughness=0.1)
mat_body_dark       = make_material("Mat_BodyDark", (0.10, 0.06, 0.04, 1.0), roughness=0.8)
mat_body_white      = make_material("Mat_BodyWhite", (0.88, 0.87, 0.83, 1.0), roughness=0.85)
mat_covert_red      = make_material("Mat_CovertRed", (0.28, 0.11, 0.04, 1.0), roughness=0.75)
mat_feather_dark    = make_material("Mat_FeatherDark", (0.04, 0.03, 0.025, 1.0), roughness=0.7)
mat_feather_redbrown= make_material("Mat_FeatherRedBrown", (0.24, 0.09, 0.035, 1.0), roughness=0.7)

materials = [
    mat_head,             # 0
    mat_beak,             # 1
    mat_eye,              # 2
    mat_body_dark,        # 3
    mat_body_white,       # 4
    mat_covert_red,       # 5
    mat_feather_dark,     # 6
    mat_feather_redbrown  # 7
]

idx_head            = 0
idx_beak            = 1
idx_eye             = 2
idx_body_dark       = 3
idx_body_white      = 4
idx_covert_red      = 5
idx_feather_dark    = 6
idx_feather_redbrown= 7

# ---------------------------------------------------------
# 3. Utility Math Helpers
# ---------------------------------------------------------
def make_transform(loc=(0,0,0), rot_euler=(0,0,0), scale=(1,1,1)):
    T = Matrix.Translation(Vector(loc))
    R = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    S = Matrix.Diagonal(Vector(scale)).to_4x4()
    return T @ R @ S

def get_wing_arm_point(t):
    # Curve defining leading edge spine of the wing from shoulder (0.0) to tip (1.0)
    if t < 0.35:
        u = t / 0.35
        x = 0.16 + u * (0.75 - 0.16)
        y = 0.04 + u * (0.10 - 0.04) + 0.02 * math.sin(u * math.pi)
        z = 0.01 + u * (0.04 - 0.01)
    elif t < 0.70:
        u = (t - 0.35) / 0.35
        x = 0.75 + u * (1.45 - 0.75)
        y = 0.10 + u * (0.05 - 0.10)
        z = 0.04 + u * (0.05 - 0.04)
    else:
        u = (t - 0.70) / 0.30
        x = 1.45 + u * (2.25 - 1.45)
        y = 0.05 + u * (-0.12 - 0.05)
        z = 0.05 + u * (0.02 - 0.05)
    return Vector((x, y, z))

# ---------------------------------------------------------
# 4. Feather Generator Function
# ---------------------------------------------------------
def add_feather_to_bmesh(
    target_bm, 
    transform_matrix, 
    length=0.5, 
    width=0.08, 
    slot_ratio=1.0, 
    curve=0.02, 
    camber=0.01,
    mat_index=0,
    tip_mat_index=None,
    tip_start=0.72
):
    length_steps = 8
    spine_verts = []
    left_verts = []
    right_verts = []
    
    for i in range(length_steps + 1):
        t = i / length_steps
        y = -t * length
        
        # Feather profile envelope
        if t < 0.15:
            w = width * (t / 0.15) * 0.6
        elif t <= slot_ratio:
            rel_t = (t - 0.15) / (slot_ratio - 0.15 + 1e-5)
            w = width * math.sin(rel_t * math.pi * 0.85 + 0.15 * math.pi)
        else:
            rel_t = (t - slot_ratio) / (1.0 - slot_ratio + 1e-5)
            w = width * math.sin(math.pi * 0.85) * (1.0 - 0.75 * rel_t)
            w = max(w, width * 0.08 * (1.0 - rel_t))

        z_bend = - (t ** 2) * curve
        z_camber = - camber * (1.0 - (w / width if width > 0 else 0.0))
        
        p_center = Vector((0, y, z_bend))
        p_left   = Vector((-w, y, z_bend + z_camber))
        p_right  = Vector((w, y, z_bend + z_camber))
        
        vc = target_bm.verts.new(transform_matrix @ p_center)
        vl = target_bm.verts.new(transform_matrix @ p_left)
        vr = target_bm.verts.new(transform_matrix @ p_right)
        
        spine_verts.append(vc)
        left_verts.append(vl)
        right_verts.append(vr)
        
    for i in range(length_steps):
        t_mid = (i + 0.5) / length_steps
        
        m_idx = mat_index
        if tip_mat_index is not None and t_mid >= tip_start:
            m_idx = tip_mat_index
            
        f_l = target_bm.faces.new([spine_verts[i], left_verts[i], left_verts[i+1], spine_verts[i+1]])
        f_l.material_index = m_idx
        
        f_r = target_bm.faces.new([spine_verts[i], spine_verts[i+1], right_verts[i+1], right_verts[i]])
        f_r.material_index = m_idx

# ---------------------------------------------------------
# 5. Body Mesh Construction (Streamlined Torso & Hooked Raptor Head)
# ---------------------------------------------------------
def build_body_mesh(target_bm):
    profiles = [
        # (Y, Z_center, radius_x, radius_z, type)
        (0.68, -0.035, 0.008, 0.014, "beak"),      # Hooked beak tip
        (0.63,  0.010, 0.024, 0.030, "beak"),      # Hooked beak bridge
        (0.57,  0.042, 0.045, 0.045, "beak_base"), # Cere / beak base
        (0.50,  0.065, 0.075, 0.065, "head"),      # Eagle crown / skull
        (0.38,  0.055, 0.095, 0.070, "head"),      # Head base
        (0.24,  0.035, 0.125, 0.080, "neck"),      # Streamlined neck
        (0.08,  0.010, 0.150, 0.095, "chest"),     # Aerodynamic chest (flattened Z)
        (-0.10, -0.005, 0.140, 0.090, "body"),     # Streamlined body
        (-0.26, -0.015, 0.105, 0.075, "body"),     # Rear body
        (-0.42, -0.020, 0.060, 0.045, "tail_base"),# Tail base
    ]
    
    num_ring_verts = 12
    prev_ring = None
    
    for y_pos, z_pos, rx, rz, ptype in profiles:
        ring = []
        for j in range(num_ring_verts):
            ang = j * (2 * math.pi / num_ring_verts)
            vx = math.sin(ang) * rx
            vz = z_pos + math.cos(ang) * rz
            
            if ptype in ["chest", "body"] and math.cos(ang) < 0:
                vz -= 0.02 * abs(math.sin(ang))
                
            v = target_bm.verts.new(Vector((vx, y_pos, vz)))
            ring.append((v, ang, ptype))
            
        if prev_ring is not None:
            for j in range(num_ring_verts):
                j_next = (j + 1) % num_ring_verts
                v1 = prev_ring[j][0]
                v2 = prev_ring[j_next][0]
                v3 = ring[j_next][0]
                v4 = ring[j][0]
                
                f = target_bm.faces.new([v1, v2, v3, v4])
                
                ang_avg = (prev_ring[j][1] + prev_ring[j_next][1]) / 2.0
                cos_a = math.cos(ang_avg)
                
                if ptype in ["beak", "beak_base"] and prev_ring[j][2] in ["beak", "beak_base"]:
                    f.material_index = idx_beak
                elif ptype in ["head", "neck"] and prev_ring[j][2] in ["head", "neck", "beak_base"]:
                    f.material_index = idx_head
                else:
                    if cos_a > 0.1:
                        f.material_index = idx_body_dark
                    else:
                        f.material_index = idx_body_white
                        
        prev_ring = ring

def add_eyes(target_bm):
    for side in [-1, 1]:
        eye_center = Vector((side * 0.068, 0.48, 0.065))
        num_s, num_r, r = 8, 6, 0.018
        sphere_verts = []
        for i in range(num_r + 1):
            lat = (i / num_r - 0.5) * math.pi
            r_lat = r * math.cos(lat)
            z_lat = r * math.sin(lat)
            ring_v = []
            for j in range(num_s):
                lon = j * (2 * math.pi / num_s)
                x = r_lat * math.sin(lon)
                y = r_lat * math.cos(lon)
                v = target_bm.verts.new(eye_center + Vector((x, y, z_lat)))
                ring_v.append(v)
            sphere_verts.append(ring_v)
            
        for i in range(num_r):
            for j in range(num_s):
                j_next = (j + 1) % num_s
                f = target_bm.faces.new([sphere_verts[i][j], sphere_verts[i][j_next], sphere_verts[i+1][j_next], sphere_verts[i+1][j]])
                f.material_index = idx_eye

def add_legs(target_bm):
    for side in [-1, 1]:
        leg_base = Vector((side * 0.05, -0.26, -0.07))
        leg_tip  = Vector((side * 0.035, -0.34, -0.05))
        num_s = 6
        ring1, ring2 = [], []
        for j in range(num_s):
            ang = j * (2 * math.pi / num_s)
            off1 = Vector((0.028 * math.cos(ang), 0, 0.028 * math.sin(ang)))
            off2 = Vector((0.015 * math.cos(ang), 0, 0.015 * math.sin(ang)))
            v1 = target_bm.verts.new(leg_base + off1)
            v2 = target_bm.verts.new(leg_tip + off2)
            ring1.append(v1)
            ring2.append(v2)
            
        for j in range(num_s):
            j_next = (j + 1) % num_s
            f = target_bm.faces.new([ring1[j], ring1[j_next], ring2[j_next], ring2[j]])
            f.material_index = idx_body_white
            
        for t_i in range(3):
            t_ang = (t_i - 1) * 0.4
            t_vec = Vector((side * 0.008 + math.sin(t_ang)*0.012, -0.030, -math.cos(t_ang)*0.008))
            v_t1 = target_bm.verts.new(leg_tip)
            v_t2 = target_bm.verts.new(leg_tip + t_vec)
            v_t3 = target_bm.verts.new(leg_tip + t_vec * 0.5 + Vector((0,0,-0.006)))
            f_claw = target_bm.faces.new([v_t1, v_t3, v_t2])
            f_claw.material_index = idx_beak

def add_tail(target_bm):
    num_tail_feathers = 12
    tail_base = Vector((0.0, -0.42, -0.015))
    
    for i in range(num_tail_feathers):
        t = i / (num_tail_feathers - 1)
        ang_z = math.radians(-22 + t * 44)
        ang_x = math.radians(-4 - (abs(t - 0.5) ** 2) * 8)
        
        z_offset = -0.003 * abs(i - 5.5)
        pos = tail_base + Vector((0, 0, z_offset))
        
        M = make_transform(loc=pos, rot_euler=(ang_x, 0, ang_z))
        length = 0.55 - 0.04 * abs(t - 0.5)
        width = 0.085
        
        add_feather_to_bmesh(
            target_bm, M, length=length, width=width, slot_ratio=0.95, 
            curve=0.015, camber=0.008, mat_index=idx_body_white, 
            tip_mat_index=idx_feather_dark, tip_start=0.85
        )

# ---------------------------------------------------------
# 6. Wing Mesh Construction (Gradual Primary Fanning & Natural Feather Layout)
# ---------------------------------------------------------
def build_wing_arm_mesh(target_bm):
    steps = 16
    ring_verts_prev = None
    
    for i in range(steps + 1):
        t = i / steps
        pos = get_wing_arm_point(t * 0.85)
        r_x = 0.065 * (1.0 - t * 0.65)
        r_z = 0.030 * (1.0 - t * 0.55)
        
        num_ring = 8
        ring_verts = []
        for j in range(num_ring):
            angle = j * (2 * math.pi / num_ring)
            if math.cos(angle) < 0:
                y_off = math.cos(angle) * r_x * 1.5
            else:
                y_off = math.cos(angle) * r_x
            z_off = math.sin(angle) * r_z
            
            p = pos + Vector((0, y_off, z_off))
            v = target_bm.verts.new(p)
            ring_verts.append(v)
            
        if ring_verts_prev:
            for j in range(num_ring):
                j_next = (j + 1) % num_ring
                v1 = ring_verts_prev[j]
                v2 = ring_verts_prev[j_next]
                v3 = ring_verts[j_next]
                v4 = ring_verts[j]
                f = target_bm.faces.new([v1, v2, v3, v4])
                if j in [0, 1, 7]:
                    f.material_index = idx_covert_red
                else:
                    f.material_index = idx_body_white
                    
        ring_verts_prev = ring_verts

def add_wing_coverts(target_bm):
    # Greater Coverts
    num_gc = 15
    for i in range(num_gc):
        t = i / (num_gc - 1)
        s_t = 0.04 + t * 0.68
        pos = get_wing_arm_point(s_t) + Vector((0, -0.018, 0.012))
        ang_z = math.radians(-3 - t * 25)
        ang_x = math.radians(-1 + t * 2)
        
        M = make_transform(loc=pos, rot_euler=(ang_x, 0, ang_z))
        length = 0.25 - 0.04 * t
        width = 0.062
        
        mat_top = idx_covert_red if s_t < 0.45 else idx_feather_dark
        
        add_feather_to_bmesh(
            target_bm, M, length=length, width=width, slot_ratio=0.95, 
            curve=0.014, camber=0.01, mat_index=mat_top
        )

    # Median Coverts
    num_mc = 15
    for i in range(num_mc):
        t = i / (num_mc - 1)
        s_t = 0.03 + t * 0.66
        pos = get_wing_arm_point(s_t) + Vector((0, -0.008, 0.018))
        ang_z = math.radians(-2 - t * 18)
        
        M = make_transform(loc=pos, rot_euler=(0, 0, ang_z))
        length = 0.15 - 0.02 * t
        width = 0.052
        
        add_feather_to_bmesh(
            target_bm, M, length=length, width=width, slot_ratio=0.95, 
            curve=0.01, camber=0.008, mat_index=idx_covert_red
        )

    # Primary Coverts
    num_pc = 10
    for i in range(num_pc):
        t = i / (num_pc - 1)
        s_t = 0.68 + t * 0.26
        pos = get_wing_arm_point(s_t) + Vector((0, -0.012, 0.015))
        ang_z = math.radians(-20 - (t ** 1.2) * 55)
        
        M = make_transform(loc=pos, rot_euler=(0.02, 0, ang_z))
        length = 0.22 - 0.04 * t
        width = 0.048
        
        add_feather_to_bmesh(
            target_bm, M, length=length, width=width, slot_ratio=0.90, 
            curve=0.014, camber=0.008, mat_index=idx_feather_dark
        )

# ---------------------------------------------------------
# 7. Main Assembly Script Execution
# ---------------------------------------------------------
# A. Build Body Mesh
body_mesh = bpy.data.meshes.new("Bird_Body_Mesh")
body_obj = bpy.data.objects.new("Bird_In_Flight", body_mesh)
bpy.context.scene.collection.objects.link(body_obj)

bm_body = bmesh.new()
build_body_mesh(bm_body)
add_eyes(bm_body)
add_legs(bm_body)
add_tail(bm_body)
bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)
bm_body.to_mesh(body_mesh)
bm_body.free()

for mat in materials:
    body_obj.data.materials.append(mat)

# B. Build Right Wing Mesh
wing_mesh = bpy.data.meshes.new("Bird_Wing_Mesh")
wing_obj = bpy.data.objects.new("Bird_Wing", wing_mesh)
bpy.context.scene.collection.objects.link(wing_obj)

bm_wing = bmesh.new()
build_wing_arm_mesh(bm_wing)

# Wing Secondaries (15 feathers seamlessly placed along forearm)
num_secondaries = 15
for i in range(num_secondaries):
    t = i / (num_secondaries - 1)
    s_t = 0.04 + t * 0.61
    pos = get_wing_arm_point(s_t)
    
    angle_z = math.radians(-3 - t * 11)
    angle_x = math.radians(-2 + t * 3.5)
    
    M = make_transform(loc=pos, rot_euler=(angle_x, 0, angle_z))
    length = 0.46 - 0.05 * (t ** 1.3)
    width = 0.088 - 0.010 * t
    
    mat_top = idx_covert_red if s_t < 0.35 else idx_feather_redbrown
    
    add_feather_to_bmesh(
        bm_wing, M, length=length, width=width, slot_ratio=0.92, 
        curve=0.018, camber=0.012, mat_index=mat_top,
        tip_mat_index=idx_feather_dark, tip_start=0.78
    )

# Wing Primaries (12 feathers smoothly fanning out toward outer wingtip with natural slots)
num_primaries = 12
for i in range(num_primaries):
    t = i / (num_primaries - 1)
    s_t = 0.65 + t * 0.31
    pos = get_wing_arm_point(s_t)
    
    # Smooth continuous curve for rotation, length, width, and slotted tip ratio
    ang_z = math.radians(-12 - (t ** 1.3) * 76)
    ang_x = math.radians(1.5 + math.sin(t * math.pi) * 3.5 - t * 4.0)
    
    length = 0.44 + 0.24 * math.sin(t * math.pi * 0.75 + 0.15)
    width = 0.082 - 0.022 * (t ** 0.8)
    slot_ratio = 0.92 - 0.45 * (t ** 1.5)
    
    mat_top = idx_feather_redbrown if t < 0.25 else idx_feather_dark
    
    M = make_transform(loc=pos, rot_euler=(ang_x, 0, ang_z))
    
    add_feather_to_bmesh(
        bm_wing, M, length=length, width=width, slot_ratio=slot_ratio, 
        curve=0.022, camber=0.010, mat_index=mat_top
    )

add_wing_coverts(bm_wing)

bmesh.ops.recalc_face_normals(bm_wing, faces=bm_wing.faces)
bm_wing.to_mesh(wing_mesh)
bm_wing.free()

for mat in materials:
    wing_obj.data.materials.append(mat)

# Mirror Wing Object across X Axis
mirror_mod = wing_obj.modifiers.new(name="Mirror", type='MIRROR')
mirror_mod.use_axis[0] = True

bpy.context.view_layer.objects.active = wing_obj
wing_obj.select_set(True)
bpy.ops.object.modifier_apply(modifier="Mirror")

# Join Wing and Body into final single object
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
wing_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
bpy.ops.object.join()

# Add Solidify modifier to give feathers realistic volumetric depth
solid_mod = body_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.003
bpy.ops.object.modifier_apply(modifier="Solidify")

# Smooth Shading
for poly in body_obj.data.polygons:
    poly.use_smooth = True

body_obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = body_obj
body_obj.select_set(True)
