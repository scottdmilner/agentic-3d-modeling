import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# SCENE CLEARING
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

mat_head       = create_material("WhiteHead",     (0.95, 0.95, 0.93, 1.0), roughness=0.6)
mat_chest      = create_material("WhiteChest",    (0.88, 0.88, 0.85, 1.0), roughness=0.7)
mat_dark_brown = create_material("DarkBrown",     (0.12, 0.07, 0.04, 1.0), roughness=0.5)
mat_red_brown  = create_material("ReddishBrown",  (0.24, 0.10, 0.04, 1.0), roughness=0.5)
mat_wing_tip   = create_material("WingTipDark",   (0.03, 0.03, 0.03, 1.0), roughness=0.5)
mat_beak       = create_material("BeakYellow",    (0.90, 0.60, 0.05, 1.0), roughness=0.3)
mat_beak_tip   = create_material("BeakTipDark",   (0.10, 0.08, 0.06, 1.0), roughness=0.4)
mat_eye        = create_material("EyeBlack",      (0.01, 0.01, 0.01, 1.0), roughness=0.1)
mat_tail_white = create_material("TailWhite",     (0.92, 0.92, 0.90, 1.0), roughness=0.6)

# ---------------------------------------------------------
# FEATHER GENERATOR
# ---------------------------------------------------------
def create_feather_mesh(name, length, width, camber=0.03, notch_start=0.0, notch_depth=0.0, mat=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    steps = 10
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
            w = width * math.sin(math.pow(t, 0.7) * math.pi * 0.9)

        z_c = math.sin(t * math.pi) * camber * length
        r_c = rachis_r * (1.0 - t * 0.6)

        vt = bm.verts.new((0, y, z_c + r_c))
        vb = bm.verts.new((0, y, z_c - r_c))
        vl = bm.verts.new((-w, y, z_c - 0.1 * w))
        vr = bm.verts.new((w, y, z_c - 0.1 * w))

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
# BIRD BODY
# ---------------------------------------------------------
def create_body():
    mesh = bpy.data.meshes.new("BirdBody")
    obj = bpy.data.objects.new("BirdBody", mesh)
    bm = bmesh.new()

    profiles = [
        ( 0.85,  0.06, 0.07, 0.07, 0.06, 'head'),
        ( 0.70,  0.08, 0.12, 0.11, 0.10, 'head'),
        ( 0.52,  0.06, 0.16, 0.14, 0.14, 'head'),
        ( 0.25,  0.02, 0.22, 0.18, 0.24, 'body'),
        (-0.05, -0.02, 0.25, 0.20, 0.26, 'body'),
        (-0.35, -0.03, 0.21, 0.17, 0.22, 'body'),
        (-0.65, -0.02, 0.15, 0.12, 0.15, 'body'),
        (-0.90,  0.00, 0.08, 0.07, 0.08, 'body'),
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
                if avg_z < cz:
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
# RAPTOR BEAK & EYES
# ---------------------------------------------------------
def create_head_details():
    # Beak
    b_mesh = bpy.data.meshes.new("RaptorBeak")
    b_obj = bpy.data.objects.new("RaptorBeak", b_mesh)
    bm = bmesh.new()

    v0 = bm.verts.new((0.0, 0.85, 0.12))
    v1 = bm.verts.new((-0.05, 0.85, 0.05))
    v2 = bm.verts.new((0.05, 0.85, 0.05))
    v3 = bm.verts.new((0.0, 0.85, 0.01))

    v4 = bm.verts.new((0.0, 1.05, 0.08))
    v5 = bm.verts.new((-0.035, 1.03, 0.04))
    v6 = bm.verts.new((0.035, 1.03, 0.04))
    v7 = bm.verts.new((0.0, 1.03, 0.01))

    v8 = bm.verts.new((0.0, 1.18, -0.06))
    v9 = bm.verts.new((0.0, 1.12, -0.03))

    f1 = bm.faces.new([v0, v1, v5, v4])
    f2 = bm.faces.new([v0, v4, v6, v2])
    f3 = bm.faces.new([v1, v3, v7, v5])
    f4 = bm.faces.new([v2, v6, v7, v3])

    f5 = bm.faces.new([v4, v5, v8])
    f6 = bm.faces.new([v4, v8, v6])
    f7 = bm.faces.new([v5, v7, v9, v8])
    f8 = bm.faces.new([v6, v8, v9, v7])

    for f in [f1, f2, f3, f4]:
        f.material_index = 0
    for f in [f5, f6, f7, f8]:
        f.material_index = 1

    bm.to_mesh(b_mesh)
    bm.free()
    b_obj.data.materials.append(mat_beak)
    b_obj.data.materials.append(mat_beak_tip)
    bpy.context.collection.objects.link(b_obj)

    sub = b_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1

    # Eyes
    eyes = []
    for side in [-1, 1]:
        e_mesh = bpy.data.meshes.new(f"Eye_{side}")
        e_obj = bpy.data.objects.new(f"Eye_{side}", e_mesh)
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=10, v_segments=10, radius=0.026)
        bm_e.to_mesh(e_mesh)
        bm_e.free()
        e_obj.location = (side * 0.09, 0.72, 0.10)
        e_obj.data.materials.append(mat_eye)
        bpy.context.collection.objects.link(e_obj)
        eyes.append(e_obj)

    return b_obj, eyes

# ---------------------------------------------------------
# FAN TAIL ASSEMBLY
# ---------------------------------------------------------
def create_tail():
    tail_objs = []
    num_feathers = 12
    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        angle_deg = -35 + t * 70
        rad = math.radians(angle_deg)

        center_factor = math.cos(math.radians(angle_deg * 1.1))
        length = 0.60 + 0.12 * center_factor
        width = 0.11

        pos_x = math.sin(rad) * 0.14
        pos_y = -0.75 - math.cos(rad) * 0.12
        pos_z = -0.01 + 0.02 * center_factor

        rot_yaw = rad
        rot_pitch = math.radians(-5)

        # White eagle tail with dark base accent
        mat = mat_tail_white if i % 2 == 0 else mat_dark_brown
        f_obj = create_feather_mesh(f"TailFeather_{i}", length, width, camber=0.02, mat=mat)
        f_obj.location = (pos_x, pos_y, pos_z)
        f_obj.rotation_euler = (rot_pitch, 0, rot_yaw)
        tail_objs.append(f_obj)

    return tail_objs

# ---------------------------------------------------------
# SYMMETRIC WING BUILDER
# ---------------------------------------------------------
def generate_wings():
    feather_objs = []

    for side in [-1, 1]:
        # 1. Primary Feathers (Outer Wing slotted broad eagle feathers)
        num_primaries = 10
        for i in range(num_primaries):
            t = i / (num_primaries - 1)
            px = side * (1.15 + t * 1.35)
            py = 0.12 - t * 0.38
            pz = 0.05 - t * 0.02

            length = 0.65 + 0.32 * math.sin(t * math.pi * 0.85)
            width = 0.14 + 0.02 * math.sin(t * math.pi)

            # Fan angle outward and slightly back
            angle_deg = side * (-82 + t * 46)
            rot_yaw = math.radians(angle_deg)
            rot_pitch = math.radians(-3)
            rot_roll = math.radians(-side * (4 + t * 6))

            is_slotted = (i >= 4)
            notch_depth = 0.45 if is_slotted else 0.0
            notch_start = 0.50 if is_slotted else 0.0

            mat = mat_wing_tip if i >= 4 else mat_dark_brown

            f_obj = create_feather_mesh(f"Primary_{side}_{i}", length, width, camber=0.035,
                                        notch_start=notch_start, notch_depth=notch_depth, mat=mat)
            f_obj.location = (px, py, pz)
            f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
            feather_objs.append(f_obj)

        # 2. Secondary Feathers (Inner Wing trailing edge)
        num_secondaries = 14
        for i in range(num_secondaries):
            t = i / (num_secondaries - 1)
            px = side * (0.22 + t * 0.98)
            py = 0.28 - t * 0.16
            pz = 0.03 + t * 0.02

            length = 0.58 + 0.08 * math.sin(t * math.pi)
            width = 0.135

            rot_yaw = math.radians(side * -93)
            rot_pitch = math.radians(-2)
            rot_roll = math.radians(side * -3)

            mat = mat_red_brown if i < 7 else mat_dark_brown

            f_obj = create_feather_mesh(f"Secondary_{side}_{i}", length, width, camber=0.03, mat=mat)
            f_obj.location = (px, py, pz)
            f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
            feather_objs.append(f_obj)

        # 3. Upper Coverts (Dorsal overlap - dark brown/red brown)
        num_coverts = 16
        for i in range(num_coverts):
            t = i / (num_coverts - 1)
            px = side * (0.22 + t * 1.85)
            py = 0.29 - t * 0.30 + 0.10
            pz = 0.05 + t * 0.01

            length = 0.32 + 0.14 * (1.0 - 0.3 * t)
            width = 0.10

            rot_yaw = math.radians(side * (-91 + t * 30))
            rot_pitch = math.radians(-1)
            rot_roll = math.radians(side * -4)

            mat = mat_red_brown if t < 0.5 else mat_dark_brown

            f_obj = create_feather_mesh(f"GreaterCovert_{side}_{i}", length, width, camber=0.02, mat=mat)
            f_obj.location = (px, py, pz)
            f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
            feather_objs.append(f_obj)

        # 4. Underwing Coverts (Ventral overlap - white near body transitioning to dark)
        num_under = 16
        for i in range(num_under):
            t = i / (num_under - 1)
            px = side * (0.22 + t * 1.80)
            py = 0.28 - t * 0.28 + 0.08
            pz = -0.01 - t * 0.01

            length = 0.30 + 0.12 * (1.0 - 0.3 * t)
            width = 0.095

            rot_yaw = math.radians(side * (-91 + t * 30))
            rot_pitch = math.radians(-3)
            rot_roll = math.radians(side * 4)

            dist_ratio = abs(px) / 2.5
            if dist_ratio < 0.35:
                mat = mat_chest
            elif dist_ratio < 0.7:
                mat = mat_red_brown
            else:
                mat = mat_wing_tip

            f_obj = create_feather_mesh(f"UnderCovert_{side}_{i}", length, width, camber=-0.015, mat=mat)
            f_obj.location = (px, py, pz)
            f_obj.rotation_euler = (rot_pitch, rot_roll, rot_yaw)
            feather_objs.append(f_obj)

        # 5. Wing Arm Core Mesh (Solid interior structure)
        arm_mesh = bpy.data.meshes.new(f"WingArm_{side}")
        arm_obj = bpy.data.objects.new(f"WingArm_{side}", arm_mesh)
        bm_arm = bmesh.new()

        sections = [
            (side * 0.18, 0.32, 0.02, 0.28, 0.12),
            (side * 0.65, 0.28, 0.04, 0.24, 0.09),
            (side * 1.20, 0.20, 0.05, 0.18, 0.07),
            (side * 1.75, 0.08, 0.04, 0.13, 0.05),
            (side * 2.30, -0.06, 0.03, 0.08, 0.03),
        ]

        ring_verts = []
        for x, y, z, wy, wz in sections:
            vt = bm_arm.verts.new((x, y + wy * 0.3, z + wz * 0.5))
            vl = bm_arm.verts.new((x, y + wy * 0.7, z))
            vb = bm_arm.verts.new((x, y + wy * 0.3, z - wz * 0.5))
            vr = bm_arm.verts.new((x, y - wy * 0.5, z))
            ring_verts.append([vt, vl, vb, vr])

        for r in range(len(ring_verts) - 1):
            r1 = ring_verts[r]
            r2 = ring_verts[r+1]
            for i in range(4):
                ni = (i + 1) % 4
                f = bm_arm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
                f.material_index = 0 if i in [0, 1] else 1

        bm_arm.to_mesh(arm_mesh)
        bm_arm.free()

        arm_obj.data.materials.append(mat_dark_brown)
        arm_obj.data.materials.append(mat_chest)
        bpy.context.collection.objects.link(arm_obj)

        sub = arm_obj.modifiers.new(name="Subsurf", type='SUBSURF')
        sub.levels = 1
        feather_objs.append(arm_obj)

    return feather_objs

# ---------------------------------------------------------
# ASSEMBLY & FINALIZATION
# ---------------------------------------------------------
def build_soaring_eagle():
    body = create_body()
    beak, eyes = create_head_details()
    tail = create_tail()
    wings = generate_wings()

    all_parts = [body, beak] + eyes + tail + wings

    bpy.ops.object.select_all(action='DESELECT')
    for o in all_parts:
        o.select_set(True)

    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    final_obj = body
    final_obj.name = "SoaringEagle"
    final_obj.location = (0, 0, 0)

    bpy.ops.object.select_all(action='DESELECT')
    final_obj.select_set(True)
    bpy.context.view_layer.objects.active = final_obj
    bpy.ops.object.shade_smooth()

    return final_obj

# Execute
soaring_eagle = build_soaring_eagle()