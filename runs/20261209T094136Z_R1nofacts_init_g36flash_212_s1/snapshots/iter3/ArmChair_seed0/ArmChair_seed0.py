import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def add_tapered_leg(bm, p_top, p_bot, r_top=0.025, r_bot=0.014, ferrule_ratio=0.22, segments=24):
    """Adds a mid-century tapered wooden leg with a brass ferrule cap to the bmesh."""
    vec = p_bot - p_top
    height = vec.length
    if height < 1e-6:
        return
    dir_norm = vec.normalized()

    # Matrix mapping (0,0,-1) to dir_norm
    rot_quat = Vector((0, 0, -1)).rotation_difference(dir_norm)
    rot_mat = rot_quat.to_matrix().to_4x4()

    ferrule_h = height * ferrule_ratio
    wood_h = height - ferrule_h
    r_mid = r_top + (r_bot - r_top) * (wood_h / height)

    # 1. Main Wooden Leg Body
    top_verts_local = []
    mid_verts_local = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca, sa = math.cos(angle), math.sin(angle)
        top_verts_local.append(Vector((ca * r_top, sa * r_top, 0.0)))
        mid_verts_local.append(Vector((ca * r_mid, sa * r_mid, -wood_h)))

    bm_top = [bm.verts.new(p_top + (rot_mat @ v)) for v in top_verts_local]
    bm_mid = [bm.verts.new(p_top + (rot_mat @ v)) for v in mid_verts_local]

    wood_faces = []
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bm_top[i], bm_top[ni], bm_mid[ni], bm_mid[i]])
        wood_faces.append(f)

    # Cap top
    bm.faces.new(reversed(bm_top))

    # 2. Brass Ferrule Cap at Foot
    r_cap_top = r_mid * 1.02
    r_cap_bot = r_bot * 1.08

    cap_top_local = []
    cap_bot_local = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca, sa = math.cos(angle), math.sin(angle)
        cap_top_local.append(Vector((ca * r_cap_top, sa * r_cap_top, -wood_h + 0.002)))
        cap_bot_local.append(Vector((ca * r_cap_bot, sa * r_cap_bot, -height)))

    bm_cap_top = [bm.verts.new(p_top + (rot_mat @ v)) for v in cap_top_local]
    bm_cap_bot = [bm.verts.new(p_top + (rot_mat @ v)) for v in cap_bot_local]

    cap_faces = []
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bm_cap_top[i], bm_cap_top[ni], bm_cap_bot[ni], bm_cap_bot[i]])
        cap_faces.append(f)

    # Cap bottom of ferrule
    bm.faces.new(bm_cap_bot)

    for f in wood_faces + cap_faces:
        f.smooth = True


def add_rounded_box(bm, center, dimensions, bevel_r=0.03, crown_z=0.0, crown_x=0.0, rot_euler=(0, 0, 0)):
    """Creates a rounded/cushioned box frame directly inside the bmesh."""
    w, d, h = dimensions

    bm_temp = bmesh.new()
    bmesh.ops.create_cube(bm_temp, size=1.0)

    for v in bm_temp.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm_temp, edges=list(bm_temp.edges), cuts=4)

    # Crowning deformation
    if crown_z > 0 or crown_x > 0:
        for v in bm_temp.verts:
            nx = max(-1.0, min(1.0, v.co.x / (w / 2.0))) if w > 0 else 0
            ny = max(-1.0, min(1.0, v.co.y / (d / 2.0))) if d > 0 else 0
            nz = max(-1.0, min(1.0, v.co.z / (h / 2.0))) if h > 0 else 0

            if crown_z > 0 and v.co.z > 0:
                v.co.z += crown_z * (1.0 - nx**2) * (1.0 - ny**2)
            if crown_x > 0:
                v.co.x += math.copysign(crown_x * (1.0 - ny**2) * (1.0 - nz**2), v.co.x)

    if bevel_r > 0:
        bmesh.ops.bevel(
            bm_temp,
            geom=list(bm_temp.edges),
            offset=bevel_r,
            segments=2,
            affect='EDGES'
        )

    for f in bm_temp.faces:
        f.smooth = True

    rot_mat = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    trans_mat = Matrix.Translation(center)
    bm_temp.transform(trans_mat @ rot_mat)

    vert_map = {}
    for v in bm_temp.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in bm_temp.faces:
        nf = bm.faces.new([vert_map[v] for v in f.verts])
        nf.smooth = True

    bm_temp.free()


def add_button(bm, center, radius=0.012, tilt_x_deg=0.0, tuft_face='FRONT'):
    """Adds a physical button geometry at tuft locations."""
    bm_btn = bmesh.new()
    bmesh.ops.create_icosphere(bm_btn, subdivisions=2)
    for v in bm_btn.verts:
        v.co *= radius

    if tuft_face == 'FRONT':
        for v in bm_btn.verts:
            v.co.y *= 0.45
    elif tuft_face == 'TOP':
        for v in bm_btn.verts:
            v.co.z *= 0.45

    for f in bm_btn.faces:
        f.smooth = True

    rot_mat = Euler((math.radians(tilt_x_deg), 0, 0), 'XYZ').to_matrix().to_4x4()
    trans_mat = Matrix.Translation(center)
    bm_btn.transform(trans_mat @ rot_mat)

    vert_map = {}
    for v in bm_btn.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in bm_btn.faces:
        nf = bm.faces.new([vert_map[v] for v in f.verts])
        nf.smooth = True

    bm_btn.free()


def add_tufted_cushion(bm, center, dimensions, tuft_face=None, tilt_x_deg=0.0):
    """Creates a plush upholstered cushion with optional button tufting deformation."""
    w, d, h = dimensions

    bm_temp = bmesh.new()
    bmesh.ops.create_cube(bm_temp, size=1.0)
    for v in bm_temp.verts:
        v.co.x *= w / 2.0
        v.co.y *= d / 2.0
        v.co.z *= h / 2.0

    bmesh.ops.subdivide_edges(bm_temp, edges=list(bm_temp.edges), cuts=6)

    button_local_positions = []

    if tuft_face == 'FRONT':
        row_coords = [-h * 0.22, h * 0.22]
        col_coords = [-w * 0.28, 0.0, w * 0.28]
        front_y = -d / 2.0
        for r in row_coords:
            for c in col_coords:
                button_local_positions.append(Vector((c, front_y + 0.012, r)))

        for v in bm_temp.verts:
            if v.co.y < front_y + d * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.z - bp.z)**2
                    if dist_sq < (0.13)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.025 * math.cos((dist / 0.13) * (math.pi / 2.0))
                        v.co.y += pull

    elif tuft_face == 'TOP':
        row_coords = [-d * 0.22, d * 0.22]
        col_coords = [-w * 0.25, w * 0.25]
        top_z = h / 2.0
        for r in row_coords:
            for c in col_coords:
                button_local_positions.append(Vector((c, r, top_z - 0.012)))

        for v in bm_temp.verts:
            if v.co.z > top_z - h * 0.4:
                for bp in button_local_positions:
                    dist_sq = (v.co.x - bp.x)**2 + (v.co.y - bp.y)**2
                    if dist_sq < (0.13)**2:
                        dist = math.sqrt(dist_sq)
                        pull = 0.025 * math.cos((dist / 0.13) * (math.pi / 2.0))
                        v.co.z -= pull

    # Cushion crowning inflation
    for v in bm_temp.verts:
        nx = max(-1.0, min(1.0, v.co.x / (w / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (d / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (h / 2.0)))

        fz = (1.0 - nx**2) * (1.0 - ny**2) * 0.018
        fy = (1.0 - nx**2) * (1.0 - nz**2) * 0.014
        fx = (1.0 - ny**2) * (1.0 - nz**2) * 0.014

        v.co.z += math.copysign(fz, v.co.z)
        v.co.y += math.copysign(fy, v.co.y)
        v.co.x += math.copysign(fx, v.co.x)

    for f in bm_temp.faces:
        f.smooth = True

    rot_euler = (math.radians(tilt_x_deg), 0, 0)
    rot_mat = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    trans_mat = Matrix.Translation(center)
    transform = trans_mat @ rot_mat

    bm_temp.transform(transform)

    vert_map = {}
    for v in bm_temp.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in bm_temp.faces:
        nf = bm.faces.new([vert_map[v] for v in f.verts])
        nf.smooth = True

    bm_temp.free()

    # Add physical buttons
    for bp in button_local_positions:
        btn_world = transform @ bp
        add_button(bm, btn_world, radius=0.012, tilt_x_deg=tilt_x_deg, tuft_face=tuft_face)


def add_piping(bm, center, width, depth, corner_r=0.04, pipe_r=0.007, segments_corner=6, circle_sides=8, tilt_x_deg=0.0):
    """Creates a piping trim loop directly inside the bmesh."""
    hw = width / 2.0 - corner_r
    hd = depth / 2.0 - corner_r

    corner_centers = [(hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)]
    angles = [(0, math.pi / 2), (math.pi / 2, math.pi), (math.pi, 3 * math.pi / 2), (3 * math.pi / 2, 2 * math.pi)]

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
    bm_pipe = bmesh.new()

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
            v = bm_pipe.verts.new(pt + v_offset)
            ring.append(v)
        ring_verts_all.append(ring)

    for i in range(num_pts):
        ni = (i + 1) % num_pts
        r1 = ring_verts_all[i]
        r2 = ring_verts_all[ni]
        for c in range(circle_sides):
            nc = (c + 1) % circle_sides
            bm_pipe.faces.new([r1[c], r2[c], r2[nc], r1[nc]])

    for f in bm_pipe.faces:
        f.smooth = True

    rot_mat = Euler((math.radians(tilt_x_deg), 0, 0), 'XYZ').to_matrix().to_4x4()
    trans_mat = Matrix.Translation(center)
    bm_pipe.transform(trans_mat @ rot_mat)

    vert_map = {}
    for v in bm_pipe.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in bm_pipe.faces:
        nf = bm.faces.new([vert_map[v] for v in f.verts])
        nf.smooth = True

    bm_pipe.free()


# ==============================================================================
# 1. GENERATE UPHOLSTERED ARMCHAIR ASSEMBLY
# ==============================================================================
bm_armchair = bmesh.new()

# Seat Base Platform (Z: 0.18 to 0.28)
add_rounded_box(bm_armchair, center=Vector((0.0, -0.02, 0.23)), dimensions=(0.72, 0.68, 0.10), bevel_r=0.02)

# Tapered Legs (From underside of seat base frame Z=0.18 down to floor Z=0.0)
chair_leg_pts = [
    (Vector((-0.30, -0.30, 0.18)), Vector((-0.35, -0.35, 0.0))),
    (Vector(( 0.30, -0.30, 0.18)), Vector(( 0.35, -0.35, 0.0))),
    (Vector((-0.30,  0.26, 0.18)), Vector((-0.35,  0.31, 0.0))),
    (Vector(( 0.30,  0.26, 0.18)), Vector(( 0.35,  0.31, 0.0))),
]
for p_top, p_bot in chair_leg_pts:
    add_tapered_leg(bm_armchair, p_top, p_bot, r_top=0.025, r_bot=0.014)

# Thick Boxy Armrests (Flanking left and right sides)
add_rounded_box(bm_armchair, center=Vector((-0.41, -0.02, 0.44)), dimensions=(0.14, 0.72, 0.42), bevel_r=0.03, crown_z=0.02, crown_x=-0.01)
add_rounded_box(bm_armchair, center=Vector(( 0.41, -0.02, 0.44)), dimensions=(0.14, 0.72, 0.42), bevel_r=0.03, crown_z=0.02, crown_x=0.01)

# Seat Cushion (Resting snugly on top of seat base platform between armrests)
add_tufted_cushion(bm_armchair, center=Vector((0.0, -0.04, 0.34)), dimensions=(0.66, 0.62, 0.14))
add_piping(bm_armchair, center=Vector((0.0, -0.04, 0.405)), width=0.65, depth=0.61)
add_piping(bm_armchair, center=Vector((0.0, -0.04, 0.275)), width=0.65, depth=0.61)

# Reclined Backrest Frame (Rear structure behind seat cushion)
add_rounded_box(bm_armchair, center=Vector((0.0, 0.29, 0.58)), dimensions=(0.66, 0.12, 0.52), bevel_r=0.02, rot_euler=(-math.radians(12), 0, 0))

# Reclined Back Cushion (Resting on seat cushion and back frame, tufted front)
add_tufted_cushion(bm_armchair, center=Vector((0.0, 0.22, 0.57)), dimensions=(0.64, 0.14, 0.48), tuft_face='FRONT', tilt_x_deg=-12)

# Build Armchair Mesh Object
armchair_mesh = bpy.data.meshes.new("Armchair_Mesh")
bm_armchair.to_mesh(armchair_mesh)
bm_armchair.free()

armchair_obj = bpy.data.objects.new("Armchair", armchair_mesh)
bpy.context.collection.objects.link(armchair_obj)


# ==============================================================================
# 2. GENERATE MATCHING FOOTREST / OTTOMAN ASSEMBLY
# ==============================================================================
bm_ottoman = bmesh.new()

ottoman_y = -0.85

# Ottoman Base Frame (Z: 0.18 to 0.26)
add_rounded_box(bm_ottoman, center=Vector((0.0, ottoman_y, 0.22)), dimensions=(0.58, 0.48, 0.08), bevel_r=0.02)

# Ottoman Tapered Legs (From underside of base frame Z=0.18 down to floor Z=0.0)
ottoman_leg_pts = [
    (Vector((-0.24, ottoman_y - 0.19, 0.18)), Vector((-0.28, ottoman_y - 0.23, 0.0))),
    (Vector(( 0.24, ottoman_y - 0.19, 0.18)), Vector(( 0.28, ottoman_y - 0.23, 0.0))),
    (Vector((-0.24, ottoman_y + 0.19, 0.18)), Vector((-0.28, ottoman_y + 0.23, 0.0))),
    (Vector(( 0.24, ottoman_y + 0.19, 0.18)), Vector(( 0.28, ottoman_y + 0.23, 0.0))),
]
for p_top, p_bot in ottoman_leg_pts:
    add_tapered_leg(bm_ottoman, p_top, p_bot, r_top=0.023, r_bot=0.013)

# Ottoman Tufted Cushion (Resting flat on ottoman base frame)
add_tufted_cushion(bm_ottoman, center=Vector((0.0, ottoman_y, 0.32)), dimensions=(0.60, 0.50, 0.14), tuft_face='TOP')
add_piping(bm_ottoman, center=Vector((0.0, ottoman_y, 0.385)), width=0.59, depth=0.49)

# Build Ottoman Mesh Object
ottoman_mesh = bpy.data.meshes.new("Ottoman_Mesh")
bm_ottoman.to_mesh(ottoman_mesh)
bm_ottoman.free()

ottoman_obj = bpy.data.objects.new("Ottoman", ottoman_mesh)
bpy.context.collection.objects.link(ottoman_obj)