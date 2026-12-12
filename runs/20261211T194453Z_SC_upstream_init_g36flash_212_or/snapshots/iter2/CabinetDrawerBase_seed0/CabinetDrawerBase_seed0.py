import bpy
import bmesh
import math

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Procedural Material: Rich Dark Walnut Wood
# ---------------------------------------------------------
def create_dark_wood_material():
    mat = bpy.data.materials.new(name="Rich_Dark_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (800, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (500, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.38

    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-800, 0)

    node_mapping = nodes.new(type='ShaderNodeMapping')
    node_mapping.location = (-600, 0)
    # Stretch along Y to create natural wood grain direction
    node_mapping.inputs['Scale'].default_value = (2.5, 0.2, 2.5)

    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-380, 150)
    node_noise.inputs['Scale'].default_value = 18.0
    node_noise.inputs['Detail'].default_value = 6.0
    node_noise.inputs['Roughness'].default_value = 0.6
    node_noise.inputs['Distortion'].default_value = 1.2

    node_wave = nodes.new(type='ShaderNodeTexWave')
    node_wave.location = (-380, -150)
    node_wave.wave_type = 'RINGS'
    node_wave.rings_direction = 'Y'
    node_wave.inputs['Scale'].default_value = 4.5
    node_wave.inputs['Distortion'].default_value = 1.8
    node_wave.inputs['Detail'].default_value = 4.0

    node_mix_tex = nodes.new(type='ShaderNodeMix')
    node_mix_tex.location = (-150, 0)
    node_mix_tex.data_type = 'FLOAT'
    node_mix_tex.inputs[0].default_value = 0.35  # Factor

    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (100, 0)

    # Dark Espresso / Warm Deep Walnut palette
    elements = node_ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.015, 0.008, 0.004, 1.0)  # Dark grain line

    el_mid = elements.new(0.5)
    el_mid.color = (0.045, 0.022, 0.010, 1.0)       # Deep espresso

    elements[1].position = 1.0
    elements[1].color = (0.090, 0.045, 0.022, 1.0)  # Warm dark walnut highlight

    # Link nodes
    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_noise.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_wave.inputs['Vector'])
    links.new(node_noise.outputs['Fac'], node_mix_tex.inputs[2])
    links.new(node_wave.outputs['Fac'], node_mix_tex.inputs[3])
    links.new(node_mix_tex.outputs[0], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    return mat

# ---------------------------------------------------------
# Create Clean Drawer Box Geometry
# ---------------------------------------------------------
def create_drawer_mesh():
    bm = bmesh.new()

    W = 0.42       # Overall width (X)
    D = 0.50       # Overall depth (Y)
    T = 0.016      # Wall board thickness
    H_front = 0.075 # Short front panel height
    H_back = 0.160  # Tall back panel height
    T_bot = 0.012  # Bottom board thickness

    hx = W / 2.0
    hy = D / 2.0

    # Helper function for solid box
    def make_box(x0, x1, y0, y1, z0, z1):
        v0 = bm.verts.new((x0, y0, z0))
        v1 = bm.verts.new((x1, y0, z0))
        v2 = bm.verts.new((x1, y1, z0))
        v3 = bm.verts.new((x0, y1, z0))
        v4 = bm.verts.new((x0, y0, z1))
        v5 = bm.verts.new((x1, y0, z1))
        v6 = bm.verts.new((x1, y1, z1))
        v7 = bm.verts.new((x0, y1, z1))
        bm.faces.new((v3, v2, v1, v0))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v0, v4, v7))

    # 1. Bottom Panel
    make_box(-hx + T, hx - T, -hy + T, hy - T, 0.0, T_bot)

    # 2. Front Panel (low)
    make_box(-hx, hx, -hy, -hy + T, 0.0, H_front)

    # 3. Back Panel (tall)
    make_box(-hx, hx, hy - T, hy, 0.0, H_back)

    # 4. Sloped Side Walls (smooth continuous wedge geometry)
    def make_sloped_wall(x0, x1):
        y0 = -hy + T
        y1 = hy - T
        v0 = bm.verts.new((x0, y0, 0.0))
        v1 = bm.verts.new((x1, y0, 0.0))
        v2 = bm.verts.new((x1, y1, 0.0))
        v3 = bm.verts.new((x0, y1, 0.0))
        v4 = bm.verts.new((x0, y0, H_front))
        v5 = bm.verts.new((x1, y0, H_front))
        v6 = bm.verts.new((x1, y1, H_back))
        v7 = bm.verts.new((x0, y1, H_back))
        bm.faces.new((v3, v2, v1, v0))  # bottom
        bm.faces.new((v4, v5, v6, v7))  # top sloped face
        bm.faces.new((v0, v1, v5, v4))  # front
        bm.faces.new((v1, v2, v6, v5))  # outer/inner side
        bm.faces.new((v2, v3, v7, v6))  # back
        bm.faces.new((v3, v0, v4, v7))  # inner/outer side

    # Left wall
    make_sloped_wall(-hx, -hx + T)
    # Right wall
    make_sloped_wall(hx - T, hx)

    # 5. Internal Compartment Dividers
    div_t = 0.008
    div_h = 0.050

    # Main longitudinal divider
    x_div = -0.04
    make_box(x_div - div_t/2, x_div + div_t/2, -hy + T, hy - T, T_bot, T_bot + div_h)

    # Cross dividers (right section)
    make_box(x_div + div_t/2, hx - T, -0.08 - div_t/2, -0.08 + div_t/2, T_bot, T_bot + div_h)
    make_box(x_div + div_t/2, hx - T, 0.08 - div_t/2, 0.08 + div_t/2, T_bot, T_bot + div_h)

    # Cross divider (left section)
    make_box(-hx + T, x_div - div_t/2, 0.02 - div_t/2, 0.02 + div_t/2, T_bot, T_bot + div_h)

    # Under-drawer runner rails
    runner_w = 0.020
    runner_h = 0.008
    make_box(-hx, -hx + runner_w, -hy + 0.02, hy - 0.02, -runner_h, 0.0)
    make_box(hx - runner_w, hx, -hy + 0.02, hy - 0.02, -runner_h, 0.0)

    # Clean up bmesh
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

    mesh_data = bpy.data.meshes.new("Drawer_Box_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    obj = bpy.data.objects.new("Cabinet_Drawer_Box", mesh_data)
    bpy.context.collection.objects.link(obj)

    # Sharp clean edges with subtle bevel
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    wood_mat = create_dark_wood_material()
    obj.data.materials.append(wood_mat)

    return obj

drawer_obj = create_drawer_mesh()
bpy.context.view_layer.objects.active = drawer_obj
drawer_obj.select_set(True)