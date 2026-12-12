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
    # Deep matte dark black board material
    mat_board = bpy.data.materials.new(name="Mat_DarkBlack_Board")
    mat_board.use_nodes = True
    bsdf_board = mat_board.node_tree.nodes.get("Principled BSDF")
    if bsdf_board:
        # Linear RGB for true dark black surface
        bsdf_board.inputs["Base Color"].default_value = (0.005, 0.005, 0.006, 1.0)
        bsdf_board.inputs["Roughness"].default_value = 0.5
        if "Specular IOR Level" in bsdf_board.inputs:
            bsdf_board.inputs["Specular IOR Level"].default_value = 0.2

    # Elegant muted purple-mauve material
    mat_arch = bpy.data.materials.new(name="Mat_MutedPurple_Arch")
    mat_arch.use_nodes = True
    bsdf_arch = mat_arch.node_tree.nodes.get("Principled BSDF")
    if bsdf_arch:
        # Linear RGB for rich muted mauve / purple
        bsdf_arch.inputs["Base Color"].default_value = (0.12, 0.035, 0.08, 1.0)
        bsdf_arch.inputs["Roughness"].default_value = 0.35
        if "Specular IOR Level" in bsdf_arch.inputs:
            bsdf_arch.inputs["Specular IOR Level"].default_value = 0.3

    return mat_board, mat_arch


def create_arch_bracket(name="ArchBracket"):
    # Generate arch bracket geometry using curve object converted to mesh for smooth clean topology
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.fill_mode = "FULL"

    # Profile settings for substantial modern bracket look
    curve_data.bevel_depth = 0.022
    curve_data.bevel_resolution = 6

    spline = curve_data.splines.new("BEZIER")
    
    # Arch dimensions
    r_y = 0.11
    h_z = 0.28
    straight_h = 0.10

    # 3 key control points forming horseshoe / arch curve
    spline.bezier_points.add(2)
    p0, p1, p2 = spline.bezier_points

    # Left foot
    p0.co = (0.0, -r_y, 0.0)
    p0.handle_left = (0.0, -r_y, -0.05)
    p0.handle_right = (0.0, -r_y, straight_h)

    # Top arch apex
    p1.co = (0.0, 0.0, h_z)
    p1.handle_left = (0.0, -r_y * 0.8, h_z)
    p1.handle_right = (0.0, r_y * 0.8, h_z)

    # Right foot
    p2.co = (0.0, r_y, 0.0)
    p2.handle_left = (0.0, r_y, straight_h)
    p2.handle_right = (0.0, r_y, -0.05)

    arch_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(arch_obj)

    # Convert curve to mesh for consistent modifiers and geometry
    bpy.context.view_layer.objects.active = arch_obj
    arch_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")

    # Add bevel for smooth highlights
    bev = arch_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = "ANGLE"

    for poly in arch_obj.data.polygons:
        poly.use_smooth = True

    return arch_obj


def build_wall_shelf():
    clear_scene()
    mat_board, mat_arch = create_materials()

    # Board dimensions
    board_w = 1.10
    board_d = 0.28
    board_h = 0.028

    # 1. Main Dark Black Board
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0.0, 0.0, board_h / 2.0),
        scale=(board_w, board_d, board_h),
    )
    board_obj = bpy.context.active_object
    board_obj.name = "Shelf_Board"
    board_obj.data.materials.append(mat_board)
    bpy.ops.object.transform_apply(scale=True)

    # Bevel board edges
    bev = board_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.003
    bev.segments = 3
    bev.limit_method = "ANGLE"

    for poly in board_obj.data.polygons:
        poly.use_smooth = True

    # 2. Symmetrically placed purple-mauve arch supports
    x_offset = 0.35
    z_top_board = board_h

    # Left Arch Support
    arch_left = create_arch_bracket("Arch_Support_Left")
    arch_left.location = (-x_offset, 0.0, z_top_board)
    arch_left.data.materials.append(mat_arch)

    # Right Arch Support
    arch_right = create_arch_bracket("Arch_Support_Right")
    arch_right.location = (x_offset, 0.0, z_top_board)
    arch_right.data.materials.append(mat_arch)

    # Select board as primary active object
    bpy.ops.object.select_all(action="DESELECT")
    board_obj.select_set(True)
    bpy.context.view_layer.objects.active = board_obj


build_wall_shelf()