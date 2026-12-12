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

    # Layer 1: Primary branching from root pad
    l1_center = add_pad(
        root_matrix, (0.0, 0.02, 1.28), (-4, -5, 8), (0.90, 0.90, 0.90)
    )
    l1_right = add_pad(
        root_matrix, (0.34, -0.02, 1.12), (12, 32, -12), (0.85, 0.85, 0.85)
    )
    l1_left = add_pad(
        root_matrix, (-0.36, -0.04, 1.08), (-10, -34, -6), (0.82, 0.82, 0.82)
    )

    # Layer 2: Secondary branching
    l2_r1 = add_pad(
        l1_right, (0.30, 0.01, 1.10), (14, 26, -14), (0.78, 0.78, 0.78)
    )
    l2_r2 = add_pad(
        l1_right, (-0.12, -0.03, 1.25), (-8, -12, 10), (0.80, 0.80, 0.80)
    )

    l2_c1 = add_pad(
        l1_center, (0.28, 0.03, 1.16), (16, 20, -6), (0.76, 0.76, 0.76)
    )
    l2_c2 = add_pad(
        l1_center, (-0.26, -0.03, 1.14), (-14, -22, 12), (0.75, 0.75, 0.75)
    )

    l2_l1 = add_pad(
        l1_left, (-0.32, 0.02, 1.05), (8, -28, -10), (0.74, 0.74, 0.74)
    )
    l2_l2 = add_pad(
        l1_left, (0.16, -0.02, 1.22), (-12, 16, 8), (0.76, 0.76, 0.76)
    )

    # Layer 3: Upper outer growth
    add_pad(l2_r1, (0.22, 0.0, 1.12), (10, 22, -8), (0.65, 0.65, 0.65))
    add_pad(l2_r1, (-0.18, 0.02, 1.18), (-6, -16, 8), (0.68, 0.68, 0.68))

    add_pad(l2_r2, (0.05, -0.01, 1.26), (6, 12, -4), (0.70, 0.70, 0.70))

    add_pad(l2_c1, (0.22, -0.02, 1.10), (12, 22, -6), (0.64, 0.64, 0.64))
    add_pad(l2_c1, (-0.20, 0.02, 1.18), (-8, -15, 10), (0.66, 0.66, 0.66))

    add_pad(l2_c2, (-0.22, 0.0, 1.10), (-10, -20, 6), (0.64, 0.64, 0.64))

    add_pad(l2_l1, (-0.24, -0.02, 1.02), (10, -24, -8), (0.62, 0.62, 0.62))
    add_pad(l2_l1, (0.14, 0.02, 1.18), (-10, 18, 12), (0.65, 0.65, 0.65))

    add_pad(l2_l2, (-0.16, 0.0, 1.15), (6, -12, -6), (0.64, 0.64, 0.64))

    # Layer 4: Young top buds / small pads
    add_pad(l2_r2, (0.25, 0.01, 1.05), (15, 28, -12), (0.52, 0.52, 0.52))
    add_pad(l2_c2, (0.16, -0.01, 1.20), (8, 14, -6), (0.55, 0.55, 0.55))

    return transforms


def create_quad_pad_mesh(pad_bm):
    """Generate a clean quad-only Opuntia pad mesh from a subdivided box topology."""
    # Create base cube centered at origin
    bmesh.ops.create_cube(pad_bm, size=2.0)

    # Subdivide edges 3 times to create a high-quality all-quad box grid (384 quads)
    for _ in range(3):
        bmesh.ops.subdivide_edges(
            pad_bm, edges=pad_bm.edges, cuts=1, use_grid_fill=True
        )

    # Deform box grid into quad-sphere, then transform into paddle form
    for v in pad_bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x2, y2, z2 = x * x, y * y, z * z

        # Spherize quad cube mapping to remove polar artifacts/triangles
        sx = x * math.sqrt(max(0.0, 1.0 - y2 / 2.0 - z2 / 2.0 + (y2 * z2) / 3.0))
        sy = y * math.sqrt(max(0.0, 1.0 - x2 / 2.0 - z2 / 2.0 + (x2 * z2) / 3.0))
        sz = z * math.sqrt(max(0.0, 1.0 - x2 / 2.0 - y2 / 2.0 + (x2 * y2) / 3.0))

        # Normalized height 0.0 (base) to 1.0 (top)
        zn = (sz + 1.0) / 2.0

        # Opuntia paddle width profile (wide upper-middle, narrow base)
        w = math.sin(math.pi * (zn**0.6)) * (0.25 + 0.75 * zn)
        if zn < 0.15:
            w *= (zn / 0.15) ** 0.6 * 0.7 + 0.3

        # Thickness profile (flattened along Y axis)
        t = 0.20 * math.sin(math.pi * (zn**0.75)) * (1.0 - 0.3 * zn)
        if zn < 0.15:
            t *= (zn / 0.15) ** 0.6 * 0.7 + 0.3

        # Natural organic curvature along Y axis
        y_curve = 0.035 * math.sin(math.pi * zn)

        v.co.x = sx * w * 0.75
        v.co.y = sy * t + y_curve
        v.co.z = (zn**0.92) * 1.35


def create_prickly_pear_mesh():
    """Build the single combined quad mesh for the prickly pear cactus."""
    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for matrix in transforms:
        pad_bm = bmesh.new()
        create_quad_pad_mesh(pad_bm)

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

    combined_bm.normal_update()

    # Create Blender mesh object
    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Smooth subdivision modifier
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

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