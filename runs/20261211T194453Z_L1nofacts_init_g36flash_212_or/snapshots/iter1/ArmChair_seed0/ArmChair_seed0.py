import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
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


def create_leg_between_points(name, p_top, p_bot, r_top=0.024, r_bot=0.014, cap_ratio=0.22):
    """Creates a sleek tapered mid-century chair leg flush-mounted with a metal ferrule cap."""
    vec = p_bot - p_top
    height = vec.length
    if height < 1e-6:
        return None, None
    dir_norm = vec.normalized()
    mid = (p_top + p_bot) / 2.0

    # Main wooden leg body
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

    # Brass ferrule (cap) at base
    cap_h = height * cap_ratio
    cap_mid = p_bot - dir_norm * (cap_h / 2.0)
    cap_r_top = r_bot + (r_top - r_bot) * cap_ratio

    cap_mesh = bpy.data.meshes.new(name + "_ferrule")
    cap_obj = bpy.data.objects.new(name + "_ferrule", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)

    bm_cap = bmesh.new()
    create_tapered_cylinder(bm_cap, cap_r_top, r_bot, cap_h, segments=20)
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()

    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = rot_quat

    return obj, cap_obj


def create_base_frame(name, location, dimensions, rotation_euler_x=0.0):
    """Creates a rounded upholstered base support frame."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    if rotation_euler_x != 0.0:
        obj.rotation_euler.x = rotation_euler_x

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.018
    bevel.segments = 3

    return obj


def create_armrest(name, location, dimensions):
    """Creates a plush boxy armrest attached flush to the seat base frame."""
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

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=4)

    for v in bm.verts:
        # Soft top padding crown
        if v.co.z > 0:
            ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
            nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
            v.co.z += 0.015 * (1.0 - ny**2) * (1.0 - nx**2)
        # Subtle outer lateral bulge
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        v.co.x += math.copysign(0.006 * (1.0 - ny**2), v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.025
    bevel.segments = 3

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    return obj


def create_upholstered_cushion(name, location, dimensions, tuft_face=None, tilt_x_deg=0.0):
    """Creates a plush cushion with option for tufting buttons parented directly to geometry."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    if tilt_x_deg != 0.0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=6)

    button_local_positions = []

    if tuft_face == 'FRONT':
        rows = [-h * 0.22, h * 0.22]
        cols = [-w * 0.26, 0.0, w * 0.26]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                button_local_positions.append(Vector((c, front_y + 0.014, r)))

        for v in bm.verts:
            if v.co.y < front_y + d * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.10)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.022 * math.cos((dist / 0.10) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        xs = [-w * 0.24, w * 0.24]
        ys = [-d * 0.22, d * 0.22]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                button_local_positions.append(Vector((px, py, top_z - 0.014)))

        for v in bm.verts:
            if v.co.z > top_z - h * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.10)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.022 * math.cos((dist / 0.10) * (math.pi / 2.0))
                        v.co.z -= pull

    # Cushion crowning
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        fz = (1.0 - nx**2) * (1.0 - ny**2) * 0.012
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

    # Attach fabric tufting buttons directly as parented child objects
    for i, bp in enumerate(button_local_positions):
        b_mesh = bpy.data.meshes.new(f"{name}_btn_{i}")
        b_obj = bpy.data.objects.new(f"{name}_btn_{i}", b_mesh)
        bpy.context.collection.objects.link(b_obj)

        bm_b = bmesh.new()
        bmesh.ops.create_icosphere(bm_b, subdivisions=2, radius=0.012)
        if tuft_face == 'FRONT':
            for v in bm_b.verts:
                v.co.y *= 0.4
        elif tuft_face == 'TOP':
            for v in bm_b.verts:
                v.co.z *= 0.4

        for f in bm_b.faces:
            f.smooth = True

        bm_b.to_mesh(b_mesh)
        bm_b.free()

        b_obj.parent = obj
        b_obj.location = bp

    return obj


def create_piping_border(name, location, width, depth, corner_r=0.03, pipe_r=0.005, rotation_euler_x=0.0):
    """Creates a piping trim around cushion edges."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = pipe_r
    curve_data.bevel_resolution = 4

    spline_poly = curve_data.splines.new('POLY')
    spline_poly.use_cyclic_u = True

    hw = width / 2.0 - corner_r
    hd = depth / 2.0 - corner_r

    n_seg = 4
    corner_centers = [(hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)]
    angles = [(0, math.pi/2), (math.pi/2, math.pi), (math.pi, 3*math.pi/2), (3*math.pi/2, 2*math.pi)]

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
    obj.location = location
    if rotation_euler_x != 0.0:
        obj.rotation_euler.x = rotation_euler_x
    return obj


# ==============================================================================
# 1. ARMCHAIR CONSTRUCTION (Seamless & Flush Assembly)
# ==============================================================================

# Seat Base Frame (Height: 0.10m, Z: 0.20 to 0.30)
chair_base = create_base_frame("Chair_Base_Frame", Vector((0.0, 0.0, 0.25)), (0.74, 0.72, 0.10))

# Left & Right Armrests (Height: 0.36m, Z: 0.20 to 0.56, attaching flush to base sides)
left_arm = create_armrest("Chair_Armrest_Left", Vector((-0.37, -0.01, 0.38)), (0.12, 0.74, 0.36))
right_arm = create_armrest("Chair_Armrest_Right", Vector((0.37, -0.01, 0.38)), (0.12, 0.74, 0.36))

# Seat Cushion (Rests on top of base frame at Z = 0.30, fits snugly between armrests)
seat_cushion = create_upholstered_cushion("Chair_Seat_Cushion", Vector((0.0, -0.03, 0.36)), (0.61, 0.64, 0.12))

# Seat Cushion Trim Piping
seat_pipe_bottom = create_piping_border("Chair_Seat_Pipe_Bottom", Vector((0.0, -0.03, 0.302)), 0.61, 0.64)
seat_pipe_top = create_piping_border("Chair_Seat_Pipe_Top", Vector((0.0, -0.03, 0.418)), 0.61, 0.64)

# Reclined Backrest Rear Frame (Anchors to rear of base frame, tilted 12 degrees)
back_tilt_rad = -math.radians(12)
back_frame = create_base_frame("Chair_Back_Frame", Vector((0.0, 0.31, 0.54)), (0.61, 0.10, 0.48), rotation_euler_x=back_tilt_rad)

# Reclined Backrest Tufted Cushion (Rests against rear frame and seat cushion)
back_cushion = create_upholstered_cushion(
    "Chair_Back_Cushion",
    Vector((0.0, 0.25, 0.54)),
    (0.59, 0.12, 0.46),
    tuft_face='FRONT',
    tilt_x_deg=-12
)

# Chair Tapered Legs (Attach flush to the bottom face of the base frame at Z = 0.20)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.31, -0.30, 0.20)), Vector((-0.35, -0.34, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.31, -0.30, 0.20)), Vector(( 0.35, -0.34, 0.0))),
    ("Chair_Leg_BL", Vector((-0.31,  0.30, 0.20)), Vector((-0.35,  0.34, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.31,  0.30, 0.20)), Vector(( 0.35,  0.34, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==============================================================================
# 2. MATCHING OTTOMAN / FOOTREST CONSTRUCTION
# ==============================================================================

ottoman_y = -0.85

# Ottoman Base Frame (Height: 0.08m, Z: 0.20 to 0.28)
ottoman_base = create_base_frame("Ottoman_Base_Frame", Vector((0.0, ottoman_y, 0.24)), (0.56, 0.46, 0.08))

# Ottoman Plush Tufted Cushion (Rests directly on ottoman base at Z = 0.28)
ottoman_cushion = create_upholstered_cushion(
    "Ottoman_Cushion",
    Vector((0.0, ottoman_y, 0.34)),
    (0.56, 0.46, 0.12),
    tuft_face='TOP'
)

# Ottoman Cushion Piping Trim
ottoman_pipe_bottom = create_piping_border("Ottoman_Pipe_Bottom", Vector((0.0, ottoman_y, 0.282)), 0.56, 0.46)
ottoman_pipe_top = create_piping_border("Ottoman_Pipe_Top", Vector((0.0, ottoman_y, 0.398)), 0.56, 0.46)

# Ottoman Tapered Legs (Attach flush to bottom of ottoman frame at Z = 0.20)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.23, ottoman_y - 0.17, 0.20)), Vector((-0.26, ottoman_y - 0.20, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.23, ottoman_y - 0.17, 0.20)), Vector(( 0.26, ottoman_y - 0.20, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.23, ottoman_y + 0.17, 0.20)), Vector((-0.26, ottoman_y + 0.20, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.23, ottoman_y + 0.17, 0.20)), Vector(( 0.26, ottoman_y + 0.20, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)
