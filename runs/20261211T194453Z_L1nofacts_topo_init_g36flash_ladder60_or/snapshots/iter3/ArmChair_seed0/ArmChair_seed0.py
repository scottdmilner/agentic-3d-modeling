import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def subdivide_cube_quads(bm, cuts=2):
    """Subdivides a standard bmesh cube into 100% pure quad grid topology using bisect planes."""
    for axis_vec in [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]:
        for c in range(cuts):
            val = -1.0 + 2.0 * (c + 1) / (cuts + 1)
            plane_co = axis_vec * val
            bmesh.ops.bisect_plane(
                bm,
                geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                plane_co=plane_co,
                plane_no=axis_vec,
                clear_outer=False,
                clear_inner=False
            )


def create_quad_pillow(name, location, size, cuts=2, bevel_width=0.02, crown=0.06, dimples=None, tilt_x_deg=0.0):
    """Creates a smooth boxy upholstered element or cushion with pure quad topology."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    subdivide_cube_quads(bm, cuts=cuts)

    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0

    for v in bm.verts:
        vx, vy, vz = v.co.x * sx, v.co.y * sy, v.co.z * sz

        # Cushion pillow crowning effect
        if crown > 0.0:
            nx = max(-1.0, min(1.0, v.co.x))
            ny = max(-1.0, min(1.0, v.co.y))
            nz = max(-1.0, min(1.0, v.co.z))

            fz = (1.0 - nx**2) * (1.0 - ny**2) * crown * sz
            fy = (1.0 - nx**2) * (1.0 - nz**2) * crown * 0.4 * sy
            fx = (1.0 - ny**2) * (1.0 - nz**2) * crown * 0.4 * sx

            vz += math.copysign(fz, vz)
            vy += math.copysign(fy, vy)
            vx += math.copysign(fx, vx)

        # Tufting dimple indents on surface
        if dimples:
            for dx, dy, dz, pull_y in dimples:
                dist_sq = (vx - dx)**2 + (vy - dy)**2 + (vz - dz)**2
                if dist_sq < (0.12)**2:
                    dist = math.sqrt(dist_sq)
                    factor = math.cos((dist / 0.12) * (math.pi / 2.0))
                    vy += pull_y * factor

        v.co.x = vx
        v.co.y = vy
        v.co.z = vz

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if bevel_width > 0:
        bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel.width = bevel_width
        bevel.segments = 2
        bevel.limit_method = 'NONE'

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    if tilt_x_deg != 0.0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    return obj


def create_tapered_leg(name, p_top, p_bot, r_top=0.026, r_bot=0.015):
    """Creates a wooden tapered leg cleanly attached at top with a brass ferrule at the bottom."""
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
    bmesh.ops.create_cube(bm, size=2.0)
    subdivide_cube_quads(bm, cuts=3)

    z_top = height / 2.0
    z_bot = -height / 2.0

    for v in bm.verts:
        nz = (v.co.z + 1.0) / 2.0
        r = r_bot + (r_top - r_bot) * nz

        nx = max(-1.0, min(1.0, v.co.x))
        ny = max(-1.0, min(1.0, v.co.y))

        u = nx * math.sqrt(max(0.0, 1.0 - (ny ** 2) / 2.0))
        w = ny * math.sqrt(max(0.0, 1.0 - (nx ** 2) / 2.0))

        v.co.x = u * r
        v.co.y = w * r
        v.co.z = z_bot + nz * height

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.location = mid
    rot_quat = Vector((0, 0, -1)).rotation_difference(dir_norm)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat

    # Brass ferrule cap hugging lower tip of leg
    ferrule_h = height * 0.25
    ferrule_r_top = r_bot + (r_top - r_bot) * (ferrule_h / height)
    ferrule_r_bot = r_bot * 1.02
    ferrule_mid = p_bot - dir_norm * (ferrule_h / 2.0)

    f_mesh = bpy.data.meshes.new(name + "_ferrule")
    f_obj = bpy.data.objects.new(name + "_ferrule", f_mesh)
    bpy.context.collection.objects.link(f_obj)

    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=2.0)
    subdivide_cube_quads(bm_f, cuts=2)

    for v in bm_f.verts:
        nz = (v.co.z + 1.0) / 2.0
        r = (ferrule_r_bot + (ferrule_r_top - ferrule_r_bot) * nz) * 1.03
        nx = max(-1.0, min(1.0, v.co.x))
        ny = max(-1.0, min(1.0, v.co.y))

        u = nx * math.sqrt(max(0.0, 1.0 - (ny ** 2) / 2.0))
        w = ny * math.sqrt(max(0.0, 1.0 - (nx ** 2) / 2.0))

        v.co.x = u * r
        v.co.y = w * r
        v.co.z = -ferrule_h / 2.0 + nz * ferrule_h

    for f in bm_f.faces:
        f.smooth = True

    bm_f.to_mesh(f_mesh)
    bm_f.free()

    f_obj.location = ferrule_mid
    f_obj.rotation_mode = 'QUATERNION'
    f_obj.rotation_quaternion = rot_quat

    return obj, f_obj


# ==========================================
# 1. BUILD CONTIGUOUS ARMCHAIR ASSEMBLY
# ==========================================
# Chair Base Frame Apron (Z spans 0.15 to 0.27)
chair_apron = create_quad_pillow(
    "Chair_Base_Apron",
    location=Vector((0.0, -0.02, 0.21)),
    size=(0.84, 0.76, 0.12),
    cuts=2,
    bevel_width=0.015,
    crown=0.02
)

# Left & Right Boxy Armrests (Z spans 0.27 to 0.62, resting seamlessly on apron)
left_arm = create_quad_pillow(
    "Chair_Armrest_Left",
    location=Vector((-0.35, -0.02, 0.445)),
    size=(0.14, 0.76, 0.35),
    cuts=2,
    bevel_width=0.025,
    crown=0.04
)

right_arm = create_quad_pillow(
    "Chair_Armrest_Right",
    location=Vector((0.35, -0.02, 0.445)),
    size=(0.14, 0.76, 0.35),
    cuts=2,
    bevel_width=0.025,
    crown=0.04
)

# Reclined Backrest Frame Shell (tilted back -9 degrees)
back_frame = create_quad_pillow(
    "Chair_Back_Frame",
    location=Vector((0.0, 0.31, 0.545)),
    size=(0.84, 0.14, 0.55),
    cuts=2,
    bevel_width=0.02,
    crown=0.02,
    tilt_x_deg=-9.0
)

# Plush Seat Cushion (fits snug inside armrests and against backrest)
seat_cushion = create_quad_pillow(
    "Chair_Seat_Cushion",
    location=Vector((0.0, -0.05, 0.335)),
    size=(0.56, 0.60, 0.13),
    cuts=3,
    bevel_width=0.02,
    crown=0.08
)

# Upholstered Back Cushion with tufting dimples
back_dimples = [
    (-0.15, -0.06, -0.10, 0.025),
    ( 0.00, -0.06, -0.10, 0.025),
    ( 0.15, -0.06, -0.10, 0.025),
    (-0.15, -0.06,  0.10, 0.025),
    ( 0.00, -0.06,  0.10, 0.025),
    ( 0.15, -0.06,  0.10, 0.025),
]
back_cushion = create_quad_pillow(
    "Chair_Back_Cushion",
    location=Vector((0.0, 0.23, 0.54)),
    size=(0.56, 0.12, 0.47),
    cuts=3,
    bevel_width=0.02,
    crown=0.06,
    dimples=back_dimples,
    tilt_x_deg=-9.0
)

# Tapered Chair Legs (top vertices attached at Z=0.15 to bottom of apron)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.35, -0.30, 0.15)), Vector((-0.38, -0.34, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.35, -0.30, 0.15)), Vector(( 0.38, -0.34, 0.0))),
    ("Chair_Leg_BL", Vector((-0.35,  0.30, 0.15)), Vector((-0.38,  0.34, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.35,  0.30, 0.15)), Vector(( 0.38,  0.34, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_tapered_leg(leg_name, p_top, p_bot)


# ==========================================
# 2. BUILD MATCHING OTTOMAN / FOOTREST
# ==========================================
ottoman_y = -0.75

# Ottoman Base Frame Apron (Z spans 0.15 to 0.27)
ottoman_apron = create_quad_pillow(
    "Ottoman_Base_Apron",
    location=Vector((0.0, ottoman_y, 0.21)),
    size=(0.56, 0.44, 0.12),
    cuts=2,
    bevel_width=0.015,
    crown=0.02
)

# Ottoman Cushion (Z spans 0.27 to 0.40)
ottoman_cushion = create_quad_pillow(
    "Ottoman_Cushion",
    location=Vector((0.0, ottoman_y, 0.335)),
    size=(0.56, 0.44, 0.13),
    cuts=3,
    bevel_width=0.02,
    crown=0.08
)

# Tapered Ottoman Legs (attached cleanly at Z=0.15 to underside of ottoman base)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.23, ottoman_y - 0.16, 0.15)), Vector((-0.26, ottoman_y - 0.19, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.23, ottoman_y - 0.16, 0.15)), Vector(( 0.26, ottoman_y - 0.19, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.23, ottoman_y + 0.16, 0.15)), Vector((-0.26, ottoman_y + 0.19, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.23, ottoman_y + 0.16, 0.15)), Vector(( 0.26, ottoman_y + 0.19, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_pts:
    create_tapered_leg(leg_name, p_top, p_bot)


# ==========================================
# 3. ELEVATED 3/4 CAMERA & THREE-POINT LIGHTING
# ==========================================
cam_data = bpy.data.cameras.new("Elevated_34_Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Elevated_34_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = Vector((1.7, -2.2, 1.4))

target_obj = bpy.data.objects.new("Cam_Target", None)
bpy.context.collection.objects.link(target_obj)
target_obj.location = Vector((0.0, -0.30, 0.38))

track_constraint = cam_obj.constraints.new(type='TRACK_TO')
track_constraint.target = target_obj
track_constraint.track_axis = 'TRACK_NEGATIVE_Z'
track_constraint.up_axis = 'UP_Y'

bpy.context.scene.camera = cam_obj

# Studio Lighting
key_light = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light.energy = 500
key_light.size = 2.5
key_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light)
key_obj.location = Vector((2.2, -1.8, 2.5))
key_obj.rotation_euler = Euler((math.radians(45), math.radians(20), math.radians(30)), 'XYZ')
bpy.context.collection.objects.link(key_obj)

fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 200
fill_light.size = 3.5
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
fill_obj.location = Vector((-2.2, -1.5, 1.8))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-30), math.radians(-40)), 'XYZ')
bpy.context.collection.objects.link(fill_obj)

rim_light = bpy.data.lights.new(name="Rim_Light", type='POINT')
rim_light.energy = 250
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
rim_obj.location = Vector((0.0, 1.6, 2.2))
bpy.context.collection.objects.link(rim_obj)
