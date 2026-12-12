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

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    # Carapace main body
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
        # Eye stalk
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.04, radius2=0.03, depth=0.25, segments=10)
        rot_eye = Euler((math.radians(60), 0, math.radians(side * 25))).to_matrix()
        for v in bm.verts:
            v.co = rot_eye @ v.co + Vector((side * 0.18, 1.65, 0.38))
        make_object(bm, f"Eye_Stalk_{side}", mat_joint)

        # Eyeball bulb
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

        # Side Pleura plates
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            bmesh.ops.create_cone(bm_pl, cap_ends=True, radius1=0.18 * (1.0 - i * 0.05), radius2=0.02, depth=0.32, segments=10)
            rot_pl = Euler((math.radians(10), math.radians(side * 35), math.radians(-side * 15))).to_matrix()
            for v in bm_pl.verts:
                v.co = rot_pl @ v.co + Vector((side * (scale_x * 0.85), y_center - 0.05, z_center - 0.15))
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -0.65 - 6 * 0.40
    z_tail = 0.22 - 6 * 0.04 - (6 * 0.025)**1.5

    # Telson (Central paddle)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.25 * (1.0 - (y+1)*0.3), y * 0.35 + y_tail - 0.3, z * 0.05 + z_tail))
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
            pt = Vector((v.co.x * 0.24, v.co.y * 0.40, v.co.z * 0.04))
            v.co = rot_u2 @ pt + Vector((side * 0.30, y_tail - 0.25, z_tail - 0.03))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (LARGE CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        # Merus (Upper arm segment)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.12, radius2=0.16, depth=0.6, segments=12)
        rot_m = Euler((math.radians(30), math.radians(side * 40), math.radians(side * 20))).to_matrix()
        for v in bm.verts:
            v.co = rot_m @ v.co + Vector((side * 0.55, 1.0, 0.1))
        make_object(bm, f"Claw_Merus_{side}", mat_shell)

        # Carpus (Wrist joint)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * 0.18, v.co.y * 0.25, v.co.z * 0.18)) + Vector((side * 0.82, 1.45, 0.25))
        make_object(bm, f"Claw_Carpus_{side}", mat_shell)

        # Propodus (Palm)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        sx = 0.34 if is_crusher else 0.24
        sy = 0.55
        sz = 0.26 if is_crusher else 0.18
        
        rot_p = Euler((math.radians(-10), 0, math.radians(-side * 15))).to_matrix()
        palm_center = Vector((side * 0.85, 2.15, 0.32))

        for v in bm.verts:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side < 0):
                pt.x *= 1.35
            v.co = rot_p @ pt + palm_center
        make_object(bm, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.14 if is_crusher else 0.09, radius2=0.03, depth=0.75, segments=12)
        rot_ff = Euler((math.radians(85), math.radians(-side * 15), math.radians(-side * 20))).to_matrix()
        ff_pos = palm_center + Vector((side * 0.08, 0.75, -0.02))
        for v in bm.verts:
            v.co = rot_ff @ v.co + ff_pos
        make_object(bm, f"Claw_FixedFinger_{side}", mat_shell)

        # Movable Dactylus
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.12 if is_crusher else 0.08, radius2=0.025, depth=0.70, segments=12)
        rot_d = Euler((math.radians(85), math.radians(side * 10), math.radians(-side * 5))).to_matrix()
        d_pos = palm_center + Vector((-side * 0.12, 0.72, -0.01))
        for v in bm.verts:
            v.co = rot_d @ v.co + d_pos
        make_object(bm, f"Claw_Dactylus_{side}", mat_shell)

        # White-tipped pincers & internal teeth
        if is_crusher:
            # Crusher molars/tubercles
            for k in range(4):
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=8, v_segments=8, radius=0.045)
                t_pos = palm_center + Vector((-side * 0.02, 0.65 + k * 0.16, -0.02))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            # Cutting edge serrations
            for k in range(8):
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.02, radius2=0.005, depth=0.05, segments=6)
                t_pos = palm_center + Vector((0, 0.60 + k * 0.08, -0.02))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        # White tip on movable pincer
        bm_tip = bmesh.new()
        bmesh.ops.create_uvsphere(bm_tip, u_segments=8, v_segments=8, radius=0.04)
        tip_pos = palm_center + Vector((side * 0.02, 1.35, -0.05))
        for v in bm_tip.verts:
            v.co += tip_pos
        make_object(bm_tip, f"Claw_Tip_{side}", mat_tip)

    build_claw(1, True)   # Right side (+X): Crusher Claw (Larger, rounded)
    build_claw(-1, False)  # Left side (-X): Cutter Claw (Smaller, sleek)

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS OF PEREIOPODS)
    # ---------------------------------------------------------
    y_legs = [0.45, 0.20, -0.05, -0.30]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            # Upper segment (Merus/Carus)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.045, radius2=0.035, depth=0.45, segments=8)
            rot_l1 = Euler((math.radians(-10), math.radians(side * 55), 0)).to_matrix()
            p1 = Vector((side * 0.38, y_leg, 0.05))
            for v in bm.verts:
                v.co = rot_l1 @ v.co + p1 + Vector((side * 0.18, 0, -0.08))
            make_object(bm, f"Leg_{idx}_Seg1_{side}", mat_joint)

            # Lower segment (Propodus)
            p2 = p1 + Vector((side * 0.36, -0.04, -0.22))
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.035, radius2=0.025, depth=0.45, segments=8)
            rot_l2 = Euler((math.radians(20), math.radians(side * 20), 0)).to_matrix()
            for v in bm.verts:
                v.co = rot_l2 @ v.co + p2 + Vector((side * 0.08, -0.05, -0.18))
            make_object(bm, f"Leg_{idx}_Seg2_{side}", mat_shell)

            # Foot/Dactylus (resting on ground)
            p3 = p2 + Vector((side * 0.16, -0.10, -0.35))
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.025, radius2=0.008, depth=0.25, segments=8)
            rot_l3 = Euler((math.radians(35), math.radians(-side * 10), 0)).to_matrix()
            for v in bm.verts:
                v.co = rot_l3 @ v.co + p3 + Vector((side * 0.03, -0.05, -0.08))
            make_object(bm, f"Leg_{idx}_Seg3_{side}", mat_tip if idx < 2 else mat_shell)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Long primary antenna rising upward and sweeping back
        ant_pts = [
            Vector((side * 0.18, 1.70, 0.38)),
            Vector((side * 0.38, 1.95, 0.58)),
            Vector((side * 0.65, 1.70, 0.85)),
            Vector((side * 0.90, 0.40, 0.95)),
            Vector((side * 1.15, -1.20, 0.75)),
            Vector((side * 1.30, -2.80, 0.45))
        ]
        for k in range(len(ant_pts) - 1):
            p_start = ant_pts[k]
            p_end = ant_pts[k+1]
            vec = p_end - p_start
            dist = vec.length
            r1 = 0.032 * (1.0 - k * 0.15)
            r2 = 0.032 * (1.0 - (k+1) * 0.15)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=dist, segments=8)
            rot_ant = Vector((0, 0, 1)).rotation_difference(vec).to_matrix()
            mid = (p_start + p_end) / 2.0
            for v in bm.verts:
                v.co = rot_ant @ v.co + mid
            make_object(bm, f"Antenna_{side}_seg_{k}", mat_shell)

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