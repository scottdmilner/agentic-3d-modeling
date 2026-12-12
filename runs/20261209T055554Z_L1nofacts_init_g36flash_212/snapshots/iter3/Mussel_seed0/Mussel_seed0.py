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
    noise_warp.inputs['Scale'].default_value = 4.5
    noise_warp.inputs['Detail'].default_value = 3.0

    vec_scale = nodes.new('ShaderNodeVectorMath')
    vec_scale.operation = 'SCALE'
    vec_scale.location = (-600, 200)
    vec_scale.inputs['Scale'].default_value = 0.10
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
    math_mult.inputs[1].default_value = 3.5
    math_mult.location = (0, 0)
    links.new(vec_len.outputs['Value'], math_mult.inputs[0])

    math_mod = nodes.new('ShaderNodeMath')
    math_mod.operation = 'MODULO'
    math_mod.inputs[1].default_value = 1.0
    math_mod.location = (150, 0)
    links.new(math_mult.outputs['Value'], math_mod.inputs[0])

    # Color Ramp: Brown and cream growth ring gradient
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (300, 100)
    ramp.color_ramp.interpolation = 'LINEAR'

    elements = ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.06, 0.04, 0.02, 1.0) # Espresso brown

    elements[1].position = 1.0
    elements[1].color = (0.10, 0.06, 0.03, 1.0) # Dark edge brown

    e1 = elements.new(0.14)
    e1.color = (0.82, 0.74, 0.58, 1.0) # Light cream

    e2 = elements.new(0.28)
    e2.color = (0.25, 0.14, 0.08, 1.0) # Chestnut brown

    e3 = elements.new(0.44)
    e3.color = (0.88, 0.80, 0.66, 1.0) # Cream band

    e4 = elements.new(0.60)
    e4.color = (0.45, 0.30, 0.16, 1.0) # Warm tan

    e5 = elements.new(0.76)
    e5.color = (0.92, 0.84, 0.70, 1.0) # Soft ivory cream

    e6 = elements.new(0.88)
    e6.color = (0.15, 0.08, 0.04, 1.0) # Dark ring line

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Surface Roughness
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.40

    # Concentric wave bump for physical texture feel
    math_bump_freq = nodes.new('ShaderNodeMath')
    math_bump_freq.operation = 'MULTIPLY'
    math_bump_freq.inputs[1].default_value = 40.0
    math_bump_freq.location = (0, -200)
    links.new(vec_len.outputs['Value'], math_bump_freq.inputs[0])

    math_sine = nodes.new('ShaderNodeMath')
    math_sine.operation = 'SINE'
    math_sine.location = (150, -200)
    links.new(math_bump_freq.outputs['Value'], math_sine.inputs[0])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (300, -200)
    bump.inputs['Strength'].default_value = 0.22
    bump.inputs['Distance'].default_value = 0.018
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
    layer_weight.inputs['Blend'].default_value = 0.45

    # Color Ramp for inner sheen gradient
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.012, 0.015, 0.028, 1.0) # Deep midnight blue-black
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.045, 0.070, 0.120, 1.0) # Pearlescent sheen

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Material properties for dark glossy shell interior
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.10
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.6

    return mat

def generate_valve_mesh(is_right_valve=False):
    """Generate parametric BMesh geometry for a wide, cupped teardrop mussel valve with a pointed umbo."""
    bm = bmesh.new()
    Nu = 84
    Nv = 44
    L = 2.45  # Shell length

    grid = []
    for i in range(Nu + 1):
        u = i / Nu
        u_curr = math.pow(u, 0.88)  # Concentrates vertices near the umbo tip

        row = []
        for j in range(Nv + 1):
            v = j / Nv

            x = u_curr * L

            # Ventral boundary (lower edge): subtle downward curve
            y_ventral = -0.14 * math.sin(math.pi * u_curr) * (1.0 - 0.25 * u_curr)

            # Dorsal boundary (upper edge): wide high arch peaking mid-shell for asymmetrical teardrop
            y_dorsal = 1.18 * math.pow(u_curr, 0.48) * math.pow(max(0.0001, 1.0 - u_curr), 0.45)

            y = y_ventral + v * (y_dorsal - y_ventral)

            # Deep convex depth profile (cupping outward)
            cup_u = math.pow(u_curr, 0.42) * math.pow(max(0.0001, 1.0 - u_curr), 0.62)
            cup_v = math.sin(math.pi * v) ** 0.65

            # Umbonal ridge: prominent diagonal swell from umbo towards posterior-ventral region
            v_ridge_center = 0.45 - 0.22 * u_curr
            ridge_dist = v - v_ridge_center
            umbonal_swell = 0.14 * math.exp(-14.0 * ridge_dist * ridge_dist) * math.pow(u_curr, 0.35) * math.pow(max(0.0001, 1.0 - u_curr), 0.5)

            z_depth = 0.44 * cup_u * cup_v + umbonal_swell

            # Concentric growth line micro-ripples radiating from umbo tip
            dist_from_umbo = math.sqrt(x*x + y*y + z_depth*z_depth)
            growth_ripple = 0.009 * math.sin(36.0 * math.sqrt(dist_from_umbo)) * math.pow(u_curr, 0.3)
            z_depth += growth_ripple

            # Ensure both valves taper sharply to an exact point at the umbo (u=0)
            if u_curr < 0.001:
                x = 0.0
                y = 0.0
                z_depth = 0.0

            z = -z_depth if is_right_valve else z_depth

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    # Build quad mesh faces
    for i in range(Nu):
        for j in range(Nv):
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

    # Merge tip vertices precisely at the umbo origin
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.003)

    # Enable smooth shading
    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    mesh_name = "MusselValveMesh_Right" if is_right_valve else "MusselValveMesh_Left"
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()

    return mesh

def build_mussel_model():
    """Build the complete mussel shell assembly with hinged umbo and materials."""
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

    # Configure materials and modifiers on both valves
    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        # Subdivision Surface for smooth organic shell shape
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

        # Solidify for physical shell wall thickness and interior material assignment
        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.035
        solid.offset = -1.0  # Extrude inward
        solid.material_offset = 1  # Interior faces get dark inner material
        solid.material_offset_rim = 0  # Edge rim gets outer material

    # Define hinge axis along the upper dorsal edge originating at the umbo tip (0, 0, 0)
    # This keeps the pointed umbo beaks touching while opening the shell valves.
    u_hinge = 0.28
    L = 2.45
    x_h = u_hinge * L
    y_h = 1.18 * math.pow(u_hinge, 0.48) * math.pow(1.0 - u_hinge, 0.45)
    hinge_axis = Vector((x_h, y_h, 0.0)).normalized()

    open_half_angle = math.radians(15.0)  # Partially open angle (~30 degrees total)

    # Apply rotations pivoting exactly at the umbo origin (0, 0, 0)
    obj_left.matrix_basis = Matrix.Rotation(open_half_angle, 4, hinge_axis)
    obj_right.matrix_basis = Matrix.Rotation(-open_half_angle, 4, hinge_axis)

    # Group both valves under a master container empty
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Orient assembly for a clear three-quarter perspective display
    mussel_root.rotation_euler = (math.radians(25), math.radians(-15), math.radians(35))
    mussel_root.location = (-1.0, -0.3, 0.0)

    # Select objects in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()