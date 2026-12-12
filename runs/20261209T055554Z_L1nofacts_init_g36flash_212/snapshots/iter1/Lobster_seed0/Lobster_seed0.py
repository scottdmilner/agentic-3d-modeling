import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def create_lobster():
    # Clear existing mesh objects in the scene
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # ---------------------------------------------------------
    # MATERIALS SETUP
    # ---------------------------------------------------------
    mat_shell = bpy.data.materials.new(name="Lobster_Shell")
    mat_shell.use_nodes = True
    bsdf = mat_shell.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.52, 0.11, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.6
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.6
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.35

    mat_joint = bpy.data.materials.new(name="Lobster_Joint")
    mat_joint.use_nodes = True
    bsdf_j = mat_joint.node_tree.nodes.get("Principled BSDF")
    if bsdf_j:
        bsdf_j.inputs["Base Color"].default_value = (0.75, 0.35, 0.15, 1.0)
        bsdf_j.inputs["Roughness"].default_value = 0.4

    mat_tip = bpy.data.materials.new(name="Lobster_Tip")
    mat_tip.use_nodes = True
    bsdf_t = mat_tip.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.92, 0.88, 0.78, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.3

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

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_n = y * 1.0 + 0.6
        t = (y_n - 0.6) / 1.0
        
        cos_val = math.cos(t * 1.2)
        w_factor = math.pow(max(0.0, cos_val), 0.7) if abs(t * 1.2) < math.pi / 2 else 0.3
        x_n = x * 0.68 * (0.6 + 0.5 * w_factor)
        z_n = z * 0.52 * (0.6 + 0.5 * w_factor)
        if z_n < 0:
            z_n *= 0.65
        dist_cg = abs(y_n - 0.8)
        if dist_cg < 0.25:
            indent = (1.0 - dist_cg / 0.25) * 0.03
            x_n *= (1.0 - indent)
            z_n *= (1.0 - indent)
        v.co = Vector((float(x_n), float(y_n), float(z_n + 0.15)))
    make_object(bm, "Carapace", mat_shell)

    # Central Rostrum Spike
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.10, radius2=0.01, depth=0.9, segments=12)
    rot_ros = Euler((math.radians(82), 0, 0)).to_matrix()
    for v in bm.verts:
        v.co = rot_ros @ v.co + Vector((0, 1.95, 0.42))
    make_object(bm, "Rostrum", mat_shell)

    # Lateral Rostrum Spines
    for side in [-1, 1]:
        for offset_y in [1.75, 1.95]:
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.025, radius2=0.005, depth=0.15, segments=8)
            rot_sp = Euler((math.radians(45), 0, math.radians(side * 40))).to_matrix()
            for v in bm.verts:
                v.co = rot_sp @ v.co + Vector((side * 0.08, offset_y, 0.40))
            make_object(bm, f"Rostrum_Spine_{side}_{offset_y}", mat_shell)

    # ---------------------------------------------------------
    # 2. EYES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.04, radius2=0.03, depth=0.25, segments=10)
        rot_eye = Euler((math.radians(60), 0, math.radians(side * 25))).to_matrix()
        for v in bm.verts:
            v.co = rot_eye @ v.co + Vector((side * 0.18, 1.65, 0.38))
        make_object(bm, f"Eye_Stalk_{side}", mat_joint)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.065)
        eye_pos = rot_eye @ Vector((0, 0, 0.14)) + Vector((side * 0.18, 1.65, 0.38))
        for v in bm.verts:
            v.co += eye_pos
        make_object(bm, f"Eyeball_{side}", mat_eye)

    # ---------------------------------------------------------
    # 3. ABDOMEN (OVERLAPPING SEMI-CYLINDRICAL SHELL PLATES)
    # ---------------------------------------------------------
    for i in range(6):
        bm = bmesh.new()
        y_center = -0.45 - i * 0.30
        z_center = 0.20 - i * 0.035
        width = 0.62 * (1.0 - i * 0.04)
        height = 0.36 * (1.0 - i * 0.04)
        length = 0.36  # Overlaps the 0.30 spacing between segments

        bmesh.ops.create_cone(bm, cap_ends=True, radius1=1.0, radius2=1.0, depth=length, segments=16)
        rot_x = Euler((math.radians(90), 0, 0)).to_matrix()
        for v in bm.verts:
            v.co = rot_x @ v.co

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            y_rel = max(-1.0, min(1.0, y / (length / 2.0)))  # -1.0 (front) to +1.0 (rear)
            w_t = width * (1.0 + y_rel * 0.06)
            h_t = height * (1.0 + y_rel * 0.04)

            x_n = x * w_t
            if z >= 0:
                z_n = z * h_t
            else:
                z_n = z * h_t * 0.45

            if y_rel > 0.7:
                lip = (y_rel - 0.7) / 0.3 * 0.025
                x_n *= (1.0 + lip)
                z_n += lip

            v.co = Vector((float(x_n), float(y + y_center), float(z_n + z_center)))

        make_object(bm, f"Abdomen_Seg_{i}", mat_shell)

        # Overlapping Pleura (Side Armor Flaps)
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            bmesh.ops.create_cone(bm_pl, cap_ends=True, radius1=0.16 * (1.0 - i * 0.04), radius2=0.015, depth=0.35, segments=10)
            rot_pl = Euler((math.radians(15), math.radians(side * 40), math.radians(-side * 20))).to_matrix()
            pos_pl = Vector((side * (width * 0.82), y_center - 0.04, z_center - 0.12))
            for v in bm_pl.verts:
                v.co = rot_pl @ v.co + pos_pl
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -0.45 - 6 * 0.30
    z_tail = 0.20 - 6 * 0.035

    # Telson (Central paddle)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        w = 0.28 * (1.0 + (y + 1.0) * 0.25)
        v.co = Vector((x * w, y * 0.32 + y_tail - 0.25, z * 0.04 + z_tail))
    make_object(bm, "Telson", mat_shell)

    # Uropods (Lateral fan blades)
    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, 0, math.radians(side * 25))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.36, v.co.z * 0.03))
            v.co = rot_u1 @ pt + Vector((side * 0.16, y_tail - 0.22, z_tail - 0.01))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, 0, math.radians(side * 50))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.25, v.co.y * 0.38, v.co.z * 0.03))
            v.co = rot_u2 @ pt + Vector((side * 0.28, y_tail - 0.20, z_tail - 0.02))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL ARTICULATED CHELAE (LARGE FRONT CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        p_start = Vector((side * 0.35, 0.95, 0.15))
        p_end = Vector((side * 0.75, 1.35, 0.25))
        vec_m = p_end - p_start

        # Merus (Upper Arm)
        bm_m = bmesh.new()
        r1 = 0.15 if is_crusher else 0.12
        r2 = 0.17 if is_crusher else 0.13
        bmesh.ops.create_cone(bm_m, cap_ends=True, radius1=r1, radius2=r2, depth=vec_m.length, segments=12)
        rot_m = Vector((0, 0, 1)).rotation_difference(vec_m).to_matrix()
        mid_m = (p_start + p_end) / 2.0
        for v in bm_m.verts:
            v.co = rot_m @ v.co + mid_m
        make_object(bm_m, f"Claw_Merus_{side}", mat_shell)

        # Carpus (Wrist Joint)
        p_carpus = p_end + Vector((side * 0.12, 0.20, 0.05))
        bm_c = bmesh.new()
        bmesh.ops.create_uvsphere(bm_c, u_segments=14, v_segments=10, radius=1.0)
        r_c = 0.22 if is_crusher else 0.17
        for v in bm_c.verts:
            v.co = Vector((v.co.x * r_c * 1.1, v.co.y * r_c * 1.3, v.co.z * r_c)) + p_carpus
        make_object(bm_c, f"Claw_Carpus_{side}", mat_shell)

        # Propodus (Palm + Fixed Finger)
        p_palm_base = p_carpus + Vector((side * 0.08, 0.20, 0.05))
        bm_prop = bmesh.new()
        length_prop = 1.3 if is_crusher else 1.2
        bmesh.ops.create_cone(bm_prop, cap_ends=True, radius1=1.0, radius2=1.0, depth=length_prop, segments=16)
        rot_y = Euler((math.radians(90), 0, 0)).to_matrix()
        for v in bm_prop.verts:
            v.co = rot_y @ v.co

        palm_w = 0.38 if is_crusher else 0.27
        palm_h = 0.26 if is_crusher else 0.18
        claw_rot = Euler((math.radians(-10), math.radians(side * 10), math.radians(-side * 25))).to_matrix()

        for v in bm_prop.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            t = max(0.0, min(1.0, (y + length_prop / 2.0) / length_prop))

            if t < 0.45:
                t_p = t / 0.45
                shape = math.sin(t_p * math.pi * 0.8 + 0.3)
                x_n = x * palm_w * shape
                z_n = z * palm_h * shape
                y_n = y
            else:
                t_f = max(0.0, min(1.0, (t - 0.45) / 0.55))
                shape_w = palm_w * 0.7 * (1.0 - 0.82 * t_f)
                shape_h = palm_h * 0.7 * (1.0 - 0.80 * t_f)
                x_offset = side * 0.15 * t_f
                z_offset = -0.04 * t_f
                x_curve = -side * 0.12 * math.pow(t_f, 1.5)

                x_n = x * shape_w + x_offset + x_curve
                z_n = z * shape_h + z_offset
                y_n = y

            v.co = claw_rot @ Vector((float(x_n), float(y_n), float(z_n))) + p_palm_base
        make_object(bm_prop, f"Claw_Propodus_{side}", mat_shell)

        # Dactylus (Movable Finger hinged at Palm base socket)
        bm_dac = bmesh.new()
        length_dac = 0.75 if is_crusher else 0.70
        bmesh.ops.create_cone(bm_dac, cap_ends=True, radius1=1.0, radius2=1.0, depth=length_dac, segments=12)
        for v in bm_dac.verts:
            v.co = rot_y @ v.co

        dac_w = 0.16 if is_crusher else 0.11
        dac_h = 0.18 if is_crusher else 0.13
        dac_hinge = p_palm_base + claw_rot @ Vector((-side * 0.12, 0.05, 0.02))

        for v in bm_dac.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            t = max(0.0, min(1.0, (y + length_dac / 2.0) / length_dac))

            shape_w = dac_w * (1.0 - 0.75 * t)
            shape_h = dac_h * (1.0 - 0.75 * t)
            x_curve = side * 0.18 * math.pow(t, 1.2)
            z_curve = -0.02 * t

            x_n = x * shape_w + x_curve
            z_n = z * shape_h + z_curve
            y_n = y

            v.co = claw_rot @ Vector((float(x_n), float(y_n), float(z_n))) + dac_hinge
        make_object(bm_dac, f"Claw_Dactylus_{side}", mat_shell)

        # Teeth & White Tips
        if is_crusher:
            for k in range(4):
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=8, v_segments=8, radius=0.045 - k * 0.005)
                t_pos = p_palm_base + claw_rot @ Vector((0.0, 0.15 + k * 0.15, -0.02))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            for k in range(8):
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.02, radius2=0.005, depth=0.05, segments=6)
                t_pos = p_palm_base + claw_rot @ Vector((0.0, 0.10 + k * 0.08, -0.02))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        bm_tip1 = bmesh.new()
        bmesh.ops.create_uvsphere(bm_tip1, u_segments=8, v_segments=8, radius=0.035)
        tip1_pos = p_palm_base + claw_rot @ Vector((side * 0.02, 0.62, -0.04))
        for v in bm_tip1.verts:
            v.co += tip1_pos
        make_object(bm_tip1, f"Claw_Tip_{side}", mat_tip)

    build_claw(1, True)    # Right side (+X): Crusher Claw
    build_claw(-1, False)  # Left side (-X): Cutter Claw

    # ---------------------------------------------------------
    # 6. WALKING LEGS (ATTACHED AT CARAPACE UNDERSIDE)
    # ---------------------------------------------------------
    y_leg_bases = [0.65, 0.40, 0.15, -0.10]
    for idx, y_base in enumerate(y_leg_bases):
        for side in [-1, 1]:
            p_attach = Vector((side * 0.26, y_base, 0.08))

            # Base Coxa joint
            bm_coxa = bmesh.new()
            bmesh.ops.create_uvsphere(bm_coxa, u_segments=10, v_segments=8, radius=0.065)
            for v in bm_coxa.verts:
                v.co += p_attach
            make_object(bm_coxa, f"Leg_{idx}_Coxa_{side}", mat_joint)

            # Segment 1: Merus
            p_knee = p_attach + Vector((side * 0.35, -0.03, 0.02))
            vec1 = p_knee - p_attach
            bm_s1 = bmesh.new()
            bmesh.ops.create_cone(bm_s1, cap_ends=True, radius1=0.05, radius2=0.04, depth=vec1.length, segments=8)
            rot1 = Vector((0, 0, 1)).rotation_difference(vec1).to_matrix()
            mid1 = (p_attach + p_knee) / 2.0
            for v in bm_s1.verts:
                v.co = rot1 @ v.co + mid1
            make_object(bm_s1, f"Leg_{idx}_Seg1_{side}", mat_shell)

            # Knee joint
            bm_knee = bmesh.new()
            bmesh.ops.create_uvsphere(bm_knee, u_segments=8, v_segments=8, radius=0.048)
            for v in bm_knee.verts:
                v.co += p_knee
            make_object(bm_knee, f"Leg_{idx}_Knee_{side}", mat_joint)

            # Segment 2: Carpus/Propodus
            p_ankle = p_knee + Vector((side * 0.22, -0.08, -0.32))
            vec2 = p_ankle - p_knee
            bm_s2 = bmesh.new()
            bmesh.ops.create_cone(bm_s2, cap_ends=True, radius1=0.04, radius2=0.028, depth=vec2.length, segments=8)
            rot2 = Vector((0, 0, 1)).rotation_difference(vec2).to_matrix()
            mid2 = (p_knee + p_ankle) / 2.0
            for v in bm_s2.verts:
                v.co = rot2 @ v.co + mid2
            make_object(bm_s2, f"Leg_{idx}_Seg2_{side}", mat_shell)

            # Segment 3: Dactylus / Foot tip
            p_foot = p_ankle + Vector((side * 0.08, -0.08, -0.15))
            vec3 = p_foot - p_ankle
            bm_s3 = bmesh.new()
            bmesh.ops.create_cone(bm_s3, cap_ends=True, radius1=0.028, radius2=0.008, depth=vec3.length, segments=8)
            rot3 = Vector((0, 0, 1)).rotation_difference(vec3).to_matrix()
            mid3 = (p_ankle + p_foot) / 2.0
            for v in bm_s3.verts:
                v.co = rot3 @ v.co + mid3
            make_object(bm_s3, f"Leg_{idx}_Seg3_{side}", mat_tip if idx < 2 else mat_shell)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        pts = [
            Vector((side * 0.16, 1.70, 0.38)),
            Vector((side * 0.35, 1.95, 0.58)),
            Vector((side * 0.65, 1.65, 0.85)),
            Vector((side * 0.95, 0.30, 0.95)),
            Vector((side * 1.20, -1.20, 0.75)),
            Vector((side * 1.35, -2.70, 0.45))
        ]
        for k in range(len(pts) - 1):
            p1, p2 = pts[k], pts[k+1]
            v_dir = p2 - p1
            dist = v_dir.length
            r1 = 0.030 * (1.0 - k * 0.16)
            r2 = 0.030 * (1.0 - (k+1) * 0.16)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=dist, segments=8)
            rot = Vector((0, 0, 1)).rotation_difference(v_dir).to_matrix()
            mid = (p1 + p2) / 2.0
            for v in bm.verts:
                v.co = rot @ v.co + mid
            make_object(bm, f"Antenna_{side}_{k}", mat_shell)

        for sub in [-1, 1]:
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.016, radius2=0.005, depth=0.42, segments=6)
            rot = Euler((math.radians(72 + sub * 10), 0, math.radians(side * 12 + sub * 8))).to_matrix()
            pos = Vector((side * 0.06 + sub * 0.03, 1.85, 0.40))
            for v in bm.verts:
                v.co = rot @ v.co + pos
            make_object(bm, f"Antennule_{side}_{sub}", mat_joint)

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