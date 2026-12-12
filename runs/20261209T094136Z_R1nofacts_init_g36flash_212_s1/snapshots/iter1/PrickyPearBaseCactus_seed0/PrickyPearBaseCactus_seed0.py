import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_obovate_pad_bmesh(u_segments=32, v_segments=24):
    """
    Create a single Opuntia (prickly pear) pad mesh with an obovate shape:
    wide and rounded at the top half, gently tapering to a narrower stem at the bottom.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=u_segments, v_segments=v_segments, radius=1.0
    )

    for v in bm.verts:
        # Normalized height t from 0.0 (bottom pole) to 1.0 (top pole)
        t = (v.co.z + 1.0) / 2.0

        # Obovate width profile: reaches peak width near 75% height, keeps broad rounded top
        w_factor = 0.35 + 0.65 * math.sin(t * math.pi * 0.72)

        # Flat paddle thickness profile (much thinner along Y axis)
        t_factor = 0.17 * (0.40 + 0.60 * math.sin(t * math.pi * 0.70))

        # Deform sphere coordinates
        v.co.x = v.co.x * w_factor * 1.15
        v.co.y = v.co.y * t_factor

        # Z height mapping: scale pad and flatten base slightly for clean connection
        if t < 0.08:
            v.co.z = (t / 0.08) * 0.06
        else:
            v.co.z = (t**0.85) * 1.35

    return bm


def generate_pad_transforms():
    """
    Generate parent-child transform hierarchy for a 3D branching Opuntia cactus.
    Pads branch out multi-directionally in 3D space with varied roll, pitch, and yaw.
    """
    random.seed(101)
    transforms = []

    def add_pad(parent_matrix, attach_pos, rot_euler_deg, scale):
        trans_m = Matrix.Translation(Vector(attach_pos))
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
        if isinstance(scale, (int, float)):
            scale_vec = (scale, scale, scale)
        else:
            scale_vec = scale

        scale_m = Matrix.Diagonal(
            (scale_vec[0], scale_vec[1], scale_vec[2], 1.0)
        )
        local_m = trans_m @ rot_m @ scale_m
        world_m = parent_matrix @ local_m
        transforms.append(world_m)
        return world_m

    # Base Root Pad (Trunk) standing at origin
    root_matrix = Matrix.Identity(4)
    transforms.append(root_matrix)

    # Layer 1: Primary branches from root pad top rim / edges
    # Sunk slightly into parent (z ~ 1.0 - 1.1) to avoid floating joints
    l1_center = add_pad(
        root_matrix, (0.0, 0.02, 1.10), (12, 5, -15), (0.90, 0.90, 0.90)
    )
    l1_right = add_pad(
        root_matrix, (0.35, 0.05, 0.98), (25, 22, 38), (0.86, 0.86, 0.86)
    )
    l1_left = add_pad(
        root_matrix, (-0.38, -0.05, 0.95), (-20, -25, -42), (0.84, 0.84, 0.84)
    )

    # Layer 2: Secondary branching, fanning into full 3D volume
    # From l1_right
    l2_r1 = add_pad(
        l1_right, (0.32, 0.03, 0.96), (30, 25, 45), (0.80, 0.80, 0.80)
    )
    l2_r2 = add_pad(
        l1_right, (-0.25, -0.03, 1.02), (-18, -15, -32), (0.82, 0.82, 0.82)
    )

    # From l1_center
    l2_c1 = add_pad(
        l1_center, (0.30, 0.04, 1.00), (18, 28, -35), (0.78, 0.78, 0.78)
    )
    l2_c2 = add_pad(
        l1_center, (-0.28, -0.04, 0.98), (-25, -22, 40), (0.76, 0.76, 0.76)
    )

    # From l1_left
    l2_l1 = add_pad(
        l1_left, (-0.35, -0.02, 0.92), (-30, -28, -48), (0.78, 0.78, 0.78)
    )
    l2_l2 = add_pad(
        l1_left, (0.20, 0.04, 1.05), (22, 18, 28), (0.80, 0.80, 0.80)
    )

    # Layer 3: Tertiary canopy growth branching in 3D
    add_pad(l2_r1, (0.25, 0.01, 0.94), (20, 20, 30), (0.70, 0.70, 0.70))
    add_pad(l2_r1, (-0.20, 0.03, 1.00), (-12, -15, -40), (0.72, 0.72, 0.72))

    add_pad(l2_r2, (0.15, -0.02, 1.02), (15, 12, 22), (0.74, 0.74, 0.74))

    add_pad(l2_c1, (0.22, -0.03, 0.96), (25, 20, 48), (0.68, 0.68, 0.68))

    add_pad(l2_c2, (-0.22, 0.03, 0.94), (-20, -22, -45), (0.68, 0.68, 0.68))

    add_pad(l2_l1, (-0.28, 0.01, 0.90), (-25, -24, -32), (0.68, 0.68, 0.68))
    add_pad(l2_l1, (0.18, -0.02, 0.98), (20, 16, 42), (0.70, 0.70, 0.70))

    add_pad(l2_l2, (-0.15, 0.02, 1.00), (-15, -12, -22), (0.72, 0.72, 0.72))

    # Layer 4: Young terminal buds / small outer pads
    p_t1 = add_pad(l2_r1, (0.0, 0.0, 1.05), (10, 5, 10), (0.58, 0.58, 0.58))
    p_t2 = add_pad(l2_l1, (-0.12, 0.0, 0.92), (-20, -15, -18), (0.55, 0.55, 0.55))
    add_pad(p_t1, (0.12, 0.0, 0.88), (15, 15, 15), (0.52, 0.52, 0.52))
    add_pad(p_t2, (-0.10, 0.0, 0.86), (-15, -15, -15), (0.50, 0.50, 0.50))

    return transforms


def create_prickly_pear_mesh():
    """Build single combined mesh for the prickly pear cactus."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix in transforms:
        pad_bm = create_obovate_pad_bmesh()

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

    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Subdivision modifier for ultra-clean organic surface topology
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Plain white shader material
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
