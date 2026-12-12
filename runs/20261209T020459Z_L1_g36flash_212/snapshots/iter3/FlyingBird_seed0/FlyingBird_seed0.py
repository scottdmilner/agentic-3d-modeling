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
mat_beak       = create_material("BeakYellow",    (0.85, 0.55, 0.05, 1.0), roughness=0.3)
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
    rachis_r = min(0.012, width * 0.08)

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
# BIRD BODY GEOMETRY
# ---------------------------------------------------------
def create_body():
    mesh = bpy.data.meshes.new("BirdBody")
    obj = bpy.data.objects.new("BirdBody", mesh)
    bm = bmesh.new()

    profiles = [
        ( 0.95,  0.06, 0.05, 0.05, 0.04, 'head'),
        ( 0.82,  0.08, 0.11, 0.10, 0.09, 'head'),
        ( 0.65,  0.06, 0.14, 0.12, 0.13, 'head'),
        ( 0.40,  0.02, 0.22, 0.16, 0.24, 'body'),
        ( 0.10, -0.02, 0.25, 0.18, 0.27, 'body'),
        (-0.25, -0.04, 0.22, 0.16, 0.22, 'body'),
        (-0.60, -0.03, 0.16, 0.12, 0.15, 'body'),
        (-0.80, -0.01, 0.09, 0.07, 0.08, 'body'),
    ]

    ring_verts = []
    num_pts = 12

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
                if avg_z < cz - 0.02:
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
# HOOKED RAPTOR BEAK
# ---------------------------------------------------------
def create_beak():
    mesh = bpy.data.meshes.new("RaptorBeak")
    obj = bpy.data.objects.new("RaptorBeak", mesh)
    bm = bmesh.new()

    v0 = bm.verts.new((0.0, 0.95, 0.10))
    v1 = bm.verts.new((-0.045, 0.95, 0.05))
    v2 = bm.verts.new((0.045, 0.95, 0.05))
    v3 = bm.verts.new((0.0, 0.95, 0.02))

    v4 = bm.verts.new((0.0, 1.12, 0.06))
    v5 = bm.verts.new((-0.03, 1.10, 0.03))
    v6 = bm.verts.new((0.03, 1.10, 0.03))
    v7 = bm.verts.new((0.0, 1.10, 0.01))

    v8 = bm.verts.new((0.0, 1.22, -0.06))
    v9 = bm.verts.new((0.0, 1.18, -0.03))

    f1 = bm.faces.new([v0, v1, v5, v4])
    f2 = bm.faces.new([v0, v4, v6, v2])
    f3 = bm.faces.new([v1, v3, v7, v5])
    f4 = bm.faces.new([v2, v6, v7, v3])

    f5 = bm.faces.new([v4, v5, v8])
    f6 = bm.faces.new([v4, v8, v6])
    f7 = bm.faces.new([v5, v7, v9, v8])
    f8 = bm.faces.new([v6, v8, v9, v7])

    bm.faces.new([v0, v2, v3, v1])

    for f in [f1, f2, f3, f4]:
        f.material_index = 0
    for f in [f5, f6, f7, f8]:
        f.material_index = 1

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_beak)
    obj.data.materials.append(mat_beak_tip)

    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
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
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=0.025)
        bm.to_mesh(mesh)
        bm.free()
        obj.location = (side * 0.09, 0.83, 0.09)
        obj.data.materials.append(mat_eye)
        bpy.context.collection.objects.link(obj)
        eyes.append(obj)
    return eyes

# ---------------------------------------------------------
# TAIL ASSEMBLY (Fanned Raptor Tail)
# ---------------------------------------------------------
def create_tail():
    tail_objs = []
    
    # 1. Main Fan Rectrices (12 large tail feathers spreading out into a broad wedge/fan)
    num_feathers = 12
    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        angle_deg = -46 + t * 92  # Wide 92-degree fan spread typical of a soaring raptor
        rad = math.radians(angle_deg)

        center_factor = math.cos(math.radians(angle_deg * 0.9))
        length = 0.72 + 0.16 * center_factor
        width = 0.15

        pos_x = math.sin(rad) * 0.08
        pos_y = -0.75 - math.cos(rad) * 0.05
        pos_z = -0.01 + 0.02 * center_factor

        rot_yaw = rad
        rot_pitch = math.radians(-6 - 3 * (1.0 - center_factor))
        rot_roll = math.radians((t - 0.5) * 6)

        f_obj = create_feather(f"TailFeather_{i}", length, width, camber=0.025, mat=mat_dark_brown)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
        tail_objs.append(f_obj)

    # 2. Upper Tail Coverts (overlay base of tail fan)
    num_coverts = 10
    for i in range(num_coverts):
        t = i / (num_coverts - 1)
        angle_deg = -36 + t * 72
        rad = math.radians(angle_deg)
        length = 0.40 + 0.08 * math.cos(rad)
        width = 0.12

        pos_x = math.sin(rad) * 0.06
        pos_y = -0.70 - math.cos(rad) * 0.04
        pos_z = 0.03

        rot_yaw = rad
        rot_pitch = math.radians(-5)
        rot_roll = 0.0

        f_obj = create_feather(f"TailCovert_{i}", length, width, camber=0.02, mat=mat_dark_brown)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
        tail_objs.append(f_obj)

    return tail_objs

# ---------------------------------------------------------
# WING CORE STRUCTURE (Broad Raptor Wing Arm Base)
# ---------------------------------------------------------
def create_wing_arm_core():
    mesh = bpy.data.meshes.new("WingArmCore")
    obj = bpy.data.objects.new("WingArmCore", mesh)
    bm = bmesh.new()

    # Broadened chord section profile to give raptor wing proportions
    sections = [
        (0.18, 0.32, 0.02, 0.40, 0.12),
        (0.55, 0.28, 0.04, 0.35, 0.10),
        (0.90, 0.22, 0.05, 0.30, 0.08),
        (1.30, 0.15, 0.05, 0.24, 0.06),
        (1.65, 0.05, 0.04, 0.18, 0.05),
        (2.00, -0.10, 0.03, 0.10, 0.03),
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
# RIGHT WING FEATHERS GENERATION (Broad Chord Raptor Wing)
# ---------------------------------------------------------
def generate_right_wing_feathers():
    feather_objs = []

    # 1. PRIMARIES (Outer Wing) - Slotted finger-like primary tips
    for i in range(10):
        t = i / 9.0
        px = 1.25 + t * 0.85
        py = 0.18 - t * 0.32
        pz = 0.05 - t * 0.03

        # Longer and wider primaries for deep chord
        length = 0.70 + 0.38 * math.sin(t * math.pi * 0.85)
        width = 0.15 + 0.02 * math.sin(t * math.pi)

        yaw = math.radians(-88 + t * 50)
        pitch = math.radians(-3 + t * 3)
        roll = math.radians(-4 - t * 8)

        is_slotted = (i >= 4)
        notch_depth = 0.50 if is_slotted else 0.0
        notch_start = 0.48 if is_slotted else 0.0

        mat = mat_wing_tip if i >= 4 else mat_dark_brown

        f_obj = create_feather(f"Primary_{i}", length, width, camber=0.035,
                               notch_start=notch_start, notch_depth=notch_depth, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 2. SECONDARIES (Inner Wing Trailing Edge) - Broad raptor wing chord
    for i in range(15):
        t = i / 14.0
        px = 0.20 + t * 1.08
        py = 0.32 - t * 0.14
        pz = 0.03 + t * 0.02

        # Deep secondaries (0.78m - 0.86m chord extension)
        length = 0.78 + 0.08 * math.sin(t * math.pi)
        width = 0.165

        yaw = math.radians(-94 + t * 7)
        pitch = math.radians(-2)
        roll = math.radians(-3)

        mat = mat_red_brown if i < 7 else mat_dark_brown

        f_obj = create_feather(f"Secondary_{i}", length, width, camber=0.03, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 3. UPPER COVERTS (Dorsal Layering - Greater & Median)
    for i in range(18):
        t = i / 17.0
        px = 0.22 + t * 1.65
        py = 0.34 - t * 0.26 + 0.10
        pz = 0.04 + t * 0.01

        length = 0.42 + 0.18 * (1.0 - 0.3 * t)
        width = 0.12

        yaw = math.radians(-92 + t * 35)
        pitch = math.radians(-1)
        roll = math.radians(-4)

        mat = mat_red_brown if t < 0.5 else mat_dark_brown

        f_obj = create_feather(f"GreaterCovert_{i}", length, width, camber=0.02, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    for i in range(16):
        t = i / 15.0
        px = 0.22 + t * 1.45
        py = 0.34 - t * 0.22 + 0.18
        pz = 0.06

        length = 0.28 + 0.10 * (1.0 - 0.3 * t)
        width = 0.10

        yaw = math.radians(-90 + t * 30)
        pitch = math.radians(0)
        roll = math.radians(-3)

        f_obj = create_feather(f"MedianCovert_{i}", length, width, camber=0.015, mat=mat_red_brown)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 4. UNDERWING COVERTS (Ventral White-to-Dark Transition)
    for i in range(16):
        t = i / 15.0
        px = 0.22 + t * 1.60
        py = 0.33 - t * 0.24 + 0.08
        pz = -0.01 - t * 0.01

        length = 0.38 + 0.15 * (1.0 - 0.3 * t)
        width = 0.115

        yaw = math.radians(-92 + t * 35)
        pitch = math.radians(-4)
        roll = math.radians(4)

        if px < 0.85:
            mat = mat_chest
        elif px < 1.5:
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
    final_bird.name = "SoaringEagle"
    final_bird.location = (0, 0, 0)
    
    # Smooth Shading for final mesh
    bpy.ops.object.select_all(action='DESELECT')
    final_bird.select_set(True)
    bpy.context.view_layer.objects.active = final_bird
    bpy.ops.object.shade_smooth()

    return final_bird

# Execute build
soaring_bird = build_soaring_bird()
