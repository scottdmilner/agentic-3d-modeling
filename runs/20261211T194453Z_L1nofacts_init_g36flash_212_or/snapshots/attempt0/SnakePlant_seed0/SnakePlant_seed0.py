import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing objects and data
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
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
        bsdf.inputs["Roughness"].default_value = 0.32
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.12

    # Texture coordinates & Mapping
    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    tex_coord.location = (-1000, 0)

    mapping = nodes.new(type="ShaderNodeMapping")
    mapping.location = (-800, 0)
    links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    # Edge margin calculation (abs(u - 0.5) * 2.0)
    sub_half = nodes.new(type="ShaderNodeVectorMath")
    sub_half.location = (-600, -200)
    sub_half.operation = "SUBTRACT"
    sub_half.inputs[1].default_value = (0.5, 0.5, 0.0)
    links.new(mapping.outputs["Vector"], sub_half.inputs[0])

    sep_margin = nodes.new(type="ShaderNodeSeparateXYZ")
    sep_margin.location = (-420, -200)
    links.new(sub_half.outputs["Vector"], sep_margin.inputs["Vector"])

    abs_x = nodes.new(type="ShaderNodeMath")
    abs_x.location = (-260, -200)
    abs_x.operation = "ABSOLUTE"
    links.new(sep_margin.outputs["X"], abs_x.inputs[0])

    edge_mask = nodes.new(type="ShaderNodeMapRange")
    edge_mask.location = (-80, -200)
    edge_mask.inputs["From Min"].default_value = 0.37
    edge_mask.inputs["From Max"].default_value = 0.47
    edge_mask.inputs["To Min"].default_value = 0.0
    edge_mask.inputs["To Max"].default_value = 1.0
    edge_mask.interpolation_type = "SMOOTHSTEP"
    links.new(abs_x.outputs["Value"], edge_mask.inputs["Value"])

    # Wavy horizontal bands across leaf length
    wave = nodes.new(type="ShaderNodeTexWave")
    wave.location = (-600, 200)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 22.0
    wave.inputs["Distortion"].default_value = 3.5
    wave.inputs["Detail"].default_value = 2.0
    links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.location = (-300, 200)
    elements = ramp.color_ramp.elements
    elements[0].position = 0.20
    elements[0].color = (0.05, 0.18, 0.08, 1.0)  # Dark muted green
    elements[1].position = 0.80
    elements[1].color = (0.42, 0.58, 0.38, 1.0)  # Light sage / cream green
    links.new(wave.outputs["Color"], ramp.inputs["Factor"])

    # Mix Leaf Core with Bright Yellow/Cream Margin
    mix_color = nodes.new(type="ShaderNodeMix")
    mix_color.location = (200, 0)
    mix_color.data_type = "RGBA"
    mix_color.inputs["B"].default_value = (0.84, 0.88, 0.38, 1.0)  # Yellow margin
    links.new(edge_mask.outputs["Result"], mix_color.inputs["Factor"])
    links.new(ramp.outputs["Color"], mix_color.inputs["A"])

    links.new(mix_color.outputs["Result"], bsdf.inputs["Base Color"])

    return mat


def create_pot_material():
    mat = bpy.data.materials.new(name="M_Pot_Ceramic")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.88, 0.86, 0.82, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
    return mat


def create_soil_material():
    mat = bpy.data.materials.new(name="M_Soil")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.05, 0.03, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.90
    return mat


def create_stand_material():
    mat = bpy.data.materials.new(name="M_Stand_Wood")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.16, 0.08, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.50
    return mat


# ------------------------------------------------------------------------------
# Geometry Generation Functions
# ------------------------------------------------------------------------------


def create_leaf_mesh(name, params):
    height = params.get("height", 0.70)
    max_width = params.get("max_width", 0.065)
    base_width = params.get("base_width", 0.022)
    channel_depth = params.get("channel_depth", 0.28)
    thickness = params.get("thickness", 0.004)
    origin_xy = params.get("origin_xy", (0, 0))
    phi = params.get("phi", 0.0)
    lean_angle = params.get("lean_angle", 0.15)
    twist_total = params.get("twist_total", 0.1)
    arch_amount = params.get("arch_amount", 0.05)
    z_offset = params.get("z_offset", 0.34)

    num_h_steps = 28
    N_cross = 7
    ring_size = 2 * N_cross - 2

    verts = []
    vert_uvs = []
    faces = []

    for i in range(num_h_steps):
        t = i / (num_h_steps - 1)

        # Leaf width profile along height
        if t < 0.15:
            w = base_width + (max_width - base_width) * (t / 0.15)
        elif t < 0.75:
            w = max_width - (max_width - base_width * 1.2) * 0.15 * (
                (t - 0.15) / 0.60
            ) ** 2
        else:
            w = (
                max_width
                * 0.87
                * max(0.001, (1.0 - (t - 0.75) / 0.25)) ** 1.2
            )

        z = z_offset + t * height
        disp = (
            math.sin(lean_angle) * (t**1.3) + math.sin(t * math.pi) * arch_amount
        ) * height

        px = origin_xy[0] + disp * math.cos(phi)
        py = origin_xy[1] + disp * math.sin(phi)

        yaw = phi + math.pi / 2.0 + twist_total * t
        pitch = lean_angle * (t**0.8)

        rot_z = Matrix.Rotation(yaw, 4, "Z")
        rot_x = Matrix.Rotation(pitch, 4, "X")
        trans = Matrix.Translation(Vector((px, py, z)))
        mat = trans @ rot_z @ rot_x

        # Front surface cross-section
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

            u = k / (N_cross - 1)
            vert_uvs.append((u, t))

        # Back surface cross-section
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

            u = k / (N_cross - 1)
            vert_uvs.append((u, t))

    # Quad faces connecting rings
    for i in range(num_h_steps - 1):
        r1 = i * ring_size
        r2 = (i + 1) * ring_size
        for j in range(ring_size):
            j_next = (j + 1) % ring_size
            faces.append([r1 + j, r1 + j_next, r2 + j_next, r2 + j])

    # Tip point
    disp_tip = (
        math.sin(lean_angle) + math.sin(math.pi) * arch_amount
    ) * height
    px_tip = origin_xy[0] + disp_tip * math.cos(phi)
    py_tip = origin_xy[1] + disp_tip * math.sin(phi)
    tip_pt = Vector((px_tip, py_tip, z_offset + height))

    tip_idx = len(verts)
    verts.append(tip_pt)
    vert_uvs.append((0.5, 1.0))

    # Top ring to tip triangles
    r_last = (num_h_steps - 1) * ring_size
    for j in range(ring_size):
        j_next = (j + 1) % ring_size
        faces.append([r_last + j, r_last + j_next, tip_idx])

    # Bottom cap
    bot_face = [j for j in range(ring_size)]
    bot_face.reverse()
    faces.append(bot_face)

    # Build Blender Mesh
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
    mesh = bpy.data.meshes.new("PotMesh")
    bm = bmesh.new()

    segments = 32
    r_top = 0.18
    r_bot = 0.13
    h_pot = 0.32
    wall_th = 0.015
    rim_flare = 0.008

    profile = [
        (0.0, 0.0),
        (r_bot, 0.0),
        (r_top, h_pot - 0.02),
        (r_top + rim_flare, h_pot),
        (r_top - wall_th, h_pot),
        (r_top - wall_th - 0.005, h_pot - 0.02),
        (r_bot - wall_th, 0.03),
        (0.0, 0.03),
    ]

    prev_ring = None
    first_ring = None

    for i in range(segments):
        angle = (2.0 * math.pi * i) / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        ring = []
        for r, z in profile:
            pt = (
                bm.verts.new((0.0, 0.0, z))
                if r == 0.0
                else bm.verts.new((r * cos_a, r * sin_a, z))
            )
            ring.append(pt)

        if prev_ring:
            for j in range(len(profile) - 1):
                v1, v2 = prev_ring[j], prev_ring[j + 1]
                v4, v3 = ring[j], ring[j + 1]
                if v1 == v2:
                    bm.faces.new([v1, v3, v4])
                elif v3 == v4:
                    bm.faces.new([v1, v2, v3])
                else:
                    bm.faces.new([v1, v2, v3, v4])
        else:
            first_ring = ring
        prev_ring = ring

    for j in range(len(profile) - 1):
        v1, v2 = prev_ring[j], prev_ring[j + 1]
        v4, v3 = first_ring[j], first_ring[j + 1]
        if v1 == v2:
            bm.faces.new([v1, v3, v4])
        elif v3 == v4:
            bm.faces.new([v1, v2, v3])
        else:
            bm.faces.new([v1, v2, v3, v4])

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Pot", mesh)
    bevel = obj.modifiers.new("Bevel", "BEVEL")
    bevel.width = 0.003
    bevel.segments = 2
    return obj


def create_soil():
    mesh = bpy.data.meshes.new("SoilMesh")
    bm = bmesh.new()

    r_soil = 0.162
    z_soil = 0.27
    rings = 6
    segments = 24

    center_v = bm.verts.new((0, 0, z_soil))
    prev_ring = [center_v] * segments

    random.seed(42)

    for r_idx in range(1, rings + 1):
        r = r_soil * (r_idx / rings)
        ring = []
        for s_idx in range(segments):
            angle = (2.0 * math.pi * s_idx) / segments
            z_disp = random.uniform(-0.003, 0.003) * (1.0 - (r / r_soil) * 0.3)
            pt = bm.verts.new(
                (r * math.cos(angle), r * math.sin(angle), z_soil + z_disp)
            )
            ring.append(pt)

        for s_idx in range(segments):
            s_next = (s_idx + 1) % segments
            if r_idx == 1:
                bm.faces.new([center_v, ring[s_idx], ring[s_next]])
            else:
                bm.faces.new(
                    [
                        prev_ring[s_idx],
                        prev_ring[s_next],
                        ring[s_next],
                        ring[s_idx],
                    ]
                )

        prev_ring = ring

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return bpy.data.objects.new("Soil", mesh)


def create_stand():
    mesh = bpy.data.meshes.new("StandMesh")
    bm = bmesh.new()

    num_legs = 3
    leg_r = 0.011
    stand_r_bottom = 0.17
    stand_r_top = 0.155
    leg_h = 0.20
    ring_z = 0.14
    ring_r = 0.152

    for i in range(num_legs):
        angle = (2.0 * math.pi * i) / num_legs + (math.pi / 6.0)

        bot_center = Vector(
            (
                stand_r_bottom * math.cos(angle),
                stand_r_bottom * math.sin(angle),
                0.0,
            )
        )
        top_center = Vector(
            (stand_r_top * math.cos(angle), stand_r_top * math.sin(angle), leg_h)
        )

        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_triangles=False,
            segments=12,
            radius1=leg_r,
            radius2=leg_r * 0.85,
            depth=(top_center - bot_center).length,
            matrix=Matrix.Translation((bot_center + top_center) * 0.5)
            @ (top_center - bot_center)
            .to_track_quat("Z", "Y")
            .to_matrix()
            .to_4x4(),
        )

    bmesh.ops.create_spin(
        bm,
        geom=bmesh.ops.create_circle(
            bm,
            cap_ends=False,
            segments=12,
            radius=0.008,
            matrix=Matrix.Translation((ring_r, 0, ring_z))
            @ Matrix.Rotation(math.pi / 2, 4, "X"),
        )["verts"],
        angle=2 * math.pi,
        steps=24,
        axis=(0, 0, 1),
        cent=(0, 0, ring_z),
    )

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return bpy.data.objects.new("Stand", mesh)


def generate_all_leaves(leaf_mat):
    leaf_objs = []
    random.seed(101)

    # Inner Ring: Tall central upright leaves
    n_inner = 4
    for i in range(n_inner):
        phi = (2.0 * math.pi * i) / n_inner + random.uniform(-0.15, 0.15)
        dist = random.uniform(0.015, 0.03)
        ox = dist * math.cos(phi)
        oy = dist * math.sin(phi)

        params = {
            "height": random.uniform(0.65, 0.78),
            "max_width": random.uniform(0.058, 0.068),
            "base_width": 0.022,
            "channel_depth": 0.30,
            "thickness": 0.0045,
            "origin_xy": (ox, oy),
            "phi": phi,
            "lean_angle": math.radians(random.uniform(3.0, 7.0)),
            "twist_total": math.radians(random.uniform(-12.0, 12.0)),
            "arch_amount": random.uniform(0.02, 0.05),
            "z_offset": 0.34,
        }
        obj = create_leaf_mesh(f"SnakeLeaf_Inner_{i}", params)
        obj.data.materials.append(leaf_mat)
        leaf_objs.append(obj)

    # Middle Ring: Medium tall leaves
    n_mid = 5
    for i in range(n_mid):
        phi = (
            (2.0 * math.pi * i) / n_mid
            + (math.pi / n_mid)
            + random.uniform(-0.15, 0.15)
        )
        dist = random.uniform(0.035, 0.055)
        ox = dist * math.cos(phi)
        oy = dist * math.sin(phi)

        params = {
            "height": random.uniform(0.50, 0.65),
            "max_width": random.uniform(0.062, 0.072),
            "base_width": 0.025,
            "channel_depth": 0.26,
            "thickness": 0.004,
            "origin_xy": (ox, oy),
            "phi": phi,
            "lean_angle": math.radians(random.uniform(10.0, 18.0)),
            "twist_total": math.radians(random.uniform(-18.0, 18.0)),
            "arch_amount": random.uniform(0.04, 0.08),
            "z_offset": 0.34,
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
            "height": random.uniform(0.32, 0.48),
            "max_width": random.uniform(0.055, 0.065),
            "base_width": 0.022,
            "channel_depth": 0.22,
            "thickness": 0.0035,
            "origin_xy": (ox, oy),
            "phi": phi,
            "lean_angle": math.radians(random.uniform(20.0, 32.0)),
            "twist_total": math.radians(random.uniform(-25.0, 25.0)),
            "arch_amount": random.uniform(0.06, 0.12),
            "z_offset": 0.34,
        }
        obj = create_leaf_mesh(f"SnakeLeaf_Outer_{i}", params)
        obj.data.materials.append(leaf_mat)
        leaf_objs.append(obj)

    return leaf_objs


# ------------------------------------------------------------------------------
# Scene Assembly
# ------------------------------------------------------------------------------

collection = bpy.context.collection

# Instantiate materials
leaf_mat = create_snake_leaf_material()
pot_mat = create_pot_material()
soil_mat = create_soil_material()
stand_mat = create_stand_material()

# Parent Root
root = bpy.data.objects.new("Sansevieria_Snake_Plant", None)
collection.objects.link(root)

# Build Stand
stand_obj = create_stand()
stand_obj.data.materials.append(stand_mat)
collection.objects.link(stand_obj)
stand_obj.parent = root

# Build Pot
pot_obj = create_pot()
pot_obj.location.z = 0.08
pot_obj.data.materials.append(pot_mat)
collection.objects.link(pot_obj)
pot_obj.parent = root

# Build Soil
soil_obj = create_soil()
soil_obj.location.z = 0.08
soil_obj.data.materials.append(soil_mat)
collection.objects.link(soil_obj)
soil_obj.parent = root

# Build Leaves
leaf_objects = generate_all_leaves(leaf_mat)
for leaf_obj in leaf_objects:
    collection.objects.link(leaf_obj)
    leaf_obj.parent = root
