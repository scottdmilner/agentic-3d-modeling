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

def create_dark_cabinet_material():
    mat = bpy.data.materials.new(name="DarkCabinetWood")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.035, 0.032, 0.03, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.38
    return mat

def create_interior_material():
    mat = bpy.data.materials.new(name="DarkAnthraciteInterior")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.022, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.5
    return mat

def create_brass_material():
    mat = bpy.data.materials.new(name="BrushedBrass")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.68, 0.48, 0.2, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.92
        bsdf.inputs['Roughness'].default_value = 0.25
    return mat

def create_led_material():
    mat = bpy.data.materials.new(name="WarmLEDGlow")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    output = nodes.new('ShaderNodeOutputMaterial')
    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (1.0, 0.88, 0.72, 1.0)
    emission.inputs['Strength'].default_value = 8.0
    mat.node_tree.links.new(emission.outputs['Emission'], output.inputs['Surface'])
    return mat

def create_box(name, location, dimensions, material=None, bevel=0.002):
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
        
    return obj

def create_cylinder(name, location, radius, depth, rotation=(0, 0, 0), material=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    return obj

def build_cabinet():
    # Overall dimensions (Meters)
    W = 2.40  # Total Width
    H = 0.72  # Total Height
    D = 0.36  # Depth
    T = 0.02  # Outer Panel Thickness
    T_in = 0.016 # Inner Divider Thickness
    
    # Materials
    m_wood = create_dark_cabinet_material()
    m_int = create_interior_material()
    m_brass = create_brass_material()
    m_led = create_led_material()

    # 1. OUTER CARCASS
    # Top Panel
    create_box("Carcass_Top", (0, 0, H/2 - T/2), (W, D, T), m_wood, 0.002)
    # Bottom Panel
    create_box("Carcass_Bottom", (0, 0, -H/2 + T/2), (W, D, T), m_wood, 0.002)
    # Left Side Panel
    create_box("Carcass_Left", (-W/2 + T/2, 0, 0), (T, D, H - 2*T), m_wood, 0.002)
    # Right Side Panel
    create_box("Carcass_Right", (W/2 - T/2, 0, 0), (T, D, H - 2*T), m_wood, 0.002)
    # Back Recessed Panel
    create_box("Carcass_Back", (0, -D/2 + 0.005, 0), (W - 2*T, 0.01, H - 2*T), m_int, 0.0)

    # 2. INTERNAL DIVIDERS (4 Bays)
    inner_width = W - 2*T
    num_bays = 4
    bay_width = (inner_width - (num_bays - 1)*T_in) / num_bays
    
    start_x = -inner_width/2
    for i in range(num_bays - 1):
        x_pos = start_x + (i + 1) * bay_width + i * T_in + T_in/2
        create_box(f"Divider_{i+1}", (x_pos, 0.005, 0), (T_in, D - 0.015, H - 2*T), m_int, 0.001)

    # Calculate Centers of Each Bay
    bay_centers_x = []
    for i in range(num_bays):
        b_center = start_x + i * (bay_width + T_in) + bay_width/2
        bay_centers_x.append(b_center)

    door_depth_offset = D/2 + 0.008

    # --- BAY 0 (Leftmost): Solid Panel Door with Brass Bar Pull ---
    door0_w = bay_width - 0.003
    door0_h = H - 2*T - 0.003
    create_box("Door_Bay0", (bay_centers_x[0], door_depth_offset, 0), (door0_w, 0.018, door0_h), m_wood, 0.002)
    
    # Vertical brass handle pull
    handle_x = bay_centers_x[0] + door0_w/2 - 0.035
    create_box("Handle_Bay0_Bar", (handle_x, door_depth_offset + 0.016, 0), (0.01, 0.01, 0.24), m_brass, 0.001)
    create_box("Handle_Bay0_MountTop", (handle_x, door_depth_offset + 0.009, 0.08), (0.01, 0.012, 0.01), m_brass, 0.001)
    create_box("Handle_Bay0_MountBot", (handle_x, door_depth_offset + 0.009, -0.08), (0.01, 0.012, 0.01), m_brass, 0.001)

    # --- BAY 1 (Mid-Left): Open Display Shelves with Pin Details ---
    shelf_depth = D - 0.03
    shelf_h_spacing = (H - 2*T) / 3
    for s in range(2):
        shelf_z = -H/2 + T + (s + 1) * shelf_h_spacing
        create_box(f"Bay1_Shelf_{s+1}", (bay_centers_x[1], 0.005, shelf_z), (bay_width, shelf_depth, 0.016), m_wood, 0.001)
        
        # Pin hardware accents
        for side in [-1, 1]:
            for front_back in [-1, 1]:
                px = bay_centers_x[1] + side * (bay_width/2 - 0.006)
                py = front_back * (shelf_depth/2 - 0.04)
                pz = shelf_z - 0.012
                create_cylinder(f"Bay1_Pin_{s}_{side}_{front_back}", (px, py, pz), 0.003, 0.008, (0, math.pi/2, 0), m_brass)

    # --- BAY 2 (Mid-Right): Accent Compartment with Vertical Organizer Slots ---
    mid_shelf_z = -0.04
    create_box("Bay2_MidShelf", (bay_centers_x[2], 0.005, mid_shelf_z), (bay_width, shelf_depth, 0.016), m_wood, 0.001)
    
    # Upper vertical slot dividers (e.g., wine/spice/tray rack)
    num_slots = 4
    slot_w = (bay_width - (num_slots - 1) * 0.012) / num_slots
    upper_h = (H/2 - T) - (mid_shelf_z + 0.008)
    upper_z_center = mid_shelf_z + 0.008 + upper_h/2
    
    for v in range(num_slots - 1):
        vx = (bay_centers_x[2] - bay_width/2) + (v + 1) * slot_w + v * 0.012 + 0.006
        create_box(f"Bay2_VertDiv_{v+1}", (vx, 0.005, upper_z_center), (0.012, shelf_depth, upper_h), m_int, 0.001)

    # Recessed LED accent light under Bay 2 mid shelf
    create_box("Bay2_LED_Strip", (bay_centers_x[2], 0.0, mid_shelf_z - 0.01), (bay_width - 0.02, 0.015, 0.004), m_led, 0.0)

    # --- BAY 3 (Rightmost): Double Doors with Modern Minimalist Knobs ---
    double_door_w = (bay_width - 0.004) / 2
    for d in range(2):
        dx = (bay_centers_x[3] - bay_width/2 + double_door_w/2 + 0.001) + d * (double_door_w + 0.002)
        create_box(f"Door_Bay3_{d}", (dx, door_depth_offset, 0), (double_door_w, 0.018, door0_h), m_wood, 0.002)
        
        # Subtle horizontal decorative relief grooves on right doors
        for g in range(5):
            gz = -door0_h/3 + g * (door0_h / 6)
            create_box(f"Door_Bay3_{d}_Groove_{g}", (dx, door_depth_offset + 0.009, gz), (double_door_w - 0.03, 0.002, 0.002), m_int, 0.0)

        # Cylindrical brass knob handles near center split
        knob_x = dx + (1 if d == 0 else -1) * (double_door_w/2 - 0.025)
        create_cylinder(f"Door_Bay3_Knob_{d}", (knob_x, door_depth_offset + 0.014, 0), 0.008, 0.016, (math.pi/2, 0, 0), m_brass)

    # 3. UNDER-CABINET LIGHTING HOUSING & STRIP (Full Length Wall Light Rail)
    rail_y = -D/2 + 0.05
    rail_z = -H/2 - 0.006
    create_box("Under_Lighting_Housing", (0, rail_y, rail_z), (W - 0.04, 0.03, 0.012), m_int, 0.001)
    create_box("Under_Lighting_LED", (0, rail_y, rail_z - 0.004), (W - 0.08, 0.014, 0.003), m_led, 0.0)

def setup_camera_and_lighting():
    # Target object at cabinet center
    target = bpy.data.objects.new("Target", None)
    bpy.context.scene.collection.objects.link(target)
    target.location = Vector((0.0, 0.0, 0.0))

    # Camera - Three-Quarter Perspective View
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.lens = 42
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Positioned for clear architectural presentation
    cam_obj.location = Vector((2.6, -2.8, 1.25))

    # Track to target
    track = cam_obj.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # Key Light (Warm soft directional light)
    key = bpy.data.lights.new(name="KeyLight", type='AREA')
    key.energy = 400.0
    key.size = 2.5
    key.color = (1.0, 0.95, 0.9)
    key_obj = bpy.data.objects.new("KeyLight", key)
    bpy.context.scene.collection.objects.link(key_obj)
    key_obj.location = Vector((3.2, -2.2, 2.5))
    
    key_track = key_obj.constraints.new(type='TRACK_TO')
    key_track.target = target
    key_track.track_axis = 'TRACK_NEGATIVE_Z'
    key_track.up_axis = 'UP_Y'

    # Fill Light (Cool ambient soft fill)
    fill = bpy.data.lights.new(name="FillLight", type='AREA')
    fill.energy = 150.0
    fill.size = 3.5
    fill.color = (0.85, 0.9, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill)
    bpy.context.scene.collection.objects.link(fill_obj)
    fill_obj.location = Vector((-2.8, -2.0, 1.2))
    
    fill_track = fill_obj.constraints.new(type='TRACK_TO')
    fill_track.target = target
    fill_track.track_axis = 'TRACK_NEGATIVE_Z'
    fill_track.up_axis = 'UP_Y'

    # Rim / Top Highlight Light
    rim = bpy.data.lights.new(name="RimLight", type='AREA')
    rim.energy = 250.0
    rim.size = 2.0
    rim.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim)
    bpy.context.scene.collection.objects.link(rim_obj)
    rim_obj.location = Vector((0.5, 1.8, 2.2))
    
    rim_track = rim_obj.constraints.new(type='TRACK_TO')
    rim_track.target = target
    rim_track.track_axis = 'TRACK_NEGATIVE_Z'
    rim_track.up_axis = 'UP_Y'

def main():
    clear_scene()
    build_cabinet()
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
