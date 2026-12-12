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

    def create_beam_ext(bm, p1, p2, r1, r2, segments=12, extend=0.2):
        """Constructs a tapered cone/cylinder segment between p1 and p2 with slight extension for overlapping joints."""
        vec = p2 - p1
        dist = vec.length
        if dist < 1e-6:
            return
        dir_v = vec.normalized()
        p1_ext = p1 - dir_v * (r1 * extend)
        p2_ext = p2 + dir_v * (r2 * extend)
        vec_ext = p2_ext - p1_ext
        dist_ext = vec_ext.length

        bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=dist_ext, segments=segments)
        axis_z = Vector((0, 0, 1))
        rot = axis_z.rotation_difference(dir_v).to_matrix()
        mid = (p1_ext + p2_ext) * 0.5
        for v in bm.verts:
            v.co = rot @ v.co + mid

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

    # Central Rostrum Spike (embedded inside front carapace)
    bm = bmesh.new()
    create_beam_ext(bm, Vector((0, 1.4, 0.35)), Vector((0, 2.35, 0.45)), 0.12, 0.01, segments=12, extend=0.1)
    make_object(bm, "Rostrum", mat_shell)

    # Lateral Rostrum Spines
    for side in [-1, 1]:
        for offset_y in [1.8, 2.0]:
            bm = bmesh.new()
            p1 = Vector((side * 0.06, offset_y, 0.40))
            p2 = Vector((side * 0.16, offset_y + 0.1, 0.43))
            create_beam_ext(bm, p1, p2, 0.025, 0.005, segments=8, extend=0.2)
            make_object(bm, f"Rostrum_Spine_{side}_{offset_y}", mat_shell)

    # ---------------------------------------------------------
    # 2. EYES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        p_base = Vector((side * 0.12, 1.65, 0.35))
        p_tip = Vector((side * 0.22, 1.82, 0.42))

        bm = bmesh.new()
        create_beam_ext(bm, p_base, p_tip, 0.04, 0.03, segments=10, extend=0.2)
        make_object(bm, f"Eye_Stalk_{side}", mat_joint)

        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=12, v_segments=10, radius=0.065)
        for v in bm_e.verts:
            v.co += p_tip
        make_object(bm_e, f"Eyeball_{side}", mat_eye)

    # ---------------------------------------------------------
    # 3. ABDOMEN & PLEURA
    # ---------------------------------------------------------
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        
        y_center = -0.75 - i * 0.38
        z_center = 0.22 - i * 0.05
        scale_x = 0.60 * (1.0 - i * 0.05)
        scale_y = 0.28
        scale_z = 0.38 * (1.0 - i * 0.04)

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z < 0:
                z *= 0.5
            v.co = Vector((x * scale_x, y * scale_y + y_center, z * scale_z + z_center))

        make_object(bm, f"Abdomen_Seg_{i}", mat_shell)

        # Side Pleura plates (rooted inside segment geometry)
        for side in [-1, 1]:
            bm_pl = bmesh.new()
            p_in = Vector((side * scale_x * 0.5, y_center, z_center - 0.05))
            p_out = Vector((side * scale_x * 1.15, y_center - 0.05, z_center - 0.25))
            create_beam_ext(bm_pl, p_in, p_out, 0.15 * (1.0 - i * 0.05), 0.02, segments=10, extend=0.2)
            make_object(bm_pl, f"Pleuron_{i}_{side}", mat_shell)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -0.75 - 6 * 0.38
    z_tail = 0.22 - 6 * 0.05

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.25 * (1.0 - (y+1)*0.3), y * 0.35 + y_tail - 0.1, z * 0.05 + z_tail))
    make_object(bm, "Telson", mat_shell)

    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, 0, math.radians(side * 22))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.38, v.co.z * 0.04))
            v.co = rot_u1 @ pt + Vector((side * 0.18, y_tail - 0.08, z_tail - 0.02))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, 0, math.radians(side * 45))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.24, v.co.y * 0.40, v.co.z * 0.04))
            v.co = rot_u2 @ pt + Vector((side * 0.30, y_tail - 0.05, z_tail - 0.03))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (LARGE CLAWS WITH INTERSECTING JOINTS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        p_base = Vector((side * 0.30, 1.10, 0.08))     # Deep inside carapace
        p_merus = Vector((side * 0.65, 1.45, 0.15))    # Merus-Carpus elbow
        p_carpus = Vector((side * 0.80, 1.85, 0.22))   # Carpus-Palm wrist

        # Merus (Upper Arm)
        bm_m = bmesh.new()
        create_beam_ext(bm_m, p_base, p_merus, 0.14, 0.16, segments=12, extend=0.25)
        make_object(bm_m, f"Claw_Merus_{side}", mat_shell)

        # Carpus Joint Sphere
        bm_cj = bmesh.new()
        bmesh.ops.create_uvsphere(bm_cj, u_segments=12, v_segments=10, radius=0.17)
        for v in bm_cj.verts:
            v.co += p_merus
        make_object(bm_cj, f"Claw_CarpusJoint_{side}", mat_joint)

        # Carpus (Wrist Arm)
        bm_c = bmesh.new()
        create_beam_ext(bm_c, p_merus, p_carpus, 0.16, 0.19, segments=12, extend=0.25)
        make_object(bm_c, f"Claw_Carpus_{side}", mat_shell)

        # Propodus (Palm)
        palm_center = Vector((side * 0.85, 2.30, 0.25))
        bm_p = bmesh.new()
        bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=1.0)
        sx = 0.34 if is_crusher else 0.23
        sy = 0.50
        sz = 0.26 if is_crusher else 0.18

        rot_p = Euler((math.radians(-10), 0, math.radians(-side * 15))).to_matrix()
        for v in bm_p.verts:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side < 0):
                pt.x *= 1.35
            v.co = rot_p @ pt + palm_center
        make_object(bm_p, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger (Starts inside palm front)
        p_ff_start = palm_center + rot_p @ Vector((side * 0.08, 0.25, -0.02))
        p_ff_end = palm_center + rot_p @ Vector((side * 0.04, 0.95, -0.05))
        bm_ff = bmesh.new()
        create_beam_ext(bm_ff, p_ff_start, p_ff_end, 0.13 if is_crusher else 0.09, 0.03, segments=12, extend=0.25)
        make_object(bm_ff, f"Claw_FixedFinger_{side}", mat_shell)

        # Movable Dactylus (Starts inside palm front)
        p_d_start = palm_center + rot_p @ Vector((-side * 0.10, 0.25, -0.01))
        p_d_end = palm_center + rot_p @ Vector((0, 0.90, -0.03))
        bm_d = bmesh.new()
        create_beam_ext(bm_d, p_d_start, p_d_end, 0.11 if is_crusher else 0.08, 0.025, segments=12, extend=0.25)
        make_object(bm_d, f"Claw_Dactylus_{side}", mat_shell)

        # Teeth & Tubercles
        if is_crusher:
            for k in range(4):
                t = 0.2 + k * 0.2
                t_pos = p_ff_start.lerp(p_ff_end, t) + rot_p @ Vector((-side * 0.03, 0, 0))
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=8, v_segments=8, radius=0.045)
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            for k in range(7):
                t = 0.15 + k * 0.11
                t_pos = p_ff_start.lerp(p_ff_end, t) + rot_p @ Vector((-side * 0.02, 0, 0))
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.02, radius2=0.005, depth=0.05, segments=6)
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        # White Tip
        bm_tip = bmesh.new()
        bmesh.ops.create_uvsphere(bm_tip, u_segments=8, v_segments=8, radius=0.04)
        for v in bm_tip.verts:
            v.co += p_d_end
        make_object(bm_tip, f"Claw_Tip_{side}", mat_tip)

    build_claw(1, True)    # Right side (+X): Crusher Claw
    build_claw(-1, False)  # Left side (-X): Cutter Claw

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS CONNECTED TO UNDER-CARAPACE)
    # ---------------------------------------------------------
    y_legs = [0.45, 0.20, -0.05, -0.30]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            # Continuous joint chain: p0 -> p1 -> p2 -> p3
            p0 = Vector((side * 0.25, y_leg, -0.05))         # Embedded deep inside carapace underside
            p1 = Vector((side * 0.58, y_leg + 0.02, -0.15))   # Upper leg knee joint
            p2 = Vector((side * 0.75, y_leg - 0.08, -0.38))   # Lower leg ankle joint
            p3 = Vector((side * 0.82, y_leg - 0.15, -0.55))   # Tip resting on ground

            # Segment 1: Coxa/Merus (Thorax to Knee)
            bm1 = bmesh.new()
            create_beam_ext(bm1, p0, p1, 0.05, 0.04, segments=8, extend=0.25)
            make_object(bm1, f"Leg_{idx}_Seg1_{side}", mat_joint)

            # Knee Joint Sphere
            bm_j1 = bmesh.new()
            bmesh.ops.create_uvsphere(bm_j1, u_segments=8, v_segments=8, radius=0.045)
            for v in bm_j1.verts:
                v.co += p1
            make_object(bm_j1, f"Leg_{idx}_Joint1_{side}", mat_shell)

            # Segment 2: Propodus (Knee to Ankle)
            bm2 = bmesh.new()
            create_beam_ext(bm2, p1, p2, 0.04, 0.03, segments=8, extend=0.25)
            make_object(bm2, f"Leg_{idx}_Seg2_{side}", mat_shell)

            # Ankle Joint Sphere
            bm_j2 = bmesh.new()
            bmesh.ops.create_uvsphere(bm_j2, u_segments=8, v_segments=8, radius=0.035)
            for v in bm_j2.verts:
                v.co += p2
            make_object(bm_j2, f"Leg_{idx}_Joint2_{side}", mat_shell)

            # Segment 3: Dactylus / Foot Tip (Ankle to Foot)
            bm3 = bmesh.new()
            create_beam_ext(bm3, p2, p3, 0.03, 0.01, segments=8, extend=0.25)
            make_object(bm3, f"Leg_{idx}_Seg3_{side}", mat_tip if idx < 2 else mat_shell)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        ant_pts = [
            Vector((side * 0.15, 1.75, 0.35)),
            Vector((side * 0.35, 1.95, 0.55)),
            Vector((side * 0.65, 1.70, 0.85)),
            Vector((side * 0.90, 0.40, 0.95)),
            Vector((side * 1.15, -1.20, 0.75)),
            Vector((side * 1.30, -2.80, 0.45))
        ]
        for k in range(len(ant_pts) - 1):
            p_start = ant_pts[k]
            p_end = ant_pts[k+1]
            r1 = 0.032 * (1.0 - k * 0.15)
            r2 = 0.032 * (1.0 - (k+1) * 0.15)
            bm = bmesh.new()
            create_beam_ext(bm, p_start, p_end, r1, r2, segments=8, extend=0.2)
            make_object(bm, f"Antenna_{side}_seg_{k}", mat_shell)

        # Short branched antennules
        for sub in [-1, 1]:
            p_an_base = Vector((side * 0.08, 1.82, 0.38))
            p_an_tip = Vector((side * 0.12 + sub * 0.05, 2.20, 0.50 + sub * 0.05))
            bm = bmesh.new()
            create_beam_ext(bm, p_an_base, p_an_tip, 0.018, 0.005, segments=6, extend=0.2)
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