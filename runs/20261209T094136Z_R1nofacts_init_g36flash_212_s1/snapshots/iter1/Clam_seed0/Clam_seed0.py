import math
import bmesh
import bpy

# Clear existing scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for block in list(bpy.data.meshes):
    bpy.data.meshes.remove(block)
for block in list(bpy.data.materials):
    bpy.data.materials.remove(block)


# ---------------------------------------------------------
# Material Helpers & Node Wiring
# ---------------------------------------------------------


def safe_connect(tree, out_node, out_name, in_node, in_name):
    out_socket = None
    if isinstance(out_name, str):
        out_socket = out_node.outputs.get(out_name)
    if out_socket is None and isinstance(out_name, int):
        out_socket = out_node.outputs[out_name]
    if out_socket is None:
        for socket in out_node.outputs:
            if out_name in socket.name:
                out_socket = socket
                break
    if out_socket is None and len(out_node.outputs) > 0:
        out_socket = out_node.outputs[0]

    in_socket = None
    if isinstance(in_name, str):
        in_socket = in_node.inputs.get(in_name)
    if in_socket is None and isinstance(in_name, int):
        in_socket = in_node.inputs[in_name]
    if in_socket is None:
        for socket in in_node.inputs:
            if in_name in socket.name:
                in_socket = socket
                break
    if in_socket is None and len(in_node.inputs) > 0:
        in_socket = in_node.inputs[0]

    if out_socket and in_socket:
        tree.links.new(out_socket, in_socket)


def setup_color_ramp(node_ramp, stops):
    ramp = node_ramp.color_ramp
    ramp.interpolation = 'LINEAR'
    elems = ramp.elements
    while len(elems) < len(stops):
        elems.new(0.5)
    while len(elems) > len(stops):
        elems.remove(elems[-1])
    for i, (pos, col) in enumerate(stops):
        elems[i].position = pos
        elems[i].color = col


def create_clam_materials():
    # Outer Material: Concentric growth rings with cream & brown tones
    mat_outer = bpy.data.materials.new(name="Clam_Outer_Material")
    mat_outer.use_nodes = True
    tree_out = mat_outer.node_tree
    nodes_out = tree_out.nodes
    nodes_out.clear()

    node_tex_coord = nodes_out.new('ShaderNodeTexCoord')
    node_mapping = nodes_out.new('ShaderNodeMapping')
    node_noise = nodes_out.new('ShaderNodeTexNoise')
    node_sep = nodes_out.new('ShaderNodeSeparateXYZ')
    node_mult = nodes_out.new('ShaderNodeMath')
    node_add = nodes_out.new('ShaderNodeMath')
    node_ramp = nodes_out.new('ShaderNodeValToRGB')
    node_bsdf = nodes_out.new('ShaderNodeBsdfPrincipled')
    node_output = nodes_out.new('ShaderNodeOutputMaterial')

    node_tex_coord.location = (-900, 0)
    node_mapping.location = (-700, 100)
    node_noise.location = (-700, -200)
    node_sep.location = (-500, 100)
    node_mult.location = (-500, -200)
    node_add.location = (-300, 0)
    node_ramp.location = (-100, 0)
    node_bsdf.location = (200, 0)
    node_output.location = (500, 0)

    # Noise for organic growth band wobbles
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 12.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 3.0

    # Repeat scale along UV U-axis for concentric rings
    if 'Scale' in node_mapping.inputs:
        node_mapping.inputs['Scale'].default_value = (7.5, 1.0, 1.0)

    node_mult.operation = 'MULTIPLY'
    node_mult.inputs[1].default_value = 0.03

    node_add.operation = 'ADD'

    safe_connect(tree_out, node_tex_coord, 'UV', node_mapping, 'Vector')
    safe_connect(tree_out, node_tex_coord, 'UV', node_noise, 'Vector')
    safe_connect(tree_out, node_mapping, 'Vector', node_sep, 'Vector')
    safe_connect(tree_out, node_noise, 'Fac', node_mult, 0)
    safe_connect(tree_out, node_sep, 'X', node_add, 0)
    safe_connect(tree_out, node_mult, 'Value', node_add, 1)
    safe_connect(tree_out, node_add, 'Value', node_ramp, 'Fac')
    safe_connect(tree_out, node_bsdf, 'BSDF', node_output, 'Surface')

    stops_outer = [
        (0.00, (0.92, 0.86, 0.75, 1.0)),  # Warm Cream
        (0.12, (0.60, 0.43, 0.28, 1.0)),  # Amber Tan
        (0.25, (0.20, 0.12, 0.06, 1.0)),  # Dark Espresso
        (0.35, (0.89, 0.82, 0.70, 1.0)),  # Cream Band
        (0.48, (0.40, 0.25, 0.14, 1.0)),  # Chestnut Brown
        (0.62, (0.15, 0.09, 0.04, 1.0)),  # Deep Dark Brown
        (0.76, (0.82, 0.74, 0.61, 1.0)),  # Cream Band
        (0.88, (0.30, 0.17, 0.09, 1.0)),  # Dark Umber
        (1.00, (0.86, 0.78, 0.66, 1.0)),  # Light Outer Edge
    ]
    setup_color_ramp(node_ramp, stops_outer)
    safe_connect(tree_out, node_ramp, 'Color', node_bsdf, 'Base Color')

    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.45

    # Inner Material: Darker nacreous interior
    mat_inner = bpy.data.materials.new(name="Clam_Inner_Material")
    mat_inner.use_nodes = True
    tree_in = mat_inner.node_tree
    nodes_in = tree_in.nodes
    nodes_in.clear()

    node_tex_coord_in = nodes_in.new('ShaderNodeTexCoord')
    node_sep_in = nodes_in.new('ShaderNodeSeparateXYZ')
    node_ramp_in = nodes_in.new('ShaderNodeValToRGB')
    node_bsdf_in = nodes_in.new('ShaderNodeBsdfPrincipled')
    node_output_in = nodes_in.new('ShaderNodeOutputMaterial')

    node_tex_coord_in.location = (-600, 0)
    node_sep_in.location = (-400, 0)
    node_ramp_in.location = (-200, 0)
    node_bsdf_in.location = (100, 0)
    node_output_in.location = (400, 0)

    safe_connect(tree_in, node_tex_coord_in, 'UV', node_sep_in, 'Vector')
    safe_connect(tree_in, node_sep_in, 'X', node_ramp_in, 'Fac')
    safe_connect(tree_in, node_bsdf_in, 'BSDF', node_output_in, 'Surface')

    stops_inner = [
        (0.00, (0.07, 0.04, 0.03, 1.0)),  # Deep Dark Cavity
        (0.40, (0.14, 0.09, 0.06, 1.0)),  # Dark Chocolate Interior
        (0.82, (0.26, 0.17, 0.12, 1.0)),  # Soft Bronze Brown
        (1.00, (0.10, 0.06, 0.04, 1.0)),  # Dark Rim Edge
    ]
    setup_color_ramp(node_ramp_in, stops_inner)

    safe_connect(tree_in, node_ramp_in, 'Color', node_bsdf_in, 'Base Color')

    if 'Roughness' in node_bsdf_in.inputs:
        node_bsdf_in.inputs['Roughness'].default_value = 0.20
    if 'Specular IOR Level' in node_bsdf_in.inputs:
        node_bsdf_in.inputs['Specular IOR Level'].default_value = 0.60

    # Ligament Material: Dark brown hinge joint
    mat_ligament = bpy.data.materials.new(name="Clam_Ligament_Material")
    mat_ligament.use_nodes = True
    bsdf_lig = mat_ligament.node_tree.nodes.get("Principled BSDF")
    if bsdf_lig:
        if 'Base Color' in bsdf_lig.inputs:
            bsdf_lig.inputs['Base Color'].default_value = (
                0.04,
                0.02,
                0.01,
                1.0,
            )
        if 'Roughness' in bsdf_lig.inputs:
            bsdf_lig.inputs['Roughness'].default_value = 0.80

    return mat_outer, mat_inner, mat_ligament


# ---------------------------------------------------------
# Parametric Valve Mesh Generation
# ---------------------------------------------------------


def generate_valve_mesh(is_top=True):
    mesh_name = "Clam_Valve_Top" if is_top else "Clam_Valve_Bottom"
    mesh = bpy.data.meshes.new(name=mesh_name)
    bm = bmesh.new()

    Nu = 48  # Radial steps (Hinge/Umbo -> Lip)
    Nv = 36  # Angular steps across shell fan

    outer_grid = [[None for _ in range(Nv)] for _ in range(Nu)]
    inner_grid = [[None for _ in range(Nv)] for _ in range(Nu)]

    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Vertex Generation
    for i in range(Nu):
        u_factor = i / (Nu - 1)
        u = 0.03 + 0.97 * u_factor
        u_scaled = math.pow(u, 0.85)

        width_fac = math.sin(math.pi * math.pow(u, 0.55)) * 1.15
        length_fac = u_scaled * 1.65
        depth_fac = math.sin(math.pi * math.pow(u, 0.68)) * 0.40

        # Umbo beak hook
        beak_z, beak_y = 0.0, 0.0
        if u < 0.25:
            beak_f = math.pow((0.25 - u) / 0.22, 2.0)
            beak_z = 0.09 * beak_f
            beak_y = -0.05 * beak_f

        # Concentric growth ridges and radial ribbing
        ring1 = math.sin(u * 14.0 * math.pi * 2.0)
        ring2 = math.sin(u * 32.0 * math.pi * 2.0)
        growth_disp = (0.012 * ring1 + 0.005 * ring2) * math.sqrt(u)

        for j in range(Nv):
            v_norm = (j / (Nv - 1)) * 2.0 - 1.0
            theta = v_norm * (math.pi * 0.40)

            rib_disp = (
                0.008 * math.pow(u, 0.75) * math.cos(v_norm * math.pi * 20.0)
            )
            total_disp = growth_disp + rib_disp

            x_base = width_fac * math.sin(theta)
            y_base = (
                length_fac * math.cos(theta * 0.25)
                - 0.10 * (1.0 - math.cos(theta))
                + beak_y
            )
            z_base = depth_fac * math.cos(theta * 0.95) + beak_z

            x_out = x_base + total_disp * math.sin(theta) * 0.3
            y_out = y_base + total_disp * 0.1
            z_out = z_base + total_disp

            thickness = 0.022 + 0.020 * (1.0 - u)

            x_in = x_base * (1.0 - thickness * 0.2)
            y_in = y_base
            z_in = z_base - thickness

            if not is_top:
                z_out = -z_out
                z_in = -z_in

            v_out = bm.verts.new((x_out, y_out, z_out))
            v_in = bm.verts.new((x_in, y_in, z_in))

            outer_grid[i][j] = v_out
            inner_grid[i][j] = v_in

    bm.verts.ensure_lookup_table()

    # Outer Grid Quad Faces
    outer_faces = []
    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v0 = outer_grid[i][j]
            v1 = outer_grid[i + 1][j]
            v2 = outer_grid[i + 1][j + 1]
            v3 = outer_grid[i][j + 1]

            face = bm.faces.new([v0, v1, v2, v3])
            outer_faces.append(face)

            u0, v0_uv = i / (Nu - 1), j / (Nv - 1)
            u1, v1_uv = (i + 1) / (Nu - 1), (j + 1) / (Nv - 1)

            for loop in face.loops:
                if loop.vert == v0:
                    loop[uv_layer].uv = (u0, v0_uv)
                elif loop.vert == v1:
                    loop[uv_layer].uv = (u1, v0_uv)
                elif loop.vert == v2:
                    loop[uv_layer].uv = (u1, v1_uv)
                elif loop.vert == v3:
                    loop[uv_layer].uv = (u0, v1_uv)

    # Inner Grid Quad Faces (inverted orientation relative to outer)
    inner_faces = []
    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v0 = inner_grid[i][j]
            v1 = inner_grid[i + 1][j]
            v2 = inner_grid[i + 1][j + 1]
            v3 = inner_grid[i][j + 1]

            face = bm.faces.new([v0, v3, v2, v1])
            inner_faces.append(face)

            u0, v0_uv = i / (Nu - 1), j / (Nv - 1)
            u1, v1_uv = (i + 1) / (Nu - 1), (j + 1) / (Nv - 1)

            for loop in face.loops:
                if loop.vert == v0:
                    loop[uv_layer].uv = (u0, v0_uv)
                elif loop.vert == v1:
                    loop[uv_layer].uv = (u1, v0_uv)
                elif loop.vert == v2:
                    loop[uv_layer].uv = (u1, v1_uv)
                elif loop.vert == v3:
                    loop[uv_layer].uv = (u0, v1_uv)

    # Rim / Edge Stitching Faces (Strict 4-unique-vertex quads)
    rim_faces = []

    # 1. Lip Rim (i = Nu - 1)
    for j in range(Nv - 1):
        vo0, vo1 = outer_grid[Nu - 1][j], outer_grid[Nu - 1][j + 1]
        vi0, vi1 = inner_grid[Nu - 1][j], inner_grid[Nu - 1][j + 1]
        rim_faces.append(bm.faces.new([vo0, vo1, vi1, vi0]))

    # 2. Umbo Hinge Rim (i = 0)
    for j in range(Nv - 1):
        vo0, vo1 = outer_grid[0][j], outer_grid[0][j + 1]
        vi0, vi1 = inner_grid[0][j], inner_grid[0][j + 1]
        rim_faces.append(bm.faces.new([vo0, vi0, vi1, vo1]))

    # 3. Left Side Rim (j = 0)
    for i in range(Nu - 1):
        vo0, vo1 = outer_grid[i][0], outer_grid[i + 1][0]
        vi0, vi1 = inner_grid[i][0], inner_grid[i + 1][0]
        rim_faces.append(bm.faces.new([vo0, vi0, vi1, vo1]))

    # 4. Right Side Rim (j = Nv - 1)
    for i in range(Nu - 1):
        vo0, vo1 = outer_grid[i][Nv - 1], outer_grid[i + 1][Nv - 1]
        vi0, vi1 = inner_grid[i][Nv - 1], inner_grid[i + 1][Nv - 1]
        rim_faces.append(bm.faces.new([vo0, vo1, vi1, vi0]))

    # Material Assignment
    for f in outer_faces:
        f.material_index = 0
    for f in inner_faces:
        f.material_index = 1
    for f in rim_faces:
        f.material_index = 0

    # Ensure consistent surface normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()
    return mesh


# ---------------------------------------------------------
# Main Clam Model Assembly
# ---------------------------------------------------------


def create_clam_model():
    mat_outer, mat_inner, mat_ligament = create_clam_materials()

    # Root Container Object
    root_obj = bpy.data.objects.new("Clam_Assembly", None)
    bpy.context.collection.objects.link(root_obj)

    # 1. Top Valve
    mesh_top = generate_valve_mesh(is_top=True)
    obj_top = bpy.data.objects.new("Top_Valve", mesh_top)
    obj_top.data.materials.append(mat_outer)
    obj_top.data.materials.append(mat_inner)
    bpy.context.collection.objects.link(obj_top)
    obj_top.parent = root_obj

    # 2. Bottom Valve
    mesh_bottom = generate_valve_mesh(is_top=False)
    obj_bottom = bpy.data.objects.new("Bottom_Valve", mesh_bottom)
    obj_bottom.data.materials.append(mat_outer)
    obj_bottom.data.materials.append(mat_inner)
    bpy.context.collection.objects.link(obj_bottom)
    obj_bottom.parent = root_obj

    # Enable Smooth Shading & Add Subdivision Surface Modifiers
    for obj in [obj_top, obj_bottom]:
        for poly in obj.data.polygons:
            poly.use_smooth = True

        subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2

    # Rotate valve halves around hinge axis to create partially open posture
    open_angle_rad = math.radians(13.0)
    obj_top.rotation_euler = (-open_angle_rad, 0.0, 0.0)
    obj_bottom.rotation_euler = (open_angle_rad, 0.0, 0.0)

    # 3. Hinge Ligament Cylinder Joint
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.022,
        depth=0.26,
        location=(0.0, -0.01, 0.0),
        rotation=(0.0, math.radians(90), 0.0),
    )
    ligament_obj = bpy.context.active_object
    ligament_obj.name = "Hinge_Ligament"
    ligament_obj.data.materials.append(mat_ligament)
    ligament_obj.parent = root_obj

    for poly in ligament_obj.data.polygons:
        poly.use_smooth = True

    # Rotate assembly into a classic three-quarter perspective view
    root_obj.rotation_euler = (
        math.radians(35.0),
        math.radians(-25.0),
        math.radians(40.0),
    )
    root_obj.location = (0.0, 0.0, 0.0)


create_clam_model()
