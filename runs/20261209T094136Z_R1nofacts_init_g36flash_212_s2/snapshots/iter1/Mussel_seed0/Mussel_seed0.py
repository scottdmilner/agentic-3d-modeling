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
    math_mult.inputs[1].default_value = 3.8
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
    elements[0].color = (0.08, 0.05, 0.03, 1.0)

    elements[1].position = 1.0
    elements[1].color = (0.12, 0.07, 0.04, 1.0)

    e1 = elements.new(0.14)
    e1.color = (0.80, 0.72, 0.56, 1.0)

    e2 = elements.new(0.28)
    e2.color = (0.28, 0.16, 0.09, 1.0)

    e3 = elements.new(0.44)
    e3.color = (0.86, 0.78, 0.64, 1.0)

    e4 = elements.new(0.60)
    e4.color = (0.48, 0.32, 0.18, 1.0)

    e5 = elements.new(0.76)
    e5.color = (0.90, 0.82, 0.68, 1.0)

    e6 = elements.new(0.88)
    e6.color = (0.18, 0.10, 0.05, 1.0)

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.42

    math_bump_freq = nodes.new('ShaderNodeMath')
    math_bump_freq.operation = 'MULTIPLY'
    math_bump_freq.inputs[1].default_value = 35.0
    math_bump_freq.location = (0, -200)
    links.new(vec_len.outputs['Value'], math_bump_freq.inputs[0])

    math_sine = nodes.new('ShaderNodeMath')
    math_sine.operation = 'SINE'
    math_sine.location = (150, -200)
    links.new(math_bump_freq.outputs['Value'], math_sine.inputs[0])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (300, -200)
    bump.inputs['Strength'].default_value = 0.18
    bump.inputs['Distance'].default_value = 0.015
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
    ramp.color_ramp.elements[0].color = (0.018, 0.022, 0.038, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.050, 0.075, 0.130, 1.0)

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.14
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.08
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.5

    return mat

def get_valve_point(u, v, L=2.1, is_right=False):
    """
    Calculate 3D position for a point on a teardrop mussel valve.
    u in [0, 1]: anterior umbo (0) to posterior cap (1)
    v in [0, 1]: ventral edge (0) to dorsal edge (1)
    """
    u_curr = math.pow(u, 0.88)
    
    # Ventral margin (v=0): slight concave dip near umbo, expanding out
    y_ventral = -0.16 * L * math.sin(math.pi * u_curr) * (1.0 - 0.2 * u_curr)
    
    # Dorsal margin (v=1): high rounded hump peaking near mid-length (u ~ 0.5)
    y_dorsal = 0.52 * L * math.pow(u_curr, 0.42) * (1.0 - 0.32 * u_curr)
    
    # Rounded posterior cap curve: mid-section extends further to create a broad posterior arc
    x_cap = L * (1.0 - 0.14 * (1.0 - math.sin(math.pi * v)**0.6))
    x = u_curr * x_cap
    
    # Y coordinate interpolates between ventral and dorsal margins
    y = y_ventral + v * (y_dorsal - y_ventral)
    
    # Convex depth Z (zero along edges v=0, v=1 and at tip u=0, u=1)
    u_depth = math.sin(math.pi * math.pow(u_curr, 0.8))**0.75
    v_depth = math.sin(math.pi * v)**0.65
    z_max = 0.26 * L
    
    z = z_max * u_depth * v_depth
    
    # Fine concentric growth ridges radiating from umbo
    r_dist = math.sqrt(x*x + y*y + z*z)
    ridge = 0.004 * L * math.sin(40.0 * math.sqrt(r_dist / L)) * u_curr
    z += ridge
    
    # Refine sharp pointed tip at anterior umbo (u -> 0)
    if u_curr < 0.1:
        h = (0.1 - u_curr) / 0.1
        y *= (1.0 - 0.3 * h)
        z *= (1.0 - 0.5 * h)
        
    if is_right:
        z = -z
        
    return Vector((x, y, z))

def generate_valve_mesh(is_right_valve=False):
    """Generate clean parametric quad grid geometry for a hollow teardrop mussel valve."""
    bm = bmesh.new()
    Nu = 70
    Nv = 40
    L = 2.1

    grid = []
    # Offset u slightly at start to maintain clean quad topology near tip without collapsing pole
    for i in range(Nu + 1):
        u = 0.005 + 0.995 * (i / Nu)
        row = []
        for j in range(Nv + 1):
            v = j / Nv
            pt = get_valve_point(u, v, L=L, is_right=is_right_valve)
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)

    # Build quad faces with consistent outward normal winding
    for i in range(Nu):
        for j in range(Nv):
            v0 = grid[i][j]
            v1 = grid[i+1][j]
            v2 = grid[i+1][j+1]
            v3 = grid[i][j+1]
            if is_right_valve:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))

    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    mesh_name = "MusselValveMesh_Right" if is_right_valve else "MusselValveMesh_Left"
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()

    return mesh

def build_mussel_model():
    """Build complete hinged mussel shell assembly with proper dorsal hinge line and hollow interior."""
    clear_scene()

    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    # Generate Left and Right Valve meshes
    mesh_left = generate_valve_mesh(is_right_valve=False)
    obj_left = bpy.data.objects.new("Mussel_Valve_Left", mesh_left)
    bpy.context.collection.objects.link(obj_left)

    mesh_right = generate_valve_mesh(is_right_valve=True)
    obj_right = bpy.data.objects.new("Mussel_Valve_Right", mesh_right)
    bpy.context.collection.objects.link(obj_right)

    # Apply materials and modifiers for smooth thickness and hollow concave interior
    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.022
        solid.offset = -1.0  # Extrude inward to keep exterior boundary accurate
        solid.material_offset = 1  # Dark glossy material on inside faces
        solid.material_offset_rim = 0

    # Calculate exact dorsal hinge line vector along dorsal edge (v=1.0)
    L = 2.1
    p_hinge_start = get_valve_point(0.005, 1.0, L=L, is_right=False)
    p_hinge_end = get_valve_point(0.45, 1.0, L=L, is_right=False)
    hinge_axis = (p_hinge_end - p_hinge_start).normalized()

    # Partially open angle (~24 degrees total opening)
    open_half_angle = math.radians(12.0)

    # Set transformation matrices for rotation around the dorsal hinge line
    m_pivot_start = Matrix.Translation(p_hinge_start)
    m_pivot_inv = Matrix.Translation(-p_hinge_start)

    rot_left = Matrix.Rotation(open_half_angle, 4, hinge_axis)
    rot_right = Matrix.Rotation(-open_half_angle, 4, hinge_axis)

    obj_left.matrix_basis = m_pivot_start @ rot_left @ m_pivot_inv
    obj_right.matrix_basis = m_pivot_start @ rot_right @ m_pivot_inv

    # Master container empty for presentation framing
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Position and orient assembly for a three-quarter perspective view
    mussel_root.rotation_euler = (math.radians(24), math.radians(-14), math.radians(38))
    mussel_root.location = (-0.95, -0.25, 0.0)

    # Select objects in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
