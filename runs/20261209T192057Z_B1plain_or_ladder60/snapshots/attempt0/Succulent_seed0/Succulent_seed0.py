import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_base_leaf_bmesh(u_count=16, v_count=16):
    """Generates a single, highly detailed fleshy succulent leaf mesh in local space along +X."""
    bm = bmesh.new()
    grid = []

    for i in range(u_count + 1):
        u = i / u_count  # 0 to 1 along length

        if i == u_count:
            # Apiculus (sharp pointed tip at the end)
            w = 0.0
            th = 0.0
            z_bend = -0.12 + 0.08
        else:
            # Width profile: narrow base, wide middle (u ~ 0.55), sharp tip
            w_factor = (math.sin(u * math.pi * 0.88) ** 0.75) * (1.0 - u**3)
            w = 0.18 + 0.82 * w_factor

            # Thickness profile: plump base/center tapering near tip
            th_factor = (math.sin(u * math.pi * 0.82) ** 0.85) * (
                1.0 - u * 0.65
            )
            th = 0.28 + 0.72 * th_factor

            # Gentle curvature along length (arches slightly downward then turns up at tip)
            z_bend = -0.13 * (u**1.5) + 0.09 * (u**3.5)

        row = []
        for j in range(v_count):
            phi = (j / v_count) * 2.0 * math.pi
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)

            x = u

            # Cross-section: top side is flattened/slightly concave, bottom side is keeled/rounded
            y = cos_p * 0.42 * w

            if sin_p >= 0:
                # Top surface (concave center flattening)
                z = sin_p * 0.22 * th * (1.0 - 0.22 * (cos_p**2))
            else:
                # Bottom surface with rounded keel
                keel = 1.0 + 0.16 * (1.0 - abs(cos_p))
                z = sin_p * 0.28 * th * keel

            z += z_bend

            if i == u_count:
                v = bm.verts.new(Vector((1.04, 0.0, z_bend + 0.015)))
            else:
                v = bm.verts.new(Vector((x, y, z)))
            row.append(v)

        grid.append(row)

    # Build quads
    for i in range(u_count):
        for j in range(v_count):
            j_next = (j + 1) % v_count
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][j_next]
            v4 = grid[i][j_next]

            if i == u_count - 1 and v2 == v3:
                continue

            try:
                bm.faces.new((v1, v2, v3, v4))
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def add_central_filaments(target_bm, count=22):
    """Adds small protruding filaments/stamens at the core of the rosette."""
    for i in range(count):
        angle = i * (2.0 * math.pi / count) + (i * 0.37)
        r_base = 0.015 + 0.035 * ((i % 5) / 5.0)
        h = 0.20 + 0.07 * (math.sin(i * 1.7) * 0.5 + 0.5)

        x0 = r_base * math.cos(angle)
        y0 = r_base * math.sin(angle)
        z0 = 0.34

        segs = 6
        rad = 0.0065
        stem_rings = []

        for s in range(segs + 1):
            sf = s / segs
            curv = 0.022 * (sf**1.8)
            cx = x0 + curv * math.cos(angle)
            cy = y0 + curv * math.sin(angle)
            cz = z0 + h * sf

            ring = []
            for k in range(6):
                ka = k * (2.0 * math.pi / 6)
                r_curr = rad * (1.0 - 0.35 * sf)
                rx = r_curr * math.cos(ka)
                ry = r_curr * math.sin(ka)
                ring.append(target_bm.verts.new(Vector((cx + rx, cy + ry, cz))))
            stem_rings.append(ring)

        for s in range(segs):
            for k in range(6):
                kn = (k + 1) % 6
                target_bm.faces.new(
                    (
                        stem_rings[s][k],
                        stem_rings[s + 1][k],
                        stem_rings[s + 1][kn],
                        stem_rings[s][kn],
                    )
                )

        # Bulbous tip at filament apex
        tip_center = Vector(
            (
                x0 + 0.022 * math.cos(angle),
                y0 + 0.022 * math.sin(angle),
                z0 + h + 0.01,
            )
        )
        tip_bm = bmesh.new()
        bmesh.ops.create_uvsphere(
            tip_bm, u_segments=8, v_segments=6, radius=0.013
        )
        bmesh.ops.scale(
            tip_bm, vec=Vector((1.0, 1.0, 1.35)), verts=tip_bm.verts
        )
        bmesh.ops.translate(tip_bm, vec=tip_center, verts=tip_bm.verts)

        v_map = {}
        for tv in tip_bm.verts:
            v_map[tv] = target_bm.verts.new(tv.co)
        for tf in tip_bm.faces:
            target_bm.faces.new([v_map[tv] for tv in tf.verts])
        tip_bm.free()


def add_stem_base(target_bm):
    """Creates a unified stem core at the base of the plant."""
    stem_bm = bmesh.new()
    bmesh.ops.create_cone(
        stem_bm,
        cap_ends=True,
        cap_tris=False,
        segments=24,
        radius1=0.32,
        radius2=0.07,
        depth=0.35,
    )
    bmesh.ops.translate(
        stem_bm, vec=Vector((0, 0, -0.14)), verts=stem_bm.verts
    )

    v_map = {}
    for sv in stem_bm.verts:
        v_map[sv] = target_bm.verts.new(sv.co)
    for sf in stem_bm.faces:
        target_bm.faces.new([v_map[sv] for sv in sf.verts])
    stem_bm.free()


def build_succulent_mesh(num_leaves=75):
    """Assembles all rosette leaves, central filaments, and stem into a single mesh."""
    master_bm = bmesh.new()
    leaf_template = create_base_leaf_bmesh()

    golden_angle = 137.50776 * (math.pi / 180.0)

    for i in range(num_leaves):
        t = i / (num_leaves - 1)  # 0 = outer, 1 = inner core

        azimuth = i * golden_angle

        # Radial positioning and height progression
        r = 0.09 + 0.28 * ((1.0 - t) ** 1.3)
        z = -0.06 + 0.42 * (t**0.82)

        # Leaf pitch angle (outer leaves almost flat, inner leaves upright)
        pitch = math.radians(6.0 + 79.0 * (t**1.35))

        # Scaling: leaves shrink towards the center but stay plump
        sx = 1.38 * (1.0 - 0.70 * (t**0.75))
        sy = 0.62 * (1.0 - 0.65 * (t**0.75))
        sz = 0.34 * (1.0 - 0.42 * (t**0.65))

        # Construct transformation matrix
        trans_mat = Matrix.Translation(
            Vector((r * math.cos(azimuth), r * math.sin(azimuth), z))
        )
        rot_z = Matrix.Rotation(azimuth, 4, "Z")
        rot_pitch = Matrix.Rotation(-pitch, 4, "Y")
        scale_mat = Matrix.Diagonal((sx, sy, sz, 1.0))

        transform = trans_mat @ rot_z @ rot_pitch @ scale_mat

        # Copy leaf template into master bmesh
        v_map = {}
        for v in leaf_template.verts:
            v_map[v] = master_bm.verts.new(transform @ v.co)
        for f in leaf_template.faces:
            try:
                master_bm.faces.new([v_map[v] for v in f.verts])
            except ValueError:
                pass

    leaf_template.free()

    # Add core features
    add_central_filaments(master_bm, count=22)
    add_stem_base(master_bm)

    # Set smooth shading
    for f in master_bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(master_bm, faces=master_bm.faces)

    mesh = bpy.data.meshes.new("SucculentMesh")
    master_bm.to_mesh(mesh)
    master_bm.free()
    return mesh


def create_succulent_material():
    """Generates a procedural soft pale pink material with waxy surface detail and SSS."""
    mat = bpy.data.materials.new(name="SoftPalePinkSucculent")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output_node = nodes.new(type="ShaderNodeOutputMaterial")
    output_node.location = (500, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)

    # Gradient mapping from object center outward
    geom_node = nodes.new(type="ShaderNodeNewGeometry")
    geom_node.location = (-700, 100)

    vec_math = nodes.new(type="ShaderNodeVectorMath")
    vec_math.operation = "DISTANCE"
    vec_math.location = (-500, 100)

    map_range = nodes.new(type="ShaderNodeMapRange")
    map_range.location = (-320, 100)
    map_range.inputs["From Min"].default_value = 0.05
    map_range.inputs["From Max"].default_value = 1.65

    color_ramp = nodes.new(type="ShaderNodeValToRGB")
    color_ramp.location = (-100, 100)

    # Pale pink color gradient (Inner pale cream-pink -> Soft pink -> Soft rosy tips)
    color_ramp.color_ramp.elements[0].position = 0.0
    color_ramp.color_ramp.elements[0].color = (0.95, 0.86, 0.88, 1.0)

    color_ramp.color_ramp.elements.new(0.5)
    color_ramp.color_ramp.elements[1].position = 0.55
    color_ramp.color_ramp.elements[1].color = (0.93, 0.73, 0.79, 1.0)

    color_ramp.color_ramp.elements[2].position = 1.0
    color_ramp.color_ramp.elements[2].color = (0.87, 0.56, 0.64, 1.0)

    # Noise texture for subtle waxy farina surface detail
    noise_tex = nodes.new(type="ShaderNodeTexNoise")
    noise_tex.location = (-500, -180)
    noise_tex.inputs["Scale"].default_value = 45.0
    noise_tex.inputs["Detail"].default_value = 3.0
    noise_tex.inputs["Roughness"].default_value = 0.55

    noise_range = nodes.new(type="ShaderNodeMapRange")
    noise_range.location = (-300, -180)
    noise_range.inputs["From Min"].default_value = 0.2
    noise_range.inputs["From Max"].default_value = 0.8
    noise_range.inputs["To Min"].default_value = 0.32
    noise_range.inputs["To Max"].default_value = 0.44

    # Node connections
    links.new(geom_node.outputs["Position"], vec_math.inputs[0])
    links.new(vec_math.outputs["Value"], map_range.inputs["Value"])
    links.new(map_range.outputs["Result"], color_ramp.inputs["Fac"])
    links.new(color_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    links.new(noise_tex.outputs["Fac"], noise_range.inputs["Value"])
    links.new(noise_range.outputs["Result"], bsdf.inputs["Roughness"])
    links.new(bsdf.outputs["BSDF"], output_node.inputs["Surface"])

    # Configure translucent fleshy look
    def set_socket(name, val):
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = val

    set_socket("Subsurface Weight", 0.38)
    set_socket("Subsurface Scale", 0.07)
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (0.95, 0.55, 0.60)

    return mat


def setup_scene(obj):
    """Sets up elevated three-quarter view camera and lighting."""
    # Camera
    cam_data = bpy.data.cameras.new("SucculentCamera")
    cam_data.lens = 85
    cam_obj = bpy.data.objects.new("SucculentCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    # Elevated three-quarter perspective placement
    cam_obj.location = Vector((3.0, -3.0, 2.3))
    target = Vector((0.0, 0.0, 0.15))

    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "U")
    cam_obj.rotation_euler = rot_quat.to_euler()

    # Lighting
    key_light_data = bpy.data.lights.new(name="KeyLight", type="AREA")
    key_light_data.energy = 160.0
    key_light_data.size = 2.5
    key_light_data.color = (1.0, 0.96, 0.95)
    key_light = bpy.data.objects.new("KeyLight", key_light_data)
    key_light.location = Vector((2.5, -2.0, 3.5))
    key_light.rotation_euler = (
        (Vector((0, 0, 0.15)) - key_light.location).to_track_quat("-Z", "U").to_euler()
    )
    bpy.context.collection.objects.link(key_light)

    fill_light_data = bpy.data.lights.new(name="FillLight", type="AREA")
    fill_light_data.energy = 70.0
    fill_light_data.size = 3.5
    fill_light_data.color = (0.92, 0.94, 1.0)
    fill_light = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light.location = Vector((-2.5, 2.0, 2.0))
    fill_light.rotation_euler = (
        (Vector((0, 0, 0.15)) - fill_light.location).to_track_quat("-Z", "U").to_euler()
    )
    bpy.context.collection.objects.link(fill_light)

    rim_light_data = bpy.data.lights.new(name="RimLight", type="SPOT")
    rim_light_data.energy = 120.0
    rim_light_data.spot_size = math.radians(45)
    rim_light_data.color = (1.0, 0.90, 0.92)
    rim_light = bpy.data.objects.new("RimLight", rim_light_data)
    rim_light.location = Vector((-1.5, -2.8, 3.0))
    rim_light.rotation_euler = (
        (Vector((0, 0, 0.15)) - rim_light.location).to_track_quat("-Z", "U").to_euler()
    )
    bpy.context.collection.objects.link(rim_light)


def main():
    clear_scene()

    # Create succulent mesh
    mesh = build_succulent_mesh(num_leaves=75)
    succulent_obj = bpy.data.objects.new("PalePinkSucculent", mesh)
    bpy.context.collection.objects.link(succulent_obj)

    # Apply Subdivision Surface modifier for ultra-smooth organic realism
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Apply material
    mat = create_succulent_material()
    succulent_obj.data.materials.append(mat)

    # Setup camera and lighting
    setup_scene(succulent_obj)


main()
