import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_pad_template_bmesh():
    """Create a single flat oval prickly pear (Opuntia) paddle bmesh template.

    The pad shape is obovate: narrow base at z=0, wide middle/upper body, and a
    smoothly rounded dome top rim without any sharp tips. Flat along the Y axis.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)

    for v in bm.verts:
        # Normalized height 0.0 (bottom pole) to 1.0 (top pole)
        zn = (v.co.z + 1.0) / 2.0

        # Obovate width envelope: narrow base, wide upper body, rounded top dome
        w_envelope = 0.38 + 0.62 * math.sin(0.5 * math.pi * zn)

        # Flattened thickness profile (thin slab along Y axis)
        t_envelope = 0.16 * (0.85 + 0.15 * math.sin(math.pi * zn))

        # Apply spatial deformations
        v.co.x = v.co.x * w_envelope * 0.85
        v.co.y = v.co.y * t_envelope
        # Scale and position height so base joint sits at z=0.0
        v.co.z = (zn**0.85) * 1.25

    bm.normal_update()
    return bm


def generate_pad_transforms():
    """Generate local and global transforms for a structured prickly pear (Opuntia) pad tree."""
    transforms = []

    def add_pad(parent_matrix, attach_pos, rot_deg, scale_val):
        trans_m = Matrix.Translation(Vector(attach_pos))
        rot_m = (
            Euler(
                (
                    math.radians(rot_deg[0]),
                    math.radians(rot_deg[1]),
                    math.radians(rot_deg[2]),
                ),
                "XYZ",
            )
            .to_matrix()
            .to_4x4()
        )

        if isinstance(scale_val, (int, float)):
            scale_vec = (scale_val, scale_val, scale_val)
        else:
            scale_vec = scale_val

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

    # Layer 1: Primary branching from root pad
    l1_center = add_pad(root_matrix, (0.0, 0.01, 0.98), (-4, 6, 4), 0.88)
    l1_left = add_pad(root_matrix, (-0.32, -0.01, 0.90), (-8, -26, -10), 0.84)
    l1_right = add_pad(root_matrix, (0.34, 0.02, 0.88), (6, 28, -8), 0.84)

    # Layer 2: Secondary branching
    l2_l1 = add_pad(l1_left, (-0.28, 0.01, 0.88), (6, -28, 10), 0.78)
    l2_l2 = add_pad(l1_left, (0.16, -0.01, 0.94), (-6, 14, -6), 0.80)

    l2_c1 = add_pad(l1_center, (-0.22, -0.02, 0.92), (-8, -18, 8), 0.78)
    l2_c2 = add_pad(l1_center, (0.24, 0.01, 0.90), (8, 20, -8), 0.78)

    l2_r1 = add_pad(l1_right, (-0.14, 0.02, 0.94), (-6, -12, 6), 0.78)
    l2_r2 = add_pad(l1_right, (0.28, -0.01, 0.86), (10, 30, -12), 0.76)

    # Layer 3: Upper outer growth
    l3_l1 = add_pad(l2_l1, (-0.20, -0.01, 0.88), (8, -22, 8), 0.70)
    l3_l2 = add_pad(l2_l1, (0.16, 0.01, 0.92), (-6, 16, -6), 0.72)

    l3_l3 = add_pad(l2_l2, (-0.05, -0.02, 0.96), (4, -8, 4), 0.72)

    l3_c1 = add_pad(l2_c1, (-0.18, 0.01, 0.88), (-8, -18, 6), 0.70)
    l3_c2 = add_pad(l2_c2, (0.18, -0.01, 0.88), (6, 18, -6), 0.70)

    l3_r1 = add_pad(l2_r1, (0.02, 0.02, 0.94), (-4, 8, -4), 0.72)
    l3_r2 = add_pad(l2_r2, (0.20, -0.01, 0.86), (8, 24, -10), 0.68)

    # Layer 4: Small top buds / young pads
    add_pad(l3_l1, (-0.12, 0.01, 0.85), (6, -18, 6), 0.55)
    add_pad(l3_l2, (0.10, -0.01, 0.88), (-4, 12, -4), 0.58)
    add_pad(l3_c1, (-0.10, 0.02, 0.86), (-6, -14, 4), 0.55)
    add_pad(l3_c2, (0.12, -0.02, 0.86), (4, 14, -4), 0.56)
    add_pad(l3_r2, (0.14, 0.01, 0.84), (8, 20, -8), 0.52)

    return transforms


def create_prickly_pear_mesh():
    """Build the single combined mesh for the prickly pear cactus."""
    pad_template = create_pad_template_bmesh()
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix in transforms:
        vert_map = {}
        for v in pad_template.verts:
            world_co = matrix @ v.co
            vert_map[v] = combined_bm.verts.new(world_co)

        for f in pad_template.faces:
            face_verts = [vert_map[v] for v in f.verts]
            try:
                new_f = combined_bm.faces.new(face_verts)
                new_f.smooth = True
            except ValueError:
                pass

    pad_template.free()

    combined_bm.normal_update()

    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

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
