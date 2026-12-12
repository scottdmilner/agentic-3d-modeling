import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def create_tapered_cylinder(bm, r_top, r_bot, height, segments=20):
    """Procedurally generates a smooth tapered cylinder in a bmesh."""
    top_verts = []
    bot_verts = []
    z_top = height / 2.0
    z_bot = -height / 2.0
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        v_top = bm.verts.new(Vector((cos_a * r_top, sin_a * r_top, z_top)))
        v_bot = bm.verts.new(Vector((cos_a * r_bot, sin_a * r_bot, z_bot)))
        top_verts.append(v_top)
        bot_verts.append(v_bot)

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])

    bm.faces.new(reversed(top_verts))
    bm.faces.new(bot_verts)

    for f in bm.faces:
        f.smooth = True


def create_leg_between_points(name, p_top, p_bot, r_top=0.028, r_bot=0.015, cap_ratio=0.25):
    """Creates a sleek tapered mid-century leg with a brass ferrule at the base."""
    vec = p_bot - p_top
    height = vec.length
    if height < 1e-6:
        return None, None
    dir_norm = vec.normalized()
    mid = (p_top + p_bot) / 2.0

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    create_tapered_cylinder(bm, r_top, r_bot, height, segments=20)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = mid
    rot_quat = Vector((0, 0, -1)).rotation_difference(dir_norm)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat

    cap_h = height * cap_ratio
    cap_mid = p_bot - dir_norm * (cap_h / 2.0)
    cap_r_top = r_bot + (r_top - r_bot) * cap_ratio

    cap_mesh = bpy.data.meshes.new(name + "_ferrule")
    cap_obj = bpy.data.objects.new(name + "_ferrule", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)

    bm_cap = bmesh.new()
    create_tapered_cylinder(bm_cap, cap_r_top * 1.05, r_bot * 1.05, cap_h, segments=20)
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()

    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = rot_quat

    return obj, cap_obj


def create_armrest(name, location, dimensions):
    """Creates a boxy upholstered armrest positioned to solidly intersect the base frame."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=2)

    for v in bm.verts:
        if v.co.z > h * 0.2:
            ny = v.co.y / (d / 2.0)
            nx = v.co.x / (w / 2.0)
            v.co.z += 0.012 * (1.0 - ny**2) * (1.0 - nx**2)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.02
    bevel.segments = 2
    bevel.limit_method = 'NONE'

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    return obj


def create_button(name, location, rotation_euler, is_top=False):
    """Creates a solid fabric tufting button deeply embedded inside cushion geometry."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    # Deep cylinder button (0.06m depth) to ensure 100% mesh intersection with recessed cushions
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, radius1=0.018, radius2=0.018, depth=0.06, segments=12)

    if not is_top:
        for v in bm.verts:
            v.co = Vector((v.co.x, v.co.z, v.co.y))

    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.003
    bevel.segments = 2

    obj.location = location
    obj.rotation_euler = rotation_euler
    return obj


def create_upholstered_cushion(name, location, dimensions, tuft_face=None, tilt_x_deg=0.0):
    """Creates a plush upholstered cushion with deeply embedded tufting buttons."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=6)

    button_local_positions = []

    if tuft_face == 'FRONT':
        rows = [-h * 0.18, h * 0.18]
        cols = [-w * 0.22, 0.0, w * 0.22]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                # Embed button origin deeply past subsurf surface recession
                button_local_positions.append(Vector((c, front_y + 0.038, r)))

        for v in bm.verts:
            if v.co.y < front_y + d * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.10)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.024 * math.cos((dist / 0.10) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        xs = [-w * 0.22, w * 0.22]
        ys = [-d * 0.20, d * 0.20]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                # Embed button origin deeply past subsurf surface recession
                button_local_positions.append(Vector((px, py, top_z - 0.038)))

        for v in bm.verts:
            if v.co.z > top_z - h * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.10)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.024 * math.cos((dist / 0.10) * (math.pi / 2.0))
                        v.co.z -= pull

    # Plush cushion crowning
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        fz = (1.0 - nx**2) * (1.0 - ny**2) * 0.014
        fy = (1.0 - nx**2) * (1.0 - nz**2) * 0.010
        fx = (1.0 - ny**2) * (1.0 - nz**2) * 0.010

        v.co.z += math.copysign(fz, v.co.z)
        v.co.y += math.copysign(fy, v.co.y)
        v.co.x += math.copysign(fx, v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2

    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    # Attach embedded tufting buttons
    rad = math.radians(tilt_x_deg)
    rot_mat = Matrix.Rotation(rad, 4, 'X')

    for i, bp in enumerate(button_local_positions):
        world_pos = location + rot_mat @ bp
        rot_eul = Euler((rad, 0, 0), 'XYZ')
        create_button(f"{name}_btn_{i}", world_pos, rot_eul, is_top=(tuft_face == 'TOP'))

    return obj


def create_piping_border(name, location, width, depth, z_offset=0.0, corner_r=0.025, pipe_r=0.010):
    """Creates clean tubular piping along cushion edges, embedded inside cushion volume."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = pipe_r
    curve_data.bevel_resolution = 4

    spline_poly = curve_data.splines.new('POLY')
    spline_poly.use_cyclic_u = True

    w_effective = width * 0.86
    d_effective = depth * 0.86

    hw = max(0.01, w_effective / 2.0 - corner_r)
    hd = max(0.01, d_effective / 2.0 - corner_r)

    n_seg = 4
    corner_centers = [(hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)]
    angles = [(0, math.pi / 2), (math.pi / 2, math.pi), (math.pi, 3 * math.pi / 2), (3 * math.pi / 2, 2 * math.pi)]

    all_pts = []
    for (cx, cy), (a1, a2) in zip(corner_centers, angles):
        for i in range(n_seg):
            a = a1 + (a2 - a1) * (i / n_seg)
            px = cx + math.cos(a) * corner_r
            py = cy + math.sin(a) * corner_r
            all_pts.append((px, py, 0.0))

    spline_poly.points.add(len(all_pts) - 1)
    for i, pt in enumerate(all_pts):
        spline_poly.points[i].co = (pt[0], pt[1], pt[2], 1.0)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.location = location + Vector((0, 0, z_offset))
    return obj


def create_base_frame(name, location, dimensions):
    """Creates a sturdy solid base support frame with bevelled edges."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.015
    bevel.segments = 2

    return obj


# ==========================================
# 1. BUILD ARMCHAIR (SOLID CONNECTED STRUCTURE)
# ==========================================

# Base Frame Platform under seat (Z center 0.16, height 0.16 -> Z span [0.08, 0.24])
chair_base = create_base_frame("Chair_Base_Frame", Vector((0, -0.02, 0.16)), (0.74, 0.76, 0.16))

# Armrests (Left & Right) - lowered Z center to 0.32, height 0.42 -> Z span [0.11, 0.53]
# Generously overlaps the base frame (0.08..0.24) and seat cushion (0.16..0.32)
left_arm = create_armrest("Chair_Armrest_Left", Vector((-0.30, -0.02, 0.32)), (0.16, 0.76, 0.42))
right_arm = create_armrest("Chair_Armrest_Right", Vector((0.30, -0.02, 0.32)), (0.16, 0.76, 0.42))

# Backrest Structure (Reclined Backing Frame intersecting base frame and armrests)
back_frame = create_base_frame("Chair_Back_Frame", Vector((0, 0.30, 0.46)), (0.64, 0.16, 0.52))
back_frame.rotation_euler.x = -math.radians(12)

# Cushions (seat sinks into base frame and armrests)
seat_cushion = create_upholstered_cushion("Chair_Seat_Cushion", Vector((0, -0.03, 0.24)), (0.52, 0.64, 0.16))
back_cushion = create_upholstered_cushion("Chair_Back_Cushion", Vector((0, 0.26, 0.46)), (0.50, 0.16, 0.50), tuft_face='FRONT', tilt_x_deg=-12)

# Seat Cushion Piping (Embedded into cushion perimeter)
seat_pipe_top = create_piping_border("Chair_Seat_Pipe_Top", Vector((0, -0.03, 0.31)), 0.52, 0.64)
seat_pipe_bot = create_piping_border("Chair_Seat_Pipe_Bot", Vector((0, -0.03, 0.17)), 0.52, 0.64)

# Armchair Tapered Legs (anchored inside base frame Z range)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.28, -0.28, 0.16)), Vector((-0.34, -0.34, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.28, -0.28, 0.16)), Vector(( 0.34, -0.34, 0.0))),
    ("Chair_Leg_BL", Vector((-0.28,  0.28, 0.16)), Vector((-0.34,  0.34, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.28,  0.28, 0.16)), Vector(( 0.34,  0.34, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 2. BUILD MATCHING FOOTREST / OTTOMAN
# ==========================================

ottoman_y_center = -0.80

# Ottoman Base Frame (Z center 0.16, height 0.16 -> Z span [0.08, 0.24])
ottoman_base = create_base_frame("Ottoman_Base_Frame", Vector((0, ottoman_y_center, 0.16)), (0.58, 0.46, 0.16))

# Ottoman Cushion (Seat sinks into base frame top, Z span [0.16, 0.32])
ottoman_cushion = create_upholstered_cushion("Ottoman_Cushion", Vector((0, ottoman_y_center, 0.24)), (0.58, 0.46, 0.16), tuft_face='TOP')

# Ottoman Piping Rim
ottoman_pipe = create_piping_border("Ottoman_Pipe_Top", Vector((0, ottoman_y_center, 0.29)), 0.58, 0.46)

# Ottoman Tapered Legs (anchored inside ottoman base frame Z range)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.22, ottoman_y_center - 0.15, 0.16)), Vector((-0.26, ottoman_y_center - 0.19, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.22, ottoman_y_center - 0.15, 0.16)), Vector(( 0.26, ottoman_y_center - 0.19, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.22, ottoman_y_center + 0.15, 0.16)), Vector((-0.26, ottoman_y_center + 0.19, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.22, ottoman_y_center + 0.15, 0.16)), Vector(( 0.26, ottoman_y_center + 0.19, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)
