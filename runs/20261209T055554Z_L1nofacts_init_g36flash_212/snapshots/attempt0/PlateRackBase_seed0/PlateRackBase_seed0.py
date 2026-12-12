import math
import bmesh
import mathutils
import bpy


def clear_scene():
    """Clear default scene objects."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_dark_wood_material():
    """Create procedural dark wood grain material."""
    mat = bpy.data.materials.new(name="DarkWood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (800, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (500, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.38

    node_texcoord = nodes.new(type="ShaderNodeTexCoord")
    node_texcoord.location = (-600, 0)

    node_mapping = nodes.new(type="ShaderNodeMapping")
    node_mapping.location = (-400, 0)
    node_mapping.inputs["Scale"].default_value = (0.6, 6.0, 1.0)

    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.location = (-200, 0)
    node_noise.inputs["Scale"].default_value = 16.0
    node_noise.inputs["Detail"].default_value = 5.0
    node_noise.inputs["Roughness"].default_value = 0.6
    node_noise.inputs["Distortion"].default_value = 0.7

    node_ramp = nodes.new(type="ShaderNodeValToRGB")
    node_ramp.location = (100, 0)
    node_ramp.color_ramp.elements[0].position = 0.15
    node_ramp.color_ramp.elements[0].color = (0.065, 0.032, 0.016, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.85
    node_ramp.color_ramp.elements[1].color = (0.175, 0.088, 0.042, 1.0)

    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.location = (250, -200)
    node_bump.inputs["Strength"].default_value = 0.035
    node_bump.inputs["Distance"].default_value = 0.002

    links.new(node_texcoord.outputs["Object"], node_mapping.inputs["Vector"])
    links.new(node_mapping.outputs["Vector"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Factor"], node_ramp.inputs["Fac"])
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

    links.new(node_noise.outputs["Factor"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    return mat


def create_rubber_material():
    """Create dark rubber foot material."""
    mat = bpy.data.materials.new(name="RubberFoot")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.inputs["Base Color"].default_value = (0.03, 0.03, 0.03, 1.0)
    node_bsdf.inputs["Roughness"].default_value = 0.75

    mat.node_tree.links.new(
        node_bsdf.outputs["BSDF"], node_out.inputs["Surface"]
    )
    return mat


def create_ceramic_material():
    """Create smooth glazed ceramic material for plates."""
    mat = bpy.data.materials.new(name="Ceramic")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.inputs["Base Color"].default_value = (0.91, 0.89, 0.85, 1.0)
    node_bsdf.inputs["Roughness"].default_value = 0.12

    node_texcoord = nodes.new(type="ShaderNodeTexCoord")
    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.inputs["Scale"].default_value = 35.0

    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.inputs["Strength"].default_value = 0.004

    links.new(node_texcoord.outputs["Object"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Factor"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    return mat


def create_rail_bm(length, width, height, x_center, y_center, z_center):
    """Generate side rail beam with beveled edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= length
        v.co.y *= width
        v.co.z *= height
        v.co.x += x_center
        v.co.y += y_center
        v.co.z += z_center

    edges = list(bm.edges)
    bmesh.ops.bevel(
        bm,
        geom=edges,
        offset=0.0018,
        segments=3,
        profile=0.5,
        vertex_only=False,
    )

    me = bpy.data.meshes.new("Side_Rail")
    bm.to_mesh(me)
    bm.free()

    return bpy.data.objects.new("Side_Rail", me)


def create_crossbar_bm(x, y_start, y_end, z, radius=0.006, segments=24):
    """Generate round horizontal stretcher crossbar with tenon ends."""
    bm = bmesh.new()
    length = abs(y_end - y_start)
    y_center = (y_start + y_end) / 2.0

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
    )

    rot = mathutils.Matrix.Rotation(math.radians(90), 4, "X")
    bm.transform(rot)

    trans = mathutils.Matrix.Translation((x, y_center, z))
    bm.transform(trans)

    y_min = y_center - length / 2.0 + 0.001
    y_max = y_center + length / 2.0 - 0.001
    end_edges = [
        e
        for e in bm.edges
        if all(v.co.y < y_min for v in e.verts)
        or all(v.co.y > y_max for v in e.verts)
    ]

    if end_edges:
        bmesh.ops.bevel(
            bm,
            geom=end_edges,
            offset=0.0012,
            segments=2,
            profile=0.5,
            vertex_only=False,
        )

    me = bpy.data.meshes.new("Crossbar")
    bm.to_mesh(me)
    bm.free()

    return bpy.data.objects.new("Crossbar", me)


def create_peg_bm(x, y, z_base, height, radius=0.0055, segments=24):
    """Generate vertical dowel peg with rounded top cap and fitted base."""
    bm = bmesh.new()

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
    )

    z_center = z_base + height / 2.0
    trans = mathutils.Matrix.Translation((x, y, z_center))
    bm.transform(trans)

    z_top_threshold = z_base + height - 0.001
    top_edges = [
        e for e in bm.edges if all(v.co.z > z_top_threshold for v in e.verts)
    ]

    if top_edges:
        bmesh.ops.bevel(
            bm,
            geom=top_edges,
            offset=radius * 0.75,
            segments=4,
            profile=0.5,
            vertex_only=False,
        )

    z_bot_threshold = z_base + 0.001
    bot_edges = [
        e for e in bm.edges if all(v.co.z < z_bot_threshold for v in e.verts)
    ]

    if bot_edges:
        bmesh.ops.bevel(
            bm,
            geom=bot_edges,
            offset=0.0008,
            segments=2,
            profile=0.5,
            vertex_only=False,
        )

    me = bpy.data.meshes.new("Dowel_Peg")
    bm.to_mesh(me)
    bm.free()

    return bpy.data.objects.new("Dowel_Peg", me)


def create_foot_bm(x, y, z_top, height=0.004, radius=0.008, segments=20):
    """Generate non-slip rubber foot pad."""
    bm = bmesh.new()
    z_center = z_top - height / 2.0

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius * 0.85,
        depth=height,
    )

    trans = mathutils.Matrix.Translation((x, y, z_center))
    bm.transform(trans)

    z_bot = z_top - height + 0.0005
    bot_edges = [e for e in bm.edges if all(v.co.z < z_bot for v in e.verts)]
    if bot_edges:
        bmesh.ops.bevel(
            bm,
            geom=bot_edges,
            offset=0.0008,
            segments=2,
            profile=0.5,
            vertex_only=False,
        )

    me = bpy.data.meshes.new("Foot_Pad")
    bm.to_mesh(me)
    bm.free()

    return bpy.data.objects.new("Foot_Pad", me)


def create_plate_bm(radius=0.11, depth=0.018):
    """Generate ceramic plate model."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=48,
        radius1=radius,
        radius2=radius * 0.75,
        depth=depth,
    )

    top_faces = [f for f in bm.faces if f.normal.z > 0.8]
    if top_faces:
        bmesh.ops.inset_individual(
            bm, faces=top_faces, thickness=radius * 0.15, depth=-depth * 0.65
        )

    all_edges = list(bm.edges)
    bmesh.ops.bevel(
        bm,
        geom=all_edges,
        offset=0.0015,
        segments=3,
        profile=0.5,
        vertex_only=False,
    )

    me = bpy.data.meshes.new("Plate")
    bm.to_mesh(me)
    bm.free()

    return bpy.data.objects.new("Plate", me)


def build_wooden_plate_rack():
    clear_scene()

    # Materials
    mat_wood = create_dark_wood_material()
    mat_rubber = create_rubber_material()
    mat_ceramic = create_ceramic_material()

    # Rack structural parameters
    rack_length = 0.44  # 44 cm long
    rack_width = 0.18  # 18 cm wide
    rail_height = 0.024  # 2.4 cm high rails
    rail_width = 0.020  # 2.0 cm wide rails
    rail_y_pos = (rack_width - rail_width) / 2.0  # ±0.08 m

    num_peg_pairs = 13
    peg_height = 0.13  # 13 cm tall dowels
    peg_radius = 0.0055  # 1.1 cm diameter dowel
    peg_spacing = (rack_length - 0.05) / (num_peg_pairs - 1)
    start_x = -(rack_length - 0.05) / 2.0

    crossbar_radius = 0.006
    crossbar_x_positions = [-0.18, -0.06, 0.06, 0.18]

    parts = []

    # 1. Base Side Rails (Wood)
    for side in [-1, 1]:
        rail_obj = create_rail_bm(
            length=rack_length,
            width=rail_width,
            height=rail_height,
            x_center=0.0,
            y_center=side * rail_y_pos,
            z_center=rail_height / 2.0,
        )
        rail_obj.data.materials.append(mat_wood)
        bpy.context.collection.objects.link(rail_obj)
        parts.append(rail_obj)

    # 2. Horizontal Crossbars (Wood)
    crossbar_extend_y = rack_width + 0.006  # Slightly protruding through rails
    for cb_x in crossbar_x_positions:
        cb_obj = create_crossbar_bm(
            x=cb_x,
            y_start=-crossbar_extend_y / 2.0,
            y_end=crossbar_extend_y / 2.0,
            z=rail_height / 2.0,
            radius=crossbar_radius,
        )
        cb_obj.data.materials.append(mat_wood)
        bpy.context.collection.objects.link(cb_obj)
        parts.append(cb_obj)

    # 3. Vertical Dowel Pegs (Wood)
    for i in range(num_peg_pairs):
        px = start_x + i * peg_spacing
        for side in [-1, 1]:
            py = side * rail_y_pos
            peg_obj = create_peg_bm(
                x=px,
                y=py,
                z_base=rail_height,
                height=peg_height,
                radius=peg_radius,
            )
            peg_obj.data.materials.append(mat_wood)
            bpy.context.collection.objects.link(peg_obj)
            parts.append(peg_obj)

    # 4. Rubber Foot Pads (Rubber)
    foot_offset_x = rack_length / 2.0 - 0.025
    for sx in [-1, 1]:
        for sy in [-1, 1]:
            foot_obj = create_foot_bm(
                x=sx * foot_offset_x,
                y=sy * rail_y_pos,
                z_top=0.0,
                height=0.004,
                radius=0.008,
            )
            foot_obj.data.materials.append(mat_rubber)
            bpy.context.collection.objects.link(foot_obj)
            parts.append(foot_obj)

    # 5. Plates resting in rack slots (Ceramic)
    plate_specs = [
        {"x": start_x + 3 * peg_spacing, "radius": 0.115, "rot_y": -83.0},
        {"x": start_x + 8 * peg_spacing, "radius": 0.095, "rot_y": -83.0},
    ]

    for p_info in plate_specs:
        p_obj = create_plate_bm(radius=p_info["radius"], depth=0.018)
        p_obj.data.materials.append(mat_ceramic)

        # Positioning inside rack slot
        p_obj.rotation_euler = (0.0, math.radians(p_info["rot_y"]), 0.0)
        p_obj.location = (p_info["x"], 0.0, rail_height + p_info["radius"] * 0.72)

        bpy.context.collection.objects.link(p_obj)
        parts.append(p_obj)

    # Join all components into one unified scene object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)

    master_obj = parts[0]
    bpy.context.view_layer.objects.active = master_obj
    bpy.ops.object.join()
    master_obj.name = "Wooden_Plate_Rack"

    # Smooth shading setup
    for poly in master_obj.data.polygons:
        poly.use_smooth = True

    wn_mod = master_obj.modifiers.new(
        name="WeightedNormal", type="WEIGHTED_NORMAL"
    )
    wn_mod.keep_sharp = True

    # Adjust origin to bottom center at Z=0
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    bbox = master_obj.bound_box
    min_z = min([p[2] for p in bbox])
    master_obj.location.z -= min_z

    bpy.ops.object.select_all(action="DESELECT")
    master_obj.select_set(True)


build_wooden_plate_rack()
