import bpy
import bmesh
import math
from mathutils import Vector, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def create_boxy_upholstery(name, location, dimensions, rotation_euler=(0.0, 0.0, 0.0), subcuts=4, crown=0.012, tufting=None):
    """
    Creates a solid, plush upholstered block (armrest, cushion, or backrest).
    Constructs clean, fully solid 3D mesh geometry with rounded edges and soft crowning.
    """
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    # Scale base cube vertices to dimensions
    for v in bm.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    # Subdivide edges for soft curved form and tufting deformation
    if subcuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=subcuts)

    # Apply plush crowning/bulging effect
    if crown > 0:
        for v in bm.verts:
            nx = max(-1.0, min(1.0, v.co.x / (w / 2.0 if w > 0 else 1.0)))
            ny = max(-1.0, min(1.0, v.co.y / (d / 2.0 if d > 0 else 1.0)))
            nz = max(-1.0, min(1.0, v.co.z / (h / 2.0 if h > 0 else 1.0)))

            fx = (1.0 - ny**2) * (1.0 - nz**2) * crown
            fy = (1.0 - nx**2) * (1.0 - nz**2) * crown
            fz = (1.0 - nx**2) * (1.0 - ny**2) * crown * 1.4

            v.co.x += math.copysign(fx, v.co.x) if abs(v.co.x) > 0.001 else 0
            v.co.y += math.copysign(fy, v.co.y) if abs(v.co.y) > 0.001 else 0
            v.co.z += math.copysign(fz, v.co.z) if abs(v.co.z) > 0.001 else 0

    button_positions = []
    if tufting == 'FRONT_GRID':
        # 2 rows x 3 columns grid on front face
        rows = [-h * 0.22, h * 0.22]
        cols = [-w * 0.26, 0.0, w * 0.26]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                button_positions.append(Vector((c, front_y + 0.006, r)))

        for v in bm.verts:
            if v.co.y < 0:
                for bp in button_positions:
                    dist = (Vector((v.co.x, front_y, v.co.z)) - Vector((bp.x, front_y, bp.z))).length
                    if dist < 0.12:
                        pull = 0.018 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.y += pull

    elif tufting == 'TOP_GRID':
        # 2 x 2 grid on top face
        xs = [-w * 0.22, w * 0.22]
        ys = [-d * 0.22, d * 0.22]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                button_positions.append(Vector((px, py, top_z - 0.006)))

        for v in bm.verts:
            if v.co.z > 0:
                for bp in button_positions:
                    dist = (Vector((v.co.x, v.co.y, top_z)) - Vector((bp.x, bp.y, top_z))).length
                    if dist < 0.12:
                        pull = 0.018 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.z -= pull

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    obj.rotation_euler = rotation_euler

    # Smooth bevel for soft edges
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = min(w, d, h) * 0.08
    bevel.segments = 4
    bevel.limit_method = 'NONE'

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1

    # Integrated tufting buttons
    rot_mat = Euler(rotation_euler, 'XYZ').to_matrix().to_4x4()
    for i, bp in enumerate(button_positions):
        btn_mesh = bpy.data.meshes.new(f"{name}_button_{i}")
        btn_obj = bpy.data.objects.new(f"{name}_button_{i}", btn_mesh)
        bpy.context.collection.objects.link(btn_obj)

        bm_b = bmesh.new()
        bmesh.ops.create_uvsphere(bm_b, u_segments=12, v_segments=8, radius=0.012)
        for v in bm_b.verts:
            if tufting == 'FRONT_GRID':
                v.co.y *= 0.4
            else:
                v.co.z *= 0.4
        for f in bm_b.faces:
            f.smooth = True
        bm_b.to_mesh(btn_mesh)
        bm_b.free()

        world_pos = location + (rot_mat @ bp)
        btn_obj.location = world_pos
        btn_obj.rotation_euler = rotation_euler

    return obj


def create_tapered_leg(name, top_pos, bot_pos, r_top=0.024, r_bot=0.014, ferrule_h=0.04):
    """Generates a solid mid-century wooden leg directly joining the base frame to the floor."""
    vec = bot_pos - top_pos
    height = vec.length
    if height < 1e-5:
        return
    dir_norm = vec.normalized()
    mid_pos = (top_pos + bot_pos) / 2.0
    rot_quat = Vector((0, 0, -1)).rotation_difference(dir_norm)

    # Main wooden leg body
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    segments = 16
    z_top = height / 2.0
    z_bot = -height / 2.0

    top_verts = []
    bot_verts = []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        top_verts.append(bm.verts.new(Vector((ca * r_top, sa * r_top, z_top))))
        bot_verts.append(bm.verts.new(Vector((ca * r_bot, sa * r_bot, z_bot))))

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])

    bm.faces.new(reversed(top_verts))
    bm.faces.new(bot_verts)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.location = mid_pos
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat

    # Metal ferrule cap at the leg base
    f_mesh = bpy.data.meshes.new(name + "_ferrule")
    f_obj = bpy.data.objects.new(name + "_ferrule", f_mesh)
    bpy.context.collection.objects.link(f_obj)

    f_mid = bot_pos - dir_norm * (ferrule_h / 2.0)
    r_ferrule_top = r_bot + (r_top - r_bot) * (ferrule_h / height)

    bm_f = bmesh.new()
    fz_top = ferrule_h / 2.0
    fz_bot = -ferrule_h / 2.0
    f_top_v, f_bot_v = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        f_top_v.append(bm_f.verts.new(Vector((ca * r_ferrule_top * 1.02, sa * r_ferrule_top * 1.02, fz_top))))
        f_bot_v.append(bm_f.verts.new(Vector((ca * r_bot * 1.02, sa * r_bot * 1.02, fz_bot))))

    for i in range(segments):
        ni = (i + 1) % segments
        bm_f.faces.new([f_bot_v[i], f_bot_v[ni], f_top_v[ni], f_top_v[i]])

    bm_f.faces.new(reversed(f_top_v))
    bm_f.faces.new(f_bot_v)

    for f in bm_f.faces:
        f.smooth = True

    bm_f.to_mesh(f_mesh)
    bm_f.free()

    f_obj.location = f_mid
    f_obj.rotation_mode = 'QUATERNION'
    f_obj.rotation_quaternion = rot_quat

    # Mounting plate attaching flush to underside frame
    plate_mesh = bpy.data.meshes.new(name + "_plate")
    plate_obj = bpy.data.objects.new(name + "_plate", plate_mesh)
    bpy.context.collection.objects.link(plate_obj)

    bm_p = bmesh.new()
    bmesh.ops.create_cube(bm_p, size=1.0)
    for v in bm_p.verts:
        v.co.x *= r_top * 2.2
        v.co.y *= r_top * 2.2
        v.co.z *= 0.008
    for f in bm_p.faces:
        f.smooth = True
    bm_p.to_mesh(plate_mesh)
    bm_p.free()

    plate_obj.location = top_pos
    plate_obj.rotation_mode = 'QUATERNION'
    plate_obj.rotation_quaternion = rot_quat


# ==============================================================================
# ASSEMBLY: UPHOLSTERED ARMCHAIR & MATCHING OTTOMAN
# ==============================================================================
# Ground level = Z = 0.0
# Base frame bottom / Leg top level = Z = 0.18

# ------------------------------------------------------------------------------
# 1. UPHOLSTERED ARMCHAIR
# ------------------------------------------------------------------------------

# Base Frame Platform (Z: 0.18 to 0.28)
chair_base = create_boxy_upholstery(
    name="Chair_Base_Frame",
    location=Vector((0.0, -0.02, 0.23)),
    dimensions=(0.64, 0.62, 0.10),
    crown=0.005
)

# Left & Right Boxy Armrests (Z: 0.18 to 0.56, connected directly to base sides)
left_arm = create_boxy_upholstery(
    name="Chair_Armrest_Left",
    location=Vector((-0.38, -0.02, 0.37)),
    dimensions=(0.12, 0.68, 0.38),
    crown=0.010
)

right_arm = create_boxy_upholstery(
    name="Chair_Armrest_Right",
    location=Vector((0.38, -0.02, 0.37)),
    dimensions=(0.12, 0.68, 0.38),
    crown=0.010
)

# Thick Seat Cushion (Rests directly on top of base frame at Z=0.28, fits between armrests)
seat_cushion = create_boxy_upholstery(
    name="Chair_Seat_Cushion",
    location=Vector((0.0, -0.05, 0.34)),
    dimensions=(0.63, 0.56, 0.12),
    crown=0.015
)

# Backrest Outer Shell Frame (Tilted -12 degrees back)
back_tilt = (math.radians(-12), 0.0, 0.0)
back_frame = create_boxy_upholstery(
    name="Chair_Back_Frame",
    location=Vector((0.0, 0.26, 0.48)),
    dimensions=(0.76, 0.12, 0.52),
    rotation_euler=back_tilt,
    crown=0.008
)

# Plush Tufted Back Cushion (Rests in front of back frame & on rear seat)
back_cushion = create_boxy_upholstery(
    name="Chair_Back_Cushion",
    location=Vector((0.0, 0.19, 0.51)),
    dimensions=(0.62, 0.12, 0.40),
    rotation_euler=back_tilt,
    crown=0.015,
    tufting='FRONT_GRID'
)

# 4 Tapered Chair Legs (Connect bottom frame at Z=0.18 directly to ground Z=0.0)
chair_leg_points = [
    ("Chair_Leg_FL", Vector((-0.32, -0.28, 0.18)), Vector((-0.36, -0.32, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.32, -0.28, 0.18)), Vector(( 0.36, -0.32, 0.0))),
    ("Chair_Leg_BL", Vector((-0.32,  0.24, 0.18)), Vector((-0.36,  0.28, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.32,  0.24, 0.18)), Vector(( 0.36,  0.28, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_points:
    create_tapered_leg(leg_name, p_top, p_bot)


# ------------------------------------------------------------------------------
# 2. MATCHING OTTOMAN / FOOTREST
# ------------------------------------------------------------------------------

ottoman_y = -0.80

# Ottoman Base Frame (Z: 0.18 to 0.26)
ottoman_base = create_boxy_upholstery(
    name="Ottoman_Base_Frame",
    location=Vector((0.0, ottoman_y, 0.22)),
    dimensions=(0.56, 0.44, 0.08),
    crown=0.005
)

# Ottoman Cushion (Rests flush on top of base frame at Z=0.26 to 0.38)
ottoman_cushion = create_boxy_upholstery(
    name="Ottoman_Cushion",
    location=Vector((0.0, ottoman_y, 0.32)),
    dimensions=(0.56, 0.44, 0.12),
    crown=0.015,
    tufting='TOP_GRID'
)

# 4 Tapered Ottoman Legs (Connect ottoman frame at Z=0.18 directly to ground Z=0.0)
ottoman_leg_points = [
    ("Ottoman_Leg_FL", Vector((-0.23, ottoman_y - 0.17, 0.18)), Vector((-0.26, ottoman_y - 0.20, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.23, ottoman_y - 0.17, 0.18)), Vector(( 0.26, ottoman_y - 0.20, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.23, ottoman_y + 0.17, 0.18)), Vector((-0.26, ottoman_y + 0.20, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.23, ottoman_y + 0.17, 0.18)), Vector(( 0.26, ottoman_y + 0.20, 0.0))),
]
for leg_name, p_top, p_bot in ottoman_leg_points:
    create_tapered_leg(leg_name, p_top, p_bot)
