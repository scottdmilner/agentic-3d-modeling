import math
import bmesh
import bpy
from mathutils import Vector, Euler, Matrix


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_carapace():
    """Generates an anatomically detailed shore crab carapace with dorsal grooves,
    granulations, 5 anterolateral teeth, rostrum, and orbital cutouts."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)

    for v in bm.verts:
        x, y, z = v.co

        # Base proportions of shore crab (wide, low-profile oval)
        w_factor = 1.48 * (1.0 - 0.12 * (y - 0.05) ** 2 - 0.14 * max(0.0, -y) ** 1.3)
        x *= w_factor

        # Vertical profile (flattened dorsal dome vs ventral sternum)
        if z >= 0:
            z *= 0.40
            abs_x = abs(x)

            # Central dorsal dome (gastric elevation)
            r_center = math.hypot(x * 0.8, y - 0.05)
            z += 0.08 * math.exp(-3.2 * r_center**2)

            # Cardiac hump (rear central elevation)
            r_cardiac = math.hypot(x * 1.2, y + 0.30)
            z += 0.055 * math.exp(-7.0 * r_cardiac**2)

            # Branchial lateral humps (left & right side lobes)
            r_branch_L = math.hypot(x - 0.65, y + 0.05)
            r_branch_R = math.hypot(x + 0.65, y + 0.05)
            z += 0.045 * (
                math.exp(-5.5 * r_branch_L**2) + math.exp(-5.5 * r_branch_R**2)
            )

            # Anatomical Cervical Groove (transverse U-shaped depression)
            cg_y = 0.12 - 0.22 * (x / 1.2) ** 2
            dist_cg = abs(y - cg_y)
            if dist_cg < 0.12 and abs_x < 0.95:
                z -= 0.038 * (1.0 - dist_cg / 0.12)

            # Gastro-cardiac H-shaped longitudinal grooves
            dist_hg = abs(abs_x - 0.22)
            if dist_hg < 0.08 and -0.28 < y < 0.20:
                z -= 0.026 * (1.0 - dist_hg / 0.08)

            # Surface texture profile (granulations / micro-rugosity)
            granule = 0.012 * math.sin(x * 26.0 + y * 13.0) * math.cos(
                x * 13.0 - y * 26.0
            ) + 0.006 * math.sin(x * 48.0) * math.sin(y * 48.0)
            z += granule * max(0.0, 1.0 - abs_x / 1.35)
        else:
            z *= 0.25
            # Sternal basin / depression underneath
            r_stern = math.hypot(x, y + 0.1)
            if r_stern < 0.70:
                z *= 0.60

        # Marginal Edge Ridge (Carina flare) along the lateral rim
        abs_z = abs(z)
        if abs_z < 0.15:
            ridge_factor = 1.0 + 0.075 * (1.0 - abs_z / 0.15)
            x *= ridge_factor
            y *= ridge_factor

        # Anterolateral Serrated Teeth (5 distinct sharp teeth along side margins)
        if 0.0 <= y <= 0.64 and abs(x) > 0.45:
            t_side = y / 0.64
            tooth_wave = math.sin(t_side * 5.0 * math.pi * 2.0 - 0.5)
            if tooth_wave > 0:
                spine_push = (tooth_wave**0.75) * 0.085
                x += math.copysign(spine_push, x)
                y += spine_push * 0.28
                if abs_z < 0.14:
                    z += 0.025 * tooth_wave

        # Frontal Margin: Central Rostrum, Orbital socket cutouts, and Orbital Spines
        if y > 0.52:
            abs_x = abs(x)
            # Central Rostrum (tridactyl / 3-lobed projection)
            if abs_x <= 0.22:
                rost_t = 1.0 - (abs_x / 0.22) ** 2
                y += 0.095 * rost_t
                y += 0.015 * math.cos(abs_x * 45.0) * rost_t
                z += 0.022 * rost_t
            # Deep Orbital Socket Notches
            elif 0.22 < abs_x < 0.52:
                socket_t = math.sin((abs_x - 0.22) / 0.30 * math.pi)
                y -= 0.14 * socket_t
                z -= 0.06 * socket_t
            # Outer Orbital Spines
            elif 0.52 <= abs_x < 0.65:
                spine_t = math.sin((abs_x - 0.52) / 0.13 * math.pi)
                y += 0.065 * spine_t
                x += math.copysign(0.045 * spine_t, x)

        v.co = Vector((x, y, z))

    bm.to_mesh(mesh)
    bm.free()

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2
    subsurf.levels = 2

    for p in mesh.polygons:
        p.use_smooth = True

    return obj


def create_eyestalk(is_right, parent_obj):
    side = 1.0 if is_right else -1.0

    bm_stalk = bmesh.new()

    # Socket base collar
    bmesh.ops.create_cone(
        bm_stalk,
        cap_ends=True,
        segments=16,
        radius1=0.045,
        radius2=0.035,
        depth=0.04,
        matrix=Matrix.Translation((0, 0, 0.02)),
    )

    # Main cylindrical eyestalk
    bmesh.ops.create_cone(
        bm_stalk,
        cap_ends=True,
        segments=16,
        radius1=0.035,
        radius2=0.03,
        depth=0.18,
        matrix=Matrix.Translation((0, 0, 0.11)),
    )

    mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm_stalk.to_mesh(mesh_stalk)
    bm_stalk.free()

    stalk_obj = bpy.data.objects.new(
        f"Eyestalk_{'R' if is_right else 'L'}", mesh_stalk
    )
    bpy.context.collection.objects.link(stalk_obj)
    stalk_obj.parent = parent_obj

    for p in mesh_stalk.polygons:
        p.use_smooth = True

    # Terminal spherical eye bulb (cornea)
    bm_eye = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye, u_segments=20, v_segments=16, radius=0.052)
    for v in bm_eye.verts:
        v.co.y *= 1.25

    mesh_eye = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
    bm_eye.to_mesh(mesh_eye)
    bm_eye.free()

    eye_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_eye)
    bpy.context.collection.objects.link(eye_obj)
    eye_obj.parent = stalk_obj
    eye_obj.location = Vector((0, 0, 0.20))

    for p in mesh_eye.polygons:
        p.use_smooth = True

    stalk_obj.location = Vector((side * 0.37, 0.48, 0.03))
    stalk_obj.rotation_euler = Euler(
        (
            math.radians(65),
            math.radians(-side * 15),
            math.radians(side * 10),
        ),
        "XYZ",
    )


def create_ring_faces(bm, rings):
    """Utility to bridge ring vertex loops into quad strip geometry."""
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        n = len(r1)
        for j in range(n):
            jn = (j + 1) % n
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def build_propodus_and_fixed_finger(scale, side):
    """Builds palm (propodus body) with integrated curved fixed lower finger and inner teeth."""
    bm = bmesh.new()
    num_rings = 28
    rings = []

    for i in range(num_rings):
        ring_verts = []

        if i <= 10:
            # Palm body section (Y from -0.32 to 0.38)
            t = i / 10.0
            cy = (-0.32 + t * 0.70) * scale
            cz = 0.0
            cx = 0.0
            h = (0.28 + 0.12 * math.sin(t * math.pi)) * scale
            w = (0.20 + 0.08 * math.sin(t * math.pi)) * scale

            for j in range(8):
                ang = 2.0 * math.pi * j / 8.0
                vx = cx + side * math.sin(ang) * w * 0.5
                vz = cz + math.cos(ang) * h * 0.5
                ring_verts.append(bm.verts.new(Vector((vx, cy, vz))))

        elif i <= 13:
            # Pivot socket transition shelf (Y from 0.38 to 0.46)
            t = (i - 10) / 3.0
            cy = (0.38 + t * 0.08) * scale
            cz = -0.04 * t * scale
            cx = -side * 0.01 * t * scale
            h = (0.35 - 0.10 * t) * scale
            w = (0.24 - 0.06 * t) * scale

            for j in range(8):
                ang = 2.0 * math.pi * j / 8.0
                vx = cx + side * math.sin(ang) * w * 0.5
                vz = cz + math.cos(ang) * h * 0.5
                if j in (0, 1, 7):
                    vz -= 0.06 * t * scale
                ring_verts.append(bm.verts.new(Vector((vx, cy, vz))))

        else:
            # Fixed lower finger (Y from 0.46 to 1.10)
            t = (i - 13) / (num_rings - 14)
            cy = (0.46 + t * 0.64) * scale
            cz = (-0.05 - 0.04 * t + 0.13 * (t**2.2)) * scale
            cx = (-side * 0.045 * (t**1.4)) * scale

            h = (0.22 * ((1.0 - t) ** 0.65) + 0.035) * scale
            w = (0.15 * ((1.0 - t) ** 0.75) + 0.025) * scale

            # Serrated molar teeth along inner cutting edge
            tooth_pop = 0.0
            if 0.12 < t < 0.85:
                tw = math.sin((t - 0.12) / 0.73 * 4.0 * math.pi * 2.0)
                if tw > 0:
                    tooth_pop = (tw**0.7) * 0.038 * scale

            # 8-vertex blade profile with sharp keels and inner cutting edge
            v0 = Vector((cx, cy, cz + h * 0.50))
            v1 = Vector((cx + side * w * 0.45, cy, cz + h * 0.32))
            v2 = Vector((cx + side * w * 0.50, cy, cz))
            v3 = Vector((cx + side * w * 0.40, cy, cz - h * 0.35))
            v4 = Vector((cx, cy, cz - h * 0.50))
            v5 = Vector((cx - side * w * 0.35, cy, cz - h * 0.30))
            v6 = Vector(
                (
                    cx - side * (w * 0.40 + tooth_pop),
                    cy,
                    cz + h * 0.05 + tooth_pop * 0.3,
                )
            )
            v7 = Vector((cx - side * w * 0.35, cy, cz + h * 0.32))

            for v_co in [v0, v1, v2, v3, v4, v5, v6, v7]:
                ring_verts.append(bm.verts.new(v_co))

        rings.append(ring_verts)

    create_ring_faces(bm, rings)
    return bm


def build_dactylus(scale, side):
    """Builds movable upper pincer finger with sharp tip and inner serrations."""
    bm = bmesh.new()
    num_rings = 20
    rings = []

    for i in range(num_rings):
        t = i / (num_rings - 1)
        cy = (t * 0.65) * scale
        cz = (0.04 * math.sin(t * math.pi) - 0.15 * (t**2.1)) * scale
        cx = (-side * 0.045 * (t**1.4)) * scale

        h = (0.20 * ((1.0 - t) ** 0.65) + 0.030) * scale
        w = (0.14 * ((1.0 - t) ** 0.75) + 0.022) * scale

        tooth_pop = 0.0
        if 0.12 < t < 0.85:
            tw = math.sin((t - 0.12) / 0.73 * 4.5 * math.pi * 2.0 + 0.5)
            if tw > 0:
                tooth_pop = (tw**0.7) * 0.035 * scale

        # Vertices for upper finger (cutting edge at bottom inner v5)
        v0 = Vector((cx, cy, cz + h * 0.50))
        v1 = Vector((cx + side * w * 0.45, cy, cz + h * 0.32))
        v2 = Vector((cx + side * w * 0.50, cy, cz))
        v3 = Vector((cx + side * w * 0.40, cy, cz - h * 0.35))
        v4 = Vector((cx, cy, cz - h * 0.50))
        v5 = Vector(
            (
                cx - side * (w * 0.40 + tooth_pop),
                cy,
                cz - h * 0.10 - tooth_pop * 0.3,
            )
        )
        v6 = Vector((cx - side * w * 0.35, cy, cz - h * 0.30))
        v7 = Vector((cx - side * w * 0.35, cy, cz + h * 0.32))

        ring_verts = []
        for v_co in [v0, v1, v2, v3, v4, v5, v6, v7]:
            ring_verts.append(bm.verts.new(v_co))
        rings.append(ring_verts)

    create_ring_faces(bm, rings)
    return bm


def create_claw(is_dominant, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.45 if is_dominant else 0.95

    # 1. Merus (Arm segment attached to carapace)
    bm_merus = bmesh.new()
    bmesh.ops.create_cone(
        bm_merus,
        cap_ends=True,
        segments=14,
        radius1=0.10 * scale,
        radius2=0.13 * scale,
        depth=0.35 * scale,
    )
    for v in bm_merus.verts:
        v.co.x *= 1.3
        v.co.z *= 0.85

    mesh_merus = bpy.data.meshes.new(
        f"MerusMesh_{'Dom' if is_dominant else 'Sub'}_{'R' if is_right else 'L'}"
    )
    bm_merus.to_mesh(mesh_merus)
    bm_merus.free()

    merus_obj = bpy.data.objects.new(
        f"Claw_Merus_{'R' if is_right else 'L'}", mesh_merus
    )
    bpy.context.collection.objects.link(merus_obj)
    merus_obj.parent = parent_obj
    merus_obj.location = Vector((side * 0.68, 0.48, -0.12))
    merus_obj.rotation_euler = Euler(
        (
            math.radians(15),
            math.radians(side * 40),
            math.radians(side * 25),
        ),
        "XYZ",
    )
    for p in mesh_merus.polygons:
        p.use_smooth = True

    # 2. Carpus (Wrist joint)
    bm_carpus = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm_carpus, u_segments=16, v_segments=12, radius=0.16 * scale
    )
    for v in bm_carpus.verts:
        x, y, z = v.co
        x *= 1.15
        y *= 1.3
        if x * side < -0.05 and y > 0:
            x -= side * 0.06 * scale
        v.co = Vector((x, y, z))

    mesh_carpus = bpy.data.meshes.new(
        f"CarpusMesh_{'Dom' if is_dominant else 'Sub'}_{'R' if is_right else 'L'}"
    )
    bm_carpus.to_mesh(mesh_carpus)
    bm_carpus.free()

    carpus_obj = bpy.data.objects.new(
        f"Claw_Carpus_{'R' if is_right else 'L'}", mesh_carpus
    )
    bpy.context.collection.objects.link(carpus_obj)
    carpus_obj.parent = merus_obj
    carpus_obj.location = Vector((side * 0.18 * scale, 0.22 * scale, 0))
    carpus_obj.rotation_euler = Euler(
        (math.radians(-10), math.radians(-side * 30), math.radians(side * 40)),
        "XYZ",
    )
    for p in mesh_carpus.polygons:
        p.use_smooth = True

    # 3. Propodus (Palm + Fixed Lower Blade)
    bm_palm = build_propodus_and_fixed_finger(scale=scale, side=side)
    mesh_palm = bpy.data.meshes.new(
        f"PalmMesh_{'Dom' if is_dominant else 'Sub'}_{'R' if is_right else 'L'}"
    )
    bm_palm.to_mesh(mesh_palm)
    bm_palm.free()

    palm_obj = bpy.data.objects.new(
        f"Claw_Palm_{'R' if is_right else 'L'}", mesh_palm
    )
    bpy.context.collection.objects.link(palm_obj)
    palm_obj.parent = carpus_obj
    palm_obj.location = Vector((side * 0.15 * scale, 0.25 * scale, 0))
    palm_obj.rotation_euler = Euler(
        (math.radians(10), math.radians(-side * 15), math.radians(-side * 20)),
        "XYZ",
    )

    sub_p = palm_obj.modifiers.new("Subsurf", "SUBSURF")
    sub_p.levels = 2
    sub_p.render_levels = 2
    for p in mesh_palm.polygons:
        p.use_smooth = True

    # 4. Movable Upper Finger (Dactylus) hinged with open pincer gap
    bm_dact = build_dactylus(scale=scale, side=side)
    mesh_dact = bpy.data.meshes.new(
        f"DactMesh_{'Dom' if is_dominant else 'Sub'}_{'R' if is_right else 'L'}"
    )
    bm_dact.to_mesh(mesh_dact)
    bm_dact.free()

    dact_obj = bpy.data.objects.new(
        f"Claw_Dactyl_{'R' if is_right else 'L'}", mesh_dact
    )
    bpy.context.collection.objects.link(dact_obj)
    dact_obj.parent = palm_obj
    dact_obj.location = Vector((side * 0.01 * scale, 0.36 * scale, 0.06 * scale))

    # Distinct open pincer angle
    open_angle = -32 if is_dominant else -26
    dact_obj.rotation_euler = Euler(
        (math.radians(open_angle), math.radians(side * 4), math.radians(-side * 6)),
        "XYZ",
    )

    sub_d = dact_obj.modifiers.new("Subsurf", "SUBSURF")
    sub_d.levels = 2
    sub_d.render_levels = 2
    for p in mesh_dact.polygons:
        p.use_smooth = True


def create_walking_leg(leg_idx, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    scales = [0.88, 1.0, 0.95, 0.82]
    scale = scales[leg_idx]

    y_offsets = [0.25, -0.02, -0.28, -0.52]
    x_offsets = [1.05, 1.15, 1.12, 0.98]
    z_offset = -0.16
    z_angles = [35, 10, -20, -50]

    leg_root = bpy.data.objects.new(
        f"LegRoot_{leg_idx+1}_{'R' if is_right else 'L'}", None
    )
    bpy.context.collection.objects.link(leg_root)
    leg_root.parent = parent_obj
    leg_root.location = Vector(
        (side * x_offsets[leg_idx], y_offsets[leg_idx], z_offset)
    )
    leg_root.rotation_euler = Euler(
        (
            math.radians(5),
            math.radians(0),
            math.radians(side * z_angles[leg_idx]),
        ),
        "XYZ",
    )

    # 1. Merus
    bm_merus = bmesh.new()
    merus_len = 0.38 * scale
    bmesh.ops.create_cone(
        bm_merus,
        cap_ends=True,
        segments=14,
        radius1=0.065 * scale,
        radius2=0.048 * scale,
        depth=merus_len,
        matrix=Matrix.Translation((0, 0, merus_len * 0.5)),
    )
    for v in bm_merus.verts:
        v.co.y *= 0.6
        v.co.z += math.sin(v.co.z / merus_len * math.pi) * 0.025 * scale

    bmesh.ops.create_uvsphere(
        bm_merus,
        u_segments=12,
        v_segments=8,
        radius=0.052 * scale,
        matrix=Matrix.Translation((0, 0, merus_len)),
    )

    mesh_merus = bpy.data.meshes.new(
        f"LegMesh_Merus_{leg_idx}_{'R' if is_right else 'L'}"
    )
    bm_merus.to_mesh(mesh_merus)
    bm_merus.free()

    obj_merus = bpy.data.objects.new(
        f"Leg_{leg_idx+1}_Merus_{'R' if is_right else 'L'}", mesh_merus
    )
    bpy.context.collection.objects.link(obj_merus)
    obj_merus.parent = leg_root
    obj_merus.rotation_euler = Euler(
        (math.radians(-5), math.radians(side * 65), 0), "XYZ"
    )
    for p in mesh_merus.polygons:
        p.use_smooth = True

    # 2. Carpus
    bm_carpus = bmesh.new()
    carpus_len = 0.28 * scale
    bmesh.ops.create_cone(
        bm_carpus,
        cap_ends=True,
        segments=14,
        radius1=0.048 * scale,
        radius2=0.038 * scale,
        depth=carpus_len,
        matrix=Matrix.Translation((0, 0, carpus_len * 0.5)),
    )
    for v in bm_carpus.verts:
        v.co.y *= 0.6
    bmesh.ops.create_uvsphere(
        bm_carpus,
        u_segments=12,
        v_segments=8,
        radius=0.042 * scale,
        matrix=Matrix.Translation((0, 0, carpus_len)),
    )

    mesh_carpus = bpy.data.meshes.new(
        f"LegMesh_Carpus_{leg_idx}_{'R' if is_right else 'L'}"
    )
    bm_carpus.to_mesh(mesh_carpus)
    bm_carpus.free()

    obj_carpus = bpy.data.objects.new(
        f"Leg_{leg_idx+1}_Carpus_{'R' if is_right else 'L'}", mesh_carpus
    )
    bpy.context.collection.objects.link(obj_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((0, 0, merus_len))
    obj_carpus.rotation_euler = Euler(
        (math.radians(0), math.radians(side * 50), 0), "XYZ"
    )
    for p in mesh_carpus.polygons:
        p.use_smooth = True

    # 3. Propodus
    bm_prop = bmesh.new()
    prop_len = 0.30 * scale
    bmesh.ops.create_cone(
        bm_prop,
        cap_ends=True,
        segments=14,
        radius1=0.038 * scale,
        radius2=0.026 * scale,
        depth=prop_len,
        matrix=Matrix.Translation((0, 0, prop_len * 0.5)),
    )
    for v in bm_prop.verts:
        v.co.y *= 0.55
    bmesh.ops.create_uvsphere(
        bm_prop,
        u_segments=12,
        v_segments=8,
        radius=0.030 * scale,
        matrix=Matrix.Translation((0, 0, prop_len)),
    )

    mesh_prop = bpy.data.meshes.new(
        f"LegMesh_Prop_{leg_idx}_{'R' if is_right else 'L'}"
    )
    bm_prop.to_mesh(mesh_prop)
    bm_prop.free()

    obj_prop = bpy.data.objects.new(
        f"Leg_{leg_idx+1}_Prop_{'R' if is_right else 'L'}", mesh_prop
    )
    bpy.context.collection.objects.link(obj_prop)
    obj_prop.parent = obj_carpus
    obj_prop.location = Vector((0, 0, carpus_len))
    obj_prop.rotation_euler = Euler(
        (math.radians(0), math.radians(side * 35), 0), "XYZ"
    )
    for p in mesh_prop.polygons:
        p.use_smooth = True

    # 4. Dactylus
    bm_dact = bmesh.new()
    dact_len = 0.24 * scale
    num_pts = 12
    prev_ring = []
    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = t * dact_len
        x = -side * (t**1.8) * 0.04 * scale
        y = -(t**2) * 0.02 * scale
        r = (0.024 * (1.0 - t**0.85) + 0.002) * scale

        ring = []
        center = Vector((x, y, z))
        for j in range(8):
            ang = 2 * math.pi * j / 8
            offset = Vector((math.cos(ang) * r, math.sin(ang) * r * 0.55, 0))
            v = bm_dact.verts.new(center + offset)
            ring.append(v)
        if prev_ring:
            for j in range(8):
                jn = (j + 1) % 8
                bm_dact.faces.new([prev_ring[j], ring[j], ring[jn], prev_ring[jn]])
        prev_ring = ring
    bm_dact.faces.new(prev_ring)

    mesh_dact = bpy.data.meshes.new(
        f"LegMesh_Dact_{leg_idx}_{'R' if is_right else 'L'}"
    )
    bm_dact.to_mesh(mesh_dact)
    bm_dact.free()

    obj_dact = bpy.data.objects.new(
        f"Leg_{leg_idx+1}_Dact_{'R' if is_right else 'L'}", mesh_dact
    )
    bpy.context.collection.objects.link(obj_dact)
    obj_dact.parent = obj_prop
    obj_dact.location = Vector((0, 0, prop_len))
    obj_dact.rotation_euler = Euler((0, math.radians(side * 15), 0), "XYZ")
    for p in mesh_dact.polygons:
        p.use_smooth = True


def main():
    clear_scene()

    # Main contoured & textured Carapace
    carapace = create_carapace()

    # Eyestalks with corneas
    create_eyestalk(is_right=True, parent_obj=carapace)
    create_eyestalk(is_right=False, parent_obj=carapace)

    # Articulated Chelipeds with defined pincer digits and open gap
    create_claw(is_dominant=True, is_right=True, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, parent_obj=carapace)

    # 4 Pairs of Segmented Walking Legs
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)


if __name__ == "__main__":
    main()
