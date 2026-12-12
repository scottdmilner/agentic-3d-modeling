import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# Scene Cleanup
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.scene.cursor.location = (0, 0, 0)

# Seed for repeatable natural variation in cargo placement
random.seed(42)

# ---------------------------------------------------------
# Parameters
# ---------------------------------------------------------
NUM_BAYS = 2
BAY_WIDTH = 2.4
RACK_DEPTH = 1.1
RACK_HEIGHT = 4.2
LEVEL_HEIGHTS = [0.4, 1.4, 2.4, 3.4]

# Offset X so entire rack assembly is centered at X = 0
X_ORIGIN_OFFSET = -((NUM_BAYS * BAY_WIDTH) / 2.0)

# ---------------------------------------------------------
# Helper Functions for BMesh Construction
# ---------------------------------------------------------
def add_box(bm, center, size, rot_euler=None):
    """Adds a cuboid into the provided BMesh."""
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    local_verts = [
        Vector((-sx, -sy, -sz)), Vector((sx, -sy, -sz)),
        Vector((sx,  sy, -sz)), Vector((-sx,  sy, -sz)),
        Vector((-sx, -sy,  sz)), Vector((sx, -sy,  sz)),
        Vector((sx,  sy,  sz)), Vector((-sx,  sy,  sz))
    ]
    if rot_euler:
        rot_mat = rot_euler.to_matrix()
        local_verts = [rot_mat @ v for v in local_verts]
    
    world_verts = [bm.verts.new(v + center) for v in local_verts]
    
    faces_indices = [
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0)
    ]
    new_faces = [bm.faces.new([world_verts[i] for i in f]) for f in faces_indices]
    return world_verts, new_faces

def add_cylinder(bm, center, radius, height, num_sides=8, axis='Z'):
    """Adds a basic cylinder into the BMesh."""
    verts_bot = []
    verts_top = []
    half_h = height / 2.0
    for i in range(num_sides):
        angle = 2.0 * math.pi * i / num_sides
        c, s = math.cos(angle), math.sin(angle)
        if axis == 'Z':
            p1 = center + Vector((radius * c, radius * s, -half_h))
            p2 = center + Vector((radius * c, radius * s, half_h))
        elif axis == 'X':
            p1 = center + Vector((-half_h, radius * c, radius * s))
            p2 = center + Vector((half_h, radius * c, radius * s))
        elif axis == 'Y':
            p1 = center + Vector((radius * c, -half_h, radius * s))
            p2 = center + Vector((radius * c, half_h, radius * s))
        verts_bot.append(bm.verts.new(p1))
        verts_top.append(bm.verts.new(p2))

    for i in range(num_sides):
        i_next = (i + 1) % num_sides
        bm.faces.new((verts_bot[i], verts_bot[i_next], verts_top[i_next], verts_top[i]))

    bm.faces.new(verts_bot[::-1])
    bm.faces.new(verts_top)

def create_strut(bm, p1, p2, width=0.035, thick=0.003):
    """Creates an L-channel strut between two 3D points."""
    v = p2 - p1
    length = v.length
    if length < 1e-5:
        return

    z_dir = v.normalized()
    up = Vector((1.0, 0.0, 0.0))
    if abs(z_dir.dot(up)) > 0.9:
        up = Vector((0.0, 1.0, 0.0))

    x_dir = up.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    rot_mat = Matrix((x_dir, y_dir, z_dir)).transposed().to_4x4()

    w, t = width, thick
    profile_2d = [
        (-w/2, -w/2),
        ( w/2, -w/2),
        ( w/2, -w/2 + t),
        (-w/2 + t, -w/2 + t),
        (-w/2 + t,  w/2),
        (-w/2,  w/2)
    ]

    v_start = []
    v_end = []
    for x, y in profile_2d:
        pos1 = p1 + rot_mat @ Vector((x, y, 0.0))
        pos2 = p1 + rot_mat @ Vector((x, y, length))
        v_start.append(bm.verts.new(pos1))
        v_end.append(bm.verts.new(pos2))

    n = len(profile_2d)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new((v_start[i], v_start[i_next], v_end[i_next], v_end[i]))

    bm.faces.new(v_start[::-1])
    bm.faces.new(v_end)

def add_upright_post(bm, origin, height=RACK_HEIGHT, seg_h=0.06, open_towards_positive_y=True):
    """Constructs a perforated hat-channel vertical upright column."""
    num_seg = int(height / seg_h)
    th = 0.004

    outer_2d = [
        (-0.025, 0.065),
        (-0.040, 0.065),
        (-0.040, 0.045),
        (-0.040, 0.015),
        (-0.040, 0.000),
        (-0.012, 0.000),
        ( 0.012, 0.000),
        ( 0.040, 0.000),
        ( 0.040, 0.015),
        ( 0.040, 0.045),
        ( 0.040, 0.065),
        ( 0.025, 0.065),
    ]
    inner_2d = [
        (-0.025, 0.065 - th),
        (-0.040 + th, 0.065 - th),
        (-0.040 + th, 0.045),
        (-0.040 + th, 0.015),
        (-0.040 + th, 0.000 + th),
        (-0.012, 0.000 + th),
        ( 0.012, 0.000 + th),
        ( 0.040 - th, 0.000 + th),
        ( 0.040 - th, 0.015),
        ( 0.040 - th, 0.045),
        ( 0.040 - th, 0.065 - th),
        ( 0.025, 0.065 - th),
    ]

    if not open_towards_positive_y:
        outer_2d = [(pt[0], -pt[1]) for pt in outer_2d]
        inner_2d = [(pt[0], -pt[1]) for pt in inner_2d]

    for s in range(num_seg):
        z0 = s * seg_h
        z1 = z0 + seg_h * 0.2
        z2 = z0 + seg_h * 0.8
        z3 = (s + 1) * seg_h
        z_levels = [z0, z1, z2, z3]

        vo = []
        vi = []
        for z in z_levels:
            lo = [bm.verts.new(origin + Vector((pt[0], pt[1], z))) for pt in outer_2d]
            li = [bm.verts.new(origin + Vector((pt[0], pt[1], z))) for pt in inner_2d]
            vo.append(lo)
            vi.append(li)

        for L in range(3):
            is_hole_layer = (L == 1)
            for i in range(11):
                is_side_left = (i == 2 and is_hole_layer)
                is_front = (i == 5 and is_hole_layer)
                is_side_right = (i == 8 and is_hole_layer)
                is_hole = is_side_left or is_front or is_side_right

                if not is_hole:
                    bm.faces.new((vo[L][i], vo[L][i+1], vo[L+1][i+1], vo[L+1][i]))
                    bm.faces.new((vi[L][i+1], vi[L][i], vi[L+1][i], vi[L+1][i+1]))

            # End lips of profile
            bm.faces.new((vo[L][0], vi[L][0], vi[L+1][0], vo[L+1][0]))
            bm.faces.new((vo[L][11], vo[L+1][11], vi[L+1][11], vi[L][11]))

        # Hole rims
        for i_hole in [2, 5, 8]:
            bm.faces.new((vo[1][i_hole], vo[1][i_hole+1], vi[1][i_hole+1], vi[1][i_hole]))
            bm.faces.new((vo[2][i_hole+1], vo[2][i_hole], vi[2][i_hole], vi[2][i_hole+1]))
            bm.faces.new((vo[1][i_hole], vi[1][i_hole], vi[2][i_hole], vo[2][i_hole]))
            bm.faces.new((vo[1][i_hole+1], vo[2][i_hole+1], vi[2][i_hole+1], vi[1][i_hole+1]))

        # Bottom / top caps of the full post
        if s == 0:
            for i in range(11):
                bm.faces.new((vo[0][i], vi[0][i], vi[0][i+1], vo[0][i+1]))
        if s == num_seg - 1:
            for i in range(11):
                bm.faces.new((vo[3][i+1], vi[3][i+1], vi[3][i], vo[3][i]))

    # Footplate at post base
    plate_y_center = origin.y + (0.0325 if open_towards_positive_y else -0.0325)
    add_box(bm, Vector((origin.x, plate_y_center, -0.006)), Vector((0.13, 0.16, 0.012)))
    for dx in [-0.05, 0.05]:
        for dy in [-0.06, 0.06]:
            add_cylinder(bm, Vector((origin.x + dx, plate_y_center + dy, 0.005)), radius=0.007, height=0.015, num_sides=6, axis='Z')

# ---------------------------------------------------------
# Pallet and Cargo Builder Functions
# ---------------------------------------------------------
def add_pallet(bm, center_pos):
    """Builds a wooden Euro-style pallet."""
    px, py, pz = center_pos.x, center_pos.y, center_pos.z
    # 3 Bottom boards (along Y)
    for bx in [-0.5, 0.0, 0.5]:
        add_box(bm, Vector((px + bx, py, pz + 0.01)), Vector((0.1, 1.0, 0.02)))

    # 9 Solid bearer blocks
    for bx in [-0.5, 0.0, 0.5]:
        for by in [-0.42, 0.0, 0.42]:
            add_box(bm, Vector((px + bx, py + by, pz + 0.07)), Vector((0.1, 0.1, 0.1)))

    # 3 Stringer boards (along X)
    for by in [-0.42, 0.0, 0.42]:
        add_box(bm, Vector((px, py + by, pz + 0.13)), Vector((1.2, 0.1, 0.02)))

    # 7 Top deck slats (along Y)
    for i in range(7):
        bx = -0.52 + i * (1.04 / 6.0)
        add_box(bm, Vector((px + bx, py, pz + 0.15)), Vector((0.1, 1.0, 0.02)))

def add_cargo_boxes(bm, pallet_center):
    """Adds a stacked grid of cardboard boxes with nylon strapping."""
    px, py, pz = pallet_center.x, pallet_center.y, pallet_center.z + 0.16
    box_w, box_d, box_h = 0.36, 0.44, 0.26
    for ix in range(3):
        for iy in range(2):
            for iz in range(3):
                bx = px - 0.37 + ix * 0.37
                by = py - 0.22 + iy * 0.44
                bz = pz + iz * box_h + box_h / 2.0
                ox = (random.random() - 0.5) * 0.012
                oy = (random.random() - 0.5) * 0.012
                add_box(bm, Vector((bx + ox, by + oy, bz)), Vector((box_w - 0.01, box_d - 0.01, box_h - 0.005)))

    # Nylon strapping bands
    for band_x in [px - 0.25, px + 0.25]:
        add_box(bm, Vector((band_x, py, pz + 0.39)), Vector((0.012, 0.92, 0.78)))

def add_cargo_crate(bm, pallet_center):
    """Adds a heavy industrial wooden crate."""
    px, py, pz = pallet_center.x, pallet_center.y, pallet_center.z + 0.16
    crate_size = Vector((1.1, 0.9, 0.75))
    crate_center = Vector((px, py, pz + 0.375))
    add_box(bm, crate_center, crate_size)
    
    # Outer frame reinforcing slats
    w, t = 0.06, 0.015
    for z_off in [-0.375 + w/2, 0.375 - w/2]:
        add_box(bm, crate_center + Vector((0, 0, z_off)), Vector((1.11, 0.91, w)))
    for cx in [-0.55 + w/2, 0.55 - w/2]:
        for cy in [-0.45 + w/2, 0.45 - w/2]:
            add_box(bm, crate_center + Vector((cx, cy, 0)), Vector((w + 0.01, w + 0.01, 0.75)))

# ---------------------------------------------------------
# Main Scene Generation (Master BMesh)
# ---------------------------------------------------------
master_bm = bmesh.new()

# --- 1. Upright Frames & Cross Bracing ---
for i in range(NUM_BAYS + 1):
    x_frame = X_ORIGIN_OFFSET + i * BAY_WIDTH

    # Front & Rear vertical columns
    y_front = -RACK_DEPTH / 2.0
    y_rear  =  RACK_DEPTH / 2.0
    add_upright_post(master_bm, Vector((x_frame, y_front, 0)), height=RACK_HEIGHT, open_towards_positive_y=True)
    add_upright_post(master_bm, Vector((x_frame, y_rear, 0)), height=RACK_HEIGHT, open_towards_positive_y=False)

    # Frame diagonal and horizontal truss bracing
    y_strut_front = y_front + 0.065
    y_strut_rear  = y_rear  - 0.065
    
    # Bottom and top horizontal struts
    create_strut(master_bm, Vector((x_frame, y_strut_front, 0.12)), Vector((x_frame, y_strut_rear, 0.12)))
    create_strut(master_bm, Vector((x_frame, y_strut_front, RACK_HEIGHT - 0.1)), Vector((x_frame, y_strut_rear, RACK_HEIGHT - 0.1)))

    # Diagonal zig-zag bracing
    z_nodes = [0.12, 0.70, 1.30, 1.90, 2.50, 3.10, 3.70, RACK_HEIGHT - 0.1]
    for k in range(len(z_nodes) - 1):
        if k % 2 == 0:
            p1 = Vector((x_frame, y_strut_front, z_nodes[k]))
            p2 = Vector((x_frame, y_strut_rear,  z_nodes[k+1]))
        else:
            p1 = Vector((x_frame, y_strut_rear,  z_nodes[k]))
            p2 = Vector((x_frame, y_strut_front, z_nodes[k+1]))
        create_strut(master_bm, p1, p2, width=0.035, thick=0.003)

        # Joint bolts
        add_cylinder(master_bm, p1, radius=0.007, height=0.015, num_sides=6, axis='X')
        add_cylinder(master_bm, p2, radius=0.007, height=0.015, num_sides=6, axis='X')


# --- 2. Horizontal Load Beams & Wire Decking ---
for b in range(NUM_BAYS):
    x_start = X_ORIGIN_OFFSET + b * BAY_WIDTH + 0.04
    x_end   = X_ORIGIN_OFFSET + (b + 1) * BAY_WIDTH - 0.04
    beam_len = x_end - x_start
    x_center = (x_start + x_end) / 2.0

    for z_lvl in LEVEL_HEIGHTS:
        # Front & Rear horizontal step beams
        add_box(master_bm, Vector((x_center, -RACK_DEPTH / 2.0, z_lvl)), Vector((beam_len, 0.045, 0.09)))
        add_box(master_bm, Vector((x_center,  RACK_DEPTH / 2.0, z_lvl)), Vector((beam_len, 0.045, 0.09)))

        # Step flanges on top inner edges
        add_box(master_bm, Vector((x_center, -RACK_DEPTH / 2.0 + 0.015, z_lvl + 0.035)), Vector((beam_len, 0.02, 0.02)))
        add_box(master_bm, Vector((x_center,  RACK_DEPTH / 2.0 - 0.015, z_lvl + 0.035)), Vector((beam_len, 0.02, 0.02)))

        # End connector brackets wrapping the posts
        for x_bracket in [x_start - 0.005, x_end + 0.005]:
            add_box(master_bm, Vector((x_bracket, -RACK_DEPTH / 2.0, z_lvl)), Vector((0.012, 0.095, 0.16)))
            add_box(master_bm, Vector((x_bracket,  RACK_DEPTH / 2.0, z_lvl)), Vector((0.012, 0.095, 0.16)))
            for z_pin in [-0.05, 0.0, 0.05]:
                add_cylinder(master_bm, Vector((x_bracket, -RACK_DEPTH / 2.0, z_lvl + z_pin)), radius=0.006, height=0.02, num_sides=6, axis='Y')
                add_cylinder(master_bm, Vector((x_bracket,  RACK_DEPTH / 2.0, z_lvl + z_pin)), radius=0.006, height=0.02, num_sides=6, axis='Y')

        # Wire Mesh Decking Assemblies
        z_deck = z_lvl + 0.045
        x_deck_start = x_start + 0.04
        x_deck_end   = x_end - 0.04
        x_deck_width = x_deck_end - x_deck_start

        # Transverse channel support bars
        for s_ratio in [0.25, 0.50, 0.75]:
            xs = x_deck_start + x_deck_width * s_ratio
            add_box(master_bm, Vector((xs, 0.0, z_deck + 0.008)), Vector((0.04, 1.04, 0.016)))

        # Wire Grid (Longitudinal wires)
        num_long_wires = 14
        for w in range(num_long_wires):
            yw = -0.48 + w * (0.96 / (num_long_wires - 1))
            add_box(master_bm, Vector((x_center, yw, z_deck + 0.018)), Vector((x_deck_width, 0.005, 0.005)))

        # Wire Grid (Transverse wires with waterfall edges)
        num_trans_wires = int(x_deck_width / 0.07)
        for w in range(num_trans_wires + 1):
            xw = x_deck_start + w * 0.07
            if xw <= x_deck_end:
                add_box(master_bm, Vector((xw, 0.0, z_deck + 0.023)), Vector((0.005, 1.06, 0.005)))
                add_box(master_bm, Vector((xw, -0.53, z_deck + 0.005)), Vector((0.005, 0.005, 0.035)))
                add_box(master_bm, Vector((xw,  0.53, z_deck + 0.005)), Vector((0.005, 0.005, 0.035)))


# --- 3. Pallets & Stored Cargo Placement ---
cargo_manifest = [
    # Level 0 (Z = 0.4)
    (0, 0, 0.6, 'boxes'), (0, 0, 1.8, 'boxes'),
    (1, 0, 3.0, 'crate'), (1, 0, 4.2, 'crate'),
    # Level 1 (Z = 1.4)
    (0, 1, 0.6, 'boxes'), (0, 1, 1.8, 'crate'),
    (1, 1, 3.6, 'boxes'),
    # Level 2 (Z = 2.4)
    (0, 2, 1.2, 'crate'),
]

for bay_idx, lvl_idx, x_rel, ctype in cargo_manifest:
    x_pos = X_ORIGIN_OFFSET + x_rel
    z_pos = LEVEL_HEIGHTS[lvl_idx] + 0.045
    pallet_loc = Vector((x_pos, 0.0, z_pos))
    
    add_pallet(master_bm, pallet_loc)
    if ctype == 'boxes':
        add_cargo_boxes(master_bm, pallet_loc)
    elif ctype == 'crate':
        add_cargo_crate(master_bm, pallet_loc)


# ---------------------------------------------------------
# Finalize Mesh and Object Creation
# ---------------------------------------------------------
bmesh.ops.remove_doubles(master_bm, verts=master_bm.verts[:], dist=0.0005)
bmesh.ops.recalc_face_normals(master_bm, faces=master_bm.faces[:])

rack_mesh = bpy.data.meshes.new("IndustrialStorageRackMesh")
master_bm.to_mesh(rack_mesh)
master_bm.free()

rack_obj = bpy.data.objects.new("IndustrialStorageRack", rack_mesh)
bpy.context.collection.objects.link(rack_obj)
bpy.context.view_layer.objects.active = rack_obj
rack_obj.select_set(True)
