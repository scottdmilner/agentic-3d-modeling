import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in list(block):
            block.remove(item)

def create_dark_wood_material():
    mat = bpy.data.materials.new(name="DarkWalnut")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    # Base parameters for dark charcoal walnut
    bsdf.inputs['Base Color'].default_value = (0.04, 0.035, 0.032, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35

    # Procedural grain texture
    tex_wave = nodes.new('ShaderNodeTexWave')
    tex_wave.wave_type = 'RINGS'
    tex_wave.inputs['Scale'].default_value = 2.5
    tex_wave.inputs['Distortion'].default_value = 1.8
    tex_wave.inputs['Detail'].default_value = 4.0

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.025

    links.new(tex_wave.outputs['Color'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    return mat

def create_interior_material():
    mat = bpy.data.materials.new(name="DarkAnthracite")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.022, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.5
    return mat

def create_brass_material():
    mat = bpy.data.materials.new(name="BrushedBrass")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.65, 0.45, 0.18, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.95
    bsdf.inputs['Roughness'].default_value = 0.28
    return mat

def create_led_material():
    mat = bpy.data.materials.new(name="LEDEmission")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (1.0, 0.88, 0.7, 1.0)
    emission.inputs['Strength'].default_value = 12.0

    links.new(emission.outputs['Emission'], output.inputs['Surface'])
    return mat

def create_box(name, location, dimensions, material=None, bevel=0.002, collection=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = dimensions
    bpy.ops.object.transform_apply(scale=True)
    
    if bevel > 0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = 'ANGLE'

    if material:
        obj.data.materials.append(material)
        
    if collection and obj.name in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.unlink(obj)
        collection.objects.link(obj)
        
    return obj

def build_cabinet():
    # Overall dimensions (Meters)
    W = 2.40  # Total Width
    H = 0.72  # Total Height
    D = 0.36  # Depth
    T = 0.02  # Outer Panel Thickness
    T_in = 0.016 # Inner Divider Thickness
    
    # Materials
    m_wood = create_dark_wood_material()
    m_int = create_interior_material()
    m_brass = create_brass_material()
    m_led = create_led_material()

    # Main Collection
    cabinet_coll = bpy.data.collections.new("KitchenCabinet")
    bpy.context.scene.collection.children.link(cabinet_coll)

    # 1. OUTER CARCASS
    # Top Panel
    create_box("Carcass_Top", (0, 0, H/2 - T/2), (W, D, T), m_wood, 0.002, cabinet_coll)
    # Bottom Panel
    create_box("Carcass_Bottom", (0, 0, -H/2 + T/2), (W, D, T), m_wood, 0.002, cabinet_coll)
    # Left Side Panel
    create_box("Carcass_Left", (-W/2 + T/2, 0, 0), (T, D, H - 2*T), m_wood, 0.002, cabinet_coll)
    # Right Side Panel
    create_box("Carcass_Right", (W/2 - T/2, 0, 0), (T, D, H - 2*T), m_wood, 0.002, cabinet_coll)
    # Back Recessed Panel
    create_box("Carcass_Back", (0, -D/2 + 0.005, 0), (W - 2*T, 0.01, H - 2*T), m_int, 0.0, cabinet_coll)

    # 2. INTERNAL DIVIDERS (4 Main Bays)
    inner_width = W - 2*T
    num_bays = 4
    bay_width = (inner_width - (num_bays - 1)*T_in) / num_bays
    
    div_x_positions = []
    start_x = -inner_width/2
    for i in range(num_bays - 1):
        x_pos = start_x + (i + 1) * bay_width + i * T_in + T_in/2
        div_x_positions.append(x_pos)
        create_box(f"Divider_{i+1}", (x_pos, 0.005, 0), (T_in, D - 0.015, H - 2*T), m_int, 0.001, cabinet_coll)

    # Calculate Centers of Each Bay
    bay_centers_x = []
    for i in range(num_bays):
        b_center = -inner_width/2 + i * (bay_width + T_in) + bay_width/2
        bay_centers_x.append(b_center)

    door_depth_offset = D/2 + 0.008

    # --- BAY 0 (Leftmost): Closed Solid Panel Door ---
    door0_w = bay_width - 0.003
    door0_h = H - 2*T - 0.003
    create_box("Door_Bay0", (bay_centers_x[0], door_depth_offset, 0), (door0_w, 0.018, door0_h), m_wood, 0.002, cabinet_coll)
    
    # Handle for Bay 0 (Vertical brass bar pull)
    handle_x = bay_centers_x[0] + door0_w/2 - 0.04
    create_box("Handle_Bay0_Base", (handle_x, door_depth_offset + 0.015, 0), (0.012, 0.012, 0.22), m_brass, 0.001, cabinet_coll)
    create_box("Handle_Bay0_MountTop", (handle_x, door_depth_offset + 0.009, 0.08), (0.01, 0.012, 0.01), m_brass, 0.001, cabinet_coll)
    create_box("Handle_Bay0_MountBot", (handle_x, door_depth_offset + 0.009, -0.08), (0.01, 0.012, 0.01), m_brass, 0.001, cabinet_coll)

    # --- BAY 1 (Mid-Left): Open Display Shelves with Pin Details ---
    shelf_depth = D - 0.03
    shelf_h_spacing = (H - 2*T) / 3
    for s in range(2):
        shelf_z = -H/2 + T + (s + 1) * shelf_h_spacing
        create_box(f"Bay1_Shelf_{s+1}", (bay_centers_x[1], 0.01, shelf_z), (bay_width, shelf_depth, 0.016), m_wood, 0.001, cabinet_coll)
        
        # Add shelf pin hardware highlights
        for side in [-1, 1]:
            for front_back in [-1, 1]:
                px = bay_centers_x[1] + side * (bay_width/2 - 0.005)
                py = front_back * (shelf_depth/2 - 0.04)
                pz = shelf_z - 0.012
                bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.008, location=(px, py, pz), rotation=(0, math.pi/2, 0))
                pin = bpy.context.active_object
                pin.data.materials.append(m_brass)
                if cabinet_coll:
                    bpy.context.scene.collection.objects.unlink(pin)
                    cabinet_coll.objects.link(pin)

    # --- BAY 2 (Mid-Right): Open Accent Bay with Upper Vertical Wine/Spice Slots ---
    mid_shelf_z = 0.02
    create_box("Bay2_MidShelf", (bay_centers_x[2], 0.01, mid_shelf_z), (bay_width, shelf_depth, 0.016), m_wood, 0.001, cabinet_coll)
    
    # Upper vertical dividers
    num_slots = 4
    slot_w = (bay_width - (num_slots - 1) * 0.012) / num_slots
    upper_h = (H/2 - T) - (mid_shelf_z + 0.008)
    upper_z_center = mid_shelf_z + 0.008 + upper_h/2
    
    for v in range(num_slots - 1):
        vx = (bay_centers_x[2] - bay_width/2) + (v + 1) * slot_w + v * 0.012 + 0.006
        create_box(f"Bay2_VertDiv_{v+1}", (vx, 0.01, upper_z_center), (0.012, shelf_depth, upper_h), m_int, 0.001, cabinet_coll)

    # Recessed warm accent lighting strip under Bay 2 mid shelf
    create_box("Bay2_LED_Strip", (bay_centers_x[2], 0.0, mid_shelf_z - 0.01), (bay_width - 0.02, 0.015, 0.004), m_led, 0.0, cabinet_coll)

    # --- BAY 3 (Rightmost): Double Narrow Fluted/Panel Doors ---
    double_door_w = (bay_width - 0.004) / 2
    for d in range(2):
        dx = (bay_centers_x[3] - bay_width/2 + double_door_w/2 + 0.001) + d * (double_door_w + 0.002)
        door_obj = create_box(f"Door_Bay3_{d}", (dx, door_depth_offset, 0), (double_door_w, 0.018, door0_h), m_wood, 0.002, cabinet_coll)
        
        # Horizontal accent grooves on right doors for architectural detail
        groove_count = 6
        for g in range(groove_count):
            gz = -door0_h/2 + (g + 1) * (door0_h / (groove_count + 1))
            create_box(f"Door_Bay3_{d}_Groove_{g}", (dx, door_depth_offset + 0.009, gz), (double_door_w - 0.02, 0.003, 0.002), m_int, 0.0, cabinet_coll)

        # Minimalist knob handles in center meeting area
        knob_x = dx + (1 if d == 0 else -1) * (double_door_w/2 - 0.025)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.018, location=(knob_x, door_depth_offset + 0.015, 0), rotation=(math.pi/2, 0, 0))
        knob = bpy.context.active_object
        knob.data.materials.append(m_brass)
        if cabinet_coll:
            bpy.context.scene.collection.objects.unlink(knob)
            cabinet_coll.objects.link(knob)

    # 3. UNDER-CABINET LIGHTING RAIL & LED STRIP (Full Width)
    rail_y = -D/2 + 0.04
    rail_z = -H/2 - 0.006
    create_box("Under_Lighting_Housing", (0, rail_y, rail_z), (W - 0.04, 0.025, 0.012), m_int, 0.001, cabinet_coll)
    create_box("Under_Lighting_LED", (0, rail_y, rail_z - 0.004), (W - 0.08, 0.012, 0.003), m_led, 0.0, cabinet_coll)

    # Smooth shading for rounded/cylindrical elements
    for obj in cabinet_coll.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

def setup_studio_environment():
    # Camera - Three-Quarter Perspective View
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Positioned for clear three-quarter presentation
    cam_obj.location = Vector((2.85, -2.95, 1.45))
    cam_obj.rotation_euler = Euler((1.12, 0.0, 0.78), 'XYZ')

    # Key Light (Warm soft directional key)
    key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
    key_light_data.energy = 350.0
    key_light_data.size = 2.0
    key_light_data.color = (1.0, 0.95, 0.9)
    key_light = bpy.data.objects.new("KeyLight", key_light_data)
    bpy.context.scene.collection.objects.link(key_light)
    key_light.location = (3.0, -2.0, 2.5)
    key_light.rotation_euler = Euler((0.8, 0.3, 0.6), 'XYZ')

    # Fill Light (Cool subtle fill)
    fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_light_data.energy = 120.0
    fill_light_data.size = 3.0
    fill_light_data.color = (0.85, 0.9, 1.0)
    fill_light = bpy.data.objects.new("FillLight", fill_light_data)
    bpy.context.scene.collection.objects.link(fill_light)
    fill_light.location = (-2.5, -2.5, 1.0)
    fill_light.rotation_euler = Euler((0.9, -0.4, -0.7), 'XYZ')

    # Rim / Top Accent Light
    rim_light_data = bpy.data.lights.new(name="RimLight", type='AREA')
    rim_light_data.energy = 200.0
    rim_light_data.size = 2.5
    rim_light_data.color = (1.0, 0.98, 0.95)
    rim_light = bpy.data.objects.new("RimLight", rim_light_data)
    bpy.context.scene.collection.objects.link(rim_light)
    rim_light.location = (0.0, 1.5, 2.0)
    rim_light.rotation_euler = Euler((-0.8, 0.0, 0.0), 'XYZ')

def main():
    clear_scene()
    build_cabinet()
    setup_studio_environment()

if __name__ == "__main__":
    main()