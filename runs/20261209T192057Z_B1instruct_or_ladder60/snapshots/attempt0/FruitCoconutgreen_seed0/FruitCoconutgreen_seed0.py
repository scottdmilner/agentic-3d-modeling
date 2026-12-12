import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# ---------------------------------------------------------
# Clear existing scene objects
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for block in bpy.data.meshes:
    if block.users == 0:
        bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    if block.users == 0:
        bpy.data.materials.remove(block)


# ---------------------------------------------------------
# 1. Procedural Materials Creation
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
    noise = nodes.new(type="ShaderNodeTexNoise")
    mix_color = nodes.new(type="ShaderNodeMix")

    mix_color.data_type = "RGBA"
    mix_color.blend_type = "MULTIPLY"
    mix_color.inputs["Factor"].default_value = 0.12

    output.location = (600, 0)
    principled.location = (300, 0)
    mix_color.location = (80, 0)
    color_ramp.location = (-180, 0)
    noise.location = (-180, -250)
    sep_xyz.location = (-380, 0)
    tex_coord.location = (-580, 0)

    noise.inputs["Scale"].default_value = 22.0
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.5

    # Gradient: Light white-green at base -> bright fresh green -> darker green at crown
    elements = color_ramp.color_ramp.elements
    elements[0].position = 0.12
    elements[0].color = (0.58, 0.84, 0.48, 1.0)  # Lighter white-green at bottom

    mid_elem = color_ramp.color_ramp.elements.new(0.52)
    mid_elem.color = (0.14, 0.58, 0.18, 1.0)  # Bright fresh green

    elements[1].position = 0.90
    elements[1].color = (0.04, 0.28, 0.06, 1.0)  # Darker green at top

    links.new(tex_coord.outputs["Generated"], sep_xyz.inputs["Vector"])
    links.new(sep_xyz.outputs["Z"], color_ramp.inputs["Fac"])
    links.new(color_ramp.outputs["Color"], mix_color.inputs["A"])
    links.new(noise.outputs["Color"], mix_color.inputs["B"])
    links.new(mix_color.outputs["Result"], principled.inputs["Base Color"])

    if "Roughness" in principled.inputs:
        principled.inputs["Roughness"].default_value = 0.28
    if "Subsurface Weight" in principled.inputs:
        principled.inputs["Subsurface Weight"].default_value = 0.06
        if "Subsurface Color" in principled.inputs:
            principled.inputs["Subsurface Color"].default_value = (
                0.2,
                0.6,
                0.1,
                1.0,
            )
    elif "Subsurface" in principled.inputs:
        principled.inputs["Subsurface"].default_value = 0.06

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

    principled.inputs["Base Color"].default_value = (0.32, 0.42, 0.18, 1.0)
    if "Roughness" in principled.inputs:
        principled.inputs["Roughness"].default_value = 0.60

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

    principled.inputs["Base Color"].default_value = (0.50, 0.70, 0.40, 1.0)
    if "Roughness" in principled.inputs:
        principled.inputs["Roughness"].default_value = 0.40

    links.new(principled.outputs["BSDF"], output.inputs["Surface"])
    return mat


# Create materials
husk_mat = create_husk_material()
calyx_mat = create_calyx_material()
stalk_mat = create_stalk_material()


# ---------------------------------------------------------
# 2. Main Coconut Body Geometry
# ---------------------------------------------------------
def build_coconut_body():
    bm = bmesh.new()

    # Subdivided quad cube for polar-free quad topology
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide(bm, edges=bm.edges, cuts=4, use_grid_fill=True)

    # Project to unit sphere
    for v in bm.verts:
        v.co.normalize()

    height = 0.25
    radius = 0.098

    # Deform sphere into young green coconut shape
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        angle = math.atan2(y, x)

        # Subtle 3-lobed carpel shape
        lobe_factor = 1.0 + 0.03 * math.cos(3 * angle)

        # 3 subtle suture lines
        seam_dist = min(
            abs((angle - a + math.pi) % (2 * math.pi) - math.pi)
            for a in [0, 2 * math.pi / 3, 4 * math.pi / 3]
        )
        seam_factor = 1.0 - 0.012 * math.exp(-((seam_dist / 0.15) ** 2))

        # Vertical profile: wider lower-middle section, tapering toward top crown
        if z > 0:
            r_scale = math.cos(z * math.pi * 0.44) ** 0.8
        else:
            r_scale = math.cos(z * math.pi * 0.40) ** 0.65

        v.co.x = x * radius * lobe_factor * seam_factor * r_scale
        v.co.y = y * radius * lobe_factor * seam_factor * r_scale
        v.co.z = z * (height * 0.5)

    # Sculpt top crown: raised circular ring and central depression
    body_top_z = height * 0.5
    for v in bm.verts:
        if v.co.z > body_top_z * 0.8:
            r_dist = math.sqrt(v.co.x**2 + v.co.y**2)
            # Raised ring around crown (radius 0.016 to 0.034)
            if 0.016 <= r_dist <= 0.034:
                ring_phase = (r_dist - 0.016) / 0.018 * math.pi
                v.co.z += 0.0035 * math.sin(ring_phase)
            elif r_dist < 0.016:
                # Central depression for flower scar & stem attachment
                v.co.z -= 0.004 * (1.0 - r_dist / 0.016)

    mesh = bpy.data.meshes.new("CoconutHuskMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Coconut_Husk", mesh)
    bpy.context.collection.objects.link(obj)

    # Smooth surface setup
    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2
    subsurf.quality = 3

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(husk_mat)
    return obj, body_top_z


# ---------------------------------------------------------
# 3. Three-Part Flower Scar Mark (Calyx Cap)
# ---------------------------------------------------------
def build_flower_scar(top_z):
    bm = bmesh.new()

    num_sectors = 12
    rings = 4
    calyx_max_r = 0.032

    verts_matrix = []
    for r_i in range(rings):
        frac_r = (r_i + 1) / rings
        r_dist = calyx_max_r * frac_r

        ring_verts = []
        for i in range(num_sectors):
            angle = i * (2 * math.pi / num_sectors)
            lobe_val = math.cos(3 * angle)
            # Pull in non-lobe areas to form 3 distinct star sepals
            lobe_r = r_dist * (0.35 + 0.65 * max(0.0, lobe_val))

            x = lobe_r * math.cos(angle)
            y = lobe_r * math.sin(angle)

            # Fit top crown surface curve
            z_offset = top_z - 0.002 - 1.2 * (lobe_r**2)
            if r_i == rings - 1 and lobe_val > 0.3:
                z_offset += 0.001  # Slightly raised tips

            v = bm.verts.new((x, y, z_offset))
            ring_verts.append(v)
        verts_matrix.append(ring_verts)

    bm.verts.ensure_lookup_table()

    # Quad rings
    for r_i in range(rings - 1):
        for i in range(num_sectors):
            next_i = (i + 1) % num_sectors
            v1 = verts_matrix[r_i][i]
            v2 = verts_matrix[r_i][next_i]
            v3 = verts_matrix[r_i + 1][next_i]
            v4 = verts_matrix[r_i + 1][i]
            bm.faces.new([v1, v2, v3, v4])

    # Inner quad cap
    inner_ring = verts_matrix[0]
    center_v = bm.verts.new((0, 0, top_z - 0.0025))
    for i in range(0, num_sectors, 2):
        v1 = inner_ring[i]
        v2 = inner_ring[(i + 1) % num_sectors]
        v3 = inner_ring[(i + 2) % num_sectors]
        bm.faces.new([center_v, v1, v2, v3])

    # Solidify thickness
    faces = list(bm.faces)
    bmesh.ops.extrude_face_region(bm, faces=faces)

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
# 4. Short Pale Green Stalk
# ---------------------------------------------------------
def build_stalk(top_z):
    bm = bmesh.new()

    num_sides = 12
    num_rings = 6
    radius_base = 0.0075
    radius_top = 0.0055
    stalk_len = 0.026
    z_base = top_z - 0.003
    curve_x = 0.004

    rings = []
    for r in range(num_rings + 1):
        t = r / num_rings
        rad = radius_base * (1.0 - t) + radius_top * t
        z = z_base + t * stalk_len
        x_off = curve_x * (t**1.4)

        ring = []
        for i in range(num_sides):
            angle = i * (2 * math.pi / num_sides)
            x = x_off + rad * math.cos(angle)
            y = rad * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    bm.verts.ensure_lookup_table()

    # Cylindrical quads
    for r in range(num_rings):
        for i in range(num_sides):
            next_i = (i + 1) % num_sides
            v1 = rings[r][i]
            v2 = rings[r][next_i]
            v3 = rings[r + 1][next_i]
            v4 = rings[r + 1][i]
            bm.faces.new([v1, v2, v3, v4])

    # Top cap
    top_ring = rings[-1]
    top_center_z = z_base + stalk_len
    top_c = bm.verts.new((curve_x, 0, top_center_z + 0.0005))

    for i in range(0, num_sides, 2):
        v1 = top_ring[i]
        v2 = top_ring[(i + 1) % num_sides]
        v3 = top_ring[(i + 2) % num_sides]
        bm.faces.new([top_c, v1, v2, v3])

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
# Build Object Assembly
# ---------------------------------------------------------
husk_obj, crown_top_z = build_coconut_body()
scar_obj = build_flower_scar(crown_top_z)
stalk_obj = build_stalk(crown_top_z)

# Assembly hierarchy
scar_obj.parent = husk_obj
stalk_obj.parent = husk_obj

husk_obj.location = (0, 0, 0)

bpy.context.view_layer.objects.active = husk_obj
husk_obj.select_set(True)
