import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    # 1. Dark Brown Body Material (Dark espresso brown finish)
    mat_body = bpy.data.materials.new(name="Mat_DarkBrown_Body")
    bsdf = mat_body.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.045, 0.026, 0.018, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.28
        bsdf.inputs['Metallic'].default_value = 0.05
        
    # 2. Smooth Dark Glass Top Material (Highly reflective glossy dark glass)
    mat_glass_top = bpy.data.materials.new(name="Mat_DarkGlass_Top")
    bsdf_gt = mat_glass_top.node_tree.nodes.get("Principled BSDF")
    if bsdf_gt:
        bsdf_gt.inputs['Base Color'].default_value = (0.012, 0.012, 0.015, 1.0)
        bsdf_gt.inputs['Roughness'].default_value = 0.03
        bsdf_gt.inputs['Metallic'].default_value = 0.1
        
    # 3. Tinted Door Glass Material
    mat_glass_door = bpy.data.materials.new(name="Mat_TintedGlass_Door")
    bsdf_gd = mat_glass_door.node_tree.nodes.get("Principled BSDF")
    if bsdf_gd:
        bsdf_gd.inputs['Base Color'].default_value = (0.02, 0.03, 0.035, 1.0)
        bsdf_gd.inputs['Roughness'].default_value = 0.05
        if 'Transmission Weight' in bsdf_gd.inputs:
            bsdf_gd.inputs['Transmission Weight'].default_value = 0.75
        elif 'Transmission' in bsdf_gd.inputs:
            bsdf_gd.inputs['Transmission'].default_value = 0.75
        if 'IOR' in bsdf_gd.inputs:
            bsdf_gd.inputs['IOR'].default_value = 1.52
            
    # 4. Metallic Chrome Handle & Accent Material
    mat_chrome = bpy.data.materials.new(name="Mat_Metallic_Chrome")
    bsdf_ch = mat_chrome.node_tree.nodes.get("Principled BSDF")
    if bsdf_ch:
        bsdf_ch.inputs['Base Color'].default_value = (0.85, 0.85, 0.88, 1.0)
        bsdf_ch.inputs['Metallic'].default_value = 1.0
        bsdf_ch.inputs['Roughness'].default_value = 0.16
        
    # 5. Black Rubber / Gasket Material
    mat_rubber = bpy.data.materials.new(name="Mat_BlackRubber")
    bsdf_rb = mat_rubber.node_tree.nodes.get("Principled BSDF")
    if bsdf_rb:
        bsdf_rb.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf_rb.inputs['Roughness'].default_value = 0.65

    # 6. Interior White Cabinet Material
    mat_interior = bpy.data.materials.new(name="Mat_Interior_White")
    bsdf_in = mat_interior.node_tree.nodes.get("Principled BSDF")
    if bsdf_in:
        bsdf_in.inputs['Base Color'].default_value = (0.78, 0.80, 0.82, 1.0)
        bsdf_in.inputs['Roughness'].default_value = 0.3
        
    return {
        'body': mat_body,
        'glass_top': mat_glass_top,
        'glass_door': mat_glass_door,
        'chrome': mat_chrome,
        'rubber': mat_rubber,
        'interior': mat_interior
    }

def create_feet(mat_rubber, mat_chrome):
    feet = []
    positions = [
        (-0.19, -0.16),
        ( 0.19, -0.16),
        (-0.19,  0.18),
        ( 0.19,  0.18)
    ]
    for i, (px, py) in enumerate(positions):
        # Rubber base foot
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.02, depth=0.025, vertices=24, location=(px, py, 0.0125)
        )
        foot = bpy.context.active_object
        foot.name = f"Foot_Base_{i}"
        foot.data.materials.append(mat_rubber)
        
        # Upper metal mounting thread collar
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.013, depth=0.01, vertices=20, location=(px, py, 0.03)
        )
        collar = bpy.context.active_object
        collar.name = f"Foot_Collar_{i}"
        collar.data.materials.append(mat_chrome)
        
        feet.extend([foot, collar])
    return feet

def create_cabinet(mat_body, mat_interior):
    mesh = bpy.data.meshes.new("CabinetMesh")
    obj = bpy.data.objects.new("Cabinet", mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.data.materials.append(mat_body)      # Material slot 0
    obj.data.materials.append(mat_interior)  # Material slot 1

    bm = bmesh.new()
    
    # Outer box dimensions
    z_min, z_max = 0.035, 0.505
    y_min, y_max = -0.20, 0.25
    x_min, x_max = -0.24, 0.24
    
    v_out = []
    for z in (z_min, z_max):
        for y in (y_min, y_max):
            for x in (x_min, x_max):
                v_out.append(bm.verts.new((x, y, z)))
    bm.verts.ensure_lookup_table()
    
    # Outer faces (excluding front face at y_min)
    bm.faces.new((v_out[0], v_out[1], v_out[3], v_out[2])) # Bottom
    bm.faces.new((v_out[4], v_out[6], v_out[7], v_out[5])) # Top
    bm.faces.new((v_out[2], v_out[3], v_out[7], v_out[6])) # Back
    bm.faces.new((v_out[0], v_out[2], v_out[6], v_out[4])) # Left
    bm.faces.new((v_out[1], v_out[5], v_out[7], v_out[3])) # Right
    
    # Cavity inner box dimensions
    cx_min, cx_max = -0.20, 0.20
    cy_min, cy_max = -0.198, 0.16
    cz_min, cz_max = 0.075, 0.465
    
    v_in = []
    for z in (cz_min, cz_max):
        for y in (cy_min, cy_max):
            for x in (cx_min, cx_max):
                v_in.append(bm.verts.new((x, y, z)))
    bm.verts.ensure_lookup_table()
    
    # Inner cavity faces (interior material)
    f_back = bm.faces.new((v_in[2], v_in[6], v_in[7], v_in[3]))
    f_left = bm.faces.new((v_in[0], v_in[4], v_in[6], v_in[2]))
    f_right = bm.faces.new((v_in[1], v_in[3], v_in[7], v_in[5]))
    f_top = bm.faces.new((v_in[4], v_in[5], v_in[7], v_in[6]))
    f_bot = bm.faces.new((v_in[0], v_in[1], v_in[3], v_in[2]))
    
    for f in (f_back, f_left, f_right, f_top, f_bot):
        f.material_index = 1
        
    # Front rim connecting outer cabinet front to cavity front
    r_bot = bm.faces.new((v_out[0], v_out[1], v_in[1], v_in[0]))
    r_top = bm.faces.new((v_out[5], v_out[4], v_in[4], v_in[5]))
    r_left = bm.faces.new((v_out[4], v_out[0], v_in[0], v_in[4]))
    r_right = bm.faces.new((v_out[1], v_out[5], v_in[5], v_in[1]))
    
    for f in (r_bot, r_top, r_left, r_right):
        f.material_index = 0
        
    bm.to_mesh(mesh)
    bm.free()
    
    # Bevel outer cabinet edges
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.008
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)
    
    return obj

def create_glass_top(mat_glass_top):
    bpy.ops.mesh.primitive_cube_add(location=(0, 0.025, 0.511))
    glass = bpy.context.active_object
    glass.name = "Glass_Top_Surface"
    glass.scale = (0.242, 0.227, 0.006)
    
    bpy.context.view_layer.objects.active = glass
    glass.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    glass.select_set(False)
    
    glass.data.materials.append(mat_glass_top)
    
    bev = glass.modifiers.new(name="GlassBevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 3
    
    return glass

def create_door(mat_body, mat_glass_door, mat_rubber):
    objs = []
    
    # 1. Main Door Outer Frame
    bpy.ops.mesh.primitive_cube_add(location=(0, -0.218, 0.27))
    door = bpy.context.active_object
    door.name = "Door_Frame"
    door.scale = (0.238, 0.016, 0.233)
    
    bpy.context.view_layer.objects.active = door
    door.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    door.select_set(False)
    
    door.data.materials.append(mat_body)
    
    bev = door.modifiers.new(name="DoorBevel", type='BEVEL')
    bev.width = 0.006
    bev.segments = 3
    objs.append(door)
    
    # 2. Inset Tinted Glass Window Pane
    bpy.ops.mesh.primitive_cube_add(location=(0, -0.234, 0.27))
    glass_pane = bpy.context.active_object
    glass_pane.name = "Door_Glass_Pane"
    glass_pane.scale = (0.185, 0.002, 0.185)
    
    bpy.context.view_layer.objects.active = glass_pane
    glass_pane.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    glass_pane.select_set(False)
    
    glass_pane.data.materials.append(mat_glass_door)
    
    bev_g = glass_pane.modifiers.new(name="PaneBevel", type='BEVEL')
    bev_g.width = 0.002
    bev_g.segments = 2
    objs.append(glass_pane)
    
    # 3. Magnetic Rubber Gasket Behind Door
    bpy.ops.mesh.primitive_cube_add(location=(0, -0.200, 0.27))
    gasket = bpy.context.active_object
    gasket.name = "Door_Gasket"
    gasket.scale = (0.215, 0.005, 0.215)
    
    bpy.context.view_layer.objects.active = gasket
    gasket.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    gasket.select_set(False)
    
    gasket.data.materials.append(mat_rubber)
    objs.append(gasket)
    
    return objs

def create_handle(mat_chrome):
    objs = []
    hx = 0.205
    hy = -0.252
    z_min, z_max = 0.16, 0.38
    h_len = z_max - z_min
    z_center = (z_min + z_max) / 2.0
    
    # Vertical Metallic Handle Bar on Right Side
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.009, depth=h_len, vertices=24, location=(hx, hy, z_center)
    )
    bar = bpy.context.active_object
    bar.name = "DoorHandle_Bar"
    bar.data.materials.append(mat_chrome)
    
    bev = bar.modifiers.new(name="BarBevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 3
    objs.append(bar)
    
    # Standoff Mount Posts attaching handle to right door surface
    for z_pos in (0.19, 0.35):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=0.022, vertices=20, location=(hx, -0.240, z_pos)
        )
        post = bpy.context.active_object
        post.rotation_euler = (math.radians(90), 0, 0)
        post.name = f"HandleMount_{z_pos}"
        post.data.materials.append(mat_chrome)
        objs.append(post)
        
    return objs

def create_hinges(mat_chrome):
    objs = []
    for z_loc in (0.033, 0.507):
        bpy.ops.mesh.primitive_cube_add(location=(0.21, -0.215, z_loc))
        hinge = bpy.context.active_object
        hinge.name = f"DoorHinge_{z_loc}"
        hinge.scale = (0.016, 0.018, 0.005)
        
        bpy.context.view_layer.objects.active = hinge
        hinge.select_set(True)
        bpy.ops.object.transform_apply(scale=True)
        hinge.select_set(False)
        
        hinge.data.materials.append(mat_chrome)
        objs.append(hinge)
    return objs

def create_shelves(mat_chrome):
    objs = []
    shelf_heights = [0.20, 0.34]
    
    for idx, sh_z in enumerate(shelf_heights):
        bpy.ops.mesh.primitive_plane_add(location=(0, -0.02, sh_z))
        pl = bpy.context.active_object
        pl.name = f"WireShelf_{idx}"
        pl.scale = (0.19, 0.16, 1.0)
        
        bpy.context.view_layer.objects.active = pl
        pl.select_set(True)
        bpy.ops.object.transform_apply(scale=True)
        pl.select_set(False)
        
        # Subdivide plane to generate wire grid
        bm_pl = bmesh.new()
        bm_pl.from_mesh(pl.data)
        bmesh.ops.subdivide_edges(bm_pl, edges=bm_pl.edges[:], cuts=7, use_grid_fill=True)
        bm_pl.to_mesh(pl.data)
        bm_pl.free()
        
        wf = pl.modifiers.new(name="Wireframe", type='WIREFRAME')
        wf.thickness = 0.003
        wf.use_boundary = True
        
        pl.data.materials.append(mat_chrome)
        objs.append(pl)
        
    # Interior top light fixture
    bpy.ops.mesh.primitive_cube_add(location=(0, -0.05, 0.455))
    led = bpy.context.active_object
    led.name = "Interior_LED_Light"
    led.scale = (0.07, 0.04, 0.006)
    
    bpy.context.view_layer.objects.active = led
    led.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    led.select_set(False)
    
    led.data.materials.append(mat_chrome)
    objs.append(led)
    
    return objs

def create_rear_details(mat_black_rubber):
    objs = []
    # Compressor housing bump at bottom back
    bpy.ops.mesh.primitive_cube_add(location=(0, 0.225, 0.10))
    comp_cover = bpy.context.active_object
    comp_cover.name = "Rear_Compressor_Housing"
    comp_cover.scale = (0.21, 0.022, 0.055)
    
    bpy.context.view_layer.objects.active = comp_cover
    comp_cover.select_set(True)
    bpy.ops.object.transform_apply(scale=True)
    comp_cover.select_set(False)
    
    comp_cover.data.materials.append(mat_black_rubber)
    objs.append(comp_cover)
    
    # Horizontal rear cooling grille vent slats
    for i in range(5):
        z_slat = 0.32 + i * 0.03
        bpy.ops.mesh.primitive_cube_add(location=(0, 0.251, z_slat))
        slat = bpy.context.active_object
        slat.name = f"Rear_Vent_Slat_{i}"
        slat.scale = (0.18, 0.003, 0.005)
        
        bpy.context.view_layer.objects.active = slat
        slat.select_set(True)
        bpy.ops.object.transform_apply(scale=True)
        slat.select_set(False)
        
        slat.data.materials.append(mat_black_rubber)
        objs.append(slat)
        
    return objs

def main():
    clear_scene()
    mats = create_materials()
    
    all_objects = []
    
    # Construct beverage fridge elements
    all_objects.extend(create_feet(mats['rubber'], mats['chrome']))
    all_objects.append(create_cabinet(mats['body'], mats['interior']))
    all_objects.append(create_glass_top(mats['glass_top']))
    all_objects.extend(create_door(mats['body'], mats['glass_door'], mats['rubber']))
    all_objects.extend(create_handle(mats['chrome']))
    all_objects.extend(create_hinges(mats['chrome']))
    all_objects.extend(create_shelves(mats['chrome']))
    all_objects.extend(create_rear_details(mats['rubber']))
    
    # Apply smooth shading across appropriate cylindrical and smooth object meshes
    for obj in all_objects:
        if obj.type == 'MESH':
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.shade_smooth()
            obj.select_set(False)

if __name__ == "__main__":
    main()