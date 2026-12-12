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

    # Shader Output
    node_output = nodes.new('ShaderNodeOutputMaterial')
    node_output.location = (800, 0)

    # Principled BSDF
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (500, 0)
    links.new(bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    # Texture Coordinates
    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    # Organic position warping via Noise
    noise_warp = nodes.new('ShaderNodeTexNoise')
    noise_warp.location = (-800, 200)
    noise_warp.inputs['Scale'].default_value = 6.0
    noise_warp.inputs['Detail'].default_value = 4.0

    vec_scale = nodes.new('ShaderNodeVectorMath')
    vec_scale.operation = 'SCALE'
    vec_scale.location = (-600, 200)
    vec_scale.inputs['Scale'].default_value = 0.06
    links.new(noise_warp.outputs['Color'], vec_scale.inputs[0])

    vec_add = nodes.new('ShaderNodeVectorMath')
    vec_add.operation = 'ADD'
    vec_add.location = (-400, 0)
    links.new(tex_coord.outputs['Object'], vec_add.inputs[0])
    links.new(vec_scale.outputs['Vector'], vec_add.inputs[1])

    # Distance from umbo origin for concentric growth lines
    vec_len = nodes.new('ShaderNodeVectorMath')
    vec_len.operation = 'LENGTH'
    vec_len.location = (-200, 0)
    links.new(vec_add.outputs['Vector'], vec_len.inputs[0])

    # Modulo pattern for repeating growth rings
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

    # Color Ramp: Rich brown and cream growth ring gradient
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (300, 100)
    ramp.color_ramp.interpolation = 'LINEAR'

    elements = ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.05, 0.03, 0.02, 1.0) # Dark espresso

    elements[1].position = 1.0
    elements[1].color = (0.09, 0.05, 0.03, 1.0) # Dark edge brown

    e1 = elements.new(0.12)
    e1.color = (0.82, 0.74, 0.58, 1.0) # Cream band

    e2 = elements.new(0.26)
    e2.color = (0.24, 0.13, 0.07, 1.0) # Chestnut brown

    e3 = elements.new(0.42)
    e3.color = (0.88, 0.80, 0.66, 1.0) # Light cream

    e4 = elements.new(0.58)
    e4.color = (0.42, 0.27, 0.15, 1.0) # Warm tan

    e5 = elements.new(0.74)
    e5.color = (0.92, 0.84, 0.70, 1.0) # Soft ivory cream

    e6 = elements.new(0.88)
    e6.color = (0.14, 0.08, 0.04, 1.0) # Dark ring line

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Surface Roughness
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.38

    # Concentric wave bump for micro texture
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

    # Shader Output
    node_output = nodes.new('ShaderNodeOutputMaterial')
    node_output.location = (600, 0)

    # Principled BSDF
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (300, 0)
    links.new(bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    # Facing angle iridescence effect
    layer_weight = nodes.new('ShaderNodeLayerWeight')
    layer_weight.location = (-300, 100)
    layer_weight.inputs['Blend'].default_value = 0.40

    # Color Ramp for inner nacre sheen gradient
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.012, 0.015, 0.025, 1.0) # Deep dark blue-black
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.045, 0.065, 0.110, 1.0) # Pearlescent dark sheen

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Material properties for dark glossy shell interior
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.05
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.60

    return mat

def generate_valve_mesh(is_right_valve=False):
    """Generate parametric BMesh geometry for an asymmetric teardrop mussel valve cup."""
    bm = bmesh.new()
    N_rho = 45  # Radial steps from umbo (pointed apex) to margin
    N_t = 65    # Angular steps along boundary from ventral to dorsal umbo
    L = 2.2     # Overall shell length
    D_max = 0.22 # Shell depth (concavity height)

    grid = []
    for i in range(N_rho + 1):
        rho = i / N_rho
        rho_curr = math.pow(rho, 0.92)  # Concentric radial coordinate
        row = []

        for j in range(N_t + 1):
            t = j / N_t  # Parameter along shell rim (0: ventral umbo -> 0.48: posterior -> 1: dorsal umbo)

            # Outer boundary contour (X, Y) at rho = 1
            # Length distribution tapering to sharp point at umbo (t=0 and t=1)
            x_bound = L * math.pow(math.sin(math.pi * t), 0.65) * (1.0 + 0.12 * math.cos(math.pi * t))

            # Height distribution (ventral vs dorsal asymmetric curves)
            if t <= 0.48:
                u_v = t / 0.48
                # Ventral margin: slightly concave / shallow curve
                y_bound = -0.16 * math.pow(math.sin(math.pi * u_v), 1.2)
            else:
                u_d = (t - 0.48) / 0.52
                # Dorsal margin: high rounded arch peaking near middle-rear
                y_bound = 0.76 * math.pow(math.sin(math.pi * u_d), 0.7) * (1.0 + 0.35 * (1.0 - u_d))

            # Scale inside radial coordinates from umbo (0,0) outward
            x = rho_curr * x_bound
            y = rho_curr * y_bound

            # Concave cup depth profile (Z)
            f_rho = math.pow(math.sin(math.pi * math.pow(rho_curr, 0.85)), 0.85)
            g_t = math.pow(math.sin(math.pi * t), 0.75) * (0.75 + 0.5 * t)
            z_base = D_max * f_rho * g_t

            # Pronounced concentric physical growth ridges radiating from umbo
            ring_wave = math.sin(2.0 * math.pi * 16.0 * math.pow(rho_curr, 0.85))
            macro_wave = math.sin(2.0 * math.pi * 4.0 * rho_curr)
            ridge = (0.009 * ring_wave + 0.004 * macro_wave) * math.sin(math.pi * rho_curr) * math.pow(math.sin(math.pi * t), 0.5)

            # Subtle radial striations
            radial = 0.0025 * math.sin(50.0 * t) * rho_curr

            z = z_base + ridge + radial

            # Mirror Z coordinate for right valve half
            if is_right_valve:
                z = -z

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    # Construct quad grid faces
    for i in range(N_rho):
        for j in range(N_t):
            v0 = grid[i][j]
            v1 = grid[i+1][j]
            v2 = grid[i+1][j+1]
            v3 = grid[i][j+1]
            try:
                if is_right_valve:
                    bm.faces.new((v3, v2, v1, v0))  # Reversed winding for mirrored normal
                else:
                    bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                pass

    # Merge collapsed apex vertices at umbo origin (rho = 0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)

    # Set smooth shading
    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    mesh_name = "MusselValveMesh_Right" if is_right_valve else "MusselValveMesh_Left"
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()

    return mesh

def build_mussel_model():
    """Build the complete mussel shell assembly with hinge opening and materials."""
    clear_scene()

    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    # Create Left Valve
    mesh_left = generate_valve_mesh(is_right_valve=False)
    obj_left = bpy.data.objects.new("Mussel_Valve_Left", mesh_left)
    bpy.context.collection.objects.link(obj_left)

    # Create Right Valve
    mesh_right = generate_valve_mesh(is_right_valve=True)
    obj_right = bpy.data.objects.new("Mussel_Valve_Right", mesh_right)
    bpy.context.collection.objects.link(obj_right)

    # Configure modifiers and materials for both hollow valves
    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        # Subdivision Surface for smooth organic curvature
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 3

        # Solidify to give thin hollow shell walls
        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.018
        solid.offset = -1.0  # Extrude inward into hollow cup interior
        solid.material_offset = 1  # Inner faces get dark glossy material
        solid.material_offset_rim = 0  # Rim edge retains outer material

    # Define hinge axis along dorsal margin near pointed umbo
    hinge_axis = Vector((0.5, 0.22, 0.0)).normalized()
    open_angle = math.radians(18.0)  # Partially open (~36 degrees total angle)

    # Master empty container
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Apply hinge rotations around dorsal margin axis
    obj_left.matrix_basis = Matrix.Rotation(open_angle, 4, hinge_axis)
    obj_right.matrix_basis = Matrix.Rotation(-open_angle, 4, hinge_axis)

    # Orient master assembly for three-quarter perspective display
    mussel_root.rotation_euler = (math.radians(35), math.radians(-15), math.radians(40))
    mussel_root.location = (-0.9, -0.3, 0.1)

    # Select master in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
