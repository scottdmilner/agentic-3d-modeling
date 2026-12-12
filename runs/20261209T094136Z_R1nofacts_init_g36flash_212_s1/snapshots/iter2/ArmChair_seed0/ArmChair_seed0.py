import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def create_tapered_cylinder(bm, r_top, r_bot, height, segments=24):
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
    """Creates a sleek tapered mid-century chair leg with a brass ferrule cap at the base."""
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
    create_tapered_cylinder(bm, r_top, r_bot, height, segments=24)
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
    cap_r_bot = r_bot * 1.08

    cap_mesh = bpy.data.meshes.new(name + "_ferrule")
    cap_obj = bpy.data.objects.new(name + "_ferrule", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)

    bm_cap = bmesh.new()
    create_tapered_cylinder(bm_cap, cap_r_top, cap_r_bot, cap_h, segments=24)
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()

    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = rot_quat

    return obj, cap_obj


def create_armrest(name, location, dimensions):
    """Creates a boxy, thick upholstered armrest with soft rounded edges and upper crown."""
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

    # Soft top cushioning bulge
    for v in bm.verts:
        if v.co.z > h * 0.1:
            ny = v.co.y / (d / 2.0)
            nx = v.co.x / (w / 2.0)
            v.co.z += 0.018 * (1.0 - ny**2) * (1.0 - nx**2)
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
    """Creates a thick plush upholstered cushion with optional button tufting deformation."""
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
        rows = [-h * 0.24, h * 0.24]
        cols = [-w * 0.28, 0.0, w * 0.28]
        front_y = -d / 2.0
        for r in rows:
            for c in cols:
                button_local_positions.append(Vector((c, front_y + 0.015, r)))

        for v in bm.verts:
            if v.co.y < front_y + d * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.12)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.026 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        xs = [-w * 0.25, w * 0.25]
        ys = [-d * 0.24, d * 0.24]
        top_z = h / 2.0
        for px in xs:
            for py in ys:
                button_local_positions.append(Vector((px, py, top_z - 0.015)))

        for v in bm.verts:
            if v.co.z > top_z - h * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.12)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.026 * math.cos((dist / 0.12) * (math.pi / 2.0))
                        v.co.z -= pull

    # Cushion crowning inflation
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

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2

    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    # Physical button geometry
    rad = math.radians(tilt_x_deg)
    rot_mat = Matrix.Rotation(rad, 4, 'X')
    button_objs = []

    for i, bp in enumerate(button_local_positions):
        b_mesh = bpy.data.meshes.new(f"{name}_btn_{i}")
        b_obj = bpy.data.objects.new(f"{name}_btn_{i}", b_mesh)
        bpy.context.collection.objects.link(b_obj)

        bm_b = bmesh.new()
        bmesh.ops.create_cube(bm_b, size=0.022)
        bmesh.ops.subdivide_edges(bm_b, edges=list(bm_b.edges), cuts=2)
        for v in bm_b.verts:
            v.co.normalize()
            v.co *= 0.012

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
        button_objs.append(b_obj)

    return obj, button_objs


def create_piping_mesh(name, location, width, depth, corner_r=0.04, pipe_r=0.007, segments_corner=6, circle_sides=8, tilt_x_deg=0.0):
    """Creates a solid 3D mesh tube loop for upholstered piping border."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location

    hw = width / 2.0 - corner_r
    hd = depth / 2.0 - corner_r

    corner_centers = [(hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)]
    angles = [(0, math.pi/2), (math.pi/2, math.pi), (math.pi, 3*math.pi/2), (3*math.pi/2, 2*math.pi)]

    path_pts = []
    path_tangents = []

    for (cx, cy), (a1, a2) in zip(corner_centers, angles):
        for i in range(segments_corner):
            a = a1 + (a2 - a1) * (i / segments_corner)
            px = cx + math.cos(a) * corner_r
            py = cy + math.sin(a) * corner_r
            path_pts.append(Vector((px, py, 0.0)))
            tx = -math.sin(a)
            ty = math.cos(a)
            path_tangents.append(Vector((tx, ty, 0.0)).normalized())

    num_pts = len(path_pts)
    bm = bmesh.new()

    ring_verts_all = []
    up_vec = Vector((0, 0, 1))

    for i in range(num_pts):
        pt = path_pts[i]
        tangent = path_tangents[i]
        normal = tangent.cross(up_vec).normalized()

        ring = []
        for c in range(circle_sides):
            ca = 2.0 * math.pi * c / circle_sides
            v_offset = normal * (math.cos(ca) * pipe_r) + up_vec * (math.sin(ca) * pipe_r)
            v = bm.verts.new(pt + v_offset)
            ring.append(v)
        ring_verts_all.append(ring)

    for i in range(num_pts):
        ni = (i + 1) % num_pts
        r1 = ring_verts_all[i]
        r2 = ring_verts_all[ni]
        for c in range(circle_sides):
            nc = (c + 1) % circle_sides
            bm.faces.new([r1[c], r2[c], r2[nc], r1[nc]])

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)

    return obj


def create_base_frame(name, location, dimensions):
    """Creates a solid boxy upholstered seat/base frame."""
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

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.02
    bevel.segments = 3

    return obj


def join_objects_to_single_mesh(target_name, objects_list):
    """Evaluates modifiers and safely merges component objects into a single solid mesh object."""
    valid_objs = [o for o in objects_list if o is not None and o.name in bpy.data.objects]
    if not valid_objs:
        return None

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    bm_main = bmesh.new()

    for obj in valid_objs:
        eval_obj = obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()

        temp_mesh = bpy.data.meshes.new("temp_merge")
        temp_bm = bmesh.new()
        temp_bm.from_mesh(eval_mesh)
        temp_bm.transform(obj.matrix_world)
        temp_bm.to_mesh(temp_mesh)
        temp_bm.free()

        bm_main.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)
        eval_obj.to_mesh_clear()

    final_mesh = bpy.data.meshes.new(target_name)
    bm_main.to_mesh(final_mesh)
    bm_main.free()

    final_obj = bpy.data.objects.new(target_name, final_mesh)
    bpy.context.collection.objects.link(final_obj)

    # Remove component objects from scene
    for obj in valid_objs:
        bpy.data.objects.remove(obj, do_unlink=True)

    return final_obj


# ==========================================
# 1. BUILD UPHOLSTERED ARMCHAIR ASSEMBLY
# ==========================================

# Base Frame Platform (Solid seat box beneath cushion)
chair_base = create_base_frame("Chair_Base_Frame", Vector((0.0, -0.02, 0.21)), (0.72, 0.70, 0.14))

# Thick Boxy Armrests (Flush against sides of frame and cushion)
left_arm = create_armrest("Chair_Armrest_Left", Vector((-0.37, -0.02, 0.42)), (0.16, 0.74, 0.44))
right_arm = create_armrest("Chair_Armrest_Right", Vector((0.37, -0.02, 0.42)), (0.16, 0.74, 0.44))

# Backrest Frame (Solid reclined back structure mounted to rear)
back_frame = create_base_frame("Chair_Back_Frame", Vector((0.0, 0.31, 0.54)), (0.60, 0.14, 0.54))
back_frame.rotation_euler.x = -math.radians(10)

# Upholstered Cushions (Resting snugly on seat and backrest frame)
seat_cushion, seat_btns = create_upholstered_cushion("Chair_Seat_Cushion", Vector((0.0, -0.04, 0.35)), (0.58, 0.62, 0.14))
back_cushion, back_cushion_btns = create_upholstered_cushion("Chair_Back_Cushion", Vector((0.0, 0.24, 0.55)), (0.58, 0.12, 0.48), tuft_face='FRONT', tilt_x_deg=-10)

# Piping Trim along Seat Cushion Top & Bottom edges
seat_pipe_top = create_piping_mesh("Chair_Seat_Pipe_Top", Vector((0.0, -0.04, 0.415)), 0.57, 0.61)
seat_pipe_bot = create_piping_mesh("Chair_Seat_Pipe_Bot", Vector((0.0, -0.04, 0.285)), 0.57, 0.61)

# Tapered Legs (Anchored directly to underside corners of seat base frame at Z = 0.14 down to floor Z = 0.0)
chair_leg_pts = [
    ("Chair_Leg_FL", Vector((-0.31, -0.30, 0.14)), Vector((-0.36, -0.35, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.31, -0.30, 0.14)), Vector(( 0.36, -0.35, 0.0))),
    ("Chair_Leg_BL", Vector((-0.31,  0.28, 0.14)), Vector((-0.36,  0.33, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.31,  0.28, 0.14)), Vector(( 0.36,  0.33, 0.0))),
]
chair_legs = [create_leg_between_points(l_name, p_top, p_bot) for l_name, p_top, p_bot in chair_leg_pts]

armchair_components = [
    chair_base, left_arm, right_arm, back_frame,
    seat_cushion, back_cushion,
    seat_pipe_top, seat_pipe_bot
]
armchair_components.extend(seat_btns)
armchair_components.extend(back_cushion_btns)
for leg_obj, cap_obj in chair_legs:
    if leg_obj: armchair_components.append(leg_obj)
    if cap_obj: armchair_components.append(cap_obj)

# Merge armchair into a single unified mesh object
armchair_obj = join_objects_to_single_mesh("Armchair", armchair_components)


# ==========================================
# 2. BUILD MATCHING FOOTREST / OTTOMAN
# ==========================================

ottoman_y = -0.80

# Ottoman Solid Base Frame (Bottom at Z = 0.12)
ottoman_base = create_base_frame("Ottoman_Base_Frame", Vector((0.0, ottoman_y, 0.18)), (0.56, 0.46, 0.12))

# Cushion (Resting flat on base frame top at Z = 0.24)
ottoman_cushion, ottoman_cushion_btns = create_upholstered_cushion("Ottoman_Cushion", Vector((0.0, ottoman_y, 0.30)), (0.58, 0.48, 0.12), tuft_face='TOP')

# Ottoman Piping Rim
ottoman_pipe = create_piping_mesh("Ottoman_Pipe_Top", Vector((0.0, ottoman_y, 0.355)), 0.57, 0.47)

# Ottoman Tapered Legs (Anchored directly to base frame corners at Z = 0.12 down to floor Z = 0.0)
ottoman_leg_pts = [
    ("Ottoman_Leg_FL", Vector((-0.23, ottoman_y - 0.18, 0.12)), Vector((-0.27, ottoman_y - 0.22, 0.0))),
    ("Ottoman_Leg_FR", Vector(( 0.23, ottoman_y - 0.18, 0.12)), Vector(( 0.27, ottoman_y - 0.22, 0.0))),
    ("Ottoman_Leg_BL", Vector((-0.23, ottoman_y + 0.18, 0.12)), Vector((-0.27, ottoman_y + 0.22, 0.0))),
    ("Ottoman_Leg_BR", Vector(( 0.23, ottoman_y + 0.18, 0.12)), Vector(( 0.27, ottoman_y + 0.22, 0.0))),
]
ottoman_legs = [create_leg_between_points(l_name, p_top, p_bot) for l_name, p_top, p_bot in ottoman_leg_pts]

ottoman_components = [
    ottoman_base, ottoman_cushion, ottoman_pipe
]
ottoman_components.extend(ottoman_cushion_btns)
for leg_obj, cap_obj in ottoman_legs:
    if leg_obj: ottoman_components.append(leg_obj)
    if cap_obj: ottoman_components.append(cap_obj)

# Merge ottoman into a single unified mesh object
ottoman_obj = join_objects_to_single_mesh("Ottoman", ottoman_components)
