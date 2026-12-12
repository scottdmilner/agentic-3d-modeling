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
    noise_warp.inputs['Detail'].default_value = 3.0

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
    math_mult.inputs[1].default_value = 4.5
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
    elements[0].color = (0.06, 0.04, 0.02, 1.0) # Dark espresso brown

    elements[1].position = 1.0
    elements[1].color = (0.10, 0.06, 0.03, 1.0) # Deep timber brown

    e1 = elements.new(0.12)
    e1.color = (0.82, 0.74, 0.58, 1.0) # Warm cream

    e2 = elements.new(0.26)
    e2.color = (0.24, 0.14, 0.07, 1.0) # Dark chestnut

    e3 = elements.new(0.42)
    e3.color = (0.88, 0.80, 0.65, 1.0) # Light cream band

    e4 = elements.new(0.58)
    e4.color = (0.42, 0.28, 0.15, 1.0) # Medium warm tan

    e5 = elements.new(0.74)
    e5.color = (0.91, 0.84, 0.70, 1.0) # Soft ivory

    e6 = elements.new(0.88)
    e6.color = (0.15, 0.08, 0.04, 1.0) # Dark ring line

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Surface Roughness
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.40

    # Concentric wave bump for physical shell texture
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
    bump.inputs['Strength'].default_value = 0.20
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
    layer_weight.inputs['Blend'].default_value = 0.45

    # Color Ramp for inner sheen gradient
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.015, 0.018, 0.032, 1.0) # Midnight blue-black
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.045, 0.070, 0.120, 1.0) # Nacre sheen

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Material properties for dark glossy shell interior
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.10
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.60

    return mat

def generate_valve_mesh(is_right_valve=False):
    """Generate parametric BMesh geometry for an asymmetric teardrop mussel valve with strong cupping depth."""
    bm = bmesh.new()
    Nu = 90
    Nv = 45
    L = 1.85  # Proportional shell length

    grid = []
    for i in range(Nu + 1):
        u = i / Nu
        u_curr = math.pow(u, 0.85)  # Distribution pushing detail toward umbo

        row = []
        for j in range(Nv + 1):
            v = j / Nv

            x = u_curr * L

            # Dorsal hump (upper boundary): steep curve from umbo, peaking near u=0.4
            dorsal_hump = 0.95 * math.pow(u_curr, 0.42) * math.pow(max(0.001, 1.0 - u_curr), 0.52)
            
            # Ventral boundary (lower edge): subtle concave dip near umbo, then gentle curve
            y_ventral = -0.18 * math.sin(math.pi * u_curr) * (1.0 - 0.25 * u_curr)
            y_dorsal = dorsal_hump

            # Height position between ventral and dorsal margins
            y = y_ventral + v * (y_dorsal - y_ventral)

            # Broaden and round the posterior tail end (u > 0.80)
            if u_curr > 0.80:
                blend = (u_curr - 0.80) / 0.20
                y_mid = (y_ventral + y_dorsal) * 0.5
                y = y + (blend * blend) * (y_mid - y) * 0.5

            # Deep convex cupping depth (z profile)
            u_cup = 0.52 * math.pow(u_curr, 0.48) * math.pow(max(0.001, 1.0 - u_curr), 0.58)
            v_cup = math.sin(math.pi * v) ** 0.65
            z = u_cup * v_cup

            # Sharpen and taper the anterior umbo apex (u -> 0) into a tight pointed tip
            if u_curr < 0.15:
                t = (0.15 - u_curr) / 0.15
                y *= (1.0 - t * 0.75)
                z *= (1.0 - t * 0.90)
                x -= 0.015 * (t ** 2)

            # Concentric growth ripples radiating from the umbo apex (0,0,0)
            r_dist = math.sqrt(x * x + y * y + z * z)
            ripple = (0.005 * math.sin(40.0 * r_dist) + 0.0025 * math.sin(80.0 * r_dist)) * u_curr
            z += ripple

            # Mirror z axis for right valve
            if is_right_valve:
                z = -z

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
                    bm.faces.new((v3, v2, v1, v0))  # Reversed winding for mirrored normals
                else:
                    bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                pass

    # Merge tip vertices cleanly at umbo apex (u=0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    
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

    # Configure materials and modifiers on both valves
    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        # Subdivision Surface for smooth organic curvature
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

        # Solidify for physical shell wall thickness and interior material assignment
        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.024
        solid.offset = -1.0  # Extrude inward
        solid.material_offset = 1  # Interior faces get dark inner material
        solid.material_offset_rim = 0  # Edge rim gets outer material

    # Define hinge axis running along dorsal margin starting at the umbo (0,0,0)
    hinge_axis = Vector((1.0, 0.32, 0.0)).normalized()
    open_half_angle = math.radians(11.5)  # Partially open angle (~23 degrees total gap)

    # Apply hinge rotations around the umbo point (0,0,0) so the apex stays tightly joined
    rot_left = Matrix.Rotation(open_half_angle, 4, hinge_axis)
    rot_right = Matrix.Rotation(-open_half_angle, 4, hinge_axis)

    obj_left.matrix_basis = rot_left
    obj_right.matrix_basis = rot_right

    # Group both valves under a master container object
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Orient and center assembly for three-quarter perspective rendering
    mussel_root.rotation_euler = (math.radians(28), math.radians(-14), math.radians(38))
    mussel_root.location = (-0.85, -0.15, 0.0)

    # Select objects in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
