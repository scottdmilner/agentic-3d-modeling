import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Clear all existing objects and data in the scene."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    for obj in bpy.data.objects:
        bpy.data.objects.remove(obj, do_unlink=True)

    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)

    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)


def create_pad_mesh(name="CactusPadMesh"):
    """Create a high-quality base quad mesh for a prickly pear pad segment."""
    bm = bmesh.new()

    # Base unit cube
    bmesh.ops.create_cube(bm, size=1.0)

    # Subdivide edges to create a uniform quad grid
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)

    # Shape vertices into a flat, oval, pinched-base Opuntia pad
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z

        # Normalize Z from [-0.5, 0.5] to [0.0, 1.0]
        zn = z + 0.5
        zn = max(0.0, min(1.0, zn))

        # Broad oval profile along height
        profile = math.sin(math.pi * (zn**0.55))

        # Narrow joint pinch at the base
        if zn < 0.15:
            joint = 0.35 + 0.65 * (zn / 0.15) ** 0.85
        else:
            joint = 1.0

        # Apply pad dimensions:
        # X: Thickness (thin flattened paddle)
        # Y: Width (broad paddle)
        # Z: Height (elongated vertical pad)
        v.co.x = x * 0.22 * (0.35 + 0.65 * profile) * joint
        v.co.y = y * 1.05 * profile * joint
        v.co.z = zn * 1.35

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading on polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    return mesh


def create_bud_mesh(name="CactusBudMesh"):
    """Create a smaller, rounder mesh for young shoots/fruit buds."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2, use_grid_fill=True)

    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        zn = z + 0.5
        zn = max(0.0, min(1.0, zn))

        profile = math.sin(math.pi * (zn**0.6))
        joint = 0.4 + 0.6 * (zn / 0.15) if zn < 0.15 else 1.0

        v.co.x = x * 0.38 * (0.4 + 0.6 * profile) * joint
        v.co.y = y * 0.65 * profile * joint
        v.co.z = zn * 0.85

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return mesh


def create_white_material():
    """Create a clean plain white shader material."""
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes

    # Clear default nodes
    nodes.clear()

    # Create Principled BSDF and Output nodes
    shader = nodes.new(type="ShaderNodeBsdfPrincipled")
    output = nodes.new(type="ShaderNodeOutputMaterial")

    # Pure matte/clay white shading
    shader.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
    shader.inputs["Roughness"].default_value = 0.35

    mat.node_tree.links.new(
        shader.outputs["BSDF"], output.inputs["Surface"]
    )
    return mat


def generate_prickly_pear():
    clear_scene()

    pad_mesh = create_pad_mesh("PadMesh")
    bud_mesh = create_bud_mesh("BudMesh")
    white_mat = create_white_material()

    # Definition of stacked pad hierarchy:
    # (id, parent_id, attach_u, rot_x_deg, rot_y_deg, rot_z_deg, scale_tuple, is_bud)
    # attach_u: -0.7 (left shoulder) to +0.7 (right shoulder) of parent pad top rim
    tree_structure = [
        # Root Pad
        (0, None, 0.00, 2.0, -3.0, 0.0, (1.10, 1.10, 1.25), False),
        # Level 1 Primary Branches
        (1, 0, -0.55, -10.0, -26.0, 6.0, (0.95, 0.95, 1.00), False),
        (2, 0, 0.05, 12.0, 3.0, -4.0, (1.00, 1.00, 1.10), False),
        (3, 0, 0.60, -6.0, 24.0, -8.0, (0.90, 0.90, 0.95), False),
        # Level 2 Secondary Branches
        (4, 1, -0.50, -14.0, -22.0, 10.0, (0.85, 0.85, 0.90), False),
        (5, 1, 0.40, 16.0, 18.0, -5.0, (0.80, 0.80, 0.85), False),
        (6, 2, -0.55, 18.0, -16.0, 8.0, (0.85, 0.85, 0.95), False),
        (7, 2, 0.10, -12.0, 6.0, -2.0, (0.90, 0.90, 1.00), False),
        (8, 2, 0.68, 8.0, 22.0, -10.0, (0.80, 0.80, 0.85), False),
        (9, 3, -0.40, -15.0, -20.0, 5.0, (0.80, 0.80, 0.85), False),
        (10, 3, 0.45, 12.0, 25.0, -10.0, (0.85, 0.85, 0.90), False),
        # Level 3 Tertiary Shoots
        (11, 4, -0.10, 6.0, -12.0, 2.0, (0.75, 0.75, 0.80), False),
        (12, 5, 0.20, -8.0, 14.0, -4.0, (0.70, 0.70, 0.75), False),
        (13, 7, -0.40, -8.0, -14.0, 5.0, (0.75, 0.75, 0.80), False),
        (14, 7, 0.35, 10.0, 16.0, -6.0, (0.70, 0.70, 0.75), False),
        (15, 10, 0.15, -6.0, 12.0, 3.0, (0.70, 0.70, 0.75), False),
        # Terminal Buds / Small Fruit Shoots
        (16, 6, 0.10, 5.0, 0.0, 0.0, (0.45, 0.45, 0.45), True),
        (17, 8, 0.00, -5.0, 8.0, 0.0, (0.40, 0.40, 0.40), True),
        (18, 9, 0.30, 8.0, -5.0, 0.0, (0.42, 0.42, 0.42), True),
        (19, 11, 0.00, 0.0, 0.0, 0.0, (0.38, 0.38, 0.38), True),
        (20, 14, 0.00, 0.0, 0.0, 0.0, (0.38, 0.38, 0.38), True),
    ]

    objects_dict = {}
    transforms_dict = {}

    collection = bpy.context.collection

    for node in tree_structure:
        node_id, parent_id, attach_u, rx, ry, rz, scale_vec, is_bud = node

        mesh = bud_mesh if is_bud else pad_mesh
        obj_name = f"CactusPad_{node_id}"
        obj = bpy.data.objects.new(obj_name, mesh)
        collection.objects.link(obj)

        if parent_id is None:
            # Root node setup
            world_pos = Vector((0.0, 0.0, 0.0))
            rot_matrix = Euler(
                (math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ"
            ).to_matrix()
            parent_rot_3x3 = rot_matrix
        else:
            parent_world_matrix, parent_scale = transforms_dict[parent_id]
            parent_rot_3x3 = parent_world_matrix.to_3x3().normalized()

            # Calculate attachment position along top curve of parent pad
            p_sx, p_sy, p_sz = parent_scale
            y_loc = attach_u * 0.52 * p_sy
            z_loc = (1.35 * (1.0 - 0.20 * (attach_u**2)) - 0.07) * p_sz
            x_loc = 0.0

            local_attach_pos = Vector((x_loc, y_loc, z_loc))
            world_pos = parent_world_matrix @ local_attach_pos

            # Local rotation with outward curve based on attachment position
            outward_y_rot = ry + (attach_u * 22.0)
            local_rot = Euler(
                (
                    math.radians(rx),
                    math.radians(outward_y_rot),
                    math.radians(rz),
                ),
                "XYZ",
            ).to_matrix()

            rot_matrix = parent_rot_3x3 @ local_rot

        # Assemble full 4x4 matrix for child
        scale_matrix = Matrix.Diagonal(
            (scale_vec[0], scale_vec[1], scale_vec[2], 1.0)
        )
        rot_4x4 = rot_matrix.to_4x4()
        trans_4x4 = Matrix.Translation(world_pos)

        world_matrix = trans_4x4 @ rot_4x4 @ scale_matrix
        obj.matrix_world = world_matrix

        # Save transforms for children calculation
        transforms_dict[node_id] = (
            trans_4x4 @ rot_4x4,
            scale_vec,
        )  # matrix without double scale
        objects_dict[node_id] = obj

    # Select all created pad objects and join into a single mesh
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects_dict.values():
        obj.select_set(True)

    bpy.context.view_layer.objects.active = objects_dict[0]
    bpy.ops.object.join()

    main_obj = bpy.context.active_object
    main_obj.name = "PricklyPearCactus"

    # Apply Subdivision Surface modifier for ultra-smooth base mesh structure
    subsurf = main_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Assign plain white material
    if main_obj.data.materials:
        main_obj.data.materials[0] = white_mat
    else:
        main_obj.data.materials.append(white_mat)

    # Place origin cleanly at ground level
    main_obj.select_set(True)


generate_prickly_pear()
