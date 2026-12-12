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
    # Dark black / charcoal board material (satin finish)
    mat_board = bpy.data.materials.new(name="Mat_Black_Board")
    mat_board.use_nodes = True
    bsdf_board = mat_board.node_tree.nodes.get("Principled BSDF")
    if bsdf_board:
        bsdf_board.inputs["Base Color"].default_value = (0.018, 0.018, 0.022, 1.0)
        bsdf_board.inputs["Roughness"].default_value = 0.30

    # Contrasting muted purple-mauve material for arch brackets
    mat_arch = bpy.data.materials.new(name="Mat_Mauve_Arch")
    mat_arch.use_nodes = True
    bsdf_arch = mat_arch.node_tree.nodes.get("Principled BSDF")
    if bsdf_arch:
        bsdf_arch.inputs["Base Color"].default_value = (0.28, 0.14, 0.24, 1.0)
        bsdf_arch.inputs["Roughness"].default_value = 0.35

    # Metallic gunmetal hardware accent material
    mat_metal = bpy.data.materials.new(name="Mat_Gunmetal")
    mat_metal.use_nodes = True
    bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
    if bsdf_metal:
        bsdf_metal.inputs["Base Color"].default_value = (0.06, 0.06, 0.07, 1.0)
        bsdf_metal.inputs["Metallic"].default_value = 0.90
        bsdf_metal.inputs["Roughness"].default_value = 0.22

    return mat_board, mat_arch, mat_metal


def create_arch_bracket_mesh(name="ArchBracketMesh"):
    M = 48  # Resolution along arch profile
    width = 0.034  # Bracket thickness in X

    slices = []
    for k in range(M + 1):
        u = k / M
        if u <= 0.2:
            # Back vertical leg
            t = u / 0.2
            z = -0.05 + 0.11 * t
            y_out = 0.025
            y_in = 0.065
            z_out = z
            z_in = z
        elif u <= 0.8:
            # Main sweeping rounded arch
            t = (u - 0.2) / 0.6
            theta = math.pi * (1.0 - t)
            y_out = 0.145 + 0.12 * math.cos(theta)
            z_out = 0.06 + 0.28 * math.sin(theta)
            y_in = 0.145 + 0.08 * math.cos(theta)
            z_in = 0.06 + 0.19 * math.sin(theta)
        else:
            # Front vertical leg
            t = (u - 0.8) / 0.2
            z = 0.06 - 0.11 * t
            y_out = 0.265
            y_in = 0.225
            z_out = z
            z_in = z

        slices.append((y_out, z_out, y_in, z_in))

    verts = []
    faces = []
    w2 = width / 2.0

    for y_out, z_out, y_in, z_in in slices:
        verts.append((-w2, y_out, z_out))
        verts.append((+w2, y_out, z_out))
        verts.append((+w2, y_in, z_in))
        verts.append((-w2, y_in, z_in))

    for k in range(M):
        b = k * 4
        n = (k + 1) * 4

        # Outer surface
        faces.append([b + 0, b + 1, n + 1, n + 0])
        # Right side face (+X)
        faces.append([b + 1, b + 2, n + 2, n + 1])
        # Inner surface cutout
        faces.append([b + 2, b + 3, n + 3, n + 2])
        # Left side face (-X)
        faces.append([b + 3, b + 0, n + 0, n + 3])

    # End caps at bottom
    faces.append([0, 3, 2, 1])
    b_end = M * 4
    faces.append([b_end + 0, b_end + 1, b_end + 2, b_end + 3])

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    # Recalculate normals to guarantee consistent facing
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return mesh


def add_bevel_modifier(obj, width=0.002, segments=3):
    bev = obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = width
    bev.segments = segments
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)


def build_wall_shelf():
    clear_scene()
    mat_board, mat_arch, mat_metal = create_materials()

    # 1. Main Horizontal Board (Dark Black)
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0.0, 0.145, 0.0), scale=(1.18, 0.27, 0.024)
    )
    board_obj = bpy.context.active_object
    board_obj.name = "Shelf_Board"
    board_obj.data.materials.append(mat_board)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel_modifier(board_obj, width=0.0025, segments=3)

    for poly in board_obj.data.polygons:
        poly.use_smooth = True

    # 2. Arch Bracket Supports (Muted Purple-Mauve)
    arch_mesh = create_arch_bracket_mesh("Arch_Bracket_Mesh")

    bracket_left = bpy.data.objects.new("Arch_Bracket_Left", arch_mesh)
    bracket_left.location = (-0.36, 0.0, 0.0)
    bracket_left.data.materials.append(mat_arch)
    bpy.context.collection.objects.link(bracket_left)
    add_bevel_modifier(bracket_left, width=0.0018, segments=3)

    bracket_right = bpy.data.objects.new("Arch_Bracket_Right", arch_mesh)
    bracket_right.location = (0.36, 0.0, 0.0)
    bracket_right.data.materials.append(mat_arch)
    bpy.context.collection.objects.link(bracket_right)
    add_bevel_modifier(bracket_right, width=0.0018, segments=3)

    # 3. Wall Mounting Backplates
    for x_pos, name in [(-0.36, "Wall_Plate_Left"), (0.36, "Wall_Plate_Right")]:
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(x_pos, 0.006, 0.145),
            scale=(0.04, 0.012, 0.44),
        )
        plate = bpy.context.active_object
        plate.name = name
        plate.data.materials.append(mat_arch)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel_modifier(plate, width=0.0015, segments=2)

        for poly in plate.data.polygons:
            poly.use_smooth = True

    # 4. Metallic Hardware Screws & Pins
    screw_wall_locs = [
        (-0.36, -0.001, 0.32),
        (-0.36, -0.001, -0.03),
        (0.36, -0.001, 0.32),
        (0.36, -0.001, -0.03),
    ]
    for idx, loc in enumerate(screw_wall_locs):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.005,
            depth=0.006,
            location=loc,
            rotation=(math.pi / 2, 0, 0),
            vertices=16,
        )
        screw = bpy.context.active_object
        screw.name = f"Screw_Wall_{idx}"
        screw.data.materials.append(mat_metal)
        add_bevel_modifier(screw, width=0.0008, segments=2)

        for poly in screw.data.polygons:
            poly.use_smooth = True

    side_pin_locs = [
        (-0.38, 0.10, 0.0),
        (-0.38, 0.19, 0.0),
        (0.38, 0.10, 0.0),
        (0.38, 0.19, 0.0),
    ]
    for idx, loc in enumerate(side_pin_locs):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.004,
            depth=0.006,
            location=loc,
            rotation=(0, math.pi / 2, 0),
            vertices=16,
        )
        pin = bpy.context.active_object
        pin.name = f"Pin_Side_{idx}"
        pin.data.materials.append(mat_metal)
        add_bevel_modifier(pin, width=0.0006, segments=2)

        for poly in pin.data.polygons:
            poly.use_smooth = True


build_wall_shelf()
