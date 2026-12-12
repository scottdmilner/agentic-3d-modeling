import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def make_mat(name, color, roughness=0.3, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

def add_cube(bm, pos, scale):
    res = bmesh.ops.create_cube(bm, size=1.0)
    mat = (Matrix.Translation(pos) @ 
           Matrix.Scale(scale[0], 4, (1, 0, 0)) @ 
           Matrix.Scale(scale[1], 4, (0, 1, 0)) @ 
           Matrix.Scale(scale[2], 4, (0, 0, 1)))
    bmesh.ops.transform(bm, matrix=mat, verts=res['verts'])
    return res['verts']

def add_wire_cylinder(bm, p1, p2, radius=0.003, segments=6):
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    mid = (p1 + p2) / 2.0
    rot = vec.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mat = (Matrix.Translation(mid) @ 
           rot @ 
           Matrix.Scale(radius, 4, (1, 0, 0)) @ 
           Matrix.Scale(radius, 4, (0, 1, 0)) @ 
           Matrix.Scale(length, 4, (0, 0, 1)))
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=1.0, radius2=1.0, depth=1.0)
    bmesh.ops.transform(bm, matrix=mat, verts=res['verts'])

def create_body_and_tub(mat_black, mat_interior):
    # Outer Cabinet Shell
    mesh_body = bpy.data.meshes.new("BodyMesh")
    obj_body = bpy.data.objects.new("Dishwasher_Body", mesh_body)
    bpy.context.collection.objects.link(obj_body)
    
    bm = bmesh.new()
    # Left wall
    add_cube(bm, (-0.285, 0.0, 0.41), (0.03, 0.56, 0.82))
    # Right wall
    add_cube(bm, (0.285, 0.0, 0.41), (0.03, 0.56, 0.82))
    # Back wall
    add_cube(bm, (0.0, -0.265, 0.41), (0.54, 0.03, 0.82))
    # Top rim frame
    add_cube(bm, (0.0, 0.0, 0.805), (0.54, 0.56, 0.03))
    # Bottom frame structure
    add_cube(bm, (0.0, -0.05, 0.05), (0.54, 0.40, 0.10))
    # Recessed Toe-Kick plate
    add_cube(bm, (0.0, 0.20, 0.045), (0.59, 0.02, 0.09))
    
    bm.to_mesh(mesh_body)
    bm.free()
    obj_body.data.materials.append(mat_black)
    
    # Interior Tub Cavity
    mesh_tub = bpy.data.meshes.new("TubMesh")
    obj_tub = bpy.data.objects.new("Interior_Tub", mesh_tub)
    bpy.context.collection.objects.link(obj_tub)
    
    bm_tub = bmesh.new()
    # Tub walls
    add_cube(bm_tub, (-0.26, 0.01, 0.45), (0.015, 0.50, 0.66))
    add_cube(bm_tub, ( 0.26, 0.01, 0.45), (0.015, 0.50, 0.66))
    add_cube(bm_tub, (0.0, -0.24, 0.45), (0.51, 0.015, 0.66))
    add_cube(bm_tub, (0.0, 0.01, 0.775), (0.51, 0.50, 0.015))
    add_cube(bm_tub, (0.0, 0.01, 0.115), (0.51, 0.50, 0.015))
    
    # Tub back rib textures/embossing
    for height in [0.25, 0.38, 0.50, 0.62]:
        add_cube(bm_tub, (0.0, -0.23, height), (0.46, 0.01, 0.02))
        
    bm_tub.to_mesh(mesh_tub)
    bm_tub.free()
    obj_tub.data.materials.append(mat_interior)

def create_top_counter(mat_purple):
    mesh = bpy.data.meshes.new("TopCounterMesh")
    obj = bpy.data.objects.new("Top_Counter_Panel", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    add_cube(bm, (0, -0.005, 0.84), (0.62, 0.62, 0.04))
    bm.to_mesh(mesh)
    bm.free()
    
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.006
    bevel.segments = 3
    
    obj.data.materials.append(mat_purple)
    return obj

def create_interior_details(mat_accent, mat_chrome):
    # Bottom Drain Filter Hub
    mesh_drain = bpy.data.meshes.new("DrainMesh")
    obj_drain = bpy.data.objects.new("Drain_Filter", mesh_drain)
    bpy.context.collection.objects.link(obj_drain)
    bm = bmesh.new()
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.07, radius2=0.065, depth=0.015)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, 0.1275)), verts=res['verts'])
    bm.to_mesh(mesh_drain)
    bm.free()
    obj_drain.data.materials.append(mat_accent)
    
    # Bottom Rotating Spray Arm
    mesh_arm1 = bpy.data.meshes.new("SprayArm1Mesh")
    obj_arm1 = bpy.data.objects.new("Bottom_Spray_Arm", mesh_arm1)
    bpy.context.collection.objects.link(obj_arm1)
    bm = bmesh.new()
    res_c = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.025, radius2=0.02, depth=0.025)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, 0)), verts=res_c['verts'])
    add_cube(bm, (0.0, 0, 0), (0.36, 0.04, 0.012))
    bm.transform(Matrix.Translation((0, 0.02, 0.145)) @ Matrix.Rotation(math.radians(25), 4, 'Z'))
    bm.to_mesh(mesh_arm1)
    bm.free()
    obj_arm1.data.materials.append(mat_accent)

    # Middle Spray Arm
    mesh_arm2 = bpy.data.meshes.new("SprayArm2Mesh")
    obj_arm2 = bpy.data.objects.new("Middle_Spray_Arm", mesh_arm2)
    bpy.context.collection.objects.link(obj_arm2)
    bm = bmesh.new()
    res_c2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.02, radius2=0.018, depth=0.02)
    add_cube(bm, (0.0, 0, 0), (0.30, 0.035, 0.010))
    bm.transform(Matrix.Translation((0, 0.02, 0.44)) @ Matrix.Rotation(math.radians(-15), 4, 'Z'))
    bm.to_mesh(mesh_arm2)
    bm.free()
    obj_arm2.data.materials.append(mat_accent)

    # Side Rack Support Rails
    for side in [-0.25, 0.25]:
        for height in [0.18, 0.47]:
            mesh_rail = bpy.data.meshes.new("RailMesh")
            obj_rail = bpy.data.objects.new("Rack_Rail", mesh_rail)
            bpy.context.collection.objects.link(obj_rail)
            bm = bmesh.new()
            add_cube(bm, (side, 0.02, height), (0.01, 0.44, 0.015))
            bm.to_mesh(mesh_rail)
            bm.free()
            obj_rail.data.materials.append(mat_chrome)

def create_open_door(mat_black, mat_dispenser, mat_accent):
    hinge_pos = Vector((0, 0.27, 0.10))
    tilt_angle = math.radians(70)
    
    mesh = bpy.data.meshes.new("DoorMesh")
    obj_door = bpy.data.objects.new("Dishwasher_Door", mesh)
    bpy.context.collection.objects.link(obj_door)
    
    bm = bmesh.new()
    dw, dh, dt = 0.596, 0.67, 0.045
    
    # Outer Door Shell
    add_cube(bm, (0, dt/2, dh/2), (dw, dt, dh))
    
    # Recessed front handle pocket
    add_cube(bm, (0, -0.004, dh - 0.10), (0.36, 0.015, 0.035))
    
    # Detergent dispenser unit on inner door face
    add_cube(bm, (-0.10, dt + 0.01, dh * 0.55), (0.14, 0.02, 0.18))
    # Rinse aid cap
    res_cap = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.025, radius2=0.025, depth=0.015)
    mat_cap = Matrix.Translation((0.08, dt + 0.015, dh * 0.55)) @ Matrix.Rotation(math.radians(90), 4, 'X')
    bmesh.ops.transform(bm, matrix=mat_cap, verts=res_cap['verts'])
    
    # Top edge control panel buttons
    for bx in [-0.20, -0.15, -0.10, 0.10, 0.15, 0.20]:
        add_cube(bm, (bx, dt/2, dh + 0.002), (0.03, 0.02, 0.004))
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj_door.location = hinge_pos
    obj_door.rotation_euler = Euler((tilt_angle, 0, 0), 'XYZ')
    
    obj_door.data.materials.append(mat_black)
    obj_door.data.materials.append(mat_dispenser)
    
    return obj_door

def build_lower_rack(mat_wire):
    mesh = bpy.data.meshes.new("LowerRackMesh")
    obj_rack = bpy.data.objects.new("Lower_Dish_Rack", mesh)
    bpy.context.collection.objects.link(obj_rack)
    
    bm = bmesh.new()
    rw, rd, rh = 0.48, 0.46, 0.09
    r_thick, r_thin = 0.004, 0.0025
    
    # Outer Wire Frame
    p_b_fl = Vector((-rw/2, -rd/2, 0.01))
    p_b_fr = Vector(( rw/2, -rd/2, 0.01))
    p_b_br = Vector(( rw/2,  rd/2, 0.01))
    p_b_bl = Vector((-rw/2,  rd/2, 0.01))
    
    p_t_fl = Vector((-rw/2, -rd/2, rh))
    p_t_fr = Vector(( rw/2, -rd/2, rh))
    p_t_br = Vector(( rw/2,  rd/2, rh))
    p_t_bl = Vector((-rw/2,  rd/2, rh))
    
    for pair in [(p_b_fl, p_b_fr), (p_b_fr, p_b_br), (p_b_br, p_b_bl), (p_b_bl, p_b_fl),
                 (p_t_fl, p_t_fr), (p_t_fr, p_t_br), (p_t_br, p_t_bl), (p_t_bl, p_t_fl),
                 (p_b_fl, p_t_fl), (p_b_fr, p_t_fr), (p_b_br, p_t_br), (p_b_bl, p_t_bl)]:
        add_wire_cylinder(bm, pair[0], pair[1], radius=r_thick)
        
    for x_frac in [-0.25, 0.0, 0.25]:
        add_wire_cylinder(bm, Vector((x_frac*rw, -rd/2, 0.01)), Vector((x_frac*rw, -rd/2, rh)), radius=r_thick)
        add_wire_cylinder(bm, Vector((x_frac*rw,  rd/2, 0.01)), Vector((x_frac*rw,  rd/2, rh)), radius=r_thick)

    # Grid Wires
    num_y_wires = 13
    for i in range(num_y_wires):
        x = -rw/2 + (i + 1) * (rw / (num_y_wires + 1))
        add_wire_cylinder(bm, Vector((x, -rd/2, 0.01)), Vector((x, rd/2, 0.01)), radius=r_thin)
        
    num_x_wires = 7
    for j in range(num_x_wires):
        y = -rd/2 + (j + 1) * (rd / (num_x_wires + 1))
        add_wire_cylinder(bm, Vector((-rw/2, y, 0.01)), Vector((rw/2, y, 0.01)), radius=r_thin)

    # Plate Support Tines
    for i in range(2, 6):
        x = -rw/2 + i * (rw / (num_y_wires + 1))
        for j in range(1, 6):
            y = -rd/2 + j * (rd / (num_x_wires + 1))
            add_wire_cylinder(bm, Vector((x, y, 0.01)), Vector((x, y - 0.015, 0.09)), radius=0.002)

    for i in range(8, 12):
        x = -rw/2 + i * (rw / (num_y_wires + 1))
        for j in range(1, 6):
            y = -rd/2 + j * (rd / (num_x_wires + 1))
            add_wire_cylinder(bm, Vector((x, y, 0.01)), Vector((x, y - 0.015, 0.09)), radius=0.002)

    # Cutlery Basket
    add_cube(bm, (0.15, -0.13, 0.045), (0.12, 0.16, 0.07))
    add_cube(bm, (0.15, -0.13, 0.10), (0.015, 0.015, 0.05))

    # Roller Wheels
    for wx in [-rw/2 - 0.008, rw/2 + 0.008]:
        for wy in [-rd/3, rd/3]:
            res_w = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.015, radius2=0.015, depth=0.01)
            mat_w = Matrix.Translation((wx, wy, 0.01)) @ Matrix.Rotation(math.radians(90), 4, 'Y')
            bmesh.ops.transform(bm, matrix=mat_w, verts=res_w['verts'])

    bm.to_mesh(mesh)
    bm.free()
    
    obj_rack.data.materials.append(mat_wire)
    # Position pulled slightly forward onto open door
    obj_rack.location = Vector((0, 0.12, 0.17))
    return obj_rack

def build_upper_rack(mat_wire):
    mesh = bpy.data.meshes.new("UpperRackMesh")
    obj_rack = bpy.data.objects.new("Upper_Dish_Rack", mesh)
    bpy.context.collection.objects.link(obj_rack)
    
    bm = bmesh.new()
    rw, rd, rh = 0.48, 0.44, 0.08
    r_thick, r_thin = 0.004, 0.0025
    
    p_b_fl = Vector((-rw/2, -rd/2, 0.01))
    p_b_fr = Vector(( rw/2, -rd/2, 0.01))
    p_b_br = Vector(( rw/2,  rd/2, 0.01))
    p_b_bl = Vector((-rw/2,  rd/2, 0.01))
    
    p_t_fl = Vector((-rw/2, -rd/2, rh))
    p_t_fr = Vector(( rw/2, -rd/2, rh))
    p_t_br = Vector(( rw/2,  rd/2, rh))
    p_t_bl = Vector((-rw/2,  rd/2, rh))
    
    for pair in [(p_b_fl, p_b_fr), (p_b_fr, p_b_br), (p_b_br, p_b_bl), (p_b_bl, p_b_fl),
                 (p_t_fl, p_t_fr), (p_t_fr, p_t_br), (p_t_br, p_t_bl), (p_t_bl, p_t_fl),
                 (p_b_fl, p_t_fl), (p_b_fr, p_t_fr), (p_b_br, p_t_br), (p_b_bl, p_t_bl)]:
        add_wire_cylinder(bm, pair[0], pair[1], radius=r_thick)

    num_y_wires = 11
    for i in range(num_y_wires):
        x = -rw/2 + (i + 1) * (rw / (num_y_wires + 1))
        add_wire_cylinder(bm, Vector((x, -rd/2, 0.01)), Vector((x, rd/2, 0.01)), radius=r_thin)
        
    num_x_wires = 6
    for j in range(num_x_wires):
        y = -rd/2 + (j + 1) * (rd / (num_x_wires + 1))
        add_wire_cylinder(bm, Vector((-rw/2, y, 0.01)), Vector((rw/2, y, 0.01)), radius=r_thin)

    # Glass Tines
    for i in [1, 2, 8, 9]:
        x = -rw/2 + i * (rw / (num_y_wires + 1))
        for j in range(1, 5):
            y = -rd/2 + j * (rd / (num_x_wires + 1))
            add_wire_cylinder(bm, Vector((x, y, 0.01)), Vector((x, y - 0.01, 0.07)), radius=0.002)

    # Side Cup Shelves
    add_cube(bm, (-rw/2 + 0.05, 0, rh*0.7), (0.08, rd*0.8, 0.004))
    add_cube(bm, ( rw/2 - 0.05, 0, rh*0.7), (0.08, rd*0.8, 0.004))

    bm.to_mesh(mesh)
    bm.free()
    
    obj_rack.data.materials.append(mat_wire)
    # Seated inside cavity
    obj_rack.location = Vector((0, 0.02, 0.46))
    return obj_rack

def setup_camera_and_lighting():
    cam_data = bpy.data.cameras.new("Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    # 3/4 perspective view framing open dishwasher cavity & racks
    cam_obj.location = Vector((1.25, 1.35, 1.05))
    target = Vector((0, 0.12, 0.42))
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam_obj

    # Key sun light
    light_data = bpy.data.lights.new(name="SunLight", type='SUN')
    light_data.energy = 3.5
    light_obj = bpy.data.objects.new(name="SunLight", light_data=light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.rotation_euler = Euler((math.radians(50), math.radians(20), math.radians(35)), 'XYZ')

    # Cavity fill light
    fill_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_data.energy = 30.0
    fill_data.size = 1.5
    fill_obj = bpy.data.objects.new(name="FillLight", light_data=fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = Vector((-0.8, 1.2, 0.8))
    fill_obj.rotation_euler = (target - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()

def main():
    reset_scene()
    
    # Create materials matching exact prompt colors
    mat_black = make_mat("GlossyBlackBody", (0.02, 0.02, 0.025, 1.0), roughness=0.12, metallic=0.1)
    mat_purple = make_mat("MattePurpleTop", (0.35, 0.12, 0.45, 1.0), roughness=0.6, metallic=0.0)
    mat_interior = make_mat("DarkInteriorTub", (0.07, 0.07, 0.08, 1.0), roughness=0.25, metallic=0.6)
    mat_wire = make_mat("BlackWireRack", (0.02, 0.02, 0.022, 1.0), roughness=0.35, metallic=0.3)
    mat_accent = make_mat("DarkAccent", (0.05, 0.05, 0.055, 1.0), roughness=0.4, metallic=0.1)
    mat_dispenser = make_mat("DispenserGrey", (0.18, 0.18, 0.20, 1.0), roughness=0.4, metallic=0.0)
    mat_chrome = make_mat("ChromeRail", (0.7, 0.7, 0.72, 1.0), roughness=0.1, metallic=0.9)

    # Build appliance components
    create_body_and_tub(mat_black, mat_interior)
    create_top_counter(mat_purple)
    create_interior_details(mat_accent, mat_chrome)
    create_open_door(mat_black, mat_dispenser, mat_accent)
    build_lower_rack(mat_wire)
    build_upper_rack(mat_wire)
    
    setup_camera_and_lighting()

main()
