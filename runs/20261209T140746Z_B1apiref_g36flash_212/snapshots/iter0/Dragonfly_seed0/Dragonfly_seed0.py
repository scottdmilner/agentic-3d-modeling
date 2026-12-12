import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix
import random

def create_dragonfly():
    # -------------------------------------------------------------
    # CLEAR SCENE & INITIALIZE
    # -------------------------------------------------------------
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

    parts = []

    # -------------------------------------------------------------
    # 1. HEAD & LARGE COMPOUND EYES
    # -------------------------------------------------------------
    # Head Capsule
    bm_head = bmesh.new()
    bmesh.ops.create_uvsphere(bm_head, u_segments=24, v_segments=16, radius=0.24)
    for v in bm_head.verts:
        v.co.x *= 1.15  # slightly wide
        v.co.y *= 0.85  # flattened anteroposteriorly
        v.co.z *= 0.90

    # Small mouthparts (labrum and palps)
    bmesh.ops.create_cone(
        bm_head, cap_ends=True, cap_tris=False, segments=8, radius1=0.04, radius2=0.01, depth=0.14,
        matrix=Matrix.Translation((0.06, 0.18, -0.16)) @ Euler((0.4, 0, 0.2)).to_matrix().to_4x4()
    )
    bmesh.ops.create_cone(
        bm_head, cap_ends=True, cap_tris=False, segments=8, radius1=0.04, radius2=0.01, depth=0.14,
        matrix=Matrix.Translation((-0.06, 0.18, -0.16)) @ Euler((0.4, 0, -0.2)).to_matrix().to_4x4()
    )

    mesh_head = bpy.data.meshes.new("HeadMesh")
    bm_head.to_mesh(mesh_head)
    bm_head.free()

    obj_head = bpy.data.objects.new("Head", mesh_head)
    obj_head.location = (0, 0.65, 0.05)
    bpy.context.collection.objects.link(obj_head)
    parts.append(obj_head)

    # Prominent Hemispherical Compound Eyes
    for side in [-1, 1]:
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eye, u_segments=32, v_segments=24, radius=0.22)
        for v in bm_eye.verts:
            v.co.x *= 1.18
            v.co.y *= 1.12
            v.co.z *= 1.05

        mesh_eye = bpy.data.meshes.new(f"Eye_{side}")
        bm_eye.to_mesh(mesh_eye)
        bm_eye.free()

        obj_eye = bpy.data.objects.new(f"Eye_{side}", mesh_eye)
        obj_eye.location = (side * 0.18, 0.68, 0.08)
        obj_eye.rotation_euler = (0.1, side * 0.2, side * -0.15)
        bpy.context.collection.objects.link(obj_eye)
        parts.append(obj_eye)

    # -------------------------------------------------------------
    # 2. BULBOUS THORAX & FINE HAIR BRISTLES
    # -------------------------------------------------------------
    bm_thorax = bmesh.new()
    bmesh.ops.create_uvsphere(bm_thorax, u_segments=32, v_segments=24, radius=0.45)
    for v in bm_thorax.verts:
        v.co.x *= 0.75  # compressed laterally
        v.co.y *= 1.35  # deep muscular chest
        v.co.z *= 1.18  # tall dorsal muscular hump

    # Dorsal crest ridge accentuation
    for v in bm_thorax.verts:
        if v.co.z > 0 and abs(v.co.x) < 0.25:
            v.co.z += (0.25 - abs(v.co.x)) * 0.22

    mesh_thorax = bpy.data.meshes.new("ThoraxMesh")
    bm_thorax.to_mesh(mesh_thorax)
    bm_thorax.free()

    obj_thorax = bpy.data.objects.new("Thorax", mesh_thorax)
    obj_thorax.location = (0, 0.1, 0.1)
    obj_thorax.rotation_euler = (-0.2, 0, 0)
    bpy.context.collection.objects.link(obj_thorax)
    parts.append(obj_thorax)

    # Procedural Fine Hair / Bristles on Thorax
    bm_hairs = bmesh.new()
    random.seed(42)
    for _ in range(180):
        theta = random.uniform(0, math.pi * 2)
        phi = random.uniform(0.1, math.pi * 0.55)
        hx = 0.32 * math.sin(phi) * math.cos(theta)
        hy = 0.58 * math.cos(phi)
        hz = 0.50 * math.sin(phi) * math.sin(theta)

        # Approximate surface normal for orientation
        nx, ny, nz = hx / (0.32**2), hy / (0.58**2), hz / (0.50**2)
        norm = math.sqrt(nx*nx + ny*ny + nz*nz)
        nx, ny, nz = nx/norm, ny/norm, nz/norm

        hair_len = random.uniform(0.04, 0.08)
        hair_rot = Vector((nx, ny, nz)).to_track_quat('Z', 'Y').to_euler()
        mat_hair = Matrix.Translation((hx, hy, hz)) @ hair_rot.to_matrix().to_4x4()
        bmesh.ops.create_cone(
            bm_hairs, cap_ends=False, segments=4, radius1=0.005, radius2=0.0005, depth=hair_len, matrix=mat_hair
        )

    mesh_hairs = bpy.data.meshes.new("ThoraxHairsMesh")
    bm_hairs.to_mesh(mesh_hairs)
    bm_hairs.free()

    obj_hairs = bpy.data.objects.new("ThoraxHairs", mesh_hairs)
    obj_hairs.location = obj_thorax.location
    obj_hairs.rotation_euler = obj_thorax.rotation_euler
    bpy.context.collection.objects.link(obj_hairs)
    parts.append(obj_hairs)

    # -------------------------------------------------------------
    # 3. JOINTED LEGS WITH SPINES (6 LEGS IN HOVERING POSE)
    # -------------------------------------------------------------
    leg_configs = [
        # Front legs
        (-1, 0.35, -0.2, Euler((-0.4, -0.5, 0.6)), Euler((0.8, -0.3, -0.4))),
        (1, 0.35, -0.2, Euler((-0.4, 0.5, -0.6)), Euler((0.8, 0.3, 0.4))),
        # Mid legs
        (-1, 0.1, -0.25, Euler((-0.1, -0.6, 0.8)), Euler((0.6, -0.2, -0.5))),
        (1, 0.1, -0.25, Euler((-0.1, 0.6, -0.8)), Euler((0.6, 0.2, 0.5))),
        # Hind legs
        (-1, -0.15, -0.25, Euler((0.3, -0.7, 0.9)), Euler((0.4, -0.1, -0.6))),
        (1, -0.15, -0.25, Euler((0.3, 0.7, -0.9)), Euler((0.4, 0.1, 0.6))),
    ]

    for idx, (side, ly, lz, f_rot, t_rot) in enumerate(leg_configs):
        bm_leg = bmesh.new()

        # Femur
        f_len = 0.45
        bmesh.ops.create_cone(
            bm_leg, cap_ends=True, segments=8, radius1=0.035, radius2=0.025, depth=f_len,
            matrix=Matrix.Translation((0, 0, -f_len / 2))
        )

        # Femur fine edge spines
        for s_i in range(5):
            sp_z = -0.08 - s_i * 0.07
            bmesh.ops.create_cone(
                bm_leg, cap_ends=False, segments=4, radius1=0.008, radius2=0.001, depth=0.04,
                matrix=Matrix.Translation((0.02, 0, sp_z)) @ Euler((0, 1.2, 0)).to_matrix().to_4x4()
            )

        # Tibia
        t_len = 0.55
        mat_tibia = Matrix.Translation((0, 0, -f_len)) @ t_rot.to_matrix().to_4x4() @ Matrix.Translation((0, 0, -t_len / 2))
        bmesh.ops.create_cone(bm_leg, cap_ends=True, segments=8, radius1=0.025, radius2=0.015, depth=t_len, matrix=mat_tibia)

        # Tibia spines (characteristic insect barbs)
        for s_i in range(7):
            sp_z = -0.06 - s_i * 0.07
            mat_sp = (
                Matrix.Translation((0, 0, -f_len))
                @ t_rot.to_matrix().to_4x4()
                @ Matrix.Translation((0.018, 0, sp_z))
                @ Euler((0, 1.3, 0)).to_matrix().to_4x4()
            )
            bmesh.ops.create_cone(bm_leg, cap_ends=False, segments=4, radius1=0.006, radius2=0.001, depth=0.045, matrix=mat_sp)

        # Tarsus & Claws
        mat_tarsus_base = Matrix.Translation((0, 0, -f_len)) @ t_rot.to_matrix().to_4x4() @ Matrix.Translation((0, 0, -t_len))
        for seg in range(3):
            tars_len = 0.08 - seg * 0.015
            mat_tars = (
                mat_tarsus_base
                @ Euler((0.2, 0, 0)).to_matrix().to_4x4()
                @ Matrix.Translation((0, 0, -tars_len / 2 - seg * 0.06))
            )
            bmesh.ops.create_cone(
                bm_leg, cap_ends=True, segments=6, radius1=0.012 - seg * 0.002, radius2=0.008 - seg * 0.002, depth=tars_len, matrix=mat_tars
            )

        # Terminal claws
        mat_claw1 = mat_tarsus_base @ Matrix.Translation((0.01, 0, -0.22)) @ Euler((0.4, 0.5, 0)).to_matrix().to_4x4()
        mat_claw2 = mat_tarsus_base @ Matrix.Translation((-0.01, 0, -0.22)) @ Euler((0.4, -0.5, 0)).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm_leg, cap_ends=False, segments=4, radius1=0.005, radius2=0.001, depth=0.035, matrix=mat_claw1)
        bmesh.ops.create_cone(bm_leg, cap_ends=False, segments=4, radius1=0.005, radius2=0.001, depth=0.035, matrix=mat_claw2)

        mesh_leg = bpy.data.meshes.new(f"Leg_{idx}")
        bm_leg.to_mesh(mesh_leg)
        bm_leg.free()

        obj_leg = bpy.data.objects.new(f"Leg_{idx}", mesh_leg)
        obj_leg.location = (side * 0.22, ly, lz)
        obj_leg.rotation_euler = f_rot
        bpy.context.collection.objects.link(obj_leg)
        parts.append(obj_leg)

    # -------------------------------------------------------------
    # 4. SLENDER SEGMENTED ABDOMEN (10 SEGMENTS WITH CARINAE)
    # -------------------------------------------------------------
    bm_abd = bmesh.new()
    curr_y = -0.35
    curr_z = 0.05
    num_segments = 10

    for seg_i in range(num_segments):
        if seg_i == 0:
            seg_len, r1, r2 = 0.25, 0.26, 0.20
        elif seg_i == 1:
            seg_len, r1, r2 = 0.32, 0.20, 0.14
        elif seg_i in [2, 3, 4, 5, 6, 7]:
            seg_len, r1, r2 = 0.38, 0.13, 0.12
        elif seg_i == 8:
            seg_len, r1, r2 = 0.35, 0.13, 0.14  # slight expansion
        else:
            seg_len, r1, r2 = 0.32, 0.13, 0.06  # tapering tip at S10

        seg_center_y = curr_y - seg_len / 2
        mat_seg = Matrix.Translation((0, seg_center_y, curr_z)) @ Euler((math.radians(90), 0, 0)).to_matrix().to_4x4()

        res_u = 16
        v_ring_start = []
        v_ring_end = []

        for u in range(res_u):
            angle = 2 * math.pi * u / res_u
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Lateral carinae (side ridges along dragonfly abdomen)
            rx_scale = 1.0 + 0.12 * abs(cos_a)
            rz_scale = 0.85

            x1, z1 = r1 * cos_a * rx_scale, r1 * sin_a * rz_scale
            v1 = bm_abd.verts.new(mat_seg @ Vector((x1, z1, -seg_len / 2)))
            v_ring_start.append(v1)

            x2, z2 = r2 * cos_a * rx_scale, r2 * sin_a * rz_scale
            v2 = bm_abd.verts.new(mat_seg @ Vector((x2, z2, seg_len / 2)))
            v_ring_end.append(v2)

        for u in range(res_u):
            u_next = (u + 1) % res_u
            bm_abd.faces.new([v_ring_start[u], v_ring_start[u_next], v_ring_end[u_next], v_ring_end[u]])

        # Overlapping joint ring
        if seg_i < num_segments - 1:
            joint_mat = Matrix.Translation((0, curr_y - seg_len, curr_z)) @ Euler((math.radians(90), 0, 0)).to_matrix().to_4x4()
            bmesh.ops.create_cone(bm_abd, cap_ends=False, segments=16, radius1=r2 * 1.12, radius2=r2 * 0.98, depth=0.04, matrix=joint_mat)

        curr_y -= seg_len

    # Terminal Caudal Claspers / Cerci
    mat_cerc_l = Matrix.Translation((0.03, curr_y - 0.1, curr_z + 0.02)) @ Euler((-0.2, 0.25, 0)).to_matrix().to_4x4()
    mat_cerc_r = Matrix.Translation((-0.03, curr_y - 0.1, curr_z + 0.02)) @ Euler((-0.2, -0.25, 0)).to_matrix().to_4x4()
    bmesh.ops.create_cone(bm_abd, cap_ends=True, segments=6, radius1=0.018, radius2=0.002, depth=0.22, matrix=mat_cerc_l)
    bmesh.ops.create_cone(bm_abd, cap_ends=True, segments=6, radius1=0.018, radius2=0.002, depth=0.22, matrix=mat_cerc_r)

    mesh_abd = bpy.data.meshes.new("AbdomenMesh")
    bm_abd.to_mesh(mesh_abd)
    bm_abd.free()

    obj_abd = bpy.data.objects.new("Abdomen", mesh_abd)
    bpy.context.collection.objects.link(obj_abd)
    parts.append(obj_abd)

    # -------------------------------------------------------------
    # 5. HIGH-FIDELITY WINGS WITH REAL 3D VEIN STRUCTURES
    # -------------------------------------------------------------
    def build_wing_mesh(is_hindwing=False):
        bm_w = bmesh.new()
        length = 3.2 if not is_hindwing else 3.0
        u_samples = 28
        v_samples = 8
        grid_verts = []

        for iu in range(u_samples + 1):
            u = iu / u_samples
            if not is_hindwing:
                w_top = 0.28 * math.sin(u * math.pi)**0.5
                w_bot = -0.32 * math.sin(u * math.pi)**0.7
            else:
                w_top = 0.30 * math.sin(u * math.pi)**0.45
                base_broad = math.exp(-((u - 0.22)**2) / 0.03) * 0.35
                w_bot = -(0.35 * math.sin(u * math.pi)**0.6 + base_broad)

            col_verts = []
            for iv in range(v_samples + 1):
                v = iv / v_samples
                y_co = w_bot + (w_top - w_bot) * v
                x_co = u * length
                z_co = 0.04 * math.sin(u * math.pi) * math.sin(v * math.pi)

                # Procedural cell vertex jitter for realistic wing veins
                if 0 < iu < u_samples and 0 < iv < v_samples:
                    x_co += (random.random() - 0.5) * (length / u_samples) * 0.45
                    y_co += (random.random() - 0.5) * ((w_top - w_bot) / v_samples) * 0.45

                col_verts.append(bm_w.verts.new(Vector((x_co, y_co, z_co))))
            grid_verts.append(col_verts)

        # Build quads and diagonal vein cross-bracing
        for iu in range(u_samples):
            for iv in range(v_samples):
                v00 = grid_verts[iu][iv]
                v10 = grid_verts[iu + 1][iv]
                v11 = grid_verts[iu + 1][iv + 1]
                v01 = grid_verts[iu][iv + 1]

                bm_w.faces.new([v00, v10, v11, v01])
                if (iu + iv) % 2 == 0:
                    bm_w.edges.new([v00, v11])
                else:
                    bm_w.edges.new([v10, v01])

        mesh_w = bpy.data.meshes.new("WingMembrane")
        bm_w.to_mesh(mesh_w)
        bm_w.free()
        return mesh_w

    wing_configs = [
        ("Forewing_L", False, Vector((0.15, 0.25, 0.28)), Euler((0.1, 0.15, 0.2))),
        ("Forewing_R", False, Vector((-0.15, 0.25, 0.28)), Euler((0.1, -0.15, -0.2))),
        ("Hindwing_L", True, Vector((0.15, -0.05, 0.25)), Euler((0.05, 0.25, 0.4))),
        ("Hindwing_R", True, Vector((-0.15, -0.05, 0.25)), Euler((0.05, -0.25, -0.4))),
    ]

    for name, is_hind, base_pos, rot in wing_configs:
        scale_x = -1.0 if "_R" in name else 1.0

        # Wing Membrane
        m_membrane = build_wing_mesh(is_hindwing=is_hind)
        obj_membrane = bpy.data.objects.new(name + "_Membrane", m_membrane)
        obj_membrane.location = base_pos
        obj_membrane.scale = (scale_x, 1.0, 1.0)
        obj_membrane.rotation_euler = rot
        bpy.context.collection.objects.link(obj_membrane)
        parts.append(obj_membrane)

        # 3D Vein Network (Wireframe geometry conversion)
        m_veins = m_membrane.copy()
        obj_veins = bpy.data.objects.new(name + "_Veins", m_veins)
        obj_veins.location = base_pos
        obj_veins.scale = (scale_x, 1.0, 1.0)
        obj_veins.rotation_euler = rot

        wf_mod = obj_veins.modifiers.new(name="VeinWireframe", type='WIREFRAME')
        wf_mod.thickness = 0.006
        wf_mod.use_boundary = True
        wf_mod.use_replace = True

        bpy.context.collection.objects.link(obj_veins)
        parts.append(obj_veins)

        # Thickened Leading Edge (Costa Vein & Pterostigma)
        bm_costa = bmesh.new()
        length = 3.2 if not is_hind else 3.0
        costa_pts = 32
        for c_i in range(costa_pts):
            u = c_i / (costa_pts - 1)
            x_c = u * length * scale_x
            w_top = (0.28 if not is_hind else 0.30) * math.sin(u * math.pi)**(0.5 if not is_hind else 0.45)
            z_c = 0.04 * math.sin(u * math.pi)

            # Pterostigma thickening near tip (u = 0.75 .. 0.88)
            rad = 0.015 if 0.75 <= u <= 0.88 else 0.009
            mat_c = Matrix.Translation((x_c, w_top, z_c))
            bmesh.ops.create_icosphere(bm_costa, subdivisions=1, radius=rad, matrix=mat_c)

        mesh_costa = bpy.data.meshes.new(name + "_Costa")
        bm_costa.to_mesh(mesh_costa)
        bm_costa.free()

        obj_costa = bpy.data.objects.new(name + "_Costa", mesh_costa)
        obj_costa.location = base_pos
        obj_costa.rotation_euler = rot
        bpy.context.collection.objects.link(obj_costa)
        parts.append(obj_costa)

    # -------------------------------------------------------------
    # 6. JOIN INTO SINGLE UNIFIED DRAGONFLY OBJECT
    # -------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)

    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()

    final_dragonfly = bpy.context.view_layer.objects.active
    final_dragonfly.name = "Dragonfly"
    bpy.ops.object.shade_smooth()
    final_dragonfly.location = (0, 0, 0)

    return final_dragonfly

create_dragonfly()
