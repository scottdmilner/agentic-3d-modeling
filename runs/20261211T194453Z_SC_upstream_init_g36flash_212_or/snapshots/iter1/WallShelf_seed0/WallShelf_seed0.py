import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)


def create_materials():
    # Matte dark black board material
    mat_board = bpy.data.materials.new(name="Mat_DarkBlack_Board")
    mat_board.use_nodes = True
    bsdf_board = mat_board.node_tree.nodes.get("Principled BSDF")
    if bsdf_board:
        bsdf_board.inputs["Base Color"].default_value = (0.008, 0.008, 0.010, 1.0)
        bsdf_board.inputs["Roughness"].default_value = 0.65

    # Rich muted purple-mauve material
    mat_arch = bpy.data.materials.new(name="Mat_MutedPurple_Arch")
    mat_arch.use_nodes = True
    bsdf_arch = mat_arch.node_tree.nodes.get("Principled BSDF")
    if bsdf_arch:
        bsdf_arch.inputs["Base Color"].default_value = (0.22, 0.08, 0.18, 1.0)
        bsdf_arch.inputs["Roughness"].default_value = 0.40

    return mat_board, mat_arch


def create_arch_bracket_mesh(name="ArchBracketMesh"):
    # Create clean arch bracket that sits precisely on top of shelf surface
    M = 32  # Curve resolution
    arch_height = 0.26
    arch_depth = 0.22
    arch_thickness = 0.032
    wall_thickness = 0.028

    # We generate a 2D profile in (Y, Z) and extrude in X
    y_center = 0.0
    outer_r_y = arch_depth / 2.0
    outer_r_z = arch_height

    inner_r_y = outer_r_y - wall_thickness
    inner_r_z = outer_r_z - wall_thickness

    verts = []
    faces = []

    # Outer arch curve (0 to pi)
    outer_pts = []
    inner_pts = []

    for i in range(M + 1):
        t = i / M
        angle = math.pi * t
        # Outer arc
        yo = y_center + outer_r_y * math.cos(angle)
        zo = outer_r_z * math.sin(angle)
        outer_pts.append((yo, zo))

        # Inner arc
        yi = y_center + inner_r_y * math.cos(angle)
        zi = inner_r_z * math.sin(angle)
        inner_pts.append((yi, zi))

    # Profile vertices in 2D (clockwise loop)
    # Outer points from left to right (pi to 0)
    profile_2d = []
    for yo, zo in outer_pts:
        profile_2d.append((yo, max(0.0, zo)))
    # Inner points from right to left (0 to pi)
    for yi, zi in reversed(inner_pts):
        profile_2d.append((yi, max(0.0, zi)))

    N = len(profile_2d)
    w2 = arch_thickness / 2.0

    # Create 3D vertices (-X and +X)
    for yo, zo in profile_2d:
        verts.append((-w2, yo, zo))
    for yo, zo in profile_2d:
        verts.append((+w2, yo, zo))

    # Side faces connecting -X and +X
    for i in range(N):
        i_next = (i + 1) % N
        v1 = i
        v2 = i_next
        v3 = i_next + N
        v4 = i + N
        faces.append([v1, v2, v3, v4])

    # End cap faces (-X face and +X face)
    # Split into convex quad strips for clean N-gon caps
    # Left cap (-X)
    for i in range(M):
        o1 = i
        o2 = i + 1
        i1 = (2 * M + 1) - i
        i2 = (2 * M + 1) - (i + 1)
        faces.append([o1, o2, i2, i1])

    # Right cap (+X)
    for i in range(M):
        o1 = N + i
        o2 = N + i + 1
        i1 = N + (2 * M + 1) - i
        i2 = N + (2 * M + 1) - (i + 1)
        faces.append([o1, i1, i2, o2])

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return mesh


def add_bevel(obj, width=0.002, segments=3):
    bev = obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = width
    bev.segments = segments
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)


def build_wall_shelf():
    clear_scene()
    mat_board, mat_arch = create_materials()

    # Board dimensions
    board_w = 1.15
    board_d = 0.26
    board_h = 0.024

    # 1. Main Horizontal Board
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0.0, 0.0, board_h / 2.0),
        scale=(board_w, board_d, board_h),
    )
    board_obj = bpy.context.active_object
    board_obj.name = "Shelf_Board"
    board_obj.data.materials.append(mat_board)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(board_obj, width=0.0025, segments=3)

    for poly in board_obj.data.polygons:
        poly.use_smooth = True

    # 2. Arch Supports rising from top board surface
    arch_mesh = create_arch_bracket_mesh("Arch_Bracket_Mesh")

    x_offset = 0.36
    z_top_board = board_h

    # Left Arch
    arch_left = bpy.data.objects.new("Arch_Support_Left", arch_mesh)
    arch_left.location = (-x_offset, 0.0, z_top_board)
    arch_left.data.materials.append(mat_arch)
    bpy.context.collection.objects.link(arch_left)
    add_bevel(arch_left, width=0.0015, segments=2)

    # Right Arch
    arch_right = bpy.data.objects.new("Arch_Support_Right", arch_mesh)
    arch_right.location = (x_offset, 0.0, z_top_board)
    arch_right.data.materials.append(mat_arch)
    bpy.context.collection.objects.link(arch_right)
    add_bevel(arch_right, width=0.0015, segments=2)


build_wall_shelf()