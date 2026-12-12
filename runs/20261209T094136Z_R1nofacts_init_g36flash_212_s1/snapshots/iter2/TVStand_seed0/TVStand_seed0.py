import math
import bpy

# Reset scene to clean state
bpy.ops.wm.read_factory_settings(use_empty=True)

# --- Material Definitions ---

def create_pale_wood_material():
    mat = bpy.data.materials.new(name="PalePeachBlondWood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Base parameters for pale peach-blond wood finish
    bsdf.inputs['Base Color'].default_value = (0.88, 0.68, 0.54, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.32
    
    # Procedural wood grain pattern
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.5, 12.0, 1.5)
    
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 18.0
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.5
    noise.inputs['Distortion'].default_value = 0.4
    
    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.35
    color_ramp.color_ramp.elements[0].color = (0.92, 0.74, 0.60, 1.0) # Light peach-blond
    color_ramp.color_ramp.elements[1].position = 0.65
    color_ramp.color_ramp.elements[1].color = (0.82, 0.61, 0.47, 1.0) # Warm peach-grain
    
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    return mat

def create_dark_accent_material():
    mat = bpy.data.materials.new(name="DarkRubberAccent")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.08, 0.08, 0.09, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.6
    
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

wood_mat = create_pale_wood_material()
dark_mat = create_dark_accent_material()

# --- Object Helper Functions ---

def create_box(name, size, location, rotation=(0, 0, 0), bevel_radius=0.003, mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    
    obj.location = location
    obj.rotation_euler = rotation
    
    if mat:
        obj.data.materials.append(mat)
        
    if bevel_radius > 0:
        bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel.width = bevel_radius
        bevel.segments = 3
        bevel.limit_method = 'ANGLE'
        bevel.angle_limit = math.radians(40)
        
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    return obj

def create_leg(name, top_pos, tilt_x_deg, tilt_y_deg, length=0.14, r_top=0.022, r_bot=0.013, wood_m=None, dark_m=None):
    foot_h = 0.008
    cone_h = length - foot_h
    
    # Create cone for main leg body
    bpy.ops.mesh.primitive_cone_add(
        radius1=r_bot, 
        radius2=r_top, 
        depth=cone_h, 
        location=(0, 0, 0),
        vertices=32
    )
    leg = bpy.context.active_object
    leg.name = name
    
    # Shift vertices so top face center sits at Z = 0 local space
    for v in leg.data.vertices:
        v.co.z -= cone_h / 2.0
        
    if wood_m:
        leg.data.materials.append(wood_m)
        
    # Foot pad at bottom (Z from -cone_h to -length)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r_bot * 1.05,
        depth=foot_h,
        location=(0, 0, -cone_h - foot_h / 2.0),
        vertices=32
    )
    foot = bpy.context.active_object
    foot.name = name + "_Foot"
    if dark_m:
        foot.data.materials.append(dark_m)
        
    # Join foot into leg
    bpy.ops.object.select_all(action='DESELECT')
    leg.select_set(True)
    foot.select_set(True)
    bpy.context.view_layer.objects.active = leg
    bpy.ops.object.join()
    
    for p in leg.data.polygons:
        p.use_smooth = True
        
    # Apply rotation around top origin (0, 0, 0)
    leg.rotation_euler = (math.radians(tilt_x_deg), math.radians(tilt_y_deg), 0)
    
    # Adjust position so tilted top rim stays at or below bottom panel's underside
    tilt_rad = max(abs(math.radians(tilt_x_deg)), abs(math.radians(tilt_y_deg)))
    z_offset = r_top * math.sin(tilt_rad)
    
    adj_pos = (top_pos[0], top_pos[1], top_pos[2] - z_offset)
    leg.location = adj_pos
    return leg

# --- Dimensions ---
W = 2.2         # Total width
D = 0.42        # Total depth
H = 0.34        # Main box height
L_H = 0.14      # Leg height
T_outer = 0.024 # Frame panel thickness
T_inner = 0.018 # Divider thickness
Back_T = 0.008  # Back panel thickness
Back_inset = 0.015

Z_bottom = L_H
Z_top = L_H + H
Z_center = L_H + H / 2.0

created_objects = []

# 1. Main Outer Box Panels
top_panel = create_box("TopPanel", (W, D, T_outer), (0, 0, Z_top - T_outer/2.0), mat=wood_mat)
bottom_panel = create_box("BottomPanel", (W, D, T_outer), (0, 0, Z_bottom + T_outer/2.0), mat=wood_mat)
left_panel = create_box("LeftPanel", (T_outer, D, H - 2*T_outer), (-W/2.0 + T_outer/2.0, 0, Z_center), mat=wood_mat)
right_panel = create_box("RightPanel", (T_outer, D, H - 2*T_outer), (W/2.0 - T_outer/2.0, 0, Z_center), mat=wood_mat)

created_objects.extend([top_panel, bottom_panel, left_panel, right_panel])

# 2. Vertical Partitions (4 Open Compartments)
interior_width = W - 2 * T_outer
div_count = 3
div_spacing = (interior_width - div_count * T_inner) / 4.0
div_depth = D - Back_inset - Back_T - 0.005

div_x_positions = []
bay_center_x_positions = []

curr_x = -interior_width / 2.0
for i in range(4):
    bay_center_x = curr_x + div_spacing / 2.0
    bay_center_x_positions.append(bay_center_x)
    curr_x += div_spacing
    if i < 3:
        div_x = curr_x + T_inner / 2.0
        div_x_positions.append(div_x)
        partition = create_box(
            f"Partition_{i+1}", 
            (T_inner, div_depth, H - 2*T_outer), 
            (div_x, (Back_inset + Back_T)/2.0, Z_center), 
            bevel_radius=0.002, 
            mat=wood_mat
        )
        created_objects.append(partition)
        curr_x += T_inner

# 3. Back Panel with Cable Pass-through Holes
back_y = -D/2.0 + Back_inset + Back_T/2.0
back_panel = create_box(
    "BackPanel", 
    (interior_width, Back_T, H - 2*T_outer), 
    (0, back_y, Z_center), 
    bevel_radius=0.001, 
    mat=wood_mat
)

cutters = []
hole_radius = 0.032
for i, hx in enumerate(bay_center_x_positions):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=hole_radius,
        depth=Back_T * 4.0,
        location=(hx, back_y, Z_center),
        rotation=(math.radians(90), 0, 0),
        vertices=32
    )
    cutter = bpy.context.active_object
    cutters.append(cutter)
    
    mod = back_panel.modifiers.new(name=f"Hole_{i}", type='BOOLEAN')
    mod.object = cutter
    mod.operation = 'DIFFERENCE'

bpy.context.view_layer.objects.active = back_panel
for mod in list(back_panel.modifiers):
    bpy.ops.object.modifier_apply(modifier=mod.name)

for cutter in cutters:
    bpy.data.objects.remove(cutter, do_unlink=True)

created_objects.append(back_panel)

# 4. Cable Pass-Through Grommets
for i, hx in enumerate(bay_center_x_positions):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=hole_radius,
        minor_radius=0.003,
        location=(hx, back_y, Z_center),
        rotation=(math.radians(90), 0, 0),
        major_segments=32,
        minor_segments=12
    )
    grommet = bpy.context.active_object
    grommet.name = f"Grommet_{i+1}"
    for p in grommet.data.polygons:
        p.use_smooth = True
    grommet.data.materials.append(dark_mat)
    created_objects.append(grommet)

# 5. Base & Angled Tapered Legs (Attached flush under bottom panel)
leg_x_off = W/2.0 - 0.14
leg_y_off = D/2.0 - 0.09
top_leg_z = Z_bottom

leg_configs = [
    ("Leg_FL", (-leg_x_off,  leg_y_off, top_leg_z),  6.0, -6.0),
    ("Leg_FR", ( leg_x_off,  leg_y_off, top_leg_z),  6.0,  6.0),
    ("Leg_BL", (-leg_x_off, -leg_y_off, top_leg_z), -6.0, -6.0),
    ("Leg_BR", ( leg_x_off, -leg_y_off, top_leg_z), -6.0,  6.0),
]

for name, pos, rx, ry in leg_configs:
    leg_obj = create_leg(name, pos, rx, ry, length=L_H, wood_m=wood_mat, dark_m=dark_mat)
    created_objects.append(leg_obj)

# Central structural support leg
center_leg = create_leg("Leg_Center", (0, 0, top_leg_z), 0.0, 0.0, length=L_H, r_top=0.018, r_bot=0.016, wood_m=wood_mat, dark_m=dark_mat)
created_objects.append(center_leg)

# --- Final Assembly & Cleanup ---

# Apply all modifiers on all objects
for obj in created_objects:
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

# Select all objects and join into a single final mesh object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

tv_stand = bpy.context.active_object
tv_stand.name = "TV_Stand"

# Align origin to exact bottom center (Z = 0)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
min_z = min((tv_stand.matrix_world @ v.co).z for v in tv_stand.data.vertices)
tv_stand.location.z -= min_z
bpy.ops.object.transform_apply(location=True)