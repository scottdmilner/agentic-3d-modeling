import math
import bmesh
import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)


def create_materials():
    # Dark black / charcoal board material (satin finish)
    mat_board = bpy.data.materials.new(name="Mat_Black_Board")
    mat_board.use_nodes = True
    bsdf_board = mat_board.node_tree.nodes.get("Principled BSDF")
    if bsdf_board:
        bsdf_board.inputs["Base Color"].default_value = (0.015, 0.015, 0.018, 1.0)
        bsdf_board.inputs["Roughness"].default_value = 0.32

    # Contrasting muted purple-mauve material for arch brackets
    mat_arch = bpy.data.materials.new(name="Mat_Mauve_Arch")
    mat_arch.use_nodes = True
    bsdf_arch = mat_arch.node_tree.nodes.get("Principled BSDF")
    if bsdf_arch:
        bsdf_arch.inputs["Base Color"].default_value = (0.26, 0.13, 0.22, 1.0)
        bsdf_arch.inputs["Roughness"].default_value = 0.36

    # Gunmetal accent material for hardware rivets/bolts
    mat_metal = bpy.data.materials.new(name="Mat_Gunmetal")
    mat_metal.use_nodes = True
    bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
    if bsdf_metal:
        bsdf_metal.inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf_metal.inputs["Metallic"].default_value = 0.92
        bsdf_metal.inputs["Roughness"].default_value = 0.22

    return mat_board, mat_arch, mat_metal


def create_arch_bracket_mesh(name="ArchBracketMesh"):
    bm = bmesh.new()

    # Outer profile loop points in Y-Z plane
    outer_pts = []

    # 1. Under-shelf bottom curve (from back wall Y=0.01 to front Y=0.24)
    steps_under = 12
    for i in range(steps_under + 1):
        t = i / steps_under
        y = 0.01 + 0.23 * math.sin(t * math.pi / 2)
        z = -0.09 + 0.078 * (1.0 - math.cos(t * math.pi / 2))
        outer_pts.append((y, z))

    # 2. Front vertical rise to main arch spring line
    steps_front = 6
    for i in range(1, steps_front + 1):
        t = i / steps_front
        y = 0.24
        z = -0.012 + (0.24 - (-0.012)) * t
        outer_pts.append((y, z))

    # 3. Top semi-ellipse arch curve from front (Y=0.24) to back wall (Y=0.01)
    steps_arch = 24
    for i in range(1, steps_arch + 1):
        theta = (i / steps_arch) * math.pi
        y = 0.125 + 0.115 * math.cos(theta)
        z = 0.24 + 0.16 * math.sin(theta)
        outer_pts.append((y, z))

    # 4. Back vertical edge down wall to bottom back point
    steps_back = 12
    for i in range(1, steps_back):
        t = i / steps_back
        y = 0.01
        z = 0.24 - (0.24 - (-0.09)) * t
        outer_pts.append((y, z))

    # Inner cutout loop points (hollow arch window)
    inner_pts = []

    # Bottom edge of inner window (above board surface)
    inner_pts.append((0.065, 0.032))
    inner_pts.append((0.185, 0.032))

    # Right inner vertical leg
    steps_in_vert = 6
    for i in range(1, steps_in_vert + 1):
        t = i / steps_in_vert
        inner_pts.append((0.185, 0.032 + (0.22 - 0.032) * t))

    # Inner arch crown curve
    steps_in_arch = 18
    for i in range(1, steps_in_arch):
        theta = (i / steps_in_arch) * math.pi
        y = 0.125 + 0.06 * math.cos(theta)
        z = 0.22 + 0.10 * math.sin(theta)
        inner_pts.append((y, z))

    # Left inner vertical leg
    for i in range(steps_in_vert):
        t = i / steps_in_vert
        inner_pts.append((0.065, 0.22 - (0.22 - 0.032) * t))

    # Create 2D BMVerts on back plane X = -0.016
    x0 = -0.016
    outer_verts = [bm.verts.new((x0, y, z)) for y, z in outer_pts]
    inner_verts = [bm.verts.new((x0, y, z)) for y, z in inner_pts]

    # Create edge loops
    outer_edges = [
        bm.edges.new((outer_verts[i], outer_verts[(i + 1) % len(outer_verts)]))
        for i in range(len(outer_verts))
    ]
    inner_edges = [
        bm.edges.new((inner_verts[i], inner_verts[(i + 1) % len(inner_verts)]))
        for i in range(len(inner_verts))
    ]

    # Bridge outer and inner loops to form 2D planar face ring with arch cutout
    res = bmesh.ops.bridge_loops(bm, edges=outer_edges + inner_edges)
    faces = res["faces"]

    # Extrude along X to generate solid 3D bracket geometry
    dx = 0.032
    extruded = bmesh.ops.extrude_face_region(bm, faces=faces)
    extruded_verts = [
        v for v in extruded["geom"] if isinstance(v, bmesh.types.BMVert)
    ]
    bmesh.ops.translate(bm, vec=(dx, 0, 0), verts=extruded_verts)

    bmesh.ops.normal_update(bm)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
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

    # 1. Main Horizontal Shelf Board (Dark Black)
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0.0, 0.13, 0.0), scale=(1.16, 0.25, 0.024)
    )
    board_obj = bpy.context.active_object
    board_obj.name = "Shelf_Board"
    board_obj.data.materials.append(mat_board)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel_modifier(board_obj, width=0.0025, segments=3)

    # 2. Arch Bracket Supports (Muted Mauve-Purple)
    arch_mesh = create_arch_bracket_mesh("Arch_Bracket_Mesh")

    # Left Arch Support
    bracket_left = bpy.data.objects.new("Arch_Bracket_Left", arch_mesh)
    bracket_left.location = (-0.38, 0.0, 0.0)
    bracket_left.data.materials.append(mat_arch)
    bpy.context.collection.objects.link(bracket_left)
    add_bevel_modifier(bracket_left, width=0.002, segments=3)

    # Right Arch Support (Symmetrical)
    bracket_right = bpy.data.objects.new("Arch_Bracket_Right", arch_mesh)
    bracket_right.location = (0.38, 0.0, 0.0)
    bracket_right.data.materials.append(mat_arch)
    bpy.context.collection.objects.link(bracket_right)
    add_bevel_modifier(bracket_right, width=0.002, segments=3)

    # 3. Wall Mounting Back-Plates
    for x_pos, name in [(-0.38, "Wall_Plate_Left"), (0.38, "Wall_Plate_Right")]:
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(x_pos, 0.004, 0.145),
            scale=(0.038, 0.008, 0.49),
        )
        plate = bpy.context.active_object
        plate.name = name
        plate.data.materials.append(mat_arch)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel_modifier(plate, width=0.0015, segments=2)

    # 4. Hardware Details (Gunmetal Mounting Screws/Bolts)
    screw_wall_locs = [
        (-0.38, -0.001, 0.36),
        (-0.38, -0.001, -0.07),
        (0.38, -0.001, 0.36),
        (0.38, -0.001, -0.07),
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

    screw_side_locs = [
        (-0.397, 0.08, 0.0),
        (-0.397, 0.18, 0.0),
        (0.397, 0.08, 0.0),
        (0.397, 0.18, 0.0),
    ]
    for idx, loc in enumerate(screw_side_locs):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.004,
            depth=0.005,
            location=loc,
            rotation=(0, math.pi / 2, 0),
            vertices=16,
        )
        screw = bpy.context.active_object
        screw.name = f"Screw_Side_{idx}"
        screw.data.materials.append(mat_metal)
        add_bevel_modifier(screw, width=0.0008, segments=2)

    # 5. Enable Smooth Shading across all geometry
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            for poly in obj.data.polygons:
                poly.use_smooth = True


build_wall_shelf()
