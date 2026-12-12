import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear existing objects, meshes, and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_outer_material():
    """Create procedural material for the shell exterior with brown-and-cream concentric growth rings."""
    mat = bpy.data.materials.new(name="Mussel_Outer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new('ShaderNodeOutputMaterial')
    node_output.location = (800, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (500, 0)
    links.new(bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    noise_warp = nodes.new('ShaderNodeTexNoise')
    noise_warp.location = (-800, 200)
    if 'Scale' in noise_warp.inputs:
        noise_warp.inputs['Scale'].default_value = 6.0
    if 'Detail' in noise_warp.inputs:
        noise_warp.inputs['Detail'].default_value = 4.0

    vec_scale = nodes.new('ShaderNodeVectorMath')
    vec_scale.operation = 'MULTIPLY'
    vec_scale.location = (-600, 200)
    vec_scale.inputs[1].default_value = (0.06, 0.06, 0.06)
    links.new(noise_warp.outputs['Color'], vec_scale.inputs[0])

    vec_add = nodes.new('ShaderNodeVectorMath')
    vec_add.operation = 'ADD'
    vec_add.location = (-400, 0)
    links.new(tex_coord.outputs['Object'], vec_add.inputs[0])
    links.new(vec_scale.outputs['Vector'], vec_add.inputs[1])

    vec_len = nodes.new('ShaderNodeVectorMath')
    vec_len.operation = 'LENGTH'
    vec_len.location = (-200, 0)
    links.new(vec_add.outputs['Vector'], vec_len.inputs[0])

    math_mult = nodes.new('ShaderNodeMath')
    math_mult.operation = 'MULTIPLY'
    math_mult.inputs[1].default_value = 4.2
    math_mult.location = (0, 0)
    links.new(vec_len.outputs['Value'], math_mult.inputs[0])

    math_mod = nodes.new('ShaderNodeMath')
    math_mod.operation = 'MODULO'
    math_mod.inputs[1].default_value = 1.0
    math_mod.location = (150, 0)
    links.new(math_mult.outputs['Value'], math_mod.inputs[0])

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (300, 100)
    ramp.color_ramp.interpolation = 'LINEAR'

    elements = ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.05, 0.03, 0.02, 1.0)

    elements[1].position = 1.0
    elements[1].color = (0.09, 0.05, 0.03, 1.0)

    e1 = elements.new(0.12)
    e1.color = (0.82, 0.74, 0.58, 1.0)

    e2 = elements.new(0.26)
    e2.color = (0.24, 0.13, 0.07, 1.0)

    e3 = elements.new(0.42)
    e3.color = (0.88, 0.80, 0.66, 1.0)

    e4 = elements.new(0.58)
    e4.color = (0.42, 0.27, 0.15, 1.0)

    e5 = elements.new(0.74)
    e5.color = (0.92, 0.84, 0.70, 1.0)

    e6 = elements.new(0.88)
    e6.color = (0.14, 0.08, 0.04, 1.0)

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.38

    math_bump_freq = nodes.new('ShaderNodeMath')
    math_bump_freq.operation = 'MULTIPLY'
    math_bump_freq.inputs[1].default_value = 45.0
    math_bump_freq.location = (0, -200)
    links.new(vec_len.outputs['Value'], math_bump_freq.inputs[0])

    math_sine = nodes.new('ShaderNodeMath')
    math_sine.operation = 'SINE'
    math_sine.location = (150, -200)
    links.new(math_bump_freq.outputs['Value'], math_sine.inputs[0])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (300, -200)
    bump.inputs['Strength'].default_value = 0.22
    bump.inputs['Distance'].default_value = 0.012
    links.new(math_sine.outputs['Value'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    return mat

def create_inner_material():
    """Create procedural material for the dark glossy interior surface."""
    mat = bpy.data.materials.new(name="Mussel_Inner")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new('ShaderNodeOutputMaterial')
    node_output.location = (600, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (300, 0)
    links.new(bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    layer_weight = nodes.new('ShaderNodeLayerWeight')
    layer_weight.location = (-300, 100)
    layer_weight.inputs['Blend'].default_value = 0.40

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.012, 0.015, 0.025, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.045, 0.065, 0.110, 1.0)

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.05

    return mat

def generate_valve_mesh(is_right_valve=False, theta_max=1.25):
    """Generate clean parametric BMesh geometry for an asymmetric teardrop mussel valve cup."""
    bm = bmesh.new()
    N_rho = 40  # Radial steps from umbo tip outward
    N_t = 50    # Angular steps along boundary
    L = 2.2     # Total length of shell
    D_max = 0.26 # Depth of concavity

    theta_min = -0.38 # Ventral edge angle in radians

    # Single Apex Vertex at umbo origin (0,0,0)
    v_apex = bm.verts.new((0.0, 0.0, 0.0))

    # Structured concentric vertex rings
    grid = []
    for i in range(1, N_rho + 1):
        rho = i / N_rho
        rho_curr = math.pow(rho, 0.90)
        row = []

        for j in range(N_t + 1):
            t_norm = j / N_t
            theta = theta_min + t_norm * (theta_max - theta_min)

            # Distance R(theta) from umbo apex to shell margin
            r_factor = 0.28 + 0.72 * math.pow(math.sin(math.pi * t_norm), 0.55)
            r = L * r_factor

            x = rho_curr * r * math.cos(theta)
            y = rho_curr * r * math.sin(theta)

            # Smooth concave cup depth profile (Z)
            f_rho = math.pow(math.sin(math.pi * rho_curr), 0.85)
            g_t = math.pow(math.sin(math.pi * t_norm), 0.75)
            z_base = D_max * f_rho * g_t

            # Concentric growth ridges radiating from umbo apex
            ring_wave = math.sin(2.0 * math.pi * 18.0 * math.pow(rho_curr, 0.85))
            macro_wave = math.sin(2.0 * math.pi * 4.5 * rho_curr)
            ridge = (0.008 * ring_wave + 0.004 * macro_wave) * math.sin(math.pi * rho_curr) * math.sin(math.pi * t_norm)

            # Subtle radial striations
            radial = 0.002 * math.sin(40.0 * theta) * rho_curr

            z = z_base + ridge + radial

            if is_right_valve:
                z = -z

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    # 1. Triangle fan connecting umbo apex to first ring
    for j in range(N_t):
        v0 = v_apex
        v1 = grid[0][j]
        v2 = grid[0][j+1]
        if is_right_valve:
            bm.faces.new((v0, v2, v1))
        else:
            bm.faces.new((v0, v1, v2))

    # 2. Quad rings from ring 1 to rim
    for i in range(N_rho - 1):
        for j in range(N_t):
            v0 = grid[i][j]
            v1 = grid[i+1][j]
            v2 = grid[i+1][j+1]
            v3 = grid[i][j+1]
            if is_right_valve:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))

    # Smooth shading & normal calculation
    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    mesh_name = "MusselValveMesh_Right" if is_right_valve else "MusselValveMesh_Left"
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()

    return mesh

def build_mussel_model():
    """Build complete mussel assembly with hollowed valve interiors and clean edge hinge."""
    clear_scene()

    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    theta_max = 1.25 # Radians defining dorsal hinge margin

    # Generate valve meshes
    mesh_left = generate_valve_mesh(is_right_valve=False, theta_max=theta_max)
    obj_left = bpy.data.objects.new("Mussel_Valve_Left", mesh_left)
    bpy.context.collection.objects.link(obj_left)

    mesh_right = generate_valve_mesh(is_right_valve=True, theta_max=theta_max)
    obj_right = bpy.data.objects.new("Mussel_Valve_Right", mesh_right)
    bpy.context.collection.objects.link(obj_right)

    # Configure modifiers and materials for both hollow valves
    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        # Subdivision Surface for smooth curvature
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 3

        # Solidify to produce realistic hollow inner cavity with smooth walls
        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.018
        solid.offset = -1.0  # Extrude inward to form hollow cup cavity
        solid.material_offset = 1  # Inner surface gets dark glossy material
        solid.material_offset_rim = 0  # Outer rim retains exterior shell material

    # Define hinge axis exactly along the dorsal margin line (theta = theta_max)
    hinge_axis = Vector((math.cos(theta_max), math.sin(theta_max), 0.0)).normalized()
    open_angle = math.radians(16.0) # Partial opening angle (~32 degrees total spread)

    # Master empty container
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Rotate valves around dorsal hinge margin (prevents self-intersection and holds hinge contact)
    obj_left.matrix_basis = Matrix.Rotation(-open_angle, 4, hinge_axis)
    obj_right.matrix_basis = Matrix.Rotation(open_angle, 4, hinge_axis)

    # Orient master assembly for three-quarter perspective display centered at origin
    mussel_root.rotation_euler = (math.radians(35), math.radians(-15), math.radians(25))
    mussel_root.location = (0.0, 0.0, 0.0)

    # Select master in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
