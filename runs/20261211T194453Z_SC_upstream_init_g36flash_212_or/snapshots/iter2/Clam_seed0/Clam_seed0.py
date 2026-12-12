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
# Material Helpers & Creation
# ---------------------------------------------------------


def get_out(node, names):
    if not isinstance(names, (list, tuple)):
        names = [names]
    for n in names:
        if isinstance(n, str) and n in node.outputs:
            return node.outputs[n]
        elif isinstance(n, int) and 0 <= n < len(node.outputs):
            return node.outputs[n]
    return node.outputs[0]


def get_in(node, names):
    if not isinstance(names, (list, tuple)):
        names = [names]
    for n in names:
        if isinstance(n, str) and n in node.inputs:
            return node.inputs[n]
        elif isinstance(n, int) and 0 <= n < len(node.inputs):
            return node.inputs[n]
    return node.inputs[0]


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
    # Outer Material: Brown and Cream concentric growth rings
    mat_outer = bpy.data.materials.new(name="Clam_Outer_Material")
    mat_outer.use_nodes = True
    nodes_out = mat_outer.node_tree.nodes
    links_out = mat_outer.node_tree.links
    nodes_out.clear()

    node_tex_coord = nodes_out.new('ShaderNodeTexCoord')
    node_mapping = nodes_out.new('ShaderNodeMapping')
    node_noise = nodes_out.new('ShaderNodeTexNoise')
    node_sep = nodes_out.new('ShaderNodeSeparateXYZ')
    node_math_mult = nodes_out.new('ShaderNodeMath')
    node_math_add = nodes_out.new('ShaderNodeMath')
    node_ramp = nodes_out.new('ShaderNodeValToRGB')
    node_bsdf = nodes_out.new('ShaderNodeBsdfPrincipled')
    node_output = nodes_out.new('ShaderNodeOutputMaterial')

    node_tex_coord.location = (-900, 0)
    node_mapping.location = (-700, 100)
    node_noise.location = (-700, -200)
    node_sep.location = (-500, 100)
    node_math_mult.location = (-500, -200)
    node_math_add.location = (-300, 0)
    node_ramp.location = (-100, 0)
    node_bsdf.location = (200, 0)
    node_output.location = (500, 0)

    # Noise setup for subtle organic growth wobble
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 10.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 3.0
    if 'Roughness' in node_noise.inputs:
        node_noise.inputs['Roughness'].default_value = 0.5

    # Scale U coordinate for growth ring repetition
    if 'Scale' in node_mapping.inputs:
        node_mapping.inputs['Scale'].default_value = (6.5, 1.0, 1.0)

    node_math_mult.operation = 'MULTIPLY'
    node_math_mult.inputs[1].default_value = 0.035

    node_math_add.operation = 'ADD'

    links_out.new(
        get_out(node_tex_coord, ['UV']), get_in(node_mapping, ['Vector'])
    )
    links_out.new(
        get_out(node_tex_coord, ['UV']), get_in(node_noise, ['Vector'])
    )
    links_out.new(
        get_out(node_mapping, ['Vector']), get_in(node_sep, ['Vector'])
    )
    links_out.new(
        get_out(node_noise, ['Fac', 'Factor', 'Color', 0]),
        get_in(node_math_mult, [0]),
    )
    links_out.new(get_out(node_sep, ['X', 0]), get_in(node_math_add, [0]))
    links_out.new(
        get_out(node_math_mult, ['Value', 0]), get_in(node_math_add, [1])
    )
    links_out.new(
        get_out(node_math_add, ['Value', 0]),
        get_in(node_ramp, ['Fac', 'Factor', 0]),
    )
    links_out.new(
        get_out(node_bsdf, ['BSDF', 0]), get_in(node_output, ['Surface', 0])
    )

    # Concentric Brown and Cream Palette Stops
    stops_outer = [
        (0.00, (0.91, 0.84, 0.73, 1.0)),  # Warm Cream
        (0.12, (0.62, 0.45, 0.30, 1.0)),  # Amber Tan
        (0.26, (0.22, 0.13, 0.07, 1.0)),  # Dark Espresso Brown
        (0.33, (0.88, 0.81, 0.69, 1.0)),  # Cream Band
        (0.48, (0.42, 0.26, 0.15, 1.0)),  # Medium Chestnut
        (0.64, (0.16, 0.09, 0.05, 1.0)),  # Deep Brown
        (0.77, (0.80, 0.71, 0.58, 1.0)),  # Cream Band
        (0.88, (0.32, 0.18, 0.10, 1.0)),  # Dark Brown
        (1.00, (0.85, 0.77, 0.65, 1.0)),  # Light Outer Lip
    ]
    setup_color_ramp(node_ramp, stops_outer)

    links_out.new(
        get_out(node_ramp, ['Color', 0]), get_in(node_bsdf, ['Base Color'])
    )
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.5

    # Inner Material: Dark interior
    mat_inner = bpy.data.materials.new(name="Clam_Inner_Material")
    mat_inner.use_nodes = True
    nodes_in = mat_inner.node_tree.nodes
    links_in = mat_inner.node_tree.links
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

    links_in.new(
        get_out(node_tex_coord_in, ['UV']), get_in(node_sep_in, ['Vector'])
    )
    links_in.new(
        get_out(node_sep_in, ['X', 0]),
        get_in(node_ramp_in, ['Fac', 'Factor', 0]),
    )
    links_in.new(
        get_out(node_bsdf_in, ['BSDF', 0]),
        get_in(node_output_in, ['Surface', 0]),
    )

    stops_inner = [
        (0.00, (0.08, 0.05, 0.04, 1.0)),  # Dark Umbo Cavity
        (0.40, (0.16, 0.10, 0.07, 1.0)),  # Dark Chocolate Interior
        (0.85, (0.28, 0.19, 0.14, 1.0)),  # Soft Bronze-Brown Mantle Area
        (1.00, (0.12, 0.07, 0.05, 1.0)),  # Dark Outer Rim Boundary
    ]
    setup_color_ramp(node_ramp_in, stops_inner)

    links_in.new(
        get_out(node_ramp_in, ['Color', 0]),
        get_in(node_bsdf_in, ['Base Color']),
    )
    if 'Roughness' in node_bsdf_in.inputs:
        node_bsdf_in.inputs['Roughness'].default_value = 0.18
    if 'Specular IOR Level' in node_bsdf_in.inputs:
        node_bsdf_in.inputs['Specular IOR Level'].default_value = 0.65

    # Ligament Material: Dark organic hinge pad
    mat_ligament = bpy.data.materials.new(name="Clam_Ligament_Material")
    mat_ligament.use_nodes = True
    bsdf_lig = mat_ligament.node_tree.nodes.get("Principled BSDF")
    if bsdf_lig:
        get_in(bsdf_lig, ['Base Color']).default_value = (0.05, 0.03, 0.02, 1.0)
        if 'Roughness' in bsdf_lig.inputs:
            bsdf_lig.inputs['Roughness'].default_value = 0.75

    return mat_outer, mat_inner, mat_ligament


# ---------------------------------------------------------
# Parametric Mesh Generation for Clam Valve
# ---------------------------------------------------------


def generate_valve_mesh(is_left=True):
    mesh = bpy.data.meshes.new(name="Clam_Valve_Mesh")
    bm = bmesh.new()

    Nu = 75  # Radial steps (Umbo to Outer Margin)
    Nv = 55  # Angular steps (Fan width)

    outer_grid = [[None for _ in range(Nv)] for _ in range(Nu)]
    inner_grid = [[None for _ in range(Nv)] for _ in range(Nu)]

    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Generate Vertex Positions
    for i in range(Nu):
        u = i / (Nu - 1)
        u_scaled = math.pow(u, 0.85)

        # Base shell envelope geometry
        width_fac = math.pow(math.sin(math.pi * math.pow(u_scaled, 0.55)), 0.75)
        length_fac = u_scaled * 2.2
        depth_fac = math.pow(math.sin(math.pi * math.pow(u_scaled, 0.7)), 0.85) * 0.65

        for j in range(Nv):
            v_norm = (j / (Nv - 1)) * 2.0 - 1.0  # -1.0 to 1.0
            theta = v_norm * (math.pi / 2.25)

            # Base coordinates
            x_base = width_fac * 1.45 * math.sin(theta)
            y_base = length_fac * math.cos(theta * 0.22)
            z_base = depth_fac * math.cos(theta * 1.05)

            # Umbo beak curve hook near hinge
            if u < 0.22:
                beak_f = math.pow((0.22 - u) / 0.22, 2)
                z_base += 0.14 * beak_f
                y_base -= 0.08 * beak_f
                x_base *= 1.0 - 0.25 * beak_f

            # Concentric growth ring ridges
            ring1 = math.sin(u * 12.0 * math.pi)
            ring2 = math.sin(u * 38.0 * math.pi)
            ring_step = math.pow((u * 14.0) % 1.0, 2)
            growth_disp = (
                0.018 * ring1 + 0.008 * ring2 + 0.014 * ring_step
            ) * math.sqrt(u)

            # Radial fan ribs
            rib_disp = 0.014 * math.pow(u, 0.75) * math.cos(v_norm * math.pi * 18.0)

            total_disp = growth_disp + rib_disp

            # Outer displaced vertex
            x_out = x_base + total_disp * math.sin(theta) * 0.4
            y_out = y_base + total_disp * 0.15
            z_out = z_base + total_disp

            if not is_left:
                x_out = -x_out

            v_out = bm.verts.new((x_out, y_out, z_out))
            outer_grid[i][j] = v_out

            # Inner surface
            thickness = 0.03 + 0.035 * (1.0 - u)

            # Muscle scar depression on inner wall
            dist_scar = math.sqrt((u - 0.55) ** 2 + (v_norm - 0.35) ** 2)
            scar_depth = 0.012 * math.exp(-math.pow(dist_scar / 0.16, 2))

            z_in = z_base - thickness + scar_depth
            x_in = x_base * (1.0 - thickness * 0.3)
            y_in = y_base

            if not is_left:
                x_in = -x_in

            v_in = bm.verts.new((x_in, y_in, z_in))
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

            face_verts = [v0, v1, v2, v3] if is_left else [v0, v3, v2, v1]
            face = bm.faces.new(face_verts)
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

    # Inner Grid Quad Faces
    inner_faces = []
    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v0 = inner_grid[i][j]
            v1 = inner_grid[i + 1][j]
            v2 = inner_grid[i + 1][j + 1]
            v3 = inner_grid[i][j + 1]

            face_verts = [v0, v3, v2, v1] if is_left else [v0, v1, v2, v3]
            face = bm.faces.new(face_verts)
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

    # Rim / Lip Edge Stitching Faces
    rim_faces = []

    # 1. Outer Lip Rim (i = Nu - 1)
    for j in range(Nv - 1):
        vo0, vo1 = outer_grid[Nu - 1][j], outer_grid[Nu - 1][j + 1]
        vi0, vi1 = inner_grid[Nu - 1][j], inner_grid[Nu - 1][j + 1]
        verts = [vo0, vo1, vi1, vi0] if is_left else [vo0, vi0, vi1, vo1]
        rim_faces.append(bm.faces.new(verts))

    # 2. Side Rims (j = 0 and j = Nv - 1)
    for i in range(Nu - 1):
        vo0, vo1 = outer_grid[i][0], outer_grid[i + 1][0]
        vi0, vi1 = inner_grid[i][0], inner_grid[i + 1][0]
        verts1 = [vo0, vi0, vi1, vo1] if is_left else [vo0, vo1, vi1, vi0]
        rim_faces.append(bm.faces.new(verts1))

        vo0, vo1 = outer_grid[i][Nv - 1], outer_grid[i + 1][Nv - 1]
        vi0, vi1 = inner_grid[i][Nv - 1], inner_grid[i + 1][Nv - 1]
        verts2 = [vo0, vo1, vi1, vi0] if is_left else [vo0, vi0, vi1, vo1]
        rim_faces.append(bm.faces.new(verts2))

    # 3. Umbo Hinge Rim (i = 0)
    for j in range(Nv - 1):
        vo0, vo1 = outer_grid[0][j], outer_grid[0][j + 1]
        vi0, vi1 = inner_grid[0][j], inner_grid[0][j + 1]
        verts = [vo0, vi0, vi1, vo1] if is_left else [vo0, vo1, vi1, vi0]
        rim_faces.append(bm.faces.new(verts))

    # Assign Material Indices
    for f in outer_faces:
        f.material_index = 0
    for f in inner_faces:
        f.material_index = 1
    for f in rim_faces:
        f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()
    return mesh


# ---------------------------------------------------------
# Main Scene Construction
# ---------------------------------------------------------


def create_clam_model():
    mat_outer, mat_inner, mat_ligament = create_clam_materials()

    # Root Hierarchy Container
    root_obj = bpy.data.objects.new("Clam_Assembly", None)
    bpy.context.collection.objects.link(root_obj)

    # 1. Left Valve
    mesh_left = generate_valve_mesh(is_left=True)
    obj_left = bpy.data.objects.new("Left_Valve", mesh_left)
    obj_left.data.materials.append(mat_outer)
    obj_left.data.materials.append(mat_inner)
    bpy.context.collection.objects.link(obj_left)
    obj_left.parent = root_obj

    # 2. Right Valve
    mesh_right = generate_valve_mesh(is_left=False)
    obj_right = bpy.data.objects.new("Right_Valve", mesh_right)
    obj_right.data.materials.append(mat_outer)
    obj_right.data.materials.append(mat_inner)
    bpy.context.collection.objects.link(obj_right)
    obj_right.parent = root_obj

    # Smooth Shading and Modifiers
    for obj in [obj_left, obj_right]:
        for poly in obj.data.polygons:
            poly.use_smooth = True

        subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2

    # Rotate valves to create partially open hinged posture
    open_angle_rad = math.radians(16.0)
    obj_left.rotation_euler = (0.0, open_angle_rad, 0.0)
    obj_right.rotation_euler = (0.0, -open_angle_rad, 0.0)

    # 3. Hinge Ligament Object at Umbo Connection
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.035,
        depth=0.35,
        location=(0.0, 0.04, 0.06),
        rotation=(math.radians(90), 0.0, 0.0),
    )
    ligament_obj = bpy.context.active_object
    ligament_obj.name = "Hinge_Ligament"
    ligament_obj.data.materials.append(mat_ligament)
    ligament_obj.parent = root_obj

    for poly in ligament_obj.data.polygons:
        poly.use_smooth = True

    # Rotate main container to display model in a classic three-quarter perspective view
    root_obj.rotation_euler = (
        math.radians(25.0),
        math.radians(-15.0),
        math.radians(40.0),
    )
    root_obj.location = (0.0, 0.0, 0.0)


create_clam_model()
