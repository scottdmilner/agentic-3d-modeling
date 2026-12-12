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
        bsdf.inputs["Base Color"].default_value = (0.52, 0.11, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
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
        bsdf_j.inputs["Base Color"].default_value = (0.75, 0.35, 0.15, 1.0)
        bsdf_j.inputs["Roughness"].default_value = 0.4

    # Pincer Tips & Teeth (Creamy pale white)
    mat_tip = bpy.data.materials.new(name="Lobster_Tip")
    mat_tip.use_nodes = True
    bsdf_t = mat_tip.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.92, 0.88, 0.78, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.3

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

    def create_tube(p1, p2, r1, r2, segments=12):
        bm = bmesh.new()
        vec = p2 - p1
        length = vec.length
        if length < 1e-5:
            return bm
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=length, segments=segments)
        rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix()
        mid = (p1 + p2) * 0.5
        for v in bm.verts:
            v.co = rot @ v.co + mid
        return bm

    def create_joint_bulb(p, radius, scale_vec=Vector((1, 1, 1))):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=radius)
        for v in bm.verts:
            v.co = Vector((v.co.x * scale_vec.x, v.co.y * scale_vec.y, v.co.z * scale_vec.z)) + p
        return bm

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_new = y * 1.35
        x_new = x * 0.68
        z_new = z * 0.55
        if y_new > 0:
            t = y_new / 1.35
            x_new *= (1.0 - 0.22 * t)
            z_new *= (1.0 - 0.18 * t)
        else:
            t = -y_new / 1.35
            x_new *= (1.0 - 0.10 * t)
        if z_new < 0:
            z_new *= 0.70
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
    # 3. ABDOMEN (6 SEGMENTS WITH PLEURA)
    # ---------------------------------------------------------
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        
        y_center = -0.65 - i * 0.38
        z_center = 0.22 - i * 0.04 - (i * 0.025)**1.5
        scale_x = 0.58 * (1.0 - i * 0.04)
        scale_y = 0.24
        scale_z = 0.36 * (1.0 - i * 0.03)

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z < 0:
                z *= 0.55
            v.co = Vector((x * scale_x, y * scale_y + y_center, z * scale_z + z_center))

        make_object(bm, f"Abdomen_Seg_{i}", mat_shell)

        # Side Pleura plates
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            bmesh.ops.create_cone(bm_pl, cap_ends=True, radius1=0.16 * (1.0 - i * 0.04), radius2=0.02, depth=0.32, segments=10)
            rot_pl = Euler((math.radians(15), math.radians(side * 35), math.radians(-side * 15))).to_matrix()
            pleura_base = Vector((side * (scale_x * 0.80), y_center - 0.04, z_center - 0.10))
            for v in bm_pl.verts:
                v.co = rot_pl @ v.co + pleura_base
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -0.65 - 6 * 0.38
    z_tail = 0.22 - 6 * 0.04 - (6 * 0.025)**1.5

    # Telson (Central paddle)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.24 * (1.0 - (y+1)*0.25), y * 0.35 + y_tail - 0.28, z * 0.04 + z_tail))
    make_object(bm, "Telson", mat_shell)

    # Uropods (Lateral fan blades)
    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, 0, math.radians(side * 22))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.38, v.co.z * 0.04))
            v.co = rot_u1 @ pt + Vector((side * 0.16, y_tail - 0.26, z_tail - 0.01))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, 0, math.radians(side * 45))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.24, v.co.y * 0.40, v.co.z * 0.04))
            v.co = rot_u2 @ pt + Vector((side * 0.28, y_tail - 0.23, z_tail - 0.02))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (INTEGRATED CONTINUOUS ARMS & CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        # Key joint positions along the continuous arm chain
        p_base = Vector((side * 0.22, 1.05, 0.18))    # Embedded deep inside carapace belly
        p_coxa = Vector((side * 0.42, 1.22, 0.18))    # First arm extension outward
        p_merus = Vector((side * 0.65, 1.48, 0.22))   # Elbow joint
        p_carpus = Vector((side * 0.74, 1.85, 0.28))  # Wrist joint
        p_palm = Vector((side * 0.70, 2.38, 0.30))    # Palm center

        # Segment 1: Coxa / Basis tube & joint
        make_object(create_tube(p_base, p_coxa, 0.09, 0.11), f"Arm_Coxa_{side}", mat_joint)
        make_object(create_joint_bulb(p_coxa, 0.115), f"Arm_Joint1_{side}", mat_shell)

        # Segment 2: Merus tube & joint
        make_object(create_tube(p_coxa, p_merus, 0.11, 0.13), f"Arm_Merus_{side}", mat_shell)
        make_object(create_joint_bulb(p_merus, 0.135), f"Arm_Joint2_{side}", mat_shell)

        # Segment 3: Carpus tube & socket
        make_object(create_tube(p_merus, p_carpus, 0.13, 0.15), f"Arm_Carpus_{side}", mat_shell)
        make_object(create_joint_bulb(p_carpus, 0.155), f"Arm_Joint3_{side}", mat_shell)

        # Propodus (Palm) - Seamlessly overlapping Carpus socket
        bm_palm = bmesh.new()
        bmesh.ops.create_uvsphere(bm_palm, u_segments=24, v_segments=16, radius=1.0)
        sx = 0.34 if is_crusher else 0.22
        sy = 0.55
        sz = 0.28 if is_crusher else 0.18

        rot_p = Euler((math.radians(-10), 0, math.radians(-side * 15))).to_matrix()
        for v in bm_palm.verts:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side < 0):
                pt.x *= 1.35
            v.co = rot_p @ pt + p_palm
        make_object(bm_palm, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger (Extending from palm)
        bm_ff = bmesh.new()
        r_base_ff = 0.15 if is_crusher else 0.10
        bmesh.ops.create_cone(bm_ff, cap_ends=True, radius1=r_base_ff, radius2=0.025, depth=0.80, segments=14)
        rot_ff = Euler((math.radians(82), math.radians(-side * 12), math.radians(-side * 18))).to_matrix()
        ff_pos = p_palm + Vector((side * 0.06, 0.72, -0.02))
        for v in bm_ff.verts:
            v.co = rot_ff @ v.co + ff_pos
        make_object(bm_ff, f"Claw_FixedFinger_{side}", mat_shell)

        # Movable Dactylus (Hinged finger)
        bm_d = bmesh.new()
        r_base_d = 0.13 if is_crusher else 0.08
        bmesh.ops.create_cone(bm_d, cap_ends=True, radius1=r_base_d, radius2=0.02, depth=0.75, segments=14)
        rot_d = Euler((math.radians(82), math.radians(side * 8), math.radians(-side * 6))).to_matrix()
        d_pos = p_palm + Vector((-side * 0.10, 0.70, -0.01))
        for v in bm_d.verts:
            v.co = rot_d @ v.co + d_pos
        make_object(bm_d, f"Claw_Dactylus_{side}", mat_shell)

        # Internal Teeth / Tubercle Rows
        if is_crusher:
            for k in range(5):
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=8, v_segments=8, radius=0.045 - k * 0.004)
                t_pos = p_palm + Vector((-side * 0.02, 0.60 + k * 0.14, -0.02))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            for k in range(9):
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.018, radius2=0.005, depth=0.04, segments=6)
                t_pos = p_palm + Vector((0, 0.58 + k * 0.07, -0.02))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        # White-tipped Pincer Highlights
        for p_offset in [Vector((side * 0.03, 1.38, -0.05)), Vector((-side * 0.05, 1.36, -0.04))]:
            bm_tip = bmesh.new()
            bmesh.ops.create_uvsphere(bm_tip, u_segments=8, v_segments=8, radius=0.035)
            tip_pos = p_palm + p_offset
            for v in bm_tip.verts:
                v.co += tip_pos
            make_object(bm_tip, f"Claw_Tip_{side}", mat_tip)

    build_claw(1, True)    # Right (+X): Large Crusher Claw
    build_claw(-1, False)   # Left (-X): Sleek Cutter Claw

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS OF ATTACHED PEREIOPODS)
    # ---------------------------------------------------------
    y_legs = [0.55, 0.30, 0.05, -0.20]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            # Anchor point deep inside the ventral carapace shell
            p0 = Vector((side * 0.22, y_leg, 0.12))
            # Merus apex (knee curving up and outward)
            p1 = Vector((side * 0.48, y_leg + 0.04 - idx * 0.02, 0.18))
            # Carpus joint (pointing down and out)
            p2 = Vector((side * 0.62, y_leg - 0.05, -0.05))
            # Dactylus foot (resting on ground)
            p3 = Vector((side * 0.52, y_leg - 0.12, -0.22))

            # Upper segment (Coxa/Merus)
            make_object(create_tube(p0, p1, 0.048, 0.04), f"Leg_{idx}_Seg1_{side}", mat_joint)
            make_object(create_joint_bulb(p1, 0.044), f"Leg_{idx}_Joint1_{side}", mat_joint)

            # Middle segment (Carpus/Propodus)
            make_object(create_tube(p1, p2, 0.04, 0.03), f"Leg_{idx}_Seg2_{side}", mat_shell)
            make_object(create_joint_bulb(p2, 0.034), f"Leg_{idx}_Joint2_{side}", mat_shell)

            # Lower segment & clawed foot (Dactylus)
            make_object(create_tube(p2, p3, 0.03, 0.012), f"Leg_{idx}_Seg3_{side}", mat_tip if idx < 2 else mat_shell)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Long sweeping primary antennae
        ant_pts = [
            Vector((side * 0.14, 1.70, 0.38)),
            Vector((side * 0.35, 1.95, 0.58)),
            Vector((side * 0.65, 1.65, 0.85)),
            Vector((side * 0.90, 0.30, 0.92)),
            Vector((side * 1.15, -1.30, 0.70)),
            Vector((side * 1.30, -2.80, 0.40))
        ]
        for k in range(len(ant_pts) - 1):
            p_start = ant_pts[k]
            p_end = ant_pts[k+1]
            r1 = 0.032 * (1.0 - k * 0.15)
            r2 = 0.032 * (1.0 - (k+1) * 0.15)
            make_object(create_tube(p_start, p_end, r1, r2, segments=8), f"Antenna_{side}_seg_{k}", mat_shell)

        # Short branched antennules
        for sub in [-1, 1]:
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.018, radius2=0.005, depth=0.45, segments=6)
            rot_an = Euler((math.radians(70 + sub * 10), 0, math.radians(side * 12 + sub * 8))).to_matrix()
            for v in bm.verts:
                v.co = rot_an @ v.co + Vector((side * 0.06 + sub * 0.03, 1.85, 0.40))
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