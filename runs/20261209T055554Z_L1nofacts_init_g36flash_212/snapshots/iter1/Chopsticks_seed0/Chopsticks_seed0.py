import math
import bmesh
import bpy
from mathutils import Euler, Vector

# Clear default scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)


def create_chopstick_mesh(name):
    """Generates a procedural chopstick mesh with a squared-off top tapering

    smoothly to a rounded circular tip.
    """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)

    bm = bmesh.new()

    length = 0.24  # 24 cm standard chopstick length
    half_len = length / 2.0
    r_top = 0.0038  # Half-width at top (~7.6 mm square)
    r_tip = 0.0011  # Radius at tip (~2.2 mm round diameter)

    num_rings = 48
    verts_per_ring = 32

    ring_verts_list = []

    # Generate body rings from tip (y = -half_len) to top (y = +half_len)
    for i in range(num_rings + 1):
        t = i / num_rings  # 0.0 at tip, 1.0 at top
        y = -half_len + t * length

        # Taper radius along length (slight curve for realistic profile)
        r = r_tip + (r_top - r_tip) * (t**0.75)

        # Morph cross-section: pure circle (p=0.0) at lower section,
        # transitioning to rounded square (p=1.0) near top
        if t < 0.25:
            p = 0.0
        else:
            p = ((t - 0.25) / 0.75) ** 1.3

        current_ring = []
        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Circular profile
            x_c = r * cos_a
            z_c = r * sin_a

            # Rounded square profile using superellipse curve (exponent 0.35)
            x_sq = r * math.copysign(abs(cos_a) ** 0.35, cos_a)
            z_sq = r * math.copysign(abs(sin_a) ** 0.35, sin_a)

            # Blend between circular tip and squircle top
            x = (1.0 - p) * x_c + p * x_sq
            z = (1.0 - p) * z_c + p * z_sq

            v = bm.verts.new((x, y, z))
            current_ring.append(v)

        ring_verts_list.append(current_ring)

    # Connect body rings with quad faces
    for i in range(num_rings):
        r1 = ring_verts_list[i]
        r2 = ring_verts_list[i + 1]
        for j in range(verts_per_ring):
            j_next = (j + 1) % verts_per_ring
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # --- TOP CAP CONSTRUCTION (Squared-off top with subtle chamfer) ---
    top_ring = ring_verts_list[-1]
    y_chamfer = half_len + 0.0006

    chamfer_ring = []
    for j in range(verts_per_ring):
        v_top = top_ring[j]
        v = bm.verts.new((v_top.co.x * 0.92, y_chamfer, v_top.co.z * 0.92))
        chamfer_ring.append(v)

    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new(
            [top_ring[j], top_ring[j_next], chamfer_ring[j_next], chamfer_ring[j]]
        )

    # Flat top center vertex
    center_top = bm.verts.new((0.0, half_len + 0.0008, 0.0))
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new([chamfer_ring[j], chamfer_ring[j_next], center_top])

    # --- TIP CAP CONSTRUCTION (Smooth rounded tip hemisphere) ---
    bottom_ring = ring_verts_list[0]
    tip_steps = 5
    prev_tip_ring = bottom_ring

    for k in range(1, tip_steps):
        phi = (k / tip_steps) * (math.pi / 2.0)
        y_tip = -half_len - r_tip * math.sin(phi)
        r_k = r_tip * math.cos(phi)

        k_ring = []
        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            x = r_k * math.cos(angle)
            z = r_k * math.sin(angle)
            v = bm.verts.new((x, y_tip, z))
            k_ring.append(v)

        for j in range(verts_per_ring):
            j_next = (j + 1) % verts_per_ring
            bm.faces.new(
                [
                    prev_tip_ring[j],
                    prev_tip_ring[j_next],
                    k_ring[j_next],
                    k_ring[j],
                ]
            )

        prev_tip_ring = k_ring

    tip_center = bm.verts.new((0.0, -half_len - r_tip, 0.0))
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new([prev_tip_ring[j], prev_tip_ring[j_next], tip_center])

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading across polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_dark_blue_black_material():
    """Creates a uniform dark blue-black polished lacquer material."""
    mat = bpy.data.materials.new(name="DarkBlueBlackLacquer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes

    bsdf = None
    for node in nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break

    if bsdf:
        # Deep navy / dark blue-black base color
        bsdf.inputs["Base Color"].default_value = (0.010, 0.015, 0.035, 1.0)

        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.18
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = 0.0

        # Lacquer sheen / clearcoat
        for coat_input in ["Coat Weight", "Clearcoat"]:
            if coat_input in bsdf.inputs:
                bsdf.inputs[coat_input].default_value = 0.5
                break

    return mat


# Create material
lacquer_mat = create_dark_blue_black_material()

# --- CHOPSTICK 1 (Bottom Chopstick lying flat) ---
chop1 = create_chopstick_mesh("Chopstick_1")
bpy.context.collection.objects.link(chop1)
chop1.data.materials.append(lacquer_mat)

# Angle Chopstick 1 at -20 degrees relative to Y axis
chop1.rotation_euler = Euler((0.0, 0.0, math.radians(-20.0)), "XYZ")
chop1.location = Vector((0.005, -0.005, 0.0022))


# --- CHOPSTICK 2 (Top Chopstick, crossed over Chopstick 1) ---
chop2 = create_chopstick_mesh("Chopstick_2")
bpy.context.collection.objects.link(chop2)
chop2.data.materials.append(lacquer_mat)

# Position Chopstick 2 to form a clear crossed 'X' shape (+22 deg yaw)
yaw_rad = math.radians(22.0)

# Crossing point at local y = +0.02 on Chopstick 1
p_cross_chop1 = chop1.matrix_world @ Vector((0.0, 0.02, 0.0028))

# Calculate tilt pitch so tip touches ground while body rests on Chopstick 1
dist_tip_to_cross = 0.14
height_diff = p_cross_chop1.z - 0.0011
pitch_rad = math.asin(max(-0.99, min(0.99, height_diff / dist_tip_to_cross)))

rot_euler = Euler((pitch_rad, 0.0, yaw_rad), "XYZ")
chop2.rotation_euler = rot_euler

# Position Chopstick 2 so its bottom surface contacts Chopstick 1 at crossing point
local_cross_bottom = Vector((0.0, 0.02, -0.0028))
world_cross_offset = rot_euler.to_matrix() @ local_cross_bottom
chop2.location = p_cross_chop1 - world_cross_offset
