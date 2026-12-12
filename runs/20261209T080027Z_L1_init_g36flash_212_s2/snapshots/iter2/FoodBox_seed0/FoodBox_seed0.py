import bpy
import bmesh
import math

# Clear existing scene objects and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 1. Geometry Construction: Food Packaging Box
# ---------------------------------------------------------
def create_food_packaging_box():
    # Box dimensions (Width X, Depth Y, Height Z in meters)
    w, d, h = 0.16, 0.09, 0.24
    hw, hd, hh = w / 2.0, d / 2.0, h / 2.0

    mesh = bpy.data.meshes.new("FoodBoxMesh")
    obj = bpy.data.objects.new("FoodBox", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Create base rectangular block
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h

    # Paperboard Side Seam (overlapping glue flap on back-right edge)
    flap_v1 = bm.verts.new((hw, -hd, -hh))
    flap_v2 = bm.verts.new((hw, -hd, hh))
    flap_v3 = bm.verts.new((hw + 0.002, -hd + 0.006, hh))
    flap_v4 = bm.verts.new((hw + 0.002, -hd + 0.006, -hh))
    bm.faces.new((flap_v1, flap_v2, flap_v3, flap_v4))

    # Top Flap Crease / Fold Lines
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.002, depth=0.0003)

    # Bottom Flap Seam Lines
    bottom_faces = [f for f in bm.faces if f.normal.z < -0.9]
    if bottom_faces:
        bmesh.ops.inset_individual(bm, faces=bottom_faces, thickness=0.002, depth=-0.0003)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # UV Unwrapping for pattern mapping
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=66.0, island_margin=0.02)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Bevel Modifier for realistic paperboard edges
    bevel = obj.modifiers.new(name="PaperBevel", type='BEVEL')
    bevel.width = 0.0018
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    # Orient object into a three-quarter perspective display angle
    obj.rotation_euler = (math.radians(14), math.radians(-10), math.radians(35))

    return obj

# ---------------------------------------------------------
# 2. Material & Procedural Printed Pattern Creation
# ---------------------------------------------------------
def create_packaging_material():
    mat = bpy.data.materials.new(name="VibrantPrintedPackaging")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    # Base Output and Principled BSDF Shader
    out_node = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.28  # Semi-gloss cardboard print finish
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    # Coordinates
    tex_coord = nodes.new('ShaderNodeTexCoord')

    # Color Palette Definitions
    c_magenta_bg = (0.88, 0.06, 0.45, 1.0)
    c_blue_block = (0.08, 0.35, 0.90, 1.0)
    c_pink_circle = (1.00, 0.42, 0.75, 1.0)
    c_lavender_circle = (0.68, 0.52, 0.96, 1.0)
    c_green_dots = (0.10, 0.88, 0.38, 1.0)
    c_black_text = (0.02, 0.02, 0.03, 1.0)

    # Robust helper to link and mix colors via ShaderNodeMix in RGBA mode
    def mix_rgba(fac_out, color_a_out_or_val, color_b_out_or_val):
        mix = nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MIX'
        
        fac_soc = mix.inputs[0]
        a_soc = [i for i in mix.inputs if i.name == 'A' and i.type == 'RGBA'][0]
        b_soc = [i for i in mix.inputs if i.name == 'B' and i.type == 'RGBA'][0]
        res_soc = [o for o in mix.outputs if o.name == 'Result' and o.type == 'RGBA'][0]

        if isinstance(fac_out, (float, int)):
            fac_soc.default_value = float(fac_out)
        else:
            links.new(fac_out, fac_soc)

        if isinstance(color_a_out_or_val, (tuple, list)):
            a_soc.default_value = color_a_out_or_val
        else:
            links.new(color_a_out_or_val, a_soc)

        if isinstance(color_b_out_or_val, (tuple, list)):
            b_soc.default_value = color_b_out_or_val
        else:
            links.new(color_b_out_or_val, b_soc)

        return res_soc

    # --- Layer 1: Blue Color Blocks ---
    v_blocks = nodes.new('ShaderNodeTexVoronoi')
    v_blocks.feature = 'F1'
    v_blocks.distance = 'CHEBYCHEV'  # Corrected enum spelling for Blender API
    v_blocks.inputs['Scale'].default_value = 2.4
    links.new(tex_coord.outputs['Object'], v_blocks.inputs['Vector'])

    cr_blocks = nodes.new('ShaderNodeValToRGB')
    cr_blocks.color_ramp.elements[0].position = 0.38
    cr_blocks.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_blocks.color_ramp.elements[1].position = 0.42
    cr_blocks.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(v_blocks.outputs['Distance'], cr_blocks.inputs['Fac'])

    layer1_out = mix_rgba(cr_blocks.outputs['Color'], c_magenta_bg, c_blue_block)

    # --- Layer 2: Pink Circles ---
    map_pink = nodes.new('ShaderNodeMapping')
    map_pink.inputs['Location'].default_value = (0.4, 0.2, 0.1)
    links.new(tex_coord.outputs['Object'], map_pink.inputs['Vector'])

    v_pink = nodes.new('ShaderNodeTexVoronoi')
    v_pink.feature = 'F1'
    v_pink.inputs['Scale'].default_value = 5.5
    links.new(map_pink.outputs['Vector'], v_pink.inputs['Vector'])

    cr_pink = nodes.new('ShaderNodeValToRGB')
    cr_pink.color_ramp.elements[0].position = 0.18
    cr_pink.color_ramp.elements[0].color = (1, 1, 1, 1)
    cr_pink.color_ramp.elements[1].position = 0.22
    cr_pink.color_ramp.elements[1].color = (0, 0, 0, 1)
    links.new(v_pink.outputs['Distance'], cr_pink.inputs['Fac'])

    layer2_out = mix_rgba(cr_pink.outputs['Color'], layer1_out, c_pink_circle)

    # --- Layer 3: Lavender Circles ---
    map_lavender = nodes.new('ShaderNodeMapping')
    map_lavender.inputs['Location'].default_value = (-0.35, 0.6, 0.25)
    links.new(tex_coord.outputs['Object'], map_lavender.inputs['Vector'])

    v_lavender = nodes.new('ShaderNodeTexVoronoi')
    v_lavender.feature = 'F1'
    v_lavender.inputs['Scale'].default_value = 7.5
    links.new(map_lavender.outputs['Vector'], v_lavender.inputs['Vector'])

    cr_lavender = nodes.new('ShaderNodeValToRGB')
    cr_lavender.color_ramp.elements[0].position = 0.15
    cr_lavender.color_ramp.elements[0].color = (1, 1, 1, 1)
    cr_lavender.color_ramp.elements[1].position = 0.19
    cr_lavender.color_ramp.elements[1].color = (0, 0, 0, 1)
    links.new(v_lavender.outputs['Distance'], cr_lavender.inputs['Fac'])

    layer3_out = mix_rgba(cr_lavender.outputs['Color'], layer2_out, c_lavender_circle)

    # --- Layer 4: Green Dotted Clusters ---
    v_dots = nodes.new('ShaderNodeTexVoronoi')
    v_dots.feature = 'F1'
    v_dots.inputs['Scale'].default_value = 32.0
    links.new(tex_coord.outputs['Object'], v_dots.inputs['Vector'])

    cr_dots = nodes.new('ShaderNodeValToRGB')
    cr_dots.color_ramp.elements[0].position = 0.22
    cr_dots.color_ramp.elements[0].color = (1, 1, 1, 1)
    cr_dots.color_ramp.elements[1].position = 0.27
    cr_dots.color_ramp.elements[1].color = (0, 0, 0, 1)
    links.new(v_dots.outputs['Distance'], cr_dots.inputs['Fac'])

    noise_cluster = nodes.new('ShaderNodeTexNoise')
    noise_cluster.inputs['Scale'].default_value = 3.8
    links.new(tex_coord.outputs['Object'], noise_cluster.inputs['Vector'])

    cr_cluster = nodes.new('ShaderNodeValToRGB')
    cr_cluster.color_ramp.elements[0].position = 0.46
    cr_cluster.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_cluster.color_ramp.elements[1].position = 0.54
    cr_cluster.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(noise_cluster.outputs['Factor'], cr_cluster.inputs['Fac'])

    math_dots = nodes.new('ShaderNodeMath')
    math_dots.operation = 'MULTIPLY'
    links.new(cr_dots.outputs['Color'], math_dots.inputs[0])
    links.new(cr_cluster.outputs['Color'], math_dots.inputs[1])

    layer4_out = mix_rgba(math_dots.outputs['Value'], layer3_out, c_green_dots)

    # --- Layer 5: Handwritten Black Scribbled Text Across Top Face ---
    sep_norm = nodes.new('ShaderNodeSeparateXYZ')
    links.new(tex_coord.outputs['Normal'], sep_norm.inputs['Vector'])

    top_face_mask = nodes.new('ShaderNodeMath')
    top_face_mask.operation = 'GREATER_THAN'
    top_face_mask.inputs[1].default_value = 0.65
    links.new(sep_norm.outputs['Z'], top_face_mask.inputs[0])

    wave_scribble = nodes.new('ShaderNodeTexWave')
    wave_scribble.wave_type = 'RINGS'
    wave_scribble.rings_direction = 'SPHERICAL'
    wave_scribble.inputs['Scale'].default_value = 25.0
    wave_scribble.inputs['Distortion'].default_value = 16.0
    wave_scribble.inputs['Detail'].default_value = 4.0
    links.new(tex_coord.outputs['Object'], wave_scribble.inputs['Vector'])

    cr_scribble = nodes.new('ShaderNodeValToRGB')
    cr_scribble.color_ramp.elements[0].position = 0.47
    cr_scribble.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_scribble.color_ramp.elements[1].position = 0.53
    cr_scribble.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(wave_scribble.outputs['Color'], cr_scribble.inputs['Fac'])

    math_scribble = nodes.new('ShaderNodeMath')
    math_scribble.operation = 'MULTIPLY'
    links.new(top_face_mask.outputs['Value'], math_scribble.inputs[0])
    links.new(cr_scribble.outputs['Color'], math_scribble.inputs[1])

    final_color_out = mix_rgba(math_scribble.outputs['Value'], layer4_out, c_black_text)

    # Final Output Connection
    links.new(final_color_out, bsdf.inputs['Base Color'])

    return mat

# ---------------------------------------------------------
# 3. Build & Assemble Object
# ---------------------------------------------------------
box_object = create_food_packaging_box()
box_material = create_packaging_material()
box_object.data.materials.append(box_material)
