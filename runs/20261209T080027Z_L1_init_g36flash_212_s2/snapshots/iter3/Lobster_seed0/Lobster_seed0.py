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

    def create_segment_cylinder(p_start, p_end, r1, r2, name, material=mat_shell, segments=12):
        vec = p_end - p_start
        length = vec.length
        if length < 1e-5:
            return None
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=r1, radius2=r2, depth=length, segments=segments)
        rot = Vector((0, 0, 1)).rotation_difference(vec).to_matrix()
        mid = (p_start + p_end) * 0.5
        for v in bm.verts:
            v.co = rot @ v.co + mid
        return make_object(bm, name, material)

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

    # Central Rostrum Spike (starts inside carapace)
    p_ros_start = Vector((0, 1.4, 0.35))
    p_ros_end = Vector((0, 2.25, 0.45))
    create_segment_cylinder(p_ros_start, p_ros_end, 0.14, 0.01, "Rostrum", mat_shell, segments=12)

    # Lateral Rostrum Spines
    for side in [-1, 1]:
        for offset_y in [1.75, 1.95]:
            p_sp_start = Vector((side * 0.05, offset_y - 0.05, 0.38))
            p_sp_end = Vector((side * 0.14, offset_y + 0.08, 0.42))
            create_segment_cylinder(p_sp_start, p_sp_end, 0.03, 0.005, f"Rostrum_Spine_{side}_{offset_y}", mat_shell, segments=8)

    # ---------------------------------------------------------
    # 2. EYES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        p_eye_start = Vector((side * 0.10, 1.55, 0.32))
        p_eye_end = Vector((side * 0.20, 1.75, 0.42))
        create_segment_cylinder(p_eye_start, p_eye_end, 0.045, 0.040, f"Eye_Stalk_{side}", mat_joint, segments=10)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.065)
        for v in bm.verts:
            v.co += Vector((side * 0.20, 1.77, 0.43))
        make_object(bm, f"Eyeball_{side}", mat_eye)

    # ---------------------------------------------------------
    # 3. ABDOMEN (6 OVERLAPPING SEGMENTS WITH PLEURA)
    # ---------------------------------------------------------
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)

        y_center = -0.60 - i * 0.38
        z_center = 0.22 - i * 0.04 - (i * 0.025)**1.5
        scale_x = 0.60 * (1.0 - i * 0.05)
        scale_y = 0.26
        scale_z = 0.38 * (1.0 - i * 0.04)

        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z < 0:
                z *= 0.5
            v.co = Vector((x * scale_x, y * scale_y + y_center, z * scale_z + z_center))

        make_object(bm, f"Abdomen_Seg_{i}", mat_shell)

        # Side Pleura plates (connected inside segment)
        for side in [-1, 1]:
            pl_start = Vector((side * scale_x * 0.6, y_center, z_center - 0.05))
            pl_end = Vector((side * (scale_x * 0.6 + 0.25), y_center - 0.08, z_center - 0.22))
            create_segment_cylinder(pl_start, pl_end, 0.12 * (1.0 - i * 0.05), 0.02, f"Pleuron_{i}_{side}", mat_shell, segments=10)

    # ---------------------------------------------------------
    # 4. TAIL FAN (TELSON & UROPODS)
    # ---------------------------------------------------------
    y_tail = -0.60 - 6 * 0.38
    z_tail = 0.22 - 6 * 0.04 - (6 * 0.025)**1.5

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = Vector((x * 0.25 * (1.0 - (y+1)*0.3), y * 0.35 + y_tail - 0.2, z * 0.05 + z_tail))
    make_object(bm, "Telson", mat_shell)

    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u1 = Euler((0, 0, math.radians(side * 22))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.22, v.co.y * 0.38, v.co.z * 0.04))
            v.co = rot_u1 @ pt + Vector((side * 0.18, y_tail - 0.18, z_tail - 0.02))
        make_object(bm, f"Uropod_Inner_{side}", mat_shell)

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        rot_u2 = Euler((0, 0, math.radians(side * 45))).to_matrix()
        for v in bm.verts:
            pt = Vector((v.co.x * 0.24, v.co.y * 0.40, v.co.z * 0.04))
            v.co = rot_u2 @ pt + Vector((side * 0.30, y_tail - 0.15, z_tail - 0.03))
        make_object(bm, f"Uropod_Outer_{side}", mat_shell)

    # ---------------------------------------------------------
    # 5. UNEQUAL CHELAE (LARGE CLAWS)
    # ---------------------------------------------------------
    def build_claw(side, is_crusher):
        # Merus (Upper arm - starts inside carapace)
        p_body = Vector((side * 0.25, 1.0, 0.15))
        p_merus_end = Vector((side * 0.60, 1.35, 0.22))
        create_segment_cylinder(p_body, p_merus_end, 0.14, 0.15, f"Claw_Merus_{side}", mat_shell, segments=12)

        # Carpus (Wrist joint)
        p_carpus_end = Vector((side * 0.78, 1.70, 0.28))
        create_segment_cylinder(p_merus_end, p_carpus_end, 0.16, 0.18, f"Claw_Carpus_{side}", mat_shell, segments=12)

        # Propodus (Palm - overlaps Carpus end)
        palm_center = Vector((side * 0.82, 2.25, 0.32))
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
        sx = 0.34 if is_crusher else 0.24
        sy = 0.55
        sz = 0.26 if is_crusher else 0.18
        rot_p = Euler((math.radians(-10), 0, math.radians(-side * 15))).to_matrix()

        for v in bm.verts:
            pt = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if is_crusher and (v.co.x * side < 0):
                pt.x *= 1.35
            v.co = rot_p @ pt + palm_center
        make_object(bm, f"Claw_Palm_{side}", mat_shell)

        # Fixed Finger (starts inside Palm)
        ff_start = palm_center + Vector((side * 0.05, 0.35, -0.02))
        ff_end = palm_center + Vector((side * 0.08, 1.10, -0.05))
        create_segment_cylinder(ff_start, ff_end, 0.14 if is_crusher else 0.09, 0.03, f"Claw_FixedFinger_{side}", mat_shell, segments=12)

        # Movable Dactylus (starts inside Palm)
        d_start = palm_center + Vector((-side * 0.10, 0.33, -0.01))
        d_end = palm_center + Vector((-side * 0.02, 1.05, -0.04))
        create_segment_cylinder(d_start, d_end, 0.12 if is_crusher else 0.08, 0.025, f"Claw_Dactylus_{side}", mat_shell, segments=12)

        # White-tipped pincers & internal teeth
        if is_crusher:
            for k in range(4):
                t = 0.2 + k * 0.2
                t_pos = ff_start.lerp(ff_end, t) + Vector((-side * 0.04, 0, 0))
                bm_t = bmesh.new()
                bmesh.ops.create_uvsphere(bm_t, u_segments=8, v_segments=8, radius=0.045)
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Crusher_Tooth_{side}_{k}", mat_tip)
        else:
            for k in range(8):
                t = 0.15 + k * 0.1
                t_pos = ff_start.lerp(ff_end, t) + Vector((-side * 0.025, 0, 0))
                bm_t = bmesh.new()
                bmesh.ops.create_cone(bm_t, cap_ends=True, radius1=0.02, radius2=0.005, depth=0.05, segments=6)
                for v in bm_t.verts:
                    v.co += t_pos
                make_object(bm_t, f"Cutter_Tooth_{side}_{k}", mat_tip)

        # White tip on movable pincer
        bm_tip = bmesh.new()
        bmesh.ops.create_uvsphere(bm_tip, u_segments=8, v_segments=8, radius=0.04)
        for v in bm_tip.verts:
            v.co += d_end
        make_object(bm_tip, f"Claw_Tip_{side}", mat_tip)

    build_claw(1, True)   # Right side (+X): Crusher Claw
    build_claw(-1, False)  # Left side (-X): Cutter Claw

    # ---------------------------------------------------------
    # 6. WALKING LEGS (4 PAIRS - ATTACHED TO THORAX)
    # ---------------------------------------------------------
    y_legs = [0.45, 0.20, -0.05, -0.30]
    for idx, y_leg in enumerate(y_legs):
        for side in [-1, 1]:
            # P0 is deep inside the thorax shell
            p0 = Vector((side * 0.20, y_leg, -0.05))
            p1 = Vector((side * 0.52, y_leg + 0.03, -0.15))
            p2 = Vector((side * 0.70, y_leg - 0.05, -0.35))
            p3 = Vector((side * 0.78, y_leg - 0.12, -0.50))

            # Segment 1 (Upper leg / Merus)
            create_segment_cylinder(p0, p1, 0.060, 0.048, f"Leg_{idx}_Seg1_{side}", mat_joint, segments=8)
            # Segment 2 (Lower leg / Propodus)
            create_segment_cylinder(p1, p2, 0.052, 0.038, f"Leg_{idx}_Seg2_{side}", mat_shell, segments=8)
            # Segment 3 (Foot / Dactylus)
            create_segment_cylinder(p2, p3, 0.042, 0.010, f"Leg_{idx}_Seg3_{side}", mat_tip if idx < 2 else mat_shell, segments=8)

    # ---------------------------------------------------------
    # 7. ANTENNAE & ANTENNULES
    # ---------------------------------------------------------
    for side in [-1, 1]:
        ant_pts = [
            Vector((side * 0.12, 1.60, 0.32)),  # Inside head shell
            Vector((side * 0.25, 1.85, 0.45)),
            Vector((side * 0.50, 1.70, 0.75)),
            Vector((side * 0.75, 0.60, 0.90)),
            Vector((side * 0.95, -0.90, 0.75)),
            Vector((side * 1.10, -2.40, 0.45))
        ]
        for k in range(len(ant_pts) - 1):
            r1 = 0.040 * (1.0 - k * 0.15)
            r2 = 0.040 * (1.0 - (k + 1) * 0.15)
            create_segment_cylinder(ant_pts[k], ant_pts[k+1], r1, r2, f"Antenna_{side}_seg_{k}", mat_shell, segments=8)

        # Short branched antennules
        for sub in [-1, 1]:
            p_an_start = Vector((side * 0.05, 1.75, 0.35))
            p_an_end = Vector((side * 0.05 + sub * 0.08, 2.20, 0.50 + sub * 0.05))
            create_segment_cylinder(p_an_start, p_an_end, 0.025, 0.008, f"Antennule_{side}_{sub}", mat_joint, segments=6)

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