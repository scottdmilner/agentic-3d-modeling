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


def create_solid_base_frame(name, location, dimensions, rotation_euler_x=0.0):
    """Creates a solid upholstered base frame block with rounded edges."""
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
    bevel.width = 0.02
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'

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
        # Outer lateral bulge
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        v.co.x += math.copysign(0.008 * (1.0 - ny**2), v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.025
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'

    return obj


def create_upholstered_cushion(name, location, dimensions, tuft_face=None, tilt_x_deg=0.0):
    """
    Creates a plush cushion with integrated deep tufting indents and embedded
    button caps directly in the mesh (preventing floating artifacts).
    """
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

    tuft_points = []
    if tuft_face == 'FRONT':
        rows = [-h * 0.22, h * 0.22]
        cols = [-w * 0.25, 0.0, w * 0.25]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                tuft_points.append(Vector((c, front_y, r)))

        for v in bm.verts:
            if v.co.y < 0:
                for tp in tuft_points:
                    dist_sq = (v.co.x - tp.x)**2 + (v.co.z - tp.z)**2
                    if dist_sq < (0.11)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.022 * math.cos((dist / 0.11) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        xs = [-w * 0.25, 0.0, w * 0.25]
        ys = [-d * 0.22, d * 0.22]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                tuft_points.append(Vector((px, py, top_z)))

        for v in bm.verts:
            if v.co.z > 0:
                for tp in tuft_points:
                    dist_sq = (v.co.x - tp.x)**2 + (v.co.y - tp.y)**2
                    if dist_sq < (0.11)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.022 * math.cos((dist / 0.11) * (math.pi / 2.0))
                        v.co.z -= pull

    # Cushion crowning / puffiness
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

    # Directly create button caps inside the cushion mesh at indents
    for tp in tuft_points:
        if tuft_face == 'FRONT':
            btn_center = Vector((tp.x, tp.y + 0.014, tp.z))
            res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.012)
            for v in res['verts']:
                v.co.y *= 0.4
                v.co += btn_center
        elif tuft_face == 'TOP':
            btn_center = Vector((tp.x, tp.y, tp.z - 0.014))
            res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.012)
            for v in res['verts']:
                v.co.z *= 0.4
                v.co += btn_center

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.02
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'

    return obj


def create_solid_piping_mesh(name, location, width, depth, height_offset, corner_r=0.025, pipe_r=0.006, tilt_x_deg=0.0):
    """Creates a solid polygonal tube welt ring embedded flush around cushion seam perimeters."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.location = location + Vector((0, 0, height_offset))
    if tilt_x_deg != 0.0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    bm = bmesh.new()

    hw = width / 2.0 - corner_r
    hd = depth / 2.0 - corner_r
    corner_centers = [(hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)]
    angles = [(0, math.pi/2), (math.pi/2, math.pi), (math.pi, 3*math.pi/2), (3*math.pi/2, 2*math.pi)]

    path_pts = []
    n_corner_seg = 4
    for (cx, cy), (a1, a2) in zip(corner_centers, angles):
        for i in range(n_corner_seg):
            a = a1 + (a2 - a1) * (i / n_corner_seg)
            px = cx + math.cos(a) * corner_r
            py = cy + math.sin(a) * corner_r
            path_pts.append(Vector((px, py, 0.0)))

    num_path = len(path_pts)
    ring_verts_list = []
    pipe_segments = 8

    for i in range(num_path):
        p_curr = path_pts[i]
        p_next = path_pts[(i + 1) % num_path]
        p_prev = path_pts[(i - 1) % num_path]

        tangent = (p_next - p_prev).normalized()
        up = Vector((0, 0, 1))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring_verts = []
        for j in range(pipe_segments):
            a_pipe = 2.0 * math.pi * j / pipe_segments
            offset = normal * (math.cos(a_pipe) * pipe_r) + binormal * (math.sin(a_pipe) * pipe_r)
            v = bm.verts.new(p_curr + offset)
            ring_verts.append(v)
        ring_verts_list.append(ring_verts)

    for i in range(num_path):
        ni = (i + 1) % num_path
        r1 = ring_verts_list[i]
        r2 = ring_verts_list[ni]
        for j in range(pipe_segments):
            nj = (j + 1) % pipe_segments
            bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    return obj


# ==============================================================================
# 1. ARMCHAIR CONSTRUCTION (Solid, Flush Upholstered Assembly)
# ==============================================================================

# Seat Base Platform (Height: 0.10m, Z: 0.22 to 0.32)
chair_base = create_solid_base_frame("Chair_Base_Frame", Vector((0.0, 0.0, 0.27)), (0.72, 0.70, 0.10))

# Left & Right Armrests (Height: 0.34m, Z: 0.27 to 0.61, flush to base sides)
left_arm = create_armrest("Chair_Armrest_Left", Vector((-0.37, 0.0, 0.44)), (0.12, 0.72, 0.34))
right_arm = create_armrest("Chair_Armrest_Right", Vector((0.37, 0.0, 0.44)), (0.12, 0.72, 0.34))

# Seat Cushion (Rests solidly on top of base frame at Z = 0.32, fits snugly between arms)
seat_cushion_pos = Vector((0.0, -0.04, 0.37))
seat_cushion_dim = (0.60, 0.62, 0.10)
seat_cushion = create_upholstered_cushion("Chair_Seat_Cushion", seat_cushion_pos, seat_cushion_dim)

# Solid Cushion Welt Seams (Piping)
create_solid_piping_mesh("Chair_Seat_Pipe_Bottom", seat_cushion_pos, 0.60, 0.62, -0.048)
create_solid_piping_mesh("Chair_Seat_Pipe_Top", seat_cushion_pos, 0.60, 0.62, 0.048)

# Reclined Backrest Rear Shell Structure (Mounted behind seat cushion, tilted -10 degrees)
back_tilt_deg = -10.0
back_tilt_rad = math.radians(back_tilt_deg)
back_shell_pos = Vector((0.0, 0.30, 0.56))
back_shell = create_solid_base_frame("Chair_Back_Shell", back_shell_pos, (0.60, 0.10, 0.44), rotation_euler_x=back_tilt_rad)

# Reclined Backrest Tufted Cushion (Rests flush against back shell and seat cushion)
back_cushion_pos = Vector((0.0, 0.24, 0.56))
back_cushion_dim = (0.58, 0.10, 0.42)
back_cushion = create_upholstered_cushion(
    "Chair_Back_Cushion",
    back_cushion_pos,
    back_cushion_dim,
    tuft_face='FRONT',
    tilt_x_deg=back_tilt_deg
)

# Solid Back Cushion Piping
create_solid_piping_mesh("Chair_Back_Pipe_Bottom", back_cushion_pos, 0.58, 0.10, -0.20, tilt_x_deg=back_tilt_deg)
create_solid_piping_mesh("Chair_Back_Pipe_Top", back_cushion_pos, 0.58, 0.10, 0.20, tilt_x_deg=back_tilt_deg)

# Chair Tapered Wood Legs (Attach flush to bottom of base frame at Z = 0.22 down to ground Z = 0)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.31, -0.30, 0.22)), Vector((-0.35, -0.34, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.31, -0.30, 0.22)), Vector(( 0.35, -0.34, 0.0))),
    ("Chair_Leg_BL", Vector((-0.31,  0.30, 0.22)), Vector((-0.35,  0.34, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.31,  0.30, 0.22)), Vector(( 0.35,  0.34, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==============================================================================
# 2. MATCHING OTTOMAN / FOOTREST CONSTRUCTION
# ==============================================================================

ottoman_y = -0.85

# Ottoman Solid Base Frame (Height: 0.08m, Z: 0.22 to 0.30)
ottoman_base_pos = Vector((0.0, ottoman_y, 0.26))
ottoman_base = create_solid_base_frame("Ottoman_Base_Frame", ottoman_base_pos, (0.58, 0.44, 0.08))

# Ottoman Plush Tufted Cushion (Rests directly on ottoman base at Z = 0.30 to 0.40)
ottoman_cushion_pos = Vector((0.0, ottoman_y, 0.35))
ottoman_cushion_dim = (0.58, 0.44, 0.10)
ottoman_cushion = create_upholstered_cushion(
    "Ottoman_Cushion",
    ottoman_cushion_pos,
    ottoman_cushion_dim,
    tuft_face='TOP'
)

# Ottoman Solid Piping Trim
create_solid_piping_mesh("Ottoman_Pipe_Bottom", ottoman_cushion_pos, 0.58, 0.44, -0.048)
create_solid_piping_mesh("Ottoman_Pipe_Top", ottoman_cushion_pos, 0.58, 0.44, 0.048)

# Ottoman Tapered Wood Legs (Attach flush to bottom of ottoman frame at Z = 0.22 down to Z = 0)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.25, ottoman_y - 0.17, 0.22)), Vector((-0.28, ottoman_y - 0.20, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.25, ottoman_y - 0.17, 0.22)), Vector(( 0.28, ottoman_y - 0.20, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.25, ottoman_y + 0.17, 0.22)), Vector((-0.28, ottoman_y + 0.20, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.25, ottoman_y + 0.17, 0.22)), Vector(( 0.28, ottoman_y + 0.20, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)
