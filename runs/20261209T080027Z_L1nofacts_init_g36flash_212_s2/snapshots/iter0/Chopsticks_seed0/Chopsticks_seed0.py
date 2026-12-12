import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)


def create_chopstick_mesh(name):
    """Generates a procedural chopstick mesh with a squared-off top tapering

    smoothly to a rounded circular tip.
    """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)

    bm = bmesh.new()

    length = 0.24  # 24 cm standard length
    r_top = 0.0036  # Half-width at top (~7.2 mm square)
    r_tip = 0.0012  # Radius at tip (~2.4 mm round diameter)

    num_rings = 48
    verts_per_ring = 16

    ring_verts_list = []

    # Generate body rings from tip (y=0) to top (y=length)
    for i in range(num_rings + 1):
        t = i / num_rings  # 0.0 at tip, 1.0 at top
        y = t * length

        # Taper function (slight curve for elegant profile)
        r = r_tip + (r_top - r_tip) * (t**0.75)

        # Morph cross-section: pure circle (n=2) up to t=0.45, morphing to rounded square (n=7.5) at top
        if t > 0.45:
            factor = (t - 0.45) / 0.55
            n = 2.0 + (7.5 - 2.0) * (factor**1.4)
        else:
            n = 2.0

        exp = 2.0 / n

        current_ring = []
        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Superellipse parametric equation for smooth squircle morph
            x = r * math.copysign(abs(cos_a) ** exp, cos_a)
            # Offset Z by +r so the bottom profile line rests flat on Z=0
            z = r * math.copysign(abs(sin_a) ** exp, sin_a) + r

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
    exp_top = 2.0 / 7.5

    # Chamfer ring
    chamfer_ring = []
    r_chamfer = r_top * 0.95
    y_chamfer = length + 0.0005
    for j in range(verts_per_ring):
        angle = 2.0 * math.pi * j / verts_per_ring
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        x = r_chamfer * math.copysign(abs(cos_a) ** exp_top, cos_a)
        z = (
            r_chamfer * math.copysign(abs(sin_a) ** exp_top, sin_a) + r_top
        )  # keep centered on top radius
        v = bm.verts.new((x, y_chamfer, z))
        chamfer_ring.append(v)

    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new(
            [top_ring[j], top_ring[j_next], chamfer_ring[j_next], chamfer_ring[j]]
        )

    # Inset flat face ring
    inset_ring = []
    r_inset = r_top * 0.4
    y_top_flat = length + 0.0007
    for j in range(verts_per_ring):
        angle = 2.0 * math.pi * j / verts_per_ring
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        x = r_inset * math.copysign(abs(cos_a) ** exp_top, cos_a)
        z = r_inset * math.copysign(abs(sin_a) ** exp_top, sin_a) + r_top
        v = bm.verts.new((x, y_top_flat, z))
        inset_ring.append(v)

    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new(
            [
                chamfer_ring[j],
                chamfer_ring[j_next],
                inset_ring[j_next],
                inset_ring[j],
            ]
        )

    # Flat top center vertex
    center_top = bm.verts.new((0, y_top_flat, r_top))
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new([inset_ring[j], inset_ring[j_next], center_top])

    # --- TIP CAP CONSTRUCTION (Smooth rounded tip hemisphere) ---
    bottom_ring = ring_verts_list[0]
    tip_steps = 4
    prev_tip_ring = bottom_ring

    for k in range(1, tip_steps):
        phi = (k / tip_steps) * (math.pi / 2.0)
        y_tip = -r_tip * math.sin(phi) * 0.85
        r_k = r_tip * math.cos(phi)

        k_ring = []
        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            x = r_k * math.cos(angle)
            z = r_k * math.sin(angle) + r_tip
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

    tip_center = bm.verts.new((0, -r_tip * 0.9, r_tip))
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new([prev_tip_ring[j], prev_tip_ring[j_next], tip_center])

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth, refined geometry
    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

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
        # Deep navy/indigo black base color
        bsdf.inputs["Base Color"].default_value = (0.012, 0.016, 0.035, 1.0)

        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.18
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = 0.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.5

        # Add clearcoat lacquer sheen if supported by Blender version
        for coat_input in ["Coat Weight", "Clearcoat"]:
            if coat_input in bsdf.inputs:
                bsdf.inputs[coat_input].default_value = 0.4
                break

    return mat


# Create material
lacquer_mat = create_dark_blue_black_material()

# --- INSTANTIATE CHOPSTICK 1 (Bottom) ---
chop1 = create_chopstick_mesh("Chopstick_1")
bpy.context.collection.objects.link(chop1)
chop1.data.materials.append(lacquer_mat)

# Center Chopstick 1 along Y
for v in chop1.data.vertices:
    v.co.y -= 0.12

# Rotate Chopstick 1 in XY plane (slanted ~ -15 degrees)
chop1.rotation_euler = (0, 0, math.radians(-15.0))


# --- INSTANTIATE CHOPSTICK 2 (Top, resting crossed over Chopstick 1) ---
chop2 = create_chopstick_mesh("Chopstick_2")
bpy.context.collection.objects.link(chop2)
chop2.data.materials.append(lacquer_mat)

# Precise physical placement for Chopstick 2:
# Tip of Chopstick 2 touches the ground plane
P_tip = Vector((-0.042, -0.105, 0.0))

# Contact point on top of Chopstick 1 where Chopstick 2 crosses over
P_cross = Vector((0.008, 0.028, 0.0058))

# Align Chopstick 2 vector from local tip to crossing point
dir_vec = P_cross - P_tip
rot_q = Vector((0, 1, 0)).rotation_difference(dir_vec.normalized())

# Set origin of Chopstick 2 at its tip
for v in chop2.data.vertices:
    v.co.y += 0.0  # tip is at local y = 0

chop2.rotation_mode = "QUATERNION"
chop2.rotation_quaternion = rot_q
chop2.location = P_tip