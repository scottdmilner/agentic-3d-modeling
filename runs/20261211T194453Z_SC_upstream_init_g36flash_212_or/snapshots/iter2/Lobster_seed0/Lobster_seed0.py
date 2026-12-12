import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def build_lobster():
    # Clear existing objects in scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # ---------------------------------------------------------
    # MATERIALS
    # ---------------------------------------------------------
    # Main Shell (Warm glossy reddish-brown)
    mat_shell = bpy.data.materials.new(name="Lobster_Shell")
    mat_shell.use_nodes = True
    bsdf = mat_shell.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.45, 0.08, 0.03, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.6
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.6
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.4

    # Tips & Teeth (Pale white/cream)
    mat_tip = bpy.data.materials.new(name="Lobster_Tip")
    mat_tip.use_nodes = True
    bsdf_t = mat_tip.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.92, 0.88, 0.78, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.35

    # Joints & Membranes
    mat_joint = bpy.data.materials.new(name="Lobster_Joint")
    mat_joint.use_nodes = True
    bsdf_j = mat_joint.node_tree.nodes.get("Principled BSDF")
    if bsdf_j:
        bsdf_j.inputs["Base Color"].default_value = (0.65, 0.22, 0.08, 1.0)
        bsdf_j.inputs["Roughness"].default_value = 0.45

    # Eyes (Glossy black)
    mat_eye = bpy.data.materials.new(name="Lobster_Eye")
    mat_eye.use_nodes = True
    bsdf_e = mat_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_e.inputs["Roughness"].default_value = 0.05

    created_objs = []

    def make_obj(bm, name, mat=mat_shell):
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        for poly in mesh.polygons:
            poly.use_smooth = True
        if mat:
            obj.data.materials.append(mat)
        created_objs.append(obj)
        return obj

    def add_tube(bm, pts, radii, segments=10):
        for i in range(len(pts) - 1):
            p1, p2 = pts[i], pts[i+1]
            r1, r2 = radii[i], radii[i+1]
            vec = p2 - p1
            L = vec.length
            if L < 1e-5:
                continue
            res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=L, segments=segments)
            rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix().to_4x4()
            trans = Matrix.Translation((p1 + p2) * 0.5)
            bmesh.ops.transform(bm, matrix=trans @ rot, verts=res['verts'])

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_scaled = y * 1.30 + 0.30
        x_scaled = x * 0.52 * (1.0 - 0.22 * y if y > 0 else 1.0 + 0.10 * y)
        z_scaled = (z * 0.42 + 0.28) * (1.0 - 0.15 * y if y > 0 else 1.0)
        if z < 0:
            z_scaled *= 0.70
        v.co = Vector((x_scaled, y_scaled, z_scaled))
    make_obj(bm, "Carapace", mat_shell)

    # Rostrum with lateral serrated spines
    bm = bmesh.new()
    add_tube(bm, [Vector((0, 1.25, 0.36)), Vector((0, 1.85, 0.40))], [0.08, 0.01])
    for side in [-1, 1]:
        add_tube(bm, [Vector((side*0.05, 1.45, 0.37)), Vector((side*0.12, 1.60, 0.39))], [0.02, 0.005])
        add_tube(bm, [Vector((side*0.04, 1.62, 0.38)), Vector((side*0.09, 1.75, 0.40))], [0.018, 0.005])
    make_obj(bm, "Rostrum", mat_shell)

    # ---------------------------------------------------------
    # 2. EYES & ANTENNAE
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Eye stalk & Eyeball
        bm_e = bmesh.new()
        p_eye_base = Vector((side * 0.14, 1.35, 0.32))
        p_eye_tip = Vector((side * 0.24, 1.52, 0.36))
        add_tube(bm_e, [p_eye_base, p_eye_tip], [0.04, 0.03])
        make_obj(bm_e, f"EyeStalk_{side}", mat_joint)

        bm_ball = bmesh.new()
        s = bmesh.ops.create_uvsphere(bm_ball, u_segments=12, v_segments=10, radius=0.055)
        bmesh.ops.transform(bm_ball, matrix=Matrix.Translation(p_eye_tip), verts=s['verts'])
        make_obj(bm_ball, f"Eyeball_{side}", mat_eye)

        # Long sweeping Antenna (sweeping symmetrically back over sides)
        bm_ant = bmesh.new()
        n_pts = 20
        pts, rads = [], []
        for k in range(n_pts):
            t = k / (n_pts - 1)
            ax = side * (0.18 + 0.55 * t + 0.15 * math.sin(t * math.pi))
            ay = 1.35 - 3.20 * t
            az = 0.38 + 0.50 * math.sin(t * math.pi * 0.85) - 0.15 * t
            pts.append(Vector((ax, ay, az)))
            rads.append(0.026 * (1.0 - 0.75 * t))
        add_tube(bm_ant, pts, rads, segments=8)
        make_obj(bm_ant, f"Antenna_{side}", mat_shell)

        # Inner antennules
        bm_an = bmesh.new()
        p0 = Vector((side * 0.06, 1.45, 0.35))
        add_tube(bm_an, [p0, p0 + Vector((side*0.05, 0.28, 0.10))], [0.016, 0.004])
        add_tube(bm_an, [p0, p0 + Vector((-side*0.02, 0.30, 0.06))], [0.014, 0.004])
        make_obj(bm_an, f"Antennule_{side}", mat_joint)

    # ---------------------------------------------------------
    # 3. ABDOMEN & PLEURA
    # ---------------------------------------------------------
    for i in range(6):
        y_c = -0.22 - i * 0.27
        z_c = 0.25 - i * 0.038
        sx, sy, sz = 0.46 * (1.0 - i * 0.045), 0.17, 0.22

        bm_seg = bmesh.new()
        bmesh.ops.create_uvsphere(bm_seg, u_segments=24, v_segments=16, radius=1.0)
        for v in bm_seg.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z < 0:
                z *= 0.50
            v.co = Vector((x * sx, y * sy + y_c, z * sz + z_c))
        make_obj(bm_seg, f"Abdomen_{i}", mat_shell)

        # Side Pleura plates
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            p1 = Vector((side * (sx * 0.80), y_c, z_c - 0.02))
            p2 = Vector((side * (sx * 1.05 + 0.04), y_c - 0.05, z_c - 0.18))
            add_tube(bm_pl, [p1, p2], [0.09 * (1.0 - i * 0.04), 0.015])
            make_obj(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -1.86
    z_tail = 0.04

    # Center Telson
    bm_t = bmesh.new()
    bmesh.ops.create_uvsphere(bm_t, u_segments=16, v_segments=12, radius=1.0)
    for v in bm_t.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.20 * (1.0 - y * 0.4), y * 0.26 + y_tail - 0.18, z * 0.025 + z_tail))
    make_obj(bm_t, "Telson", mat_shell)

    # Layered Uropods (Fan Blades)
    for side in [-1, 1]:
        bm_u1 = bmesh.new()
        bmesh.ops.create_uvsphere(bm_u1, u_segments=16, v_segments=12, radius=1.0)
        rot1 = Euler((0, 0, math.radians(side * 25))).to_matrix()
        for v in bm_u1.verts:
            pt = Vector((v.co.x * 0.18, v.co.y * 0.28, v.co.z * 0.02))
            v.co = rot1 @ pt + Vector((side * 0.14, y_tail - 0.16, z_tail))
        make_obj(bm_u1, f"Uropod_Inner_{side}", mat_shell)

        bm_u2 = bmesh.new()
        bmesh.ops.create_uvsphere(bm_u2, u_segments=16, v_segments=12, radius=1.0)
        rot2 = Euler((0, 0, math.radians(side * 48))).to_matrix()
        for v in bm_u2.verts:
            pt = Vector((v.co.x * 0.20, v.co.y * 0.30, v.co.z * 0.02))
            v.co = rot2 @ pt + Vector((side * 0.25, y_tail - 0.12, z_tail - 0.01))
        make_obj(bm_u2, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. DISTINCT UNEQUAL CHELAE (CLAWS)
    # Right (+X): Crusher Claw (Bulky, broad, rounded tip)
    # Left (-X): Cutter Claw (Sleek, elongated, sharp serrated edge)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        sign = side
        p0 = Vector((sign * 0.26, 0.85, 0.18))
        p1 = Vector((sign * 0.50, 1.15, 0.22))
        p2 = Vector((sign * 0.62, 1.45, 0.24))

        # Arm segments
        bm_arm = bmesh.new()
        r_arm1 = 0.10 if is_crusher else 0.075
        r_arm2 = 0.13 if is_crusher else 0.09
        add_tube(bm_arm, [p0, p1, p2], [r_arm1, r_arm1 * 1.2, r_arm2])
        make_obj(bm_arm, f"Claw_Arm_{side}", mat_shell)

        # Palm Body
        bm_palm = bmesh.new()
        p_palm = Vector((sign * 0.68, 1.90, 0.26))
        bmesh.ops.create_uvsphere(bm_palm, u_segments=24, v_segments=16, radius=1.0)
        
        sx = 0.36 if is_crusher else 0.20
        sy = 0.50 if is_crusher else 0.44
        sz = 0.25 if is_crusher else 0.14

        for v in bm_palm.verts:
            vx, vy, vz = v.co.x, v.co.y, v.co.z
            if vx * sign > 0:
                vx *= 1.30 if is_crusher else 1.10
            v.co = Vector((vx * sx + p_palm.x, vy * sy + p_palm.y, vz * sz + p_palm.z))
        make_obj(bm_palm, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger (Propodus) - curving inward
        bm_ff = bmesh.new()
        ff_pts = []
        n_f = 10
        for k in range(n_f):
            t = k / (n_f - 1)
            fx = p_palm.x + sign * (0.06 - 0.14 * (t**1.4))
            fy = p_palm.y + sy + (0.55 if is_crusher else 0.70) * t
            fz = p_palm.z - 0.04 * t
            ff_pts.append(Vector((fx, fy, fz)))
        
        ff_rads = [ (0.13 if is_crusher else 0.08) * (1.0 - 0.75 * (k/(n_f-1))) for k in range(n_f) ]
        add_tube(bm_ff, ff_pts, ff_rads)
        make_obj(bm_ff, f"Claw_FF_{side}", mat_shell)

        # Movable Finger (Dactylus)
        bm_mf = bmesh.new()
        mf_pts = []
        for k in range(n_f):
            t = k / (n_f - 1)
            mx = p_palm.x - sign * (0.12 - 0.04 * (t**1.4))
            my = p_palm.y + sy * 0.8 + (0.52 if is_crusher else 0.65) * t
            mz = p_palm.z - 0.04 * t
            mf_pts.append(Vector((mx, my, mz)))

        mf_rads = [ (0.11 if is_crusher else 0.07) * (1.0 - 0.75 * (k/(n_f-1))) for k in range(n_f) ]
        add_tube(bm_mf, mf_pts, mf_rads)
        make_obj(bm_mf, f"Claw_MF_{side}", mat_shell)

        # White Tips & Crusher/Cutter Teeth
        bm_tips = bmesh.new()
        s1 = bmesh.ops.create_uvsphere(bm_tips, u_segments=10, v_segments=8, radius=0.038 if is_crusher else 0.024)
        bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(ff_pts[-1]), verts=s1['verts'])
        s2 = bmesh.ops.create_uvsphere(bm_tips, u_segments=10, v_segments=8, radius=0.034 if is_crusher else 0.022)
        bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(mf_pts[-1]), verts=s2['verts'])

        if is_crusher:
            # Rounded heavy crusher teeth
            for k in range(1, 5):
                t = k / 5.0
                idx = int(t * (n_f - 1))
                pos = ff_pts[idx].lerp(mf_pts[idx], 0.35)
                st = bmesh.ops.create_uvsphere(bm_tips, u_segments=8, v_segments=8, radius=0.038)
                bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(pos), verts=st['verts'])
        else:
            # Fine cutting teeth
            for k in range(1, 8):
                t = k / 8.0
                idx = int(t * (n_f - 1))
                pos = ff_pts[idx].lerp(mf_pts[idx], 0.35)
                st = bmesh.ops.create_cone(bm_tips, cap_ends=True, radius1=0.015, radius2=0.003, depth=0.035, segments=6)
                bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(pos), verts=st['verts'])

        make_obj(bm_tips, f"Claw_Tips_{side}", mat_tip)

    build_claw(1, True)   # Right Crusher
    build_claw(-1, False) # Left Cutter

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS)
    # ---------------------------------------------------------
    y_legs = [0.62, 0.32, 0.02, -0.28]
    for idx, y_l in enumerate(y_legs):
        for side in [-1, 1]:
            bm_leg = bmesh.new()
            p0 = Vector((side * 0.22, y_l, 0.12))
            p1 = Vector((side * 0.48, y_l + 0.04, 0.20))
            p2 = Vector((side * 0.66, y_l - 0.06, -0.04))
            p3 = Vector((side * 0.74, y_l - 0.14, -0.22))

            add_tube(bm_leg, [p0, p1, p2, p3], [0.042, 0.034, 0.022, 0.008])

            s1 = bmesh.ops.create_uvsphere(bm_leg, u_segments=8, v_segments=8, radius=0.038)
            bmesh.ops.transform(bm_leg, matrix=Matrix.Translation(p1), verts=s1['verts'])
            s2 = bmesh.ops.create_uvsphere(bm_leg, u_segments=8, v_segments=8, radius=0.028)
            bmesh.ops.transform(bm_leg, matrix=Matrix.Translation(p2), verts=s2['verts'])

            make_obj(bm_leg, f"Leg_{idx}_{side}", mat_shell)

    # ---------------------------------------------------------
    # JOIN ALL OBJECTS INTO A SINGLE MESH
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = created_objs[0]
    bpy.ops.object.join()

    final_obj = bpy.context.view_layer.objects.active
    final_obj.name = "Lobster"
    final_obj.location = (0, 0, 0)

    return final_obj

build_lobster()