import math
import bmesh
import bpy


def clear_scene():
    """Remove default objects, meshes, and materials."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def create_materials():
    """Create cream/beige and dark charcoal materials."""
    # Upper Disc - Light Cream/Beige
    mat_cream = bpy.data.materials.new(name="Cream_Beige_Wood")
    mat_cream.use_nodes = True
    nodes_cream = mat_cream.node_tree.nodes
    bsdf_cream = nodes_cream.get("Principled BSDF")
    if bsdf_cream:
        bsdf_cream.inputs["Base Color"].default_value = (0.87, 0.81, 0.71, 1.0)
        bsdf_cream.inputs["Roughness"].default_value = 0.35

    # Base Disc - Dark Charcoal
    mat_charcoal = bpy.data.materials.new(name="Dark_Charcoal_Base")
    mat_charcoal.use_nodes = True
    nodes_charcoal = mat_charcoal.node_tree.nodes
    bsdf_charcoal = nodes_charcoal.get("Principled BSDF")
    if bsdf_charcoal:
        bsdf_charcoal.inputs["Base Color"].default_value = (0.07, 0.07, 0.08, 1.0)
        bsdf_charcoal.inputs["Roughness"].default_value = 0.42

    return mat_cream, mat_charcoal


def create_upper_disc():
    """Construct the cream/beige upper oval disc with concentric zen/tree-ring patterns."""
    mesh = bpy.data.meshes.new("UpperDiscMesh")
    obj = bpy.data.objects.new("Upper_Disc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    A = 1.38  # Semi-major axis (X)
    B = 0.96  # Semi-minor axis (Y)
    num_rings = 110
    num_angles = 160

    # Off-center focal point for organic growth ring aesthetic
    cx, cy = 0.07, 0.04

    grid_verts = []

    # Dome peak height at center
    center_z = 0.265
    center_v = bm.verts.new((0.0, 0.0, center_z))

    for i in range(1, num_rings + 1):
        r_norm = i / num_rings
        ring_v = []
        for j in range(num_angles):
            theta = 2.0 * math.pi * j / num_angles

            # Organic edge distortion for hand-carved look
            warp = (
                0.022 * math.sin(3 * theta + 0.6) * (r_norm**1.4)
                + 0.012 * math.cos(5 * theta - 0.2) * r_norm
                + 0.008 * math.sin(7 * theta + 1.2) * (r_norm**2)
            )
            r_eff = r_norm + warp

            x = A * r_eff * math.cos(theta)
            y = B * r_eff * math.sin(theta)

            # Eccentric radius for growth rings pattern
            dx = (x - cx) / A
            dy = (y - cy) / B
            r_ecc = math.sqrt(dx * dx + dy * dy)

            # Dome shape baseline height
            z_dome = 0.11 * (1.0 - (r_norm**2.1))

            # Concentric circular ridge pattern (11 ridges)
            freq = 11.0
            phase = 0.35 * math.sin(4 * theta + r_norm * 2.5) * r_norm
            wave_val = math.sin(2.0 * math.pi * freq * (r_ecc**0.91) + phase)

            # Smoothly shape peaks for raked sand / wood grain feel
            ridge_shape = math.tanh(2.3 * wave_val)
            z_ridge = 0.021 * ridge_shape * (1.05 - 0.72 * (r_norm**2))

            z = 0.135 + z_dome + z_ridge

            v = bm.verts.new((x, y, z))
            ring_v.append(v)
        grid_verts.append(ring_v)

    # Top surface faces
    # Center fan
    first_ring = grid_verts[0]
    for j in range(num_angles):
        next_j = (j + 1) % num_angles
        bm.faces.new((center_v, first_ring[j], first_ring[next_j]))

    # Ring quads
    for i in range(num_rings - 1):
        r1 = grid_verts[i]
        r2 = grid_verts[i + 1]
        for j in range(num_angles):
            next_j = (j + 1) % num_angles
            bm.faces.new((r1[j], r1[next_j], r2[next_j], r2[j]))

    # Outer profile down to bottom face
    outer_ring = grid_verts[-1]

    side_profile = [
        (1.018, -0.025),  # Upper lip bevel
        (1.012, -0.065),  # Side body
        (0.975, -0.115),  # Lower edge curve
        (0.910, -0.135),  # Bottom rim
        (0.820, -0.140),  # Inset underside
    ]

    prev_ring = outer_ring
    for scale, z_off in side_profile:
        layer_v = []
        for j in range(num_angles):
            orig_v = outer_ring[j]
            vx = orig_v.co.x * scale
            vy = orig_v.co.y * scale
            vz = 0.135 + z_off
            v = bm.verts.new((vx, vy, vz))
            layer_v.append(v)

        for j in range(num_angles):
            next_j = (j + 1) % num_angles
            bm.faces.new((prev_ring[j], prev_ring[next_j], layer_v[next_j], layer_v[j]))
        prev_ring = layer_v

    # Bottom cap
    bottom_center = bm.verts.new((0.0, 0.0, 0.135 - 0.140))
    for j in range(num_angles):
        next_j = (j + 1) % num_angles
        bm.faces.new((bottom_center, prev_ring[next_j], prev_ring[j]))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_base_disc():
    """Construct the dark charcoal base disc slightly smaller beneath the upper disc."""
    mesh = bpy.data.meshes.new("BaseDiscMesh")
    obj = bpy.data.objects.new("Base_Disc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    A = 1.22  # Slightly smaller X radius
    B = 0.83  # Slightly smaller Y radius
    num_angles = 144

    profile = [
        (0.020, 0.94),   # Inset top touching upper disc
        (0.005, 1.00),   # Top bevel shoulder
        (-0.070, 0.99),  # Outer cylindrical wall
        (-0.105, 0.96),  # Bottom chamfer
        (-0.120, 0.88),  # Base perimeter rim
    ]

    rings = []
    for z, scale in profile:
        ring = []
        for j in range(num_angles):
            theta = 2.0 * math.pi * j / num_angles
            warp = 0.012 * math.sin(3 * theta + 0.3) + 0.007 * math.cos(5 * theta)
            r_scale = scale + warp

            x = A * r_scale * math.cos(theta)
            y = B * r_scale * math.sin(theta)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    # Top cap
    top_center = bm.verts.new((0.0, 0.0, 0.020))
    top_ring = rings[0]
    for j in range(num_angles):
        next_j = (j + 1) % num_angles
        bm.faces.new((top_center, top_ring[next_j], top_ring[j]))

    # Wall quads
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(num_angles):
            next_j = (j + 1) % num_angles
            bm.faces.new((r1[j], r1[next_j], r2[next_j], r2[j]))

    # Bottom cap
    bot_center = bm.verts.new((0.0, 0.0, -0.120))
    bot_ring = rings[-1]
    for j in range(num_angles):
        next_j = (j + 1) % num_angles
        bm.faces.new((bot_center, bot_ring[j], bot_ring[next_j]))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def main():
    clear_scene()

    mat_cream, mat_charcoal = create_materials()

    upper_disc = create_upper_disc()
    upper_disc.data.materials.append(mat_cream)

    base_disc = create_base_disc()
    base_disc.data.materials.append(mat_charcoal)

    # Parent upper disc to base disc for clean assembly organization
    upper_disc.parent = base_disc

    # Select both objects
    bpy.ops.object.select_all(action='DESELECT')
    base_disc.select_set(True)
    upper_disc.select_set(True)
    bpy.context.view_layer.objects.active = base_disc


if __name__ == "__main__":
    main()