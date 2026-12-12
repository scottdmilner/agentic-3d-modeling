import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def build_pad_bmesh():
    """Create a single bmesh representing a smooth obovate Opuntia pad."""
    bm = bmesh.new()
    # 32 u-segments, 20 v-segments for smooth surface curves
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)

    for v in bm.verts:
        # v.co ranges [-1, 1] on the unit sphere
        # zn goes from 0.0 (bottom pole) to 1.0 (top pole)
        zn = (v.co.z + 1.0) / 2.0

        # Obovate width profile: narrower rounded base, wide upper crown
        # Sphere topology natively forms rounded top dome & rounded base.
        # w_profile smoothly scales X to form the characteristic paddle shape.
        w_profile = 0.58 + 0.75 * zn - 0.38 * (zn**2)

        # Thickness profile: thin flattened oval cross section
        t_profile = 0.16 * (1.0 - 0.22 * zn)

        # Subtle organic curvature along Y axis
        y_bend = 0.025 * math.sin(math.pi * zn)

        # Apply shape transformations
        v.co.x = v.co.x * w_profile * 0.75
        v.co.y = v.co.y * t_profile + y_bend

        # Scale height to 1.25 and offset base downwards (z = -0.10) for solid joint overlap
        v.co.z = zn * 1.25 - 0.10

    bm.normal_update()
    return bm


def generate_pad_transforms():
    """Generate global matrices for a fully 3D branching prickly pear (Opuntia) plant."""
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

    # Base Root Pad (Trunk) - slight tilt for natural stance
    root_matrix = (
        Euler((math.radians(4), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    )
    transforms.append(root_matrix)

    # --- Layer 1: Primary 3D branching from root pad ---
    # Front-right branch
    l1_fr = add_pad(
        root_matrix, (0.28, 0.04, 0.92), (20, 28, -35), (0.86, 0.86, 0.86)
    )
    # Back-left branch
    l1_bl = add_pad(
        root_matrix, (-0.26, -0.05, 0.90), (-18, -30, 45), (0.85, 0.85, 0.85)
    )
    # Center-top branch
    l1_ct = add_pad(
        root_matrix, (0.0, 0.02, 0.98), (10, 6, 20), (0.88, 0.88, 0.88)
    )
    # Back-right branch
    l1_br = add_pad(
        root_matrix, (-0.08, -0.06, 0.94), (-24, -12, -60), (0.83, 0.83, 0.83)
    )

    # --- Layer 2: Secondary branching spreading into 3D volume ---
    # From l1_fr
    l2_fr1 = add_pad(
        l1_fr, (0.26, 0.03, 0.90), (18, 24, -45), (0.76, 0.76, 0.76)
    )
    l2_fr2 = add_pad(
        l1_fr, (-0.16, -0.02, 0.94), (-12, -18, 30), (0.75, 0.75, 0.75)
    )

    # From l1_bl
    l2_bl1 = add_pad(
        l1_bl, (-0.24, -0.04, 0.88), (-20, -28, 55), (0.75, 0.75, 0.75)
    )
    l2_bl2 = add_pad(
        l1_bl, (0.18, 0.03, 0.92), (14, 20, -25), (0.76, 0.76, 0.76)
    )

    # From l1_ct
    l2_ct1 = add_pad(
        l1_ct, (0.22, 0.03, 0.94), (16, 22, 40), (0.78, 0.78, 0.78)
    )
    l2_ct2 = add_pad(
        l1_ct, (-0.20, -0.03, 0.92), (-14, -20, -35), (0.77, 0.77, 0.77)
    )
    l2_ct3 = add_pad(
        l1_ct, (0.02, 0.01, 0.98), (6, -4, 10), (0.75, 0.75, 0.75)
    )

    # From l1_br
    l2_br1 = add_pad(
        l1_br, (-0.22, -0.04, 0.88), (-26, -16, -40), (0.73, 0.73, 0.73)
    )
    l2_br2 = add_pad(
        l1_br, (0.20, 0.02, 0.90), (18, 20, 50), (0.74, 0.74, 0.74)
    )

    # --- Layer 3: Upper outer growth ---
    l3_1 = add_pad(
        l2_fr1, (0.20, 0.02, 0.88), (12, 18, -35), (0.65, 0.65, 0.65)
    )
    l3_2 = add_pad(
        l2_fr1, (-0.15, -0.02, 0.92), (-8, -14, 25), (0.64, 0.64, 0.64)
    )

    l3_3 = add_pad(
        l2_bl1, (-0.20, -0.03, 0.86), (-16, -22, 45), (0.62, 0.62, 0.62)
    )
    l3_4 = add_pad(
        l2_bl2, (0.16, 0.02, 0.90), (10, 15, -20), (0.64, 0.64, 0.64)
    )

    l3_5 = add_pad(
        l2_ct1, (0.18, 0.03, 0.90), (14, 18, 30), (0.66, 0.66, 0.66)
    )
    l3_6 = add_pad(
        l2_ct2, (-0.18, -0.02, 0.90), (-12, -16, -30), (0.65, 0.65, 0.65)
    )
    l3_7 = add_pad(
        l2_ct3, (0.0, 0.0, 0.95), (4, 6, 8), (0.65, 0.65, 0.65)
    )

    l3_8 = add_pad(
        l2_br1, (-0.18, -0.03, 0.86), (-20, -14, -45), (0.62, 0.62, 0.62)
    )

    # --- Layer 4: Young top buds / small terminal pads ---
    add_pad(l3_1, (0.15, 0.01, 0.85), (10, 15, -20), (0.50, 0.50, 0.50))
    add_pad(l3_3, (-0.15, -0.02, 0.84), (-12, -16, 30), (0.48, 0.48, 0.48))
    add_pad(l3_5, (0.12, 0.02, 0.86), (8, 12, 20), (0.52, 0.52, 0.52))
    add_pad(l3_7, (0.0, 0.0, 0.90), (2, 4, 5), (0.50, 0.50, 0.50))

    return transforms


def create_prickly_pear_mesh():
    """Build the single combined mesh for the prickly pear cactus."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix in transforms:
        pad_bm = build_pad_bmesh()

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

    # Subdivision Surface modifier for clean smooth base mesh surface
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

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
