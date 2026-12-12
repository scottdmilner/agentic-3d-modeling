import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_outer_material():
    mat = bpy.data.materials.new(name="Mussel_Outer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_out.location = (1000, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (700, 0)
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    # Place center of growth rings at pointed umbo tip (X = -1.2)
    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-800, 0)
    mapping.inputs['Location'].default_value = (1.2, 0.0, 0.0)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Organic noise distortion for natural growth ring variation
    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-600, 200)
    noise.inputs['Scale'].default_value = 6.0
    noise.inputs['Detail'].default_value = 3.0

    noise_scale = nodes.new('ShaderNodeVectorMath')
    noise_scale.operation = 'SCALE'
    noise_scale.location = (-400, 200)
    noise_scale.inputs['Scale'].default_value = 0.08
    links.new(noise.outputs['Color'], noise_scale.inputs[0])

    vec_add = nodes.new('ShaderNodeVectorMath')
    vec_add.operation = 'ADD'
    vec_add.location = (-200, 0)
    links.new(mapping.outputs['Vector'], vec_add.inputs[0])
    links.new(noise_scale.outputs['Vector'], vec_add.inputs[1])

    # Distance from umbo
    dist = nodes.new('ShaderNodeVectorMath')
    dist.operation = 'LENGTH'
    dist.location = (0, 0)
    links.new(vec_add.outputs['Vector'], dist.inputs[0])

    # Ring frequency
    mult = nodes.new('ShaderNodeMath')
    mult.operation = 'MULTIPLY'
    mult.inputs[1].default_value = 6.0
    mult.location = (180, 0)
    links.new(dist.outputs['Value'], mult.inputs[0])

    mod = nodes.new('ShaderNodeMath')
    mod.operation = 'MODULO'
    mod.inputs[1].default_value = 1.0
    mod.location = (340, 0)
    links.new(mult.outputs['Value'], mod.inputs[0])

    # Brown and cream color ramp over dark mussel periostracum
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (400, 200)
    ramp.color_ramp.interpolation = 'EASE'
    
    el = ramp.color_ramp.elements
    el[0].position = 0.0
    el[0].color = (0.02, 0.012, 0.008, 1.0) # Deep dark brown/black
    
    el[1].position = 1.0
    el[1].color = (0.03, 0.018, 0.01, 1.0)

    e1 = el.new(0.18)
    e1.color = (0.55, 0.42, 0.26, 1.0) # Warm tan band
    e2 = el.new(0.32)
    e2.color = (0.78, 0.68, 0.52, 1.0) # Cream growth line
    e3 = el.new(0.45)
    e3.color = (0.05, 0.025, 0.012, 1.0) # Dark gap
    e4 = el.new(0.72)
    e4.color = (0.35, 0.22, 0.12, 1.0) # Medium brown band
    e5 = el.new(0.85)
    e5.color = (0.82, 0.73, 0.58, 1.0) # Soft cream line

    links.new(mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.35

    # Bump map for concentric ridging
    bump_freq = nodes.new('ShaderNodeMath')
    bump_freq.operation = 'MULTIPLY'
    bump_freq.inputs[1].default_value = 38.0
    bump_freq.location = (180, -200)
    links.new(dist.outputs['Value'], bump_freq.inputs[0])

    bump_sine = nodes.new('ShaderNodeMath')
    bump_sine.operation = 'SINE'
    bump_sine.location = (340, -200)
    links.new(bump_freq.outputs['Value'], bump_sine.inputs[0])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (450, -200)
    bump.inputs['Strength'].default_value = 0.18
    bump.inputs['Distance'].default_value = 0.012
    links.new(bump_sine.outputs['Value'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    return mat

def create_inner_material():
    mat = bpy.data.materials.new(name="Mussel_Inner")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_out.location = (500, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (200, 0)
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    # Smooth dark iridescent nacre interior
    layer_weight = nodes.new('ShaderNodeLayerWeight')
    layer_weight.location = (-300, 100)
    layer_weight.inputs['Blend'].default_value = 0.3

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.008, 0.012, 0.022, 1.0) # Very dark navy/charcoal
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.03, 0.05, 0.08, 1.0) # Pearlescent dark sheen

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.15
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.15

    return mat

def build_valve_mesh(is_right=False):
    bm = bmesh.new()
    Nu, Nv = 64, 32
    L = 2.4 # Shell length

    grid = []
    for i in range(Nu + 1):
        u = i / Nu
        # X spans from pointed umbo at -1.2 to rounded posterior at +1.2
        x = (u - 0.5) * L

        # Teardrop shape: sharply pointed at u=0, maximum width at u=0.65
        w = math.sin(u * math.pi * 0.85) ** 1.2 * (1.0 - 0.15 * u) * 1.25
        if u < 0.1:
            w *= (u / 0.1) ** 0.5 # Sharp point at tip

        y_ventral = -0.3 * w
        y_dorsal = 0.75 * w

        row = []
        for j in range(Nv + 1):
            v = j / Nv
            y = y_ventral + v * (y_dorsal - y_ventral)

            # Convex shell dome depth
            v_arch = math.sin(math.pi * v) ** 0.75
            u_depth = math.sin(u * math.pi * 0.9) * 0.42
            z = u_depth * v_arch

            # Umbo curvature near pointed tip
            if u < 0.2:
                t = (0.2 - u) / 0.2
                y += 0.06 * t * t
                z += 0.04 * t

            if is_right:
                z = -z

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    # Construct quad faces
    for i in range(Nu):
        for j in range(Nv):
            v0 = grid[i][j]
            v1 = grid[i+1][j]
            v2 = grid[i+1][j+1]
            v3 = grid[i][j+1]
            if is_right:
                bm.faces.new((v3, v2, v1, v0))
            else:
                bm.faces.new((v0, v1, v2, v3))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    mesh_name = "Valve_Right" if is_right else "Valve_Left"
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_mussel():
    clear_scene()

    mat_out = create_outer_material()
    mat_in = create_inner_material()

    mesh_left = build_valve_mesh(is_right=False)
    mesh_right = build_valve_mesh(is_right=True)

    obj_left = bpy.data.objects.new("Mussel_Left", mesh_left)
    obj_right = bpy.data.objects.new("Mussel_Right", mesh_right)

    bpy.context.collection.objects.link(obj_left)
    bpy.context.collection.objects.link(obj_right)

    for obj in [obj_left, obj_right]:
        obj.data.materials.append(mat_out)
        obj.data.materials.append(mat_in)

        # Shell wall thickness with inner material assignment
        solid = obj.modifiers.new(name="Thickness", type='SOLIDIFY')
        solid.thickness = 0.028
        solid.offset = -1.0
        solid.material_offset = 1

        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

    # Hinged position along dorsal margin, partially open (~22 degrees total)
    hinge_y = 0.22
    angle = math.radians(11.0)

    obj_left.location = (-0.1, hinge_y, 0)
    obj_left.rotation_euler = (angle, 0, 0)

    obj_right.location = (-0.1, hinge_y, 0)
    obj_right.rotation_euler = (-angle, 0, 0)

    for obj in [obj_left, obj_right]:
        obj.location.y -= hinge_y

    # Join into single unified object
    bpy.ops.object.select_all(action='DESELECT')
    obj_left.select_set(True)
    obj_right.select_set(True)
    bpy.context.view_layer.objects.active = obj_left
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Textured_Mussel_Shell"

    # Frame object at origin in three-quarter perspective orientation
    final_obj.rotation_euler = (math.radians(28), math.radians(-20), math.radians(35))
    final_obj.location = (0, 0, 0)

build_mussel()