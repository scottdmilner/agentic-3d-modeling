import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def create_tapered_cylinder_quads(bm, r_top, r_bot, height, N=4, K=4):
    """Procedurally generates a 100% quad-topology tapered cylinder with quad-grid caps."""
    grid_layers = []

    for k in range(K + 1):
        t = k / K  # 0 at bottom, 1 at top
        z = -height / 2.0 + t * height
        r = r_bot + (r_top - r_bot) * t

        layer = []
        for i in range(N + 1):
            row = []
            u = -1.0 + 2.0 * i / N
            for j in range(N + 1):
                v = -1.0 + 2.0 * j / N

                # Smooth mapping from square [-1,1]^2 to unit circle
                x_c = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
                y_c = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))

                vert = bm.verts.new(Vector((x_c * r, y_c * r, z)))
                row.append(vert)
            layer.append(row)
        grid_layers.append(layer)

    bm.verts.ensure_lookup_table()

    # 1. Bottom Cap (k = 0) - Quad Grid facing down
    for i in range(N):
        for j in range(N):
            bm.faces.new([
                grid_layers[0][i][j],
                grid_layers[0][i][j + 1],
                grid_layers[0][i + 1][j + 1],
                grid_layers[0][i + 1][j]
            ])

    # 2. Top Cap (k = K) - Quad Grid facing up
    for i in range(N):
        for j in range(N):
            bm.faces.new([
                grid_layers[K][i][j],
                grid_layers[K][i + 1][j],
                grid_layers[K][i + 1][j + 1],
                grid_layers[K][i][j + 1]
            ])

    # 3. Side faces connecting layer k and k+1
    for k in range(K):
        L1 = grid_layers[k]
        L2 = grid_layers[k + 1]

        # Bottom edge (j = 0)
        for i in range(N):
            bm.faces.new([L1[i][0], L1[i + 1][0], L2[i + 1][0], L2[i][0]])

        # Right edge (i = N)
        for j in range(N):
            bm.faces.new([L1[N][j], L1[N][j + 1], L2[N][j + 1], L2[N][j]])

        # Top edge (j = N)
        for i in range(N):
            bm.faces.new([L1[i + 1][N], L1[i][N], L2[i][N], L2[i + 1][N]])

        # Left edge (i = 0)
        for j in range(N):
            bm.faces.new([L1[0][j + 1], L1[0][j], L2[0][j], L2[0][j + 1]])

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True


def create_leg_between_points(name, p_top, p_bot, r_top=0.026, r_bot=0.015, cap_ratio=0.25):
    """Creates a sleek tapered mid-century chair leg with clean quad topology and brass ferrule."""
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
    create_tapered_cylinder_quads(bm, r_top, r_bot, height, N=4, K=4)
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
    create_tapered_cylinder_quads(bm_cap, cap_r_top, r_bot * 1.02, cap_h, N=4, K=2)
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()

    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = rot_quat

    return obj, cap_obj


def create_armrest(name, location, dimensions):
    """Creates a boxy upholstered armrest directly attached to base frame."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=3)

    for v in bm.verts:
        # Cushion bulge and soft top crowning
        if v.co.z > 0:
            ny = v.co.y / (d / 2.0)
            nx = v.co.x / (w / 2.0)
            v.co.z += 0.018 * (1.0 - ny**2) * (1.0 - nx**2)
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
    """Creates a plush upholstered cushion with tufting and quad topology."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h

    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=5)

    button_local_positions = []

    if tuft_face == 'FRONT':
        rows = [-h * 0.22, h * 0.22]
        cols = [-w * 0.25, 0.0, w * 0.25]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                button_local_positions.append(Vector((c, front_y + 0.015, r)))

        for v in bm.verts:
            if v.co.y < 0:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.10)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.022 * math.cos((dist / 0.10) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        xs = [-w * 0.22, w * 0.22]
        ys = [-d * 0.20, d * 0.20]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                button_local_positions.append(Vector((px, py, top_z - 0.015)))

        for v in bm.verts:
            if v.co.z > 0:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.10)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.022 * math.cos((dist / 0.10) * (math.pi / 2.0))
                        v.co.z -= pull

    # Plush cushion crowning deform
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

    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    # Fabric tufting buttons
    rad = math.radians(tilt_x_deg)
    rot_mat = Matrix.Rotation(rad, 4, 'X')

    for i, bp in enumerate(button_local_positions):
        b_mesh = bpy.data.meshes.new(f"{name}_btn_{i}")
        b_obj = bpy.data.objects.new(f"{name}_btn_{i}", b_mesh)
        bpy.context.collection.objects.link(b_obj)

        bm_b = bmesh.new()
        bmesh.ops.create_cube(bm_b, size=0.02)
        bmesh.ops.subdivide_edges(bm_b, edges=list(bm_b.edges), cuts=2)
        for v in bm_b.verts:
            v.co.normalize()
            v.co *= 0.010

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


def create_piping_border(name, location, width, depth, z_offset=0.0, corner_r=0.03, pipe_r=0.005):
    """Creates tubular piping trim along cushion edges."""
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = pipe_r
    curve_data.bevel_resolution = 3

    spline_poly = curve_data.splines.new('POLY')
    spline_poly.use_cyclic_u = True

    hw = width / 2.0 - corner_r
    hd = depth / 2.0 - corner_r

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
    """Creates a base support frame connecting seat and legs."""
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.015
    bevel.segments = 3

    return obj


# ==========================================
# 1. BUILD UNIFIED ARMCHAIR ASSEMBLY
# ==========================================

# Seat Base Frame (Z from 0.18 to 0.26)
chair_base = create_base_frame("Chair_Base_Frame", Vector((0.0, 0.0, 0.22)), (0.64, 0.68, 0.08))

# Attached Armrests (Sandwiching base frame from Z 0.18 to 0.54)
left_arm = create_armrest("Chair_Armrest_Left", Vector((-0.32, 0.0, 0.36)), (0.10, 0.68, 0.36))
right_arm = create_armrest("Chair_Armrest_Right", Vector((0.32, 0.0, 0.36)), (0.10, 0.68, 0.36))

# Reclined Backrest Frame (Attached to rear base frame)
back_frame = create_base_frame("Chair_Back_Frame", Vector((0.0, 0.28, 0.48)), (0.54, 0.08, 0.46))
back_frame.rotation_euler.x = -math.radians(12)

# Cushions Sitting Directly on Frames
seat_cushion = create_upholstered_cushion("Chair_Seat_Cushion", Vector((0.0, -0.02, 0.32)), (0.54, 0.58, 0.12))
back_cushion = create_upholstered_cushion("Chair_Back_Cushion", Vector((0.0, 0.22, 0.48)), (0.52, 0.10, 0.42), tuft_face='FRONT', tilt_x_deg=-12)

# Seat Cushion Piping Trim
seat_pipe_top = create_piping_border("Chair_Seat_Pipe_Top", Vector((0.0, -0.02, 0.38)), 0.54, 0.58)
seat_pipe_bot = create_piping_border("Chair_Seat_Pipe_Bot", Vector((0.0, -0.02, 0.26)), 0.54, 0.58)

# Armchair Tapered Legs (Connecting base frame bottom Z=0.18 directly to ground Z=0.0)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.27, -0.28, 0.18)), Vector((-0.32, -0.33, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.27, -0.28, 0.18)), Vector(( 0.32, -0.33, 0.0))),
    ("Chair_Leg_BL", Vector((-0.27,  0.28, 0.18)), Vector((-0.32,  0.33, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.27,  0.28, 0.18)), Vector(( 0.32,  0.33, 0.0))),
]
for leg_name, p_top, p_bot in chair_leg_pts:
    create_leg_between_points(leg_name, p_top, p_bot)


# ==========================================
# 2. BUILD MATCHING FOOTREST / OTTOMAN
# ==========================================

ottoman_y = -0.80

# Ottoman Base Frame (Z from 0.18 to 0.26)
ottoman_base = create_base_frame("Ottoman_Base_Frame", Vector((0.0, ottoman_y, 0.22)), (0.52, 0.42, 0.08))

# Ottoman Cushion (Rests flat on base frame)
ottoman_cushion = create_upholstered_cushion("Ottoman_Cushion", Vector((0.0, ottoman_y, 0.32)), (0.52, 0.42, 0.12), tuft_face='TOP')

# Ottoman Piping Trim
ottoman_pipe_top = create_piping_border("Ottoman_Pipe_Top", Vector((0.0, ottoman_y, 0.38)), 0.52, 0.42)
ottoman_pipe_bot = create_piping_border("Ottoman_Pipe_Bot", Vector((0.0, ottoman_y, 0.26)), 0.52, 0.42)

# Ottoman Legs (Connecting base frame bottom Z=0.18 to ground Z=0.0)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.22, ottoman_y - 0.16, 0.18)), Vector((-0.26, ottoman_y - 0.19, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.22, ottoman_y - 0.16, 0.18)), Vector(( 0.26, ottoman_y - 0.19, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.22, ottoman_y + 0.16, 0.18)), Vector((-0.26, ottoman_y + 0.19, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.22, ottoman_y + 0.16, 0.18)), Vector(( 0.26, ottoman_y + 0.19, 0.0))),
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
cam_obj.location = Vector((1.7, -2.2, 1.5))

target_obj = bpy.data.objects.new("Cam_Target", None)
bpy.context.collection.objects.link(target_obj)
target_obj.location = Vector((0.0, -0.30, 0.32))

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

# Fill Light
fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 180
fill_light.size = 3.0
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
fill_obj.location = Vector((-2.2, -1.5, 1.8))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-30), math.radians(-40)), 'XYZ')
bpy.context.collection.objects.link(fill_obj)

# Rim Light
rim_light = bpy.data.lights.new(name="Rim_Light", type='POINT')
rim_light.energy = 220
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
rim_obj.location = Vector((0.0, 1.8, 2.2))
bpy.context.collection.objects.link(rim_obj)
