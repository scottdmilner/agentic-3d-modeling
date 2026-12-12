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
    elements[0].color = (0.06, 0.04, 0.02, 1.0)

    elements[1].position = 1.0
    elements[1].color = (0.10, 0.06, 0.03, 1.0)

    e1 = elements.new(0.14)
    e1.color = (0.78, 0.70, 0.54, 1.0)

    e2 = elements.new(0.28)
    e2.color = (0.24, 0.14, 0.08, 1.0)

    e3 = elements.new(0.44)
    e3.color = (0.84, 0.76, 0.62, 1.0)

    e4 = elements.new(0.60)
    e4.color = (0.42, 0.28, 0.16, 1.0)

    e5 = elements.new(0.76)
    e5.color = (0.88, 0.80, 0.66, 1.0)

    e6 = elements.new(0.88)
    e6.color = (0.15, 0.08, 0.04, 1.0)

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.38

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
    bump.inputs['Strength'].default_value = 0.15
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
    layer_weight.inputs['Blend'].default_value = 0.45

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.012, 0.015, 0.028, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.045, 0.065, 0.115, 1.0)

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.08
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.6

    return mat

def generate_valve_mesh(is_right_valve=False):
    """Generate parametric geometry for a realistic teardrop-shaped mussel valve tapering to a pointed umbo and rounding smoothly at the posterior end."""
    bm = bmesh.new()
    Nu = 80
    Nv = 40
    L = 2.0

    grid = []
    for i in range(Nu + 1):
        u = i / Nu
        row = []
        for j in range(Nv + 1):
            v = j / Nv

            # Smoothly rounded posterior end via square-root envelope at u=1, pointed at u=0
            u_rear = max(0.0, 1.0 - u * u)
            
            y_dorsal = L * 0.44 * math.pow(u, 0.55) * math.pow(u_rear, 0.45)
            y_ventral = -L * 0.18 * math.pow(u, 0.75) * math.pow(u_rear, 0.50)

            # Curved longitudinal axis and transverse interpolation
            x = u * L - 0.08 * (u ** 2) * (1.0 - math.sin(math.pi * v))
            y = y_ventral + v * (y_dorsal - y_ventral)

            # Smooth convex shell depth (Z axis), tapering smoothly to 0 along all margins
            u_env = math.pow(u, 0.5) * (1.0 - math.pow(u, 1.6))
            v_env = math.pow(math.sin(math.pi * v), 0.7)
            
            z_depth = 0.36 * u_env * v_env

            # Concentric growth ridges radiating from umbo tip
            r_dist = math.sqrt(x * x + y * y)
            ridge = 0.0035 * math.sin(60.0 * math.sqrt(r_dist + 0.01)) * math.pow(u, 0.4) * math.sin(math.pi * v)
            
            z = z_depth + ridge

            # Sharp single convergence point at anterior umbo tip (u = 0)
            if u == 0:
                x = 0.0
                y = 0.0
                z = 0.0

            if is_right_valve:
                z = -z

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    # Build mesh faces
    for i in range(Nu):
        for j in range(Nv):
            v0 = grid[i][j]
            v1 = grid[i+1][j]
            v2 = grid[i+1][j+1]
            v3 = grid[i][j+1]
            try:
                if is_right_valve:
                    bm.faces.new((v3, v2, v1, v0))
                else:
                    bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                pass

    # Weld doubled vertices at the apex ends (u=0 and u=Nu)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    mesh_name = "MusselValveMesh_Right" if is_right_valve else "MusselValveMesh_Left"
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()

    return mesh

def build_mussel_model():
    """Build the complete mussel shell assembly hinged properly along the dorsal edge."""
    clear_scene()

    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    mesh_left = generate_valve_mesh(is_right_valve=False)
    obj_left = bpy.data.objects.new("Mussel_Valve_Left", mesh_left)
    bpy.context.collection.objects.link(obj_left)

    mesh_right = generate_valve_mesh(is_right_valve=True)
    obj_right = bpy.data.objects.new("Mussel_Valve_Right", mesh_right)
    bpy.context.collection.objects.link(obj_right)

    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.022
        solid.offset = -1.0
        solid.material_offset = 1
        solid.material_offset_rim = 0

    # Dorsal hinge line pivot point near the pointed umbo end
    hinge_pivot = Vector((0.25, 0.22, 0.0))
    open_angle = math.radians(14.0)

    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Articulate valves outward from dorsal hinge without crossing or penetrating each other
    obj_left.matrix_basis = Matrix.Translation(hinge_pivot) @ Matrix.Rotation(-open_angle, 4, 'X') @ Matrix.Translation(-hinge_pivot)
    obj_right.matrix_basis = Matrix.Translation(hinge_pivot) @ Matrix.Rotation(open_angle, 4, 'X') @ Matrix.Translation(-hinge_pivot)

    # Orient model for clear three-quarter perspective angle
    mussel_root.rotation_euler = (math.radians(35), math.radians(-20), math.radians(40))
    mussel_root.location = (-0.8, -0.2, 0.0)

    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
