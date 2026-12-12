import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def create_quad_box_bmesh(bm, size=(1.0, 1.0, 1.0), cuts=(2, 2, 2)):
    """Creates a 100% quad box mesh with specified cut resolution along X, Y, Z."""
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz

    cx, cy, cz = cuts
    if cx > 0:
        step_x = sx / (cx + 1)
        for i in range(1, cx + 1):
            x_val = -sx / 2.0 + i * step_x
            bmesh.ops.bisect_plane(
                bm,
                geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                plane_co=(x_val, 0.0, 0.0),
                plane_no=(1.0, 0.0, 0.0)
            )
    if cy > 0:
        step_y = sy / (cy + 1)
        for i in range(1, cy + 1):
            y_val = -sy / 2.0 + i * step_y
            bmesh.ops.bisect_plane(
                bm,
                geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                plane_co=(0.0, y_val, 0.0),
                plane_no=(0.0, 1.0, 0.0)
            )
    if cz > 0:
        step_z = sz / (cz + 1)
        for i in range(1, cz + 1):
            z_val = -sz / 2.0 + i * step_z
            bmesh.ops.bisect_plane(
                bm,
                geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                plane_co=(0.0, 0.0, z_val),
                plane_no=(0.0, 0.0, 1.0)
            )


def create_tapered_cylinder(bm, r_top, r_bot, height, cuts=3):
    """Procedurally generates an all-quad tapered cylinder from a bisected quad box, ensuring clean loop topology."""
    create_quad_box_bmesh(bm, size=(2.0, 2.0, height), cuts=(cuts, cuts, cuts))
    
    z_half = height / 2.0
    for v in bm.verts:
        t = (v.co.z + z_half) / height
        t = max(0.0, min(1.0, t))
        r = r_bot + t * (r_top - r_bot)
        
        u = v.co.x
        w = v.co.y
        
        # Continuous square-to-disk mapping to eliminate n-gon/fan caps
        cx = u * math.sqrt(max(0.0, 1.0 - (w**2) / 2.0))
        cy = w * math.sqrt(max(0.0, 1.0 - (u**2) / 2.0))
        
        v.co.x = cx * r
        v.co.y = cy * r

    for f in bm.faces:
        f.smooth = True


def create_leg_between_points(name, p_top, p_bot, r_top=0.026, r_bot=0.015, cap_ratio=0.25):
    """Creates a sleek tapered mid-century chair leg with a metal ferrule at the base, built with 100% quad topology."""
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
    create_tapered_cylinder(bm, r_top, r_bot, height, cuts=3)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = mid
    rot_quat = Vector((0, 0, -1)).rotation_difference(dir_norm)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat

    # Brass ferrule (cap) at foot
    cap_h = height * cap_ratio
    cap_mid = p_bot - dir_norm * (cap_h / 2.0)
    cap_r_top = r_bot + (r_top - r_bot) * cap_ratio

    cap_mesh = bpy.data.meshes.new(name + "_ferrule")
    cap_obj = bpy.data.objects.new(name + "_ferrule", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)

    bm_cap = bmesh.new()
    create_tapered_cylinder(bm_cap, cap_r_top, r_bot, cap_h, cuts=3)
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()

    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = rot_quat

    return obj, cap_obj


def create_armrest(name, location, dimensions):
    """Creates a boxy upholstered armrest with soft padding top and rounded edges."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    create_quad_box_bmesh(bm, size=(w, d, h), cuts=(3, 5, 4))

    for v in bm.verts:
        # Subtle crown on top face
        if v.co.z > h * 0.25:
            ny = v.co.y / (d / 2.0)
            nx = v.co.x / (w / 2.0)
            v.co.z += 0.02 * (1.0 - ny**2) * (1.0 - nx**2)
        # Soft side bulge
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        v.co.x += math.copysign(0.008 * (1.0 - ny**2), v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.03
    bevel.segments = 3
    bevel.limit_method = 'NONE'

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    return obj


def create_upholstered_cushion(name, location, dimensions, tuft_face=None, tilt_x_deg=0.0):
    """Creates a plush upholstered cushion with optional button tufting and realistic crowning."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    create_quad_box_bmesh(bm, size=(w, d, h), cuts=(6, 6, 4))

    button_local_positions = []

    if tuft_face == 'FRONT':
        # 2x3 tufting grid on front face (-Y side)
        rows = [-h * 0.22, h * 0.22]
        cols = [-w * 0.26, 0.0, w * 0.26]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                button_local_positions.append(Vector((c, front_y + 0.02, r)))

        for v in bm.verts:
            if v.co.y < front_y + d * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.11)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.026 * math.cos((dist / 0.11) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        # 2x2 tufting grid on top face (+Z side)
        xs = [-w * 0.24, w * 0.24]
        ys = [-d * 0.22, d * 0.22]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                button_local_positions.append(Vector((px, py, top_z - 0.02)))

        for v in bm.verts:
            if v.co.z > top_z - h * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.11)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.026 * math.cos((dist / 0.11) * (math.pi / 2.0))
                        v.co.z -= pull

    # Plush cushion crowning
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        fz = (1.0 - nx**2) * (1.0 - ny**2) * 0.015
        fy = (1.0 - nx**2) * (1.0 - nz**2) * 0.012
        fx = (1.0 - ny**2) * (1.0 - nz**2) * 0.012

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

    # Physical fabric buttons constructed from 100% quad geometry
    rad = math.radians(tilt_x_deg)
    rot_mat = Matrix.Rotation(rad, 4, 'X')

    for i, bp in enumerate(button_local_positions):
        b_mesh = bpy.data.meshes.new(f"{name}_btn_{i}")
        b_obj = bpy.data.objects.new(f"{name}_btn_{i}", b_mesh)
        bpy.context.collection.objects.link(b_obj)

        bm_b = bmesh.new()
        create_quad_box_bmesh(bm_b, size=(0.022, 0.022, 0.022), cuts=(2, 2, 2))
        for v in bm_b.verts:
            v.co.normalize()
            v.co *= 0.011

        if tuft_face == 'FRONT':
            for v in bm_b.verts:
                v.co.y *= 0.5
        elif tuft_face == 'TOP':
            for v in bm_b.verts:
                v.co.z *= 0.5

        for f in bm_b.faces:
            f.smooth = True

        bm_b.to_mesh(b_mesh)
        bm_b.free()

        world_local_pos = rot_mat @ bp
        b_obj.location = location + world_local_pos
        b_obj.rotation_euler.x = rad

    return obj


def create_piping_border(name, location, width, depth, z_offset=0.0, corner_r=0.03, pipe_r=0.006):
    """Creates clean tubular piping along cushion edges."""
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
    obj.location = location + Vector((0, 0, z_offset))
    return obj


def create_base_frame(name, location, dimensions):
    """Creates a sturdy base support frame for armchair/ottoman with pure quad topology."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    create_quad_box_bmesh(bm, size=(w, d, h), cuts=(2, 4, 1))

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.02
    bevel.segments = 3

    return obj


# ==========================================
# 1. BUILD ARMCHAIR
# ==========================================

# Base Frame Platform under seat
chair_base = create_base_frame("Chair_Base_Frame", Vector((0, -0.02, 0.20)), (0.60, 0.76, 0.10))

# Armrests (Left & Right)
left_arm = create_armrest("Chair_Armrest_Left", Vector((-0.37, -0.02, 0.42)), (0.14, 0.78, 0.38))
right_arm = create_armrest("Chair_Armrest_Right", Vector((0.37, -0.02, 0.42)), (0.14, 0.78, 0.38))

# Backrest Structure (Reclined Backing Frame)
back_frame = create_base_frame("Chair_Back_Frame", Vector((0, 0.34, 0.54)), (0.60, 0.10, 0.50))
back_frame.rotation_euler.x = -math.radians(12)  # Recline backwards

# Cushions
seat_cushion = create_upholstered_cushion("Chair_Seat_Cushion", Vector((0, -0.04, 0.31)), (0.60, 0.62, 0.14))
back_cushion = create_upholstered_cushion("Chair_Back_Cushion", Vector((0, 0.28, 0.55)), (0.58, 0.14, 0.48), tuft_face='FRONT', tilt_x_deg=-12)

# Seat Cushion Piping
seat_pipe_top = create_piping_border("Chair_Seat_Pipe_Top", Vector((0, -0.04, 0.38)), 0.60, 0.62)
seat_pipe_bot = create_piping_border("Chair_Seat_Pipe_Bot", Vector((0, -0.04, 0.25)), 0.60, 0.62)

# Armchair Tapered Legs (Splayed outwards)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.33, -0.34, 0.15)), Vector((-0.38, -0.39, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.33, -0.34, 0.15)), Vector(( 0.38, -0.39, 0.0))),
    ("Chair_Leg_BL", Vector((-0.33,  0.32, 0.15)), Vector((-0.38,  0.37, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.33,  0.32, 0.15)), Vector(( 0.38,  0.37, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 2. BUILD MATCHING FOOTREST / OTTOMAN
# ==========================================

ottoman_y_center = -0.80

# Ottoman Base Frame
ottoman_base = create_base_frame("Ottoman_Base_Frame", Vector((0, ottoman_y_center, 0.20)), (0.58, 0.46, 0.10))

# Ottoman Cushion (Matching tufted top surface)
ottoman_cushion = create_upholstered_cushion("Ottoman_Cushion", Vector((0, ottoman_y_center, 0.31)), (0.58, 0.46, 0.14), tuft_face='TOP')

# Ottoman Piping Rim
ottoman_pipe = create_piping_border("Ottoman_Pipe_Top", Vector((0, ottoman_y_center, 0.38)), 0.58, 0.46)

# Ottoman Tapered Legs
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.25, ottoman_y_center - 0.18, 0.15)), Vector((-0.29, ottoman_y_center - 0.22, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.25, ottoman_y_center - 0.18, 0.15)), Vector(( 0.29, ottoman_y_center - 0.22, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.25, ottoman_y_center + 0.18, 0.15)), Vector((-0.29, ottoman_y_center + 0.22, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.25, ottoman_y_center + 0.18, 0.15)), Vector(( 0.29, ottoman_y_center + 0.22, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 3. CAMERA & LIGHTING (ELEVATED 3/4 VIEW)
# ==========================================

# Camera
cam_data = bpy.data.cameras.new("Elevated_34_Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Elevated_34_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = Vector((1.8, -2.4, 1.6))

# Target for tracking camera directly at the center between chair and footrest
target_obj = bpy.data.objects.new("Cam_Target", None)
bpy.context.collection.objects.link(target_obj)
target_obj.location = Vector((0.0, -0.35, 0.40))

track_constraint = cam_obj.constraints.new(type='TRACK_TO')
track_constraint.target = target_obj
track_constraint.track_axis = 'TRACK_NEGATIVE_Z'
track_constraint.up_axis = 'UP_Y'

bpy.context.scene.camera = cam_obj

# Key Light
key_light = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light.energy = 450
key_light.size = 2.0
key_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light)
key_obj.location = Vector((2.2, -2.0, 2.8))
key_obj.rotation_euler = Euler((math.radians(45), math.radians(20), math.radians(30)), 'XYZ')
bpy.context.collection.objects.link(key_obj)

# Soft Fill Light
fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 180
fill_light.size = 3.0
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
fill_obj.location = Vector((-2.2, -1.5, 1.8))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-30), math.radians(-40)), 'XYZ')
bpy.context.collection.objects.link(fill_obj)

# Rim/Back Light
rim_light = bpy.data.lights.new(name="Rim_Light", type='POINT')
rim_light.energy = 220
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
rim_obj.location = Vector((0.0, 1.8, 2.2))
bpy.context.collection.objects.link(rim_obj)
