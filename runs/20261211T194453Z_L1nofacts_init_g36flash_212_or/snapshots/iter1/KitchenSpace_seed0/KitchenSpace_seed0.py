import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_box(name, min_pt, max_pt, bevel_width=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    dx = max_pt[0] - min_pt[0]
    dy = max_pt[1] - min_pt[1]
    dz = max_pt[2] - min_pt[2]
    cx = (min_pt[0] + max_pt[0]) / 2.0
    cy = (min_pt[1] + max_pt[1]) / 2.0
    cz = (min_pt[2] + max_pt[2]) / 2.0
    
    for v in bm.verts:
        v.co.x = cx + v.co.x * dx
        v.co.y = cy + v.co.y * dy
        v.co.z = cz + v.co.z * dz
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = 2
        
    return obj

def create_shaker_panel(name, center_x, y_front, center_z, width, height, thickness=0.02, frame_w=0.05, inset_d=0.008):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x = center_x + v.co.x * width
        v.co.z = center_z + v.co.z * height
        v.co.y = (y_front - thickness/2.0) + v.co.y * thickness
        
    bm.normal_update()
    
    front_face = None
    for f in bm.faces:
        if f.normal.y < -0.8:
            front_face = f
            break
            
    if front_face:
        res = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=frame_w, use_even_offset=True)
        if res and 'faces' in res and len(res['faces']) > 0:
            inner_face = res['faces'][0]
            bmesh.ops.translate(bm, vec=(0, inset_d, 0), verts=inner_face.verts)
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    
    return obj

def create_handle(name, center_x, y_front, center_z, length=0.14, is_vertical=True):
    bm = bmesh.new()
    r_bar = 0.006
    r_post = 0.004
    standoff = 0.03
    bar_y = y_front - standoff
    
    if is_vertical:
        res_bar = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_bar, radius2=r_bar, depth=length, segments=16)
        for v in res_bar['verts']:
            v.co.x += center_x
            v.co.y += bar_y
            v.co.z += center_z
            
        post_z1 = center_z - length * 0.35
        post_z2 = center_z + length * 0.35
        for pz in [post_z1, post_z2]:
            res_p = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_post, radius2=r_post, depth=standoff, segments=12)
            mat_p = Matrix.Translation((center_x, y_front - standoff/2.0, pz)) @ Matrix.Rotation(math.pi/2, 4, 'X')
            bmesh.ops.transform(bm, matrix=mat_p, verts=res_p['verts'])
    else:
        res_bar = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_bar, radius2=r_bar, depth=length, segments=16)
        mat_bar = Matrix.Translation((center_x, bar_y, center_z)) @ Matrix.Rotation(math.pi/2, 4, 'Y')
        bmesh.ops.transform(bm, matrix=mat_bar, verts=res_bar['verts'])
            
        post_x1 = center_x - length * 0.35
        post_x2 = center_x + length * 0.35
        for px in [post_x1, post_x2]:
            res_p = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_post, radius2=r_post, depth=standoff, segments=12)
            mat_p = Matrix.Translation((px, y_front - standoff/2.0, center_z)) @ Matrix.Rotation(math.pi/2, 4, 'X')
            bmesh.ops.transform(bm, matrix=mat_p, verts=res_p['verts'])
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0008
    bev.segments = 2
    return obj

def create_backsplash(x_min, x_max, z_min, z_max, y_pos):
    bm = bmesh.new()
    
    w_total = x_max - x_min
    h_total = z_max - z_min
    
    res_b = bmesh.ops.create_cube(bm, size=1.0)
    for v in res_b['verts']:
        v.co.x = x_min + (v.co.x + 0.5) * w_total
        v.co.z = z_min + (v.co.z + 0.5) * h_total
        v.co.y = y_pos + (v.co.y + 0.5) * 0.005
        
    tile_w = 0.147
    tile_h = 0.072
    gap = 0.003
    t_depth = 0.006
    
    rows = int(h_total / (tile_h + gap)) + 1
    cols = int(w_total / (tile_w + gap)) + 2
    
    for r in range(rows):
        z_center = z_min + r * (tile_h + gap) + tile_h/2.0
        if z_center - tile_h/2.0 < z_min - 0.01 or z_center + tile_h/2.0 > z_max + 0.01:
            continue
        
        x_offset = (tile_w / 2.0) if (r % 2 == 1) else 0.0
        
        for c in range(-1, cols):
            x_center = x_min + c * (tile_w + gap) + x_offset + tile_w/2.0
            
            x1 = max(x_min, x_center - tile_w/2.0)
            x2 = min(x_max, x_center + tile_w/2.0)
            if (x2 - x1) < 0.02:
                continue
            
            z1 = max(z_min, z_center - tile_h/2.0)
            z2 = min(z_max, z_center + tile_h/2.0)
            if (z2 - z1) < 0.01:
                continue
            
            res_t = bmesh.ops.create_cube(bm, size=1.0)
            tw = x2 - x1
            th = z2 - z1
            cx = (x1 + x2) / 2.0
            cz = (z1 + z2) / 2.0
            
            for v in res_t['verts']:
                v.co.x = cx + v.co.x * tw
                v.co.z = cz + v.co.z * th
                v.co.y = (y_pos - t_depth/2.0) + v.co.y * t_depth
            
    mesh = bpy.data.meshes.new("Backsplash_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Backsplash", mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.001
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(60)
    
    return obj

def create_jar(name, x, y, z, r=0.045, h=0.11):
    bm = bmesh.new()
    res1 = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r, radius2=r*0.95, depth=h*0.8, segments=24)
    for v in res1['verts']:
        v.co.x += x
        v.co.y += y
        v.co.z += z + h*0.4
        
    res2 = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r*1.02, radius2=r*0.98, depth=h*0.18, segments=24)
    for v in res2['verts']:
        v.co.x += x
        v.co.y += y
        v.co.z += z + h*0.8 + h*0.09

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_bowl_stack(name, x, y, z, count=4):
    bm = bmesh.new()
    r = 0.065
    h_bowl = 0.038
    for i in range(count):
        bz = z + i * 0.024
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r*0.65, radius2=r, depth=h_bowl, segments=24)
        for v in res['verts']:
            v.co.x += x
            v.co.y += y
            v.co.z += bz + h_bowl/2.0
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_books(name, x_start, y, z, count=4):
    bm = bmesh.new()
    curr_x = x_start
    rng = random.Random(101)
    for i in range(count):
        thick = rng.uniform(0.022, 0.032)
        h = rng.uniform(0.14, 0.18)
        depth = rng.uniform(0.16, 0.20)
        
        res = bmesh.ops.create_cube(bm, size=1.0)
        cx = curr_x + thick/2.0
        cy = y - depth/2.0
        cz = z + h/2.0
        for v in res['verts']:
            v.co.x = cx + v.co.x * thick
            v.co.y = cy + v.co.y * depth
            v.co.z = cz + v.co.z * h
        curr_x += thick + 0.003
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_mug(name, x, y, z, r=0.035, h=0.08):
    bm = bmesh.new()
    res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r, radius2=r, depth=h, segments=20)
    for v in res['verts']:
        v.co.x += x
        v.co.y += y
        v.co.z += z + h/2.0
        
    res_h = bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.005, radius2=0.005, depth=h*0.5, segments=8)
    mat = Matrix.Translation((x + r + 0.01, y, z + h/2.0))
    bmesh.ops.transform(bm, matrix=mat, verts=res_h['verts'])
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def build_kitchen_arrangement():
    clear_scene()
    
    created_objects = []
    
    # Global Dimensions
    W = 2.40
    D_base = 0.58
    H_toe = 0.10
    D_toe_recess = 0.07
    H_base_body = 0.76
    Z_counter_bottom = H_toe + H_base_body
    H_counter = 0.04
    Z_counter_top = Z_counter_bottom + H_counter
    
    H_splash = 0.56
    Z_upper_bottom = Z_counter_top + H_splash
    H_upper = 0.80
    Z_upper_top = Z_upper_bottom + H_upper
    D_upper = 0.35
    
    # 1. BASE CABINET RUN
    toe_kick = create_box("Base_ToeKick", (-W/2 + 0.01, -D_base + D_toe_recess, 0.0), (W/2 - 0.01, 0.0, H_toe))
    created_objects.append(toe_kick)
    
    base_carcass = create_box("Base_Carcass", (-W/2, -D_base, H_toe), (W/2, 0.0, Z_counter_bottom), bevel_width=0.002)
    created_objects.append(base_carcass)
    
    door_y = -D_base
    gap = 0.003
    
    # Section 1 (Left): Drawers
    sec1_w = 0.60
    sec1_cx = -1.2 + sec1_w / 2.0
    d_w = sec1_w - 2 * gap
    
    d1_h = 0.16
    d1_cz = Z_counter_bottom - gap - d1_h/2.0
    d1 = create_shaker_panel("Base_Drawer_L1", sec1_cx, door_y, d1_cz, d_w, d1_h)
    h1 = create_handle("Handle_Base_L1", sec1_cx, door_y - 0.02, d1_cz, length=0.16, is_vertical=False)
    created_objects.extend([d1, h1])
    
    d2_h = 0.27
    d2_cz = d1_cz - d1_h/2.0 - gap - d2_h/2.0
    d2 = create_shaker_panel("Base_Drawer_L2", sec1_cx, door_y, d2_cz, d_w, d2_h)
    h2 = create_handle("Handle_Base_L2", sec1_cx, door_y - 0.02, d2_cz, length=0.16, is_vertical=False)
    created_objects.extend([d2, h2])
    
    d3_h = 0.30
    d3_cz = d2_cz - d2_h/2.0 - gap - d3_h/2.0
    d3 = create_shaker_panel("Base_Drawer_L3", sec1_cx, door_y, d3_cz, d_w, d3_h)
    h3 = create_handle("Handle_Base_L3", sec1_cx, door_y - 0.02, d3_cz, length=0.16, is_vertical=False)
    created_objects.extend([d3, h3])
    
    # Section 2 & 3 (Center): Double Doors
    for sec_idx, start_x in enumerate([-0.6, 0.0]):
        sec_w = 0.60
        single_w = (sec_w / 2.0) - 1.5 * gap
        door_h = H_base_body - 2 * gap
        door_cz = H_toe + H_base_body / 2.0
        
        cx_l = start_x + single_w / 2.0 + gap
        door_l = create_shaker_panel(f"Base_Door_C{sec_idx}_L", cx_l, door_y, door_cz, single_w, door_h)
        han_l = create_handle(f"Handle_Base_C{sec_idx}_L", cx_l + single_w/2.0 - 0.04, door_y - 0.02, door_cz + door_h*0.3, length=0.14, is_vertical=True)
        created_objects.extend([door_l, han_l])
        
        cx_r = start_x + sec_w - single_w / 2.0 - gap
        door_r = create_shaker_panel(f"Base_Door_C{sec_idx}_R", cx_r, door_y, door_cz, single_w, door_h)
        han_r = create_handle(f"Handle_Base_C{sec_idx}_R", cx_r - single_w/2.0 + 0.04, door_y - 0.02, door_cz + door_h*0.3, length=0.14, is_vertical=True)
        created_objects.extend([door_r, han_r])

    # Section 4 (Right): Top Drawer + Lower Door
    sec4_w = 0.60
    sec4_cx = 0.6 + sec4_w / 2.0
    
    rd1_h = 0.16
    rd1_cz = Z_counter_bottom - gap - rd1_h/2.0
    rd1 = create_shaker_panel("Base_Drawer_R1", sec4_cx, door_y, rd1_cz, d_w, rd1_h)
    rh1 = create_handle("Handle_Base_R1", sec4_cx, door_y - 0.02, rd1_cz, length=0.16, is_vertical=False)
    created_objects.extend([rd1, rh1])
    
    rdoor_h = H_base_body - rd1_h - 3 * gap
    rdoor_cz = H_toe + rdoor_h/2.0 + gap
    rdoor = create_shaker_panel("Base_Door_R2", sec4_cx, door_y, rdoor_cz, d_w, rdoor_h)
    rhan = create_handle("Handle_Base_R2", sec4_cx - d_w/2.0 + 0.04, door_y - 0.02, rdoor_cz + rdoor_h*0.3, length=0.14, is_vertical=True)
    created_objects.extend([rdoor, rhan])

    # 2. COUNTERTOP
    counter = create_box(
        "Countertop",
        (-W/2 - 0.015, -D_base - 0.03, Z_counter_bottom),
        (W/2 + 0.015, 0.01, Z_counter_top),
        bevel_width=0.006
    )
    created_objects.append(counter)
    
    counter_lip = create_box(
        "Countertop_Lip",
        (-W/2 - 0.015, -0.015, Z_counter_top),
        (W/2 + 0.015, 0.01, Z_counter_top + 0.025),
        bevel_width=0.002
    )
    created_objects.append(counter_lip)

    # 3. BACKSPLASH AREA
    backsplash = create_backsplash(-W/2, W/2, Z_counter_top + 0.005, Z_upper_bottom - 0.005, y_pos=0.0)
    created_objects.append(backsplash)

    # 4. UPPER WALL CABINET UNIT (OPEN COMPARTMENT FRAME)
    t = 0.02
    
    # Outer frame panels for open upper cabinet
    up_back = create_box("Upper_Back_Panel", (-W/2, -0.015, Z_upper_bottom), (W/2, 0.0, Z_upper_top))
    up_top = create_box("Upper_Top_Panel", (-W/2, -D_upper, Z_upper_top - t), (W/2, 0.0, Z_upper_top), bevel_width=0.001)
    up_bot = create_box("Upper_Bottom_Panel", (-W/2, -D_upper, Z_upper_bottom), (W/2, 0.0, Z_upper_bottom + t), bevel_width=0.001)
    up_left = create_box("Upper_Left_Panel", (-W/2, -D_upper, Z_upper_bottom + t), (-W/2 + t, 0.0, Z_upper_top - t), bevel_width=0.001)
    up_right = create_box("Upper_Right_Panel", (W/2 - t, -D_upper, Z_upper_bottom + t), (W/2, 0.0, Z_upper_top - t), bevel_width=0.001)
    created_objects.extend([up_back, up_top, up_bot, up_left, up_right])
    
    # Internal vertical dividers forming 4 distinct open bays
    div1 = create_box("Upper_Div_1", (-0.61, -D_upper + 0.01, Z_upper_bottom + t), (-0.59, -0.015, Z_upper_top - t), bevel_width=0.001)
    div2 = create_box("Upper_Div_2", (-0.01, -D_upper + 0.01, Z_upper_bottom + t), (0.01, -0.015, Z_upper_top - t), bevel_width=0.001)
    div3 = create_box("Upper_Div_3", (0.59, -D_upper + 0.01, Z_upper_bottom + t), (0.61, -0.015, Z_upper_top - t), bevel_width=0.001)
    created_objects.extend([div1, div2, div3])
    
    # Open Bay Horizontal Shelves
    # Bay 0: [-1.18, -0.61]
    sh0_1 = create_box("Shelf_Bay0_1", (-1.178, -D_upper + 0.015, Z_upper_bottom + 0.26 - 0.009), (-0.612, -0.018, Z_upper_bottom + 0.26 + 0.009), bevel_width=0.001)
    sh0_2 = create_box("Shelf_Bay0_2", (-1.178, -D_upper + 0.015, Z_upper_bottom + 0.52 - 0.009), (-0.612, -0.018, Z_upper_bottom + 0.52 + 0.009), bevel_width=0.001)
    
    # Bay 1: [-0.59, -0.01]
    sh1_1 = create_box("Shelf_Bay1_1", (-0.588, -D_upper + 0.015, Z_upper_bottom + 0.38 - 0.009), (-0.012, -0.018, Z_upper_bottom + 0.38 + 0.009), bevel_width=0.001)
    
    # Bay 2: [0.01, 0.59]
    sh2_1 = create_box("Shelf_Bay2_1", (0.012, -D_upper + 0.015, Z_upper_bottom + 0.26 - 0.009), (0.588, -0.018, Z_upper_bottom + 0.26 + 0.009), bevel_width=0.001)
    sh2_2 = create_box("Shelf_Bay2_2", (0.012, -D_upper + 0.015, Z_upper_bottom + 0.52 - 0.009), (0.588, -0.018, Z_upper_bottom + 0.52 + 0.009), bevel_width=0.001)
    
    # Bay 3: [0.61, 1.18]
    sh3_1 = create_box("Shelf_Bay3_1", (0.612, -D_upper + 0.015, Z_upper_bottom + 0.26 - 0.009), (1.178, -0.018, Z_upper_bottom + 0.26 + 0.009), bevel_width=0.001)
    sh3_2 = create_box("Shelf_Bay3_2", (0.612, -D_upper + 0.015, Z_upper_bottom + 0.52 - 0.009), (1.178, -0.018, Z_upper_bottom + 0.52 + 0.009), bevel_width=0.001)
    
    created_objects.extend([sh0_1, sh0_2, sh1_1, sh2_1, sh2_2, sh3_1, sh3_2])

    # 5. MOLDINGS & TRIM
    valance = create_box("Upper_Light_Valance", (-W/2 - 0.01, -D_upper - 0.015, Z_upper_bottom - 0.025), (W/2 + 0.01, -D_upper, Z_upper_bottom), bevel_width=0.002)
    created_objects.append(valance)
    
    crown_lower = create_box("Crown_Molding_Lower", (-W/2 - 0.015, -D_upper - 0.02, Z_upper_top), (W/2 + 0.015, 0.01, Z_upper_top + 0.025), bevel_width=0.003)
    crown_upper = create_box("Crown_Molding_Upper", (-W/2 - 0.03, -D_upper - 0.04, Z_upper_top + 0.025), (W/2 + 0.03, 0.01, Z_upper_top + 0.06), bevel_width=0.005)
    created_objects.extend([crown_lower, crown_upper])

    # 6. DISPLAY PROPS IN OPEN COMPARTMENTS
    y_prop = -D_upper + 0.16
    
    # Bay 0 Props
    p0_bowls = create_bowl_stack("Prop_Bowls_Bay0", x=-1.00, y=y_prop, z=Z_upper_bottom + t, count=4)
    p0_jar = create_jar("Prop_Jar_Bay0", x=-0.75, y=y_prop, z=Z_upper_bottom + t, r=0.045, h=0.13)
    p0_books = create_books("Prop_Books_Bay0", x_start=-1.14, y=-0.12, z=Z_upper_bottom + 0.26 + 0.009, count=5)
    p0_mug1 = create_mug("Prop_Mug1_Bay0", x=-0.80, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009)
    p0_mug2 = create_mug("Prop_Mug2_Bay0", x=-0.70, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009)
    p0_jar1 = create_jar("Prop_Jar1_Bay0", x=-1.02, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.038, h=0.11)
    p0_jar2 = create_jar("Prop_Jar2_Bay0", x=-0.88, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.042, h=0.12)
    p0_jar3 = create_jar("Prop_Jar3_Bay0", x=-0.74, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.035, h=0.10)
    created_objects.extend([p0_bowls, p0_jar, p0_books, p0_mug1, p0_mug2, p0_jar1, p0_jar2, p0_jar3])
    
    # Bay 1 Props (Tall center-left compartment)
    p1_jar = create_jar("Prop_TallJar_Bay1", x=-0.42, y=y_prop, z=Z_upper_bottom + t, r=0.052, h=0.18)
    p1_bowls = create_bowl_stack("Prop_Bowls_Bay1", x=-0.20, y=y_prop, z=Z_upper_bottom + t, count=5)
    p1_books = create_books("Prop_Books_Bay1", x_start=-0.52, y=-0.12, z=Z_upper_bottom + 0.38 + 0.009, count=5)
    p1_jar2 = create_jar("Prop_Jar2_Bay1", x=-0.18, y=y_prop, z=Z_upper_bottom + 0.38 + 0.009, r=0.045, h=0.13)
    created_objects.extend([p1_jar, p1_bowls, p1_books, p1_jar2])
    
    # Bay 2 Props
    p2_jar1 = create_jar("Prop_Jar1_Bay2", x=0.15, y=y_prop, z=Z_upper_bottom + t, r=0.048, h=0.14)
    p2_jar2 = create_jar("Prop_Jar2_Bay2", x=0.28, y=y_prop, z=Z_upper_bottom + t, r=0.042, h=0.11)
    p2_bowls = create_bowl_stack("Prop_Bowls_Bay2", x=0.45, y=y_prop, z=Z_upper_bottom + t, count=4)
    p2_mug1 = create_mug("Prop_Mug1_Bay2", x=0.12, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009)
    p2_mug2 = create_mug("Prop_Mug2_Bay2", x=0.22, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009)
    p2_books = create_books("Prop_Books_Bay2", x_start=0.34, y=-0.12, z=Z_upper_bottom + 0.26 + 0.009, count=4)
    p2_spices1 = create_jar("Prop_Spice1_Bay2", x=0.12, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.032, h=0.09)
    p2_spices2 = create_jar("Prop_Spice2_Bay2", x=0.24, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.032, h=0.09)
    p2_spices3 = create_jar("Prop_Spice3_Bay2", x=0.36, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.032, h=0.09)
    p2_spices4 = create_jar("Prop_Spice4_Bay2", x=0.48, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, r=0.032, h=0.09)
    created_objects.extend([p2_jar1, p2_jar2, p2_bowls, p2_mug1, p2_mug2, p2_books, p2_spices1, p2_spices2, p2_spices3, p2_spices4])
    
    # Bay 3 Props
    p3_books = create_books("Prop_Books_Bay3", x_start=0.68, y=-0.12, z=Z_upper_bottom + t, count=5)
    p3_bowls1 = create_bowl_stack("Prop_Bowls1_Bay3", x=1.02, y=y_prop, z=Z_upper_bottom + t, count=4)
    p3_jar1 = create_jar("Prop_Jar1_Bay3", x=0.75, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009, r=0.042, h=0.12)
    p3_jar2 = create_jar("Prop_Jar2_Bay3", x=0.90, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009, r=0.045, h=0.13)
    p3_jar3 = create_jar("Prop_Jar3_Bay3", x=1.05, y=y_prop, z=Z_upper_bottom + 0.26 + 0.009, r=0.038, h=0.10)
    p3_bowls2 = create_bowl_stack("Prop_Bowls2_Bay3", x=0.75, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009, count=4)
    p3_mug1 = create_mug("Prop_Mug1_Bay3", x=0.98, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009)
    p3_mug2 = create_mug("Prop_Mug2_Bay3", x=1.08, y=y_prop, z=Z_upper_bottom + 0.52 + 0.009)
    created_objects.extend([p3_books, p3_bowls1, p3_jar1, p3_jar2, p3_jar3, p3_bowls2, p3_mug1, p3_mug2])

    # 7. GROUP UNDER ROOT ASSEMBLY
    root = bpy.data.objects.new("Kitchen_Cabinet_Arrangement", None)
    bpy.context.collection.objects.link(root)
    
    for obj in created_objects:
        obj.parent = root

build_kitchen_arrangement()