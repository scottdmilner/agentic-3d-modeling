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

    e1 = elements.new(0.12)
    e1.color = (0.78, 0.70, 0.54, 1.0)

    e2 = elements.new(0.26)
    e2.color = (0.24, 0.14, 0.07, 1.0)

    e3 = elements.new(0.42)
    e3.color = (0.84, 0.76, 0.62, 1.0)

    e4 = elements.new(0.58)
    e4.color = (0.42, 0.28, 0.15, 1.0)

    e5 = elements.new(0.74)
    e5.color = (0.88, 0.80, 0.66, 1.0)

    e6 = elements.new(0.88)
    e6.color = (0.15, 0.08, 0.04, 1.0)

    links.new(math_mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.38

    return mat

def create_inner_material():
    """Create procedural material for the dark nacreous glossy interior surface."""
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
    ramp.color_ramp.elements[1].color = (0.040, 0.060, 0.100, 1.0)

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.10

    return mat

def get_valve_point(u, v, L=2.2, is_right=False):
    """
    Calculate 3D position for a point on a teardrop mussel valve exterior surface.
    u in [0, 1]: anterior umbo (0) to posterior cap (1)
    v in [0, 1]: ventral edge (0) to dorsal edge (1)
    """
    u_curr = math.pow(u, 0.88)
    
    # Ventral margin (v=0): slight concave dip near umbo, expanding outward
    y_ventral = -0.10 * L * math.sin(math.pi * u_curr) * (1.0 - 0.20 * u_curr)
    
    # Dorsal margin (v=1): rounded hump peaking near mid-length (u ~ 0.45)
    y_dorsal = 0.44 * L * math.pow(u_curr, 0.42) * (1.0 - 0.30 * u_curr)
    
    # Rounded posterior cap curve
    x_cap = L * (1.0 - 0.10 * (1.0 - math.sin(math.pi * v)**0.5))
    x = u_curr * x_cap
    
    # Y coordinate interpolates between ventral and dorsal margins
    y = y_ventral + v * (y_dorsal - y_ventral)
    
    # Realistic convex depth Z (zero along edges v=0, v=1 and at tip u=0, u=1)
    u_depth = math.sin(math.pi * math.pow(u_curr, 0.75))**0.7
    v_depth = math.sin(math.pi * v)**0.65
    z_max = 0.13 * L
    
    z = z_max * u_depth * v_depth
    
    # Multi-frequency concentric growth ridges radiating from umbo (u=0)
    r_dist = math.sqrt(x*x + y*y) / L
    ridge_pattern = (
        math.sin(42.0 * r_dist) +
        0.35 * math.sin(84.0 * r_dist) +
        0.15 * math.sin(168.0 * r_dist)
    )
    ridge = 0.014 * L * math.pow(u_curr, 0.4) * ridge_pattern * math.sin(math.pi * v)**0.4
    z += ridge
    
    # Sharp pointed tip at anterior umbo (u -> 0)
    if u_curr < 0.1:
        h = u_curr / 0.1
        z *= math.sqrt(max(h, 0.001))
        
    if is_right:
        z = -z
        
    return Vector((x, y, z))

def generate_valve_mesh(is_right_valve=False):
    """Generate parametric quad grid geometry for a teardrop mussel valve surface."""
    bm = bmesh.new()
    Nu = 80
    Nv = 45
    L = 2.2

    grid = []
    for i in range(Nu + 1):
        u = 0.003 + 0.997 * (i / Nu)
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
    """Build complete hinged mussel shell assembly with proper hollow concave valve structures."""
    clear_scene()

    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    # Generate Left and Right Valve surface meshes
    mesh_left = generate_valve_mesh(is_right_valve=False)
    obj_left = bpy.data.objects.new("Mussel_Valve_Left", mesh_left)
    bpy.context.collection.objects.link(obj_left)

    mesh_right = generate_valve_mesh(is_right_valve=True)
    obj_right = bpy.data.objects.new("Mussel_Valve_Right", mesh_right)
    bpy.context.collection.objects.link(obj_right)

    # Apply materials and modifiers to create thin, hollow concave shell structures
    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_outer)
        obj.data.materials.append(mat_inner)

        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.032
        solid.offset = -1.0  # Extrude inward to create thin shell wall with hollow cavity
        solid.use_rim = True
        solid.use_even_offset = True
        solid.material_offset = 1  # Dark glossy material on inner surface
        solid.material_offset_rim = 0

        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

    # Dorsal hinge line vector along dorsal edge (v=1.0)
    L = 2.2
    p_hinge_start = get_valve_point(0.12, 1.0, L=L, is_right=False)
    p_hinge_end = get_valve_point(0.50, 1.0, L=L, is_right=False)
    hinge_axis = (p_hinge_end - p_hinge_start).normalized()

    # Opening angle (~28 degrees total opening)
    open_half_angle = math.radians(14.0)

    # Transformation matrices for hinge rotation
    m_pivot_start = Matrix.Translation(p_hinge_start)
    m_pivot_inv = Matrix.Translation(-p_hinge_start)

    # Left valve rotates -angle to open outwards into +Z space
    # Right valve rotates +angle to open outwards into -Z space
    rot_left = Matrix.Rotation(-open_half_angle, 4, hinge_axis)
    rot_right = Matrix.Rotation(open_half_angle, 4, hinge_axis)

    obj_left.matrix_basis = m_pivot_start @ rot_left @ m_pivot_inv
    obj_right.matrix_basis = m_pivot_start @ rot_right @ m_pivot_inv

    # Master container empty for presentation framing
    mussel_root = bpy.data.objects.new("Mussel_Shell", None)
    bpy.context.collection.objects.link(mussel_root)
    obj_left.parent = mussel_root
    obj_right.parent = mussel_root

    # Position and orient assembly for three-quarter perspective view
    mussel_root.rotation_euler = (math.radians(22), math.radians(-12), math.radians(35))
    mussel_root.location = (-0.8, -0.1, 0.0)

    # Select objects in context
    for obj in [obj_left, obj_right, mussel_root]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mussel_root

build_mussel_model()
