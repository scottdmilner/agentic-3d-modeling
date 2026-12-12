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


def create_leg_between_points(name, p_top, p_bot, r_top=0.026, r_bot=0.015, cap_ratio=0.22):
    """Creates a sleek tapered mid-century leg connecting top and bottom points with a brass ferrule cap."""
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

    # Brass ferrule cap at foot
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


def create_upholstered_block(name, location, dimensions, bevel_width=0.025, subsurf_levels=0, tilt_x_deg=0.0, bulge=0.015):
    """Creates a solid upholstered frame or cushion block with controlled beveling and subtle inflation."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    if bulge > 0:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=4)
        for v in bm.verts:
            nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
            ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
            nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

            fz = (1.0 - nx**2) * (1.0 - ny**2) * (h * bulge)
            fy = (1.0 - nx**2) * (1.0 - nz**2) * (d * bulge)
            fx = (1.0 - ny**2) * (1.0 - nz**2) * (w * bulge)

            v.co.z += math.copysign(fz, v.co.z)
            v.co.y += math.copysign(fy, v.co.y)
            v.co.x += math.copysign(fx, v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = bevel_width
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40)

    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        sub.levels = subsurf_levels

    return obj


def create_tufted_cushion(name, location, dimensions, tuft_type='FRONT', tilt_x_deg=0.0):
    """Creates a plush cushion with deep button tufting indentations and matching physical buttons."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=8)

    button_positions = []

    if tuft_type == 'FRONT':
        rows = [-h * 0.22, h * 0.22]
        cols = [-w * 0.26, 0.0, w * 0.26]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                button_positions.append(Vector((c, front_y + 0.01, r)))

        for v in bm.verts:
            if v.co.y < 0:
                for bp in button_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.12)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.025 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_type == 'TOP':
        xs = [-w * 0.25, 0.0, w * 0.25]
        ys = [-d * 0.22, d * 0.22]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                button_positions.append(Vector((px, py, top_z - 0.01)))

        for v in bm.verts:
            if v.co.z > 0:
                for bp in button_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.12)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.025 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.z -= pull

    # Soft cushion crowning
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        fz = (1.0 - nx**2) * (1.0 - ny**2) * (h * 0.06)
        fy = (1.0 - nx**2) * (1.0 - nz**2) * (d * 0.04)
        fx = (1.0 - ny**2) * (1.0 - nz**2) * (w * 0.04)

        v.co.z += math.copysign(fz, v.co.z)
        v.co.y += math.copysign(fy, v.co.y)
        v.co.x += math.copysign(fx, v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.025
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40)

    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1

    # Physical fabric buttons
    rad = math.radians(tilt_x_deg)
    rot_mat = Matrix.Rotation(rad, 4, 'X')

    for i, bp in enumerate(button_positions):
        b_mesh = bpy.data.meshes.new(f"{name}_btn_{i}")
        b_obj = bpy.data.objects.new(f"{name}_btn_{i}", b_mesh)
        bpy.context.collection.objects.link(b_obj)

        bm_b = bmesh.new()
        bmesh.ops.create_icosphere(bm_b, subdivisions=2, radius=0.014)
        if tuft_type == 'FRONT':
            for v in bm_b.verts:
                v.co.y *= 0.5
        elif tuft_type == 'TOP':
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


# ==========================================
# 1. BUILD UPHOLSTERED ARMCHAIR
# ==========================================

# Base Support Frame (Solid base platform: Z=0.11 to 0.25)
chair_base = create_upholstered_block("Chair_Base_Platform", Vector((0, 0.0, 0.18)), (0.84, 0.78, 0.14), bevel_width=0.025, bulge=0.01)

# Boxy Armrests (Sit directly flush on top of base platform: Z=0.24 to 0.62)
left_arm = create_upholstered_block("Chair_Armrest_Left", Vector((-0.35, 0.0, 0.43)), (0.14, 0.78, 0.38), bevel_width=0.03, bulge=0.015)
right_arm = create_upholstered_block("Chair_Armrest_Right", Vector((0.35, 0.0, 0.43)), (0.14, 0.78, 0.38), bevel_width=0.03, bulge=0.015)

# Back Outer Shell (Connected across rear frame width, tilted back 12 degrees)
back_shell = create_upholstered_block("Chair_Back_Shell", Vector((0, 0.33, 0.52)), (0.84, 0.14, 0.54), bevel_width=0.025, tilt_x_deg=-12, bulge=0.01)

# Seat Cushion (Fits between armrests, sits flush on base platform)
seat_cushion = create_upholstered_block("Chair_Seat_Cushion", Vector((0, -0.05, 0.31)), (0.55, 0.62, 0.14), bevel_width=0.03, subsurf_levels=1, bulge=0.04)

# Reclined Tufted Back Cushion (Rests on seat cushion against back shell)
back_cushion = create_tufted_cushion("Chair_Back_Cushion", Vector((0, 0.24, 0.52)), (0.54, 0.14, 0.44), tuft_type='FRONT', tilt_x_deg=-12)

# Chair Wooden Legs (Top points embedded in underside corners of base platform at Z=0.13, extending down to ground Z=0.00)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.35, -0.31, 0.13)), Vector((-0.39, -0.36, 0.00))),
    ("Chair_Leg_FR", Vector(( 0.35, -0.31, 0.13)), Vector(( 0.39, -0.36, 0.00))),
    ("Chair_Leg_BL", Vector((-0.35,  0.31, 0.13)), Vector((-0.39,  0.36, 0.00))),
    ("Chair_Leg_BR", Vector(( 0.35,  0.31, 0.13)), Vector(( 0.39,  0.36, 0.00))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 2. BUILD MATCHING OTTOMAN / FOOTREST
# ==========================================

ottoman_y_center = -0.85

# Ottoman Base Body (Z=0.14 to 0.26)
ottoman_base = create_upholstered_block("Ottoman_Base_Body", Vector((0, ottoman_y_center, 0.20)), (0.64, 0.48, 0.12), bevel_width=0.025, bulge=0.01)

# Tufted Top Cushion (Covers top of ottoman, Z=0.25 to 0.37)
ottoman_cushion = create_tufted_cushion("Ottoman_Cushion", Vector((0, ottoman_y_center, 0.31)), (0.64, 0.48, 0.12), tuft_type='TOP')

# Ottoman Wooden Legs (Top points embedded in underside corners of ottoman base at Z=0.15, extending down to ground Z=0.00)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.26, ottoman_y_center - 0.18, 0.15)), Vector((-0.29, ottoman_y_center - 0.22, 0.00))),
    ("Ottoman_Leg_FR", Vector(( 0.26, ottoman_y_center - 0.18, 0.15)), Vector(( 0.29, ottoman_y_center - 0.22, 0.00))),
    ("Ottoman_Leg_BL", Vector((-0.26, ottoman_y_center + 0.18, 0.15)), Vector((-0.29, ottoman_y_center + 0.22, 0.00))),
    ("Ottoman_Leg_BR", Vector(( 0.26, ottoman_y_center + 0.18, 0.15)), Vector(( 0.29, ottoman_y_center + 0.22, 0.00))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 3. CAMERA SETUP (ELEVATED 3/4 PERSPECTIVE)
# ==========================================

cam_data = bpy.data.cameras.new("Elevated_34_Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Elevated_34_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = Vector((2.2, -2.5, 1.8))

target_obj = bpy.data.objects.new("Cam_Target", None)
bpy.context.collection.objects.link(target_obj)
target_obj.location = Vector((0.0, -0.4, 0.38))

track_constraint = cam_obj.constraints.new(type='TRACK_TO')
track_constraint.target = target_obj
track_constraint.track_axis = 'TRACK_NEGATIVE_Z'
track_constraint.up_axis = 'UP_Y'

bpy.context.scene.camera = cam_obj

# Studio lighting setup
key_light = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light.energy = 400
key_light.size = 2.5
key_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light)
key_obj.location = Vector((2.2, -1.8, 2.6))
key_obj.rotation_euler = Euler((math.radians(45), math.radians(20), math.radians(30)), 'XYZ')
bpy.context.collection.objects.link(key_obj)

fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 160
fill_light.size = 3.0
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
fill_obj.location = Vector((-2.2, -1.2, 1.8))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-30), math.radians(-40)), 'XYZ')
bpy.context.collection.objects.link(fill_obj)

rim_light = bpy.data.lights.new(name="Rim_Light", type='POINT')
rim_light.energy = 200
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
rim_obj.location = Vector((0.0, 1.8, 2.2))
bpy.context.collection.objects.link(rim_obj)
