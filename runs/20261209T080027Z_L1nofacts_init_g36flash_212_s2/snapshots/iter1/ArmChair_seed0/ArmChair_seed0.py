import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def create_tapered_cylinder(bm, r_top, r_bot, height, segments=20):
    """Procedurally generates a smooth solid tapered cylinder in a bmesh."""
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
    """Creates a solid tapered wooden chair leg with a brass ferrule at the base."""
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

    # Brass ferrule cap at base
    cap_h = height * cap_ratio
    cap_mid = p_bot - dir_norm * (cap_h / 2.0)
    cap_r_top = r_bot + (r_top - r_bot) * cap_ratio

    cap_mesh = bpy.data.meshes.new(name + "_ferrule")
    cap_obj = bpy.data.objects.new(name + "_ferrule", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)

    bm_cap = bmesh.new()
    create_tapered_cylinder(bm_cap, cap_r_top, r_bot * 1.05, cap_h, segments=20)
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()

    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = rot_quat

    return obj, cap_obj


def create_upholstered_panel(name, location, dimensions, rot_x_deg=0.0, crown_strength=0.012, bevel_w=0.025):
    """Creates a solid upholstered boxy panel for frame bases, side armrests, and back structures."""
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

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=3)

    # Apply soft organic crowning to faces to avoid harsh flat CG box appearance
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        # Slight bulging outward along normal directions
        v.co.x += math.copysign(crown_strength * (1.0 - ny**2) * (1.0 - nz**2), v.co.x)
        v.co.y += math.copysign(crown_strength * (1.0 - nx**2) * (1.0 - nz**2), v.co.y)
        v.co.z += math.copysign(crown_strength * (1.0 - nx**2) * (1.0 - ny**2), v.co.z)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = bevel_w
    bevel.segments = 3
    bevel.limit_method = 'NONE'

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    if rot_x_deg != 0.0:
        obj.rotation_euler.x = math.radians(rot_x_deg)

    return obj


def create_upholstered_cushion(name, location, dimensions, tuft_face=None, tilt_x_deg=0.0):
    """Creates a plush upholstered cushion with solid tufting dimples and buttons."""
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
                    if dist_sq < (0.12)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.028 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        # 2x3 tufting grid on top face (+Z side)
        xs = [-w * 0.24, 0.0, w * 0.24]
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
                        pull = 0.025 * math.cos((dist / 0.11) * (math.pi / 2.0))
                        v.co.z -= pull

    # Cushion plush crowning expansion
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        fz = (1.0 - nx**2) * (1.0 - ny**2) * 0.016
        fy = (1.0 - nx**2) * (1.0 - nz**2) * 0.012
        fx = (1.0 - ny**2) * (1.0 - nz**2) * 0.012

        v.co.z += math.copysign(fz, v.co.z)
        v.co.y += math.copysign(fy, v.co.y)
        v.co.x += math.copysign(fx, v.co.x)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.025
    bevel.segments = 3

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    # Buttons attached inside tuft pockets
    rad = math.radians(tilt_x_deg)
    rot_mat = Matrix.Rotation(rad, 4, 'X')

    for i, bp in enumerate(button_local_positions):
        b_mesh = bpy.data.meshes.new(f"{name}_btn_{i}")
        b_obj = bpy.data.objects.new(f"{name}_btn_{i}", b_mesh)
        bpy.context.collection.objects.link(b_obj)

        bm_b = bmesh.new()
        bmesh.ops.create_cube(bm_b, size=0.022)
        bmesh.ops.subdivide_edges(bm_b, edges=list(bm_b.edges), cuts=2)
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


# ==========================================
# 1. BUILD UPHOLSTERED ARMCHAIR
# ==========================================

# Chair Base Platform (Solid upholstered structure underneath seat)
# Height Z from 0.18 to 0.28 (center Z = 0.23, thickness = 0.10)
chair_base = create_upholstered_panel("Chair_Base_Frame", Vector((0, -0.02, 0.23)), (0.68, 0.78, 0.10))

# Side Armrests (Solid boxy upholstered panels flush with base sides)
# Left Armrest: X center = -0.42 (spans -0.50 to -0.34, touching base frame at -0.34)
# Right Armrest: X center = +0.42 (spans +0.34 to +0.50, touching base frame at +0.34)
# Z height from 0.18 to 0.58 (center Z = 0.38, height = 0.40)
left_arm = create_upholstered_panel("Chair_Armrest_Left", Vector((-0.42, -0.02, 0.38)), (0.16, 0.78, 0.40), bevel_w=0.035)
right_arm = create_upholstered_panel("Chair_Armrest_Right", Vector((0.42, -0.02, 0.38)), (0.16, 0.78, 0.40), bevel_w=0.035)

# Backrest Solid Upholstered Frame (Attached behind the seat cushion between/behind armrests)
# Tilted back by 10 degrees. Center (0, 0.33, 0.52), Z height from 0.24 to 0.80
back_frame = create_upholstered_panel("Chair_Back_Frame", Vector((0, 0.33, 0.52)), (0.84, 0.14, 0.56), rot_x_deg=-10)

# Seat Cushion (Plush cushion resting directly on top of base frame at Z = 0.28)
# Fits flush between armrests (-0.34 to +0.34)
seat_cushion = create_upholstered_cushion("Chair_Seat_Cushion", Vector((0, -0.07, 0.35)), (0.66, 0.64, 0.14))

# Back Cushion (Tufted cushion resting against backrest frame and on seat cushion)
back_cushion = create_upholstered_cushion("Chair_Back_Cushion", Vector((0, 0.21, 0.61)), (0.66, 0.14, 0.46), tuft_face='FRONT', tilt_x_deg=-10)

# Tapered Legs (Four solid wooden legs with brass ferrules attached directly to frame base)
# Legs span Z = 0.0 (ground) up to Z = 0.18 (base frame bottom)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.35, -0.33, 0.18)), Vector((-0.38, -0.36, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.35, -0.33, 0.18)), Vector(( 0.38, -0.36, 0.0))),
    ("Chair_Leg_BL", Vector((-0.35,  0.31, 0.18)), Vector((-0.38,  0.34, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.35,  0.31, 0.18)), Vector(( 0.38,  0.34, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 2. BUILD MATCHING FOOTREST / OTTOMAN
# ==========================================

ottoman_y_center = -0.75

# Ottoman Base Frame (Solid upholstered box base)
# Z from 0.18 to 0.26 (center Z = 0.22, height = 0.08)
ottoman_base = create_upholstered_panel("Ottoman_Base_Frame", Vector((0, ottoman_y_center, 0.22)), (0.60, 0.46, 0.08))

# Ottoman Cushion (Tufted top cushion resting directly on base frame)
# Z from 0.26 to 0.38 (center Z = 0.32, height = 0.12)
ottoman_cushion = create_upholstered_cushion("Ottoman_Cushion", Vector((0, ottoman_y_center, 0.32)), (0.60, 0.46, 0.12), tuft_face='TOP')

# Ottoman Tapered Legs (Attached directly to underside of ottoman base at Z = 0.18 down to ground Z = 0.0)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.25, ottoman_y_center - 0.18, 0.18)), Vector((-0.28, ottoman_y_center - 0.21, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.25, ottoman_y_center - 0.18, 0.18)), Vector(( 0.28, ottoman_y_center - 0.21, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.25, ottoman_y_center + 0.18, 0.18)), Vector((-0.28, ottoman_y_center + 0.21, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.25, ottoman_y_center + 0.18, 0.18)), Vector(( 0.28, ottoman_y_center + 0.21, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 3. CAMERA & LIGHTING (ELEVATED 3/4 VIEW)
# ==========================================

# Camera setup angled from elevated three-quarter perspective
cam_data = bpy.data.cameras.new("Elevated_34_Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Elevated_34_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = Vector((1.85, -2.35, 1.55))

# Target for tracking camera at central focus point between chair and footrest
target_obj = bpy.data.objects.new("Cam_Target", None)
bpy.context.collection.objects.link(target_obj)
target_obj.location = Vector((0.0, -0.30, 0.42))

track_constraint = cam_obj.constraints.new(type='TRACK_TO')
track_constraint.target = target_obj
track_constraint.track_axis = 'TRACK_NEGATIVE_Z'
track_constraint.up_axis = 'UP_Y'

bpy.context.scene.camera = cam_obj

# Key Light
key_light = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light.energy = 500
key_light.size = 2.5
key_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light)
key_obj.location = Vector((2.4, -2.0, 3.0))
key_obj.rotation_euler = Euler((math.radians(48), math.radians(22), math.radians(32)), 'XYZ')
bpy.context.collection.objects.link(key_obj)

# Soft Fill Light
fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 220
fill_light.size = 3.5
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
fill_obj.location = Vector((-2.4, -1.5, 2.0))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-30), math.radians(-40)), 'XYZ')
bpy.context.collection.objects.link(fill_obj)

# Rim Light
rim_light = bpy.data.lights.new(name="Rim_Light", type='POINT')
rim_light.energy = 250
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
rim_obj.location = Vector((0.0, 1.8, 2.4))
bpy.context.collection.objects.link(rim_obj)
