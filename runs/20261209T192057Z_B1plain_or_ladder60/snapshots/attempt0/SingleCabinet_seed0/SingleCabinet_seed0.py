import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def create_block(name, location, size, material=None, bevel_radius=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if material:
        obj.data.materials.append(material)
    if bevel_radius > 0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_radius
        mod.segments = 2
    return obj

def create_fielded_panel(name, location, width, height, thickness, margin=0.025, raise_dist=0.005, material=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (width, thickness, height)
    bpy.ops.object.transform_apply(scale=True)
    
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    front_face = max(bm.faces, key=lambda f: f.calc_center_median().y)
    
    res = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=margin, depth=0)
    inner_faces = res['faces']
    if inner_faces:
        bmesh.ops.translate(bm, vec=(0, raise_dist, 0), verts=list(set(v for f in inner_faces for v in f.verts)))
        
    bm.to_mesh(obj.data)
    bm.free()
    
    if material:
        obj.data.materials.append(material)
        
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.0015
    mod.segments = 2
    
    return obj

def build_cabinet():
    clear_scene()
    
    # Materials (Uniform Dark Wood-Toned Appearance with Brass Accents)
    wood_mat = create_material("DarkWood", (0.045, 0.022, 0.012, 1.0), roughness=0.35, metallic=0.0)
    int_wood_mat = create_material("InteriorWood", (0.035, 0.018, 0.009, 1.0), roughness=0.5, metallic=0.0)
    metal_mat = create_material("BrassHardware", (0.6, 0.45, 0.2, 1.0), roughness=0.25, metallic=0.9)
    dark_metal_mat = create_material("DarkMetal", (0.05, 0.05, 0.05, 1.0), roughness=0.6, metallic=0.8)
    
    # Parent Root Empty
    root = bpy.data.objects.new("Cabinet_Root", None)
    bpy.context.scene.collection.objects.link(root)
    
    # --- 1. BASE PLINTH & FEET ---
    p_top = create_block("Plinth_Top", (0, 0, 0.095), (0.50, 0.37, 0.01), wood_mat, bevel_radius=0.003)
    p_top.parent = root
    
    foot_size = (0.05, 0.05, 0.09)
    feet_locs = [
        (-0.215, 0.15, 0.045),
        (0.215, 0.15, 0.045),
        (-0.215, -0.15, 0.045),
        (0.215, -0.15, 0.045)
    ]
    for i, loc in enumerate(feet_locs):
        foot = create_block(f"Foot_{i}", loc, foot_size, wood_mat, bevel_radius=0.002)
        foot.parent = root
        
    apron_front = create_block("Apron_Front", (0, 0.15, 0.065), (0.38, 0.02, 0.05), wood_mat, bevel_radius=0.002)
    apron_front.parent = root
    apron_back = create_block("Apron_Back", (0, -0.15, 0.065), (0.38, 0.02, 0.05), wood_mat, bevel_radius=0.002)
    apron_back.parent = root
    apron_left = create_block("Apron_Left", (-0.215, 0, 0.065), (0.02, 0.25, 0.05), wood_mat, bevel_radius=0.002)
    apron_left.parent = root
    apron_right = create_block("Apron_Right", (0.215, 0, 0.065), (0.02, 0.25, 0.05), wood_mat, bevel_radius=0.002)
    apron_right.parent = root
    
    # --- 2. CABINET CARCASS (BODY) ---
    c_height = 1.60
    c_z_center = 0.10 + c_height / 2.0  # 0.90
    
    side_left = create_block("Carcass_Side_L", (-0.23, 0, c_z_center), (0.02, 0.35, c_height), wood_mat, bevel_radius=0.002)
    side_left.parent = root
    side_right = create_block("Carcass_Side_R", (0.23, 0, c_z_center), (0.02, 0.35, c_height), wood_mat, bevel_radius=0.002)
    side_right.parent = root
    
    carcass_bottom = create_block("Carcass_Bottom", (0, 0, 0.11), (0.44, 0.35, 0.02), int_wood_mat, bevel_radius=0.001)
    carcass_bottom.parent = root
    carcass_top = create_block("Carcass_Top", (0, 0, 1.69), (0.44, 0.35, 0.02), int_wood_mat, bevel_radius=0.001)
    carcass_top.parent = root
    
    back_panel = create_block("Carcass_Back", (0, -0.17, c_z_center), (0.44, 0.01, c_height - 0.04), int_wood_mat)
    back_panel.parent = root
    
    shelf_z_positions = [0.50, 0.90, 1.30]
    for i, sz in enumerate(shelf_z_positions):
        shelf = create_block(f"Shelf_{i+1}", (0, 0.005, sz), (0.438, 0.32, 0.018), int_wood_mat, bevel_radius=0.001)
        shelf.parent = root
        
    # --- 3. CROWN MOULDING (TOP HEADER) ---
    m1 = create_block("Crown_Tier_1", (0, 0, 1.708), (0.49, 0.365, 0.016), wood_mat, bevel_radius=0.002)
    m1.parent = root
    m2 = create_block("Crown_Tier_2", (0, 0, 1.730), (0.52, 0.385, 0.028), wood_mat, bevel_radius=0.004)
    m2.parent = root
    m3 = create_block("Crown_Tier_3", (0, 0, 1.758), (0.54, 0.405, 0.028), wood_mat, bevel_radius=0.004)
    m3.parent = root
    m4 = create_block("Crown_Top_Cap", (0, 0, 1.782), (0.55, 0.415, 0.020), wood_mat, bevel_radius=0.002)
    m4.parent = root

    # --- 4. DOOR ASSEMBLY ---
    door_y = 0.185
    door_thick = 0.022
    door_z_min = 0.12
    door_z_max = 1.68
    door_height = door_z_max - door_z_min
    door_z_center = door_z_min + door_height / 2.0
    stile_w = 0.05
    
    left_stile = create_block("Door_Stile_L", (-0.2175 + stile_w/2, door_y, door_z_center), (stile_w, door_thick, door_height), wood_mat, bevel_radius=0.002)
    left_stile.parent = root
    right_stile = create_block("Door_Stile_R", (0.2175 - stile_w/2, door_y, door_z_center), (stile_w, door_thick, door_height), wood_mat, bevel_radius=0.002)
    right_stile.parent = root
    
    rail_inner_w = 0.435 - 2 * stile_w
    bottom_rail = create_block("Door_Rail_Bottom", (0, door_y, door_z_min + 0.04), (rail_inner_w, door_thick, 0.08), wood_mat, bevel_radius=0.002)
    bottom_rail.parent = root
    top_rail = create_block("Door_Rail_Top", (0, door_y, door_z_max - 0.04), (rail_inner_w, door_thick, 0.08), wood_mat, bevel_radius=0.002)
    top_rail.parent = root
    mid_rail = create_block("Door_Rail_Middle", (0, door_y, 0.82), (rail_inner_w, door_thick, 0.06), wood_mat, bevel_radius=0.002)
    mid_rail.parent = root
    
    lower_panel_h = 0.82 - 0.03 - (door_z_min + 0.08)
    lower_panel_z = (door_z_min + 0.08) + lower_panel_h / 2.0
    panel_lower = create_fielded_panel("Door_Panel_Lower", (0, door_y - 0.002, lower_panel_z), rail_inner_w + 0.01, lower_panel_h + 0.01, 0.014, margin=0.025, raise_dist=0.005, material=wood_mat)
    panel_lower.parent = root
    
    upper_panel_h = (door_z_max - 0.08) - (0.82 + 0.03)
    upper_panel_z = (0.82 + 0.03) + upper_panel_h / 2.0
    panel_upper = create_fielded_panel("Door_Panel_Upper", (0, door_y - 0.002, upper_panel_z), rail_inner_w + 0.01, upper_panel_h + 0.01, 0.014, margin=0.025, raise_dist=0.005, material=wood_mat)
    panel_upper.parent = root
    
    # --- 5. HARDWARE (HANDLE & HINGES) ---
    bp_x = 0.17
    bp_z = 0.88
    bp_y = door_y + door_thick/2 + 0.0015
    backplate = create_block("Handle_Backplate", (bp_x, bp_y, bp_z), (0.022, 0.003, 0.09), metal_mat, bevel_radius=0.001)
    backplate.parent = root
    
    keyhole = create_block("Keyhole", (bp_x, bp_y + 0.001, bp_z - 0.02), (0.004, 0.002, 0.012), dark_metal_mat)
    keyhole.parent = root
    
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.016, location=(bp_x, bp_y + 0.008, bp_z + 0.015), rotation=(math.radians(90), 0, 0))
    stem = bpy.context.active_object
    stem.name = "Handle_Stem"
    stem.data.materials.append(metal_mat)
    stem.data.polygons.foreach_set('use_smooth', [True]*len(stem.data.polygons))
    stem.parent = root
    
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.013, location=(bp_x, bp_y + 0.018, bp_z + 0.015))
    knob = bpy.context.active_object
    knob.name = "Handle_Knob"
    knob.scale = (1.0, 0.7, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    knob.data.materials.append(metal_mat)
    knob.data.polygons.foreach_set('use_smooth', [True]*len(knob.data.polygons))
    knob.parent = root
    
    hinge_z_pos = [0.30, 0.90, 1.50]
    for i, hz in enumerate(hinge_z_pos):
        hinge_x = -0.218
        hinge_y = door_y
        
        bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.04, location=(hinge_x, hinge_y, hz), rotation=(0, 0, 0))
        pin = bpy.context.active_object
        pin.name = f"Hinge_Pin_{i}"
        pin.data.materials.append(metal_mat)
        pin.data.polygons.foreach_set('use_smooth', [True]*len(pin.data.polygons))
        pin.parent = root
        
        leaf = create_block(f"Hinge_Leaf_{i}", (hinge_x + 0.004, hinge_y - 0.005, hz), (0.012, 0.012, 0.035), metal_mat)
        leaf.parent = root

build_cabinet()
