import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def create_bevelled_box(bm, center, size, rot_z=0.0, bevel_offset=0.0018, segments=2):
    """Creates a rectangular plank/block with specified size, optional rotation, and bevelled edges."""
    sx, sy, sz = size
    cx, cy, cz = center

    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]

    mat_scale = Matrix.Scale(sx, 4, (1, 0, 0)) @ Matrix.Scale(sy, 4, (0, 1, 0)) @ Matrix.Scale(sz, 4, (0, 0, 1))
    mat_rot = Matrix.Rotation(rot_z, 4, "Z")
    mat_trans = Matrix.Translation(Vector((cx, cy, cz)))

    mat = mat_trans @ mat_rot @ mat_scale
    bmesh.ops.transform(bm, matrix=mat, verts=verts)

    edges = list(set(e for v in verts for e in v.link_edges))

    if bevel_offset > 0:
        try:
            bmesh.ops.bevel(
                bm,
                geom=edges,
                offset=bevel_offset,
                segments=segments,
                affect="EDGES",
            )
        except Exception:
            pass


def create_nail_head(bm, center, radius=0.0035, depth=0.002):
    """Creates a small recessed metal fastener head driven into the wood surface."""
    cx, cy, cz = center
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    verts = res["verts"]

    mat_trans = Matrix.Translation(Vector((cx, cy, cz - depth * 0.4)))
    bmesh.ops.transform(bm, matrix=mat_trans, verts=verts)

    top_faces = [f for f in bm.faces if f.normal.z > 0.8 and any(v in verts for v in f.verts)]
    if top_faces:
        try:
            bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.0008, depth=-0.0005)
        except Exception:
            pass


def generate_pallet():
    random.seed(42)

    bm = bmesh.new()

    # Standard Pallet Dimensions (1.2m x 1.0m)
    pallet_w = 1.00  # Width (X)
    pallet_l = 1.20  # Length (Y)

    board_t = 0.022  # Board thickness: 22mm
    block_h = 0.078  # Block height: 78mm
    block_w = 0.145  # Block width: 145mm
    block_l = 0.145  # Block length: 145mm

    # Vertical levels (Z offset from floor)
    z_bottom_board = board_t / 2.0
    z_block = board_t + block_h / 2.0
    z_stringer = board_t + block_h + board_t / 2.0
    z_top_board = board_t + block_h + board_t + board_t / 2.0

    # Grid alignment coordinates along X and Y
    x_outer = (pallet_w - block_w) / 2.0
    x_positions = [-x_outer, 0.0, x_outer]

    y_outer = (pallet_l - block_l) / 2.0
    y_positions = [-y_outer, 0.0, y_outer]

    # 1. Bottom Runner Boards (3 boards running along Y)
    for x in x_positions:
        dx = random.uniform(-0.0005, 0.0005)
        dy = random.uniform(-0.0005, 0.0005)
        rot = random.uniform(-0.0015, 0.0015)

        center = (x + dx, dy, z_bottom_board)
        size = (block_w, pallet_l, board_t)
        create_bevelled_box(bm, center, size, rot_z=rot, bevel_offset=0.0018, segments=2)

        # Nails fastening bottom boards to blocks
        for y in y_positions:
            for offset_y in [-0.035, 0.035]:
                nail_pos = (x + dx, y + offset_y, 0.0005)
                create_nail_head(bm, nail_pos, radius=0.0035, depth=0.0015)

    # 2. Solid Support Blocks (9 feet arranged in 3x3 grid)
    for x in x_positions:
        for y in y_positions:
            dx = random.uniform(-0.0006, 0.0006)
            dy = random.uniform(-0.0006, 0.0006)
            rot = random.uniform(-0.002, 0.002)

            center = (x + dx, y + dy, z_block)
            size = (block_w, block_l, block_h)
            create_bevelled_box(bm, center, size, rot_z=rot, bevel_offset=0.0025, segments=2)

    # 3. Perpendicular Stringer Boards (3 boards running along X)
    for y in y_positions:
        dx = random.uniform(-0.0005, 0.0005)
        dy = random.uniform(-0.0005, 0.0005)
        rot = random.uniform(-0.0015, 0.0015)

        center = (dx, y + dy, z_stringer)
        size = (pallet_w, block_w, board_t)
        create_bevelled_box(bm, center, size, rot_z=rot, bevel_offset=0.0018, segments=2)

    # 4. Top Deck Planks (7 boards running along Y)
    # Standard configuration: wider outer boards, standard inner boards
    top_planks_config = [
        (-0.4275, 0.145),  # Left outer deck board
        (-0.2700, 0.100),  # Inner board 1
        (-0.1350, 0.100),  # Inner board 2
        (0.0000, 0.100),   # Center board
        (0.1350, 0.100),   # Inner board 3
        (0.2700, 0.100),   # Inner board 4
        (0.4275, 0.145),   # Right outer deck board
    ]

    top_surface_z = board_t * 2 + block_h + board_t

    for x_center, width in top_planks_config:
        dx = random.uniform(-0.0006, 0.0006)
        dy = random.uniform(-0.0006, 0.0006)
        rot = random.uniform(-0.0015, 0.0015)

        center = (x_center + dx, dy, z_top_board)
        size = (width, pallet_l, board_t)
        create_bevelled_box(bm, center, size, rot_z=rot, bevel_offset=0.0018, segments=2)

        # Counter-sunk nails driven into top deck boards at each cross junction
        for y_str in y_positions:
            n_off = width * 0.25
            for x_off in [-n_off, n_off]:
                y_nail = y_str + dy + (0.025 if x_off > 0 else -0.025) + random.uniform(-0.003, 0.003)
                nail_pos = (x_center + dx + x_off, y_nail, top_surface_z)
                create_nail_head(bm, nail_pos, radius=0.0035, depth=0.0018)

    # Convert bmesh to object
    mesh = bpy.data.meshes.new("PalletMesh")
    bm.to_mesh(mesh)
    bm.free()

    pallet_obj = bpy.data.objects.new("Wooden_Pallet", mesh)
    bpy.context.collection.objects.link(pallet_obj)

    pallet_obj.select_set(True)
    bpy.context.view_layer.objects.active = pallet_obj

    for poly in mesh.polygons:
        poly.use_smooth = True

    try:
        mod = pallet_obj.modifiers.new(name="SmoothByAngle", type="SMOOTH_BY_ANGLE")
        mod.angle = math.radians(35)
    except Exception:
        pass

    pallet_obj.location = (0, 0, 0)
    return pallet_obj


clear_scene()
generate_pallet()
