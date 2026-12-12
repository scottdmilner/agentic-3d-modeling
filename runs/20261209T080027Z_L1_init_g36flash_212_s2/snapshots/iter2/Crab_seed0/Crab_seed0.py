import math
import bmesh
import bpy
from mathutils import Vector, Euler, Matrix


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_carapace():
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=36, radius=1.0)

    for v in bm.verts:
        x, y, z = v.co

        # Base proportions of shore crab (wide, low profile)
        w_factor = 1.45 * (1.0 - 0.14 * (y - 0.1) ** 2 - 0.15 * max(0.0, -y) ** 1.3)
        x *= w_factor

        # Vertical profile (flattened dorsal dome vs ventral sternum)
        if z < 0:
            z *= 0.28
            # Sternal basin / depression underneath
            r_center = math.hypot(x, y)
            if r_center < 0.75:
                z *= 0.65
        else:
            z *= 0.42
            # Dorsal regions (gastric, cardiac, branchial humps)
            r_gastric = math.hypot(x, y - 0.2)
            if r_gastric < 0.55:
                z += 0.07 * (1.0 - (r_gastric / 0.55) ** 2)

            # Branchial lateral humps
            r_branchial = math.hypot(abs(x) - 0.65, y + 0.05)
            if r_branchial < 0.45:
                z += 0.04 * (1.0 - (r_branchial / 0.45) ** 2)

        # Marginal Edge Ridge (Carina) flare along the equator
        abs_z = abs(z)
        if abs_z < 0.14:
            ridge_factor = 1.0 + 0.06 * (1.0 - abs_z / 0.14)
            x *= ridge_factor
            y *= ridge_factor

        # Anterolateral Teeth / Spines (5 distinct serrated teeth along side margins)
        if 0.0 <= y <= 0.62 and abs(x) > 0.45:
            t_side = y / 0.62
            tooth_wave = math.sin(t_side * 5.0 * math.pi * 2.0 - 0.5)
            if tooth_wave > 0:
                spine_push = (tooth_wave**0.8) * 0.07
                x += math.copysign(spine_push, x)
                y += spine_push * 0.25
                if abs_z < 0.12:
                    z += 0.02 * tooth_wave

        # Frontal Margin: Rostrum, Orbital sockets, and Orbital Spines
        if y > 0.52:
            abs_x = abs(x)
            # Central Rostrum (tridactyl / bilobed central projection)
            if abs_x <= 0.22:
                rost_t = 1.0 - (abs_x / 0.22) ** 2
                y += 0.09 * rost_t
                y += 0.015 * math.cos(abs_x * 45.0) * rost_t
                z += 0.02 * rost_t
            # Orbital Socket Recesses (where eye stalks sit)
            elif 0.22 < abs_x < 0.52:
                socket_t = math.sin((abs_x - 0.22) / 0.30 * math.pi)
                y -= 0.13 * socket_t
                z -= 0.05 * socket_t
            # Outer Orbital Spine (framing the outer corner of orbit)
            elif 0.52 <= abs_x < 0.65:
                spine_t = math.sin((abs_x - 0.52) / 0.13 * math.pi)
                y += 0.06 * spine_t
                x += math.copysign(0.04 * spine_t, x)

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

    # Position in orbital socket protruding forward and upward
    stalk_obj.location = Vector((side * 0.37, 0.48, 0.03))
    stalk_obj.rotation_euler = Euler(
        (
            math.radians(65),
            math.radians(-side * 15),
            math.radians(side * 10),
        ),
        "XYZ",
    )


def build_claw_blade(is_dactylus, scale, side):
    """Generates a curved pincer blade with serrated inner teeth."""
    bm = bmesh.new()
    length = 0.65 * scale
    num_rings = 16

    rings = []
    for i in range(num_rings):
        t = i / (num_rings - 1)
        y = t * length

        if is_dactylus:
            z = math.sin(t * math.pi) * 0.12 * scale - (t**2) * 0.15 * scale
            x = -side * (t**1.5) * 0.08 * scale
        else:
            z = -(t**1.8) * 0.05 * scale + (t**3) * 0.10 * scale
            x = -side * (t**1.5) * 0.06 * scale

        center = Vector((x, y, z))
        height = (0.16 * (1.0 - t * 0.85) + 0.02) * scale
        thickness = (0.09 * (1.0 - t * 0.88) + 0.012) * scale

        tooth = 0.0
        if 0.15 < t < 0.85:
            tooth = math.sin(t * math.pi * 12.0) * 0.015 * scale

        v_top = bm.verts.new(center + Vector((0, 0, height * 0.5)))
        v_in = bm.verts.new(
            center
            + Vector((-side * (thickness * 0.5 + tooth), 0, -tooth * 0.5))
        )
        v_bot = bm.verts.new(center + Vector((0, 0, -height * 0.5)))
        v_out = bm.verts.new(center + Vector((side * thickness * 0.5, 0, 0)))

        rings.append([v_top, v_in, v_bot, v_out])

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    bm.faces.new(rings[-1])
    bm.faces.new(list(reversed(rings[0])))
    return bm


def create_claw(is_dominant, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.45 if is_dominant else 0.9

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
    merus_x = side * 0.68
    merus_obj.location = Vector((merus_x, 0.48, -0.12))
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

    # 2. Carpus (Wrist joint with inner spine)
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
    bm_palm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm_palm, u_segments=24, v_segments=16, radius=0.28 * scale
    )
    for v in bm_palm.verts:
        x, y, z = v.co
        x *= 0.75
        y *= 1.35
        z *= 0.9
        if z > 0.1 * scale:
            z += math.sin(x * 20.0) * 0.01 * scale
        v.co = Vector((x, y, z))

    bm_fixed = build_claw_blade(is_dactylus=False, scale=scale, side=side)
    bmesh.ops.transform(
        bm_fixed, matrix=Matrix.Translation((0, 0.32 * scale, -0.06 * scale))
    )
    v_map = {}
    for v in bm_fixed.verts:
        v_map[v] = bm_palm.verts.new(v.co)
    for f in bm_fixed.faces:
        bm_palm.faces.new([v_map[v] for v in f.verts])
    bm_fixed.free()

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

    # 4. Movable Upper Finger (Dactylus) - Open pincer tip
    bm_dact = build_claw_blade(is_dactylus=True, scale=scale, side=side)
    bmesh.ops.create_cone(
        bm_dact,
        cap_ends=True,
        segments=12,
        radius1=0.04 * scale,
        radius2=0.04 * scale,
        depth=0.12 * scale,
        matrix=Matrix.Rotation(math.radians(90), 4, "Y"),
    )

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
    dact_obj.location = Vector((0, 0.30 * scale, 0.10 * scale))

    open_angle = -32 if is_dominant else -22
    dact_obj.rotation_euler = Euler(
        (math.radians(open_angle), math.radians(side * 5), 0), "XYZ"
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

    # Leg roots positioned along lower lateral margins of carapace
    y_offsets = [0.25, -0.02, -0.28, -0.52]
    x_offsets = [1.05, 1.15, 1.12, 0.98]
    z_offset = -0.16

    # Leg fan angles around Z axis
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

    # 1. Merus (Extends OUTWARD and slightly UPWARD from carapace side rim)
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
        v.co.y *= 0.6  # flatten cross-section
        v.co.z += math.sin(v.co.z / merus_len * math.pi) * 0.025 * scale

    # Swollen knee condyle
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
    # Rotated outward around Y axis
    obj_merus.rotation_euler = Euler(
        (math.radians(-5), math.radians(side * 65), 0), "XYZ"
    )
    for p in mesh_merus.polygons:
        p.use_smooth = True

    # 2. Carpus (Middle joint bending DOWNWARD and OUTWARD)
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

    # 3. Propodus (Extends DOWNWARD towards ground)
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

    # 4. Dactylus (Curved sharp tip reaching ground)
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

    # Main Body Carapace
    carapace = create_carapace()

    # Distinct Eyestalks in orbital sockets
    create_eyestalk(is_right=True, parent_obj=carapace)
    create_eyestalk(is_right=False, parent_obj=carapace)

    # Articulated Chelipeds (Dominant right claw, smaller left minor claw)
    create_claw(is_dominant=True, is_right=True, parent_obj=carapace)
    create_claw(is_dominant=False, is_right=False, parent_obj=carapace)

    # 4 Pairs of Segmented Walking Legs emerging from lower lateral margins
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)


if __name__ == "__main__":
    main()
