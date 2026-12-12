import bpy
import bmesh
import math

def clean_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    for data_store in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights, bpy.data.cameras):
        for item in list(data_store):
            data_store.remove(item)

    bpy.context.scene.cursor.location = (0, 0, 0)

def create_compact_side_table():
    clean_scene()

    table_height = 0.52
    top_size = 0.44
    top_thickness = 0.025
    corner_radius = 0.045
    corner_segments = 16

    leg_x_offset = 0.13
    leg_radius = 0.012
    base_radius = 0.09
    base_height = 0.045

    top_z_max = table_height
    top_z_min = table_height - top_thickness

    bm = bmesh.new()

    # 1. TABLETOP (Square flat top with rounded corners)
    hw = top_size / 2.0 - corner_radius
    hd = top_size / 2.0 - corner_radius

    corner_centers = [
        (hw, hd, 0.0, math.pi / 2.0),
        (-hw, hd, math.pi / 2.0, math.pi),
        (-hw, -hd, math.pi, 3.0 * math.pi / 2.0),
        (hw, -hd, 3.0 * math.pi / 2.0, 2.0 * math.pi),
    ]

    profile_2d = []
    for cx, cy, a_start, a_end in corner_centers:
        for i in range(corner_segments):
            t = i / corner_segments
            angle = a_start + t * (a_end - a_start)
            px = cx + corner_radius * math.cos(angle)
            py = cy + corner_radius * math.sin(angle)
            profile_2d.append((px, py))

    num_pts = len(profile_2d)

    bot_verts = [bm.verts.new((px, py, top_z_min)) for px, py in profile_2d]
    top_verts = [bm.verts.new((px, py, top_z_max)) for px, py in profile_2d]

    # Side faces
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        f = bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])
        f.smooth = True

    # Caps
    f_top = bm.faces.new(top_verts[::-1])
    f_top.smooth = False
    f_bot = bm.faces.new(bot_verts)
    f_bot.smooth = False

    # 2. UNDER-TABLE SUPPORT BEAM
    beam_w = 0.32
    beam_d = 0.07
    beam_thick = 0.015
    beam_z_min = top_z_min - beam_thick
    beam_z_max = top_z_min

    bhw = beam_w / 2.0
    bhd = beam_d / 2.0

    bv = [
        bm.verts.new((-bhw, -bhd, beam_z_min)),
        bm.verts.new(( bhw, -bhd, beam_z_min)),
        bm.verts.new(( bhw,  bhd, beam_z_min)),
        bm.verts.new((-bhw,  bhd, beam_z_min)),
        bm.verts.new((-bhw, -bhd, beam_z_max)),
        bm.verts.new(( bhw, -bhd, beam_z_max)),
        bm.verts.new(( bhw,  bhd, beam_z_max)),
        bm.verts.new((-bhw,  bhd, beam_z_max)),
    ]

    bm.faces.new([bv[0], bv[1], bv[5], bv[4]])
    bm.faces.new([bv[1], bv[2], bv[6], bv[5]])
    bm.faces.new([bv[2], bv[3], bv[7], bv[6]])
    bm.faces.new([bv[3], bv[0], bv[4], bv[7]])
    bm.faces.new([bv[3], bv[2], bv[1], bv[0]])

    # 3. LEGS & FLARED CIRCULAR BASES
    def create_leg(center_x, center_y):
        num_radial = 32
        
        flare_steps = 16
        profile = []
        
        profile.append((0.0, base_radius))
        profile.append((0.002, base_radius))
        
        for i in range(1, flare_steps + 1):
            t = i / flare_steps
            z = 0.002 + t * (base_height - 0.002)
            r = leg_radius + (base_radius - leg_radius) * ((1.0 - t) ** 2.5)
            profile.append((z, r))

        profile.append((base_height + 0.004, leg_radius + 0.0015))
        profile.append((base_height + 0.006, leg_radius))
        
        z_shaft_top = beam_z_min - 0.008
        profile.append((z_shaft_top, leg_radius))
        
        profile.append((z_shaft_top + 0.003, leg_radius + 0.008))
        profile.append((beam_z_min, leg_radius + 0.010))

        rings = []
        for z, r in profile:
            ring = []
            for j in range(num_radial):
                angle = j * 2.0 * math.pi / num_radial
                x = center_x + r * math.cos(angle)
                y = center_y + r * math.sin(angle)
                ring.append(bm.verts.new((x, y, z)))
            rings.append(ring)

        f_base = bm.faces.new(rings[0][::-1])
        f_base.smooth = False

        for i in range(len(rings) - 1):
            r1 = rings[i]
            r2 = rings[i + 1]
            for j in range(num_radial):
                jn = (j + 1) % num_radial
                f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
                f.smooth = True

        f_top_mount = bm.faces.new(rings[-1])
        f_top_mount.smooth = False

    create_leg(-leg_x_offset, 0.0)
    create_leg(leg_x_offset, 0.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("Compact_Side_Table_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Compact_Side_Table", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    mesh.update()
    return obj

create_compact_side_table()