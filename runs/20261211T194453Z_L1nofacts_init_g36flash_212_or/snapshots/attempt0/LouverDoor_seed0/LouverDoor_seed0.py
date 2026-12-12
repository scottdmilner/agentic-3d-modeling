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
    nodes = mat_charcoal.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.03, 0.035, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        bsdf.inputs["Metallic"].default_value = 0.1

    # Louver material: Rose Gold / Copper
    mat_copper = bpy.data.materials.new(name="RoseGold_Copper")
    mat_copper.use_nodes = True
    nodes = mat_copper.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.76, 0.38, 0.24, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        bsdf.inputs["Metallic"].default_value = 0.88

    # Hardware material: Warm Brushed Brass
    mat_brass = bpy.data.materials.new(name="Brushed_Brass")
    mat_brass.use_nodes = True
    nodes = mat_brass.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.82, 0.62, 0.28, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
        bsdf.inputs["Metallic"].default_value = 0.9

    return mat_charcoal, mat_copper, mat_brass

def create_arch_frame(mat_charcoal):
    R_out = 0.55
    R_in = 0.46
    H_straight = 1.78
    
    # 2D Profile in local (u, v) space (u = radial inward, v = thickness/Y)
    profile_2d = [
        (0.000, -0.060),
        (0.000,  0.060),
        (0.015,  0.060),
        (0.020,  0.050),
        (0.065,  0.050),
        (0.070,  0.025),
        (0.090,  0.025),
        (0.090, -0.025),
        (0.065, -0.025),
        (0.065, -0.050),
        (0.020, -0.050),
        (0.015, -0.060),
    ]
    
    path = []
    n_post = 12
    # Left post
    for i in range(n_post):
        z = H_straight * (i / n_post)
        path.append((Vector((-R_out, 0.0, z)), Vector((1.0, 0.0, 0.0))))
        
    # Arch arc
    n_arch = 40
    for i in range(n_arch + 1):
        theta = math.pi * (1.0 - i / n_arch)
        x = R_out * math.cos(theta)
        z = H_straight + R_out * math.sin(theta)
        nor = Vector((-math.cos(theta), 0.0, -math.sin(theta)))
        path.append((Vector((x, 0.0, z)), nor))
        
    # Right post
    for i in range(1, n_post + 1):
        z = H_straight * (1.0 - i / n_post)
        path.append((Vector((R_out, 0.0, z)), Vector((-1.0, 0.0, 0.0))))
        
    bm = bmesh.new()
    grid_verts = []
    binormal = Vector((0.0, 1.0, 0.0))
    
    for pt, nor in path:
        row = []
        for u, v in profile_2d:
            pos = pt + nor * u + binormal * v
            v_mesh = bm.verts.new(pos)
            row.append(v_mesh)
        grid_verts.append(row)
        
    bm.verts.ensure_lookup_table()
    num_rings = len(grid_verts)
    num_prof = len(profile_2d)
    
    for r in range(num_rings - 1):
        r1, r2 = grid_verts[r], grid_verts[r + 1]
        for p in range(num_prof):
            p_next = (p + 1) % num_prof
            bm.faces.new((r1[p], r1[p_next], r2[p_next], r2[p]))
            
    bm.faces.new(grid_verts[0][::-1])
    bm.faces.new(grid_verts[-1])
    
    for f in bm.faces:
        f.smooth = True
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("Frame_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Door_Outer_Frame", mesh)
    obj.data.materials.append(mat_charcoal)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    
    return obj

def create_door_leaf(mat_charcoal):
    bm = bmesh.new()
    
    def add_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
        sub_bm = bmesh.new()
        bmesh.ops.create_cube(sub_bm, size=1.0)
        sx, sy, sz = x_max - x_min, y_max - y_min, z_max - z_min
        cx, cy, cz = (x_min + x_max) * 0.5, (y_min + y_max) * 0.5, (z_min + z_max) * 0.5
        bmesh.ops.scale(sub_bm, vec=(sx, sy, sz), verts=sub_bm.verts)
        bmesh.ops.translate(sub_bm, vec=(cx, cy, cz), verts=sub_bm.verts)
        bm.from_mesh(sub_bm.to_mesh())
        sub_bm.free()

    # Door Stiles and Horizontal Rails
    y_m, y_p = -0.022, 0.022
    add_box(bm, -0.455, -0.335, y_m, y_p, 0.0, 1.78)  # Left stile
    add_box(bm,  0.335,  0.455, y_m, y_p, 0.0, 1.78)  # Right stile
    add_box(bm, -0.335,  0.335, y_m, y_p, 0.0, 0.18)  # Bottom rail
    add_box(bm, -0.335,  0.335, y_m, y_p, 0.92, 1.06) # Middle rail

    # Top Arched Rail Ring
    n_seg = 32
    H_straight = 1.78
    outer_f, outer_b, inner_f, inner_b = [], [], [], []
    
    for i in range(n_seg + 1):
        t = math.pi * (1.0 - i / n_seg)
        cos_t, sin_t = math.cos(t), math.sin(t)
        xo, zo = 0.455 * cos_t, H_straight + 0.455 * sin_t
        xi, zi = 0.335 * cos_t, H_straight + 0.335 * sin_t
        
        outer_f.append(bm.verts.new((xo, y_p, zo)))
        outer_b.append(bm.verts.new((xo, y_m, zo)))
        inner_f.append(bm.verts.new((xi, y_p, zi)))
        inner_b.append(bm.verts.new((xi, y_m, zi)))
        
    bm.verts.ensure_lookup_table()
    
    for i in range(n_seg):
        of1, of2 = outer_f[i], outer_f[i+1]
        ob1, ob2 = outer_b[i], outer_b[i+1]
        if1, if2 = inner_f[i], inner_f[i+1]
        ib1, ib2 = inner_b[i], inner_b[i+1]
        
        bm.faces.new((of1, if1, if2, of2))
        bm.faces.new((ob2, ib2, ib1, ob1))
        bm.faces.new((of2, ob2, ob1, of1))
        bm.faces.new((if1, ib1, ib2, if2))
        
    for f in bm.faces:
        f.smooth = True
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("Door_Leaf_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Door_Leaf_Frame", mesh)
    obj.data.materials.append(mat_charcoal)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0025
    bev.segments = 2
    
    return obj

def create_louvers(mat_copper):
    bm = bmesh.new()
    
    slat_depth = 0.046
    slat_thick = 0.006
    slat_tilt = math.radians(32)
    slat_spacing = 0.030
    
    cos_t, sin_t = math.cos(slat_tilt), math.sin(slat_tilt)
    d2, t2 = slat_depth * 0.5, slat_thick * 0.5
    local_pts = [(-d2, -t2), (d2, -t2), (d2, t2), (-d2, t2)]
    
    def add_slat(x_min, x_max, z_center):
        yz_pts = []
        for dy, dz in local_pts:
            ry = dy * cos_t - dz * sin_t
            rz = dy * sin_t + dz * cos_t
            yz_pts.append((ry, z_center + rz))
            
        v_left, v_right = [], []
        for y_pos, z_pos in yz_pts:
            v_left.append(bm.verts.new((x_min, y_pos, z_pos)))
            v_right.append(bm.verts.new((x_max, y_pos, z_pos)))
            
        for i in range(4):
            i_next = (i + 1) % 4
            bm.faces.new((v_left[i], v_right[i], v_right[i_next], v_left[i_next]))
            
        bm.faces.new(v_left[::-1])
        bm.faces.new(v_right)

    # 1. Lower Rectangular Inset Louvers
    z = 0.20 + slat_spacing * 0.5
    z_end_low = 0.90
    while z <= z_end_low:
        add_slat(-0.333, 0.333, z)
        z += slat_spacing

    # 2. Upper Arched Inset Louvers
    z = 1.08 + slat_spacing * 0.5
    H_straight = 1.78
    R_arch = 0.333
    z_top_max = H_straight + R_arch - 0.015
    
    while z <= z_top_max:
        if z <= H_straight:
            x_half = 0.333
        else:
            dz = z - H_straight
            if dz >= R_arch:
                break
            x_half = math.sqrt(R_arch * R_arch - dz * dz) - 0.003
            
        if x_half > 0.03:
            add_slat(-x_half, x_half, z)
            
        z += slat_spacing

    for f in bm.faces:
        f.smooth = True

    bm.normal_update()
    mesh = bpy.data.meshes.new("Louvers_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Copper_Louvers", mesh)
    obj.data.materials.append(mat_copper)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0008
    bev.segments = 2
    
    return obj

def create_hardware(mat_brass):
    bm = bmesh.new()
    
    # Escutcheon Plates & Handles
    def add_escutcheon(y_pos, y_sign):
        # Base Plate
        sub_bm = bmesh.new()
        bmesh.ops.create_cube(sub_bm, size=1.0)
        bmesh.ops.scale(sub_bm, vec=(0.042, 0.008, 0.24), verts=sub_bm.verts)
        bmesh.ops.translate(sub_bm, vec=(0.39, y_pos, 0.99), verts=sub_bm.verts)
        bm.from_mesh(sub_bm.to_mesh())
        sub_bm.free()
        
        # Handle Hub Rose
        hub_bm = bmesh.new()
        bmesh.ops.create_cone(hub_bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.016, radius2=0.014, depth=0.025)
        rot_y = Matrix.Rotation(math.radians(90 * y_sign), 4, 'X')
        bmesh.ops.transform(hub_bm, matrix=rot_y, verts=hub_bm.verts)
        bmesh.ops.translate(hub_bm, vec=(0.39, y_pos + 0.015 * y_sign, 1.03), verts=hub_bm.verts)
        bm.from_mesh(hub_bm.to_mesh())
        hub_bm.free()
        
        # Handle Lever
        lever_bm = bmesh.new()
        bmesh.ops.create_cone(lever_bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.009, radius2=0.007, depth=0.12)
        rot_l = Matrix.Rotation(math.radians(-90), 4, 'Y')
        bmesh.ops.transform(lever_bm, matrix=rot_l, verts=lever_bm.verts)
        bmesh.ops.translate(lever_bm, vec=(0.33, y_pos + 0.025 * y_sign, 1.03), verts=lever_bm.verts)
        bm.from_mesh(lever_bm.to_mesh())
        lever_bm.free()

    add_escutcheon(0.026, 1.0)
    add_escutcheon(-0.026, -1.0)

    # Architectural Hinges
    for hz in [0.32, 0.99, 1.62]:
        pin_bm = bmesh.new()
        bmesh.ops.create_cone(pin_bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.009, radius2=0.009, depth=0.09)
        bmesh.ops.translate(pin_bm, vec=(-0.458, 0.0, hz), verts=pin_bm.verts)
        bm.from_mesh(pin_bm.to_mesh())
        pin_bm.free()
        
        plate_bm = bmesh.new()
        bmesh.ops.create_cube(plate_bm, size=1.0)
        bmesh.ops.scale(plate_bm, vec=(0.04, 0.004, 0.07), verts=plate_bm.verts)
        bmesh.ops.translate(plate_bm, vec=(-0.44, 0.0, hz), verts=plate_bm.verts)
        bm.from_mesh(plate_bm.to_mesh())
        plate_bm.free()

    # Threshold Sill Plate
    sill_bm = bmesh.new()
    bmesh.ops.create_cube(sill_bm, size=1.0)
    bmesh.ops.scale(sill_bm, vec=(1.12, 0.15, 0.02), verts=sill_bm.verts)
    bmesh.ops.translate(sill_bm, vec=(0.0, 0.0, 0.01), verts=sill_bm.verts)
    bm.from_mesh(sill_bm.to_mesh())
    sill_bm.free()

    for f in bm.faces:
        f.smooth = True

    bm.normal_update()
    mesh = bpy.data.meshes.new("Hardware_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Door_Hardware", mesh)
    obj.data.materials.append(mat_brass)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0012
    bev.segments = 2
    
    return obj

# Execute Model Generation
mat_charcoal, mat_copper, mat_brass = create_materials()

frame_obj = create_arch_frame(mat_charcoal)
leaf_obj = create_door_leaf(mat_charcoal)
louvers_obj = create_louvers(mat_copper)
hardware_obj = create_hardware(mat_brass)

# Create Root Assembly Holder
root_obj = bpy.data.objects.new("Louvered_Arched_Door", None)
bpy.context.scene.collection.objects.link(root_obj)

for obj in [frame_obj, leaf_obj, louvers_obj, hardware_obj]:
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = root_obj
