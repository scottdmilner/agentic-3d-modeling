import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Removes default objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_quad_cylinder(bm, radius, height, axis='Z', segments=16, cap_inset=0.2):
    """Creates a cylinder with quad end-caps using inset geometry."""
    matrix = Matrix.Identity(4)
    if axis == 'X':
        matrix = Matrix.Rotation(math.radians(90), 4, 'Y')
    elif axis == 'Y':
        matrix = Matrix.Rotation(math.radians(-90), 4, 'X')
        
    # Generate circle vertices top and bottom
    top_verts = []
    bot_verts = []
    half_h = height / 2.0
    
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        
        v_top = bm.verts.new(matrix @ Vector((x, y, half_h)))
        v_bot = bm.verts.new(matrix @ Vector((x, y, -half_h)))
        top_verts.append(v_top)
        bot_verts.append(v_bot)
        
    bm.verts.ensure_lookup_table()
    
    # Side faces (quads)
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([top_verts[i], top_verts[ni], bot_verts[ni], bot_verts[i]])
        
    # Create quad-grid caps by face creation + inset
    top_face = bm.faces.new(reversed(top_verts))
    bot_face = bm.faces.new(bot_verts)
    
    # Inset end caps to create clean quad ring topology around cap center
    res_top = bmesh.ops.inset_individual(bm, faces=[top_face], thickness=radius * cap_inset, use_even_offset=True)
    res_bot = bmesh.ops.inset_individual(bm, faces=[bot_face], thickness=radius * cap_inset, use_even_offset=True)

def create_cantilever_staircase():
    clear_scene()
    
    # ---------------------------------------------------------
    # Materials Setup
    # ---------------------------------------------------------
    # Navy Blue Tread Material
    mat_tread = bpy.data.materials.new(name="NavyBlue_Tread")
    mat_tread.use_nodes = True
    bsdf_tread = mat_tread.node_tree.nodes.get("Principled BSDF")
    if bsdf_tread:
        bsdf_tread.inputs["Base Color"].default_value = (0.015, 0.035, 0.095, 1.0)
        bsdf_tread.inputs["Roughness"].default_value = 0.25

    # Wall Material (Architectural Slate Wall)
    mat_wall = bpy.data.materials.new(name="Wall_Slate")
    mat_wall.use_nodes = True
    bsdf_wall = mat_wall.node_tree.nodes.get("Principled BSDF")
    if bsdf_wall:
        bsdf_wall.inputs["Base Color"].default_value = (0.75, 0.75, 0.76, 1.0)
        bsdf_wall.inputs["Roughness"].default_value = 0.6

    # Brushed Metal / Hardware Material
    mat_metal = bpy.data.materials.new(name="Brushed_Metal")
    mat_metal.use_nodes = True
    bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
    if bsdf_metal:
        bsdf_metal.inputs["Base Color"].default_value = (0.8, 0.82, 0.85, 1.0)
        bsdf_metal.inputs["Metallic"].default_value = 0.95
        bsdf_metal.inputs["Roughness"].default_value = 0.2

    # Glass Railing Material
    mat_glass = bpy.data.materials.new(name="Glass_Railing")
    mat_glass.use_nodes = True
    bsdf_glass = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf_glass:
        bsdf_glass.inputs["Base Color"].default_value = (0.9, 0.95, 0.98, 1.0)
        bsdf_glass.inputs["Roughness"].default_value = 0.05
        bsdf_glass.inputs["Transmission Weight"].default_value = 0.92
        bsdf_glass.inputs["IOR"].default_value = 1.52

    # ---------------------------------------------------------
    # Stair Parameters
    # ---------------------------------------------------------
    num_steps = 14
    step_width = 1.25    # Cantilever span (X)
    step_depth = 0.30    # Tread depth (Y)
    step_height = 0.08   # Tread thickness (Z)
    riser_height = 0.185 # Vertical rise per step (Z offset)
    tread_run = 0.28     # Horizontal run per step (Y offset)
    
    # ---------------------------------------------------------
    # 1. Cantilever Wall (Structural Mounting Plane)
    # ---------------------------------------------------------
    wall_mesh = bpy.data.meshes.new("Cantilever_Wall_Mesh")
    wall_obj = bpy.data.objects.new("Cantilever_Wall", wall_mesh)
    bpy.context.scene.collection.objects.link(wall_obj)
    
    bm_wall = bmesh.new()
    total_length = num_steps * tread_run + 0.8
    total_height = num_steps * riser_height + 1.2
    
    # Simple thick wall box on the left of steps (X <= 0)
    w_min_x, w_max_x = -0.35, -0.02
    w_min_y, w_max_y = -0.4, total_length
    w_min_z, w_max_z = -0.4, total_height
    
    bmesh.ops.create_cube(bm_wall, size=1.0)
    bm_wall.transform(Matrix.Scale(w_max_x - w_min_x, 4, (1, 0, 0)))
    bm_wall.transform(Matrix.Scale(w_max_y - w_min_y, 4, (0, 1, 0)))
    bm_wall.transform(Matrix.Scale(w_max_z - w_min_z, 4, (0, 0, 1)))
    bm_wall.transform(Matrix.Translation((
        (w_min_x + w_max_x) / 2.0,
        (w_min_y + w_max_y) / 2.0,
        (w_min_z + w_max_z) / 2.0
    )))
    bm_wall.to_mesh(wall_mesh)
    bm_wall.free()
    wall_obj.data.materials.append(mat_wall)

    # Bevel Wall Edges cleanly
    bev_wall = wall_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_wall.width = 0.02
    bev_wall.segments = 3

    # ---------------------------------------------------------
    # 2. Master Tread Base Mesh (Navy Blue Floating Step)
    # ---------------------------------------------------------
    tread_mesh = bpy.data.meshes.new("Tread_Mesh")
    bm_tread = bmesh.new()
    
    # Box for step tread
    bmesh.ops.create_cube(bm_tread, size=1.0)
    bm_tread.transform(Matrix.Scale(step_width, 4, (1, 0, 0)))
    bm_tread.transform(Matrix.Scale(step_depth, 4, (0, 1, 0)))
    bm_tread.transform(Matrix.Scale(step_height, 4, (0, 0, 1)))
    # Align origin at tread wall connection point (X=0, Y=0, Z=0 center-ish)
    bm_tread.transform(Matrix.Translation((step_width / 2.0, 0, 0)))

    # Inset bottom face to create an architectural LED channel groove
    bottom_faces = [f for f in bm_tread.faces if f.normal.z < -0.9]
    if bottom_faces:
        res = bmesh.ops.inset_individual(bm_tread, faces=bottom_faces, thickness=0.03, use_even_offset=True)
        inset_face = res['faces'][0]
        bmesh.ops.extrude_discrete_faces(bm_tread, faces=[inset_face])
        for f in res['faces']:
            f.normal_update()
        inset_face.translate(Vector((0, 0, 0.015)))

    bm_tread.to_mesh(tread_mesh)
    bm_tread.free()

    # ---------------------------------------------------------
    # 3. Wall Mount Brackets & Glass Standoff Hardware Mesh
    # ---------------------------------------------------------
    hardware_mesh = bpy.data.meshes.new("Hardware_Mesh")
    bm_hw = bmesh.new()

    # Wall Mount Plate (at X=0 side)
    bm_plate = bmesh.new()
    bmesh.ops.create_cube(bm_plate, size=1.0)
    bm_plate.transform(Matrix.Scale(0.02, 4, (1, 0, 0)))
    bm_plate.transform(Matrix.Scale(step_depth * 0.75, 4, (0, 1, 0)))
    bm_plate.transform(Matrix.Scale(step_height * 1.8, 4, (0, 0, 1)))
    bm_plate.transform(Matrix.Translation((-0.01, 0, 0)))
    bm_hw.from_mesh(bm_plate.to_mesh(bpy.data.meshes.new("temp")))
    bm_plate.free()

    # Two Glass Standoff Pins on the floating outer edge (X = step_width)
    pin_y_offsets = [-step_depth * 0.28, step_depth * 0.28]
    for py in pin_y_offsets:
        bm_pin = bmesh.new()
        # Standoff shaft (X-axis cylinder)
        create_quad_cylinder(bm_pin, radius=0.018, height=0.045, axis='X', segments=16)
        bm_pin.transform(Matrix.Translation((step_width + 0.0225, py, 0)))
        
        # Standoff Cap Washer
        create_quad_cylinder(bm_pin, radius=0.024, height=0.012, axis='X', segments=16)
        bm_pin.transform(Matrix.Translation((step_width + 0.051, py, 0)))

        bm_hw.from_mesh(bm_pin.to_mesh(bpy.data.meshes.new("temp")))
        bm_pin.free()

    bm_hw.to_mesh(hardware_mesh)
    bm_hw.free()

    # ---------------------------------------------------------
    # 4. Instantiate Stairs Sequence (Treads + Hardware)
    # ---------------------------------------------------------
    tread_objects = []
    
    for i in range(num_steps):
        pos = Vector((0, i * tread_run, i * riser_height))
        
        # Tread Object
        t_obj = bpy.data.objects.new(f"Floating_Step_{i+1:02d}", tread_mesh)
        t_obj.location = pos
        t_obj.data.materials.append(mat_tread)
        
        # Add Bevel Modifier for sleek modern finish
        bev = t_obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.006
        bev.segments = 3
        bev.limit_method = 'ANGLE'
        
        bpy.context.scene.collection.objects.link(t_obj)
        tread_objects.append(t_obj)
        
        # Mounting Hardware Object
        hw_obj = bpy.data.objects.new(f"Step_Hardware_{i+1:02d}", hardware_mesh)
        hw_obj.location = pos
        hw_obj.data.materials.append(mat_metal)
        
        bev_hw = hw_obj.modifiers.new(name="Bevel", type='BEVEL')
        bev_hw.width = 0.0015
        bev_hw.segments = 2
        
        bpy.context.scene.collection.objects.link(hw_obj)

    # ---------------------------------------------------------
    # 5. Cantilever Glass Guardrail Panel
    # ---------------------------------------------------------
    glass_mesh = bpy.data.meshes.new("Glass_Guardrail_Mesh")
    glass_obj = bpy.data.objects.new("Glass_Guardrail", glass_mesh)
    bpy.context.scene.collection.objects.link(glass_obj)
    
    bm_glass = bmesh.new()
    
    # Glass geometry follows the pitch line of the stairs
    glass_thickness = 0.015
    glass_x_pos = step_width + 0.045
    rail_height = 0.95 # Height above step nosing
    
    # Define bounding polygon points along the stairs
    first_step_y = -tread_run * 0.4
    last_step_y = (num_steps - 1) * tread_run + tread_run * 0.8
    
    bottom_start = Vector((glass_x_pos, first_step_y, -0.25))
    bottom_end = Vector((glass_x_pos, last_step_y, (num_steps - 1) * riser_height - 0.15))
    top_start = Vector((glass_x_pos, first_step_y, rail_height))
    top_end = Vector((glass_x_pos, last_step_y, (num_steps - 1) * riser_height + rail_height))
    
    # Extrude parallelogram box along X thickness
    half_th = glass_thickness / 2.0
    
    v1 = bm_glass.verts.new(Vector((-half_th, bottom_start.y, bottom_start.z)))
    v2 = bm_glass.verts.new(Vector((-half_th, bottom_end.y, bottom_end.z)))
    v3 = bm_glass.verts.new(Vector((-half_th, top_end.y, top_end.z)))
    v4 = bm_glass.verts.new(Vector((-half_th, top_start.y, top_start.z)))
    
    f_side1 = bm_glass.faces.new([v1, v2, v3, v4])
    
    ext = bmesh.ops.extrude_face_region(bm_glass, faces=[f_side1])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.x += glass_thickness

    bm_glass.transform(Matrix.Translation((glass_x_pos, 0, 0)))
    bm_glass.to_mesh(glass_mesh)
    bm_glass.free()
    
    glass_obj.data.materials.append(mat_glass)
    
    bev_glass = glass_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_glass.width = 0.003
    bev_glass.segments = 2

    # ---------------------------------------------------------
    # 6. Sleek Minimalist Handrail (Mounted on Top of Glass)
    # ---------------------------------------------------------
    rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
    rail_obj = bpy.data.objects.new("Handrail", rail_mesh)
    bpy.context.scene.collection.objects.link(rail_obj)
    
    bm_rail = bmesh.new()
    
    rail_w = 0.04
    rail_h = 0.03
    
    p_start = top_start
    p_end = top_end
    
    rail_dir = (p_end - p_start).normalized()
    length = (p_end - p_start).length
    
    # Base profile aligned to slope direction
    bmesh.ops.create_cube(bm_rail, size=1.0)
    bm_rail.transform(Matrix.Scale(rail_w, 4, (1, 0, 0)))
    bm_rail.transform(Matrix.Scale(length, 4, (0, 1, 0)))
    bm_rail.transform(Matrix.Scale(rail_h, 4, (0, 0, 1)))
    
    # Rotate rail profile to match stair gradient angle
    angle = math.atan2(p_end.z - p_start.z, p_end.y - p_start.y)
    bm_rail.transform(Matrix.Rotation(angle - (math.pi / 2.0), 4, 'X'))
    
    center_pt = (p_start + p_end) / 2.0
    bm_rail.transform(Matrix.Translation(center_pt))
    
    bm_rail.to_mesh(rail_mesh)
    bm_rail.free()
    
    rail_obj.data.materials.append(mat_metal)
    
    bev_rail = rail_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_rail.width = 0.004
    bev_rail.segments = 3

    # ---------------------------------------------------------
    # 7. Parent Stair Elements to Main Anchor
    # ---------------------------------------------------------
    stair_anchor = bpy.data.objects.new("Cantilever_Staircase", None)
    bpy.context.scene.collection.objects.link(stair_anchor)
    
    wall_obj.parent = stair_anchor
    glass_obj.parent = stair_anchor
    rail_obj.parent = stair_anchor
    for t_obj in tread_objects:
        t_obj.parent = stair_anchor

create_cantilever_staircase()
