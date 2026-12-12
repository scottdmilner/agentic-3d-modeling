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

    transforms = []  # Tuples of (world_matrix, is_root)

    def add_pad(parent_matrix, attach_pos_local, rot_euler_deg, scale_vec, is_root=False):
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
        world_m = parent_matrix @ local_m if parent_matrix else local_m
        transforms.append((world_m, is_root))
        return world_m

    # Base Root Pad (Trunk) - grounded at origin
    root_matrix = add_pad(None, (0.0, 0.0, 0.0), (0, 0, 0), (1.0, 1.0, 1.0), is_root=True)

    # Layer 1: Primary branching from root pad
    l1_center = add_pad(
        root_matrix, (0.02, 0.0, 0.98), (4, -5, 6), (0.88, 0.88, 0.88)
    )
    l1_right = add_pad(
        root_matrix, (0.35, -0.01, 0.84), (10, 28, -10), (0.85, 0.85, 0.85)
    )
    l1_left = add_pad(
        root_matrix, (-0.35, 0.01, 0.82), (-8, -30, 8), (0.83, 0.83, 0.83)
    )

    # Layer 2: Secondary branching
    # From l1_right
    l2_r1 = add_pad(
        l1_right, (0.34, 0.0, 0.86), (12, 24, -12), (0.80, 0.80, 0.80)
    )
    l2_r2 = add_pad(
        l1_right, (-0.08, -0.01, 0.98), (-6, -10, 8), (0.82, 0.82, 0.82)
    )

    # From l1_center
    l2_c1 = add_pad(
        l1_center, (0.30, 0.01, 0.92), (14, 20, -6), (0.78, 0.78, 0.78)
    )
    l2_c2 = add_pad(
        l1_center, (-0.30, -0.01, 0.90), (-12, -22, 8), (0.76, 0.76, 0.76)
    )

    # From l1_left
    l2_l1 = add_pad(
        l1_left, (-0.34, 0.0, 0.84), (8, -26, -8), (0.78, 0.78, 0.78)
    )
    l2_l2 = add_pad(
        l1_left, (0.12, -0.01, 0.96), (-10, 14, 6), (0.79, 0.79, 0.79)
    )

    # Layer 3: Upper outer growth
    l3_r1_1 = add_pad(l2_r1, (0.28, 0.0, 0.86), (8, 20, -6), (0.68, 0.68, 0.68))
    l3_r1_2 = add_pad(l2_r1, (-0.18, 0.01, 0.94), (-5, -14, 6), (0.68, 0.68, 0.68))

    l3_r2_1 = add_pad(l2_r2, (0.05, 0.0, 0.98), (6, 10, -4), (0.72, 0.72, 0.72))

    l3_c1_1 = add_pad(l2_c1, (0.24, -0.01, 0.88), (10, 18, -4), (0.66, 0.66, 0.66))
    l3_c1_2 = add_pad(l2_c1, (-0.20, 0.01, 0.94), (-7, -12, 8), (0.68, 0.68, 0.68))

    l3_c2_1 = add_pad(l2_c2, (-0.24, 0.0, 0.86), (-8, -18, 5), (0.66, 0.66, 0.66))

    l3_l1_1 = add_pad(l2_l1, (-0.26, -0.01, 0.82), (8, -22, -6), (0.65, 0.65, 0.65))
    l3_l1_2 = add_pad(l2_l1, (0.15, 0.01, 0.92), (-8, 15, 10), (0.68, 0.68, 0.68))

    l3_l2_1 = add_pad(l2_l2, (-0.14, 0.0, 0.94), (5, -10, -5), (0.67, 0.67, 0.67))

    # Layer 4: Young top buds / small cladodes
    add_pad(l3_r1_1, (0.20, 0.0, 0.82), (12, 22, -8), (0.52, 0.52, 0.52))
    add_pad(l3_r2_1, (-0.12, 0.0, 0.90), (-6, -12, 6), (0.55, 0.55, 0.55))
    add_pad(l3_c1_2, (0.10, 0.0, 0.92), (8, 12, -4), (0.54, 0.54, 0.54))
    add_pad(l3_l1_1, (-0.18, 0.0, 0.80), (10, -20, -6), (0.50, 0.50, 0.50))

    return transforms


def create_pad_bmesh(is_root=False):
    """Create a single paddle/cladode bmesh with rounded top, narrow base, and slight bottom overlap extension."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)

    for v in bm.verts:
        # Normalized t height parameter from 0.0 (bottom) to 1.0 (top)
        t = (v.co.z + 1.0) / 2.0

        # Vertical position: pad starts slightly below origin (-0.18) so child pads sink into parent body
        z_new = -0.18 + t * 1.30

        # Width profile W(t): wide obovate paddle with broad rounded upper top curve
        w_profile = 0.32 + 0.78 * math.sin(math.pi * (t ** 0.65) * 0.5)

        # Thickness profile T(t): flattened along Y axis (thin cladode shape)
        t_profile = 0.16 * (0.65 + 0.35 * math.sin(math.pi * t))

        # Organic S-curve along Y
        y_bend = 0.02 * math.sin(math.pi * t)

        v.co.x = v.co.x * w_profile * 0.72
        v.co.y = v.co.y * t_profile + y_bend
        v.co.z = z_new

    # Flatten base pad at Z=0 for solid grounding
    if is_root:
        for v in bm.verts:
            if v.co.z < 0.0:
                v.co.z = 0.0
                v.co.x *= 1.35
                v.co.y *= 1.35

    return bm


def create_prickly_pear_mesh():
    """Build the single combined mesh for the prickly pear cactus."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix, is_root in transforms:
        pad_bm = create_pad_bmesh(is_root=is_root)

        # Map vertices into combined mesh with world matrix transform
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

    combined_bm.normal_update()

    # Create Blender mesh object
    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Add Subdivision Surface modifier for smooth clean mesh geometry
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Assign plain white material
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
