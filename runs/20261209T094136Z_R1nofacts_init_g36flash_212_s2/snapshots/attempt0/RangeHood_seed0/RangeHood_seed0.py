import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear all default/existing objects in scene
def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

clear_scene()

# Create Materials
def build_materials():
    # Main dark metal body material (powder-coated dark charcoal)
    mat_dark = bpy.data.materials.new("Dark_Body")
    mat_dark.use_nodes = True
    bsdf = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.35

    # Stainless steel trim and accent material
    mat_steel = bpy.data.materials.new("Stainless_Steel")
    mat_steel.use_nodes = True
    bsdf = mat_steel.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.75, 0.77, 0.80, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.95
        bsdf.inputs["Roughness"].default_value = 0.18

    # Blue tinted top cap material
    mat_blue = bpy.data.materials.new("Blue_Cap_Top")
    mat_blue.use_nodes = True
    bsdf = mat_blue.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.35, 0.78, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.45
        bsdf.inputs["Roughness"].default_value = 0.12
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.35
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 0.35

    # LED light material
    mat_led = bpy.data.materials.new("LED_Emissive")
    mat_led.use_nodes = True
    bsdf = mat_led.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (1.0, 0.96, 0.88, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.1
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.96, 0.85, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 4.0

    # Touch control glass panel
    mat_glass = bpy.data.materials.new("Display_Glass")
    mat_glass.use_nodes = True
    bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.03, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.2
        bsdf.inputs["Roughness"].default_value = 0.05

    # Filter louvers material
    mat_filter = bpy.data.materials.new("Filter_Mesh")
    mat_filter.use_nodes = True
    bsdf = mat_filter.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.65, 0.67, 0.70, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.9
        bsdf.inputs["Roughness"].default_value = 0.3

    return {
        'dark': mat_dark,
        'steel': mat_steel,
        'blue': mat_blue,
        'led': mat_led,
        'glass': mat_glass,
        'filter': mat_filter
    }

mats = build_materials()

# Build wide trapezoidal base canopy with recessed bottom cavity
def create_canopy(mats):
    mesh = bpy.data.meshes.new("Canopy_Mesh")
    obj = bpy.data.objects.new("Canopy", mesh)
    
    bm = bmesh.new()
    
    w_bot, d_bot = 0.94, 0.54
    w_top, d_top = 0.38, 0.28
    h_lip = 0.055
    h_top = 0.34
    
    # Outer bottom verts (Z=0)
    v0 = bm.verts.new((-w_bot/2, -d_bot/2, 0.0))
    v1 = bm.verts.new(( w_bot/2, -d_bot/2, 0.0))
    v2 = bm.verts.new(( w_bot/2,  d_bot/2, 0.0))
    v3 = bm.verts.new((-w_bot/2,  d_bot/2, 0.0))
    
    # Vertical lip top verts (Z=h_lip)
    v4 = bm.verts.new((-w_bot/2, -d_bot/2, h_lip))
    v5 = bm.verts.new(( w_bot/2, -d_bot/2, h_lip))
    v6 = bm.verts.new(( w_bot/2,  d_bot/2, h_lip))
    v7 = bm.verts.new((-w_bot/2,  d_bot/2, h_lip))
    
    # Canopy top opening verts (Z=h_top)
    v8  = bm.verts.new((-w_top/2, -d_top/2, h_top))
    v9  = bm.verts.new(( w_top/2, -d_top/2, h_top))
    v10 = bm.verts.new(( w_top/2,  d_top/2, h_top))
    v11 = bm.verts.new((-w_top/2,  d_top/2, h_top))
    
    # Outer faces
    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v1, v2, v6, v5])
    bm.faces.new([v2, v3, v7, v6])
    bm.faces.new([v3, v0, v4, v7])
    
    bm.faces.new([v4, v5, v9, v8])
    bm.faces.new([v5, v6, v10, v9])
    bm.faces.new([v6, v7, v11, v10])
    bm.faces.new([v7, v4, v8, v11])
    
    bm.faces.new([v8, v9, v10, v11])
    
    # Inner Recessed Cavity (Underside hood ceiling for grease filters)
    inset = 0.035
    w_in, d_in = w_bot - 2*inset, d_bot - 2*inset
    h_cav = 0.18
    
    v0_i = bm.verts.new((-w_in/2, -d_in/2, 0.0))
    v1_i = bm.verts.new(( w_in/2, -d_in/2, 0.0))
    v2_i = bm.verts.new(( w_in/2,  d_in/2, 0.0))
    v3_i = bm.verts.new((-w_in/2,  d_in/2, 0.0))
    
    v0_c = bm.verts.new((-w_in/2 + 0.02, -d_in/2 + 0.02, h_cav))
    v1_c = bm.verts.new(( w_in/2 - 0.02, -d_in/2 + 0.02, h_cav))
    v2_c = bm.verts.new(( w_in/2 - 0.02,  d_in/2 - 0.02, h_cav))
    v3_c = bm.verts.new((-w_in/2 + 0.02,  d_in/2 - 0.02, h_cav))
    
    # Bottom lip rim faces
    bm.faces.new([v0, v0_i, v1_i, v1])
    bm.faces.new([v1, v1_i, v2_i, v2])
    bm.faces.new([v2, v2_i, v3_i, v3])
    bm.faces.new([v3, v3_i, v0_i, v0])
    
    # Cavity side walls
    bm.faces.new([v0_i, v0_c, v1_c, v1_i])
    bm.faces.new([v1_i, v1_c, v2_c, v2_i])
    bm.faces.new([v2_i, v2_c, v3_c, v3_i])
    bm.faces.new([v3_i, v3_c, v0_c, v0_i])
    
    # Cavity ceiling
    bm.faces.new([v0_c, v3_c, v2_c, v1_c])
    
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mats['dark'])
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.006
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)
    
    return obj

# Build telescopic vertical chimney column and cap assembly
def create_chimney(mats):
    chimney_objs = []
    
    # 1. Base transition collar ring (Stainless steel trim)
    mesh_collar = bpy.data.meshes.new("Collar_Mesh")
    obj_collar = bpy.data.objects.new("Transition_Collar", mesh_collar)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.39
        v.co.y *= 0.29
        v.co.z *= 0.03
        v.co.z += 0.355
    bm.to_mesh(mesh_collar)
    bm.free()
    obj_collar.data.materials.append(mats['steel'])
    chimney_objs.append(obj_collar)
    
    # 2. Lower Chimney Section (Dark body)
    mesh_low = bpy.data.meshes.new("Chimney_Lower_Mesh")
    obj_low = bpy.data.objects.new("Chimney_Lower", mesh_low)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.36
        v.co.y *= 0.26
        v.co.z *= 0.49
        v.co.z += 0.615
    bm.to_mesh(mesh_low)
    bm.free()
    obj_low.data.materials.append(mats['dark'])
    chimney_objs.append(obj_low)
    
    # 3. Telescopic Seam Trim Band
    mesh_seam = bpy.data.meshes.new("Chimney_Seam_Mesh")
    obj_seam = bpy.data.objects.new("Chimney_Seam", mesh_seam)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.368
        v.co.y *= 0.268
        v.co.z *= 0.015
        v.co.z += 0.85
    bm.to_mesh(mesh_seam)
    bm.free()
    obj_seam.data.materials.append(mats['steel'])
    chimney_objs.append(obj_seam)
    
    # 4. Upper Chimney Section (Dark body)
    mesh_up = bpy.data.meshes.new("Chimney_Upper_Mesh")
    obj_up = bpy.data.objects.new("Chimney_Upper", mesh_up)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.364
        v.co.y *= 0.264
        v.co.z *= 0.49
        v.co.z += 1.095
    bm.to_mesh(mesh_up)
    bm.free()
    obj_up.data.materials.append(mats['dark'])
    chimney_objs.append(obj_up)
    
    # 5. Side Vent Louvers on upper chimney
    for side_sign in [-1, 1]:
        for i in range(5):
            z_pos = 1.18 + i * 0.026
            mesh_slat = bpy.data.meshes.new(f"Louver_{side_sign}_{i}_Mesh")
            obj_slat = bpy.data.objects.new(f"Louver_{side_sign}_{i}", mesh_slat)
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            for v in bm.verts:
                v.co.x *= 0.012
                v.co.y *= 0.16
                v.co.z *= 0.008
            bmesh.ops.rotate(bm, cent=(0,0,0), matrix=Matrix.Rotation(math.radians(20 * side_sign), 4, 'Y'), verts=bm.verts)
            bm.to_mesh(mesh_slat)
            bm.free()
            obj_slat.location = (side_sign * 0.183, 0.0, z_pos)
            obj_slat.data.materials.append(mats['steel'])
            chimney_objs.append(obj_slat)
            
    # 6. Chimney Top Cap Base Rim
    mesh_cap_base = bpy.data.meshes.new("Cap_Base_Mesh")
    obj_cap_base = bpy.data.objects.new("Cap_Base", mesh_cap_base)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.39
        v.co.y *= 0.29
        v.co.z *= 0.025
        v.co.z += 1.3525
    bm.to_mesh(mesh_cap_base)
    bm.free()
    obj_cap_base.data.materials.append(mats['dark'])
    chimney_objs.append(obj_cap_base)
    
    mesh_cap_frame = bpy.data.meshes.new("Cap_Frame_Mesh")
    obj_cap_frame = bpy.data.objects.new("Cap_Frame", mesh_cap_frame)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.40
        v.co.y *= 0.30
        v.co.z *= 0.012
        v.co.z += 1.368
    bm.to_mesh(mesh_cap_frame)
    bm.free()
    obj_cap_frame.data.materials.append(mats['steel'])
    chimney_objs.append(obj_cap_frame)

    # 7. Blue-Tinted Top Surface Cap
    mesh_blue_top = bpy.data.meshes.new("Blue_Top_Cap_Mesh")
    obj_blue_top = bpy.data.objects.new("Blue_Top_Cap", mesh_blue_top)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.395
        v.co.y *= 0.295
        v.co.z *= 0.018
        v.co.z += 1.380
    bm.to_mesh(mesh_blue_top)
    bm.free()
    obj_blue_top.data.materials.append(mats['blue'])
    
    bev_blue = obj_blue_top.modifiers.new(name="Bevel", type='BEVEL')
    bev_blue.width = 0.005
    bev_blue.segments = 3
    
    chimney_objs.append(obj_blue_top)

    return chimney_objs

# Build underside baffle filters
def create_filters(mats):
    filter_objs = []
    
    filter_widths = 0.26
    filter_depth = 0.42
    filter_thick = 0.015
    x_positions = [-0.28, 0.0, 0.28]
    
    for idx, x_pos in enumerate(x_positions):
        # Frame
        mesh_f = bpy.data.meshes.new(f"Filter_Frame_{idx}_Mesh")
        obj_f = bpy.data.objects.new(f"Filter_Frame_{idx}", mesh_f)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= filter_widths
            v.co.y *= filter_depth
            v.co.z *= filter_thick
        bm.to_mesh(mesh_f)
        bm.free()
        
        obj_f.location = (x_pos, 0.0, 0.08)
        obj_f.rotation_euler = (math.radians(6), 0, 0)
        obj_f.data.materials.append(mats['steel'])
        filter_objs.append(obj_f)
        
        # Louver slats inside filter
        num_slats = 9
        y_step = (filter_depth - 0.06) / (num_slats - 1)
        start_y = -(filter_depth - 0.06) / 2
        
        for s_i in range(num_slats):
            mesh_s = bpy.data.meshes.new(f"Filter_Slat_{idx}_{s_i}_Mesh")
            obj_s = bpy.data.objects.new(f"Filter_Slat_{idx}_{s_i}", mesh_s)
            bm_s = bmesh.new()
            bmesh.ops.create_cube(bm_s, size=1.0)
            for v in bm_s.verts:
                v.co.x *= filter_widths - 0.03
                v.co.y *= 0.018
                v.co.z *= 0.006
            bmesh.ops.rotate(bm_s, cent=(0,0,0), matrix=Matrix.Rotation(math.radians(30), 4, 'X'), verts=bm_s.verts)
            bm_s.to_mesh(mesh_s)
            bm_s.free()
            
            rel_y = start_y + s_i * y_step
            rot_rad = math.radians(6)
            y_world = rel_y * math.cos(rot_rad)
            z_world = 0.08 + rel_y * math.sin(rot_rad) + 0.005
            
            obj_s.location = (x_pos, y_world, z_world)
            obj_s.rotation_euler = (math.radians(6), 0, 0)
            obj_s.data.materials.append(mats['filter'])
            filter_objs.append(obj_s)
            
        # Central latch
        mesh_latch = bpy.data.meshes.new(f"Filter_Latch_{idx}_Mesh")
        obj_latch = bpy.data.objects.new(f"Filter_Latch_{idx}", mesh_latch)
        bm_l = bmesh.new()
        bmesh.ops.create_cube(bm_l, size=1.0)
        for v in bm_l.verts:
            v.co.x *= 0.035
            v.co.y *= 0.045
            v.co.z *= 0.012
        bm_l.to_mesh(mesh_latch)
        bm_l.free()
        
        latch_y = -filter_depth / 2 + 0.04
        rot_rad = math.radians(6)
        obj_latch.location = (x_pos, latch_y * math.cos(rot_rad), 0.08 + latch_y * math.sin(rot_rad) - 0.005)
        obj_latch.rotation_euler = (math.radians(6), 0, 0)
        obj_latch.data.materials.append(mats['steel'])
        filter_objs.append(obj_latch)

    return filter_objs

# Build underside LED spotlights
def create_lights(mats):
    light_objs = []
    light_coords = [(-0.28, -0.21, 0.04), (0.28, -0.21, 0.04)]
    
    for idx, pos in enumerate(light_coords):
        mesh_ring = bpy.data.meshes.new(f"LED_Ring_{idx}_Mesh")
        obj_ring = bpy.data.objects.new(f"LED_Ring_{idx}", mesh_ring)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.032, radius2=0.032, depth=0.01, segments=24)
        bm.to_mesh(mesh_ring)
        bm.free()
        obj_ring.location = pos
        obj_ring.data.materials.append(mats['steel'])
        light_objs.append(obj_ring)
        
        mesh_lens = bpy.data.meshes.new(f"LED_Lens_{idx}_Mesh")
        obj_lens = bpy.data.objects.new(f"LED_Lens_{idx}", mesh_lens)
        bm_l = bmesh.new()
        bmesh.ops.create_cone(bm_l, cap_ends=True, radius1=0.025, radius2=0.025, depth=0.006, segments=24)
        bm_l.to_mesh(mesh_lens)
        bm_l.free()
        obj_lens.location = (pos[0], pos[1], pos[2] - 0.003)
        obj_lens.data.materials.append(mats['led'])
        light_objs.append(obj_lens)
        
    return light_objs

# Build front control interface and logo badge
def create_controls(mats):
    control_objs = []
    
    # Stainless front lip trim bar
    mesh_bar = bpy.data.meshes.new("Front_Trim_Bar_Mesh")
    obj_bar = bpy.data.objects.new("Front_Trim_Bar", mesh_bar)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.944
        v.co.y *= 0.012
        v.co.z *= 0.012
    bm.to_mesh(mesh_bar)
    bm.free()
    obj_bar.location = (0.0, -0.271, 0.006)
    obj_bar.data.materials.append(mats['steel'])
    control_objs.append(obj_bar)
    
    # Control display glass panel
    mesh_panel = bpy.data.meshes.new("Control_Panel_Mesh")
    obj_panel = bpy.data.objects.new("Control_Panel", mesh_panel)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.32
        v.co.y *= 0.006
        v.co.z *= 0.034
    bm.to_mesh(mesh_panel)
    bm.free()
    obj_panel.location = (0.0, -0.271, 0.030)
    obj_panel.data.materials.append(mats['glass'])
    control_objs.append(obj_panel)
    
    # Control panel frame
    mesh_bezel = bpy.data.meshes.new("Control_Bezel_Mesh")
    obj_bezel = bpy.data.objects.new("Control_Bezel", mesh_bezel)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.33
        v.co.y *= 0.004
        v.co.z *= 0.040
    bm.to_mesh(mesh_bezel)
    bm.free()
    obj_bezel.location = (0.0, -0.270, 0.030)
    obj_bezel.data.materials.append(mats['steel'])
    control_objs.append(obj_bezel)
    
    # Touch control buttons
    btn_x_positions = [-0.11, -0.055, 0.0, 0.055, 0.11]
    for b_i, bx in enumerate(btn_x_positions):
        mesh_btn = bpy.data.meshes.new(f"Button_{b_i}_Mesh")
        obj_btn = bpy.data.objects.new(f"Button_{b_i}", mesh_btn)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.008, radius2=0.008, depth=0.008, segments=16)
        bmesh.ops.rotate(bm, cent=(0,0,0), matrix=Matrix.Rotation(math.radians(90), 4, 'X'), verts=bm.verts)
        bm.to_mesh(mesh_btn)
        bm.free()
        
        obj_btn.location = (bx, -0.275, 0.030)
        obj_btn.data.materials.append(mats['steel'])
        control_objs.append(obj_btn)
        
    # Brand logo badge on front slope
    mesh_logo = bpy.data.meshes.new("Logo_Badge_Mesh")
    obj_logo = bpy.data.objects.new("Logo_Badge", mesh_logo)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.06
        v.co.y *= 0.004
        v.co.z *= 0.015
    slope_angle = math.atan2(0.13, 0.285)
    bmesh.ops.rotate(bm, cent=(0,0,0), matrix=Matrix.Rotation(slope_angle, 4, 'X'), verts=bm.verts)
    bm.to_mesh(mesh_logo)
    bm.free()
    
    obj_logo.location = (0.0, -0.235, 0.12)
    obj_logo.data.materials.append(mats['steel'])
    control_objs.append(obj_logo)

    return control_objs

def main():
    canopy = create_canopy(mats)
    chimney_parts = create_chimney(mats)
    filter_parts = create_filters(mats)
    light_parts = create_lights(mats)
    control_parts = create_controls(mats)
    
    all_objects = [canopy] + chimney_parts + filter_parts + light_parts + control_parts
    
    collection = bpy.context.collection
    for obj in all_objects:
        collection.objects.link(obj)
        
    root_obj = bpy.data.objects.new("Kitchen_Range_Hood", None)
    root_obj.empty_display_type = 'PLAIN_AXES'
    collection.objects.link(root_obj)
    
    for obj in all_objects:
        obj.parent = root_obj
        
    # Position camera for a realistic three-quarter perspective view
    cam_data = bpy.data.cameras.new("ThreeQuarter_Camera")
    cam_obj = bpy.data.objects.new("ThreeQuarter_Camera", cam_data)
    collection.objects.link(cam_obj)
    
    cam_obj.location = (1.75, -2.15, 1.35)
    target = Vector((0.0, 0.0, 0.65))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj

    root_obj.select_set(True)
    bpy.context.view_layer.objects.active = root_obj

main()