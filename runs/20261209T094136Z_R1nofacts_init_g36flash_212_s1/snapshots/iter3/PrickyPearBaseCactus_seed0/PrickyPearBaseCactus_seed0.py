import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_obovate_pad_bmesh(u_segments=32, v_segments=24):
    """
    Create a single Opuntia (prickly pear) pad mesh with a smooth, flat oval paddle shape.
    It features a rounded top dome, slightly narrower base, and thin profile.
    The local origin (0,0,0) is situated at the bottom connection tip.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=u_segments, v_segments=v_segments, radius=1.0
    )

    for v in bm.verts:
        # Normalized Z from -1.0 (bottom pole) to 1.0 (top pole)
        z_norm = v.co.z

        # Width profile along X: smooth broad oval, slightly wider in upper middle
        w_x = 0.62 * (1.0 + 0.22 * z_norm - 0.08 * (z_norm**2))

        # Flattened paddle thickness along Y: thinner at outer rim, slightly thicker center
        t_y = 0.13 * (1.0 - 0.20 * (v.co.x**2))

        # Apply shape scaling
        v.co.x = v.co.x * w_x
        v.co.y = v.co.y * t_y

        # Scale height so pad spans Z from 0.0 at base tip to ~1.30 at top dome
        v.co.z = (z_norm + 1.0) * 0.65

    return bm


def get_pad_rim_point(u):
    """
    Given u in [-0.85, 0.85] representing position along the upper rim curve of a parent pad.
    Returns local Vector(x, y, z) on parent rim, slightly inset so child pads overlap cleanly.
    """
    x = u * 0.52
    z = 1.20 - 0.38 * (u**2)
    y = 0.0
    return Vector((x, y, z))


def generate_pad_transforms():
    """
    Generate parent-child transform hierarchy for an open, well-branched 3D Opuntia cactus.
    Pads branch outwards laterally from parent rim edges with clean overlap.
    """
    transforms = []

    def make_transform(parent_matrix, u_rim, rot_euler_deg, scale):
        attach_pos = get_pad_rim_point(u_rim)
        trans_m = Matrix.Translation(attach_pos)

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

    # Base Root Pad (Trunk)
    root_rot = (
        Euler(
            (math.radians(4), math.radians(0), math.radians(0)),
            "XYZ",
        )
        .to_matrix()
        .to_4x4()
    )
    root_matrix = root_rot
    transforms.append(root_matrix)

    # Layer 1: Primary lateral branching from root top rim (3 main branches)
    l1_left = make_transform(root_matrix, -0.55, (12, 28, -15), 0.85)
    l1_center = make_transform(root_matrix, 0.05, (-10, -5, 12), 0.88)
    l1_right = make_transform(root_matrix, 0.58, (10, -30, 18), 0.84)

    # Layer 2: Secondary branching spreading out in 3D space
    l2_l_out = make_transform(l1_left, -0.50, (8, 22, -10), 0.75)
    l2_l_in = make_transform(l1_left, 0.40, (-12, -14, 15), 0.72)

    l2_c_left = make_transform(l1_center, -0.48, (-8, 18, -12), 0.76)
    l2_c_right = make_transform(l1_center, 0.48, (12, -18, 14), 0.78)

    l2_r_in = make_transform(l1_right, -0.38, (-10, 14, -8), 0.74)
    l2_r_out = make_transform(l1_right, 0.52, (8, -24, 12), 0.75)

    # Layer 3: Terminal outer pads cleanly attached to rim edges
    make_transform(l2_l_out, -0.30, (6, 14, -8), 0.58)
    make_transform(l2_l_out, 0.35, (-6, -10, 10), 0.54)

    make_transform(l2_c_left, -0.20, (-4, 10, -5), 0.55)
    make_transform(l2_c_right, 0.25, (5, -12, 8), 0.56)

    make_transform(l2_r_out, 0.15, (4, -15, 10), 0.55)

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

    # Subdivision modifier for clean organic smooth surface
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Smooth shading setup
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
