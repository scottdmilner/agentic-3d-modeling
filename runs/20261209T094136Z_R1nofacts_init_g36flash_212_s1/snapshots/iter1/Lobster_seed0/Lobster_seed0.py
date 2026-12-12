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

    def add_tube_segment(bm, p_start, p_end, r1, r2, segments=12):
        vec = p_end - p_start
        length = vec.length
        if length < 1e-5:
            return
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=length, segments=segments)
        rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix()
        mid = (p_start + p_end) / 2.0
        for v in res['verts']:
            v.co = rot @ v.co + mid

    def add_joint_sphere(bm, pos, radius, segments=10):
        res = bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments, radius=radius)
        for v in res['verts']:
            v.co += pos

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_new = y * 1.35
        x_new = x * 0.70
        z_new = z * 0.58
        if y_new > 0:
            t = y_new / 1.35
            x_new *= (1.0 - 0.25 * t)
            z_new *= (1.0 - 0.20 * t)
        else:
            t = -y_new / 1.35
            x_new *= (1.0 - 0.12 * t)
        if z_new < 0:
            z_new *= 0.65
        v.co = Vector((x_new, y_new + 0.3, z_new + 0.25))
    make_object(bm, "Carapace", mat_shell)

    # Central Rostrum Spike
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.12, radius2=0.01, depth=0.85, segments=12)
    rot_ros = Euler((math.radians(80), 0, 0)).to_matrix()
    for v in bm.verts:
        v.co = rot_ros @ v.co + Vector((0, 1.95, 0.42))
    make_object(bm, "Rostrum", mat_shell)

    # Lateral Rostrum Spines
    for side in [-1, 1]:
        for offset_y in [1.8, 2.0]:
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
    # 3. ABDOMEN & TAIL FAN
    # ---------------------------------------------------------
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        
        y_center = -0.65 - i * 0.40
        z_center = 0.22 - i * 0.04 - (i * 0.025)**1.5
        scale_x = 0.60 * (1.0 - i * 0.05)
        scale_y = 0.25
        scale_z = 0.38 * (1.0 - i * 0.04)

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z < 0:
                z *= 0.5
            v.co = Vector((x * scale_x, y * scale_y + y_center, z * scale_z + z_center))
        make_object(bm, f"Abdomen_Seg_{i}", mat_shell)

        for side in [-1, 1]:
            bm_pl = bmesh.new()
            bmesh.ops.create_cone(bm_pl, cap_ends=True, radius1=0.18 * (1.0 - i * 0.05), radius2=0.02, depth=0.32, segments=10)
            rot_pl = Euler((math.radians(10), math.radians(side * 35), math.radians(-side * 15))).to_matrix()
            for v in bm_pl.verts:
                v.co = rot_pl @ v.co + Vector((side * (scale_x * 0.85), y_center - 0.05, z_center - 0.15))
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    y_tail = -0.65 - 6 * 0.40
    z_tail = 0.22 - 6 * 0.04 - (6 * 0.025)**1.5

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.25 * (1.0 - (y+1)*0.3), y * 0.35 + y_tail - 0.3, z * 0.05 + z_tail))
    make_object(bm, "Telson", mat_shell)

    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, 0, math.radians(side * 22))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.38, v.co.z * 0.04))
            v.co = rot_u1 @ pt + Vector((side * 0.18, y_tail - 0.28, z_tail - 0.02))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, 0, math.radians(side * 45))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.24, v.co.y * 0.40, v.co.z * 0.04))
            v.co = rot_u2 @ pt + Vector((side * 0.30, y_tail - 0.25, z_tail - 0.03))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. UNEQUAL CHELAE (CONTINUOUSLY CONNECTED CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        bm = bmesh.new()

        # Chain of points from inside carapace to claw tip
        p_base = Vector((side * 0.25, 1.15, 0.15))
        p_merus = Vector((side * 0.58, 1.45, 0.18))
        p_carpus = Vector((side * 0.72, 1.80, 0.22))
        p_palm = Vector((side * 0.80, 2.25, 0.25))

        # Merus segment
        add_tube_segment(bm, p_base, p_merus, 0.09, 0.11, segments=12)
        add_joint_sphere(bm, p_merus, 0.12, segments=10)

        # Carpus segment
        add_tube_segment(bm, p_merus, p_carpus, 0.11, 0.14, segments=12)
        add_joint_sphere(bm, p_carpus, 0.15, segments=10)

        # Palm (Propodus main bulb)
        res_p = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        sx = 0.36 if is_crusher else 0.24
        sy = 0.55
        sz = 0.28 if is_crusher else 0.20
        rot_p = Euler((math.radians(-10), 0, math.radians(-side * 15))).to_matrix()
        
        for v in res_p['verts']:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side < 0):
                pt.x *= 1.35
            v.co = rot_p @ pt + p_palm

        make_object(bm, f"Claw_Main_{side}", mat_shell)

        # Fixed Finger & Movable Finger (Seamlessly extending from Palm)
        p_ff_base = Vector((side * 0.74, 2.50, 0.25))
        p_ff_mid = Vector((side * 0.72, 2.90, 0.22))
        p_ff_tip = Vector((side * 0.70, 3.25, 0.18))

        p_d_base = Vector((side * 0.86, 2.50, 0.25))
        p_d_mid = Vector((side * 0.84, 2.88, 0.22))
        p_d_tip = Vector((side * 0.75, 3.22, 0.18))

        bm_f = bmesh.new()
        # Fixed finger
        add_tube_segment(bm_f, p_ff_base, p_ff_mid, 0.11, 0.06, segments=12)
        add_joint_sphere(bm_f, p_ff_mid, 0.062, segments=10)
        add_tube_segment(bm_f, p_ff_mid, p_ff_tip, 0.06, 0.02, segments=12)
        add_joint_sphere(bm_f, p_ff_tip, 0.025, segments=8)

        # Movable Dactylus
        add_tube_segment(bm_f, p_d_base, p_d_mid, 0.10, 0.055, segments=12)
        add_joint_sphere(bm_f, p_d_mid, 0.058, segments=10)
        add_tube_segment(bm_f, p_d_mid, p_d_tip, 0.055, 0.02, segments=12)
        add_joint_sphere(bm_f, p_d_tip, 0.025, segments=8)
        make_object(bm_f, f"Claw_Fingers_{side}", mat_shell)

        # Teeth & Pincer tips
        bm_t = bmesh.new()
        if is_crusher:
            for k in range(5):
                t_val = k / 4.0
                pos_t = p_ff_base.lerp(p_ff_tip, t_val) + Vector((side * 0.04, 0, -0.01))
                add_joint_sphere(bm_t, pos_t, 0.045 - k * 0.004, segments=8)
        else:
            for k in range(9):
                t_val = k / 8.0
                p1 = p_ff_base.lerp(p_ff_tip, t_val)
                p2 = p1 + Vector((side * 0.02, 0, -0.04))
                add_tube_segment(bm_t, p1, p2, 0.018, 0.005, segments=6)

        # Embedded white tips on finger ends
        add_joint_sphere(bm_t, p_ff_tip, 0.030, segments=8)
        add_joint_sphere(bm_t, p_d_tip, 0.030, segments=8)
        make_object(bm_t, f"Claw_Teeth_{side}", mat_tip)

    build_claw(1, True)   # Right side (+X): Crusher Claw
    build_claw(-1, False)  # Left side (-X): Cutter Claw

    # ---------------------------------------------------------
    # 5. WALKING LEGS (ATTACHED TO CEPHALOTHORAX UNDERSIDE)
    # ---------------------------------------------------------
    y_legs = [0.45, 0.20, -0.05, -0.30]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            bm = bmesh.new()
            # Root firmly inside carapace underside (Z = 0.12)
            p0 = Vector((side * 0.22, y_leg, 0.12))
            p1 = Vector((side * 0.55, y_leg + 0.04, 0.02))
            p2 = Vector((side * 0.52, y_leg - 0.06, -0.24))
            p3 = Vector((side * 0.40, y_leg - 0.12, -0.42))

            # Continuous leg segments
            add_tube_segment(bm, p0, p1, 0.050, 0.038, segments=8)
            add_joint_sphere(bm, p1, 0.042, segments=8)
            add_tube_segment(bm, p1, p2, 0.038, 0.028, segments=8)
            add_joint_sphere(bm, p2, 0.030, segments=8)
            add_tube_segment(bm, p3 if idx < 2 else p2, p3, 0.028, 0.010, segments=8)
            add_joint_sphere(bm, p3, 0.012, segments=6)

            # Small pincer tips on front walking legs
            if idx < 2:
                p_pincer1 = p3 + Vector((side * 0.03, 0.04, -0.03))
                p_pincer2 = p3 + Vector((side * 0.01, 0.04, -0.05))
                add_tube_segment(bm, p3, p_pincer1, 0.010, 0.003, segments=6)
                add_tube_segment(bm, p3, p_pincer2, 0.010, 0.003, segments=6)

            make_object(bm, f"Leg_{idx}_{side}", mat_shell if idx >= 2 else mat_joint)

    # ---------------------------------------------------------
    # 6. ANTENNAE & ANTENNULES (CONTINUOUS HIGH-RES WHIPS)
    # ---------------------------------------------------------
    for side in [-1, 1]:
        bm = bmesh.new()
        N_ANT = 32
        ant_nodes = []
        for k in range(N_ANT + 1):
            t = k / N_ANT
            x = side * (0.14 + 0.65 * t + 0.35 * (t**2))
            y = 1.82 + 0.45 * math.sin(t * math.pi * 0.7) - 4.2 * (t**1.7)
            z = 0.40 + 0.75 * math.sin(t * math.pi * 0.55) - 0.15 * t
            ant_nodes.append(Vector((x, y, z)))

        for k in range(N_ANT):
            t_curr = k / N_ANT
            t_next = (k + 1) / N_ANT
            r1 = 0.032 * (1.0 - 0.88 * t_curr) + 0.004
            r2 = 0.032 * (1.0 - 0.88 * t_next) + 0.004
            add_tube_segment(bm, ant_nodes[k], ant_nodes[k+1], r1, r2, segments=8)
            add_joint_sphere(bm, ant_nodes[k], r1 * 1.05, segments=6)
        
        make_object(bm, f"Antenna_{side}", mat_shell)

        # Short branched antennules
        for sub, angle_offset in [(-1, -12), (1, 12)]:
            bm_a = bmesh.new()
            N_SUB = 12
            ant_sub_nodes = []
            for k in range(N_SUB + 1):
                t = k / N_SUB
                x = side * (0.06 + 0.12 * t) + sub * 0.04 * t
                y = 1.86 + 0.50 * t
                z = 0.38 + 0.22 * t + 0.04 * math.sin(t * math.pi)
                ant_sub_nodes.append(Vector((x, y, z)))

            for k in range(N_SUB):
                t_curr = k / N_SUB
                t_next = (k + 1) / N_SUB
                r1 = 0.018 * (1.0 - 0.75 * t_curr) + 0.003
                r2 = 0.018 * (1.0 - 0.75 * t_next) + 0.003
                add_tube_segment(bm_a, ant_sub_nodes[k], ant_sub_nodes[k+1], r1, r2, segments=6)
                add_joint_sphere(bm_a, ant_sub_nodes[k], r1 * 1.05, segments=6)

            make_object(bm_a, f"Antennule_{side}_{sub}", mat_joint)

    # ---------------------------------------------------------
    # FINAL UNIFICATION INTO SINGLE OBJECT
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