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
    # Main Shell (Warm reddish-brown with realistic specularity and clearcoat)
    mat_shell = bpy.data.materials.new(name="Lobster_Shell")
    mat_shell.use_nodes = True
    bsdf = mat_shell.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.48, 0.09, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.65
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.65
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.4

    # Joints & Flexible Soft Membranes (Lighter orange-brown)
    mat_joint = bpy.data.materials.new(name="Lobster_Joint")
    mat_joint.use_nodes = True
    bsdf_j = mat_joint.node_tree.nodes.get("Principled BSDF")
    if bsdf_j:
        bsdf_j.inputs["Base Color"].default_value = (0.72, 0.30, 0.12, 1.0)
        bsdf_j.inputs["Roughness"].default_value = 0.45

    # Pincer Tips & Teeth (Creamy pale white/ivory)
    mat_tip = bpy.data.materials.new(name="Lobster_Tip")
    mat_tip.use_nodes = True
    bsdf_t = mat_tip.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.92, 0.88, 0.76, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.25

    # Eyes (Glossy dark black)
    mat_eye = bpy.data.materials.new(name="Lobster_Eye")
    mat_eye.use_nodes = True
    bsdf_e = mat_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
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

    def add_tube_segment(bm, p1, p2, r1, r2, segments=12):
        vec = p2 - p1
        dist = vec.length
        if dist < 1e-5:
            return
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=dist, segments=segments)
        mid = (p1 + p2) / 2.0
        rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix()
        for v in res['verts']:
            v.co = rot @ v.co + mid

    def add_sphere(bm, pos, radius, u=10, v=8):
        res = bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=radius)
        for v_elem in res['verts']:
            v_elem.co += pos
        return res

    # ---------------------------------------------------------
    # 1. CEPHALOTHORAX (CARAPACE & ROSTRUM)
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Shape into carapace body
        y_new = y * 1.35
        x_new = x * 0.68
        z_new = z * 0.55
        
        # Taper head end and flare gill chambers slightly
        if y_new > 0:
            t = y_new / 1.35
            x_new *= (1.0 - 0.28 * t)
            z_new *= (1.0 - 0.22 * t)
        else:
            t = -y_new / 1.35
            x_new *= (1.0 + 0.08 * t)
        
        # Flatten underside (ventral region)
        if z_new < 0:
            z_new *= 0.65

        v.co = Vector((x_new, y_new + 0.35, z_new + 0.15))
    make_object(bm, "Carapace", mat_shell)

    # Central Rostrum Beak
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.10, radius2=0.01, depth=0.90, segments=12)
    rot_ros = Euler((math.radians(82), 0, 0)).to_matrix()
    for v in bm.verts:
        v.co = rot_ros @ v.co + Vector((0, 1.98, 0.32))
    make_object(bm, "Rostrum", mat_shell)

    # Rostrum Spines (Lateral serrations)
    for side in [-1, 1]:
        for offset_y in [1.80, 2.00, 2.15]:
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.02, radius2=0.004, depth=0.14, segments=8)
            rot_sp = Euler((math.radians(50), 0, math.radians(side * 45))).to_matrix()
            for v in bm.verts:
                v.co = rot_sp @ v.co + Vector((side * 0.07, offset_y, 0.30))
            make_object(bm, f"Rostrum_Spine_{side}_{offset_y}", mat_shell)

    # ---------------------------------------------------------
    # 2. EYES & ORBITS
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Eye stalk
        bm = bmesh.new()
        add_tube_segment(bm, Vector((side * 0.12, 1.62, 0.22)), Vector((side * 0.22, 1.78, 0.28)), 0.04, 0.035)
        make_object(bm, f"Eye_Stalk_{side}", mat_joint)

        # Eyeball bulb
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=12, radius=0.065)
        eye_pos = Vector((side * 0.24, 1.82, 0.30))
        for v in bm.verts:
            v.co += eye_pos
        make_object(bm, f"Eyeball_{side}", mat_eye)

    # ---------------------------------------------------------
    # 3. ABDOMEN (OVERLAPPING SHELL TERGITES)
    # ---------------------------------------------------------
    y_start_abd = -0.52
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1.0)

        # Center position along curving tail
        y_center = y_start_abd - i * 0.30
        z_center = 0.15 - i * 0.04 - (i * 0.03)**1.4

        # Scale parameters for overlapping shell
        scale_x = 0.58 * (1.0 - i * 0.055)
        scale_y = 0.22
        scale_z = 0.34 * (1.0 - i * 0.045)

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            
            y_rel = y
            t_overlap = (y_rel + 1.0) * 0.5
            width_mod = 1.04 - 0.12 * t_overlap
            
            x *= scale_x * width_mod
            y_scaled = y * scale_y + y_center
            
            if z < 0:
                z *= 0.4
                x *= 1.15
                y_scaled -= abs(z) * 0.25
            
            z_scaled = z * scale_z + z_center
            v.co = Vector((x, y_scaled, z_scaled))

        make_object(bm, f"Abdomen_Tergite_{i}", mat_shell)

        # Soft flexible membrane joint between segments
        if i < 5:
            bm_j = bmesh.new()
            bmesh.ops.create_uvsphere(bm_j, u_segments=16, v_segments=10, radius=1.0)
            y_j = y_center - 0.15
            z_j = z_center - 0.02
            for v in bm_j.verts:
                v.co = Vector((v.co.x * scale_x * 0.88, v.co.y * 0.08 + y_j, v.co.z * scale_z * 0.75 + z_j))
            make_object(bm_j, f"Abdomen_Joint_{i}", mat_joint)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = y_start_abd - 6 * 0.30
    z_tail = 0.15 - 6 * 0.04 - (6 * 0.03)**1.4

    # Central Telson Blade
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x_scaled = x * 0.26 * (1.0 - y * 0.35)
        y_scaled = y * 0.32 + y_tail - 0.22
        z_scaled = z * 0.035 + z_tail - 0.02
        v.co = Vector((x_scaled, y_scaled, z_scaled))
    make_object(bm, "Telson", mat_shell)

    # Lateral Uropod Fan Blades (Inner & Outer on each side)
    for side in [-1, 1]:
        # Inner Uropod
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, math.radians(-side * 5), math.radians(side * 22))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.36, v.co.z * 0.035))
            v.co = rot_u1 @ pt + Vector((side * 0.16, y_tail - 0.20, z_tail - 0.025))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        # Outer Uropod
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, math.radians(-side * 8), math.radians(side * 42))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.25, v.co.y * 0.38, v.co.z * 0.035))
            v.co = rot_u2 @ pt + Vector((side * 0.28, y_tail - 0.18, z_tail - 0.03))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (LARGE ARTICULATED CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        p_base = Vector((side * 0.28, 1.15, -0.02))
        p_merus = Vector((side * 0.62, 1.48, 0.12))
        p_carpus = Vector((side * 0.72, 1.88, 0.22))
        
        bm_arm = bmesh.new()
        add_sphere(bm_arm, p_base, 0.11, u=12, v=10)
        add_tube_segment(bm_arm, p_base, p_merus, 0.11, 0.14)
        add_tube_segment(bm_arm, p_merus, p_carpus, 0.14, 0.16)
        add_sphere(bm_arm, p_carpus, 0.15, u=14, v=12)
        make_object(bm_arm, f"Claw_Arm_{side}", mat_shell)

        # Propodus (Palm & Fixed Finger)
        p_palm_center = Vector((side * 0.70, 2.40, 0.25))
        rot_p = Euler((math.radians(-8), math.radians(side * 6), math.radians(-side * 12))).to_matrix()

        bm_palm = bmesh.new()
        bmesh.ops.create_uvsphere(bm_palm, u_segments=28, v_segments=20, radius=1.0)
        sx = 0.32 if is_crusher else 0.22
        sy = 0.50
        sz = 0.24 if is_crusher else 0.17
        
        for v in bm_palm.verts:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side > 0):
                pt.x *= 1.30
            v.co = rot_p @ pt + p_palm_center
        make_object(bm_palm, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger
        bm_ff = bmesh.new()
        p_ff_base = p_palm_center + rot_p @ Vector((side * 0.08, sy * 0.85, -0.02))
        p_ff_tip = p_palm_center + rot_p @ Vector((side * 0.04, sy * 0.85 + 0.75, -0.06))
        
        r_ff_base = 0.12 if is_crusher else 0.08
        add_tube_segment(bm_ff, p_ff_base, p_ff_tip, r_ff_base, 0.025, segments=14)
        make_object(bm_ff, f"Claw_FixedFinger_{side}", mat_shell)

        # Movable Dactylus
        bm_d = bmesh.new()
        p_d_base = p_palm_center + rot_p @ Vector((-side * 0.10, sy * 0.82, 0.01))
        p_d_tip = p_palm_center + rot_p @ Vector((side * 0.02, sy * 0.85 + 0.72, -0.05))
        
        add_sphere(bm_d, p_d_base, r_ff_base * 0.95, u=10, v=10)
        r_d_base = 0.10 if is_crusher else 0.075
        add_tube_segment(bm_d, p_d_base, p_d_tip, r_d_base, 0.02, segments=14)
        make_object(bm_d, f"Claw_Dactylus_{side}", mat_shell)

        # Internal Teeth & White Tips
        if is_crusher:
            for k in range(5):
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=10, v_segments=8, radius=0.04 - k*0.003)
                t_pos = p_palm_center + rot_p @ Vector((side * 0.01, sy * 0.85 + 0.12 + k * 0.12, -0.03))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            for k in range(10):
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.018, radius2=0.004, depth=0.04, segments=6)
                t_pos = p_palm_center + rot_p @ Vector((-side * 0.01, sy * 0.85 + 0.08 + k * 0.065, -0.03))
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        for tip_pos in [p_ff_tip, p_d_tip]:
            bm_tip = bmesh.new()
            bmesh.ops.create_uvsphere(bm_tip, u_segments=8, v_segments=8, radius=0.032)
            for v in bm_tip.verts:
                v.co += tip_pos
            make_object(bm_tip, f"Claw_Tip_{side}", mat_tip)

    build_claw(1, True)   # Right side (+X): Crusher Claw
    build_claw(-1, False)  # Left side (-X): Cutter Claw

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS OF ARTICULATED PEREIOPODS)
    # ---------------------------------------------------------
    # Each leg consists of 4 jointed segments:
    # Body Attachment (p0) -> Coxa/Basis (p1) -> High Merus Knee (p2) -> Lower Propodus Ankle (p3) -> Ground Dactylus Tip (p4)
    leg_configs = [
        # Pair 0 (Front walking legs)
        (Vector((0.25, 0.75, -0.10)), Vector((0.46, 0.82, -0.04)), Vector((0.78, 0.88, 0.06)), Vector((0.88, 0.72, -0.22)), Vector((0.72, 0.62, -0.38))),
        # Pair 1
        (Vector((0.25, 0.50, -0.10)), Vector((0.48, 0.54, -0.04)), Vector((0.82, 0.55, 0.05)), Vector((0.90, 0.38, -0.22)), Vector((0.75, 0.28, -0.38))),
        # Pair 2
        (Vector((0.25, 0.25, -0.10)), Vector((0.48, 0.25, -0.05)), Vector((0.82, 0.20, 0.03)), Vector((0.88, 0.02, -0.23)), Vector((0.74, -0.08, -0.38))),
        # Pair 3 (Rear walking legs)
        (Vector((0.25, 0.00, -0.10)), Vector((0.45, -0.05, -0.06)), Vector((0.78, -0.15, 0.00)), Vector((0.82, -0.32, -0.24)), Vector((0.68, -0.42, -0.38)))
    ]

    for idx, pts_base in enumerate(leg_configs):
        for side in [-1, 1]:
            bm_leg = bmesh.new()
            # Mirror X coordinate for left/right side
            pts = [Vector((side * p.x, p.y, p.z)) for p in pts_base]
            
            r0, r1, r2, r3, r4 = 0.045, 0.038, 0.034, 0.024, 0.010
            
            # Joint 0: Coxa Base node
            add_sphere(bm_leg, pts[0], r0 * 1.1, u=10, v=8)
            add_tube_segment(bm_leg, pts[0], pts[1], r0, r1, segments=10)
            
            # Joint 1: Basis Node
            add_sphere(bm_leg, pts[1], r1 * 1.05, u=10, v=8)
            add_tube_segment(bm_leg, pts[1], pts[2], r1, r2, segments=10)
            
            # Joint 2: Merus High Knee Node
            add_sphere(bm_leg, pts[2], r2 * 1.05, u=10, v=8)
            add_tube_segment(bm_leg, pts[2], pts[3], r2, r3, segments=10)
            
            # Joint 3: Carpus/Propodus Ankle Node
            add_sphere(bm_leg, pts[3], r3 * 1.05, u=10, v=8)
            add_tube_segment(bm_leg, pts[3], pts[4], r3, r4, segments=10)
            
            make_object(bm_leg, f"Leg_{idx}_{side}", mat_shell)
            
            # Front leg pairs (0 & 1) feature small white tip pincers
            if idx < 2:
                bm_ltip = bmesh.new()
                add_sphere(bm_ltip, pts[4], 0.018, u=6, v=6)
                make_object(bm_ltip, f"Leg_Tip_{idx}_{side}", mat_tip)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        # Long primary antenna rising upward and sweeping gracefully backward
        ant_pts = [
            Vector((side * 0.16, 1.75, 0.32)),
            Vector((side * 0.35, 1.98, 0.52)),
            Vector((side * 0.62, 1.75, 0.82)),
            Vector((side * 0.88, 0.45, 0.96)),
            Vector((side * 1.12, -1.15, 0.78)),
            Vector((side * 1.28, -2.75, 0.48))
        ]
        
        bm_ant = bmesh.new()
        for k in range(len(ant_pts) - 1):
            p_start = ant_pts[k]
            p_end = ant_pts[k+1]
            r1 = 0.030 * (1.0 - k * 0.15)
            r2 = 0.030 * (1.0 - (k+1) * 0.15)
            add_tube_segment(bm_ant, p_start, p_end, r1, r2, segments=8)
            add_sphere(bm_ant, p_start, r1 * 1.1, u=8, v=6)
                    
        make_object(bm_ant, f"Antenna_{side}", mat_shell)

        # Short branched antennules (Inner head sensory feelers)
        for sub in [-1, 1]:
            bm_an = bmesh.new()
            p_an_base = Vector((side * 0.07 + sub * 0.02, 1.88, 0.35))
            p_an_tip = p_an_base + Vector((side * 0.08 + sub * 0.06, 0.35, 0.18))
            add_tube_segment(bm_an, p_an_base, p_an_tip, 0.016, 0.004, segments=6)
            make_object(bm_an, f"Antennule_{side}_{sub}", mat_joint)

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