import bpy
import bmesh
import math
from mathutils import Vector, Matrix


def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_revolved_mesh(name, profile_pts, num_segments=128):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    n_pts = len(profile_pts)
    rings = []

    for i in range(num_segments):
        angle = (2.0 * math.pi * i) / num_segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        ring_verts = []
        for r, z in profile_pts:
            x = r * cos_a
            y = r * sin_a
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(num_segments):
        next_i = (i + 1) % num_segments
        for j in range(n_pts - 1):
            v1 = rings[i][j]
            v2 = rings[i][j + 1]
            v3 = rings[next_i][j + 1]
            v4 = rings[next_i][j]

            is_top_zero = (v1.co - v4.co).length < 1e-5
            is_bot_zero = (v2.co - v3.co).length < 1e-5

            try:
                if is_top_zero and is_bot_zero:
                    continue
                elif is_top_zero:
                    bm.faces.new((v1, v2, v3))
                elif is_bot_zero:
                    bm.faces.new((v1, v2, v4))
                else:
                    bm.faces.new((v1, v2, v3, v4))
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def build_hex_bolt(radius=0.004, height=0.003):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        radius1=radius,
        radius2=radius,
        depth=height,
        segments=6
    )
    mesh = bpy.data.meshes.new("Bolt_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Bolt", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_ceiling_light():
    clean_scene()

    # 1. Main Fixture Body Profile (Ceiling mounting plate, trim ring, and smooth bottom diffuser)
    main_profile = [
        # Diffuser center bottom (gentle smooth drop for flat dome appearance)
        (0.000, -0.0120),
        (0.030, -0.0118),
        (0.060, -0.0112),
        (0.090, -0.0100),
        (0.120, -0.0082),
        (0.145, -0.0060),
        (0.165, -0.0035),
        (0.175, -0.0010),

        # Diffuser edge seal / inner step transition
        (0.180,  0.0010),
        (0.182,  0.0000),
        (0.182, -0.0060),
        (0.186, -0.0100),
        (0.186, -0.0160),

        # Outer Metal Bezel Frame
        (0.190, -0.0200),
        (0.204, -0.0200),
        (0.210, -0.0140),
        (0.210,  0.0100),
        (0.204,  0.0160),

        # Ceiling Mount Housing Neck & Shadow Reveal Gap
        (0.188,  0.0160),
        (0.188,  0.0320),
        (0.180,  0.0340),
        (0.180,  0.0380),
        (0.160,  0.0380),
        (0.020,  0.0380),
        (0.020,  0.0300),
        (0.000,  0.0300),
    ]

    main_body = create_revolved_mesh("Main_Body", main_profile, num_segments=128)

    # 2. Inner Metallic Accent Trim Ring on Diffuser Face
    accent_profile = [
        (0.124, -0.0078),
        (0.124, -0.0098),
        (0.125, -0.0108),
        (0.132, -0.0108),
        (0.133, -0.0098),
        (0.133, -0.0072),
    ]
    accent_ring = create_revolved_mesh("Accent_Ring", accent_profile, num_segments=128)

    # 3. Center Decorative Medallion Cap
    medallion_profile = [
        (0.000, -0.0155),
        (0.015, -0.0155),
        (0.020, -0.0140),
        (0.022, -0.0125),
        (0.020, -0.0118),
        (0.000, -0.0118),
    ]
    medallion = create_revolved_mesh("Center_Medallion", medallion_profile, num_segments=64)

    # 4. Underside / Backlight LED Halo Diffuser Ring (revealed in the shadow gap)
    halo_profile = [
        (0.180, 0.0170),
        (0.187, 0.0170),
        (0.187, 0.0310),
        (0.180, 0.0310),
    ]
    halo_ring = create_revolved_mesh("Backlight_Halo_Ring", halo_profile, num_segments=128)

    # 5. Side Ventilation Slots on Upper Ceiling Collar
    bm_vents = bmesh.new()
    num_vents = 36
    v_rad = 0.1885
    v_z = 0.024
    for i in range(num_vents):
        angle = i * (2.0 * math.pi / num_vents)
        rot = Matrix.Rotation(angle, 4, 'Z')
        trans = Matrix.Translation(Vector((v_rad, 0, v_z)))
        scale = Matrix((
            (0.003, 0, 0, 0),
            (0, 0.008, 0, 0),
            (0, 0, 0.004, 0),
            (0, 0, 0, 1.0)
        ))
        mat = rot @ trans @ scale
        bmesh.ops.create_cube(bm_vents, size=1.0, matrix=mat)

    mesh_vents = bpy.data.meshes.new("Vents_Mesh")
    bm_vents.to_mesh(mesh_vents)
    bm_vents.free()
    obj_vents = bpy.data.objects.new("Vent_Slots", mesh_vents)
    bpy.context.collection.objects.link(obj_vents)

    # 6. Top Plate Mounting Screws
    screw_objs = []
    num_screws = 6
    s_rad = 0.150
    s_z = 0.0395
    for i in range(num_screws):
        angle = i * (2.0 * math.pi / num_screws)
        x = s_rad * math.cos(angle)
        y = s_rad * math.sin(angle)
        bolt = build_hex_bolt(radius=0.004, height=0.003)
        bolt.location = (x, y, s_z)
        screw_objs.append(bolt)

    # Bevel Modifier for clean CAD edge highlights
    bev = main_body.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0006
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

    # Join all components into a single coherent mesh object
    all_objs = [main_body, accent_ring, medallion, halo_ring, obj_vents] + screw_objs

    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objs:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for m in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)

    bpy.context.view_layer.objects.active = main_body
    bpy.ops.object.join()

    final_obj = bpy.context.view_layer.objects.active
    final_obj.name = "Flush_Mount_Ceiling_Light"
    final_obj.location = (0, 0, 0)
    return final_obj


build_ceiling_light()