import math
import bmesh
import bpy
from mathutils import Vector

def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def scale_mesh(obj, scale_tuple):
    """Scale object mesh vertices directly to keep object scale clean."""
    sx, sy, sz = scale_tuple
    for v in obj.data.vertices:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    obj.data.update()

def set_bsdf_input(bsdf, name, value):
    """Safely set a BSDF node input value if present."""
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value

def create_screen_material(name="Mat_Display_Screen"):
    """Procedural gray cloud-textured display panel material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_texcoord = nodes.new(type='ShaderNodeTexCoord')
    
    node_out.location = (400, 0)
    node_bsdf.location = (100, 0)
    node_ramp.location = (-150, 0)
    node_noise.location = (-400, 0)
    node_texcoord.location = (-650, 0)
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 10.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 4.0
    if 'Roughness' in node_noise.inputs:
        node_noise.inputs['Roughness'].default_value = 0.5
    
    node_ramp.color_ramp.elements[0].position = 0.20
    node_ramp.color_ramp.elements[0].color = (0.16, 0.18, 0.22, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.80
    node_ramp.color_ramp.elements[1].color = (0.42, 0.45, 0.50, 1.0)
    
    set_bsdf_input(node_bsdf, 'Roughness', 0.30)
    set_bsdf_input(node_bsdf, 'Metallic', 0.0)
    
    links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def create_bezel_material(name="Mat_Tan_Silver_Bezel"):
    """Light tan-and-silver metallic bezel material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_texcoord = nodes.new(type='ShaderNodeTexCoord')
    
    node_out.location = (400, 0)
    node_bsdf.location = (100, 0)
    node_ramp.location = (-150, 0)
    node_noise.location = (-400, 0)
    node_texcoord.location = (-650, 0)
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 22.0
        
    node_ramp.color_ramp.elements[0].position = 0.35
    node_ramp.color_ramp.elements[0].color = (0.78, 0.74, 0.67, 1.0) # Light tan
    node_ramp.color_ramp.elements[1].position = 0.68
    node_ramp.color_ramp.elements[1].color = (0.86, 0.88, 0.90, 1.0) # Silver metallic
    
    set_bsdf_input(node_bsdf, 'Metallic', 0.85)
    set_bsdf_input(node_bsdf, 'Roughness', 0.22)
    
    links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def create_dark_material(name="Mat_Dark_Matte"):
    """Dark charcoal matte material for stand base and back housing."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (0.06, 0.06, 0.07, 1.0))
        set_bsdf_input(bsdf, 'Metallic', 0.15)
        set_bsdf_input(bsdf, 'Roughness', 0.45)
    return mat

def create_silver_material(name="Mat_Silver_Metal"):
    """Satin silver metallic material for stand arm and accents."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (0.78, 0.80, 0.83, 1.0))
        set_bsdf_input(bsdf, 'Metallic', 0.95)
        set_bsdf_input(bsdf, 'Roughness', 0.20)
    return mat

def create_led_material(name="Mat_Status_LED"):
    """Cyan glowing status LED material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, 'Base Color', (0.0, 0.75, 1.0, 1.0))
        set_bsdf_input(bsdf, 'Emission Color', (0.0, 0.75, 1.0, 1.0))
        set_bsdf_input(bsdf, 'Emission Strength', 5.0)
    return mat

def create_primitive_box(name, location, scale_tuple, material=None, parent=None):
    """Helper to create and scale a primitive cube object."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    scale_mesh(obj, scale_tuple)
    if material:
        obj.data.materials.append(material)
    if parent:
        obj.parent = parent
    return obj

def build_base_stand(mat_dark, mat_silver):
    """Construct wide rectangular dark base stand with feet and silver accent collar."""
    w_base, d_base, h_base = 0.26, 0.18, 0.012
    z_center = h_base / 2.0
    
    obj_base = create_primitive_box("Monitor_Base_Stand", (0, 0, z_center), (w_base, d_base, h_base), mat_dark)
    
    mod = obj_base.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.004
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)
    
    feet_positions = [
        (-w_base * 0.42, -d_base * 0.40, -0.0015),
        ( w_base * 0.42, -d_base * 0.40, -0.0015),
        (-w_base * 0.42,  d_base * 0.40, -0.0015),
        ( w_base * 0.42,  d_base * 0.40, -0.0015),
    ]
    for i, pos in enumerate(feet_positions):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=0.008, depth=0.003, location=pos
        )
        foot = bpy.context.active_object
        foot.name = f"Rubber_Foot_{i+1}"
        foot.data.materials.append(mat_dark)
        foot.parent = obj_base

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24, radius=0.024, depth=0.004,
        location=(0, 0.03, z_center + h_base / 2.0 + 0.001)
    )
    collar = bpy.context.active_object
    collar.name = "Arm_Attachment_Collar"
    collar.data.materials.append(mat_silver)
    collar.parent = obj_base

    return obj_base

def build_pedestal_arm(mat_silver, mat_dark):
    """Construct slim central pedestal arm with smooth tapered lofting and details."""
    bm = bmesh.new()
    
    p1 = Vector((0, 0.030, 0.012))
    p2 = Vector((0, 0.045, 0.370))
    steps = 18
    w_bottom, d_bottom = 0.036, 0.028
    w_top, d_top = 0.028, 0.020
    
    rings = []
    num_ring = 16
    for i in range(steps + 1):
        t = i / steps
        pos = p1.lerp(p2, t)
        w = w_bottom + (w_top - w_bottom) * t
        d = d_bottom + (d_top - d_bottom) * t
        
        current_ring = []
        for r in range(num_ring):
            angle = 2 * math.pi * r / num_ring
            rx = math.cos(angle)
            ry = math.sin(angle)
            x = (abs(rx)**0.65) * math.copysign(1, rx) * (w / 2.0)
            y = (abs(ry)**0.65) * math.copysign(1, ry) * (d / 2.0)
            v = bm.verts.new((pos.x + x, pos.y + y, pos.z))
            current_ring.append(v)
        rings.append(current_ring)
        
    for i in range(steps):
        r1 = rings[i]
        r2 = rings[i+1]
        for r in range(num_ring):
            r_next = (r + 1) % num_ring
            bm.faces.new([r1[r], r1[r_next], r2[r_next], r2[r]])
            
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Arm_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_arm = bpy.data.objects.new("Monitor_Arm", mesh)
    bpy.context.collection.objects.link(obj_arm)
    obj_arm.data.materials.append(mat_silver)
    
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.012, minor_radius=0.0025,
        location=(0, 0.036, 0.140)
    )
    grommet = bpy.context.active_object
    grommet.name = "Cable_Grommet"
    grommet.rotation_euler = (math.radians(90), 0, 0)
    grommet.data.materials.append(mat_dark)
    grommet.parent = obj_arm
    
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=20, radius=0.015, depth=0.046,
        location=(0, 0.045, 0.370)
    )
    hinge = bpy.context.active_object
    hinge.name = "Tilt_Hinge_Joint"
    hinge.rotation_euler = (0, math.radians(90), 0)
    hinge.data.materials.append(mat_silver)
    hinge.parent = obj_arm
    
    create_primitive_box("VESA_Neck_Bracket", (0, 0.030, 0.370), (0.042, 0.024, 0.042), mat_dark, obj_arm)
    
    return obj_arm

def build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led):
    """Construct complete display head (bezel frame, screen surface, rear housing)."""
    head_center = Vector((0, 0, 0.380))
    w_bezel, h_bezel, d_bezel = 0.540, 0.320, 0.016
    
    # Outer Metallic Bezel Frame
    obj_bezel = create_primitive_box("Monitor_Bezel", head_center, (w_bezel, d_bezel, h_bezel), mat_bezel)
    mod_bezel = obj_bezel.modifiers.new(name="Bevel", type='BEVEL')
    mod_bezel.width = 0.003
    mod_bezel.segments = 3
    mod_bezel.limit_method = 'ANGLE'
    mod_bezel.angle_limit = math.radians(35)
    
    # Screen Display Panel Surface (recessed into bezel front)
    w_screen, h_screen, d_screen = 0.526, 0.294, 0.002
    screen_pos = head_center + Vector((0, -d_bezel/2.0 + d_screen/2.0 - 0.001, 0.008))
    obj_screen = create_primitive_box("Monitor_Screen_Panel", screen_pos, (w_screen, d_screen, h_screen), mat_screen, obj_bezel)
    
    # Chin Bar Accent at bottom of bezel
    chin_pos = head_center + Vector((0, -0.001, -h_bezel/2.0 + 0.010))
    create_primitive_box("Bezel_Chin_Bar", chin_pos, (w_bezel, d_bezel + 0.001, 0.020), mat_bezel, obj_bezel)
    
    # Logo Badge on Chin
    logo_pos = head_center + Vector((0, -d_bezel/2.0 - 0.001, -h_bezel/2.0 + 0.010))
    create_primitive_box("Brand_Logo_Badge", logo_pos, (0.026, 0.001, 0.004), mat_silver, obj_bezel)
    
    # Power Status LED
    led_pos = head_center + Vector((0.245, -d_bezel/2.0 - 0.001, -h_bezel/2.0 + 0.010))
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12, radius=0.0015, depth=0.002, location=led_pos
    )
    led_obj = bpy.context.active_object
    led_obj.name = "Status_LED"
    led_obj.rotation_euler = (math.radians(90), 0, 0)
    led_obj.data.materials.append(mat_led)
    led_obj.parent = obj_bezel
    
    # Rear Curved Housing Block
    w_back, h_back, d_back = 0.440, 0.260, 0.032
    back_pos = head_center + Vector((0, d_bezel/2.0 + d_back/2.0 - 0.002, 0.0))
    obj_back = create_primitive_box("Monitor_Rear_Housing", back_pos, (w_back, d_back, h_back), mat_dark, obj_bezel)
    
    mod_back = obj_back.modifiers.new(name="Bevel", type='BEVEL')
    mod_back.width = 0.014
    mod_back.segments = 4
    mod_back.limit_method = 'ANGLE'
    mod_back.angle_limit = math.radians(35)
    
    # VESA Mount Plate & Screws
    vesa_pos = back_pos + Vector((0, d_back/2.0 + 0.0015, 0))
    vesa_plate = create_primitive_box("VESA_Mount_Plate", vesa_pos, (0.115, 0.003, 0.115), mat_dark, obj_back)
    
    vesa_offsets = [(-0.045, -0.045), (0.045, -0.045), (0.045, 0.045), (-0.045, 0.045)]
    for i, (vx, vz) in enumerate(vesa_offsets):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12, radius=0.004, depth=0.005,
            location=vesa_pos + Vector((vx, 0.002, vz))
        )
        bolt = bpy.context.active_object
        bolt.name = f"VESA_Screw_{i+1}"
        bolt.rotation_euler = (math.radians(90), 0, 0)
        bolt.data.materials.append(mat_silver)
        bolt.parent = vesa_plate

    # Heat Dissipation Ventilation Slats on Top Rear
    vent_start_z = back_pos.z + h_back/2.0 - 0.025
    for i in range(10):
        vz = vent_start_z - i * 0.006
        v_pos = back_pos + Vector((0, d_back/2.0 + 0.001, vz - back_pos.z))
        slat = create_primitive_box(f"Cooling_Vent_{i+1}", v_pos, (0.20, 0.002, 0.002), mat_dark, obj_back)
        slat.rotation_euler = (math.radians(-12), 0, 0)

    # I/O Connection Port Recess Bay
    port_bay_pos = back_pos + Vector((0, d_back/2.0 - 0.002, -0.090))
    port_bay = create_primitive_box("IO_Port_Bay", port_bay_pos, (0.140, 0.010, 0.020), mat_dark, obj_back)
    
    ports = [
        ("Port_HDMI_1", -0.045, (0.008, 0.003, 0.004), mat_silver),
        ("Port_HDMI_2", -0.025, (0.008, 0.003, 0.004), mat_silver),
        ("Port_DisplayPort", -0.005, (0.009, 0.003, 0.004), mat_silver),
        ("Port_USB_Hub", 0.020, (0.010, 0.004, 0.005), mat_silver),
        ("Port_AC_Power", 0.045, (0.012, 0.005, 0.008), mat_dark),
    ]
    for p_name, px, p_scale, p_mat in ports:
        p_pos = port_bay_pos + Vector((px, 0.003, 0))
        create_primitive_box(p_name, p_pos, p_scale, p_mat, port_bay)

    # Rear OSD Control Stick Knob
    osd_pos = back_pos + Vector((0.170, d_back/2.0, -0.070))
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=16, radius=0.006, depth=0.008, location=osd_pos
    )
    joystick = bpy.context.active_object
    joystick.name = "OSD_Joystick"
    joystick.rotation_euler = (math.radians(90), 0, 0)
    joystick.data.materials.append(mat_dark)
    joystick.parent = obj_back

    return obj_bezel

def generate_flat_panel_monitor():
    """Build complete 3D flat-panel computer monitor procedural assembly."""
    clear_scene()
    
    mat_screen = create_screen_material()
    mat_bezel = create_bezel_material()
    mat_dark = create_dark_material()
    mat_silver = create_silver_material()
    mat_led = create_led_material()
    
    base_obj = build_base_stand(mat_dark, mat_silver)
    arm_obj = build_pedestal_arm(mat_silver, mat_dark)
    head_obj = build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led)
    
    root_obj = bpy.data.objects.new("Computer_Monitor_Assembly", None)
    bpy.context.collection.objects.link(root_obj)
    
    base_obj.parent = root_obj
    arm_obj.parent = root_obj
    head_obj.parent = root_obj
    
    # Orient slightly to present a clean three-quarter view while keeping centered
    root_obj.rotation_euler = (math.radians(0), math.radians(0), math.radians(-22))

generate_flat_panel_monitor()
