import math
import random
import bpy
from mathutils import Matrix, Vector

# Clear existing objects and data
if bpy.ops.object.select_all.poll():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

for block in list(bpy.data.meshes):
    bpy.data.meshes.remove(block)
for block in list(bpy.data.materials):
    bpy.data.materials.remove(block)


# ------------------------------------------------------------------------------
# Material Setups
# ------------------------------------------------------------------------------


def create_snake_leaf_material():
    mat = bpy.data.materials.new(name="M_SnakePlant_Leaf")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    output.location = (800, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (500, 0)
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.35
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.05
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.05

    # Texture coordinates & Mapping
    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    tex_coord.location = (-1000, 0)

    mapping = nodes.new(type="ShaderNodeMapping")
    mapping.location = (-800, 0)
    links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    # Edge margin mask: abs(U - 0.5) * 2.0
    sep_uv = nodes.new(type="ShaderNodeSeparateXYZ")
    sep_uv.location = (-600, -200)
    links.new(mapping.outputs["Vector"], sep_uv.inputs["Vector"])

    sub_half = nodes.new(type="ShaderNodeMath")
    sub_half.location = (-420, -200)
    sub_half.operation = "SUBTRACT"
    sub_half.inputs[1].default_value = 0.5
    links.new(sep_uv.outputs["X"], sub_half.inputs[0])

    abs_val = nodes.new(type="ShaderNodeMath")
    abs_val.location = (-260, -200)
    abs_val.operation = "ABSOLUTE"
    links.new(sub_half.outputs["Value"], abs_val.inputs[0])

    mult_two = nodes.new(type="ShaderNodeMath")
    mult_two.location = (-100, -200)
    mult_two.operation = "MULTIPLY"
    mult_two.inputs[1].default_value = 2.0
    links.new(abs_val.outputs["Value"], mult_two.inputs[0])

    edge_ramp = nodes.new(type="ShaderNodeValToRGB")
    edge_ramp.location = (100, -200)
    edge_ramp.color_ramp.elements[0].position = 0.82
    edge_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    edge_ramp.color_ramp.elements[1].position = 0.94
    edge_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(mult_two.outputs["Value"], edge_ramp.inputs["Factor"])

    # Wavy horizontal bands across leaf length (Y axis)
    wave = nodes.new(type="ShaderNodeTexWave")
    wave.location = (-600, 200)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 15.0
    wave.inputs["Distortion"].default_value = 3.5
    wave.inputs["Detail"].default_value = 2.0
    wave.inputs["Detail Scale"].default_value = 1.0
    links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

    band_ramp = nodes.new(type="ShaderNodeValToRGB")
    band_ramp.location = (-300, 200)
    el = band_ramp.color_ramp.elements
    el[0].position = 0.20
    el[0].color = (0.02, 0.12, 0.04, 1.0)  # Rich dark green
    el[1].position = 0.80
    el[1].color = (0.18, 0.38, 0.16, 1.0)  # Muted sage green
    links.new(wave.outputs["Color"], band_ramp.inputs["Factor"])

    # Mix Leaf Core with Yellow/Cream Margin
    mix_node = nodes.new(type="ShaderNodeMix")
    mix_node.location = (300, 0)
    mix_node.data_type = "RGBA"

    fac_input = mix_node.inputs["Factor"] if "Factor" in mix_node.inputs else mix_node.inputs[0]
    a_input = mix_node.inputs["A"] if "A" in mix_node.inputs else mix_node.inputs[6]
    b_input = mix_node.inputs["B"] if "B" in mix_node.inputs else mix_node.inputs[7]

    links.new(edge_ramp.outputs["Color"], fac_input)
    links.new(band_ramp.outputs["Color"], a_input)
    b_input.default_value = (0.82, 0.78, 0.25, 1.0)  # Warm yellow-cream margin

    out_result = mix_node.outputs["Result"] if "Result" in mix_node.outputs else mix_node.outputs[2]
    links.new(out_result, bsdf.inputs["Base Color"])

    return mat


def create_pot_material():
    mat = bpy.data.materials.new(name="M_Pot_Ceramic")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.75, 0.72, 0.68, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.30
    return mat


def create_soil_material():
    mat = bpy.data.materials.new(name="M_Soil")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.03, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.95
    return mat


def create_stand_material():
    mat = bpy.data.materials.new(name="M_Stand_Wood")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.12, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.50
    return mat


# ------------------------------------------------------------------------------
# Geometry Helpers
# ------------------------------------------------------------------------------


def add_tapered_cylinder(verts, faces, p1, p2, r1, r2, segments=12):
    dir_vec = p2 - p1
    length = dir_vec.length
    if length < 1e-6:
        return
    z_axis = dir_vec.normalized()

    if abs(z_axis.z) < 0.9:
        ref = Vector((0, 0, 1))
    else:
        ref = Vector((1, 0, 0))

    x_axis = z_axis.cross(ref).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    start_idx = len(verts)

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        v = p1 + (math.cos(angle) * x_axis + math.sin(angle) * y_axis) * r1
        verts.append(v)

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        v = p2 + (math.cos(angle) * x_axis + math.sin(angle) * y_axis) * r2
        verts.append(v)

    for i in range(segments):
        i_next = (i + 1) % segments
        b1 = start_idx + i
        b2 = start_idx + i_next
        t1 = start_idx + segments + i
        t2 = start_idx + segments + i_next
        faces.append([b1, b2, t2, t1])

    faces.append([start_idx + i for i in reversed(range(segments))])
    faces.append([start_idx + segments + i for i in range(segments)])


def add_torus(verts, faces, center, main_radius, tube_radius, main_segments=32, tube_segments=12):
    start_idx = len(verts)
    for i in range(main_segments):
        phi = 2.0 * math.pi * i / main_segments
        c_ring = center + Vector((math.cos(phi) * main_radius, math.sin(phi) * main_radius, 0))
        rad_dir = Vector((math.cos(phi), math.sin(phi), 0))
        up_dir = Vector((0, 0, 1))

        for j in range(tube_segments):
            theta = 2.0 * math.pi * j / tube_segments
            v = c_ring + rad_dir * (math.cos(theta) * tube_radius) + up_dir * (math.sin(theta) * tube_radius)
            verts.append(v)

    for i in range(main_segments):
        i_next = (i + 1) % main_segments
        for j in range(tube_segments):
            j_next = (j + 1) % tube_segments

            v1 = start_idx + i * tube_segments + j
            v2 = start_idx + i * tube_segments + j_next
            v3 = start_idx + i_next * tube_segments + j_next
            v4 = start_idx + i_next * tube_segments + j

            faces.append([v1, v2, v3, v4])


# ------------------------------------------------------------------------------
# Object Builders
# ------------------------------------------------------------------------------


def create_leaf_mesh(name, params):
    height = params.get("height", 0.65)
    max_width = params.get("max_width", 0.065)
    base_width = params.get("base_width", 0.022)
    channel_depth = params.get("channel_depth", 0.28)
    thickness = params.get("thickness", 0.004)
    origin_xy = params.get("origin_xy", (0, 0))
    phi = params.get("phi", 0.0)
    lean_angle = params.get("lean_angle", 0.15)
    twist_total = params.get("twist_total", 0.1)
    arch_amount = params.get("arch_amount", 0.05)
    z_offset = params.get("z_offset", 0.30)

    num_h_steps = 28
    N_cross = 7
    ring_size = 2 * N_cross - 2

    verts = []
    vert_uvs = []
    faces = []

    for i in range(num_h_steps):
        t = i / (num_h_steps - 1)

        if t < 0.15:
            w = base_width + (max_width - base_width) * (t / 0.15)
        elif t < 0.75:
            w = max_width - (max_width - base_width * 1.2) * 0.15 * ((t - 0.15) / 0.60) ** 2
        else:
            w = max_width * 0.87 * max(0.001, (1.0 - (t - 0.75) / 0.25)) ** 1.2

        z = z_offset + t * height
        disp = (math.sin(lean_angle) * (t**1.3) + math.sin(t * math.pi) * arch_amount) * height

        px = origin_xy[0] + disp * math.cos(phi)
        py = origin_xy[1] + disp * math.sin(phi)

        yaw = phi + math.pi / 2.0 + twist_total * t
        pitch = lean_angle * (t**0.8)

        rot_z = Matrix.Rotation(yaw, 4, "Z")
        rot_x = Matrix.Rotation(pitch, 4, "X")
        trans = Matrix.Translation(Vector((px, py, z)))
        mat = trans @ rot_z @ rot_x

        for k in range(N_cross):
            s = -0.5 + k / (N_cross - 1)
            cx = s * w
            cy = -channel_depth * w * (1.0 - 4.0 * (s**2))

            dcy = 8.0 * channel_depth * w * s
            dcx = w
            length = math.hypot(dcx, dcy)
            nx = -dcy / length if length > 1e-6 else 0
            ny = dcx / length if length > 1e-6 else 1

            vx = cx + nx * thickness * 0.5
            vy = cy + ny * thickness * 0.5

            pt_3d = mat @ Vector((vx, vy, 0))
            verts.append(pt_3d)

            u = 0.5 + s
            vert_uvs.append((u, t))

        for k in range(N_cross - 2, 0, -1):
            s = -0.5 + k / (N_cross - 1)
            cx = s * w
            cy = -channel_depth * w * (1.0 - 4.0 * (s**2))

            dcy = 8.0 * channel_depth * w * s
            dcx = w
            length = math.hypot(dcx, dcy)
            nx = -dcy / length if length > 1e-6 else 0
            ny = dcx / length if length > 1e-6 else 1

            vx = cx - nx * thickness * 0.5
            vy = cy - ny * thickness * 0.5

            pt_3d = mat @ Vector((vx, vy, 0))
            verts.append(pt_3d)

            u = 0.5 + s
            vert_uvs.append((u, t))

    for i in range(num_h_steps - 1):
        r1 = i * ring_size
        r2 = (i + 1) * ring_size
        for j in range(ring_size):
            j_next = (j + 1) % ring_size
            faces.append([r1 + j, r1 + j_next, r2 + j_next, r2 + j])

    disp_tip = (math.sin(lean_angle) + math.sin(math.pi) * arch_amount) * height
    px_tip = origin_xy[0] + disp_tip * math.cos(phi)
    py_tip = origin_xy[1] + disp_tip * math.sin(phi)
    tip_pt = Vector((px_tip, py_tip, z_offset + height))

    tip_idx = len(verts)
    verts.append(tip_pt)
    vert_uvs.append((0.5, 1.0))

    r_last = (num_h_steps - 1) * ring_size
    for j in range(ring_size):
        j_next = (j + 1) % ring_size
        faces.append([r_last + j, r_last + j_next, tip_idx])

    bot_face = [j for j in range(ring_size)]
    bot_face.reverse()
    faces.append(bot_face)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        for loop_idx in polygon.loop_indices:
            v_idx = mesh.loops[loop_idx].vertex_index
            uv_layer.data[loop_idx].uv = vert_uvs[v_idx]

    return bpy.data.objects.new(name, mesh)


def create_pot():
    verts = []
    faces = []

    segments = 36
    r_top = 0.17
    r_bot = 0.125
    z_bottom = 0.05
    h_pot = 0.28
    z_top = z_bottom + h_pot
    wall_th = 0.015
    rim_flare = 0.008

    profile = [
        (0.0, z_bottom),
        (r_bot, z_bottom),
        (r_top, z_top - 0.02),
        (r_top + rim_flare, z_top),
        (r_top - wall_th, z_top),
        (r_top - wall_th - 0.005, z_top - 0.03),
        (r_bot - wall_th, z_bottom + 0.03),
        (0.0, z_bottom + 0.03),
    ]

    n_prof = len(profile)
    for i in range(segments):
        angle = (2.0 * math.pi * i) / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        for r, z in profile:
            verts.append(Vector((r * cos_a, r * sin_a, z)))

    for i in range(segments):
        i_next = (i + 1) % segments
        ring1 = i * n_prof
        ring2 = i_next * n_prof

        for j in range(n_prof - 1):
            p1 = ring1 + j
            p2 = ring1 + j + 1
            p3 = ring2 + j + 1
            p4 = ring2 + j

            if profile[j][0] == 0.0:
                faces.append([p1, p3, p4])
            elif profile[j + 1][0] == 0.0:
                faces.append([p1, p2, p3])
            else:
                faces.append([p1, p2, p3, p4])

    mesh = bpy.data.meshes.new("PotMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Pot", mesh)
    bevel = obj.modifiers.new("Bevel", "BEVEL")
    bevel.width = 0.003
    bevel.segments = 2
    return obj


def create_soil():
    verts = []
    faces = []

    r_soil = 0.152
    z_soil = 0.30
    rings = 6
    segments = 24

    random.seed(42)

    verts.append(Vector((0, 0, z_soil)))

    for r_idx in range(1, rings + 1):
        r = r_soil * (r_idx / rings)
        for s_idx in range(segments):
            angle = (2.0 * math.pi * s_idx) / segments
            z_disp = random.uniform(-0.003, 0.003) * (1.0 - (r / r_soil) * 0.3)
            verts.append(Vector((r * math.cos(angle), r * math.sin(angle), z_soil + z_disp)))

    for s_idx in range(segments):
        s_next = (s_idx + 1) % segments
        faces.append([0, 1 + s_idx, 1 + s_next])

    for r_idx in range(1, rings):
        r1_start = 1 + (r_idx - 1) * segments
        r2_start = 1 + r_idx * segments
        for s_idx in range(segments):
            s_next = (s_idx + 1) % segments
            v1 = r1_start + s_idx
            v2 = r1_start + s_next
            v3 = r2_start + s_next
            v4 = r2_start + s_idx
            faces.append([v1, v2, v3, v4])

    mesh = bpy.data.meshes.new("SoilMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return bpy.data.objects.new("Soil", mesh)


def create_stand():
    verts = []
    faces = []

    num_legs = 4
    stand_r = 0.165
    leg_h = 0.20
    leg_r1 = 0.012
    leg_r2 = 0.009
    ring_z = 0.12
    ring_r = 0.162
    ring_tube_r = 0.007

    for i in range(num_legs):
        angle = (2.0 * math.pi * i) / num_legs + (math.pi / 4.0)
        bot_p = Vector((stand_r * math.cos(angle), stand_r * math.sin(angle), 0.0))
        top_p = Vector((stand_r * math.cos(angle), stand_r * math.sin(angle), leg_h))
        add_tapered_cylinder(verts, faces, bot_p, top_p, leg_r1, leg_r2, segments=12)

    add_torus(verts, faces, Vector((0, 0, ring_z)), ring_r, ring_tube_r, main_segments=32, tube_segments=12)

    mesh = bpy.data.meshes.new("StandMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return bpy.data.objects.new("Stand", mesh)


def generate_all_leaves(leaf_mat):
    leaf_objs = []
    random.seed(101)

    # Inner Ring: Tall upright central leaves
    n_inner = 4
    for i in range(n_inner):
        phi = (2.0 * math.pi * i) / n_inner + random.uniform(-0.15, 0.15)
        dist = random.uniform(0.015, 0.03)
        ox = dist * math.cos(phi)
        oy = dist * math.sin(phi)

        params = {
            "height": random.uniform(0.58, 0.68),
            "max_width": random.uniform(0.058, 0.068),
            "base_width": 0.022,
            "channel_depth": 0.30,
            "thickness": 0.0045,
            "origin_xy": (ox, oy),
            "phi": phi,
            "lean_angle": math.radians(random.uniform(3.0, 7.0)),
            "twist_total": math.radians(random.uniform(-12.0, 12.0)),
            "arch_amount": random.uniform(0.02, 0.05),
            "z_offset": 0.30,
        }
        obj = create_leaf_mesh(f"SnakeLeaf_Inner_{i}", params)
        obj.data.materials.append(leaf_mat)
        leaf_objs.append(obj)

    # Middle Ring: Medium tall leaves
    n_mid = 5
    for i in range(n_mid):
        phi = (2.0 * math.pi * i) / n_mid + (math.pi / n_mid) + random.uniform(-0.15, 0.15)
        dist = random.uniform(0.035, 0.055)
        ox = dist * math.cos(phi)
        oy = dist * math.sin(phi)

        params = {
            "height": random.uniform(0.45, 0.58),
            "max_width": random.uniform(0.062, 0.072),
            "base_width": 0.025,
            "channel_depth": 0.26,
            "thickness": 0.004,
            "origin_xy": (ox, oy),
            "phi": phi,
            "lean_angle": math.radians(random.uniform(10.0, 18.0)),
            "twist_total": math.radians(random.uniform(-18.0, 18.0)),
            "arch_amount": random.uniform(0.04, 0.08),
            "z_offset": 0.30,
        }
        obj = create_leaf_mesh(f"SnakeLeaf_Mid_{i}", params)
        obj.data.materials.append(leaf_mat)
        leaf_objs.append(obj)

    # Outer Ring: Shorter outer leaves leaning outward
    n_outer = 5
    for i in range(n_outer):
        phi = (2.0 * math.pi * i) / n_outer + random.uniform(-0.2, 0.2)
        dist = random.uniform(0.06, 0.08)
        ox = dist * math.cos(phi)
        oy = dist * math.sin(phi)

        params = {
            "height": random.uniform(0.30, 0.42),
            "max_width": random.uniform(0.055, 0.065),
            "base_width": 0.022,
            "channel_depth": 0.22,
            "thickness": 0.0035,
            "origin_xy": (ox, oy),
            "phi": phi,
            "lean_angle": math.radians(random.uniform(20.0, 32.0)),
            "twist_total": math.radians(random.uniform(-25.0, 25.0)),
            "arch_amount": random.uniform(0.06, 0.12),
            "z_offset": 0.30,
        }
        obj = create_leaf_mesh(f"SnakeLeaf_Outer_{i}", params)
        obj.data.materials.append(leaf_mat)
        leaf_objs.append(obj)

    return leaf_objs


# ------------------------------------------------------------------------------
# Scene Assembly & Centering
# ------------------------------------------------------------------------------

collection = bpy.context.collection

leaf_mat = create_snake_leaf_material()
pot_mat = create_pot_material()
soil_mat = create_soil_material()
stand_mat = create_stand_material()

# Shift assembly so geometric center is near origin (0,0,0)
# Total height spans from Z=0.0 (stand base) to Z=0.98 (tallest leaf tip), center at Z ≈ -0.48
root = bpy.data.objects.new("Sansevieria_Snake_Plant", None)
root.location = Vector((0, 0, -0.48))
collection.objects.link(root)

stand_obj = create_stand()
stand_obj.data.materials.append(stand_mat)
collection.objects.link(stand_obj)
stand_obj.parent = root

pot_obj = create_pot()
pot_obj.data.materials.append(pot_mat)
collection.objects.link(pot_obj)
pot_obj.parent = root

soil_obj = create_soil()
soil_obj.data.materials.append(soil_mat)
collection.objects.link(soil_obj)
soil_obj.parent = root

leaf_objects = generate_all_leaves(leaf_mat)
for leaf_obj in leaf_objects:
    collection.objects.link(leaf_obj)
    leaf_obj.parent = root