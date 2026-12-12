import bpy
import bmesh
import math

# Clear existing objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for col in [bpy.data.meshes, bpy.data.materials, bpy.data.curves]:
    for item in col:
        col.remove(item)

# Material Creation
def make_mat(name, color, roughness=0.5):
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return m

mat_head       = make_mat("WhiteHead",     (0.95, 0.95, 0.93, 1.0), 0.6)
mat_chest      = make_mat("WhiteChest",    (0.88, 0.88, 0.85, 1.0), 0.7)
mat_dark_brown = make_mat("DarkBrown",     (0.12, 0.07, 0.04, 1.0), 0.5)
mat_red_brown  = make_mat("ReddishBrown",  (0.25, 0.11, 0.04, 1.0), 0.5)
mat_wing_tip   = make_mat("WingTipDark",   (0.02, 0.02, 0.02, 1.0), 0.5)
mat_beak       = make_mat("BeakYellow",    (0.95, 0.65, 0.05, 1.0), 0.3)
mat_eye        = make_mat("EyeBlack",      (0.01, 0.01, 0.01, 1.0), 0.1)
mat_tail_white = make_mat("TailWhite",     (0.95, 0.95, 0.93, 1.0), 0.5)

# Single Feather Generator (Extends along +Y, root at 0,0,0)
def build_feather(name, length, width, mat, camber=0.02):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    steps = 8
    verts_l, verts_r = [], []

    for i in range(steps + 1):
        t = i / steps
        y = t * length
        # Taper shape
        if t < 0.15:
            w = width * (t / 0.15)
        else:
            w = width * math.sin(math.pow((1.0 - t) / 0.85, 0.7) * math.pi * 0.5)
            w = max(w, 0.005)

        z = math.sin(t * math.pi) * camber * length

        vl = bm.verts.new((-w, y, z))
        vr = bm.verts.new((w, y, z))
        verts_l.append(vl)
        verts_r.append(vr)

    for i in range(steps):
        bm.faces.new([verts_l[i], verts_r[i], verts_r[i+1], verts_l[i+1]])

    bm.to_mesh(mesh)
    bm.free()

    if mat:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj

# Body Assembly
def build_body():
    mesh = bpy.data.meshes.new("BodyMesh")
    obj = bpy.data.objects.new("BodyMesh", mesh)
    bm = bmesh.new()

    profiles = [
        ( 0.75,  0.05, 0.08, 0.08, 'head'),
        ( 0.55,  0.06, 0.13, 0.12, 'head'),
        ( 0.30,  0.02, 0.18, 0.16, 'body'),
        ( 0.00, -0.02, 0.20, 0.18, 'body'),
        (-0.30, -0.03, 0.17, 0.15, 'body'),
        (-0.60, -0.02, 0.12, 0.10, 'body'),
        (-0.85,  0.00, 0.06, 0.05, 'body'),
    ]

    num_pts = 12
    rings = []

    for y, cz, rx, rz, ptype in profiles:
        ring = []
        for i in range(num_pts):
            a = i * 2 * math.pi / num_pts
            x = rx * math.cos(a)
            z = cz + rz * math.sin(a)
            ring.append(bm.verts.new((x, y, z)))
        rings.append((ring, ptype, cz))

    for r in range(len(rings) - 1):
        r1, pt1, cz1 = rings[r]
        r2, pt2, cz2 = rings[r+1]
        for i in range(num_pts):
            ni = (i + 1) % num_pts
            f = bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            if pt1 == 'head':
                f.material_index = 0
            else:
                avg_z = sum(v.co.z for v in f.verts) / 4.0
                f.material_index = 1 if avg_z < cz1 else 2

    bm.faces.new(reversed(rings[-1][0]))

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_head)
    obj.data.materials.append(mat_chest)
    obj.data.materials.append(mat_dark_brown)
    bpy.context.collection.objects.link(obj)

    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    return obj

# Beak & Eyes
def build_head_details():
    # Beak
    b_mesh = bpy.data.meshes.new("Beak")
    b_obj = bpy.data.objects.new("Beak", b_mesh)
    bm = bmesh.new()

    v0 = bm.verts.new((0.0, 0.72, 0.11))
    v1 = bm.verts.new((-0.04, 0.72, 0.03))
    v2 = bm.verts.new((0.04, 0.72, 0.03))
    v3 = bm.verts.new((0.0, 0.72, -0.01))

    v4 = bm.verts.new((0.0, 0.92, 0.06))
    v5 = bm.verts.new((-0.025, 0.90, 0.02))
    v6 = bm.verts.new((0.025, 0.90, 0.02))

    v7 = bm.verts.new((0.0, 1.05, -0.08)) # Curved hook tip

    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v0, v4, v6, v2])
    bm.faces.new([v1, v3, v5])
    bm.faces.new([v2, v6, v3])
    bm.faces.new([v4, v5, v7])
    bm.faces.new([v4, v7, v6])
    bm.faces.new([v5, v3, v7])
    bm.faces.new([v6, v7, v3])

    bm.to_mesh(b_mesh)
    bm.free()
    b_obj.data.materials.append(mat_beak)
    bpy.context.collection.objects.link(b_obj)

    # Eyes
    eyes = []
    for side in [-1, 1]:
        e_mesh = bpy.data.meshes.new("Eye")
        e_obj = bpy.data.objects.new("Eye", e_mesh)
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=8, v_segments=8, radius=0.025)
        bm_e.to_mesh(e_mesh)
        bm_e.free()
        e_obj.location = (side * 0.075, 0.62, 0.08)
        e_obj.data.materials.append(mat_eye)
        bpy.context.collection.objects.link(e_obj)
        eyes.append(e_obj)

    return b_obj, eyes

# Fan Tail (Pointing Backward -Y)
def build_tail():
    objs = []
    n_feathers = 12
    for i in range(n_feathers):
        t = i / (n_feathers - 1)
        angle = math.radians(-35 + t * 70)

        length = 0.55 + 0.10 * math.cos(angle * 1.2)
        width = 0.085

        f = build_feather(f"Tail_{i}", length, width, mat_tail_white, camber=0.01)
        # Root at body tail end (-0.82)
        f.location = (math.sin(angle) * 0.06, -0.82, 0.0)

        # Rotate so +Y local points backward (-Y global) with fan rotation around Z
        f.rotation_euler = (math.radians(175), 0, -angle)
        objs.append(f)
    return objs

# Broad Eagle Wings
def build_wings():
    objs = []

    for side in [-1, 1]:
        # 1. Primary Feathers (Outer Wing slotted fan)
        num_p = 10
        for i in range(num_p):
            t = i / (num_p - 1)
            # Span positions along X
            px = side * (1.10 + t * 1.30)
            py = 0.10 - t * 0.15
            pz = 0.02 - t * 0.02

            length = 0.70 + 0.25 * math.sin(t * math.pi * 0.8)
            width = 0.11

            # Spread primaries backward and outward
            sweep_angle = math.radians(160 + t * 40 if side == 1 else -(160 + t * 40))

            mat = mat_wing_tip if i >= 4 else mat_dark_brown
            f = build_feather(f"Prim_{side}_{i}", length, width, mat, camber=0.03)
            f.location = (px, py, pz)
            f.rotation_euler = (math.radians(-3), math.radians(side * -4), sweep_angle)
            objs.append(f)

        # 2. Secondary Feathers (Inner Wing trailing edge creating broad chord)
        num_s = 16
        for i in range(num_s):
            t = i / (num_s - 1)
            px = side * (0.18 + t * 0.95)
            py = 0.22 - t * 0.08
            pz = 0.02

            length = 0.55 + 0.10 * math.sin(t * math.pi)
            width = 0.10

            # Points almost straight back (-Y)
            sweep_angle = math.radians(176 if side == 1 else -176)

            mat = mat_red_brown if i < 8 else mat_dark_brown
            f = build_feather(f"Sec_{side}_{i}", length, width, mat, camber=0.02)
            f.location = (px, py, pz)
            f.rotation_euler = (math.radians(-2), math.radians(side * -2), sweep_angle)
            objs.append(f)

        # 3. Upper Coverts (Dorsal overlapping layer)
        num_c = 18
        for i in range(num_c):
            t = i / (num_c - 1)
            px = side * (0.18 + t * 1.80)
            py = 0.24 - t * 0.12
            pz = 0.04

            length = 0.35 + 0.10 * (1.0 - 0.4 * t)
            width = 0.085

            sweep_angle = math.radians(172 if side == 1 else -172)
            mat = mat_red_brown if t < 0.6 else mat_dark_brown
            f = build_feather(f"Cov_{side}_{i}", length, width, mat, camber=0.015)
            f.location = (px, py, pz)
            f.rotation_euler = (math.radians(-1), math.radians(side * -2), sweep_angle)
            objs.append(f)

        # 4. Underwing Coverts (Ventral side - white near body transitioning to dark)
        num_u = 18
        for i in range(num_u):
            t = i / (num_u - 1)
            px = side * (0.18 + t * 1.80)
            py = 0.24 - t * 0.12
            pz = -0.02

            length = 0.35 + 0.10 * (1.0 - 0.4 * t)
            width = 0.085

            dist = abs(px)
            if dist < 0.8:
                mat = mat_chest
            elif dist < 1.6:
                mat = mat_red_brown
            else:
                mat = mat_wing_tip

            sweep_angle = math.radians(172 if side == 1 else -172)
            f = build_feather(f"Und_{side}_{i}", length, width, mat, camber=-0.01)
            f.location = (px, py, pz)
            f.rotation_euler = (math.radians(-4), math.radians(side * 2), sweep_angle)
            objs.append(f)

        # 5. Wing Leading Edge Spar Mesh
        arm_mesh = bpy.data.meshes.new(f"Arm_{side}")
        arm_obj = bpy.data.objects.new(f"Arm_{side}", arm_mesh)
        bm_arm = bmesh.new()

        pts = [
            (side * 0.15, 0.22, 0.02, 0.12, 0.06),
            (side * 0.80, 0.20, 0.03, 0.10, 0.05),
            (side * 1.50, 0.12, 0.02, 0.08, 0.04),
            (side * 2.20, 0.00, 0.00, 0.05, 0.02),
        ]

        rings = []
        for x, y, z, wy, wz in pts:
            v0 = bm_arm.verts.new((x, y + wy, z))
            v1 = bm_arm.verts.new((x, y, z + wz))
            v2 = bm_arm.verts.new((x, y - wy*0.3, z))
            v3 = bm_arm.verts.new((x, y, z - wz))
            rings.append([v0, v1, v2, v3])

        for r in range(len(rings) - 1):
            r1, r2 = rings[r], rings[r+1]
            for i in range(4):
                ni = (i + 1) % 4
                bm_arm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])

        bm_arm.to_mesh(arm_mesh)
        bm_arm.free()

        arm_obj.data.materials.append(mat_dark_brown)
        bpy.context.collection.objects.link(arm_obj)
        sub = arm_obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = 1
        objs.append(arm_obj)

    return objs

# Assembly and Join
def create_soaring_eagle():
    body = build_body()
    beak, eyes = build_head_details()
    tail = build_tail()
    wings = build_wings()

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

eagle = create_soaring_eagle()