import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_single_pad_bmesh():
    """Build a clean quad-only bmesh paddle (Opuntia pad) deformed from a subdivided cube."""
    bm = bmesh.new()

    # Start from a unit cube [-0.5, 0.5]^3
    bmesh.ops.create_cube(bm, size=1.0)

    # Subdivide cube 3 times to create a grid of 384 pure quad faces with no poles
    for _ in range(3):
        edges = list(bm.edges)
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)

    # Deform cube vertices into a flat, rounded prickly pear (Opuntia) paddle
    for v in bm.verts:
        x0, y0, z0 = v.co.x, v.co.y, v.co.z
        u = z0 + 0.5  # Normalized Z height from 0.0 (bottom) to 1.0 (top)

        # Base stem neck constraint (tapering joint at attachment point)
        if u < 0.25:
            neck = 0.38 + 0.62 * (u / 0.25) ** 0.75
        else:
            neck = 1.0

        # Wide rounded top arch profile (prevents leaf/diamond shape)
        if u > 0.60:
            t_top = (u - 0.60) / 0.40
            top_arch = math.sqrt(max(0.001, 1.0 - t_top**2))
        else:
            top_arch = 1.0

        # Paddle width profile
        w = 1.15 * neck * top_arch

        # Thickness profile (flattened paddle along Y axis)
        t = (0.24 + 0.08 * (1.0 - u)) * (top_arch**0.5)

        # Organic curvature along Y axis
        y_curve = 0.03 * math.sin(math.pi * u)

        # Z height with top arching
        z_pos = u * 1.35 - 0.12 * (1.0 - top_arch) * (abs(x0) * 2.0)

        # Extend base slightly downward (-0.08) to ensure deep insertion into parent pads
        v.co.x = x0 * w
        v.co.y = y0 * t + y_curve
        v.co.z = z_pos - 0.08

    bm.normal_update()
    return bm


def generate_pad_transforms():
    """Generate local and global 3D transforms for a volumetric prickly pear tree."""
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

    # Base Root Pad (Trunk) at origin
    root_matrix = Matrix.Identity(4)
    transforms.append(root_matrix)

    # Layer 1: Primary branching in 3D (pitch, roll, and yaw rotation around Z)
    l1_center = add_pad(
        root_matrix, (0.0, 0.0, 1.08), (12, -5, 22), (0.88, 0.88, 0.88)
    )
    l1_right = add_pad(
        root_matrix, (0.32, 0.02, 0.95), (-8, 28, -35), (0.85, 0.85, 0.85)
    )
    l1_left = add_pad(
        root_matrix, (-0.32, -0.02, 0.95), (15, -30, 40), (0.82, 0.82, 0.82)
    )

    # Layer 2: Secondary branching extending outward and in depth
    # From l1_right
    l2_r1 = add_pad(
        l1_right, (0.28, 0.0, 0.95), (18, 22, -25), (0.80, 0.80, 0.80)
    )
    l2_r2 = add_pad(
        l1_right, (-0.12, 0.0, 1.05), (-12, -15, 30), (0.78, 0.78, 0.78)
    )

    # From l1_center
    l2_c1 = add_pad(
        l1_center, (0.26, 0.0, 1.00), (14, 18, -40), (0.78, 0.78, 0.78)
    )
    l2_c2 = add_pad(
        l1_center, (-0.25, 0.0, 0.98), (-16, -20, 35), (0.76, 0.76, 0.76)
    )

    # From l1_left
    l2_l1 = add_pad(
        l1_left, (-0.28, 0.0, 0.92), (10, -25, -30), (0.76, 0.76, 0.76)
    )
    l2_l2 = add_pad(
        l1_left, (0.15, 0.0, 1.02), (-14, 16, 25), (0.75, 0.75, 0.75)
    )

    # Layer 3: Outer crown growth
    l3_r1_a = add_pad(
        l2_r1, (0.22, 0.0, 0.92), (12, 20, -20), (0.70, 0.70, 0.70)
    )
    add_pad(l2_r1, (-0.18, 0.0, 0.98), (-10, -18, 25), (0.68, 0.68, 0.68))

    add_pad(l2_r2, (0.05, 0.0, 1.02), (8, 12, -30), (0.72, 0.72, 0.72))

    l3_c1_a = add_pad(
        l2_c1, (0.20, 0.0, 0.94), (15, 22, 25), (0.68, 0.68, 0.68)
    )
    add_pad(l2_c1, (-0.18, 0.0, 0.98), (-12, -16, -35), (0.68, 0.68, 0.68))

    l3_c2_a = add_pad(
        l2_c2, (-0.20, 0.0, 0.92), (-14, -22, 20), (0.66, 0.66, 0.66)
    )

    l3_l1_a = add_pad(
        l2_l1, (-0.22, 0.0, 0.90), (12, -22, -25), (0.65, 0.65, 0.65)
    )
    add_pad(l2_l1, (0.14, 0.0, 0.98), (-10, 18, 30), (0.66, 0.66, 0.66))

    add_pad(l2_l2, (-0.16, 0.0, 0.95), (6, -12, -15), (0.64, 0.64, 0.64))

    # Layer 4: Upper small pads / buds
    add_pad(l3_r1_a, (0.0, 0.0, 0.95), (10, 15, -15), (0.50, 0.50, 0.50))
    add_pad(l3_c1_a, (0.12, 0.0, 0.90), (15, 20, 20), (0.52, 0.52, 0.52))
    add_pad(l3_c2_a, (-0.10, 0.0, 0.90), (-12, -18, -20), (0.50, 0.50, 0.50))
    add_pad(l3_l1_a, (0.0, 0.0, 0.92), (8, -12, 15), (0.48, 0.48, 0.48))

    return transforms


def create_prickly_pear_mesh():
    """Assemble the single combined mesh for the prickly pear cactus."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    # Pre-generate prototype quad pad mesh
    pad_proto = create_single_pad_bmesh()

    for matrix in transforms:
        vert_map = {}
        for v in pad_proto.verts:
            world_co = matrix @ v.co
            vert_map[v] = combined_bm.verts.new(world_co)

        for f in pad_proto.faces:
            face_verts = [vert_map[v] for v in f.verts]
            try:
                new_f = combined_bm.faces.new(face_verts)
                new_f.smooth = True
            except ValueError:
                pass  # Ignore duplicates

    pad_proto.free()

    # Recalculate mesh normals
    combined_bm.normal_update()

    # Create Blender mesh object
    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Enable smooth shading on faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for clean smooth geometry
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
