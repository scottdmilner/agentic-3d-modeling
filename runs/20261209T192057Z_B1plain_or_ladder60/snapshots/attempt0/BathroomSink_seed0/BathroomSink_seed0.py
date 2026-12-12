import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_marble_material():
    mat = bpy.data.materials.new(name="DarkGreenMarble")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    # Configure Principled BSDF properties safely
    def set_input(name, val):
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = val

    set_input('Metallic', 0.0)
    set_input('Roughness', 0.06)  # Highly reflective glossy surface
    set_input('IOR', 1.55)
    
    # Enable Clearcoat if available in Blender version
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 1.0
    if 'Coat Roughness' in bsdf.inputs:
        bsdf.inputs['Coat Roughness'].default_value = 0.02

    # Texture Nodes for procedural marble
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (2.5, 2.5, 2.5)

    # Base dark color noise
    noise_base = nodes.new('ShaderNodeTexNoise')
    noise_base.inputs['Scale'].default_value = 3.0
    noise_base.inputs['Detail'].default_value = 8.0
    noise_base.inputs['Roughness'].default_value = 0.5

    ramp_base = nodes.new('ShaderNodeValToRGB')
    ramp_base.color_ramp.elements[0].position = 0.0
    ramp_base.color_ramp.elements[0].color = (0.005, 0.025, 0.012, 1.0)  # Very dark forest green
    ramp_base.color_ramp.elements[1].position = 1.0
    ramp_base.color_ramp.elements[1].color = (0.015, 0.075, 0.035, 1.0)  # Deep green marble base

    # Veining noise
    noise_vein = nodes.new('ShaderNodeTexNoise')
    noise_vein.inputs['Scale'].default_value = 5.0
    noise_vein.inputs['Detail'].default_value = 10.0
    noise_vein.inputs['Distortion'].default_value = 2.2

    ramp_vein = nodes.new('ShaderNodeValToRGB')
    ramp_vein.color_ramp.elements[0].position = 0.52
    ramp_vein.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_vein.color_ramp.elements[1].position = 0.57
    ramp_vein.color_ramp.elements[1].color = (0.25, 0.48, 0.32, 1.0)  # Light green-white vein
    ramp_vein.color_ramp.add(0.62)
    ramp_vein.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)

    # Secondary fine veins
    noise_fine = nodes.new('ShaderNodeTexNoise')
    noise_fine.inputs['Scale'].default_value = 12.0
    noise_fine.inputs['Detail'].default_value = 6.0
    noise_fine.inputs['Distortion'].default_value = 1.5

    ramp_fine = nodes.new('ShaderNodeValToRGB')
    ramp_fine.color_ramp.elements[0].position = 0.48
    ramp_fine.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_fine.color_ramp.elements[1].position = 0.50
    ramp_fine.color_ramp.elements[1].color = (0.50, 0.70, 0.58, 1.0)  # Bright mint vein streak
    ramp_fine.color_ramp.add(0.52)
    ramp_fine.color_ramp.elements[2].color = (0.0, 0.0, 0.0, 1.0)

    # Combine texture layers
    mix1 = nodes.new('ShaderNodeMixRGB')
    mix1.blend_type = 'ADD'
    mix1.inputs['Fac'].default_value = 0.75

    mix2 = nodes.new('ShaderNodeMixRGB')
    mix2.blend_type = 'ADD'
    mix2.inputs['Fac'].default_value = 0.85

    # Connect Node Tree
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise_base.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise_vein.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise_fine.inputs['Vector'])

    links.new(noise_base.outputs['Fac'], ramp_base.inputs['Fac'])
    links.new(noise_vein.outputs['Fac'], ramp_vein.inputs['Fac'])
    links.new(noise_fine.outputs['Fac'], ramp_fine.inputs['Fac'])

    links.new(ramp_base.outputs['Color'], mix1.inputs['Color1'])
    links.new(ramp_vein.outputs['Color'], mix1.inputs['Color2'])

    links.new(mix1.outputs['Color'], mix2.inputs['Color1'])
    links.new(ramp_fine.outputs['Color'], mix2.inputs['Color2'])

    links.new(mix2.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

def create_chrome_material():
    mat = bpy.data.materials.new(name="Chrome")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 1.0
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.03
    return mat

def build_sink_block(marble_mat):
    # Dimensions: X=0.60m (width), Y=0.50m (depth), Z=0.14m (height)
    block_w, block_d, block_h = 0.60, 0.50, 0.14
    
    # Outer block mesh
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    sink_obj = bpy.context.active_object
    sink_obj.name = "Sink_Block"
    sink_obj.scale = (block_w, block_d, block_h)
    bpy.ops.object.transform_apply(scale=True)

    # Create inner cutter for the deep carved bowl cavity
    # Bowl dimensions: width 0.46m, depth 0.32m, carved depth 0.11m
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.035, 0.025))
    cutter_obj = bpy.context.active_object
    cutter_obj.name = "Bowl_Cutter"
    cutter_obj.scale = (0.46, 0.31, 0.11)
    bpy.ops.object.transform_apply(scale=True)

    # Taper the bottom of the cutter for a carved basin look
    bm = bmesh.new()
    bm.from_mesh(cutter_obj.data)
    for v in bm.verts:
        if v.co.z < 0:
            v.co.x *= 0.82
            v.co.y = (v.co.y + 0.035) * 0.82 - 0.035
    bm.to_mesh(cutter_obj.data)
    bm.free()

    # Smooth bevel on cutter to carve smooth rounded interior
    bevel_mod = cutter_obj.modifiers.new(name="CutterBevel", type='BEVEL')
    bevel_mod.width = 0.055
    bevel_mod.segments = 8
    bevel_mod.limit_method = 'NONE'

    bpy.context.view_layer.objects.active = cutter_obj
    bpy.ops.object.modifier_apply(modifier="CutterBevel")

    # Apply Boolean Difference on main block
    bpy.context.view_layer.objects.active = sink_obj
    bool_mod = sink_obj.modifiers.new(name="CarveBowl", type='BOOLEAN')
    bool_mod.operand = cutter_obj
    bool_mod.operation = 'DIFFERENCE'
    bpy.ops.object.modifier_apply(modifier="CarveBowl")

    # Delete cutter
    bpy.data.objects.remove(cutter_obj, do_unlink=True)

    # Bevel outer edges of stone block
    block_bevel = sink_obj.modifiers.new(name="BlockBevel", type='BEVEL')
    block_bevel.width = 0.005
    block_bevel.segments = 4
    bpy.ops.object.modifier_apply(modifier="BlockBevel")

    # Smooth shade
    for poly in sink_obj.data.polygons:
        poly.use_smooth = True

    sink_obj.data.materials.append(marble_mat)
    return sink_obj

def build_drain(chrome_mat):
    drain_loc = (0.0, -0.035, -0.03)
    
    # Drain Rim Outer
    bpy.ops.mesh.primitive_cylinder_add(radius=0.042, depth=0.006, vertices=32, location=drain_loc)
    drain_rim = bpy.context.active_object
    drain_rim.name = "Drain_Rim"
    
    # Drain Inner Recess / Stopper
    bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.008, vertices=32, location=(drain_loc[0], drain_loc[1], drain_loc[2] + 0.002))
    stopper = bpy.context.active_object
    stopper.name = "Drain_Stopper"

    # Stopper Gap Ring
    bpy.ops.mesh.primitive_torus_add(major_radius=0.031, minor_radius=0.002, major_segments=32, minor_segments=12, location=(drain_loc[0], drain_loc[1], drain_loc[2] + 0.003))
    gap_ring = bpy.context.active_object

    # Join drain parts
    bpy.ops.object.select_all(action='DESELECT')
    drain_rim.select_set(True)
    stopper.select_set(True)
    gap_ring.select_set(True)
    bpy.context.view_layer.objects.active = drain_rim
    bpy.ops.object.join()

    for poly in drain_rim.data.polygons:
        poly.use_smooth = True
    drain_rim.data.materials.append(chrome_mat)
    return drain_rim

def build_faucet(chrome_mat):
    # Faucet placement: Back-Left rim
    fx, fy, fz = -0.17, 0.16, 0.07  # Top rim elevation

    faucet_parts = []

    # 1. Base Flange Ring
    bpy.ops.mesh.primitive_cylinder_add(radius=0.026, depth=0.008, vertices=32, location=(fx, fy, fz + 0.004))
    flange = bpy.context.active_object
    faucet_parts.append(flange)

    # 2. Main Base Hub Body
    bpy.ops.mesh.primitive_cylinder_add(radius=0.020, depth=0.055, vertices=32, location=(fx, fy, fz + 0.033))
    base_hub = bpy.context.active_object
    faucet_parts.append(base_hub)

    # 3. Single Handle Assembly (Mounted on right side of hub)
    # Handle Hub
    bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=0.022, vertices=24, location=(fx + 0.022, fy, fz + 0.045), rotation=(0, math.pi/2, 0))
    handle_hub = bpy.context.active_object
    faucet_parts.append(handle_hub)

    # Handle Pin / Lever
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0045, depth=0.075, vertices=16, location=(fx + 0.032, fy - 0.012, fz + 0.070))
    handle_lever = bpy.context.active_object
    handle_lever.rotation_euler = Euler((math.radians(-25), math.radians(15), 0), 'XYZ')
    faucet_parts.append(handle_lever)

    # 4. Gooseneck Spout (Curve extruded along elegant pathway)
    curve_data = bpy.data.curves.new('GooseneckCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.010  # Tubing thickness
    curve_data.bevel_resolution = 8

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(2)  # Total 3 control points

    # Point 0: Base connection
    p0 = spline.bezier_points[0]
    p0.co = Vector((fx, fy, fz + 0.055))
    p0.handle_left = Vector((fx, fy, fz + 0.040))
    p0.handle_right = Vector((fx, fy, fz + 0.140))

    # Point 1: Arch peak (rising high and extending forward toward basin)
    p1 = spline.bezier_points[1]
    p1.co = Vector((fx + 0.03, fy - 0.12, fz + 0.22))
    p1.handle_left = Vector((fx + 0.01, fy - 0.05, fz + 0.22))
    p1.handle_right = Vector((fx + 0.05, fy - 0.17, fz + 0.22))

    # Point 2: Aerator Tip pointing down
    p2 = spline.bezier_points[2]
    p2.co = Vector((fx + 0.055, fy - 0.20, fz + 0.12))
    p2.handle_left = Vector((fx + 0.055, fy - 0.20, fz + 0.16))
    p2.handle_right = Vector((fx + 0.055, fy - 0.20, fz + 0.10))

    spout_obj = bpy.data.objects.new("Gooseneck_Spout", curve_data)
    bpy.context.collection.objects.link(spout_obj)
    
    # Convert spout curve to mesh
    bpy.context.view_layer.objects.active = spout_obj
    spout_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    faucet_parts.append(spout_obj)

    # 5. Aerator / Nozzle Collar at Tip
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0115, depth=0.018, vertices=24, location=(fx + 0.055, fy - 0.20, fz + 0.118))
    aerator = bpy.context.active_object
    faucet_parts.append(aerator)

    # Hot / Cold Indicator Ring on base hub
    bpy.ops.mesh.primitive_torus_add(major_radius=0.0202, minor_radius=0.001, major_segments=32, minor_segments=12, location=(fx, fy, fz + 0.052))
    indicator = bpy.context.active_object
    faucet_parts.append(indicator)

    # Join all faucet components into single mesh
    bpy.ops.object.select_all(action='DESELECT')
    for part in faucet_parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = base_hub
    bpy.ops.object.join()
    faucet_main = bpy.context.active_object
    faucet_main.name = "Chrome_Gooseneck_Faucet"

    for poly in faucet_main.data.polygons:
        poly.use_smooth = True

    # Add Weighted Normal for realistic metallic reflections
    wn_mod = faucet_main.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn_mod.keep_sharp = True

    faucet_main.data.materials.append(chrome_mat)
    return faucet_main

def setup_camera_and_lighting():
    # Camera positioned for a clear three-quarter top perspective view
    cam_data = bpy.data.cameras.new("ViewCamera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("ViewCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    cam_obj.location = (0.65, -0.75, 0.55)
    
    # Track towards sink center
    track = cam_obj.constraints.new(type='TRACK_TO')
    
    # Target empty at basin center
    target_obj = bpy.data.objects.new("CamTarget", None)
    target_obj.location = (0.0, -0.04, 0.0)
    bpy.context.collection.objects.link(target_obj)
    
    track.target = target_obj
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # Key Light (Top-Right Front)
    key_light_data = bpy.data.lights.new(name="Key_Light", type='AREA')
    key_light_data.energy = 250
    key_light_data.size = 0.8
    key_light = bpy.data.objects.new(name="Key_Light", object_data=key_light_data)
    key_light.location = (0.8, -0.6, 0.9)
    bpy.context.collection.objects.link(key_light)

    # Fill Light (Soft Left)
    fill_light_data = bpy.data.lights.new(name="Fill_Light", type='AREA')
    fill_light_data.energy = 80
    fill_light_data.size = 1.0
    fill_light = bpy.data.objects.new(name="Fill_Light", object_data=fill_light_data)
    fill_light.location = (-0.7, -0.4, 0.6)
    bpy.context.collection.objects.link(fill_light)

    # Rim / Gloss Reflection Highlight (Back)
    rim_light_data = bpy.data.lights.new(name="Rim_Light", type='SPOT')
    rim_light_data.energy = 150
    rim_light_data.spot_size = math.radians(60)
    rim_light = bpy.data.objects.new(name="Rim_Light", object_data=rim_light_data)
    rim_light.location = (-0.3, 0.6, 0.8)
    rim_light.rotation_euler = Euler((math.radians(-45), 0, math.radians(-20)), 'XYZ')
    bpy.context.collection.objects.link(rim_light)

def generate_bathroom_sink():
    clear_scene()

    # Materials
    marble_mat = create_marble_material()
    chrome_mat = create_chrome_material()

    # Build Geometry
    sink_block = build_sink_block(marble_mat)
    drain = build_drain(chrome_mat)
    faucet = build_faucet(chrome_mat)

    # Parent drain and faucet to sink block
    drain.parent = sink_block
    faucet.parent = sink_block

    # Camera & Lights
    setup_camera_and_lighting()

generate_bathroom_sink()
