import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_pad_mesh_template():
    """Create a bmesh template for a broad, thin, flat Opuntia (prickly pear) paddle with rounded top."""
    bm = bmesh.new()
    # Smooth quad UV sphere as starting geometry
    bmesh.ops.create_uvsphere(
        bm, u_segments=32, v_segments=22, radius=1.0
    )

    for v in bm.verts:
        x_s, y_s, z_s = v.co.x, v.co.y, v.co.z

        # Normalized height along pad: 0.0 at base joint to 1.0 at top tip
        zn = (z_s + 1.0) / 2.0

        # Broad paddle width profile (X axis):
        # Broad upper shoulders (zn ~ 0.65), rounded top dome, narrow base joint
        w_m = 0.46 * (0.22 + 0.78 * math.sin(zn * math.pi * 0.68))

        # Thin flattened thickness profile (Y axis):
        # Flat paddle (ratio ~ 1:10 thickness to width), slightly thicker at base joint
        t_m = 0.085 * (0.55 + 0.45 * (1.0 - zn**0.6))

        # Subtle natural curvature along depth
        y_bend = 0.02 * math.sin(zn * math.pi)

        v.co.x = x_s * w_m
        v.co.y = y_s * t_m + y_bend
        v.co.z = zn  # Base at local Z=0.0, top at local Z=1.0

    return bm


def generate_pad_transforms():
    """Generate connected parent-child hierarchy matrix transforms for prickly pear pads."""
    transforms = []

    def add_pad(parent_matrix, attach_pos, rot_deg, scale_vec):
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
        scale_m = Matrix.Diagonal(
            (scale_vec[0], scale_vec[1], scale_vec[2], 1.0)
        )

        local_m = trans_m @ rot_m @ scale_m
        world_m = parent_matrix @ local_m
        transforms.append(world_m)
        return world_m

    # Base Root Pad (Trunk)
    root_matrix = Matrix.Diagonal((1.0, 1.0, 1.2, 1.0))
    transforms.append(root_matrix)

    # Attachments land inside parent geometry (Z around 0.75-0.88, X slightly inset from edge)
    # Layer 1: Primary branching from root pad top and shoulders
    l1_center = add_pad(
        root_matrix, (0.02, 0.0, 0.88), (-4, 3, 5), (0.88, 0.88, 0.88)
    )
    l1_right = add_pad(
        root_matrix, (0.24, -0.01, 0.80), (8, -28, -12), (0.84, 0.84, 0.84)
    )
    l1_left = add_pad(
        root_matrix, (-0.24, 0.01, 0.78), (-6, 28, 10), (0.82, 0.82, 0.82)
    )

    # Layer 2: Secondary branching
    # From l1_center
    l2_c_top = add_pad(
        l1_center, (0.0, 0.01, 0.88), (2, -4, 4), (0.80, 0.80, 0.80)
    )
    l2_c_right = add_pad(
        l1_center, (0.22, -0.01, 0.80), (10, -22, -8), (0.78, 0.78, 0.78)
    )
    l2_c_left = add_pad(
        l1_center, (-0.22, 0.01, 0.78), (-8, 24, 8), (0.76, 0.76, 0.76)
    )

    # From l1_right
    l2_r_out = add_pad(
        l1_right, (0.23, -0.01, 0.78), (12, -26, -14), (0.76, 0.76, 0.76)
    )
    l2_r_in = add_pad(
        l1_right, (-0.18, 0.01, 0.84), (-6, 14, 8), (0.75, 0.75, 0.75)
    )

    # From l1_left
    l2_l_out = add_pad(
        l1_left, (-0.23, 0.01, 0.76), (-10, 26, 12), (0.75, 0.75, 0.75)
    )
    l2_l_in = add_pad(
        l1_left, (0.18, -0.01, 0.82), (6, -16, -6), (0.74, 0.74, 0.74)
    )

    # Layer 3: Upper outer growth
    add_pad(l2_c_top, (0.18, 0.01, 0.82), (8, -18, -6), (0.68, 0.68, 0.68))
    add_pad(l2_c_top, (-0.18, -0.01, 0.84), (-6, 16, 6), (0.66, 0.66, 0.66))

    add_pad(l2_r_out, (0.20, -0.01, 0.76), (10, -20, -10), (0.64, 0.64, 0.64))
    add_pad(l2_r_out, (-0.15, 0.01, 0.82), (-4, 12, 6), (0.65, 0.65, 0.65))

    add_pad(l2_r_in, (0.02, 0.0, 0.86), (4, -6, 2), (0.66, 0.66, 0.66))

    add_pad(l2_l_out, (-0.20, 0.01, 0.74), (-8, 22, 8), (0.63, 0.63, 0.63))
    add_pad(l2_l_out, (0.15, -0.01, 0.80), (4, -14, -6), (0.64, 0.64, 0.64))

    add_pad(l2_l_in, (-0.02, 0.0, 0.85), (-4, 6, -2), (0.65, 0.65, 0.65))

    # Layer 4: Young top buds
    add_pad(l2_c_right, (0.0, 0.0, 0.86), (5, -10, -4), (0.55, 0.55, 0.55))
    add_pad(l2_c_left, (0.0, 0.0, 0.86), (-5, 10, 4), (0.55, 0.55, 0.55))

    return transforms


def create_prickly_pear_mesh():
    """Build the single combined mesh for the prickly pear cactus."""
    pad_template = create_pad_mesh_template()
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

    # Create Blender mesh and object
    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Smooth shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for clean smooth base mesh surface
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Plain white material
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