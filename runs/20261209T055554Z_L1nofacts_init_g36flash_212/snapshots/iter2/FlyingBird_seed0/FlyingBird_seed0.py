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

mat_head       = create_material("WhiteHead",     (0.95, 0.95, 0.92, 1.0), roughness=0.7)
mat_chest      = create_material("WhiteChest",    (0.88, 0.88, 0.85, 1.0), roughness=0.8)
mat_dark_brown = create_material("DarkBrown",     (0.10, 0.06, 0.03, 1.0), roughness=0.6)
mat_red_brown  = create_material("ReddishBrown",  (0.22, 0.08, 0.03, 1.0), roughness=0.6)
mat_wing_tip   = create_material("WingTipDark",   (0.03, 0.03, 0.03, 1.0), roughness=0.5)
mat_beak       = create_material("BeakYellow",    (0.92, 0.62, 0.05, 1.0), roughness=0.3)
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
    rachis_r = min(0.008, width * 0.06)

    for i in range(steps + 1):
        t = i / steps
        y = t * length

        if t < 0.08:
            w = width * (t / 0.08) * 0.35
        else:
            w = width * math.sin(math.pow(t, 0.65) * math.pi * 0.88)
            if notch_start > 0 and t > notch_start:
                fn = (t - notch_start) / (1.0 - notch_start)
                w *= (1.0 - fn * notch_depth)

        w = max(w, 0.003)
        z_c = math.sin(t * math.pi) * camber * length
        r_c = rachis_r * (1.0 - t * 0.7)

        vt = bm.verts.new((0, y, z_c + r_c))
        vb = bm.verts.new((0, y, z_c - r_c))
        vl = bm.verts.new((-w * 0.52, y, z_c - 0.08 * w))
        vr = bm.verts.new((w * 0.48, y, z_c - 0.08 * w))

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
        ( 1.02,  0.08, 0.07, 0.06, 0.05, 'head'),
        ( 0.88,  0.09, 0.12, 0.11, 0.10, 'head'),
        ( 0.70,  0.07, 0.15, 0.13, 0.14, 'head'),
        ( 0.45,  0.03, 0.23, 0.17, 0.25, 'body'),
        ( 0.10, -0.02, 0.27, 0.19, 0.29, 'body'),
        (-0.25, -0.04, 0.23, 0.16, 0.23, 'body'),
        (-0.55, -0.03, 0.16, 0.12, 0.15, 'body'),
        (-0.75, -0.02, 0.09, 0.07, 0.08, 'body'),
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
# HOOKED RAPTOR BEAK GEOMETRY
# ---------------------------------------------------------
def create_beak():
    mesh = bpy.data.meshes.new("RaptorBeak")
    obj = bpy.data.objects.new("RaptorBeak", mesh)
    bm = bmesh.new()

    num_steps = 10
    base_y, base_z = 0.90, 0.12
    tip_y, tip_z = 1.30, -0.09
    
    rings = []
    for i in range(num_steps + 1):
        t = i / num_steps
        y = base_y + (tip_y - base_y) * math.sin(t * math.pi * 0.5)
        z_top = base_z + (tip_z - base_z) * math.pow(t, 1.7)
        
        w = 0.060 * (1.0 - math.pow(t, 1.3) * 0.88)
        h = 0.10 * (1.0 - math.pow(t, 1.1) * 0.78)
        z_bot = z_top - h

        if i == num_steps:
            v_tip = bm.verts.new((0.0, y, z_top - 0.01))
            rings.append([v_tip])
        else:
            v_t = bm.verts.new((0.0, y, z_top))
            v_r = bm.verts.new((w, y, z_top - h * 0.45))
            v_b = bm.verts.new((0.0, y, z_bot))
            v_l = bm.verts.new((-w, y, z_top - h * 0.45))
            rings.append([v_t, v_r, v_b, v_l])

    for i in range(num_steps - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(4):
            nj = (j + 1) % 4
            f = bm.faces.new([r1[j], r1[nj], r2[nj], r2[j]])
            f.material_index = 0 if i < 7 else 1

    r_last = rings[-2]
    v_tip = rings[-1][0]
    for j in range(4):
        nj = (j + 1) % 4
        f = bm.faces.new([r_last[j], r_last[nj], v_tip])
        f.material_index = 1

    r0 = rings[0]
    bm.faces.new([r0[0], r0[3], r0[2], r0[1]])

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
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=14, radius=0.028)
        bm.to_mesh(mesh)
        bm.free()
        obj.location = (side * 0.10, 0.88, 0.10)
        obj.data.materials.append(mat_eye)
        bpy.context.collection.objects.link(obj)
        eyes.append(obj)
    return eyes

# ---------------------------------------------------------
# FANNED RAPTOR TAIL ASSEMBLY
# ---------------------------------------------------------
def create_tail():
    tail_objs = []

    # Main fanned tail rectrices (14 feathers)
    num_feathers = 14
    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        angle_deg = -36 + t * 72
        center_factor = math.cos(math.radians(angle_deg * 1.15))

        length = 0.65 + 0.14 * center_factor
        width = 0.14

        pos_x = math.sin(math.radians(angle_deg)) * 0.08
        pos_y = -0.74 - math.cos(math.radians(angle_deg)) * 0.04
        pos_z = -0.02 + 0.015 * center_factor

        yaw = math.radians(-180 + angle_deg)
        pitch = math.radians(-5)
        roll = math.radians(0)

        f_obj = create_feather(f"TailRectrix_{i}", length, width, camber=0.03, mat=mat_dark_brown)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (pitch, roll, yaw)
        tail_objs.append(f_obj)

    # Upper tail coverts (dorsal layering)
    num_u_coverts = 10
    for i in range(num_u_coverts):
        t = i / (num_u_coverts - 1)
        angle_deg = -28 + t * 56
        center_factor = math.cos(math.radians(angle_deg * 1.2))

        length = 0.38 + 0.08 * center_factor
        width = 0.11

        pos_x = math.sin(math.radians(angle_deg)) * 0.07
        pos_y = -0.70
        pos_z = 0.01 + 0.01 * center_factor

        yaw = math.radians(-180 + angle_deg)
        pitch = math.radians(-4)
        roll = math.radians(0)

        mat = mat_red_brown if i % 2 == 0 else mat_dark_brown
        f_obj = create_feather(f"UpperTailCovert_{i}", length, width, camber=0.02, mat=mat)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (pitch, roll, yaw)
        tail_objs.append(f_obj)

    # Under tail coverts (ventral layering)
    num_l_coverts = 8
    for i in range(num_l_coverts):
        t = i / (num_l_coverts - 1)
        angle_deg = -22 + t * 44
        length = 0.30
        width = 0.10

        pos_x = math.sin(math.radians(angle_deg)) * 0.06
        pos_y = -0.71
        pos_z = -0.04

        yaw = math.radians(-180 + angle_deg)
        pitch = math.radians(-6)
        roll = math.radians(0)

        f_obj = create_feather(f"UnderTailCovert_{i}", length, width, camber=-0.02, mat=mat_chest)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (pitch, roll, yaw)
        tail_objs.append(f_obj)

    return tail_objs

# ---------------------------------------------------------
# WING CORE STRUCTURE
# ---------------------------------------------------------
def create_wing_arm_core():
    mesh = bpy.data.meshes.new("WingArmCore")
    obj = bpy.data.objects.new("WingArmCore", mesh)
    bm = bmesh.new()

    sections = [
        (0.20, 0.30, 0.01, 0.36, 0.12),
        (0.55, 0.26, 0.03, 0.30, 0.09),
        (0.95, 0.22, 0.04, 0.24, 0.07),
        (1.35, 0.16, 0.05, 0.18, 0.05),
        (1.75, 0.08, 0.04, 0.12, 0.04),
        (2.15, -0.05, 0.02, 0.06, 0.025),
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
                f.material_index = 1 if r < 2 else 0

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_dark_brown)
    obj.data.materials.append(mat_chest)

    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    return obj

# ---------------------------------------------------------
# RIGHT WING FEATHERS GENERATION (RAPTOR PROPORTIONS)
# ---------------------------------------------------------
def generate_right_wing_feathers():
    feather_objs = []

    # 1. SECONDARIES & TERTIALS (Inner Wing Trailing Edge)
    num_secondaries = 15
    for i in range(num_secondaries):
        t = i / (num_secondaries - 1)
        px = 0.22 + t * 1.12
        py = 0.24 - t * 0.10
        pz = 0.02 + t * 0.02

        length = 0.72 + 0.06 * math.sin(t * math.pi)
        width = 0.145

        yaw = math.radians(-176 + t * 11)
        pitch = math.radians(-3)
        roll = math.radians(-2)

        mat = mat_red_brown if i < 7 else mat_dark_brown

        f_obj = create_feather(f"Secondary_{i}", length, width, camber=0.03, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 2. PRIMARIES (Outer Wing & Slotted Wingtips)
    num_primaries = 10
    primary_yaws = [-166, -160, -152, -140, -126, -110, -92, -74, -55, -35]

    for i in range(num_primaries):
        t = i / (num_primaries - 1)
        px = 1.32 + t * 0.88
        py = 0.14 - t * 0.20
        pz = 0.04 - t * 0.02

        length = 0.78 + 0.16 * math.sin(t * math.pi * 0.75)
        width = 0.135

        yaw = math.radians(primary_yaws[i])
        pitch = math.radians(-2 + t * 4)
        roll = math.radians(-4 - t * 6)

        is_slotted = (i >= 4)
        notch_depth = 0.50 if is_slotted else 0.0
        notch_start = 0.42 if is_slotted else 0.0

        mat = mat_wing_tip if i >= 5 else mat_dark_brown

        f_obj = create_feather(f"Primary_{i}", length, width, camber=0.035,
                               notch_start=notch_start, notch_depth=notch_depth, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 3. UPPER WING COVERTS (Dorsal Layering)
    # Greater Coverts
    for i in range(18):
        t = i / 17.0
        px = 0.25 + t * 1.75
        py = 0.28 - t * 0.18
        pz = 0.04 + t * 0.01

        length = 0.42 + 0.10 * (1.0 - 0.4 * t)
        width = 0.11

        yaw = math.radians(-172 + t * 90)
        pitch = math.radians(-2)
        roll = math.radians(-3)

        mat = mat_red_brown if t < 0.55 else mat_dark_brown

        f_obj = create_feather(f"GreaterCovert_{i}", length, width, camber=0.02, mat=mat)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # Median Coverts
    for i in range(16):
        t = i / 15.0
        px = 0.24 + t * 1.60
        py = 0.32 - t * 0.16
        pz = 0.05 + t * 0.01

        length = 0.28 + 0.08 * (1.0 - 0.3 * t)
        width = 0.095

        yaw = math.radians(-168 + t * 85)
        pitch = math.radians(-1)
        roll = math.radians(-2)

        f_obj = create_feather(f"MedianCovert_{i}", length, width, camber=0.015, mat=mat_red_brown)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # Lesser Coverts (Leading edge layer)
    for i in range(14):
        t = i / 13.0
        px = 0.22 + t * 1.40
        py = 0.36 - t * 0.15
        pz = 0.06

        length = 0.18 + 0.05 * (1.0 - 0.3 * t)
        width = 0.08

        yaw = math.radians(-165 + t * 80)
        pitch = math.radians(0)
        roll = math.radians(-2)

        f_obj = create_feather(f"LesserCovert_{i}", length, width, camber=0.01, mat=mat_dark_brown)
        f_obj.location = (px, py, pz)
        f_obj.rotation_euler = (pitch, roll, yaw)
        feather_objs.append(f_obj)

    # 4. UNDERWING COVERTS (Ventral Transition: White -> Reddish Brown -> Dark Tip)
    for i in range(18):
        t = i / 17.0
        px = 0.24 + t * 1.75
        py = 0.27 - t * 0.18
        pz = -0.01 - t * 0.01

        length = 0.38 + 0.10 * (1.0 - 0.3 * t)
        width = 0.11

        yaw = math.radians(-172 + t * 90)
        pitch = math.radians(-4)
        roll = math.radians(4)

        if px < 0.95:
            mat = mat_chest
        elif px < 1.65:
            mat = mat_red_brown
        else:
            mat = mat_wing_tip

        f_obj = create_feather(f"UnderCovert_{i}", length, width, camber=-0.02, mat=mat)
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
