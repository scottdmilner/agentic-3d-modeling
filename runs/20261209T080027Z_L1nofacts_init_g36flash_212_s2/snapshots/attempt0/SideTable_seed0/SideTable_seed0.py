import math
import bmesh
import bpy

# Clear existing objects from the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(full_global=False)

def create_tabletop(width, depth, thickness, corner_radius, z_bottom):
    """Creates a square tabletop with rounded vertical corners and beveled edges."""
    bm = bmesh.new()

    cx = width / 2.0 - corner_radius
    cy = depth / 2.0 - corner_radius

    # 4 rounded corners defined by center points and start/end angles
    centers_and_angles = [
        ((cx, cy), 0.0, math.pi / 2.0),
        ((-cx, cy), math.pi / 2.0, math.pi),
        ((-cx, -cy), math.pi, 3.0 * math.pi / 2.0),
        ((cx, -cy), 3.0 * math.pi / 2.0, 2.0 * math.pi),
    ]

    segments_per_corner = 10
    poly_verts = []

    for (center_x, center_y), start_angle, end_angle in centers_and_angles:
        for i in range(segments_per_corner):
            t = i / float(segments_per_corner)
            angle = start_angle + t * (end_angle - start_angle)
            vx = center_x + corner_radius * math.cos(angle)
            vy = center_y + corner_radius * math.sin(angle)
            poly_verts.append((vx, vy))

    # Build bottom face vertices
    bm_bottom_verts = [bm.verts.new((x, y, z_bottom)) for x, y in poly_verts]

    # Create bottom face
    bottom_face = bm.faces.new(bm_bottom_verts)

    # Extrude upward to create thickness
    res = bmesh.ops.extrude_face_region(bm, faces=[bottom_face])
    extruded_verts = [
        elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)
    ]
    bmesh.ops.translate(bm, vec=(0, 0, thickness), verts=extruded_verts)

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("TableTopMesh")
    bm.to_mesh(mesh)
    bm.free()

    top_obj = bpy.data.objects.new("TableTop", mesh)
    bpy.context.collection.objects.link(top_obj)

    # Bevel modifier for smooth rim edges
    bevel_mod = top_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    return top_obj

def create_flared_leg(x_pos, y_pos, leg_height, base_radius, leg_radius, flare_height):
    """Creates a thin cylindrical leg terminating in a trumpet/flared circular base."""
    bm = bmesh.new()

    profile = []

    # Floor contact ring & rubber foot chamfer
    pad_radius = base_radius + 0.001
    profile.append((pad_radius, 0.0))
    profile.append((pad_radius, 0.003))
    profile.append((base_radius, 0.004))

    # Flared base curve (smooth transition from wide base to thin leg shaft)
    n_flare = 20
    for i in range(n_flare + 1):
        t = i / float(n_flare)
        z = 0.004 + t * (flare_height - 0.004)
        factor = (1.0 - t) ** 2.8
        r = leg_radius + (base_radius - leg_radius) * factor
        profile.append((r, z))

    # Thin cylindrical leg shaft
    n_shaft = 8
    shaft_top_z = leg_height - 0.015
    for i in range(1, n_shaft + 1):
        t = i / float(n_shaft)
        z = flare_height + t * (shaft_top_z - flare_height)
        profile.append((leg_radius, z))

    # Top mounting collar / flange
    profile.append((leg_radius * 1.4, leg_height - 0.006))
    profile.append((leg_radius * 1.9, leg_height - 0.002))
    profile.append((leg_radius * 1.9, leg_height))

    n_segments = 48
    rings = []

    for r, z in profile:
        ring = []
        for j in range(n_segments):
            angle = 2.0 * math.pi * j / n_segments
            vx = r * math.cos(angle)
            vy = r * math.sin(angle)
            v = bm.verts.new((vx, vy, z))
            ring.append(v)
        rings.append(ring)

    # Quad faces connecting rings
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(n_segments):
            jn = (j + 1) % n_segments
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    # Bottom cap
    r_bot = rings[0]
    v_bot_center = bm.verts.new((0, 0, 0))
    for j in range(n_segments):
        jn = (j + 1) % n_segments
        bm.faces.new([v_bot_center, r_bot[jn], r_bot[j]])

    # Top cap
    r_top = rings[-1]
    v_top_center = bm.verts.new((0, 0, leg_height))
    for j in range(n_segments):
        jn = (j + 1) % n_segments
        bm.faces.new([v_top_center, r_top[j], r_top[jn]])

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("LegMesh")
    bm.to_mesh(mesh)
    bm.free()

    leg_obj = bpy.data.objects.new("Leg", mesh)
    leg_obj.location = (x_pos, y_pos, 0)
    bpy.context.collection.objects.link(leg_obj)

    return leg_obj

def create_support_frame(x_left, x_right, y_pos, z_bottom, z_top):
    """Creates an underside structural cross-brace beam and leg mounting plates."""
    bm = bmesh.new()

    length = abs(x_right - x_left) + 0.08
    width = 0.045
    height = z_top - z_bottom

    # Main beam box
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= length
        v.co.y *= width
        v.co.z *= height
        v.co.z += z_bottom + height / 2.0

    # Mounting plates under tabletop
    plate_radius = 0.028
    plate_height = 0.003

    for x_center in [x_left, x_right]:
        n_seg = 24
        top_verts = []
        bot_verts = []
        zp_bot = z_bottom - plate_height
        zp_top = z_bottom

        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            vx = x_center + plate_radius * math.cos(ang)
            vy = y_pos + plate_radius * math.sin(ang)
            bot_verts.append(bm.verts.new((vx, vy, zp_bot)))
            top_verts.append(bm.verts.new((vx, vy, zp_top)))

        for j in range(n_seg):
            jn = (j + 1) % n_seg
            bm.faces.new([bot_verts[j], bot_verts[jn], top_verts[jn], top_verts[j]])

        v_c = bm.verts.new((x_center, y_pos, zp_bot))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            bm.faces.new([v_c, bot_verts[jn], bot_verts[j]])

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("SupportFrameMesh")
    bm.to_mesh(mesh)
    bm.free()

    frame_obj = bpy.data.objects.new("SupportFrame", mesh)
    bpy.context.collection.objects.link(frame_obj)

    return frame_obj

def create_screw_heads(x_positions, y_pos, z_pos):
    """Adds small hexagonal bolt heads on the mounting plates for realistic construction."""
    bm = bmesh.new()
    for x_c in x_positions:
        for angle_deg in [45, 135, 225, 315]:
            rad = math.radians(angle_deg)
            sx = x_c + 0.021 * math.cos(rad)
            sy = y_pos + 0.021 * math.sin(rad)

            r = 0.0035
            h = 0.002
            top_verts = []
            bot_verts = []
            for i in range(6):
                a = math.pi / 3.0 * i
                vx = sx + r * math.cos(a)
                vy = sy + r * math.sin(a)
                bot_verts.append(bm.verts.new((vx, vy, z_pos - h)))
                top_verts.append(bm.verts.new((vx, vy, z_pos)))

            for i in range(6):
                inxt = (i + 1) % 6
                bm.faces.new([bot_verts[i], bot_verts[inxt], top_verts[inxt], top_verts[i]])

            v_b = bm.verts.new((sx, sy, z_pos - h))
            v_t = bm.verts.new((sx, sy, z_pos))
            for i in range(6):
                inxt = (i + 1) % 6
                bm.faces.new([v_b, bot_verts[inxt], bot_verts[i]])
                bm.faces.new([v_t, top_verts[i], top_verts[inxt]])

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("ScrewsMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Screws", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


# Parametric dimensions for the compact side table
leg_x_left = -0.115
leg_x_right = 0.115
leg_height = 0.515
base_radius = 0.082      # Flared base radius (16.4 cm diameter dish)
leg_radius = 0.0115      # Thin cylindrical leg radius (2.3 cm diameter pole)
flare_height = 0.045     # Height of base trumpet flare

frame_z_bottom = leg_height
frame_z_top = leg_height + 0.014

top_width = 0.42
top_depth = 0.42
top_thickness = 0.022
top_corner_radius = 0.04
top_z_bottom = frame_z_top

# Construct component objects
table_top = create_tabletop(top_width, top_depth, top_thickness, top_corner_radius, top_z_bottom)
leg_left = create_flared_leg(leg_x_left, 0.0, leg_height, base_radius, leg_radius, flare_height)
leg_right = create_flared_leg(leg_x_right, 0.0, leg_height, base_radius, leg_radius, flare_height)
support_frame = create_support_frame(leg_x_left, leg_x_right, 0.0, frame_z_bottom, frame_z_top)
screws = create_screw_heads([leg_x_left, leg_x_right], 0.0, frame_z_bottom - 0.003)

# Combine all objects into a single clean side table model
all_objects = [table_top, leg_left, leg_right, support_frame, screws]

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = table_top

# Convert modifiers to mesh geometry and join components
bpy.ops.object.convert(target='MESH')
bpy.ops.object.join()

final_side_table = bpy.context.active_object
final_side_table.name = "Compact_Side_Table"

# Enable smooth shading across polygons
for poly in final_side_table.data.polygons:
    poly.use_smooth = True
final_side_table.data.update()
