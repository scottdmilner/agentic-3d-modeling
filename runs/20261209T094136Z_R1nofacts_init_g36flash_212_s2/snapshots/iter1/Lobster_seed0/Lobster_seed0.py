import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def create_lobster():
    # ---------------------------------------------------------
    # CLEAR EXISTING SCENE
    # ---------------------------------------------------------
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

    def create_tube_segment(p1, p2, r1, r2, name, material=mat_shell, segments=12):
        """Creates a continuous tapered tube segment anchored between p1 and p2."""
        vec = p2 - p1
        dist = vec.length
        if dist < 1e-5:
            return None
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=dist, segments=segments)
        rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix()
        mid = (p1 + p2) / 2.0
        for v in bm.verts:
            v.co = rot @ v.co + mid
        return make_object(bm, name, material)

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    # Carapace main body
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_new = y * 1.35
        x_new = x * 0.68
        z_new = z * 0.55
        if y_new > 0:
            t = y_new / 1.35
            x_new *= (1.0 - 0.25 * t)
            z_new *= (1.0 - 0.18 * t)
        else:
            t = -y_new / 1.35
            x_new *= (1.0 - 0.10 * t)
        if z_new < 0:
            z_new *= 0.60  # Flatten underside
        v.co = Vector((x_new, y_new + 0.3, z_new + 0.25))
    make_object(bm, "Carapace", mat_shell)

    # Central Rostrum Spike
    p_rostrum_base = Vector((0, 1.65, 0.38))
    p_rostrum_tip = Vector((0, 2.50, 0.50))
    create_tube_segment(p_rostrum_base, p_rostrum_tip, 0.11, 0.01, "Rostrum", mat_shell, segments=12)

    # Lateral Rostrum Spines
    for side in [-1, 1]:
        for offset_y in [1.85, 2.05]:
            p_sp_base = Vector((side * 0.07, offset_y, 0.40))
            p_sp_tip = Vector((side * 0.16, offset_y + 0.12, 0.44))
            create_tube_segment(p_sp_base, p_sp_tip, 0.025, 0.005, f"Rostrum_Spine_{side}_{offset_y}", mat_shell, segments=8)

    # ---------------------------------------------------------
    # 2. EYES (ANCHORED INTO HEAD SOCKETS)
    # ---------------------------------------------------------
    for side in [-1, 1]:
        p_socket = Vector((side * 0.15, 1.62, 0.38))
        p_eyeball = Vector((side * 0.26, 1.78, 0.42))
        # Eye stalk bridging head socket and eyeball
        create_tube_segment(p_socket, p_eyeball, 0.045, 0.035, f"Eye_Stalk_{side}", mat_joint, segments=10)

        # Eyeball bulb
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.065)
        for v in bm.verts:
            v.co += p_eyeball
        make_object(bm, f"Eyeball_{side}", mat_eye)

    # ---------------------------------------------------------
    # 3. ABDOMEN (6 OVERLAPPING TERGITES WITH PLEURA)
    # ---------------------------------------------------------
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        
        y_center = -0.60 - i * 0.36
        z_center = 0.25 - i * 0.05 - 0.015 * (i ** 1.3)
        scale_x = 0.58 * (1.0 - i * 0.05)
        scale_y = 0.24
        scale_z = 0.35 * (1.0 - i * 0.04)

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            # Flared rear lip to create shell overlap over next segment
            if y < 0:
                flare = 1.0 + 0.18 * (-y)
                x *= flare
                z *= flare
            if z < 0:
                z *= 0.5  # Tuck in underside
            v.co = Vector((x * scale_x, y * scale_y + y_center, z * scale_z + z_center))

        make_object(bm, f"Abdomen_Seg_{i}", mat_shell)

        # Side Pleura plates (flanged shell shields)
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            bmesh.ops.create_cone(bm_pl, cap_ends=True, radius1=0.18 * (1.0 - i * 0.05), radius2=0.02, depth=0.34, segments=10)
            rot_pl = Euler((math.radians(15), math.radians(side * 35), math.radians(-side * 15))).to_matrix()
            pleura_pos = Vector((side * (scale_x * 0.78), y_center - 0.04, z_center - 0.12))
            for v in bm_pl.verts:
                v.co = rot_pl @ v.co + pleura_pos
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -0.60 - 6 * 0.36
    z_tail = 0.25 - 6 * 0.05 - 0.015 * (6 ** 1.3)

    # Telson (Central paddle)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.26 * (1.0 - (y+1)*0.3), y * 0.35 + y_tail - 0.30, z * 0.05 + z_tail))
    make_object(bm, "Telson", mat_shell)

    # Uropods (Lateral fan blades)
    for side in [-1, 1]:
        # Inner uropod blade
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, 0, math.radians(side * 22))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.38, v.co.z * 0.04))
            v.co = rot_u1 @ pt + Vector((side * 0.18, y_tail - 0.28, z_tail - 0.02))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        # Outer uropod blade
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, 0, math.radians(side * 45))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.25, v.co.y * 0.40, v.co.z * 0.04))
            v.co = rot_u2 @ pt + Vector((side * 0.30, y_tail - 0.25, z_tail - 0.03))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (FULLY ARTICULATED FRONT CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        # Connected 3D keypoints from carapace to claw tip
        p_body = Vector((side * 0.28, 1.10, 0.12))      # Anchored inside carapace
        p_merus_end = Vector((side * 0.62, 1.45, 0.20)) # Outer elbow joint
        p_wrist = Vector((side * 0.72, 1.80, 0.28))     # Carpus wrist joint
        p_palm = Vector((side * 0.76, 2.30, 0.30))      # Palm center

        # Coxa & Merus (Upper arm limb)
        create_tube_segment(p_body, p_merus_end, 0.11, 0.14, f"Claw_Merus_{side}", mat_shell, segments=12)

        # Carpus (Wrist joint)
        create_tube_segment(p_merus_end, p_wrist, 0.14, 0.16, f"Claw_Carpus_{side}", mat_shell, segments=12)

        # Propodus (Palm shell)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        sx = 0.36 if is_crusher else 0.24
        sy = 0.58
        sz = 0.28 if is_crusher else 0.20
        
        rot_p = Euler((math.radians(-10), 0, math.radians(-side * 12))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side < 0):
                pt.x *= 1.30  # Bulky crusher crest
            v.co = rot_p @ pt + p_palm
        make_object(bm, f"Claw_Palm_{side}", mat_shell)

        # Finger start/end keypoints anchored continuous to palm
        p_fixed_base = p_palm + Vector((side * 0.04, 0.35, -0.02))
        p_fixed_tip = p_palm + Vector((side * 0.02, 1.05, -0.06))
        
        p_dact_base = p_palm + Vector((-side * 0.10, 0.35, 0.01))
        p_dact_tip = p_palm + Vector((-side * 0.02, 1.02, -0.05))

        # Fixed Finger
        r_f_base = 0.14 if is_crusher else 0.09
        create_tube_segment(p_fixed_base, p_fixed_tip, r_f_base, 0.025, f"Claw_FixedFinger_{side}", mat_shell, segments=12)

        # Movable Dactylus
        r_d_base = 0.12 if is_crusher else 0.08
        create_tube_segment(p_dact_base, p_dact_tip, r_d_base, 0.02, f"Claw_Dactylus_{side}", mat_shell, segments=12)

        # Internal Teeth & Serrations along the gripping edge
        if is_crusher:
            for k in range(5):
                t_factor = 0.2 + k * 0.15
                t_pos = p_fixed_base.lerp(p_fixed_tip, t_factor) + Vector((-side * 0.04, 0, 0))
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=8, v_segments=8, radius=0.045 - k * 0.004)
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            for k in range(9):
                t_factor = 0.15 + k * 0.09
                t_pos = p_fixed_base.lerp(p_fixed_tip, t_factor) + Vector((side * 0.02, 0, 0))
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.02, radius2=0.005, depth=0.04, segments=6)
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        # Pale white tips on dactylus & fixed finger tips
        for f_name, p_tip in [("Dactylus", p_dact_tip), ("Fixed", p_fixed_tip)]:
            bm_tip = bmesh.new()
            bmesh.ops.create_uvsphere(bm_tip, u_segments=8, v_segments=8, radius=0.038)
            for v in bm_tip.verts:
                v.co += p_tip
            make_object(bm_tip, f"Claw_Tip_{f_name}_{side}", mat_tip)

    build_claw(1, True)   # Right side (+X): Crusher Claw (Larger, rounded)
    build_claw(-1, False)  # Left side (-X): Cutter Claw (Smaller, sleek)

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS ANCHORED INTO UNDERSIDE CARAPACE)
    # ---------------------------------------------------------
    y_legs = [0.45, 0.15, -0.15, -0.45]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            # Keypoints for 3-segment walking leg anchored inside body
            p0 = Vector((side * 0.28, y_leg, 0.08))               # Anchored inside carapace ventral body
            p1 = Vector((side * 0.60, y_leg + 0.02, 0.04))         # Upper joint out
            p2 = Vector((side * 0.78, y_leg - 0.08, -0.22))        # Lower leg joint downward
            p3 = Vector((side * 0.85, y_leg - 0.16, -0.45))        # Foot tip on ground

            # Segment 1: Merus (attached to body)
            create_tube_segment(p0, p1, 0.05, 0.04, f"Leg_{idx}_Seg1_{side}", mat_joint, segments=8)

            # Segment 2: Carpus/Propodus
            create_tube_segment(p1, p2, 0.04, 0.03, f"Leg_{idx}_Seg2_{side}", mat_shell, segments=8)

            # Segment 3: Dactylus/Foot
            create_tube_segment(p2, p3, 0.03, 0.01, f"Leg_{idx}_Seg3_{side}", mat_tip if idx < 2 else mat_shell, segments=8)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES (ANCHORED INTO HEAD)
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Long primary antenna rising upward and sweeping back
        ant_pts = [
            Vector((side * 0.14, 1.65, 0.38)),  # Head anchor base
            Vector((side * 0.25, 1.88, 0.48)),  # Peduncle base joint
            Vector((side * 0.42, 2.05, 0.62)),  # Sweeping outwards
            Vector((side * 0.70, 1.70, 0.88)),  # Rising up
            Vector((side * 1.00, 0.30, 0.98)),  # Arching over thorax
            Vector((side * 1.20, -1.30, 0.80)), # Over abdomen
            Vector((side * 1.35, -2.90, 0.50))  # Tail tip reach
        ]
        for k in range(len(ant_pts) - 1):
            p_start = ant_pts[k]
            p_end = ant_pts[k+1]
            r1 = 0.035 * (1.0 - k * 0.13)
            r2 = 0.035 * (1.0 - (k+1) * 0.13)
            create_tube_segment(p_start, p_end, max(r1, 0.006), max(r2, 0.005), f"Antenna_{side}_seg_{k}", mat_shell, segments=8)

        # Short branched antennules
        p_antennule_base = Vector((side * 0.06, 1.78, 0.42))
        p_antennule_mid = Vector((side * 0.09, 2.05, 0.52))
        create_tube_segment(p_antennule_base, p_antennule_mid, 0.02, 0.012, f"Antennule_Base_{side}", mat_joint, segments=6)

        for sub, p_sub_tip in enumerate([
            Vector((side * 0.14, 2.38, 0.62)),
            Vector((side * 0.03, 2.35, 0.58))
        ]):
            create_tube_segment(p_antennule_mid, p_sub_tip, 0.012, 0.004, f"Antennule_Fork_{side}_{sub}", mat_joint, segments=6)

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