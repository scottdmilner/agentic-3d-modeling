import bpy
import bmesh
import math
import mathutils


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_base_dome():
    mesh = bpy.data.meshes.new("HoneycombDomeMesh")
    obj = bpy.data.objects.new("HoneycombDome", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=2.0)

    for v in bm.verts:
        # Scale Z to form a substantial rounded dome
        v.co.z = v.co.z * 0.65 + 0.35

        # Flatten base smoothly at Z = 0
        if v.co.z < 0.05:
            v.co.z = 0.0
            # Broaden bottom footprint slightly
            v.co.x *= 1.06
            v.co.y *= 1.06

    # Remove any geometry below ground plane
    verts_to_delete = [v for v in bm.verts if v.co.z < 0.0]
    bmesh.ops.delete(bm, geom=verts_to_delete, context="VERTS")

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()
    return obj


def setup_geonodes(obj):
    mod = obj.modifiers.new(name="HoneycombGeometry", type="NODES")

    node_group = bpy.data.node_groups.new(
        name="HoneycombNodes", type="GeometryNodeTree"
    )
    mod.node_group = node_group

    in_sock = node_group.interface.new_socket(
        "Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"
    )
    node_group.interface.move(in_sock, 0)
    node_group.interface.new_socket(
        "Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"
    )

    nodes = node_group.nodes
    links = node_group.links

    input_node = nodes.new("NodeGroupInput")
    output_node = nodes.new("NodeGroupOutput")
    input_node.location = (-700, 0)
    output_node.location = (900, 0)

    pos_node = nodes.new("GeometryNodeInputPosition")
    norm_node = nodes.new("GeometryNodeInputNormal")

    # Main cellular honeycomb pits
    voronoi_main = nodes.new("ShaderNodeTexVoronoi")
    voronoi_main.location = (-450, 250)
    voronoi_main.inputs["Scale"].default_value = 5.2
    voronoi_main.feature = "F1"
    voronoi_main.distance_metric = "EUCLIDEAN"

    # Secondary finer pitted cells
    voronoi_sub = nodes.new("ShaderNodeTexVoronoi")
    voronoi_sub.location = (-450, -50)
    voronoi_sub.inputs["Scale"].default_value = 18.0
    voronoi_sub.feature = "F1"

    # Micro polyp bumps
    noise_polyps = nodes.new("ShaderNodeTexNoise")
    noise_polyps.location = (-450, -320)
    noise_polyps.inputs["Scale"].default_value = 42.0
    noise_polyps.inputs["Detail"].default_value = 4.0

    # Organic macro warping for irregular dome surface
    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-450, -550)
    noise_macro.inputs["Scale"].default_value = 1.5
    noise_macro.inputs["Detail"].default_value = 2.0

    # Process honeycomb pit depth & raised cellular rims
    math_pit = nodes.new("ShaderNodeMath")
    math_pit.operation = "POWER"
    math_pit.inputs[1].default_value = 0.55
    links.new(voronoi_main.outputs["Distance"], math_pit.inputs[0])

    map_pit = nodes.new("ShaderNodeMapRange")
    map_pit.inputs["From Min"].default_value = 0.0
    map_pit.inputs["From Max"].default_value = 1.0
    map_pit.inputs["To Min"].default_value = -0.22  # Deep pitted cell centers
    map_pit.inputs["To Max"].default_value = 0.05  # Raised ridges
    links.new(math_pit.outputs["Value"], map_pit.inputs["Value"])

    # Fine cell texture mapping
    map_sub = nodes.new("ShaderNodeMapRange")
    map_sub.inputs["From Min"].default_value = 0.0
    map_sub.inputs["From Max"].default_value = 1.0
    map_sub.inputs["To Min"].default_value = -0.04
    map_sub.inputs["To Max"].default_value = 0.02
    links.new(voronoi_sub.outputs["Distance"], map_sub.inputs["Value"])

    # Polyp micro bump mapping
    map_polyps = nodes.new("ShaderNodeMapRange")
    map_polyps.inputs["From Min"].default_value = 0.0
    map_polyps.inputs["From Max"].default_value = 1.0
    map_polyps.inputs["To Min"].default_value = 0.0
    map_polyps.inputs["To Max"].default_value = 0.03
    links.new(noise_polyps.outputs["Factor"], map_polyps.inputs["Value"])

    # Macro swelling mapping
    map_macro = nodes.new("ShaderNodeMapRange")
    map_macro.inputs["From Min"].default_value = 0.0
    map_macro.inputs["From Max"].default_value = 1.0
    map_macro.inputs["To Min"].default_value = -0.07
    map_macro.inputs["To Max"].default_value = 0.07
    links.new(noise_macro.outputs["Factor"], map_macro.inputs["Value"])

    # Combine displacement signals
    add_1 = nodes.new("ShaderNodeMath")
    add_1.operation = "ADD"
    links.new(map_pit.outputs["Result"], add_1.inputs[0])
    links.new(map_sub.outputs["Result"], add_1.inputs[1])

    add_2 = nodes.new("ShaderNodeMath")
    add_2.operation = "ADD"
    links.new(add_1.outputs["Value"], add_2.inputs[0])
    links.new(map_polyps.outputs["Result"], add_2.inputs[1])

    add_3 = nodes.new("ShaderNodeMath")
    add_3.operation = "ADD"
    links.new(add_2.outputs["Value"], add_3.inputs[0])
    links.new(map_macro.outputs["Result"], add_3.inputs[1])

    # Multiply displacement offset along surface normal
    vec_math = nodes.new("ShaderNodeVectorMath")
    vec_math.operation = "SCALE"
    links.new(norm_node.outputs["Normal"], vec_math.inputs["Vector"])
    links.new(add_3.outputs["Value"], vec_math.inputs["Scale"])

    # Apply displacement
    set_pos = nodes.new("GeometryNodeSetPosition")
    set_pos.location = (250, 0)
    links.new(input_node.outputs["Geometry"], set_pos.inputs["Geometry"])
    links.new(vec_math.outputs["Vector"], set_pos.inputs["Offset"])

    smooth_node = nodes.new("GeometryNodeSetShadeSmooth")
    smooth_node.location = (450, 0)
    links.new(set_pos.outputs["Geometry"], smooth_node.inputs["Geometry"])

    # Store cell pit depth as named attribute for material shading
    store_attr = nodes.new("GeometryNodeStoreNamedAttribute")
    store_attr.location = (680, 0)
    store_attr.data_type = "FLOAT"
    store_attr.domain = "POINT"
    store_attr.inputs["Name"].default_value = "pit_depth"
    links.new(smooth_node.outputs["Geometry"], store_attr.inputs["Geometry"])
    links.new(map_pit.outputs["Result"], store_attr.inputs["Value"])

    links.new(store_attr.outputs["Geometry"], output_node.inputs["Geometry"])


def create_honeycomb_material():
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (700, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (400, 0)
    bsdf.inputs["Roughness"].default_value = 0.92

    # Read geometry attribute "pit_depth"
    attr = nodes.new("ShaderNodeAttribute")
    attr.location = (-650, 100)
    attr.attribute_type = "GEOMETRY"
    attr.attribute_name = "pit_depth"

    # Noise for weathered color variation
    noise_color = nodes.new("ShaderNodeTexNoise")
    noise_color.location = (-650, -200)
    noise_color.inputs["Scale"].default_value = 16.0
    noise_color.inputs["Detail"].default_value = 4.0

    # Map pit depth to 0..1 range
    map_ramp = nodes.new("ShaderNodeMapRange")
    map_ramp.location = (-400, 100)
    map_ramp.inputs["From Min"].default_value = -0.20  # Deep pit center
    map_ramp.inputs["From Max"].default_value = 0.04  # Raised cell rim
    map_ramp.inputs["To Min"].default_value = 0.0
    map_ramp.inputs["To Max"].default_value = 1.0
    links.new(attr.outputs["Value"], map_ramp.inputs["Value"])

    # Warm sandy beige palette with muted greenish tints in pits
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-150, 100)

    # 0.0: Deep pits (Muted greenish tint / mossy marine deposit)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.24, 0.29, 0.20, 1.0)

    # 0.35: Mid-pit transition (Darker sandy ochre)
    elem_pit_mid = ramp.color_ramp.elements.new(0.35)
    elem_pit_mid.color = (0.52, 0.45, 0.33, 1.0)

    # 0.70: Main body (Warm sandy beige)
    elem_beige = ramp.color_ramp.elements.new(0.70)
    elem_beige.color = (0.78, 0.69, 0.54, 1.0)

    # 1.0: Cell rim tips (Calcified pale cream)
    ramp.color_ramp.elements[-1].position = 1.0
    ramp.color_ramp.elements[-1].color = (0.88, 0.82, 0.71, 1.0)

    links.new(map_ramp.outputs["Result"], ramp.inputs["Factor"])

    # Mix palette with subtle organic color noise
    mix_color = nodes.new("ShaderNodeMix")
    mix_color.location = (150, 100)
    mix_color.data_type = "RGBA"
    mix_color.blend_type = "OVERLAY"
    mix_color.inputs["Factor"].default_value = 0.18

    links.new(ramp.outputs["Color"], mix_color.inputs["A"])
    links.new(noise_color.outputs["Color"], mix_color.inputs["B"])
    links.new(mix_color.outputs["Result"], bsdf.inputs["Base Color"])

    # Micro porous bump map for skeletal texture
    bump = nodes.new("ShaderNodeBump")
    bump.location = (150, -200)
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.008
    links.new(noise_color.outputs["Factor"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    return mat


def main():
    setup_scene()

    dome = create_base_dome()
    setup_geonodes(dome)

    mat = create_honeycomb_material()
    dome.data.materials.append(mat)

    bpy.context.view_layer.objects.active = dome
    dome.select_set(True)


if __name__ == "__main__":
    main()
