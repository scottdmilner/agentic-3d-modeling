import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def safe_set_input(node, socket_names, value):
    for name in socket_names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return True
    return False

def create_marble_material():
    mat = bpy.data.materials.new(name="DarkGreenMarble")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    safe_set_input(bsdf, ['Metallic'], 0.0)
    safe_set_input(bsdf, ['Roughness'], 0.04)
    safe_set_input(bsdf, ['IOR'], 1.55)
    safe_set_input(bsdf, ['Coat Weight', 'Clearcoat'], 1.0)
    safe_set_input(bsdf, ['Coat Roughness', 'Clearcoat Roughness'], 0.02)

    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    if 'Scale' in mapping.inputs:
        mapping.inputs['Scale'].default_value = (3.0, 3.0, 3.0)

    noise = nodes.new('ShaderNodeTexNoise')
    safe_set_input(noise, ['Scale'], 5.0)
    safe_set_input(noise, ['Detail'], 10.0)
    safe_set_input(noise, ['Roughness'], 0.5)
    safe_set_input(noise, ['Distortion'], 2.5)

    color_ramp = nodes.new('ShaderNodeValToRGB')
    elements = color_ramp.color_ramp.elements
    
    # Multi-stop marble color palette
    elements[0].position = 0.0
    elements[0].color = (0.005, 0.025, 0.012, 1.0)  # Very dark green base
    
    elements[1].position = 0.45
    elements[1].color = (0.012, 0.065, 0.030, 1.0)  # Dark jade green

    e2 = elements.new(0.52)
    e2.color = (0.22, 0.48, 0.30, 1.0)  # Vibrant green vein

    e3 = elements.new(0.56)
    e3.color = (0.01, 0.05, 0.02, 1.0)  # Dark green return

    e4 = elements.new(0.85)
    e4.color = (0.08, 0.25, 0.14, 1.0)  # Soft medium green swirl

    # Connect nodes
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

def create_chrome_material():
    mat = bpy.data.materials.new(name="Chrome")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        safe_set_input(bsdf, ['Base Color'], (0.95, 0.95, 0.96, 1.0))
        safe_set_input(bsdf, ['Metallic'], 1.0)
        safe_set_input(bsdf, ['Roughness'], 0.02)
    return mat

def build_sink_block(marble_mat):
    bw, bd, bh = 0.58, 0.48, 0.14
    
    mesh = bpy.data.meshes.new("SinkBlockMesh")
    sink_obj = bpy.data.objects.new("SinkBlock", mesh)
    bpy.context.collection.objects.link(sink_obj)

    bm = bmesh.new()
    
    # Outer rectangular block
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= bw
        v.co.y *= bd
        v.co.z *= bh
        v.co.z += bh / 2.0  # Align base to Z=0

    # Carve basin bowl via inset and extrude
    top_faces = [f for f in bm.faces if f.normal.z > 0.9]
    if top_faces:
        res = bmesh.ops.inset_individual(bm, faces=top_faces, thickness=0.045, depth=0.0)
        inner_faces = res['faces']
        
        # Extrude deep cavity down (using correct geom argument for BMesh)
        ext_res = bmesh.ops.extrude_face_region(bm, geom=inner_faces)
        extruded_verts = list({v for elem in ext_res['geom'] if isinstance(elem, bmesh.types.BMVert)})
        
        # Translate and scale extruded bottom vertices to taper bowl inward
        bmesh.ops.translate(bm, vec=(0.0, -0.01, -0.105), verts=extruded_verts)
        bmesh.ops.scale(bm, vec=(0.80, 0.80, 1.0), verts=extruded_verts)

    bm.to_mesh(mesh)
    bm.free()

    # Bevel modifier for outer edge chamfering
    bevel_mod = sink_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.01
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Subsurf modifier for smooth organic basin bowl
    subsurf_mod = sink_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2

    sink_obj.data.materials.append(marble_mat)
    
    for poly in sink_obj.data.polygons:
        poly.use_smooth = True

    return sink_obj

def build_drain(chrome_mat):
    drain_loc = (0.0, -0.01, 0.038)
    
    # Drain rim flange
    bpy.ops.mesh.primitive_cylinder_add(radius=0.040, depth=0.006, vertices=32, location=drain_loc)
    rim = bpy.context.active_object
    rim.name = "Drain_Rim"

    # Inner recessed basin well
    bpy.ops.mesh.primitive_cylinder_add(radius=0.030, depth=0.012, vertices=32, location=(drain_loc[0], drain_loc[1], drain_loc[2] - 0.004))
    well = bpy.context.active_object
    
    # Pop-up stopper disc
    bpy.ops.mesh.primitive_cylinder_add(radius=0.026, depth=0.006, vertices=32, location=(drain_loc[0], drain_loc[1], drain_loc[2] + 0.003))
    stopper = bpy.context.active_object

    # Join drain elements
    bpy.ops.object.select_all(action='DESELECT')
    rim.select_set(True)
    well.select_set(True)
    stopper.select_set(True)
    bpy.context.view_layer.objects.active = rim
    bpy.ops.object.join()

    for poly in rim.data.polygons:
        poly.use_smooth = True

    rim.data.materials.append(chrome_mat)
    return rim

def build_faucet(chrome_mat):
    # Back-left rim location
    fx, fy, fz = -0.18, 0.15, 0.14
    faucet_parts = []

    # 1. Base Mounting Escutcheon Flange
    bpy.ops.mesh.primitive_cylinder_add(radius=0.026, depth=0.008, vertices=32, location=(fx, fy, fz + 0.004))
    flange = bpy.context.active_object
    faucet_parts.append(flange)

    # 2. Main Faucet Column Hub
    bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.060, vertices=32, location=(fx, fy, fz + 0.035))
    hub = bpy.context.active_object
    faucet_parts.append(hub)

    # 3. Side Handle Mount Socket
    bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=0.022, vertices=24, location=(fx + 0.020, fy, fz + 0.050), rotation=(0, math.pi/2, 0))
    handle_base = bpy.context.active_object
    faucet_parts.append(handle_base)

    # 4. Single Control Lever Wand
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.080, vertices=16, location=(fx + 0.032, fy - 0.012, fz + 0.082))
    lever = bpy.context.active_object
    lever.rotation_euler = Euler((math.radians(-20), math.radians(22), 0), 'XYZ')
    faucet_parts.append(lever)

    # Lever top cap sphere
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0055, location=(fx + 0.044, fy - 0.028, fz + 0.118))
    lever_cap = bpy.context.active_object
    faucet_parts.append(lever_cap)

    # 5. High-Arc Gooseneck Spout (Bezier Curve)
    curve_data = bpy.data.curves.new('GooseneckCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.0105
    curve_data.bevel_resolution = 8

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(2)

    # Base attachment
    p0 = spline.bezier_points[0]
    p0.co = Vector((fx, fy, fz + 0.060))
    p0.handle_left = Vector((fx, fy, fz + 0.040))
    p0.handle_right = Vector((fx, fy, fz + 0.150))

    # Arch peak
    p1 = spline.bezier_points[1]
    p1.co = Vector((fx + 0.04, fy - 0.10, fz + 0.230))
    p1.handle_left = Vector((fx + 0.01, fy - 0.03, fz + 0.230))
    p1.handle_right = Vector((fx + 0.06, fy - 0.15, fz + 0.230))

    # Downward spout tip
    p2 = spline.bezier_points[2]
    p2.co = Vector((fx + 0.07, fy - 0.18, fz + 0.130))
    p2.handle_left = Vector((fx + 0.07, fy - 0.18, fz + 0.160))
    p2.handle_right = Vector((fx + 0.07, fy - 0.18, fz + 0.100))

    spout_obj = bpy.data.objects.new("Gooseneck_Spout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    # Convert curve spout to mesh geometry
    bpy.context.view_layer.objects.active = spout_obj
    spout_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    faucet_parts.append(spout_obj)

    # 6. Aerator Collar Tip
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0125, depth=0.014, vertices=24, location=(fx + 0.07, fy - 0.18, fz + 0.128))
    aerator = bpy.context.active_object
    faucet_parts.append(aerator)

    # Join all faucet elements
    bpy.ops.object.select_all(action='DESELECT')
    for part in faucet_parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = hub
    bpy.ops.object.join()
    faucet_main = bpy.context.active_object
    faucet_main.name = "Chrome_Gooseneck_Faucet"

    for poly in faucet_main.data.polygons:
        poly.use_smooth = True

    faucet_main.data.materials.append(chrome_mat)
    return faucet_main

def generate_bathroom_sink():
    clear_scene()

    marble_mat = create_marble_material()
    chrome_mat = create_chrome_material()

    sink_block = build_sink_block(marble_mat)
    drain = build_drain(chrome_mat)
    faucet = build_faucet(chrome_mat)

    drain.parent = sink_block
    faucet.parent = sink_block

generate_bathroom_sink()
