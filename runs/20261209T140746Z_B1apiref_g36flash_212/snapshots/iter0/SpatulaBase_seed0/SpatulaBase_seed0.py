import math
import bmesh
import bpy


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_dark_brown_material():
    mat = bpy.data.materials.new(name="DarkBrownMaterial")
    if mat.node_tree:
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.08, 0.04, 0.02, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.35
    return mat


def create_slot_cutter(name, x_center, z_bot, z_top, width, y_min=-0.03, y_max=0.03):
    bm = bmesh.new()
    r = width / 2.0
    num_arc_pts = 10

    profile_xz = []

    # Top semi-circle
    top_cz = z_top - r
    for i in range(num_arc_pts + 1):
        ang = math.pi * i / num_arc_pts
        x = x_center + r * math.cos(ang)
        z = top_cz + r * math.sin(ang)
        profile_xz.append((x, z))

    # Bottom semi-circle
    bot_cz = z_bot + r
    for i in range(num_arc_pts + 1):
        ang = math.pi + math.pi * i / num_arc_pts
        x = x_center + r * math.cos(ang)
        z = bot_cz + r * math.sin(ang)
        profile_xz.append((x, z))

    v_front = [bm.verts.new((px, y_max, pz)) for px, pz in profile_xz]
    v_back = [bm.verts.new((px, y_min, pz)) for px, pz in profile_xz]

    N = len(profile_xz)
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([v_front[i], v_front[i_next], v_back[i_next], v_back[i]])

    bm.faces.new(v_front)
    bm.faces.new(list(reversed(v_back)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_hole_cutter(name, x_center, y_center, z_center, radius, length=0.08, num_segments=24):
    bm = bmesh.new()
    half_l = length / 2.0

    v_front = []
    v_back = []

    for i in range(num_segments):
        ang = 2.0 * math.pi * i / num_segments
        x = x_center + radius * math.cos(ang)
        z = z_center + radius * math.sin(ang)

        v_front.append(bm.verts.new((x, y_center + half_l, z)))
        v_back.append(bm.verts.new((x, y_center - half_l, z)))

    N = num_segments
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([v_front[i], v_front[i_next], v_back[i_next], v_back[i]])

    bm.faces.new(v_front)
    bm.faces.new(list(reversed(v_back)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_spatula():
    reset_scene()

    # Station cross-section profiles along height (Z axis)
    # (z, width, thickness, y_center, superellipse_n, z_front_arc)
    stations = [
        (0.000, 0.076, 0.0012, 0.0006, 0.35, 0.003),
        (0.008, 0.076, 0.0020, 0.0010, 0.40, 0.002),
        (0.025, 0.076, 0.0028, 0.0014, 0.45, 0.000),
        (0.050, 0.075, 0.0032, 0.0016, 0.50, 0.000),
        (0.075, 0.072, 0.0035, 0.0020, 0.55, 0.000),
        (0.095, 0.062, 0.0045, 0.0035, 0.60, 0.000),
        (0.115, 0.038, 0.0065, 0.0060, 0.70, 0.000),
        (0.135, 0.022, 0.0090, 0.0100, 0.75, 0.000),
        (0.155, 0.019, 0.0105, 0.0130, 0.80, 0.000),
        (0.185, 0.018, 0.0115, 0.0150, 0.85, 0.000),
        (0.225, 0.021, 0.0125, 0.0160, 0.85, 0.000),
        (0.265, 0.019, 0.0110, 0.0160, 0.85, 0.000),
        (0.288, 0.021, 0.0095, 0.0150, 0.80, 0.000),
        (0.298, 0.023, 0.0088, 0.0150, 0.80, 0.000),
        (0.308, 0.021, 0.0082, 0.0150, 0.80, 0.000),
        (0.316, 0.015, 0.0065, 0.0150, 0.90, 0.000),
        (0.320, 0.004, 0.0020, 0.0150, 1.00, 0.000),
    ]

    bm = bmesh.new()
    rings = []
    num_pts = 32

    for z, w, t, yc, n_exp, z_arc in stations:
        ring_verts = []
        w2 = w / 2.0
        t2 = t / 2.0
        for i in range(num_pts):
            angle = 2.0 * math.pi * i / num_pts
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x_sign = 1.0 if cos_a >= 0 else -1.0
            y_sign = 1.0 if sin_a >= 0 else -1.0

            x = x_sign * (abs(cos_a) ** n_exp) * w2
            y = yc + y_sign * (abs(sin_a) ** n_exp) * t2

            z_eff = z
            if z_arc > 0:
                norm_x = x / w2 if w2 > 0 else 0
                z_eff -= z_arc * (1.0 - norm_x**2)

            v = bm.verts.new((x, y, z_eff))
            ring_verts.append(v)
        rings.append(ring_verts)

    # Loft side faces between consecutive rings
    for k in range(len(rings) - 1):
        r1 = rings[k]
        r2 = rings[k + 1]
        for i in range(num_pts):
            i_next = (i + 1) % num_pts
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Bottom cap (blade front edge)
    v_bot_center = bm.verts.new((0.0, stations[0][3], stations[0][0]))
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        bm.faces.new([v_bot_center, rings[0][i_next], rings[0][i]])

    # Top cap (handle top)
    v_top_center = bm.verts.new((0.0, stations[-1][3], stations[-1][0]))
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        bm.faces.new([v_top_center, rings[-1][i], rings[-1][i_next]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    spatula_mesh = bpy.data.meshes.new("KitchenSpatulaMesh")
    bm.to_mesh(spatula_mesh)
    bm.free()

    spatula_obj = bpy.data.objects.new("KitchenSpatula", spatula_mesh)
    bpy.context.collection.objects.link(spatula_obj)

    # Cutters for hanging hole and slotted blade
    cutters = [
        create_hole_cutter("HangingHoleCutter", 0.0, 0.015, 0.298, 0.0042),
        create_slot_cutter("SlotMid", 0.0, 0.022, 0.078, 0.0055),
        create_slot_cutter("SlotLeft", -0.018, 0.028, 0.072, 0.0050),
        create_slot_cutter("SlotRight", 0.018, 0.028, 0.072, 0.0050),
    ]

    for cutter in cutters:
        mod = spatula_obj.modifiers.new(name="BoolCut", type="BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "FLOAT"
        mod.object = cutter

        bpy.context.view_layer.objects.active = spatula_obj
        spatula_obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)

        bpy.data.objects.remove(cutter, do_unlink=True)

    # Edge finish bevel
    bevel_mod = spatula_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel_mod.width = 0.0005
    bevel_mod.segments = 2
    bevel_mod.limit_method = "ANGLE"
    bevel_mod.angle_limit = math.radians(35.0)

    bpy.context.view_layer.objects.active = spatula_obj
    spatula_obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Apply material
    mat = create_dark_brown_material()
    spatula_obj.data.materials.append(mat)

    # Center origin at geometry bounds center and move object to world origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    spatula_obj.location = (0, 0, 0)


build_spatula()
