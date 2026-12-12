import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def generate_pad_transforms():
    """Generate local and global transforms for a structured prickly pear (Opuntia) pad tree."""
    random.seed(42)

    transforms = []

    def add_pad(parent_matrix, attach_pos_local, rot_euler_deg, scale_vec):
        trans_m = Matrix.Translation(Vector(attach_pos_local))
        rot_m = (
            Euler(
                (
                    math.radians(rot_euler_deg[0]),
                    math.radians(rot_euler_deg[1]),
                    math.radians(rot_euler_deg[2]),
                ),
                "XYZ",
            )
            .to_matrix()
            .to_4x4()
        )
        scale_m = Matrix.Diagonal(
            (scale_vec[0], scale_vec[1], scale_vec[2], 1.0)
        )

        local_m = trans_m @ rot_m @ scale_m
        world_m = parent_matrix @ local_m
        transforms.append(world_m)
        return world_m

    # Base Root Pad (Trunk)
    root_matrix = Matrix.Identity(4)
    transforms.append(root_matrix)

    # Layer 1: Primary branching from root pad shoulders/top
    l1_center = add_pad(
        root_matrix, (0.0, 0.01, 0.68), (-4, -5, 5), (0.88, 0.88, 0.88)
    )
    l1_right = add_pad(
        root_matrix, (0.42, -0.01, 0.58), (10, 26, -12), (0.85, 0.85, 0.85)
    )
    l1_left = add_pad(
        root_matrix, (-0.42, -0.02, 0.56), (-8, -28, -6), (0.82, 0.82, 0.82)
    )

    # Layer 2: Secondary branching
    # From l1_right
    l2_r1 = add_pad(
        l1_right, (0.38, 0.01, 0.62), (12, 22, -10), (0.80, 0.80, 0.80)
    )
    l2_r2 = add_pad(
        l1_right, (-0.18, -0.02, 0.68), (-6, -10, 8), (0.82, 0.82, 0.82)
    )

    # From l1_center
    l2_c1 = add_pad(
        l1_center, (0.32, 0.02, 0.65), (14, 18, -6), (0.78, 0.78, 0.78)
    )
    l2_c2 = add_pad(
        l1_center, (-0.30, -0.02, 0.63), (-12, -20, 10), (0.76, 0.76, 0.76)
    )

    # From l1_left
    l2_l1 = add_pad(
        l1_left, (-0.36, 0.01, 0.58), (6, -24, -8), (0.76, 0.76, 0.76)
    )
    l2_l2 = add_pad(
        l1_left, (0.18, -0.01, 0.66), (-10, 14, 6), (0.78, 0.78, 0.78)
    )

    # Layer 3: Upper outer growth
    l3_r1_a = add_pad(
        l2_r1, (0.28, 0.0, 0.62), (10, 20, -8), (0.68, 0.68, 0.68)
    )
    add_pad(l2_r1, (-0.22, 0.02, 0.66), (-6, -14, 8), (0.70, 0.70, 0.70))

    add_pad(l2_r2, (0.08, -0.01, 0.70), (6, 10, -4), (0.72, 0.72, 0.72))

    add_pad(l2_c1, (0.26, -0.02, 0.62), (12, 18, -6), (0.68, 0.68, 0.68))
    add_pad(l2_c1, (-0.22, 0.02, 0.66), (-8, -12, 10), (0.70, 0.70, 0.70))

    add_pad(l2_c2, (-0.26, 0.0, 0.62), (-10, -18, 6), (0.68, 0.68, 0.68))

    l3_l1_a = add_pad(
        l2_l1, (-0.28, -0.02, 0.58), (10, -20, -8), (0.66, 0.66, 0.66)
    )
    add_pad(l2_l1, (0.18, 0.02, 0.66), (-10, 16, 12), (0.68, 0.68, 0.68))

    add_pad(l2_l2, (-0.18, 0.0, 0.64), (6, -10, -6), (0.68, 0.68, 0.68))

    # Layer 4: Young top buds / small terminal pads
    add_pad(l2_r2, (0.28, 0.01, 0.60), (15, 24, -12), (0.55, 0.55, 0.55))
    add_pad(l2_c2, (0.20, -0.01, 0.68), (8, 12, -6), (0.58, 0.58, 0.58))
    add_pad(l3_l1_a, (-0.20, 0.0, 0.60), (12, -18, -10), (0.52, 0.52, 0.52))

    return transforms


def create_prickly_pear_mesh():
    """Build the single combined mesh for the prickly pear cactus with paddle-shaped pads."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix in transforms:
        # Create a sphere mesh to deform into an Opuntia paddle pad (nopal)
        pad_bm = bmesh.new()
        bmesh.ops.create_uvsphere(
            pad_bm, u_segments=32, v_segments=24, radius=1.0
        )

        for v in pad_bm.verts:
            zn = (v.co.z + 1.0) / 2.0  # Normalized height 0.0 (base) to 1.0 (top)

            # Paddle width profile: expands smoothly from a narrow base neck to a wide upper body
            w_factor = 0.45 + 0.75 * (zn**0.55)

            # Thickness profile: thin flattened blade, slightly thicker near base neck
            t_factor = 0.16 * (1.1 - 0.25 * zn)

            # Subtle organic curvature along Y axis
            y_curve = 0.02 * math.sin(math.pi * zn)

            v.co.x = v.co.x * w_factor * 0.85
            v.co.y = v.co.y * t_factor + y_curve
            # Offset Z so the base extends below local origin for deep, robust overlap at joints
            v.co.z = (v.co.z + 0.15) * 0.80

        # Copy transformed vertices and faces into combined bmesh
        vert_map = {}
        for v in pad_bm.verts:
            world_co = matrix @ v.co
            vert_map[v] = combined_bm.verts.new(world_co)

        for f in pad_bm.faces:
            face_verts = [vert_map[v] for v in f.verts]
            try:
                new_f = combined_bm.faces.new(face_verts)
                new_f.smooth = True
            except ValueError:
                pass

        pad_bm.free()

    # Recalculate mesh normals
    combined_bm.normal_update()

    # Create Blender mesh and object
    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Add Subdivision Surface modifier for smooth clean base mesh structure
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Set shade smooth on object polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Apply plain white material
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.35

    cactus_obj.data.materials.append(mat)

    return cactus_obj


def main():
    clear_scene()
    create_prickly_pear_mesh()


if __name__ == "__main__":
    main()
