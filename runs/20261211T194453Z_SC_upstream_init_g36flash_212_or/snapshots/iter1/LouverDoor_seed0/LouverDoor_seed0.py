import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects, meshes, and materials in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

def create_materials():
    # Frame material: Dark Charcoal
    mat_charcoal = bpy.data.materials.new(name="DarkCharcoal_Frame")
    mat_charcoal.use_nodes = True
    bsdf = mat_charcoal.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.04, 0.045, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        bsdf.inputs["Metallic"].default_value = 0.10

    # Louver material: Rose Gold / Copper
    mat_copper = bpy.data.materials.new(name="RoseGold_Copper")
    mat_copper.use_nodes = True
    bsdf = mat_copper.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.78, 0.40, 0.25, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
        bsdf.inputs["Metallic"].default_value = 0.88

    # Hardware material: Brushed Brass
    mat_brass = bpy.data.materials.new(name="Brushed_Brass")
    mat_brass.use_nodes = True
    bsdf = mat_brass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.65, 0.25, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        bsdf.inputs["Metallic"].default_value = 0.90

    return mat_charcoal, mat_copper, mat_brass

# Vertical offset to center the door around Z=0
Z_OFFSET = -1.15

def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2] + Z_OFFSET
    return res['verts']

def create_outer_frame(mat):
    bm = bmesh.new()
    
    R_outer = 0.54
    R_inner = 0.44
    H_straight = 1.75
    depth = 0.12
    
    # Vertical side posts
    add_box(bm, (-0.49, 0.0, H_straight / 2.0), (R_outer - R_inner, depth, H_straight))
    add_box(bm, ( 0.49, 0.0, H_straight / 2.0), (R_outer - R_inner, depth, H_straight))
    
    # Threshold base sill plate
    add_box(bm, (0.0, 0.0, -0.02), (R_outer * 2.0 + 0.06, depth + 0.04, 0.04))
    
    # Arch top section
    n_seg = 36
    y_min, y_max = -depth / 2.0, depth / 2.0
    
    v_outer_front, v_outer_back = [], []
    v_inner_front, v_inner_back = [], []
    
    for i in range(n_seg + 1):
        angle = math.pi * (1.0 - i / n_seg)
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        
        xo = R_outer * cos_a
        zo = H_straight + R_outer * sin_a + Z_OFFSET
        xi = R_inner * cos_a
        zi = H_straight + R_inner * sin_a + Z_OFFSET
        
        v_outer_front.append(bm.verts.new((xo, y_max, zo)))
        v_outer_back.append(bm.verts.new((xo, y_min, zo)))
        v_inner_front.append(bm.verts.new((xi, y_max, zi)))
        v_inner_back.append(bm.verts.new((xi, y_min, zi)))
        
    bm.verts.ensure_lookup_table()
    
    for i in range(n_seg):
        of1, of2 = v_outer_front[i], v_outer_front[i+1]
        ob1, ob2 = v_outer_back[i], v_outer_back[i+1]
        if1, if2 = v_inner_front[i], v_inner_front[i+1]
        ib1, ib2 = v_inner_back[i], v_inner_back[i+1]
        
        bm.faces.new((of1, if1, if2, of2))
        bm.faces.new((ob2, ib2, ib1, ob1))
        bm.faces.new((of2, ob2, ob1, of1))
        bm.faces.new((if1, ib1, ib2, if2))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("Frame_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Outer_Arch_Frame", mesh)
    obj.data.materials.append(mat)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    return obj

def create_door_leaf_frame(mat):
    bm = bmesh.new()
    
    thickness = 0.046
    stiles_w = 0.095
    R_outer = 0.435
    R_inner = R_outer - stiles_w
    H_straight = 1.75
    
    # Left and Right Stiles
    add_box(bm, (-(R_inner + stiles_w / 2.0), 0.0, H_straight / 2.0), (stiles_w, thickness, H_straight))
    add_box(bm, ( (R_inner + stiles_w / 2.0), 0.0, H_straight / 2.0), (stiles_w, thickness, H_straight))
    
    # Bottom Rail
    add_box(bm, (0.0, 0.0, 0.10), (R_inner * 2.0, thickness, 0.20))
    
    # Middle Rail
    add_box(bm, (0.0, 0.0, 0.95), (R_inner * 2.0, thickness, 0.12))
    
    # Arched Top Rail
    n_seg = 32
    y_min, y_max = -thickness / 2.0, thickness / 2.0
    
    v_of, v_ob, v_if, v_ib = [], [], [], []
    for i in range(n_seg + 1):
        angle = math.pi * (1.0 - i / n_seg)
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        
        xo = R_outer * cos_a
        zo = H_straight + R_outer * sin_a + Z_OFFSET
        xi = R_inner * cos_a
        zi = H_straight + R_inner * sin_a + Z_OFFSET
        
        v_of.append(bm.verts.new((xo, y_max, zo)))
        v_ob.append(bm.verts.new((xo, y_min, zo)))
        v_if.append(bm.verts.new((xi, y_max, zi)))
        v_ib.append(bm.verts.new((xi, y_min, zi)))
        
    bm.verts.ensure_lookup_table()
    
    for i in range(n_seg):
        bm.faces.new((v_of[i], v_if[i], v_if[i+1], v_of[i+1]))
        bm.faces.new((v_ob[i+1], v_ib[i+1], v_ib[i], v_ob[i]))
        bm.faces.new((v_of[i+1], v_ob[i+1], v_ob[i], v_of[i]))
        bm.faces.new((v_if[i], v_ib[i], v_ib[i+1], v_if[i+1]))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("Door_Leaf_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Door_Leaf_Frame", mesh)
    obj.data.materials.append(mat)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    
    return obj

def add_slat(bm, width, z_center, tilt_deg=30.0, depth=0.040, thickness=0.005):
    rad = math.radians(tilt_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    
    half_w = width / 2.0
    half_d = depth / 2.0
    half_t = thickness / 2.0
    
    local_pts = [
        (-half_d, -half_t),
        ( half_d, -half_t),
        ( half_d,  half_t),
        (-half_d,  half_t)
    ]
    
    zc = z_center + Z_OFFSET
    yz_pts = []
    for dy, dz in local_pts:
        ry = dy * cos_a - dz * sin_a
        rz = dy * sin_a + dz * cos_a
        yz_pts.append((ry, zc + rz))
        
    v_left, v_right = [], []
    for y_pos, z_pos in yz_pts:
        v_left.append(bm.verts.new((-half_w, y_pos, z_pos)))
        v_right.append(bm.verts.new((half_w, y_pos, z_pos)))
        
    for i in range(4):
        i_next = (i + 1) % 4
        bm.faces.new((v_left[i], v_right[i], v_right[i_next], v_left[i_next]))
        
    bm.faces.new((v_left[3], v_left[2], v_left[1], v_left[0]))
    bm.faces.new((v_right[0], v_right[1], v_right[2], v_right[3]))

def create_louvers(mat):
    bm = bmesh.new()
    spacing = 0.025
    
    # 1. Lower Rectangular Inset Louvers
    z_min_low = 0.215
    z_max_low = 0.880
    z = z_min_low
    while z <= z_max_low:
        add_slat(bm, width=0.67, z_center=z, tilt_deg=32)
        z += spacing

    # 2. Upper Arched Inset Louvers
    z_min_high = 1.025
    H_straight = 1.75
    R_arch = 0.335
    z_max_high = H_straight + R_arch - 0.02
    
    z = z_min_high
    while z <= z_max_high:
        if z <= H_straight:
            w = 0.67
        else:
            dz = z - H_straight
            if dz >= R_arch:
                break
            half_x = math.sqrt(R_arch * R_arch - dz * dz) - 0.005
            w = max(0.04, half_x * 2.0)
            
        if w > 0.05:
            add_slat(bm, width=w, z_center=z, tilt_deg=32)
            
        z += spacing
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("Louvers_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Copper_Louvers", mesh)
    obj.data.materials.append(mat)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0008
    bev.segments = 2
    
    return obj

def create_hardware(mat):
    bm = bmesh.new()
    
    # Escutcheon Plates and Lever Handles on Front (+Y) and Back (-Y)
    for y_sign in [1.0, -1.0]:
        y_center = y_sign * 0.027
        add_box(bm, (0.36, y_center, 0.95), (0.044, 0.008, 0.22))
        add_box(bm, (0.36, y_center + y_sign * 0.005, 0.905), (0.012, 0.004, 0.03))
        
        # Lever rose mount
        res_rose = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.016, radius2=0.014, depth=0.025
        )
        for v in res_rose['verts']:
            x, y, z = v.co.x, v.co.y, v.co.z
            v.co.x = x + 0.36
            v.co.y = (z * y_sign) + y_center + y_sign * 0.01
            v.co.z = y + 0.985 + Z_OFFSET
            
        # Handle lever
        res_lever = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.01, radius2=0.007, depth=0.12
        )
        for v in res_lever['verts']:
            x, y, z = v.co.x, v.co.y, v.co.z
            v.co.x = -z + 0.30
            v.co.y = y + y_center + y_sign * 0.022
            v.co.z = x + 0.985 + Z_OFFSET
            
    # Hinges along side
    for hz in [0.35, 0.95, 1.55]:
        res_pin = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.01, radius2=0.01, depth=0.09
        )
        for v in res_pin['verts']:
            v.co.x += -0.435
            v.co.z += hz + Z_OFFSET
            
        add_box(bm, (-0.42, 0.0, hz), (0.03, 0.006, 0.07))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("Hardware_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Door_Hardware", mesh)
    obj.data.materials.append(mat)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.001
    bev.segments = 2
    
    return obj

# Generate Materials and Objects
mat_charcoal, mat_copper, mat_brass = create_materials()

frame_obj = create_outer_frame(mat_charcoal)
leaf_obj = create_door_leaf_frame(mat_charcoal)
louvers_obj = create_louvers(mat_copper)
hardware_obj = create_hardware(mat_brass)

# Parent everything to a single root empty
root_obj = bpy.data.objects.new("Louvered_Arched_Door", None)
bpy.context.scene.collection.objects.link(root_obj)

for obj in [frame_obj, leaf_obj, louvers_obj, hardware_obj]:
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = root_obj