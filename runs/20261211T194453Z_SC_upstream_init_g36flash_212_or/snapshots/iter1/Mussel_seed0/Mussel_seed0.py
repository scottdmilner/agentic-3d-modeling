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
    node_out.location = (800, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (500, 0)
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    # Offset texture origin to umbo tip
    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-800, 0)
    mapping.inputs['Location'].default_value = (1.2, 0.0, 0.0) # umbo at tip
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Noise distortion for organic growth lines
    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-600, 200)
    noise.inputs['Scale'].default_value = 8.0
    noise.inputs['Detail'].default_value = 4.0

    noise_scale = nodes.new('ShaderNodeVectorMath')
    noise_scale.operation = 'SCALE'
    noise_scale.location = (-400, 200)
    noise_scale.inputs['Scale'].default_value = 0.06
    links.new(noise.outputs['Color'], noise_scale.inputs[0])

    vec_add = nodes.new('ShaderNodeVectorMath')
    vec_add.operation = 'ADD'
    vec_add.location = (-200, 0)
    links.new(mapping.outputs['Vector'], vec_add.inputs[0])
    links.new(noise_scale.outputs['Vector'], vec_add.inputs[1])

    # Distance from umbo for radial concentric growth rings
    dist = nodes.new('ShaderNodeVectorMath')
    dist.operation = 'LENGTH'
    dist.location = (0, 0)
    links.new(vec_add.outputs['Vector'], dist.inputs[0])

    # Modulo for repeating rings
    mult = nodes.new('ShaderNodeMath')
    mult.operation = 'MULTIPLY'
    mult.inputs[1].default_value = 5.5
    mult.location = (150, 0)
    links.new(dist.outputs['Value'], mult.inputs[0])

    mod = nodes.new('ShaderNodeMath')
    mod.operation = 'MODULO'
    mod.inputs[1].default_value = 1.0
    mod.location = (300, 0)
    links.new(mult.outputs['Value'], mod.inputs[0])

    # Color ramp brown and cream
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (300, 200)
    ramp.color_ramp.interpolation = 'LINEAR'
    
    el = ramp.color_ramp.elements
    el[0].position = 0.0
    el[0].color = (0.04, 0.02, 0.01, 1.0) # Dark espresso brown
    
    el[1].position = 1.0
    el[1].color = (0.08, 0.04, 0.02, 1.0)

    e1 = el.new(0.12)
    e1.color = (0.75, 0.65, 0.48, 1.0) # Cream
    e2 = el.new(0.30)
    e2.color = (0.22, 0.12, 0.06, 1.0) # Medium brown
    e3 = el.new(0.48)
    e3.color = (0.82, 0.74, 0.58, 1.0) # Light cream
    e4 = el.new(0.70)
    e4.color = (0.35, 0.20, 0.10, 1.0) # Chestnut
    e5 = el.new(0.88)
    e5.color = (0.88, 0.80, 0.66, 1.0) # Soft ivory

    links.new(mod.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.38

    # Bump map for subtle concentric ridges
    bump_freq = nodes.new('ShaderNodeMath')
    bump_freq.operation = 'MULTIPLY'
    bump_freq.inputs[1].default_value = 35.0
    bump_freq.location = (150, -200)
    links.new(dist.outputs['Value'], bump_freq.inputs[0])

    bump_sine = nodes.new('ShaderNodeMath')
    bump_sine.operation = 'SINE'
    bump_sine.location = (300, -200)
    links.new(bump_freq.outputs['Value'], bump_sine.inputs[0])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (300, -350)
    bump.inputs['Strength'].default_value = 0.15
    bump.inputs['Distance'].default_value = 0.01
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

    # Dark iridescent nacre interior
    layer_weight = nodes.new('ShaderNodeLayerWeight')
    layer_weight.location = (-300, 100)
    layer_weight.inputs['Blend'].default_value = 0.35

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 100)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.01, 0.012, 0.025, 1.0) # Deep dark blue-black
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.04, 0.06, 0.11, 1.0) # Dark pearlescent sheen

    links.new(layer_weight.outputs['Facing'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.1

    return mat

def build_valve_mesh(is_right=False):
    bm = bmesh.new()
    Nu, Nv = 60, 30
    L = 2.2 # Shell length

    grid = []
    for i in range(Nu + 1):
        u = i / Nu
        # Scale along X: pointed umbo at X = -1.1, posterior edge at X = 1.1
        x = (u - 0.5) * L

        # Height profile (teardrop shape: pointed at u=0, wide middle, rounded tail u=1)
        w = math.pow(u, 0.55) * math.pow(max(0.001, 1.0 - u), 0.45) * 1.35
        y_ventral = -0.35 * w
        y_dorsal = 0.85 * w

        row = []
        for j in range(Nv + 1):
            v = j / Nv
            y = y_ventral + v * (y_dorsal - y_ventral)

            # Curved shell depth (convex exterior)
            v_arch = math.sin(math.pi * v) ** 0.85
            u_depth = math.pow(u, 0.5) * math.pow(max(0.001, 1.0 - u), 0.5) * 0.38
            z = u_depth * v_arch

            # Umbo curvature near pointed tip (u -> 0)
            if u < 0.15:
                t = (0.15 - u) / 0.15
                y += 0.08 * t * t
                z += 0.05 * t * t

            if is_right:
                z = -z

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    # Faces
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

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)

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

        # Solidify modifier for shell wall thickness
        solid = obj.modifiers.new(name="Thickness", type='SOLIDIFY')
        solid.thickness = 0.025
        solid.offset = -1.0
        solid.material_offset = 1 # Interior faces use dark inner material

        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

    # Rotate valves to hinged partially-open position along dorsal hinge line
    hinge_offset = 0.18
    angle = math.radians(14.0) # Partially open (~28 degrees total)

    obj_left.location = (0, hinge_offset, 0)
    obj_left.rotation_euler = (angle, 0, 0)

    obj_right.location = (0, hinge_offset, 0)
    obj_right.rotation_euler = (-angle, 0, 0)

    # Move combined pivot back to origin
    for obj in [obj_left, obj_right]:
        obj.location.y -= hinge_offset

    # Join into single cohesive mesh model at origin
    bpy.ops.object.select_all(action='DESELECT')
    obj_left.select_set(True)
    obj_right.select_set(True)
    bpy.context.view_layer.objects.active = obj_left
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Textured_Mussel_Shell"
    
    # Orient for ideal three-quarter perspective framing
    final_obj.rotation_euler = (math.radians(35), math.radians(-15), math.radians(25))
    final_obj.location = (0, 0, 0)

build_mussel()