import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def create_lobster():
    # Clear existing mesh objects in the scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # ---------------------------------------------------------
    # MATERIALS SETUP
    # ---------------------------------------------------------
    # Main Shell (Warm reddish-brown with smooth glossy sheen)
    mat_shell = bpy.data.materials.new(name="Lobster_Shell")
    mat_shell.use_nodes = True
    bsdf = mat_shell.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.48, 0.09, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.6
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.6
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.35

    # Joints & Flexible Membranes (Lighter orange-brown)
    mat_joint = bpy.data.materials.new(name="Lobster_Joint")
    mat_joint.use_nodes = True
    bsdf_j = mat_joint.node_tree.nodes.get("Principled BSDF")
    if bsdf_j:
        bsdf_j.inputs["Base Color"].default_value = (0.70, 0.28, 0.10, 1.0)
        bsdf_j.inputs["Roughness"].default_value = 0.40

    # Pincer Tips & Teeth (Creamy pale white)
    mat_tip = bpy.data.materials.new(name="Lobster_Tip")
    mat_tip.use_nodes = True
    bsdf_t = mat_tip.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.92, 0.88, 0.78, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.30

    # Eyes (Dark glossy black)
    mat_eye = bpy.data.materials.new(name="Lobster_Eye")
    mat_eye.use_nodes = True
    bsdf_e = mat_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf_e.inputs["Roughness"].default_value = 0.05

    created_objs = []

    def make_object(bm, name, material=mat_shell):
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        for poly in mesh.polygons:
            poly.use_smooth = True
        if material:
            obj.data.materials.append(material)
        created_objs.append(obj)
        return obj

    def add_cylinder_segment(bm, p1, p2, r1, r2, segments=12):
        vec = p2 - p1
        length = vec.length
        if length < 1e-5:
            return
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=length, segments=segments)
        rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix().to_4x4()
        mid = (p1 + p2) * 0.5
        trans = Matrix.Translation(mid)
        bmesh.ops.transform(bm, matrix=trans @ rot, verts=res['verts'])

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_new = y * 1.25 + 0.4
        x_new = x * 0.55
        z_new = z * 0.42 + 0.28
        if y > 0:
            x_new *= (1.0 - 0.25 * y)
            z_new *= (1.0 - 0.15 * y)
        else:
            x_new *= (1.0 + 0.10 * y)
        if z < 0:
            z_new *= 0.75
        v.co = Vector((x_new, y_new, z_new))
    make_object(bm, "Carapace", mat_shell)

    # Rostrum
    bm = bmesh.new()
    add_cylinder_segment(bm, Vector((0, 1.30, 0.35)), Vector((0, 1.85, 0.38)), 0.09, 0.01)
    # Lateral rostrum spines
    for side in [-1, 1]:
        add_cylinder_segment(bm, Vector((side * 0.06, 1.50, 0.36)), Vector((side * 0.12, 1.62, 0.38)), 0.025, 0.005)
        add_cylinder_segment(bm, Vector((side * 0.05, 1.65, 0.37)), Vector((side * 0.09, 1.75, 0.39)), 0.02, 0.005)
    make_object(bm, "Rostrum", mat_shell)

    # ---------------------------------------------------------
    # 2. EYES & ANTENNAE
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Eye stalk & eyeball
        bm_eye = bmesh.new()
        p_eye_base = Vector((side * 0.12, 1.35, 0.32))
        p_eye_top = Vector((side * 0.22, 1.50, 0.35))
        add_cylinder_segment(bm_eye, p_eye_base, p_eye_top, 0.04, 0.03)
        make_object(bm_eye, f"Eye_Stalk_{side}", mat_joint)

        bm_ball = bmesh.new()
        ball = bmesh.ops.create_uvsphere(bm_ball, u_segments=12, v_segments=10, radius=0.055)
        bmesh.ops.transform(bm_ball, matrix=Matrix.Translation(p_eye_top), verts=ball['verts'])
        make_object(bm_ball, f"Eyeball_{side}", mat_eye)

        # Primary Antenna (sweeping curved back over body)
        bm_ant = bmesh.new()
        num_pts = 16
        pts = []
        for k in range(num_pts):
            t = k / (num_pts - 1)
            x = side * (0.12 + 0.55 * t + 0.25 * t**2)
            y = 1.30 + 0.20 * t - 2.60 * t**2
            z = 0.35 + 0.55 * math.sin(math.pi * t) + 0.10 * (1.0 - t)
            pts.append(Vector((x, y, z)))
        for k in range(num_pts - 1):
            t1 = k / (num_pts - 1)
            t2 = (k + 1) / (num_pts - 1)
            r1 = 0.028 * (1.0 - 0.70 * t1)
            r2 = 0.028 * (1.0 - 0.70 * t2)
            add_cylinder_segment(bm_ant, pts[k], pts[k+1], r1, r2, segments=8)
        make_object(bm_ant, f"Antenna_{side}", mat_shell)

        # Short branched antennules
        bm_an = bmesh.new()
        p_an_base = Vector((side * 0.06, 1.42, 0.34))
        add_cylinder_segment(bm_an, p_an_base, p_an_base + Vector((side * 0.04, 0.25, 0.08)), 0.018, 0.005)
        add_cylinder_segment(bm_an, p_an_base, p_an_base + Vector((-side * 0.02, 0.28, 0.05)), 0.015, 0.005)
        make_object(bm_an, f"Antennule_{side}", mat_joint)

    # ---------------------------------------------------------
    # 3. ABDOMEN & PLEURA
    # ---------------------------------------------------------
    for i in range(6):
        y_c = -0.20 - i * 0.28
        z_c = 0.24 - i * 0.035
        sx = 0.46 * (1.0 - i * 0.04)
        sy = 0.18
        sz = 0.22

        bm_seg = bmesh.new()
        bmesh.ops.create_uvsphere(bm_seg, u_segments=24, v_segments=16, radius=1.0)
        for v in bm_seg.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z < 0:
                z *= 0.55
            v.co = Vector((x * sx, y * sy + y_c, z * sz + z_c))
        make_object(bm_seg, f"Abdomen_Seg_{i}", mat_shell)

        # Side Pleura plates
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            p1 = Vector((side * (sx * 0.75), y_c, z_c - 0.02))
            p2 = Vector((side * (sx * 0.95 + 0.08), y_c - 0.04, z_c - 0.18))
            add_cylinder_segment(bm_pl, p1, p2, 0.10 * (1.0 - i * 0.04), 0.02)
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -1.85
    z_tail = 0.05

    # Telson
    bm_t = bmesh.new()
    bmesh.ops.create_uvsphere(bm_t, u_segments=16, v_segments=12, radius=1.0)
    for v in bm_t.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.22 * (1.0 - y * 0.4), y * 0.25 + y_tail - 0.20, z * 0.03 + z_tail))
    make_object(bm_t, "Telson", mat_shell)

    # Uropods
    for side in [-1, 1]:
        # Inner blade
        bm_u1 = bmesh.new()
        bmesh.ops.create_uvsphere(bm_u1, u_segments=16, v_segments=12, radius=1.0)
        rot1 = Euler((0, 0, math.radians(side * 22))).to_matrix()
        for v in bm_u1.verts:
            pt = Vector((v.co.x * 0.18, v.co.y * 0.28, v.co.z * 0.025))
            v.co = rot1 @ pt + Vector((side * 0.15, y_tail - 0.18, z_tail))
        make_object(bm_u1, f"Uropod_Inner_{side}", mat_shell)

        # Outer blade
        bm_u2 = bmesh.new()
        bmesh.ops.create_uvsphere(bm_u2, u_segments=16, v_segments=12, radius=1.0)
        rot2 = Euler((0, 0, math.radians(side * 42))).to_matrix()
        for v in bm_u2.verts:
            pt = Vector((v.co.x * 0.20, v.co.y * 0.30, v.co.z * 0.025))
            v.co = rot2 @ pt + Vector((side * 0.26, y_tail - 0.15, z_tail - 0.01))
        make_object(bm_u2, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (LARGE CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        p0 = Vector((side * 0.28, 0.85, 0.18))
        p1 = Vector((side * 0.52, 1.15, 0.22))
        p2 = Vector((side * 0.65, 1.42, 0.25))

        # Merus & Carpus Arm segments
        bm_arm = bmesh.new()
        add_cylinder_segment(bm_arm, p0, p1, 0.08, 0.11)
        s1 = bmesh.ops.create_uvsphere(bm_arm, u_segments=12, v_segments=10, radius=0.11)
        bmesh.ops.transform(bm_arm, matrix=Matrix.Translation(p1), verts=s1['verts'])
        add_cylinder_segment(bm_arm, p1, p2, 0.11, 0.13)
        s2 = bmesh.ops.create_uvsphere(bm_arm, u_segments=12, v_segments=10, radius=0.13)
        bmesh.ops.transform(bm_arm, matrix=Matrix.Translation(p2), verts=s2['verts'])
        make_object(bm_arm, f"Claw_Arm_{side}", mat_shell)

        # Palm Body
        bm_palm = bmesh.new()
        p_palm_center = Vector((side * 0.70, 1.85, 0.28))
        bmesh.ops.create_uvsphere(bm_palm, u_segments=20, v_segments=16, radius=1.0)

        sx = 0.30 if is_crusher else 0.20
        sy = 0.45
        sz = 0.22 if is_crusher else 0.15

        for v in bm_palm.verts:
            vx, vy, vz = v.co.x, v.co.y, v.co.z
            if is_crusher and (vx * side > 0):
                vx *= 1.3
            v.co = Vector((vx * sx + p_palm_center.x, vy * sy + p_palm_center.y, vz * sz + p_palm_center.z))
        make_object(bm_palm, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger
        bm_ff = bmesh.new()
        p_ff_start = p_palm_center + Vector((side * 0.08, 0.40, 0.0))
        p_ff_end = p_palm_center + Vector((side * 0.04, 1.05, -0.04))
        add_cylinder_segment(bm_ff, p_ff_start, p_ff_end, 0.12 if is_crusher else 0.08, 0.025)
        make_object(bm_ff, f"Claw_FF_{side}", mat_shell)

        # Movable Finger (Dactylus)
        bm_mf = bmesh.new()
        p_mf_start = p_palm_center + Vector((-side * 0.10, 0.38, 0.0))
        p_mf_end = p_palm_center + Vector((-side * 0.02, 1.02, -0.04))
        add_cylinder_segment(bm_mf, p_mf_start, p_mf_end, 0.10 if is_crusher else 0.07, 0.020)
        make_object(bm_mf, f"Claw_MF_{side}", mat_shell)

        # White Pincer Tips & Teeth
        bm_tips = bmesh.new()
        t1 = bmesh.ops.create_uvsphere(bm_tips, u_segments=10, v_segments=8, radius=0.035)
        bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(p_ff_end), verts=t1['verts'])
        t2 = bmesh.ops.create_uvsphere(bm_tips, u_segments=10, v_segments=8, radius=0.030)
        bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(p_mf_end), verts=t2['verts'])

        if is_crusher:
            for k in range(4):
                factor = (k + 1) / 5.0
                pos = p_ff_start.lerp(p_ff_end, factor) + Vector((-side * 0.04, 0, 0))
                st = bmesh.ops.create_uvsphere(bm_tips, u_segments=8, v_segments=8, radius=0.035)
                bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(pos), verts=st['verts'])
        else:
            for k in range(7):
                factor = (k + 1) / 8.0
                pos = p_ff_start.lerp(p_ff_end, factor) + Vector((-side * 0.025, 0, 0))
                st = bmesh.ops.create_cone(bm_tips, cap_ends=True, radius1=0.018, radius2=0.005, depth=0.04, segments=6)
                bmesh.ops.transform(bm_tips, matrix=Matrix.Translation(pos), verts=st['verts'])

        make_object(bm_tips, f"Claw_Tips_{side}", mat_tip)

    build_claw(1, True)   # Right (+X): Crusher Claw
    build_claw(-1, False)  # Left (-X): Cutter Claw

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS OF PEREIOPODS)
    # ---------------------------------------------------------
    y_legs = [0.65, 0.35, 0.05, -0.25]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            bm_leg = bmesh.new()
            p0 = Vector((side * 0.22, y_leg, 0.12))
            p1 = Vector((side * 0.48, y_leg + 0.04, 0.22))
            p2 = Vector((side * 0.68, y_leg - 0.05, -0.02))
            p3 = Vector((side * 0.78, y_leg - 0.12, -0.22))

            # Connected leg chain
            add_cylinder_segment(bm_leg, p0, p1, 0.045, 0.038)
            add_cylinder_segment(bm_leg, p1, p2, 0.038, 0.025)
            add_cylinder_segment(bm_leg, p2, p3, 0.025, 0.010)

            # Joint spherical knees
            s1 = bmesh.ops.create_uvsphere(bm_leg, u_segments=10, v_segments=8, radius=0.042)
            bmesh.ops.transform(bm_leg, matrix=Matrix.Translation(p1), verts=s1['verts'])

            s2 = bmesh.ops.create_uvsphere(bm_leg, u_segments=10, v_segments=8, radius=0.030)
            bmesh.ops.transform(bm_leg, matrix=Matrix.Translation(p2), verts=s2['verts'])

            make_object(bm_leg, f"Leg_{idx}_{side}", mat_shell)

    # ---------------------------------------------------------
    # FINAL ASSEMBLY & UNIFICATION
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = created_objs[0]
    bpy.ops.object.join()

    main_obj = bpy.context.view_layer.objects.active
    main_obj.name = "Lobster"
    main_obj.location = (0, 0, 0)

    return main_obj

create_lobster()