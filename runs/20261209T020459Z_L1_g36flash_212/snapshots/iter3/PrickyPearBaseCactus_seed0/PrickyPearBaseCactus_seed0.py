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
    """Generate global matrices for a cleanly branched, stacked Opuntia cactus structure."""
    transforms = []

    def add_pad(parent_matrix, attach_pos, rot_euler_deg, scale_vec):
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
        scale_m = Matrix.Diagonal(
            (scale_vec[0], scale_vec[1], scale_vec[2], 1.0)
        )

        local_m = trans_m @ rot_m @ scale_m
        world_m = parent_matrix @ local_m if parent_matrix is not None else local_m
        transforms.append(world_m)
        return world_m

    # 1. Base Trunk (anchors the entire structure)
    trunk_base = add_pad(
        None, (0.0, 0.0, 0.0), (0, 0, 0), (1.35, 1.25, 1.35)
    )
    trunk_top = add_pad(
        trunk_base, (0.0, 0.0, 0.86), (3, -2, 4), (1.15, 1.05, 1.15)
    )

    # 2. Main Level 1 Branching (fanning out horizontally and vertically)
    l1_left = add_pad(
        trunk_top, (-0.36, 0.02, 0.82), (10, -34, -12), (0.95, 0.90, 0.95)
    )
    l1_center = add_pad(
        trunk_top, (0.0, -0.02, 0.90), (-5, 4, 6), (1.0, 0.90, 1.0)
    )
    l1_right = add_pad(
        trunk_top, (0.36, 0.01, 0.82), (-8, 32, 14), (0.95, 0.90, 0.95)
    )

    # 3. Level 2 Branching
    # Left branch sub-pads
    l2_l_outer = add_pad(
        l1_left, (-0.32, -0.02, 0.80), (12, -36, -15), (0.85, 0.85, 0.85)
    )
    l2_l_inner = add_pad(
        l1_left, (0.22, 0.02, 0.86), (-6, 18, 10), (0.85, 0.85, 0.85)
    )

    # Center branch sub-pads
    l2_c_left = add_pad(
        l1_center, (-0.28, -0.01, 0.86), (-8, -24, 8), (0.85, 0.85, 0.85)
    )
    l2_c_right = add_pad(
        l1_center, (0.28, 0.01, 0.86), (8, 24, -6), (0.88, 0.85, 0.88)
    )

    # Right branch sub-pads
    l2_r_inner = add_pad(
        l1_right, (-0.22, -0.02, 0.86), (5, -16, -8), (0.85, 0.85, 0.85)
    )
    l2_r_outer = add_pad(
        l1_right, (0.32, 0.02, 0.80), (-10, 36, 18), (0.85, 0.85, 0.85)
    )

    # 4. Level 3 Outer Spreading Pads
    l3_lo_1 = add_pad(
        l2_l_outer, (-0.28, 0.01, 0.80), (8, -28, -10), (0.75, 0.80, 0.75)
    )
    l3_lo_2 = add_pad(
        l2_l_outer, (0.18, -0.01, 0.85), (-5, 14, 8), (0.72, 0.80, 0.72)
    )

    l3_li_1 = add_pad(
        l2_l_inner, (-0.05, 0.01, 0.88), (4, -8, 5), (0.75, 0.80, 0.75)
    )

    l3_cl_1 = add_pad(
        l2_c_left, (-0.24, -0.01, 0.84), (-6, -20, 10), (0.75, 0.80, 0.75)
    )
    l3_cl_2 = add_pad(
        l2_c_left, (0.20, 0.01, 0.88), (6, 16, -6), (0.72, 0.80, 0.72)
    )

    l3_cr_1 = add_pad(
        l2_c_right, (0.24, -0.01, 0.84), (8, 22, -8), (0.75, 0.80, 0.75)
    )

    l3_ro_1 = add_pad(
        l2_r_outer, (0.28, -0.01, 0.80), (-8, 30, 12), (0.75, 0.80, 0.75)
    )
    l3_ro_2 = add_pad(
        l2_r_outer, (-0.18, 0.01, 0.85), (5, -14, -6), (0.72, 0.80, 0.72)
    )

    # 5. Level 4 Terminal Young Buds at Tips
    add_pad(l3_lo_1, (0.0, 0.0, 0.84), (2, -12, -4), (0.50, 0.75, 0.50))
    add_pad(l3_cl_1, (-0.08, 0.0, 0.84), (-4, -15, 5), (0.48, 0.75, 0.48))
    add_pad(l3_cr_1, (0.08, 0.0, 0.84), (4, 15, -5), (0.48, 0.75, 0.48))
    add_pad(l3_ro_1, (0.0, 0.0, 0.84), (-2, 12, 4), (0.50, 0.75, 0.50))

    return transforms


def build_single_pad_bmesh():
    """Create a normalized obovate flat paddle mesh (local height Z=0 to 1)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=28, v_segments=20, radius=0.5
    )

    for v in bm.verts:
        # Move base of sphere to Z = 0.0 (Z spans 0.0 to 1.0)
        v.co.z += 0.5
        t = max(0.0, min(1.0, v.co.z))

        # Obovate paddle width curve (narrow base neck, wide upper body)
        w_factor = 0.22 + 0.88 * math.sin(math.pi * (t**0.65))

        # Flat blade thickness (thicker near joint base, thinner near rim)
        t_factor = 0.18 * (1.0 - 0.35 * t)

        # Subtle natural curve
        y_curve = 0.03 * math.sin(math.pi * t)

        v.co.x *= w_factor
        v.co.y = v.co.y * t_factor + y_curve
        # Slightly extend base downwards to guarantee seamless joint overlap
        v.co.z = (v.co.z - 0.05) * 1.05

    return bm


def create_prickly_pear_mesh():
    """Combine transformed pad meshes into a single structured prickly pear object."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix in transforms:
        pad_bm = build_single_pad_bmesh()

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

    # Smooth surface modeling modifier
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
