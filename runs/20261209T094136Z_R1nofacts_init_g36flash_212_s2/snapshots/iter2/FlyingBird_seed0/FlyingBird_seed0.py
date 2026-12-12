import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# SCENE INITIALIZATION
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.curves]:
    for item in collection:
        collection.remove(item)

# ---------------------------------------------------------
# MATERIALS SETUP
# ---------------------------------------------------------
def create_material(name, color, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_head       = create_material("WhiteHead",     (0.93, 0.93, 0.91, 1.0), roughness=0.7)
mat_chest      = create_material("WhiteChest",    (0.85, 0.85, 0.82, 1.0), roughness=0.8)
mat_dark_brown = create_material("DarkBrown",     (0.12, 0.07, 0.04, 1.0), roughness=0.6)
mat_red_brown  = create_material("ReddishBrown",  (0.22, 0.09, 0.04, 1.0), roughness=0.6)
mat_wing_tip   = create_material("WingTipDark",   (0.04, 0.04, 0.04, 1.0), roughness=0.5)
mat_beak       = create_material("BeakYellow",    (0.88, 0.58, 0.05, 1.0), roughness=0.3)
mat_beak_tip   = create_material("BeakTipDark",   (0.08, 0.07, 0.06, 1.0), roughness=0.4)
mat_eye        = create_material("EyeBlack",      (0.01, 0.01, 0.01, 1.0), roughness=0.1)

# ---------------------------------------------------------
# PROCEDURAL FEATHER GENERATOR
# ---------------------------------------------------------
def create_feather(name, length, width, camber=0.035, notch_start=0.0, notch_depth=0.0, mat=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    steps = 12
    v_top, v_bot, v_left, v_right = [], [], [], []
    rachis_r = min(0.01, width * 0.08)

    for i in range(steps + 1):
        t = i / steps
        y = t * length

        if t < 0.08:
            w = width * (t / 0.08) * 0.3
        elif notch_start > 0 and t > notch_start:
            fn = (t - notch_start) / (1.0 - notch_start)
            w_factor = 1.0 - fn * notch_depth
            w = width * math.sin(t * math.pi * 0.85) * max(0.15, w_factor)
        else:
            w = width * math.sin(math.pow(t, 0.75) * math.pi * 0.9)

        z_c = math.sin(t * math.pi) * camber * length
        r_c = rachis_r * (1.0 - t * 0.65)

        vt = bm.verts.new((0, y, z_c + r_c))
        vb = bm.verts.new((0, y, z_c - r_c))
        vl = bm.verts.new((-w, y, z_c - 0.15 * w))
        vr = bm.verts.new((w, y, z_c - 0.15 * w))

        v_top.append(vt)
        v_bot.append(vb)
        v_left.append(vl)
        v_right.append(vr)

    for i in range(steps):
        bm.faces.new([v_left[i], v_left[i+1], v_top[i+1], v_top[i]])
        bm.faces.new([v_top[i], v_top[i+1], v_right[i+1], v_right[i]])
        bm.faces.new([v_bot[i], v_bot[i+1], v_left[i+1], v_left[i]])
        bm.faces.new([v_right[i], v_right[i+1], v_bot[i+1], v_bot[i]])

    bm.faces.new([v_left[0], v_top[0], v_right[0], v_bot[0]])
    bm.faces.new([v_left[-1], v_bot[-1], v_right[-1], v_top[-1]])

    bm.to_mesh(mesh)
    bm.free()

    if mat:
        obj.data.materials.append(mat)
    
    bpy.context.collection.objects.link(obj)
    return obj

# ---------------------------------------------------------
# STREAMLINED RAPTOR BODY GEOMETRY
# ---------------------------------------------------------
def create_body():
    mesh = bpy.data.meshes.new("BirdBody")
    obj = bpy.data.objects.new("BirdBody", mesh)
    bm = bmesh.new()

    # Streamlined aerodynamic profile: smooth, continuous taper from chest to tail
    # Parametric rings: (y, cz, rx, rzt, rzb, ptype)
    profiles = [
        ( 0.45,  0.05, 0.065, 0.065, 0.060, 'head'),
        ( 0.34,  0.05, 0.085, 0.080, 0.075, 'head'),
        ( 0.22,  0.03, 0.105, 0.085, 0.085, 'head'),
        ( 0.08,  0.01, 0.150, 0.130, 0.135, 'body'),  # Sleek chest
        (-0.08,  0.00, 0.140, 0.120, 0.125, 'body'),  # Mid-torso
        (-0.24, -0.01, 0.110, 0.090, 0.095, 'body'),  # Abdomen
        (-0.38, -0.01, 0.070, 0.060, 0.060, 'body'),  # Tail base / rump
        (-0.48,  0.00, 0.040, 0.035, 0.035, 'body'),  # Tapered tail root
    ]

    ring_verts = []
    num_pts = 14

    for y, cz, rx, rzt, rzb, ptype in profiles:
        ring = []
        for i in range(num_pts):
            angle = i * (2 * math.pi / num_pts)
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x = rx * cos_a
            rz = rzt if sin_a >= 0 else rzb
            z = cz + rz * sin_a

            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append((ring, ptype, cz))

    for r in range(len(ring_verts) - 1):
        r1 = ring_verts[r][0]
        r2 = ring_verts[r+1][0]
        ptype = ring_verts[r][1]
        cz = ring_verts[r][2]

        for i in range(num_pts):
            ni = (i + 1) % num_pts
            face = bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])

            if ptype == 'head':
                face.material_index = 0
            else:
                avg_z = sum(v.co.z for v in face.verts) / 4.0
                if avg_z < cz - 0.01:
                    face.material_index = 1
                else:
                    face.material_index = 2

    bm.faces.new(reversed(ring_verts[-1][0]))

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_head)
    obj.data.materials.append(mat_chest)
    obj.data.materials.append(mat_dark_brown)

    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2

    return obj

# ---------------------------------------------------------
# THICK HOOKED RAPTOR BEAK
# ---------------------------------------------------------
def create_beak():
    mesh = bpy.data.meshes.new("RaptorBeak")
    obj = bpy.data.objects.new("RaptorBeak", mesh)
    bm = bmesh.new()

    nodes = [
        (0.42,  0.11,  0.01,  0.045, 0),
        (0.48,  0.10,  0.01,  0.040, 0),
        (0.53,  0.07, -0.01,  0.032, 0),
        (0.56,  0.02, -0.04,  0.022, 1),
        (0.54, -0.05, -0.07,  0.008, 1),
    ]

    rings = []
    for y, zt, zb, wx, mat_idx in nodes:
        zc = (zt + zb) * 0.5
        hr = (zt - zb) * 0.5
        v_top = bm.verts.new((0.0, y, zt))
        v_ur  = bm.verts.new((wx, y, zc + hr * 0.3))
        v_lr  = bm.verts.new((wx * 0.8, y, zc - hr * 0.6))
        v_bot = bm.verts.new((0.0, y, zb))
        v_ll  = bm.verts.new((-wx * 0.8, y, zc - hr * 0.6))
        v_ul  = bm.verts.new((-wx, y, zc + hr * 0.3))
        rings.append(([v_top, v_ur, v_lr, v_bot, v_ll, v_ul], mat_idx))

    for i in range(len(rings) - 1):
        r1, _ = rings[i]
        r2, mat2 = rings[i+1]
        for j in range(6):
            nj = (j + 1) % 6
            f = bm.faces.new([r1[j], r1[nj], r2[nj], r2[j]])
            f.material_index = mat2

    bm.faces.new(reversed(rings[-1][0]))
    bm.faces.new(rings[0][0])

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_beak)
    obj.data.materials.append(mat_beak_tip)

    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    return obj

# ---------------------------------------------------------
# EYES
# ---------------------------------------------------------
def create_eyes():
    eyes = []
    for side in [-1, 1]:
        mesh = bpy.data.meshes.new(f"Eye_{side}")
        obj = bpy.data.objects.new(f"Eye_{side}", mesh)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=0.024)
        bm.to_mesh(mesh)
        bm.free()
        obj.location = (side * 0.075, 0.37, 0.08)
        obj.data.materials.append(mat_eye)
        bpy.context.collection.objects.link(obj)
        eyes.append(obj)
    return eyes

# ---------------------------------------------------------
# BROAD FANNED RAPTOR TAIL ASSEMBLY (RECTRICES)
# ---------------------------------------------------------
def create_tail():
    tail_objs = []
    num_feathers = 14
    base_y = -0.42
    base_z = -0.01

    # Main Tail Rectrices (Broad Fanned Array extending backwards)
    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        angle_deg = -52.0 + t * 104.0
        rad = math.radians(angle_deg)

        center_factor = math.cos(rad * 0.75)
        length = 0.58 + 0.12 * center_factor
        width = 0.13 + 0.01 * center_factor

        pos_x = math.sin(rad) * 0.06
        pos_y = base_y - math.cos(rad) * 0.05
        pos_z = base_z + 0.015 * (1.0 - math.cos(rad * 0.8))

        # Rotate feather so local +Y extends BACKWARDS (-Y global) into a fanned tail
        rot_yaw = math.pi + rad
        rot_pitch = math.radians(3 - 2 * center_factor)
        rot_roll = math.radians(-angle_deg * 0.05)

        mat = mat_dark_brown if (i % 2 == 0) else mat_red_brown

        f_obj = create_feather(f"TailFeather_{i}", length, width, camber=0.025, mat=mat)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
        tail_objs.append(f_obj)

    # Upper Tail Coverts (Layered over the base of rectrices)
    for i in range(10):
        t = i / 9.0
        angle_deg = -38.0 + t * 76.0
        rad = math.radians(angle_deg)
        length = 0.32 + 0.06 * math.cos(rad)
        width = 0.10

        pos_x = math.sin(rad) * 0.05
        pos_y = base_y + 0.06 - math.cos(rad) * 0.04
        pos_z = base_z + 0.025

        rot_yaw = math.pi + rad
        rot_pitch = math.radians(2)

        f_obj = create_feather(f"UpperTailCovert_{i}", length, width, camber=0.02, mat=mat_red_brown)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (rot_pitch, 0, rot_yaw)
        tail_objs.append(f_obj)

    # Lower Tail Coverts (Ventral side of tail base)
    for i in range(8):
        t = i / 7.0
        angle_deg = -30.0 + t * 60.0
        rad = math.radians(angle_deg)
        length = 0.26 + 0.04 * math.cos(rad)
        width = 0.09

        pos_x = math.sin(rad) * 0.04
        pos_y = base_y + 0.06 - math.cos(rad) * 0.04
        pos_z = base_z - 0.02

        rot_yaw = math.pi + rad
        rot_pitch = math.radians(4)

        f_obj = create_feather(f"UnderTailCovert_{i}", length, width, camber=-0.015, mat=mat_chest)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (rot_pitch, 0, rot_yaw)
        tail_objs.append(f_obj)

    return tail_objs

# ---------------------------------------------------------
# CURVED NATURAL WING ARM CORE
# ---------------------------------------------------------
def create_wing_arm_core():
    mesh = bpy.data.meshes.new("WingArmCore")
    obj = bpy.data.objects.new("WingArmCore", mesh)
    bm = bmesh.new()

    sections = [
        (0.15,  0.00,  0.01, 0.22, 0.11),
        (0.45,  0.06,  0.02, 0.19, 0.09),
        (0.85,  0.11,  0.03, 0.15, 0.07),
        (1.25,  0.13,  0.04, 0.11, 0.05),
        (1.65,  0.04,  0.03, 0.07, 0.035),
        (2.10, -0.12,  0.01, 0.04, 0.02),
    ]

    ring_verts = []
    for x, y, z, wy, wz in sections:
        v_top = bm.verts.new((x, y + wy * 0.3, z + wz * 0.5))
        v_lead = bm.verts.new((x, y + wy * 0.7, z))
        v_bot = bm.verts.new((x, y + wy * 0.3, z - wz * 0.5))
        v_trail = bm.verts.new((x, y - wy * 0.5, z))
        ring_verts.append([v_top, v_lead, v_bot, v_trail])

    for r in range(len(ring_verts) - 1):
        r1 = ring_verts[r]
        r2 = ring_verts[r+1]
        for i in range(4):
            ni = (i + 1) % 4
            f = bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            if i in [0, 1]:
                f.material_index = 0
            else:
                f.material_index = 1 if r < 3 else 0

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_dark_brown)
    obj.data.materials.append(mat_chest)

    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    return obj

# ---------------------------------------------------------
# RIGHT WING FEATHERS GENERATION
# ---------------------------------------------------------
def generate_right_wing_feathers():
    feather_objs = []

    # 1. PRIMARIES (10 Feathers)
    for i in range(10):
        t = i / 9.0
        px = 1.20 + t * 0.95
        py = 0.12 - math.pow(t, 1.3) * 0.28
        pz = 0.04 - t * 0.03

        length = 0.50 + 0.35 * math.sin(math.pow(t, 0.7) * math.pi * 0.85)
        width = 0.11 + 0.015 * math.sin(t * math.pi)

        yaw_deg = -92.0 + math.pow(t, 0.85) * 52.0
        yaw = math.radians(yaw_deg)
        pitch = math.radians(-2 + t * 3)
        roll = math.radians(-3 - t * 6)

        is_slotted = (i >= 4)
        notch_depth = 0.45 if is_slotted else 0.0
        notch_start = 0.48 if is_slotted else 0.0

        mat = mat_wing_tip if i >= 4 else mat_dark_brown

        f_obj = create_feather(f"Primary_{i}", length, width, camber=0.035,
                               notch_start=notch_start, notch_depth=notch_depth, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 2. SECONDARIES (14 Feathers)
    for i in range(14):
        t = i / 13.0
        px = 0.18 + t * 1.02
        py = 0.02 + t * 0.10
        pz = 0.01 + t * 0.03

        length = 0.45 + 0.06 * math.sin(t * math.pi)
        width = 0.12

        yaw = math.radians(-94 + t * 4)
        pitch = math.radians(-2)
        roll = math.radians(-3)

        mat = mat_red_brown if i < 6 else mat_dark_brown

        f_obj = create_feather(f"Secondary_{i}", length, width, camber=0.03, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 3. UPPER COVERTS
    for i in range(18):
        t = i / 17.0
        px = 0.20 + t * 1.85
        if t < 0.55:
            py = 0.03 + (t / 0.55) * 0.11 + 0.06
        else:
            fn = (t - 0.55) / 0.45
            py = 0.14 - math.pow(fn, 1.3) * 0.28 + 0.06
        pz = 0.04 + t * 0.01

        length = 0.24 + 0.12 * (1.0 - 0.3 * t)
        width = 0.085

        yaw = math.radians(-92 + t * 45)
        pitch = math.radians(-1)
        roll = math.radians(-4)

        mat = mat_red_brown if t < 0.5 else mat_dark_brown

        f_obj = create_feather(f"GreaterCovert_{i}", length, width, camber=0.02, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    for i in range(15):
        t = i / 14.0
        px = 0.20 + t * 1.60
        if t < 0.6:
            py = 0.03 + (t / 0.6) * 0.11 + 0.11
        else:
            fn = (t - 0.6) / 0.4
            py = 0.14 - math.pow(fn, 1.3) * 0.24 + 0.11
        pz = 0.05

        length = 0.16 + 0.06 * (1.0 - 0.3 * t)
        width = 0.075

        yaw = math.radians(-90 + t * 38)
        pitch = math.radians(0)
        roll = math.radians(-3)

        f_obj = create_feather(f"MedianCovert_{i}", length, width, camber=0.015, mat=mat_red_brown)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 4. UNDERWING COVERTS
    for i in range(16):
        t = i / 15.0
        px = 0.20 + t * 1.80
        if t < 0.55:
            py = 0.03 + (t / 0.55) * 0.11 + 0.05
        else:
            fn = (t - 0.55) / 0.45
            py = 0.14 - math.pow(fn, 1.3) * 0.28 + 0.05
        pz = 0.00 - t * 0.01

        length = 0.22 + 0.10 * (1.0 - 0.3 * t)
        width = 0.08

        yaw = math.radians(-92 + t * 45)
        pitch = math.radians(-4)
        roll = math.radians(4)

        if px < 0.85:
            mat = mat_chest
        elif px < 1.55:
            mat = mat_red_brown
        else:
            mat = mat_wing_tip

        f_obj = create_feather(f"UnderCovert_{i}", length, width, camber=-0.015, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    return feather_objs

# ---------------------------------------------------------
# ASSEMBLY & MIRRORING
# ---------------------------------------------------------
def build_soaring_bird():
    body = create_body()
    beak = create_beak()
    eyes = create_eyes()
    tail = create_tail()
    wing_core_r = create_wing_arm_core()
    wing_feathers_r = generate_right_wing_feathers()

    # Join Right Wing
    all_right_wing = [wing_core_r] + wing_feathers_r
    bpy.ops.object.select_all(action='DESELECT')
    for o in all_right_wing:
        o.select_set(True)
    bpy.context.view_layer.objects.active = wing_core_r
    bpy.ops.object.join()
    right_wing = wing_core_r
    right_wing.name = "Wing_R"

    # Mirror Wing to Left side
    mirror_mod = right_wing.modifiers.new(name="MirrorWing", type='MIRROR')
    mirror_mod.use_axis[0] = True
    bpy.ops.object.select_all(action='DESELECT')
    right_wing.select_set(True)
    bpy.context.view_layer.objects.active = right_wing
    bpy.ops.object.modifier_apply(modifier="MirrorWing")

    # Join Tail
    bpy.ops.object.select_all(action='DESELECT')
    for o in tail:
        o.select_set(True)
    bpy.context.view_layer.objects.active = tail[0]
    bpy.ops.object.join()
    tail_obj = tail[0]
    tail_obj.name = "Tail"

    # Join Entire Bird Assembly into one Final Object
    all_parts = [body, beak, right_wing, tail_obj] + eyes
    bpy.ops.object.select_all(action='DESELECT')
    for o in all_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    final_bird = body
    final_bird.name = "SoaringRaptor"
    final_bird.location = (0, 0, 0)
    
    # Smooth Shading for final mesh
    bpy.ops.object.select_all(action='DESELECT')
    final_bird.select_set(True)
    bpy.context.view_layer.objects.active = final_bird
    bpy.ops.object.shade_smooth()

    return final_bird

# Execute build
soaring_bird = build_soaring_bird()
