import math
import bmesh
import bpy

# Clear scene
bpy.ops.wm.read_factory_settings(use_empty=True)


def create_chopstick(name):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)

    bm = bmesh.new()

    length = 0.24  # 24 cm
    r_top = 0.0036  # top half-width (squared)
    r_tip = 0.0012  # tip radius (round)

    num_rings = 36
    verts_per_ring = 16

    ring_verts_list = []

    for i in range(num_rings + 1):
        t = i / num_rings  # 0 at tip, 1 at top
        y = (t - 0.5) * length  # Center Y around 0

        # Taper radius
        r = r_tip + (r_top - r_tip) * (t**0.75)

        # Cross section exponent: 2.0 = circle, higher = rounded square
        if t > 0.35:
            factor = (t - 0.35) / 0.65
            n = 2.0 + 5.5 * (factor**1.2)
        else:
            n = 2.0

        exp = 2.0 / n

        current_ring = []
        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x = r * math.copysign(abs(cos_a) ** exp, cos_a)
            z = r * math.copysign(abs(sin_a) ** exp, sin_a)

            v = bm.verts.new((x, y, z))
            current_ring.append(v)

        ring_verts_list.append(current_ring)

    # Body faces
    for i in range(num_rings):
        r1 = ring_verts_list[i]
        r2 = ring_verts_list[i + 1]
        for j in range(verts_per_ring):
            j_next = (j + 1) % verts_per_ring
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Tip end cap
    tip_ring = ring_verts_list[0]
    tip_center = bm.verts.new((0, -0.5 * length - r_tip * 0.5, 0))
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new([tip_ring[j_next], tip_ring[j], tip_center])

    # Top end cap
    top_ring = ring_verts_list[-1]
    top_center = bm.verts.new((0, 0.5 * length, 0))
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        bm.faces.new([top_ring[j], top_ring[j_next], top_center])

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    return obj


# Material: Dark Blue-Black Satin Lacquer
mat = bpy.data.materials.new(name="DarkBlueBlack")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
mat.node_tree.links.new(
    node_bsdf.outputs["BSDF"], node_output.inputs["Surface"]
)

# Deep dark navy-black color
node_bsdf.inputs["Base Color"].default_value = (0.005, 0.008, 0.02, 1.0)
if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.4
if "Metallic" in node_bsdf.inputs:
    node_bsdf.inputs["Metallic"].default_value = 0.0
if "Specular IOR Level" in node_bsdf.inputs:
    node_bsdf.inputs["Specular IOR Level"].default_value = 0.1
elif "Specular" in node_bsdf.inputs:
    node_bsdf.inputs["Specular"].default_value = 0.1

# Instantiate Chopsticks
chop1 = create_chopstick("Chopstick_1")
chop2 = create_chopstick("Chopstick_2")

bpy.context.collection.objects.link(chop1)
bpy.context.collection.objects.link(chop2)

chop1.data.materials.append(mat)
chop2.data.materials.append(mat)

chop1.active_material = mat
chop2.active_material = mat

# Bottom chopstick lying angled
chop1.rotation_euler = (0, 0, math.radians(-18.0))
chop1.location = (0, 0, 0.0025)

# Top chopstick crossed over bottom one
chop2.rotation_euler = (math.radians(-3.5), 0, math.radians(18.0))
chop2.location = (0, 0, 0.0075)