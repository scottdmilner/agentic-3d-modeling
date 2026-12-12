import math
import bmesh
import bpy
from mathutils import Vector

# ---------------------------------------------------------
# Clean existing scene
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for block in list(bpy.data.meshes):
    bpy.data.meshes.remove(block)
for block in list(bpy.data.materials):
    bpy.data.materials.remove(block)


# ---------------------------------------------------------
# Helper: Quad fill for even vertex rings
# ---------------------------------------------------------
def fill_even_ring_with_quads(bm, ring_verts):
    n = len(ring_verts)
    if n % 2 != 0 or n < 4:
        return
    half = n // 2
    for i in range(half - 1):
        v1 = ring_verts[i]
        v2 = ring_verts[i + 1]
        v3 = ring_verts[n - 2 - i]
        v4 = ring_verts[n - 1 - i]
        bm.faces.new([v1, v2, v3, v4])


# ---------------------------------------------------------
# Helper: Safe socket lookup for Blender version resilience
# ---------------------------------------------------------
def get_input_socket(node, *possible_names):
    for name in possible_names:
        if name in node.inputs:
            return node.inputs[name]
    return None


# ---------------------------------------------------------
# Materials Creation
# ---------------------------------------------------------
def create_husk_material():
    mat = bpy.data.materials.new(name="Coconut_Husk_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    principled = nodes.new(type="ShaderNodeBsdfPrincipled")
    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    sep_xyz = nodes.new(type="ShaderNodeSeparateXYZ")
    color_ramp = nodes.new(type="ShaderNodeValToRGB")

    # Color gradient along Z axis (bottom white-green to top dark green)
    elements = color_ramp.color_ramp.elements
    elements[0].position = 0.08
    elements[0].color = (0.65, 0.85, 0.45, 1.0)  # Pale white-green at base

    e1 = elements.new(0.35)
    e1.color = (0.22, 0.65, 0.18, 1.0)  # Bright fresh green

    e2 = elements.new(0.70)
    e2.color = (0.08, 0.48, 0.10, 1.0)  # Rich glossy green

    elements[1].position = 0.98
    elements[1].color = (0.04, 0.28, 0.05, 1.0)  # Dark green crown

    links.new(tex_coord.outputs["Generated"], sep_xyz.inputs["Vector"])
    links.new(sep_xyz.outputs["Z"], color_ramp.inputs["Fac"])

    # Procedural surface noise overlay
    noise = nodes.new(type="ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 20.0
    noise.inputs["Detail"].default_value = 2.0
    noise.inputs["Roughness"].default_value = 0.45

    mix_node = nodes.new(type="ShaderNodeMix")
    mix_node.data_type = "RGBA"
    mix_node.blend_type = "OVERLAY"

    fac_socket = get_input_socket(mix_node, "Factor", "Fac")
    if fac_socket:
        fac_socket.default_value = 0.08

    a_socket = get_input_socket(mix_node, "A", "Color1")
    b_socket = get_input_socket(mix_node, "B", "Color2")
    res_output = mix_node.outputs.get("Result") or mix_node.outputs.get("Color")

    if a_socket and b_socket and res_output:
        links.new(color_ramp.outputs["Color"], a_socket)
        links.new(noise.outputs["Color"], b_socket)
        links.new(res_output, principled.inputs["Base Color"])
    else:
        links.new(color_ramp.outputs["Color"], principled.inputs["Base Color"])

    # Glossy finish characteristic of young drinking coconut
    rough_socket = get_input_socket(principled, "Roughness")
    if rough_socket:
        rough_socket.default_value = 0.20

    spec_socket = get_input_socket(principled, "Specular IOR Level", "Specular")
    if spec_socket:
        spec_socket.default_value = 0.55

    links.new(principled.outputs["BSDF"], output.inputs["Surface"])
    return mat


def create_calyx_material():
    mat = bpy.data.materials.new(name="Calyx_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    principled = nodes.new(type="ShaderNodeBsdfPrincipled")

    principled.inputs["Base Color"].default_value = (0.32, 0.38, 0.18, 1.0)
    rough_socket = get_input_socket(principled, "Roughness")
    if rough_socket:
        rough_socket.default_value = 0.50

    links.new(principled.outputs["BSDF"], output.inputs["Surface"])
    return mat


def create_stalk_material():
    mat = bpy.data.materials.new(name="Stalk_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    principled = nodes.new(type="ShaderNodeBsdfPrincipled")

    principled.inputs["Base Color"].default_value = (0.50, 0.72, 0.38, 1.0)
    rough_socket = get_input_socket(principled, "Roughness")
    if rough_socket:
        rough_socket.default_value = 0.30

    links.new(principled.outputs["BSDF"], output.inputs["Surface"])
    return mat


husk_mat = create_husk_material()
calyx_mat = create_calyx_material()
stalk_mat = create_stalk_material()


# ---------------------------------------------------------
# Pure Quad Sphere Cage Generator
# ---------------------------------------------------------
def create_quad_sphere_bm(n=16):
    bm = bmesh.new()
    vert_map = {}

    def get_vert(p):
        length = p.length
        norm_p = p / length
        key = (round(norm_p.x, 6), round(norm_p.y, 6), round(norm_p.z, 6))
        if key not in vert_map:
            vert_map[key] = bm.verts.new(norm_p)
        return vert_map[key]

    faces_def = [
        (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))),
        (Vector((-1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))),
        (Vector((0, 1, 0)), Vector((-1, 0, 0)), Vector((0, 0, 1))),
        (Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))),
        (Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, -1, 0))),
        (Vector((0, 0, -1)), Vector((1, 0, 0)), Vector((0, 1, 0))),
    ]

    for center, u_axis, v_axis in faces_def:
        grid = []
        for i in range(n + 1):
            row = []
            u = -1.0 + 2.0 * i / n
            for j in range(n + 1):
                v = -1.0 + 2.0 * j / n
                p = center + u * u_axis + v * v_axis
                row.append(get_vert(p))
            grid.append(row)

        for i in range(n):
            for j in range(n):
                v1 = grid[i][j]
                v2 = grid[i + 1][j]
                v3 = grid[i + 1][j + 1]
                v4 = grid[i][j + 1]
                if len({v1, v2, v3, v4}) == 4:
                    try:
                        bm.faces.new([v1, v2, v3, v4])
                    except ValueError:
                        pass

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm


# ---------------------------------------------------------
# Build Main Coconut Husk Body
# ---------------------------------------------------------
def build_coconut_body():
    bm = create_quad_sphere_bm(n=18)

    height = 0.26
    radius = 0.105

    # Sculpt into young drinking coconut geometry
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        angle = math.atan2(y, x)

        # Subtle 3-lobed carpel cross-section
        lobe = 1.0 + 0.028 * math.cos(3 * angle)

        # Vertical profile: wider lower-middle, gently tapering toward crown
        if z >= 0:
            r_scale = math.cos(z * math.pi * 0.44) ** 0.80
        else:
            r_scale = math.cos(z * math.pi * 0.40) ** 0.55

        new_x = x * radius * lobe * r_scale
        new_y = y * radius * lobe * r_scale
        new_z = z * (height * 0.5)

        # Sculpt top crown: raised circular ring and central depression
        r_dist = math.sqrt(new_x**2 + new_y**2)
        if z > 0.45:
            if 0.022 <= r_dist <= 0.042:
                ring_phase = (r_dist - 0.022) / 0.020 * math.pi
                new_z += 0.0042 * math.sin(ring_phase)
            elif r_dist < 0.022:
                new_z -= 0.0050 * (1.0 - (r_dist / 0.022) ** 2)

        v.co.x = new_x
        v.co.y = new_y
        v.co.z = new_z

    top_center_z = height * 0.5 - 0.005

    mesh = bpy.data.meshes.new("CoconutHuskMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Coconut_Husk", mesh)
    bpy.context.collection.objects.link(obj)

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(husk_mat)
    return obj, top_center_z


# ---------------------------------------------------------
# Build Three-Part Flower Scar Mark (Calyx Cap)
# ---------------------------------------------------------
def build_flower_scar(top_z):
    bm = bmesh.new()

    num_sectors = 24
    num_rings = 4
    max_r = 0.025

    rings_grid = []
    for r_i in range(1, num_rings + 1):
        frac = r_i / num_rings
        ring_verts = []
        for i in range(num_sectors):
            angle = i * (2.0 * math.pi / num_sectors)
            lobe_val = max(0.0, math.cos(3 * angle))
            r_dist = max_r * frac * (0.35 + 0.65 * (lobe_val**1.3))

            x = r_dist * math.cos(angle)
            y = r_dist * math.sin(angle)
            z = top_z + 0.001 - 0.8 * (r_dist**2)
            if lobe_val > 0.3:
                z += 0.0012 * frac

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings_grid.append(ring_verts)

    bm.verts.ensure_lookup_table()

    # Quad rings between concentric circles
    for r_i in range(num_rings - 1):
        for i in range(num_sectors):
            next_i = (i + 1) % num_sectors
            v1 = rings_grid[r_i][i]
            v2 = rings_grid[r_i][next_i]
            v3 = rings_grid[r_i + 1][next_i]
            v4 = rings_grid[r_i + 1][i]
            bm.faces.new([v1, v2, v3, v4])

    # Pure quad fill for innermost ring
    fill_even_ring_with_quads(bm, rings_grid[0])

    mesh = bpy.data.meshes.new("FlowerScarMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Coconut_Flower_Scar", mesh)
    bpy.context.collection.objects.link(obj)

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(calyx_mat)
    return obj


# ---------------------------------------------------------
# Build Short Pale Green Stalk
# ---------------------------------------------------------
def build_stalk(top_z):
    bm = bmesh.new()

    num_sides = 12
    num_rings = 6
    radius_base = 0.0065
    radius_top = 0.0045
    stalk_len = 0.024
    z_base = top_z - 0.002
    curve_x = 0.003

    rings = []
    for r in range(num_rings + 1):
        t = r / num_rings
        rad = radius_base * (1.0 - t) + radius_top * t
        z = z_base + t * stalk_len
        x_off = curve_x * (t**1.2)

        ring = []
        for i in range(num_sides):
            angle = i * (2 * math.pi / num_sides)
            x = x_off + rad * math.cos(angle)
            y = rad * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    bm.verts.ensure_lookup_table()

    # Cylindrical quad faces
    for r in range(num_rings):
        for i in range(num_sides):
            next_i = (i + 1) % num_sides
            v1 = rings[r][i]
            v2 = rings[r][next_i]
            v3 = rings[r + 1][next_i]
            v4 = rings[r + 1][i]
            bm.faces.new([v1, v2, v3, v4])

    # Pure quad cap at top end
    fill_even_ring_with_quads(bm, rings[-1])

    mesh = bpy.data.meshes.new("StalkMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Coconut_Stalk", mesh)
    bpy.context.collection.objects.link(obj)

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(stalk_mat)
    return obj


# ---------------------------------------------------------
# Assembly & Hierarchy
# ---------------------------------------------------------
husk_obj, top_z = build_coconut_body()
scar_obj = build_flower_scar(top_z)
stalk_obj = build_stalk(top_z)

scar_obj.parent = husk_obj
stalk_obj.parent = husk_obj

husk_obj.location = (0, 0, 0)

bpy.context.view_layer.objects.active = husk_obj
husk_obj.select_set(True)