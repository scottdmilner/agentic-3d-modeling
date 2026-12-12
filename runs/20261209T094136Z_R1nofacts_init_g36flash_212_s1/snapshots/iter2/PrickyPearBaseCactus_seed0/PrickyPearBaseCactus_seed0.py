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
    Create a single Opuntia (prickly pear) pad mesh with an obovate shape:
    wide and rounded in the upper half, gently tapering to a narrower stem base.
    The local origin (0,0,0) is situated at the bottom connection tip.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=u_segments, v_segments=v_segments, radius=1.0
    )

    for v in bm.verts:
        # Normalized height t from 0.0 (bottom pole) to 1.0 (top pole)
        t = (v.co.z + 1.0) / 2.0

        # Obovate shape envelope along Z
        env = math.sin(math.pi * (t**0.65)) if t > 0 else 0.0

        # Broad flat paddle width (X axis)
        w_factor = env * (0.40 + 0.60 * t) * 1.10

        # Thin paddle thickness (Y axis) with slight middle spine thickness
        dist_x = abs(v.co.x)
        spine = 1.0 - 0.3 * min(dist_x, 1.0)
        t_factor = env * 0.16 * spine

        # Apply spatial deformations
        v.co.x = v.co.x * w_factor
        v.co.y = v.co.y * t_factor

        # Scale height and place bottom attachment tip slightly below origin (Z = -0.06)
        v.co.z = t * 1.35 - 0.06

    return bm


def get_pad_rim_point(u):
    """
    Given u in [-0.85, 0.85] representing position along the upper rim curve of a parent pad:
    u = 0.0 -> top center
    u > 0   -> top right edge
    u < 0   -> top left edge
    Returns local Vector(x, y, z) on parent rim.
    """
    x = u * 0.58
    z = 1.25 - 0.35 * (u**2)
    y = 0.0
    return Vector((x, y, z))


def generate_pad_transforms():
    """
    Generate parent-child transform hierarchy for a 3D branching Opuntia cactus.
    Pads branch sequentially from top rim edge points of parent pads.
    All pads remain upright (vertical-dominant), fanning out naturally.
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

    # Base Root Pad (Trunk) standing upright at origin
    root_rot = (
        Euler(
            (math.radians(3), math.radians(-2), math.radians(0)),
            "XYZ",
        )
        .to_matrix()
        .to_4x4()
    )
    root_matrix = root_rot
    transforms.append(root_matrix)

    # Layer 1: Primary branches from root pad top rim
    l1_left = make_transform(root_matrix, -0.55, (6, 22, -12), 0.85)
    l1_center = make_transform(root_matrix, 0.05, (-8, -2, 10), 0.88)
    l1_right = make_transform(root_matrix, 0.58, (8, -24, 14), 0.84)

    # Layer 2: Secondary branching from Layer 1 pads
    l2_l_outer = make_transform(l1_left, -0.50, (5, 18, -10), 0.78)
    l2_l_inner = make_transform(l1_left, 0.35, (-6, -10, 12), 0.76)

    l2_c_left = make_transform(l1_center, -0.48, (-5, 14, -15), 0.78)
    l2_c_right = make_transform(l1_center, 0.48, (7, -15, 15), 0.80)

    l2_r_inner = make_transform(l1_right, -0.38, (-8, 12, -10), 0.76)
    l2_r_outer = make_transform(l1_right, 0.52, (6, -20, 8), 0.77)

    # Layer 3: Tertiary branching (Canopy spreading in 3D)
    l3_l1 = make_transform(l2_l_outer, -0.45, (4, 15, -8), 0.68)
    l3_l2 = make_transform(l2_l_outer, 0.30, (-5, -8, 10), 0.65)

    l3_l3 = make_transform(l2_l_inner, 0.10, (6, 4, -5), 0.66)

    l3_c1 = make_transform(l2_c_left, -0.40, (-4, 12, -6), 0.68)
    l3_c2 = make_transform(l2_c_left, 0.35, (5, -10, 8), 0.66)

    l3_c3 = make_transform(l2_c_right, -0.35, (6, 10, -8), 0.67)
    l3_c4 = make_transform(l2_c_right, 0.42, (-4, -14, 6), 0.68)

    l3_r1 = make_transform(l2_r_inner, -0.15, (-5, -4, 5), 0.65)

    l3_r2 = make_transform(l2_r_outer, -0.30, (4, 8, -6), 0.66)
    l3_r3 = make_transform(l2_r_outer, 0.45, (-6, -15, 8), 0.67)

    # Layer 4: Young terminal pads and top rim buds
    make_transform(l3_l1, -0.20, (3, 8, -5), 0.52)
    make_transform(l3_l1, 0.35, (-4, -6, 6), 0.48)

    make_transform(l3_c1, 0.00, (2, 2, 0), 0.50)
    make_transform(l3_c2, -0.25, (-3, 6, -4), 0.48)
    make_transform(l3_c4, 0.20, (4, -8, 5), 0.52)

    make_transform(l3_r3, -0.30, (-2, 7, -4), 0.49)
    make_transform(l3_r3, 0.25, (3, -9, 6), 0.50)

    # Small terminal buds/fruit nodes on upper rims
    make_transform(l3_l2, 0.00, (0, 0, 0), 0.38)
    make_transform(l3_c3, 0.00, (0, 0, 0), 0.36)
    make_transform(l3_r2, 0.00, (0, 0, 0), 0.37)
    make_transform(l3_r1, 0.00, (0, 0, 0), 0.35)
    make_transform(l3_l3, 0.00, (0, 0, 0), 0.36)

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

    # Subdivision modifier for clean organic surface flow
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Smooth shading setup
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
