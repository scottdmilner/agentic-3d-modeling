import bpy
import bmesh
import math

def build_compact_side_table():
    # -------------------------------------------------------------------------
    # 0. CLEAN SCENE
    # -------------------------------------------------------------------------
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    for data_store in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
        for item in data_store:
            data_store.remove(item)

    bpy.context.scene.cursor.location = (0, 0, 0)

    # -------------------------------------------------------------------------
    # 1. PARAMETERS
    # -------------------------------------------------------------------------
    table_height = 0.50        # Overall height from ground (50 cm)
    top_width = 0.44           # Tabletop X size (44 cm)
    top_depth = 0.44           # Tabletop Y size (44 cm)
    top_thickness = 0.024      # Tabletop Z thickness (2.4 cm)
    corner_radius = 0.045      # Rounded corner radius (4.5 cm)

    leg_x_offset = 0.14        # Distance of each leg from center along X
    leg_radius = 0.0135        # Radius of thin cylindrical legs (1.35 cm)

    base_radius = 0.085        # Flared circular base radius at bottom (8.5 cm)
    base_height = 0.042        # Height of flared transition base (4.2 cm)

    top_z_max = table_height
    top_z_min = table_height - top_thickness

    bm = bmesh.new()

    # -------------------------------------------------------------------------
    # 2. TABLETOP (Square with rounded corners)
    # -------------------------------------------------------------------------
    hw = top_width / 2.0 - corner_radius
    hd = top_depth / 2.0 - corner_radius
    corner_segments = 12

    centers_and_angles = [
        ((hw, hd), 0.0, math.pi / 2.0),
        ((-hw, hd), math.pi / 2.0, math.pi),
        ((-hw, -hd), math.pi, 3.0 * math.pi / 2.0),
        ((hw, -hd), 3.0 * math.pi / 2.0, 2.0 * math.pi),
    ]

    profile_2d = []
    for (cx, cy), a_start, a_end in centers_and_angles:
        for i in range(corner_segments):
            t = i / corner_segments
            angle = a_start + t * (a_end - a_start)
            px = cx + corner_radius * math.cos(angle)
            py = cy + corner_radius * math.sin(angle)
            profile_2d.append((px, py))

    num_pts = len(profile_2d)

    b_verts = [bm.verts.new((px, py, top_z_min)) for px, py in profile_2d]
    t_verts = [bm.verts.new((px, py, top_z_max)) for px, py in profile_2d]

    # Outer side walls
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        f = bm.faces.new([b_verts[i], b_verts[i_next], t_verts[i_next], t_verts[i]])
        f.smooth = True

    # Caps
    f_top = bm.faces.new(t_verts[::-1])
    f_top.smooth = True
    f_bot = bm.faces.new(b_verts)
    f_bot.smooth = True

    # -------------------------------------------------------------------------
    # 3. UNDER-TABLE SUPPORT STRUCTURE
    # -------------------------------------------------------------------------
    beam_z_max = top_z_min
    beam_z_min = top_z_min - 0.014
    beam_w = 0.32
    beam_d = 0.075

    bhw = beam_w / 2.0
    bhd = beam_d / 2.0

    v0 = bm.verts.new((-bhw, -bhd, beam_z_min))
    v1 = bm.verts.new(( bhw, -bhd, beam_z_min))
    v2 = bm.verts.new(( bhw,  bhd, beam_z_min))
    v3 = bm.verts.new((-bhw,  bhd, beam_z_min))

    v4 = bm.verts.new((-bhw, -bhd, beam_z_max))
    v5 = bm.verts.new(( bhw, -bhd, beam_z_max))
    v6 = bm.verts.new(( bhw,  bhd, beam_z_max))
    v7 = bm.verts.new((-bhw,  bhd, beam_z_max))

    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v1, v2, v6, v5])
    bm.faces.new([v2, v3, v7, v6])
    bm.faces.new([v3, v0, v4, v7])
    bm.faces.new([v3, v2, v1, v0])

    # Leg mounting plates / collars under beam
    for lx in (-leg_x_offset, leg_x_offset):
        flange_r = 0.028
        flange_h = 0.006
        fz_max = beam_z_min
        fz_min = beam_z_min - flange_h
        segments = 24

        f_bverts = []
        f_tverts = []
        for j in range(segments):
            ang = j * 2.0 * math.pi / segments
            c_a, s_a = math.cos(ang), math.sin(ang)
            f_bverts.append(bm.verts.new((lx + flange_r * c_a, flange_r * s_a, fz_min)))
            f_tverts.append(bm.verts.new((lx + flange_r * c_a, flange_r * s_a, fz_max)))

        for j in range(segments):
            j_next = (j + 1) % segments
            f = bm.faces.new([f_bverts[j], f_bverts[j_next], f_tverts[j_next], f_tverts[j]])
            f.smooth = True

        f_cap = bm.faces.new(f_bverts)
        f_cap.smooth = True

    # -------------------------------------------------------------------------
    # 4. LEGS AND FLARED BASES (2x)
    # -------------------------------------------------------------------------
    def build_leg_assembly(center_x, center_y):
        num_radial = 36
        num_height = 24

        # A. Rubber floor pad ring (Z=0.0 to Z=0.003)
        pad_r = base_radius - 0.004
        pad_b = []
        pad_t = []
        for j in range(num_radial):
            ang = j * 2.0 * math.pi / num_radial
            pad_b.append(bm.verts.new((center_x + pad_r * math.cos(ang), center_y + pad_r * math.sin(ang), 0.0)))
            pad_t.append(bm.verts.new((center_x + pad_r * math.cos(ang), center_y + pad_r * math.sin(ang), 0.003)))

        for j in range(num_radial):
            j_next = (j + 1) % num_radial
            f = bm.faces.new([pad_b[j], pad_b[j_next], pad_t[j_next], pad_t[j]])
            f.smooth = True
        f_pad = bm.faces.new(pad_b)
        f_pad.smooth = True

        # B. Flared Base (Z=0.002 to base_height)
        rings = []
        for i in range(num_height + 1):
            t = i / num_height
            z = 0.002 + t * (base_height - 0.002)

            if t < 0.12:
                # Rounded bottom outer rim lip
                lt = t / 0.12
                r = (base_radius - 0.004) + 0.004 * math.sin(lt * math.pi / 2.0)
            else:
                # Elegant trumpet flare curve
                ft = (t - 0.12) / 0.88
                r = leg_radius + (base_radius - leg_radius) * ((1.0 - ft) ** 2.8)

            ring_verts = []
            for j in range(num_radial):
                ang = j * 2.0 * math.pi / num_radial
                vx = center_x + r * math.cos(ang)
                vy = center_y + r * math.sin(ang)
                ring_verts.append(bm.verts.new((vx, vy, z)))
            rings.append(ring_verts)

        for i in range(num_height):
            r1 = rings[i]
            r2 = rings[i + 1]
            for j in range(num_radial):
                j_next = (j + 1) % num_radial
                f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
                f.smooth = True

        # C. Ornamental transition collar ring
        collar_r = leg_radius + 0.0016
        collar_z1 = base_height - 0.001
        collar_z2 = base_height + 0.004
        c_v1 = []
        c_v2 = []
        for j in range(num_radial):
            ang = j * 2.0 * math.pi / num_radial
            c_v1.append(bm.verts.new((center_x + collar_r * math.cos(ang), center_y + collar_r * math.sin(ang), collar_z1)))
            c_v2.append(bm.verts.new((center_x + collar_r * math.cos(ang), center_y + collar_r * math.sin(ang), collar_z2)))
        for j in range(num_radial):
            j_next = (j + 1) % num_radial
            f = bm.faces.new([c_v1[j], c_v1[j_next], c_v2[j_next], c_v2[j]])
            f.smooth = True

        # D. Thin Cylindrical Leg
        z_leg_start = base_height + 0.003
        z_leg_end = beam_z_min - 0.006

        leg_b = []
        leg_t = []
        for j in range(num_radial):
            ang = j * 2.0 * math.pi / num_radial
            cos_a, sin_a = math.cos(ang), math.sin(ang)
            leg_b.append(bm.verts.new((center_x + leg_radius * cos_a, center_y + leg_radius * sin_a, z_leg_start)))
            leg_t.append(bm.verts.new((center_x + leg_radius * cos_a, center_y + leg_radius * sin_a, z_leg_end)))

        for j in range(num_radial):
            j_next = (j + 1) % num_radial
            f = bm.faces.new([leg_b[j], leg_b[j_next], leg_t[j_next], leg_b[j_next]])
            f.smooth = True

    for lx in (-leg_x_offset, leg_x_offset):
        build_leg_assembly(lx, 0.0)

    # -------------------------------------------------------------------------
    # 5. CONVERT TO MESH OBJECT & APPLY MODIFIERS
    # -------------------------------------------------------------------------
    mesh = bpy.data.meshes.new("Compact_Side_Table_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Compact_Side_Table", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Smooth shading setup
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Procedural Bevel modifier for realistic highlights on hard edges
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 3
    bevel_mod.limit_mode = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)
    bevel_mod.harden_normals = True

    mesh.update()
    return obj

build_compact_side_table()