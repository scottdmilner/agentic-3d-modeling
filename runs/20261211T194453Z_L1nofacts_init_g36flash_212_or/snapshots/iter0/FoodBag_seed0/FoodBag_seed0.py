import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)


def create_pillow_pouch():
    # Packaging Dimensions
    total_height = 0.28  # Z from -0.14 to +0.14
    body_half_height = 0.115
    base_width = 0.070  # Half width of main body
    flange_width = 0.012  # Side seam width
    max_depth = 0.030  # Max half-thickness (front-to-back)

    # Resolution
    nz = 120
    n_front = 36
    n_seam = 6
    n_ring = 2 * n_front + 2 * n_seam

    verts = []
    faces = []
    vertex_colors = []

    # Helper function for surface wrinkles
    def get_wrinkle(x_val, z_val):
        if abs(z_val) > body_half_height:
            return 0.0
        # Upper corner diagonal stress creases
        cz1 = z_val - 0.07
        cx1 = abs(x_val) - 0.04
        r1 = math.sqrt(cz1 * cz1 + cx1 * cx1)
        fold1 = math.sin(45 * (x_val * 0.7 + z_val * 0.7)) * math.exp(-r1 * 30) * 0.0018

        # Lower corner diagonal stress creases
        cz2 = z_val + 0.07
        cx2 = abs(x_val) - 0.04
        r2 = math.sqrt(cz2 * cz2 + cx2 * cx2)
        fold2 = math.sin(45 * (x_val * 0.7 - z_val * 0.7)) * math.exp(-r2 * 30) * 0.0018

        # Soft central horizontal pillow flex
        flex = math.sin(16 * z_val) * math.cos(10 * x_val) * 0.0007
        return fold1 + fold2 + flex

    # Helper function for pattern color assignment
    def get_color(x_val, y_val, z_val):
        abs_x = abs(x_val)

        # 1. Tan-cream side seam flanges
        if abs_x > base_width - 0.002:
            if abs_x < base_width + 0.001:
                return (0.35, 0.28, 0.22, 1.0)  # Dark border line
            return (0.86, 0.79, 0.66, 1.0)  # Tan-Cream seam

        # 2. Green zone with polka dots (Top)
        if z_val > 0.042:
            spacing = 0.018
            row = math.floor((z_val - 0.042) / (spacing * 0.866))
            shift_x = (spacing * 0.5) if (row % 2 == 1) else 0.0

            cell_x = (x_val + 0.2 + shift_x) % spacing - (spacing * 0.5)
            cell_z = (z_val - 0.042) % (spacing * 0.866) - (spacing * 0.433)

            dist = math.sqrt(cell_x * cell_x + cell_z * cell_z)
            if dist < 0.0044:
                return (0.94, 0.90, 0.80, 1.0)  # Cream Polka Dot
            else:
                return (0.14, 0.44, 0.24, 1.0)  # Green Background

        # 3. Upper White and Black Striped Accent
        elif z_val > 0.033:
            stripe = math.sin((x_val + z_val * 0.5) * 350)
            if stripe > 0:
                return (0.93, 0.93, 0.93, 1.0)
            else:
                return (0.05, 0.05, 0.05, 1.0)

        # 4. Coral-Orange Middle Section
        elif z_val > -0.033:
            return (0.91, 0.35, 0.20, 1.0)

        # 5. Lower White and Black Striped Accent
        elif z_val > -0.042:
            stripe = math.sin((x_val - z_val * 0.5) * 350)
            if stripe > 0:
                return (0.93, 0.93, 0.93, 1.0)
            else:
                return (0.05, 0.05, 0.05, 1.0)

        # 6. Dark Brown-Black Lower Zone
        else:
            return (0.09, 0.07, 0.07, 1.0)

    # Build ring geometry layer by layer along Z
    for iz in range(nz + 1):
        t_z = iz / nz
        z = -total_height * 0.5 + t_z * total_height

        is_seal = abs(z) > body_half_height

        # Envelope depth (thickness) profile
        if not is_seal:
            norm_z = z / body_half_height
            depth_z = math.cos(norm_z * math.pi * 0.5) ** 0.65 * max_depth
            w_curr = base_width
        else:
            depth_z = 0.0008  # Pinched squeezed seal
            w_curr = base_width + 0.003  # Slightly flared seal width

        # Tear notch indentation near top seal
        notch_z = 0.095
        notch_depth = 0.0
        if abs(z - notch_z) < 0.006:
            notch_depth = (1.0 - abs(z - notch_z) / 0.006) * 0.005

        effective_flange = max(0.001, flange_width - notch_depth)

        ring_pts = []

        # A. Front Face (Left to Right)
        for j in range(n_front):
            u = j / (n_front - 1)
            x = -w_curr + u * (2 * w_curr)
            profile_x = math.cos((u - 0.5) * math.pi) ** 0.6
            y = depth_z * profile_x + get_wrinkle(x, z)

            if is_seal:
                y += 0.0006 * math.sin(x * 550)  # Vertical crimp serration

            z_pos = z
            # Top / Bottom cut edge serration
            if iz == nz:
                z_pos += 0.0012 * (1.0 if (int(abs(x) * 600) % 2 == 0) else -1.0)
            elif iz == 0:
                z_pos -= 0.0012 * (1.0 if (int(abs(x) * 600) % 2 == 0) else -1.0)

            ring_pts.append((x, y, z_pos))

        # B. Right Seam Flange
        for j in range(1, n_seam + 1):
            u = j / n_seam
            x = w_curr + u * effective_flange
            y = (depth_z * 0.05) * (1.0 - u)
            if is_seal:
                y += 0.0006 * math.sin(x * 550)
            ring_pts.append((x, y, z))

        # C. Back Face (Right to Left)
        for j in range(n_front):
            u = j / (n_front - 1)
            x = w_curr - u * (2 * w_curr)
            profile_x = math.cos((u - 0.5) * math.pi) ** 0.6
            y = -depth_z * profile_x - get_wrinkle(x, z)

            if is_seal:
                y -= 0.0006 * math.sin(x * 550)

            z_pos = z
            if iz == nz:
                z_pos += 0.0012 * (1.0 if (int(abs(x) * 600) % 2 == 0) else -1.0)
            elif iz == 0:
                z_pos -= 0.0012 * (1.0 if (int(abs(x) * 600) % 2 == 0) else -1.0)

            ring_pts.append((x, y, z_pos))

        # D. Left Seam Flange
        for j in range(1, n_seam + 1):
            u = j / n_seam
            x = -w_curr - u * effective_flange
            y = (depth_z * 0.05) * (1.0 - u)
            if is_seal:
                y += 0.0006 * math.sin(x * 550)
            ring_pts.append((x, y, z))

        # Append vertices & calculate color
        for pt in ring_pts:
            verts.append(pt)
            vertex_colors.append(get_color(pt[0], pt[1], pt[2]))

    # Create Quad Faces between adjacent rings
    for iz in range(nz):
        r1 = iz * n_ring
        r2 = (iz + 1) * n_ring
        for j in range(n_ring):
            j_next = (j + 1) % n_ring
            v1 = r1 + j
            v2 = r1 + j_next
            v3 = r2 + j_next
            v4 = r2 + j
            faces.append((v1, v2, v3, v4))

    # Top and Bottom seal closure faces
    top_start = nz * n_ring
    bot_start = 0

    # Cap top edge
    for j in range(n_front - 1):
        v_front = top_start + j
        v_front_next = top_start + j + 1
        v_back = top_start + (2 * n_front + n_seam - 1) - j
        v_back_next = top_start + (2 * n_front + n_seam - 1) - (j + 1)
        faces.append((v_front, v_front_next, v_back_next, v_back))

    # Cap bottom edge
    for j in range(n_front - 1):
        v_front = bot_start + j
        v_front_next = bot_start + j + 1
        v_back = bot_start + (2 * n_front + n_seam - 1) - j
        v_back_next = bot_start + (2 * n_front + n_seam - 1) - (j + 1)
        faces.append((v_front, v_back, v_back_next, v_front_next))

    # Construct Mesh Object
    mesh = bpy.data.meshes.new("PouchMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    # Assign Vertex Colors
    color_attr = mesh.color_attributes.new(
        name="BaseColor", type="FLOAT_COLOR", domain="CORNER"
    )

    for loop_idx, loop in enumerate(mesh.loops):
        v_idx = loop.vertex_index
        color_attr.data[loop_idx].color = vertex_colors[v_idx]

    # Smooth Shading
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new("FlexibleFoodPouch", mesh)
    bpy.context.collection.objects.link(obj)

    # Material Setup with Procedural Specular/Roughness for Foil Plastic
    mat = bpy.data.materials.new(name="PouchMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    node_out.location = (400, 0)

    node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    node_bsdf.location = (100, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.24
    node_bsdf.inputs["Metallic"].default_value = 0.04
    if "Coat Weight" in node_bsdf.inputs:
        node_bsdf.inputs["Coat Weight"].default_value = 0.25

    node_attr = nodes.new("ShaderNodeAttribute")
    node_attr.location = (-200, 0)
    node_attr.attribute_name = "BaseColor"

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    obj.data.materials.append(mat)
    return obj


# Execute geometry construction
pouch_obj = create_pillow_pouch()
pouch_obj.select_set(True)
bpy.context.view_layer.objects.active = pouch_obj
