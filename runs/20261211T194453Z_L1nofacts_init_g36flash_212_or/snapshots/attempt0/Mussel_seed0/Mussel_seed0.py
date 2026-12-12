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
    noise_warp.inputs['Scale'].default_value = 5.0
    noise_warp.inputs['Detail'].default_value = 3.0

    vec_scale = nodes.new('ShaderNodeVectorMath')
    vec_scale.operation = 'SCALE'
    vec_scale.location = (-600, 200)
    vec_scale.inputs['Scale'].default_value = 0.08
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
    math_mult.inputs[1].default_value = 3.8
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
    elements[0].color = (0.08, 0.05, 0.03, 1.0) # Espresso brown

    elements[1].position = 1.0
    elements[1].color = (0.12, 0.07, 0.04, 1.0) # Dark edge brown

    e1 = elements.new(0.14)
    e1.color = (0.80, 0.72, 0.56, 1.0) # Light cream

    e2 = elements.new(0.28)
    e2.color = (0.28, 0.16, 0.09, 1.0) # Chestnut brown

    e3 = elements.new(0.44)
    e3.color = (0.86, 0.78, 0.64, 1.0) # Cream band

    e4 = elements.new(0.60)
    e4.color = (0.48, 0.32, 0.18, 1.0) # Warm tan

    e5 = elements.new(0.76)
    e5.color = (0.90, 0.82, 0.68, 1.0) # Soft ivory cream

    e6 = elements.new(0.88)
    e6.color = (0.18, 0.10, 0.05, 1.0) # Dark ring line

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Surface Roughness
    bsdf.inputs['Roughness'].default_value = 0.42

    # Concentric wave bump for physical texture feel
    wave_tex = nodes.new('ShaderNodeTexWave')
    wave_tex.wave_type = 'RINGS'
    wave_tex.rings_direction = 'SPHERICAL'
    wave_tex.location = (0, -250)
    wave_tex.inputs['Scale'].default_value = 22.0
    wave_tex.inputs['Distortion'].default_value = 1.8
    wave_tex.inputs['Detail'].default_value = 4.0
    links.new(vec_add.outputs['Vector'], wave_tex.inputs['Vector'])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (250, -200)
    bump.inputs['Strength'].default_value = 0.22
    bump.inputs['Distance'].default_value = 0.015
    links.new(wave_tex.outputs['Color'], bump.inputs['Height'])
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

    # Mix Color node compatible across Blender versions
    mix_col = nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    mix_col.location = (-100, 100)
    
    col_dark = (0.018, 0.022, 0.038, 1.0)    # Deep midnight blue-black
    col_sheen = (0.050, 0.075, 0.130, 1.0)   # Subtle pearlescent indigo sheen

    if 'Factor' in mix_col.inputs:
        links.new(layer_weight.outputs['Facing'], mix_col.inputs['Factor'])
        mix_col.inputs['A'].default_value = col_dark
        mix_col.inputs['B'].default_value = col_sheen
        links.new(mix_col.outputs['Result'], bsdf.inputs['Base Color'])
    else:
        links.new(layer_weight.outputs['Facing'], mix_col.inputs[0])
        mix_col.inputs[6].default_value = col_dark
        mix_col.inputs[7].default_value = col_sheen
        links.new(mix_col.outputs[2], bsdf.inputs['Base Color'])

    # Material properties for dark glossy shell interior
    bsdf.inputs['Roughness'].default_value = 0.14
    bsdf.inputs['Metallic'].default_value = 0.08
    
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.5
        bsdf.inputs['Coat Roughness'].default_value = 0.08
    elif 'Coat' in bsdf.inputs:
        bsdf.inputs['Coat'].default_value = 0.5

    return mat

def generate_valve_mesh(is_right_valve=False):
    """Generate parametric BMesh geometry for an elongated teardrop mussel valve."""
    bm = bmesh.new()
    Nu = 85
    Nv = 45
    L = 2.35  # Shell length

    grid = []
    for i in range(Nu + 1):
        u = i / Nu
        u_curr = math.pow(u, 0.92)  # Mild non-linear distribution
        row = []
        for j in range(Nv + 1):
            v = j / Nv
            
            x = u_curr * L

            # Ventral boundary (lower edge): slight concave curvature
            y_ventral = -0.16 * math.sin(math.pi * u_curr) * (1.0 - 0.22 * u_curr)

            # Dorsal boundary (upper edge): high rounded arch peaking near u=0.4
            y_dorsal = 0.72 * math.pow(u_curr, 0.42) * math.pow(max(0.001, 1.0 - u_curr), 0.42)

            y = y_ventral + v * (y_dorsal - y_ventral)

            # Convex depth profile
            u_depth = 0.34 * math.pow(u_curr, 0.45) * math.pow(max(0.001, 1.0 - u_curr), 0.55)
            v_shape = math.sin(math.pi * v) ** 0.72
            dorsal_shift = 0.10 * math.sin(math.pi * v) * (v - 0.25)

            z = u_depth * (v_shape + dorsal_shift)

            # Concentric growth ripples radiating from umbo
            r_dist = math.sqrt((x + 0.08)**2 + y**2 + z**2)
            ridge = (0.006 * math.sin(42.0 * math.sqrt(r_dist)) + 
                     0.003 * math.sin(85.0 * math.sqrt(r_dist))) * (1.0 - 0.35 * u_curr)
            z += ridge

            # Umbo pointed tip curve at anterior end (u -> 0)
            if u_curr < 0.12:
                h = (0.12 - u_curr) / 0.12
                x -= 0.035 * h * h
                z -= 0.025 * h * h

            # Mirror z for right valve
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
                    bm.faces.new((v3, v2, v1, v0))  # Reversed winding for mirrored normal
                else:
                    bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                pass

    # Merge tip vertices at umbo
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
    
    # Enable smooth shading
    for f in bm.faces:
        f.smooth = True

    bmesh.ops.normal_update_normals(bm)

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

        # Subdivision Surface for smooth organic shell shape
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

        # Solidify for physical shell thickness and separate interior material
        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.022
        solid.offset = -1.0  # Extrude inward
        solid.material_offset = 1  # Interior faces get dark inner material
        solid.material_offset_rim = 0  # Edge rim gets outer material

    # Position hinge line along dorsal edge near umbo
    hinge_pivot = Vector((0.35, 0.42, 0.0))
    open_half_angle = math.radians(13.5)  # Partially open angle (~27 degrees total)

    # Rotate Left Valve upwards around hinge
    M_left_rot = Matrix.Rotation(open_half_angle, 4, 'X')
    T_pivot = Matrix.Translation(hinge_pivot)
    T_pivot_inv = Matrix.Translation(-hinge_pivot)
    M_left_transform = T_pivot @ M_left_rot @ T_pivot_inv
    obj_left.matrix_world = M_left_transform @ obj_left.matrix_world

    # Rotate Right Valve downwards around hinge
    M_right_rot = Matrix.Rotation(-open_half_angle, 4, 'X')
    M_right_transform = T_pivot @ M_right_rot @ T_pivot_inv
    obj_right.matrix_world = M_right_transform @ obj_right.matrix_world

    # Group both valves under a master container empty
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Orient assembly for a clear three-quarter perspective display
    mussel_root.rotation_euler = (math.radians(22), math.radians(-12), math.radians(35))
    mussel_root.location = (-0.9, -0.1, 0.0)

    # Select objects in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
