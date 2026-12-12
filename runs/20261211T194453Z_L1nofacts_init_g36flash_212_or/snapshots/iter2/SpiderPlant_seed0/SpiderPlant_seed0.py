import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector

# Set random seed for reproducible procedural generation
random.seed(42)

# Clear existing objects in scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)


def create_materials():
    # 1. Spider Plant Variegated Leaf Material (Yellow-green with lighter edges)
    mat_leaf = bpy.data.materials.new(name="SpiderPlant_Leaf_Mat")
    mat_leaf.use_nodes = True
    nodes = mat_leaf.node_tree.nodes
    links = mat_leaf.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    sep_xyz = nodes.new(type="ShaderNodeSeparateXYZ")
    links.new(tex_coord.outputs["UV"], sep_xyz.inputs["Vector"])

    # Calculate U-distance from central axis (|U - 0.5| * 2.0)
    sub_half = nodes.new(type="ShaderNodeMath")
    sub_half.operation = "SUBTRACT"
    sub_half.inputs[1].default_value = 0.5
    links.new(sep_xyz.outputs["X"], sub_half.inputs[0])

    abs_node = nodes.new(type="ShaderNodeMath")
    abs_node.operation = "ABSOLUTE"
    links.new(sub_half.outputs["Value"], abs_node.inputs[0])

    mul_two = nodes.new(type="ShaderNodeMath")
    mul_two.operation = "MULTIPLY"
    mul_two.inputs[1].default_value = 2.0
    links.new(abs_node.outputs["Value"], mul_two.inputs[0])

    # Color Ramp for variegation: Yellow-Green center -> Lighter Pale-Yellow edges
    ramp = nodes.new(type="ShaderNodeValToRGB")
    c_elements = ramp.color_ramp.elements
    # Center color: rich yellow-green
    c_elements[0].position = 0.52
    c_elements[0].color = (0.20, 0.44, 0.08, 1.0)
    # Edge color: lighter pale yellow-green
    c_elements[1].position = 0.80
    c_elements[1].color = (0.88, 0.93, 0.45, 1.0)

    links.new(mul_two.outputs["Value"], ramp.inputs["Factor"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.30
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.20
    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = (0.45, 0.62, 0.12, 1.0)

    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    # 2. Pot Material (Matte warm ceramic)
    mat_pot = bpy.data.materials.new(name="Pot_Mat")
    mat_pot.use_nodes = True
    p_nodes = mat_pot.node_tree.nodes
    p_nodes.clear()
    p_out = p_nodes.new(type="ShaderNodeOutputMaterial")
    p_bsdf = p_nodes.new(type="ShaderNodeBsdfPrincipled")
    p_bsdf.inputs["Base Color"].default_value = (0.92, 0.90, 0.86, 1.0)
    p_bsdf.inputs["Roughness"].default_value = 0.25
    mat_pot.node_tree.links.new(p_bsdf.outputs["BSDF"], p_out.inputs["Surface"])

    # 3. Soil Material (Dark organic soil)
    mat_soil = bpy.data.materials.new(name="Soil_Mat")
    mat_soil.use_nodes = True
    s_nodes = mat_soil.node_tree.nodes
    s_nodes.clear()
    s_out = s_nodes.new(type="ShaderNodeOutputMaterial")
    s_bsdf = s_nodes.new(type="ShaderNodeBsdfPrincipled")
    s_bsdf.inputs["Base Color"].default_value = (0.10, 0.07, 0.04, 1.0)
    s_bsdf.inputs["Roughness"].default_value = 0.95
    mat_soil.node_tree.links.new(s_bsdf.outputs["BSDF"], s_out.inputs["Surface"])

    return mat_leaf, mat_pot, mat_soil


def create_leaf_mesh(
    bm,
    uv_layer,
    length,
    width_max,
    base_pos,
    phi,
    theta0,
    theta1,
    wave_amp=0.012,
    twist_max=12.0,
    arch_exp=1.35,
):
    n_len = 24
    n_wid = 4

    cos_p = math.cos(phi)
    sin_p = math.sin(phi)
    side_dir = Vector((-sin_p, cos_p, 0.0))

    # Calculate spine curve with gravity arching (theta0 at base to negative theta1 at tip)
    spine_pts = []
    r_curr = 0.0
    z_curr = 0.0
    step_len = length / n_len

    for i in range(n_len + 1):
        t = i / n_len
        # Elevation angle droops continuously down from theta0 to theta1
        theta_deg = theta0 - (theta0 - theta1) * (t**arch_exp)
        theta_rad = math.radians(theta_deg)

        if i > 0:
            r_curr += step_len * math.cos(theta_rad)
            z_curr += step_len * math.sin(theta_rad)

        # Gentle side-to-side sway along length
        sway = math.sin(t * math.pi * 1.3) * wave_amp * length

        cx = base_pos.x + r_curr * cos_p + side_dir.x * sway
        cy = base_pos.y + r_curr * sin_p + side_dir.y * sway
        cz = base_pos.z + z_curr

        spine_pts.append(Vector((cx, cy, cz)))

    # Compute oriented cross-section frames and generate vertex grid
    vert_grid = []

    for i in range(n_len + 1):
        t = i / n_len

        # Local tangent along blade
        if i == 0:
            tangent = (spine_pts[1] - spine_pts[0]).normalized()
        elif i == n_len:
            tangent = (spine_pts[n_len] - spine_pts[n_len - 1]).normalized()
        else:
            tangent = (spine_pts[i + 1] - spine_pts[i - 1]).normalized()

        # Binormal across blade width
        binormal = tangent.cross(Vector((0, 0, 1)))
        if binormal.length < 1e-4:
            binormal = side_dir.copy()
        else:
            binormal.normalize()

        if binormal.dot(side_dir) < 0:
            binormal = -binormal

        normal = binormal.cross(tangent).normalized()

        # Leaf twist
        twist = math.sin(t * math.pi) * twist_max
        if abs(twist) > 1e-3:
            rot_q = Quaternion(tangent, math.radians(twist))
            binormal = rot_q @ binormal
            normal = rot_q @ normal

        # Blade width profile: narrow stem, wide middle, sharp tip
        if t < 0.15:
            w_factor = 0.35 + 0.65 * (t / 0.15)
        else:
            w_factor = max(0.015, (1.0 - ((t - 0.15) / 0.85) ** 1.25))

        w = width_max * w_factor
        channel_depth = w * 0.32 * (1.0 - t * 0.45)  # V-groove channel

        row_verts = []
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]

        for u in u_vals:
            # Transverse curve forming V-shaped blade trough
            offset = binormal * (u * w * 0.5) - normal * ((1.0 - abs(u)) * channel_depth)
            v_pos = spine_pts[i] + offset
            vert = bm.verts.new(v_pos)
            u_uv = (u + 1.0) * 0.5
            v_uv = t
            row_verts.append((vert, u_uv, v_uv))

        vert_grid.append(row_verts)

    # Build Quad faces with UV mapping
    for i in range(n_len):
        for j in range(n_wid):
            v0, u0, vt0 = vert_grid[i][j]
            v1, u1, vt1 = vert_grid[i][j + 1]
            v2, u2, vt2 = vert_grid[i + 1][j + 1]
            v3, u3, vt3 = vert_grid[i + 1][j]

            try:
                face = bm.faces.new((v0, v1, v2, v3))
                face.smooth = True
                loops = face.loops
                loops[0][uv_layer].uv = (u0, vt0)
                loops[1][uv_layer].uv = (u1, vt1)
                loops[2][uv_layer].uv = (u2, vt2)
                loops[3][uv_layer].uv = (u3, vt3)
            except ValueError:
                pass


def build_stolon_runner(bm, uv_layer, start_pos, phi, length):
    n_pts = 18
    pts = []
    for i in range(n_pts + 1):
        t = i / n_pts
        r = length * (0.15 * t + 0.85 * (t**0.75))
        z = start_pos.z + length * (0.18 * t - 0.82 * (t**1.8))
        sway = math.sin(t * math.pi * 2.0) * 0.025
        x = start_pos.x + r * math.cos(phi) - sway * math.sin(phi)
        y = start_pos.y + r * math.sin(phi) + sway * math.cos(phi)
        pts.append(Vector((x, y, z)))

    stem_radius = 0.0022
    n_sides = 6
    prev_ring = None
    for i, p in enumerate(pts):
        tangent = (
            (pts[i + 1] - p).normalized()
            if i < n_pts
            else (p - pts[i - 1]).normalized()
        )
        binormal = Vector((-math.sin(phi), math.cos(phi), 0.0)).normalized()
        normal = binormal.cross(tangent).normalized()

        ring_verts = []
        for s in range(n_sides):
            ang = s * 2 * math.pi / n_sides
            v_offset = (
                binormal * math.cos(ang) + normal * math.sin(ang)
            ) * stem_radius
            v = bm.verts.new(p + v_offset)
            ring_verts.append(v)

        if prev_ring:
            for s in range(n_sides):
                s_next = (s + 1) % n_sides
                f = bm.faces.new(
                    [
                        prev_ring[s],
                        prev_ring[s_next],
                        ring_verts[s_next],
                        ring_verts[s],
                    ]
                )
                f.smooth = True
                for loop in f.loops:
                    loop[uv_layer].uv = (0.5, 0.5)
        prev_ring = ring_verts

    # Plantlets (spiderettes) along runner
    node_indices = [int(n_pts * 0.65), n_pts]
    for idx in node_indices:
        baby_pos = pts[idx]
        n_baby_leaves = 14 if idx == n_pts else 9
        for b in range(n_baby_leaves):
            b_frac = b / n_baby_leaves
            b_phi = b * 2.39996 + random.uniform(-0.25, 0.25)
            b_len = (
                random.uniform(0.08, 0.14)
                if idx == n_pts
                else random.uniform(0.05, 0.09)
            )
            b_theta0 = 45.0 * (1.0 - b_frac) + 18.0 * b_frac
            b_theta1 = -20.0 * (1.0 - b_frac) - 65.0 * b_frac
            create_leaf_mesh(
                bm,
                uv_layer,
                b_len,
                0.007,
                baby_pos,
                b_phi,
                b_theta0,
                b_theta1,
                wave_amp=0.006,
                twist_max=6.0,
                arch_exp=1.3,
            )


def build_pot_and_soil(mat_pot, mat_soil):
    bm = bmesh.new()
    r_top = 0.145
    r_bot = 0.098
    h_pot = 0.22
    z_top = 0.01
    z_bot = z_top - h_pot
    n_seg = 36

    # Pot outer bottom
    bot_verts = [
        bm.verts.new(
            (
                r_bot * math.cos(i * 2 * math.pi / n_seg),
                r_bot * math.sin(i * 2 * math.pi / n_seg),
                z_bot,
            )
        )
        for i in range(n_seg)
    ]
    f_bot = bm.faces.new(bot_verts)
    f_bot.material_index = 0

    # Pot outer top rim
    top_verts = [
        bm.verts.new(
            (
                r_top * math.cos(i * 2 * math.pi / n_seg),
                r_top * math.sin(i * 2 * math.pi / n_seg),
                z_top,
            )
        )
        for i in range(n_seg)
    ]

    for i in range(n_seg):
        i_next = (i + 1) % n_seg
        f = bm.faces.new(
            [bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]]
        )
        f.material_index = 0

    # Pot inner rim & soil level
    r_in = r_top - 0.012
    z_in = z_top - 0.02
    in_verts = [
        bm.verts.new(
            (
                r_in * math.cos(i * 2 * math.pi / n_seg),
                r_in * math.sin(i * 2 * math.pi / n_seg),
                z_in,
            )
        )
        for i in range(n_seg)
    ]

    for i in range(n_seg):
        i_next = (i + 1) % n_seg
        f = bm.faces.new(
            [top_verts[i], top_verts[i_next], in_verts[i_next], in_verts[i]]
        )
        f.material_index = 0

    # Soil top surface
    f_soil = bm.faces.new(list(reversed(in_verts)))
    f_soil.material_index = 1

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Pot_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    pot_obj = bpy.data.objects.new("SpiderPlant_Pot", mesh)
    pot_obj.data.materials.append(mat_pot)
    pot_obj.data.materials.append(mat_soil)
    bpy.context.collection.objects.link(pot_obj)


def generate_spider_plant():
    mat_leaf, mat_pot, mat_soil = create_materials()

    # Create Pot & Soil base
    build_pot_and_soil(mat_pot, mat_soil)

    # Build Plant Foliage Mesh
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    n_leaves = 135
    golden_angle = 2.39996323

    # Dense spherical rosette generation with graceful cascading downward leaf arcs
    for k in range(n_leaves):
        frac = k / float(n_leaves)  # 0 at center crown, 1 at outer perimeter

        phi = k * golden_angle + random.uniform(-0.06, 0.06)
        r_base = 0.002 + 0.048 * (frac**0.65)
        z_base = 0.005 + 0.070 * ((1.0 - frac) ** 0.8)

        base_pos = Vector(
            (r_base * math.cos(phi), r_base * math.sin(phi), z_base)
        )

        # Leaf lengths: outer/mid leaves are longer and cascade over pot edge
        length = (
            0.22 + 0.38 * math.sin(math.pi * (frac**0.55))
        ) * random.uniform(0.92, 1.08)

        width_max = (
            0.011 + 0.009 * math.sin(math.pi * frac)
        ) * random.uniform(0.9, 1.1)

        # Arching curvature parameters:
        # Inner crown leaves: high initial angle (~78°), arch down to negative angle (~ -28°)
        # Outer leaves: lower initial angle (~32°), droop heavily down (~ -82°) cascading past pot rim
        theta0 = (
            78.0 * (1.0 - (frac**0.6))
            + 32.0 * (frac**0.6)
            + random.uniform(-3.0, 3.0)
        )
        theta1 = -28.0 * (1.0 - frac) - 82.0 * frac + random.uniform(-4.0, 4.0)

        wave_amp = random.uniform(0.010, 0.022)
        twist_max = random.uniform(-14.0, 14.0)
        arch_exp = random.uniform(1.25, 1.50)

        create_leaf_mesh(
            bm,
            uv_layer,
            length,
            width_max,
            base_pos,
            phi,
            theta0,
            theta1,
            wave_amp,
            twist_max,
            arch_exp,
        )

    # Add stolons (cascading plantlet runners)
    n_stolons = 5
    for s in range(n_stolons):
        phi_stolon = s * (2.0 * math.pi / n_stolons) + random.uniform(-0.3, 0.3)
        stolon_len = random.uniform(0.68, 0.88)
        stolon_start = Vector(
            (
                0.02 * math.cos(phi_stolon),
                0.02 * math.sin(phi_stolon),
                0.035,
            )
        )
        build_stolon_runner(
            bm, uv_layer, stolon_start, phi_stolon, stolon_len
        )

    # Finalize Foliage Mesh Object
    mesh_foliage = bpy.data.meshes.new("SpiderPlant_Foliage_Mesh")
    bm.to_mesh(mesh_foliage)
    bm.free()

    foliage_obj = bpy.data.objects.new("SpiderPlant_Foliage", mesh_foliage)
    foliage_obj.data.materials.append(mat_leaf)
    bpy.context.collection.objects.link(foliage_obj)


def setup_elevated_perspective():
    # Set up camera from an elevated angle showing cascading rosette
    cam_data = bpy.data.cameras.new("ElevatedCamera")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("ElevatedCamera", cam_data)

    cam_obj.location = Vector((0.95, -0.95, 0.70))

    target = Vector((0.0, 0.0, -0.02))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()

    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key lighting
    light_data = bpy.data.lights.new("SunKey", type="SUN")
    light_data.energy = 3.8
    light_data.angle = math.radians(15.0)
    light_obj = bpy.data.objects.new("SunKey", light_data)
    light_obj.location = Vector((2.0, -1.5, 3.0))
    light_obj.rotation_euler = Vector(
        (math.radians(45), math.radians(15), math.radians(30))
    )
    bpy.context.collection.objects.link(light_obj)

    # Fill lighting
    fill_data = bpy.data.lights.new("AreaFill", type="AREA")
    fill_data.energy = 35.0
    fill_data.size = 1.8
    fill_obj = bpy.data.objects.new("AreaFill", fill_data)
    fill_obj.location = Vector((-2.0, 1.5, 2.0))
    fill_obj.rotation_euler = Vector(
        (math.radians(-30), math.radians(-30), math.radians(120))
    )
    bpy.context.collection.objects.link(fill_obj)


# Execute procedural model construction
generate_spider_plant()
setup_elevated_perspective()
