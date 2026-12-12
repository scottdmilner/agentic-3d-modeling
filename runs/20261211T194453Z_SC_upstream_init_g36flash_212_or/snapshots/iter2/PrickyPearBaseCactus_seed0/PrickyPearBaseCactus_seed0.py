import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing mesh objects and materials from the scene."""
    for obj in list(bpy.data.objects):
        if obj.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT'}:
            bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def build_pad_bmesh():
    """Creates a single flattened obovate Opuntia pad centered at base (0,0,0)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)

    for v in bm.verts:
        # z_orig ranges from -1.0 (bottom pole) to +1.0 (top pole)
        z_orig = v.co.z
        z_norm = (z_orig + 1.0) / 2.0  # 0.0 at base to 1.0 at top

        # Width expansion towards upper middle (obovate paddle shape)
        w_factor = 0.85 * (0.55 + 0.45 * z_norm)

        # Thickness flattening (thin flat paddle)
        t_factor = 0.22 * (0.75 + 0.25 * z_norm)

        v.co.x = v.co.x * w_factor
        v.co.y = v.co.y * t_factor
        # Shift base of sphere to Z=0.0 and height to ~1.5
        v.co.z = (z_orig + 1.0) * 0.75

    bm.normal_update()
    return bm


def get_pad_transforms():
    """Generates matrix transforms for stacked prickly pear pads."""
    transforms = []

    def add_child(parent_matrix, attach_pos, rot_deg, scale_xyz):
        trans_m = Matrix.Translation(Vector(attach_pos))
        rot_m = Euler(
            (
                math.radians(rot_deg[0]),
                math.radians(rot_deg[1]),
                math.radians(rot_deg[2]),
            ),
            "XYZ",
        ).to_matrix().to_4x4()
        scale_m = Matrix.Diagonal(
            (scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0)
        )

        local_m = trans_m @ rot_m @ scale_m
        world_m = parent_matrix @ local_m
        transforms.append(world_m)
        return world_m

    # Base Root Pad
    root_m = Matrix.Identity(4)
    transforms.append(root_m)

    # Layer 1 (Primary branches from root pad)
    # Attachment heights (~1.1 to 1.3) sink child bases inside parent for solid joints
    l1_c = add_child(root_m, (0.05, 0.02, 1.30), (-2, 6, -3), (0.92, 0.92, 0.92))
    l1_l = add_child(root_m, (-0.42, -0.02, 1.15), (-6, -28, 10), (0.88, 0.88, 0.88))
    l1_r = add_child(root_m, (0.45, 0.01, 1.10), (8, 30, -12), (0.85, 0.85, 0.85))

    # Layer 2 (Secondary branching)
    l2_l1 = add_child(l1_l, (-0.38, 0.02, 1.12), (5, -32, 14), (0.82, 0.82, 0.82))
    l2_l2 = add_child(l1_l, (0.22, -0.03, 1.25), (-8, 12, -6), (0.80, 0.80, 0.80))

    l2_c1 = add_child(l1_c, (-0.32, 0.01, 1.22), (-10, -18, -8), (0.84, 0.84, 0.84))
    l2_c2 = add_child(l1_c, (0.34, -0.02, 1.20), (12, 22, 10), (0.82, 0.82, 0.82))

    l2_r1 = add_child(l1_r, (-0.18, 0.02, 1.24), (-6, -14, 8), (0.78, 0.78, 0.78))
    l2_r2 = add_child(l1_r, (0.36, -0.01, 1.08), (10, 32, -15), (0.80, 0.80, 0.80))

    # Layer 3 (Upper growth & top pads)
    add_child(l2_l1, (-0.30, 0.0, 1.10), (8, -25, 10), (0.72, 0.72, 0.72))
    add_child(l2_l1, (0.20, -0.02, 1.18), (-6, 15, -8), (0.70, 0.70, 0.70))

    add_child(l2_l2, (0.02, 0.02, 1.25), (4, 5, -2), (0.74, 0.74, 0.74))

    add_child(l2_c1, (-0.22, 0.01, 1.18), (-12, -15, 6), (0.72, 0.72, 0.72))
    add_child(l2_c1, (0.22, -0.01, 1.20), (8, 18, -10), (0.70, 0.70, 0.70))

    add_child(l2_c2, (0.05, 0.02, 1.22), (-4, 8, 4), (0.72, 0.72, 0.72))

    add_child(l2_r1, (0.22, -0.02, 1.15), (10, 20, -8), (0.70, 0.70, 0.70))
    add_child(l2_r2, (0.28, 0.01, 1.05), (12, 28, -12), (0.68, 0.68, 0.68))

    # Small top young buds
    add_child(l2_c2, (-0.25, -0.01, 1.12), (-10, -22, 12), (0.55, 0.55, 0.55))
    add_child(l2_r2, (-0.15, 0.02, 1.18), (-8, -10, 6), (0.58, 0.58, 0.58))

    return transforms


def generate_cactus_mesh():
    clear_scene()

    pad_template_bm = build_pad_bmesh()
    transforms = get_pad_transforms()

    combined_bm = bmesh.new()

    for matrix in transforms:
        # Create a transformed copy of the base pad bmesh
        vert_map = {}
        for v in pad_template_bm.verts:
            world_co = matrix @ v.co
            vert_map[v] = combined_bm.verts.new(world_co)

        for f in pad_template_bm.faces:
            face_verts = [vert_map[v] for v in f.verts]
            try:
                new_f = combined_bm.faces.new(face_verts)
                new_f.smooth = True
            except ValueError:
                pass

    pad_template_bm.free()
    combined_bm.normal_update()

    # Create Object
    mesh = bpy.data.meshes.new("PricklyPearBaseMesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Move bottom of root pad to origin ground
    cactus_obj.location.z = 0.0

    # Add Subdivision Surface modifier for clean smooth geometry structure
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Assign clean white material
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.40

    cactus_obj.data.materials.append(mat)
    return cactus_obj


if __name__ == "__main__":
    generate_cactus_mesh()