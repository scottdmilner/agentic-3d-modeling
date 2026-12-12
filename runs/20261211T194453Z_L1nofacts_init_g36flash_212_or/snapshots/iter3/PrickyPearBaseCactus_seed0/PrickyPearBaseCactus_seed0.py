import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_pad_mesh_template(is_root=False):
    """Create a bmesh template for an Opuntia (prickly pear) paddle segment.
    
    If is_root=True, the base flares out into a thick trunk and is truncated at Z=0
    to form a flat, stable grounding base.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=22, radius=1.0)

    for v in bm.verts:
        x_s, y_s, z_s = v.co.x, v.co.y, v.co.z
        zn = (z_s + 1.0) / 2.0  # 0.0 at bottom pole, 1.0 at top pole

        if is_root:
            # Broad flared trunk base for stability
            base_expand = max(0.0, 1.0 - zn / 0.45) ** 1.2
            w_m = (
                0.46 * (0.22 + 0.78 * math.sin(zn * math.pi * 0.68))
                + 0.18 * base_expand
            )
            t_m = (
                0.085 * (0.55 + 0.45 * (1.0 - zn**0.6))
                + 0.14 * base_expand
            )
            y_bend = 0.01 * math.sin(zn * math.pi) * (1.0 - base_expand)
        else:
            # Standard flat, pinched-base paddle
            w_m = 0.46 * (0.22 + 0.78 * math.sin(zn * math.pi * 0.68))
            t_m = 0.085 * (0.55 + 0.45 * (1.0 - zn**0.6))
            y_bend = 0.02 * math.sin(zn * math.pi)

        v.co.x = x_s * w_m
        v.co.y = y_s * t_m + y_bend
        v.co.z = zn

    if is_root:
        # Truncate the bottom tip to create a flat, solid base cap on the ground plane
        res = bmesh.ops.bisect_plane(
            bm,
            geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=Vector((0.0, 0.0, 0.08)),
            plane_no=Vector((0.0, 0.0, -1.0)),
            clear_outer=True,
        )
        cut_edges = [
            e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)
        ]
        if cut_edges:
            bmesh.ops.edgenet_prepare(bm, edges=cut_edges)
            bmesh.ops.contextual_create(bm, geom=cut_edges)

        # Shift down so the flat cut base sits at Z = 0.0
        for v in bm.verts:
            v.co.z -= 0.08

    return bm


def generate_pad_transforms():
    """Generate connected parent-child hierarchy matrix transforms for prickly pear pads.
    
    Rotations include diverse Z-axis (yaw) angles to fan out upper pads into a full 3D silhouette.
    """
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

    # Base Root Pad (Trunk) - index 0
    root_matrix = Matrix.Diagonal((1.0, 1.0, 1.1, 1.0))
    transforms.append(root_matrix)

    # Layer 1: Primary branching from root pad top and shoulders (fanned in 3D)
    l1_center = add_pad(
        root_matrix, (0.0, 0.0, 0.82), (12, -4, 25), (0.86, 0.86, 0.86)
    )
    l1_right = add_pad(
        root_matrix, (0.22, -0.03, 0.76), (-18, -32, -35), (0.84, 0.84, 0.84)
    )
    l1_left = add_pad(
        root_matrix, (-0.22, 0.03, 0.74), (22, 30, 45), (0.82, 0.82, 0.82)
    )

    # Layer 2: Secondary branching (varied yaw angles)
    # From l1_center
    l2_c_top = add_pad(
        l1_center, (0.0, 0.02, 0.86), (-15, -6, -20), (0.80, 0.80, 0.80)
    )
    l2_c_right = add_pad(
        l1_center, (0.20, -0.02, 0.78), (25, -24, 40), (0.78, 0.78, 0.78)
    )
    l2_c_left = add_pad(
        l1_center, (-0.20, 0.02, 0.76), (-20, 26, -45), (0.76, 0.76, 0.76)
    )

    # From l1_right
    l2_r_out = add_pad(
        l1_right, (0.21, -0.02, 0.76), (22, -28, -25), (0.76, 0.76, 0.76)
    )
    l2_r_in = add_pad(
        l1_right, (-0.16, 0.02, 0.82), (-14, 16, 30), (0.75, 0.75, 0.75)
    )

    # From l1_left
    l2_l_out = add_pad(
        l1_left, (-0.21, 0.02, 0.74), (-24, 28, 30), (0.75, 0.75, 0.75)
    )
    l2_l_in = add_pad(
        l1_left, (0.16, -0.02, 0.80), (16, -18, -35), (0.74, 0.74, 0.74)
    )

    # Layer 3: Upper outer growth spreading outward in space
    add_pad(l2_c_top, (0.16, 0.02, 0.80), (18, -20, 35), (0.68, 0.68, 0.68))
    add_pad(l2_c_top, (-0.16, -0.02, 0.82), (-16, 18, -30), (0.66, 0.66, 0.66))

    add_pad(l2_r_out, (0.18, -0.02, 0.74), (-20, -22, 25), (0.64, 0.64, 0.64))
    add_pad(l2_r_out, (-0.14, 0.02, 0.80), (12, 14, -40), (0.65, 0.65, 0.65))

    add_pad(l2_r_in, (0.02, 0.0, 0.84), (15, -10, 20), (0.66, 0.66, 0.66))

    add_pad(l2_l_out, (-0.18, 0.02, 0.72), (22, 24, -25), (0.63, 0.63, 0.63))
    add_pad(l2_l_out, (0.14, -0.02, 0.78), (-12, -16, 35), (0.64, 0.64, 0.64))

    add_pad(l2_l_in, (-0.02, 0.0, 0.83), (-15, 10, -20), (0.65, 0.65, 0.65))

    # Layer 4: Young top buds
    add_pad(l2_c_right, (0.0, 0.0, 0.84), (12, -12, -15), (0.55, 0.55, 0.55))
    add_pad(l2_c_left, (0.0, 0.0, 0.84), (-12, 12, 15), (0.55, 0.55, 0.55))

    return transforms


def create_prickly_pear_mesh():
    """Build the single combined mesh for the prickly pear cactus."""
    root_template = create_pad_mesh_template(is_root=True)
    pad_template = create_pad_mesh_template(is_root=False)

    transforms = generate_pad_transforms()
    combined_bm = bmesh.new()

    for idx, matrix in enumerate(transforms):
        template = root_template if idx == 0 else pad_template
        vert_map = {}
        for v in template.verts:
            world_co = matrix @ v.co
            vert_map[v] = combined_bm.verts.new(world_co)

        for f in template.faces:
            face_verts = [vert_map[v] for v in f.verts]
            try:
                new_f = combined_bm.faces.new(face_verts)
                new_f.smooth = True
            except ValueError:
                pass

    root_template.free()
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
