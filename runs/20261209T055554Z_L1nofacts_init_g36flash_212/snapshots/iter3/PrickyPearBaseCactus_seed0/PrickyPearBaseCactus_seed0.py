import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    """Remove existing default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def create_pad_bmesh(is_root=False):
    """
    Generate a single Opuntia cactus pad mesh (cladode).
    Returns a bmesh object with wide, flat, oval geometry.
    - is_root=True: Flared base resting solidly on z=0 for trunk stability.
    - is_root=False: Pinched joint with an extended base plug (z < 0) to penetrate parent pads cleanly.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)

    for v in bm.verts:
        # Normalized height along sphere z: 0.0 (bottom pole) to 1.0 (top pole)
        t_val = (v.co.z + 1.0) / 2.0
        phi = math.atan2(v.co.y, v.co.x)

        # Skew height slightly upward so maximum width is in upper-middle (obovate shape)
        t_skewed = t_val**0.80
        z_centered = t_skewed * 2.0 - 1.0
        z_centered = max(-1.0, min(1.0, z_centered))

        # Basic smooth oval profile curve (rounded top dome, zero at top pole)
        env = math.sqrt(max(0.0, 1.0 - z_centered**2))

        if is_root:
            # Solid trunk base resting firmly at z=0
            if t_val < 0.25:
                factor = (0.25 - t_val) / 0.25
                env_eff = max(env, 0.45 + 0.15 * factor)
                taper = 0.75 + 0.35 * factor
            else:
                env_eff = env
                taper = 1.0

            width = 0.52 * env_eff * taper
            thick = 0.14 * env_eff * taper
            z_pos = max(0.0, (t_val - 0.02) / 0.98 * 1.35)
            y_bend = 0.02 * math.sin(math.pi * t_val)
        else:
            # Branch pad: broad oval body, pinched base joint, and a plug extending to z = -0.15
            if t_val < 0.20:
                factor = t_val / 0.20
                taper = 0.45 + 0.55 * factor
                env_eff = max(env, 0.30)
            else:
                taper = 1.0
                env_eff = env

            width = 0.48 * env_eff * taper
            thick = 0.11 * env_eff * taper
            z_pos = -0.15 + t_val * 1.40
            y_bend = 0.035 * math.sin(math.pi * t_val)

        v.co.x = width * math.cos(phi)
        v.co.y = thick * math.sin(phi) + y_bend
        v.co.z = z_pos

    return bm


def generate_pad_hierarchy():
    """Generate (world_matrix, is_root) tuples for the stacked prickly pear pads."""
    pad_specs = []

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
        return world_m

    # Base Root Pad (Trunk resting on ground)
    root_matrix = Matrix.Identity(4)
    pad_specs.append((root_matrix, True))

    # Layer 1: Main branches off root pad
    l1_center = add_pad(
        root_matrix, (0.0, 0.01, 1.08), (-3, -4, 5), (0.88, 0.88, 0.88)
    )
    pad_specs.append((l1_center, False))

    l1_right = add_pad(
        root_matrix, (0.24, -0.01, 0.95), (8, 26, -10), (0.84, 0.84, 0.84)
    )
    pad_specs.append((l1_right, False))

    l1_left = add_pad(
        root_matrix, (-0.24, -0.02, 0.95), (-6, -28, -5), (0.82, 0.82, 0.82)
    )
    pad_specs.append((l1_left, False))

    # Layer 2: Secondary branching
    # Off l1_right
    l2_r1 = add_pad(
        l1_right, (0.22, 0.01, 0.92), (10, 22, -8), (0.80, 0.80, 0.80)
    )
    pad_specs.append((l2_r1, False))

    l2_r2 = add_pad(
        l1_right, (-0.12, -0.02, 1.02), (-6, -12, 8), (0.80, 0.80, 0.80)
    )
    pad_specs.append((l2_r2, False))

    # Off l1_center
    l2_c1 = add_pad(
        l1_center, (0.20, 0.02, 0.98), (10, 16, -5), (0.78, 0.78, 0.78)
    )
    pad_specs.append((l2_c1, False))

    l2_c2 = add_pad(
        l1_center, (-0.20, -0.02, 0.98), (-8, -18, 8), (0.78, 0.78, 0.78)
    )
    pad_specs.append((l2_c2, False))

    # Off l1_left
    l2_l1 = add_pad(
        l1_left, (-0.22, 0.01, 0.90), (6, -24, -6), (0.78, 0.78, 0.78)
    )
    pad_specs.append((l2_l1, False))

    l2_l2 = add_pad(
        l1_left, (0.12, -0.01, 1.00), (-8, 14, 6), (0.78, 0.78, 0.78)
    )
    pad_specs.append((l2_l2, False))

    # Layer 3: Upper outer growth
    # Off l2_r1
    l3_r1a = add_pad(
        l2_r1, (0.18, 0.0, 0.90), (8, 18, -6), (0.72, 0.72, 0.72)
    )
    pad_specs.append((l3_r1a, False))

    l3_r1b = add_pad(
        l2_r1, (-0.14, 0.01, 0.98), (-4, -14, 6), (0.70, 0.70, 0.70)
    )
    pad_specs.append((l3_r1b, False))

    # Off l2_r2
    l3_r2a = add_pad(
        l2_r2, (0.04, -0.01, 1.02), (4, 10, -4), (0.72, 0.72, 0.72)
    )
    pad_specs.append((l3_r2a, False))

    # Off l2_c1
    l3_c1a = add_pad(
        l2_c1, (0.18, -0.01, 0.92), (8, 18, -4), (0.70, 0.70, 0.70)
    )
    pad_specs.append((l3_c1a, False))

    l3_c1b = add_pad(
        l2_c1, (-0.16, 0.01, 0.98), (-6, -14, 6), (0.70, 0.70, 0.70)
    )
    pad_specs.append((l3_c1b, False))

    # Off l2_c2
    l3_c2a = add_pad(
        l2_c2, (-0.18, 0.0, 0.92), (-8, -16, 5), (0.68, 0.68, 0.68)
    )
    pad_specs.append((l3_c2a, False))

    # Off l2_l1
    l3_l1a = add_pad(
        l2_l1, (-0.18, -0.01, 0.88), (6, -20, -5), (0.68, 0.68, 0.68)
    )
    pad_specs.append((l3_l1a, False))

    l3_l1b = add_pad(
        l2_l1, (0.12, 0.01, 0.96), (-6, 14, 8), (0.70, 0.70, 0.70)
    )
    pad_specs.append((l3_l1b, False))

    # Off l2_l2
    l3_l2a = add_pad(
        l2_l2, (-0.12, 0.0, 0.96), (4, -10, -4), (0.68, 0.68, 0.68)
    )
    pad_specs.append((l3_l2a, False))

    # Layer 4: Terminal top buds / small young pads
    pad_specs.append(
        (
            add_pad(l3_r1a, (0.10, 0.0, 0.92), (6, 14, -4), (0.55, 0.55, 0.55)),
            False,
        )
    )
    pad_specs.append(
        (
            add_pad(l3_c1a, (0.10, 0.0, 0.94), (6, 12, -3), (0.55, 0.55, 0.55)),
            False,
        )
    )
    pad_specs.append(
        (
            add_pad(
                l3_c2a, (-0.10, 0.0, 0.92), (-5, -12, 4), (0.55, 0.55, 0.55)
            ),
            False,
        )
    )
    pad_specs.append(
        (
            add_pad(
                l3_l1a, (-0.10, 0.0, 0.90), (5, -14, -3), (0.55, 0.55, 0.55)
            ),
            False,
        )
    )

    return pad_specs


def build_prickly_pear_object():
    """Assemble all pad meshes into a single smooth combined Blender object."""
    pad_specs = generate_pad_hierarchy()
    combined_bm = bmesh.new()

    for matrix, is_root in pad_specs:
        pad_bm = create_pad_bmesh(is_root=is_root)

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
                pass  # Ignore duplicate face creation if any

        pad_bm.free()

    combined_bm.normal_update()

    mesh = bpy.data.meshes.new("PricklyPearCactus_Mesh")
    combined_bm.to_mesh(mesh)
    combined_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(cactus_obj)

    # Subdivision Surface modifier for clean, ultra-smooth base geometry
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Enable smooth shading on mesh polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Assign clean plain white material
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
    build_prickly_pear_object()


if __name__ == "__main__":
    main()
