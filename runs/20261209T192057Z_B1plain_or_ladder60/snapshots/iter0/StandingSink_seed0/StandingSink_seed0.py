import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def set_shade_smooth(obj):
    select_only(obj)
    bpy.ops.object.shade_smooth()


def create_forest_green_marble_material():
    mat = bpy.data.materials.new(name="ForestGreenMarble")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    mapping = nodes.new(type="ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2.0, 2.0, 2.0)

    noise1 = nodes.new(type="ShaderNodeTexNoise")
    noise1.inputs["Scale"].default_value = 5.0
    noise1.inputs["Detail"].default_value = 10.0
    noise1.inputs["Roughness"].default_value = 0.55
    noise1.inputs["Distortion"].default_value = 1.8

    noise2 = nodes.new(type="ShaderNodeTexNoise")
    noise2.inputs["Scale"].default_value = 14.0
    noise2.inputs["Detail"].default_value = 8.0
    noise2.inputs["Roughness"].default_value = 0.65

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"

    # Marble color palette: Dark forest green with lighter green & white veins
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.006, 0.028, 0.012, 1.0)

    ramp.color_ramp.elements.new(0.50)
    ramp.color_ramp.elements[1].position = 0.50
    ramp.color_ramp.elements[1].color = (0.018, 0.075, 0.035, 1.0)

    ramp.color_ramp.elements.new(0.82)
    ramp.color_ramp.elements[2].position = 0.82
    ramp.color_ramp.elements[2].color = (0.08, 0.22, 0.12, 1.0)

    ramp.color_ramp.elements.new(0.95)
    ramp.color_ramp.elements[3].position = 0.95
    ramp.color_ramp.elements[3].color = (0.72, 0.82, 0.74, 1.0)

    links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise1.inputs["Vector"])
    links.new(noise1.outputs["Fac"], noise2.inputs["Vector"])
    links.new(noise2.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.10
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.5
    elif "Coat" in bsdf.inputs:
        bsdf.inputs["Coat"].default_value = 0.5

    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


def create_chrome_material():
    mat = bpy.data.materials.new(name="Chrome")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.96, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.05

    mat.node_tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


def make_rounded_rect_ring(bm, width, depth, radius, z, num_corner_verts=5):
    half_w = max(0.001, width / 2.0 - radius)
    half_d = max(0.001, depth / 2.0 - radius)

    verts = []
    centers = [
        (half_w, half_d),
        (-half_w, half_d),
        (-half_w, -half_d),
        (half_w, -half_d),
    ]
    angles = [
        (0, math.pi / 2),
        (math.pi / 2, math.pi),
        (math.pi, 3 * math.pi / 2),
        (3 * math.pi / 2, 2 * math.pi),
    ]

    for (cx, cy), (a_start, a_end) in zip(centers, angles):
        for i in range(num_corner_verts):
            t = i / (num_corner_verts - 1) if num_corner_verts > 1 else 0
            angle = a_start + t * (a_end - a_start)
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            verts.append(bm.verts.new((x, y, z)))

    return verts


def build_pedestal(marble_mat):
    bm = bmesh.new()

    # Pedestal vertical profiles (z, width, depth, radius)
    ped_profiles = [
        (0.00, 0.40, 0.36, 0.07),  # Base bottom
        (0.03, 0.40, 0.36, 0.07),  # Base bottom rim
        (0.05, 0.36, 0.32, 0.06),  # Base step 1
        (0.09, 0.34, 0.30, 0.05),  # Base top step
        (0.14, 0.24, 0.22, 0.04),  # Transition waist
        (0.28, 0.18, 0.16, 0.035),  # Narrow central column
        (0.48, 0.19, 0.17, 0.038),  # Mid shaft
        (0.62, 0.25, 0.21, 0.048),  # Upper flare
        (0.69, 0.31, 0.26, 0.055),  # Top flare
        (0.71, 0.33, 0.28, 0.06),  # Interface ring
    ]

    rings = []
    for z, w, d, r in ped_profiles:
        ring = make_rounded_rect_ring(bm, w, d, r, z, num_corner_verts=5)
        rings.append(ring)

    for k in range(len(rings) - 1):
        r1 = rings[k]
        r2 = rings[k + 1]
        n = len(r1)
        for i in range(n):
            i_next = (i + 1) % n
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    bm.faces.new(rings[0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("PedestalMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Pedestal", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(marble_mat)

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2
    subsurf.levels = 2

    return obj


def build_basin(marble_mat):
    bm = bmesh.new()

    # Basin outer flared shell profiles (z, width, depth, radius)
    basin_profiles = [
        (0.71, 0.33, 0.28, 0.06),  # Pedestal interface
        (0.76, 0.52, 0.42, 0.07),  # Lower body flare
        (0.83, 0.67, 0.53, 0.08),  # Upper body flare
        (0.87, 0.69, 0.55, 0.08),  # Outer rim top
        (0.87, 0.65, 0.51, 0.065),  # Inner rim edge
    ]

    b_rings = []
    for z, w, d, r in basin_profiles:
        ring = make_rounded_rect_ring(bm, w, d, r, z, num_corner_verts=5)
        b_rings.append(ring)

    for k in range(len(b_rings) - 1):
        r1 = b_rings[k]
        r2 = b_rings[k + 1]
        n = len(r1)
        for i in range(n):
            i_next = (i + 1) % n
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Inner bowl cavity and flat back faucet deck creation
    inner_ring = b_rings[-1]
    n_verts = len(inner_ring)

    deck_z = 0.855
    bowl_mid_z = 0.77
    bowl_bot_z = 0.725

    # Ring 1: Deck / Bowl Top Slope
    r_inner_1 = []
    for v in inner_ring:
        x, y, z = v.co.x, v.co.y, v.co.z
        nx = x * 0.92
        ny = y * 0.92
        nz = deck_z if y > 0.08 else z - 0.03
        r_inner_1.append(bm.verts.new((nx, ny, nz)))

    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        bm.faces.new(
            [inner_ring[i], inner_ring[i_next], r_inner_1[i_next], r_inner_1[i]]
        )

    # Ring 2: Mid Bowl slope & flat back ledge
    r_inner_2 = []
    for v in r_inner_1:
        x, y, z = v.co.x, v.co.y, v.co.z
        nx = x * 0.76
        if y > 0.08:
            ny = y * 0.85
            nz = deck_z - 0.005
        else:
            ny = (y - (-0.03)) * 0.70 + (-0.03)
            nz = bowl_mid_z
        r_inner_2.append(bm.verts.new((nx, ny, nz)))

    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        bm.faces.new(
            [r_inner_1[i], r_inner_1[i_next], r_inner_2[i_next], r_inner_2[i]]
        )

    # Ring 3: Basin floor surrounding drain
    r_inner_3 = []
    for v in r_inner_2:
        x, y, z = v.co.x, v.co.y, v.co.z
        if y > 0.08:
            nx = x * 0.48
            ny = 0.06
            nz = bowl_bot_z + 0.02
        else:
            nx = x * 0.44
            ny = (y - (-0.03)) * 0.44 + (-0.03)
            nz = bowl_bot_z
        r_inner_3.append(bm.verts.new((nx, ny, nz)))

    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        bm.faces.new(
            [r_inner_2[i], r_inner_2[i_next], r_inner_3[i_next], r_inner_3[i]]
        )

    # Drain hole recessed ring
    drain_center_y = -0.03
    drain_r = 0.038
    drain_top_z = bowl_bot_z - 0.005
    drain_verts = []
    for i in range(n_verts):
        ang = 2 * math.pi * i / n_verts
        dx = drain_r * math.cos(ang)
        dy = drain_center_y + drain_r * math.sin(ang)
        drain_verts.append(bm.verts.new((dx, dy, drain_top_z)))

    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        bm.faces.new([
            r_inner_3[i],
            r_inner_3[i_next],
            drain_verts[i_next],
            drain_verts[i],
        ])

    # Drop drain cylinder down
    drain_bot_verts = []
    for v in drain_verts:
        drain_bot_verts.append(bm.verts.new((v.co.x, v.co.y, drain_top_z - 0.03)))

    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        bm.faces.new([
            drain_verts[i],
            drain_verts[i_next],
            drain_bot_verts[i_next],
            drain_bot_verts[i],
        ])

    bm.faces.new(drain_bot_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("BasinMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Basin", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(marble_mat)

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2
    subsurf.levels = 2

    return obj, (0, drain_center_y, drain_top_z), deck_z


def create_drain_hardware(chrome_mat, center):
    cx, cy, cz = center

    # Flange collar
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.040, depth=0.004, location=(cx, cy, cz + 0.002), vertices=32
    )
    flange = bpy.context.active_object
    flange.name = "DrainFlange"
    flange.data.materials.append(chrome_mat)

    # Pop-up stopper
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.028, depth=0.008, location=(cx, cy, cz + 0.007), vertices=32
    )
    stopper = bpy.context.active_object
    stopper.name = "DrainStopper"
    stopper.data.materials.append(chrome_mat)

    bev = stopper.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.0015
    bev.segments = 3


def create_overflow_hole(chrome_mat, center):
    cx, cy, cz = center
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.013,
        minor_radius=0.003,
        location=(cx, cy, cz),
        rotation=(math.pi / 2.3, 0, 0),
        major_segments=24,
        minor_segments=12,
    )
    overflow = bpy.context.active_object
    overflow.name = "OverflowRing"
    overflow.data.materials.append(chrome_mat)


def create_faucet_assembly(chrome_mat, deck_y, deck_z):
    # Central Gooseneck Spout Base
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.028, depth=0.016, location=(0, deck_y, deck_z + 0.008), vertices=32
    )
    base = bpy.context.active_object
    base.name = "FaucetBase"
    base.data.materials.append(chrome_mat)

    # Gooseneck Curve Spout
    curve_data = bpy.data.curves.new(name="GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.011
    curve_data.bevel_resolution = 8

    spline = curve_data.splines.new("BEZIER")
    pts = [
        (0.0, deck_y, deck_z + 0.015),
        (0.0, deck_y + 0.005, deck_z + 0.24),
        (0.0, deck_y - 0.07, deck_z + 0.24),
        (0.0, deck_y - 0.11, deck_z + 0.14),
    ]

    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = Vector(p)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    spout_curve_obj = bpy.data.objects.new("GooseneckSpoutCurve", curve_data)
    bpy.context.collection.objects.link(spout_curve_obj)

    select_only(spout_curve_obj)
    bpy.ops.object.convert(target="MESH")
    spout_mesh = bpy.context.active_object
    spout_mesh.name = "GooseneckSpout"
    spout_mesh.data.materials.append(chrome_mat)

    # Aerator Tip
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0135,
        depth=0.018,
        location=(0, deck_y - 0.11, deck_z + 0.138),
        rotation=(math.radians(15), 0, 0),
        vertices=24,
    )
    aerator = bpy.context.active_object
    aerator.name = "AeratorTip"
    aerator.data.materials.append(chrome_mat)

    # Dual Handles (Hot & Cold)
    handle_x_positions = [-0.16, 0.16]
    for side, x_pos in zip(["Hot", "Cold"], handle_x_positions):
        # Handle Base Escutcheon
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.026,
            depth=0.014,
            location=(x_pos, deck_y, deck_z + 0.007),
            vertices=32,
        )
        h_base = bpy.context.active_object
        h_base.name = f"HandleBase_{side}"
        h_base.data.materials.append(chrome_mat)

        # Stem Collar
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.012,
            depth=0.035,
            location=(x_pos, deck_y, deck_z + 0.028),
            vertices=24,
        )
        h_stem = bpy.context.active_object
        h_stem.name = f"HandleStem_{side}"
        h_stem.data.materials.append(chrome_mat)

        # Top Hub
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.016,
            depth=0.018,
            location=(x_pos, deck_y, deck_z + 0.050),
            vertices=24,
        )
        h_hub = bpy.context.active_object
        h_hub.name = f"HandleHub_{side}"
        h_hub.data.materials.append(chrome_mat)

        # Classic 4-Prong Cross Handle
        for angle_deg in [0, 90, 180, 270]:
            rad = math.radians(angle_deg)
            prong_len = 0.032
            px = x_pos + (prong_len / 2.0 + 0.008) * math.cos(rad)
            py = deck_y + (prong_len / 2.0 + 0.008) * math.sin(rad)
            pz = deck_z + 0.050

            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.0055,
                depth=prong_len,
                location=(px, py, pz),
                rotation=(0, math.pi / 2, rad),
                vertices=16,
            )
            prong = bpy.context.active_object
            prong.name = f"Prong_{side}_{angle_deg}"
            prong.data.materials.append(chrome_mat)

            # Prong Spherical End Cap
            cap_x = x_pos + (prong_len + 0.008) * math.cos(rad)
            cap_y = deck_y + (prong_len + 0.008) * math.sin(rad)
            bpy.ops.mesh.primitive_uv_sphere_add(
                radius=0.0065, location=(cap_x, cap_y, pz), segments=16
            )
            cap = bpy.context.active_object
            cap.name = f"ProngCap_{side}_{angle_deg}"
            cap.data.materials.append(chrome_mat)


def build_pedestal_sink():
    clear_scene()

    marble_mat = create_forest_green_marble_material()
    chrome_mat = create_chrome_material()

    pedestal_obj = build_pedestal(marble_mat)
    basin_obj, drain_center, deck_z = build_basin(marble_mat)

    create_drain_hardware(chrome_mat, drain_center)
    create_overflow_hole(chrome_mat, center=(0, -0.21, 0.79))
    create_faucet_assembly(chrome_mat, deck_y=0.17, deck_z=deck_z)

    for obj in bpy.data.objects:
        if obj.type == "MESH":
            set_shade_smooth(obj)

    select_only(basin_obj)


build_pedestal_sink()
