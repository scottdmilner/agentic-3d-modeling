import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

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
        
    if bevel_width > 0:
        bmesh.ops.bevel(bm, geom=bm.edges, offset=bevel_width, segments=2)
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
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
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_bar, radius2=r_bar, depth=length, segments=16)
        for v in bm.verts:
            v.co.x += center_x
            v.co.y += bar_y
            v.co.z += center_z
            
        post_z1 = center_z - length * 0.35
        post_z2 = center_z + length * 0.35
        for pz in [post_z1, post_z2]:
            post_bm = bmesh.new()
            bmesh.ops.create_cone(post_bm, cap_ends=True, radius1=r_post, radius2=r_post, depth=standoff, segments=12)
            bmesh.ops.rotate(post_bm, cent=(0,0,0), matrix=Matrix.Rotation(math.pi/2, 4, 'X'), verts=post_bm.verts)
            for v in post_bm.verts:
                v.co.x += center_x
                v.co.y += y_front - standoff/2.0
                v.co.z += pz
            bm.from_mesh(post_bm.to_mesh(bpy.data.meshes.new("tp")))
            post_bm.free()
    else:
        bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_bar, radius2=r_bar, depth=length, segments=16)
        bmesh.ops.rotate(bm, cent=(0,0,0), matrix=Matrix.Rotation(math.pi/2, 4, 'Y'), verts=bm.verts)
        for v in bm.verts:
            v.co.x += center_x
            v.co.y += bar_y
            v.co.z += center_z
            
        post_x1 = center_x - length * 0.35
        post_x2 = center_x + length * 0.35
        for px in [post_x1, post_x2]:
            post_bm = bmesh.new()
            bmesh.ops.create_cone(post_bm, cap_ends=True, radius1=r_post, radius2=r_post, depth=standoff, segments=12)
            bmesh.ops.rotate(post_bm, cent=(0,0,0), matrix=Matrix.Rotation(math.pi/2, 4, 'X'), verts=post_bm.verts)
            for v in post_bm.verts:
                v.co.x += px
                v.co.y += y_front - standoff/2.0
                v.co.z += center_z
            bm.from_mesh(post_bm.to_mesh(bpy.data.meshes.new("tp")))
            post_bm.free()
            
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
    
    # Backing panel
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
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
            
            t_bm = bmesh.new()
            bmesh.ops.create_cube(t_bm, size=1.0)
            tw = x2 - x1
            th = z2 - z1
            cx = (x1 + x2) / 2.0
            cz = (z1 + z2) / 2.0
            
            for v in t_bm.verts:
                v.co.x = cx + v.co.x * tw
                v.co.z = cz + v.co.z * th
                v.co.y = (y_pos - t_depth/2.0) + v.co.y * t_depth
            
            if len(t_bm.edges) > 0:
                bmesh.ops.bevel(t_bm, geom=t_bm.edges, offset=0.0012, segments=1)
            
            bm.from_mesh(t_bm.to_mesh(bpy.data.meshes.new("t")))
            t_bm.free()
            
    mesh = bpy.data.meshes.new("Backsplash_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Backsplash", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_jar(name, x, y, z, r=0.045, h=0.11):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, radius1=r, radius2=r*0.95, depth=h*0.8, segments=24)
    for v in bm.verts:
        v.co.x += x
        v.co.y += y
        v.co.z += z + h*0.4
        
    lid_bm = bmesh.new()
    bmesh.ops.create_cone(lid_bm, cap_ends=True, radius1=r*1.02, radius2=r*0.98, depth=h*0.18, segments=24)
    for v in lid_bm.verts:
        v.co.x += x
        v.co.y += y
        v.co.z += z + h*0.8 + h*0.09
    bm.from_mesh(lid_bm.to_mesh(bpy.data.meshes.new("t")))
    lid_bm.free()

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
        b_bm = bmesh.new()
        bmesh.ops.create_cone(b_bm, cap_ends=True, radius1=r*0.65, radius2=r, depth=h_bowl, segments=24)
        for v in b_bm.verts:
            v.co.x += x
            v.co.y += y
            v.co.z += bz + h_bowl/2.0
        bm.from_mesh(b_bm.to_mesh(bpy.data.meshes.new("t")))
        b_bm.free()
        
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
        
        b_bm = bmesh.new()
        bmesh.ops.create_cube(b_bm, size=1.0)
        cx = curr_x + thick/2.0
        cy = y - depth/2.0
        cz = z + h/2.0
        for v in b_bm.verts:
            v.co.x = cx + v.co.x * thick
            v.co.y = cy + v.co.y * depth
            v.co.z = cz + v.co.z * h
        bm.from_mesh(b_bm.to_mesh(bpy.data.meshes.new("t")))
        b_bm.free()
        curr_x += thick + 0.003
        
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
    Z_counter_bottom = H_toe + H_base_body # 0.86
    H_counter = 0.04
    Z_counter_top = Z_counter_bottom + H_counter # 0.90
    
    H_splash = 0.56
    Z_upper_bottom = Z_counter_top + H_splash # 1.46
    H_upper = 0.80
    Z_upper_top = Z_upper_bottom + H_upper # 2.26
    D_upper = 0.35
    
    # -------------------------------------------------------------
    # 1. BASE CABINET RUN
    # -------------------------------------------------------------
    # Toe Kick
    toe_kick = create_box("Base_ToeKick", (-W/2 + 0.01, -D_base + D_toe_recess, 0.0), (W/2 - 0.01, 0.0, H_toe))
    created_objects.append(toe_kick)
    
    # Carcass Outer
    base_carcass = create_box("Base_Carcass", (-W/2, -D_base, H_toe), (W/2, 0.0, Z_counter_bottom), bevel_width=0.002)
    created_objects.append(base_carcass)
    
    # Front Doors & Drawers Layout (Y_front = -D_base = -0.58)
    door_y = -D_base
    gap = 0.003
    
    # Section 1 (Left: X in [-1.2, -0.6]): 3 Drawers
    sec1_w = 0.60
    sec1_cx = -1.2 + sec1_w / 2.0 # -0.90
    d_w = sec1_w - 2 * gap
    
    # Drawer 1 (Top)
    d1_h = 0.16
    d1_cz = Z_counter_bottom - gap - d1_h/2.0
    d1 = create_shaker_panel("Base_Drawer_L1", sec1_cx, door_y, d1_cz, d_w, d1_h)
    h1 = create_handle("Handle_Base_L1", sec1_cx, door_y - 0.02, d1_cz, length=0.16, is_vertical=False)
    created_objects.extend([d1, h1])
    
    # Drawer 2 (Mid)
    d2_h = 0.27
    d2_cz = d1_cz - d1_h/2.0 - gap - d2_h/2.0
    d2 = create_shaker_panel("Base_Drawer_L2", sec1_cx, door_y, d2_cz, d_w, d2_h)
    h2 = create_handle("Handle_Base_L2", sec1_cx, door_y - 0.02, d2_cz, length=0.16, is_vertical=False)
    created_objects.extend([d2, h2])
    
    # Drawer 3 (Bot)
    d3_h = 0.30
    d3_cz = d2_cz - d2_h/2.0 - gap - d3_h/2.0
    d3 = create_shaker_panel("Base_Drawer_L3", sec1_cx, door_y, d3_cz, d_w, d3_h)
    h3 = create_handle("Handle_Base_L3", sec1_cx, door_y - 0.02, d3_cz, length=0.16, is_vertical=False)
    created_objects.extend([d3, h3])
    
    # Section 2 & 3 (Center: X in [-0.6, 0.6]): Double Doors
    for sec_idx, start_x in enumerate([-0.6, 0.0]):
        sec_w = 0.60
        single_w = (sec_w / 2.0) - 1.5 * gap
        door_h = H_base_body - 2 * gap
        door_cz = H_toe + H_base_body / 2.0
        
        # Left Door
        cx_l = start_x + single_w / 2.0 + gap
        door_l = create_shaker_panel(f"Base_Door_C{sec_idx}_L", cx_l, door_y, door_cz, single_w, door_h)
        han_l = create_handle(f"Handle_Base_C{sec_idx}_L", cx_l + single_w/2.0 - 0.04, door_y - 0.02, door_cz + door_h*0.3, length=0.14, is_vertical=True)
        created_objects.extend([door_l, han_l])
        
        # Right Door
        cx_r = start_x + sec_w - single_w / 2.0 - gap
        door_r = create_shaker_panel(f"Base_Door_C{sec_idx}_R", cx_r, door_y, door_cz, single_w, door_h)
        han_r = create_handle(f"Handle_Base_C{sec_idx}_R", cx_r - single_w/2.0 + 0.04, door_y - 0.02, door_cz + door_h*0.3, length=0.14, is_vertical=True)
        created_objects.extend([door_r, han_r])

    # Section 4 (Right: X in [0.6, 1.2]): 1 Top Drawer + 1 Lower Door
    sec4_w = 0.60
    sec4_cx = 0.6 + sec4_w / 2.0 # 0.90
    
    # Top Drawer
    rd1_h = 0.16
    rd1_cz = Z_counter_bottom - gap - rd1_h/2.0
    rd1 = create_shaker_panel("Base_Drawer_R1", sec4_cx, door_y, rd1_cz, d_w, rd1_h)
    rh1 = create_handle("Handle_Base_R1", sec4_cx, door_y - 0.02, rd1_cz, length=0.16, is_vertical=False)
    created_objects.extend([rd1, rh1])
    
    # Lower Door
    rdoor_h = H_base_body - rd1_h - 3 * gap
    rdoor_cz = H_toe + rdoor_h/2.0 + gap
    rdoor = create_shaker_panel("Base_Door_R2", sec4_cx, door_y, rdoor_cz, d_w, rdoor_h)
    rhan = create_handle("Handle_Base_R2", sec4_cx - d_w/2.0 + 0.04, door_y - 0.02, rdoor_cz + rdoor_h*0.3, length=0.14, is_vertical=True)
    created_objects.extend([rdoor, rhan])

    # -------------------------------------------------------------
    # 2. COUNTERTOP
    # -------------------------------------------------------------
    # Overhang: 0.03m in front, 0.015m on sides
    counter = create_box(
        "Countertop",
        (-W/2 - 0.015, -D_base - 0.03, Z_counter_bottom),
        (W/2 + 0.015, 0.01, Z_counter_top),
        bevel_width=0.006
    )
    created_objects.append(counter)
    
    # Back lip trim
    counter_lip = create_box(
        "Countertop_Lip",
        (-W/2 - 0.015, -0.015, Z_counter_top),
        (W/2 + 0.015, 0.01, Z_counter_top + 0.025),
        bevel_width=0.002
    )
    created_objects.append(counter_lip)

    # -------------------------------------------------------------
    # 3. BACKSPLASH AREA
    # -------------------------------------------------------------
    backsplash = create_backsplash(-W/2, W/2, Z_counter_top + 0.005, Z_upper_bottom - 0.005, y_pos=0.0)
    created_objects.append(backsplash)

    # -------------------------------------------------------------
    # 4. UPPER WALL CABINET UNIT
    # -------------------------------------------------------------
    # Main outer carcass shell
    up_shell = create_box(
        "Upper_Carcass_Shell",
        (-W/2, -D_upper, Z_upper_bottom),
        (W/2, 0.0, Z_upper_top),
        bevel_width=0.002
    )
    created_objects.append(up_shell)
    
    # Inner wall dividers separating closed sides from open center unit
    # Open unit spans from X = -0.6 to 0.6
    div_l = create_box("Upper_Div_Main_L", (-0.609, -D_upper + 0.02, Z_upper_bottom + 0.018), (-0.591, -0.01, Z_upper_top - 0.018))
    div_r = create_box("Upper_Div_Main_R", (0.591, -D_upper + 0.02, Z_upper_bottom + 0.018), (0.609, -0.01, Z_upper_top - 0.018))
    created_objects.extend([div_l, div_r])
    
    # Open Compartment Dividers & Shelves (Center X: -0.6 to 0.6)
    # Vertical subdividers inside open unit at X = -0.2 and X = 0.2
    open_v1 = create_box("Open_Div_V1", (-0.209, -D_upper + 0.025, Z_upper_bottom + 0.018), (-0.191, -0.015, Z_upper_top - 0.018))
    open_v2 = create_box("Open_Div_V2", (0.191, -D_upper + 0.025, Z_upper_bottom + 0.018), (0.209, -0.015, Z_upper_top - 0.018))
    created_objects.extend([open_v1, open_v2])
    
    # Horizontal shelves in 3 open bays
    bays_x = [(-0.591, -0.209), (-0.191, 0.191), (0.209, 0.591)]
    shelf_heights = [Z_upper_bottom + 0.26, Z_upper_bottom + 0.52]
    
    for b_idx, (x_min, x_max) in enumerate(bays_x):
        for s_idx, sh_z in enumerate(shelf_heights):
            sh = create_box(
                f"Open_Shelf_{b_idx}_{s_idx}",
                (x_min + 0.002, -D_upper + 0.025, sh_z - 0.009),
                (x_max - 0.002, -0.015, sh_z + 0.009),
                bevel_width=0.001
            )
            created_objects.append(sh)
            
    # Closed Left Wall Cabinet Door (X in [-1.2, -0.6])
    up_door_w = 0.594
    up_door_h = H_upper - 2 * gap
    up_door_cz = Z_upper_bottom + H_upper/2.0
    
    up_door_l = create_shaker_panel("Upper_Door_Left", -0.90, -D_upper, up_door_cz, up_door_w, up_door_h)
    up_han_l = create_handle("Handle_Upper_Left", -0.64, -D_upper - 0.02, Z_upper_bottom + 0.15, length=0.14, is_vertical=True)
    created_objects.extend([up_door_l, up_han_l])
    
    # Interior shelf for left closed cabinet
    sh_in_l = create_box("Upper_InnerShelf_L", (-1.18, -D_upper + 0.03, Z_upper_bottom + H_upper/2.0 - 0.009), (-0.61, -0.02, Z_upper_bottom + H_upper/2.0 + 0.009))
    created_objects.append(sh_in_l)

    # Closed Right Wall Cabinet Door (X in [0.6, 1.2])
    up_door_r = create_shaker_panel("Upper_Door_Right", 0.90, -D_upper, up_door_cz, up_door_w, up_door_h)
    up_han_r = create_handle("Handle_Upper_Right", 0.64, -D_upper - 0.02, Z_upper_bottom + 0.15, length=0.14, is_vertical=True)
    created_objects.extend([up_door_r, up_han_r])
    
    # Interior shelf for right closed cabinet
    sh_in_r = create_box("Upper_InnerShelf_R", (0.61, -D_upper + 0.03, Z_upper_bottom + H_upper/2.0 - 0.009), (1.18, -0.02, Z_upper_bottom + H_upper/2.0 + 0.009))
    created_objects.append(sh_in_r)

    # -------------------------------------------------------------
    # 5. MOLDINGS & TRIM
    # -------------------------------------------------------------
    # Light Valance / Bottom Trim Rail
    valance = create_box("Upper_Light_Valance", (-W/2 - 0.01, -D_upper - 0.015, Z_upper_bottom - 0.025), (W/2 + 0.01, -D_upper, Z_upper_bottom), bevel_width=0.002)
    created_objects.append(valance)
    
    # Crown Molding Top Trim (2-tiered stepped profile)
    crown_lower = create_box("Crown_Molding_Lower", (-W/2 - 0.015, -D_upper - 0.02, Z_upper_top), (W/2 + 0.015, 0.01, Z_upper_top + 0.025), bevel_width=0.003)
    crown_upper = create_box("Crown_Molding_Upper", (-W/2 - 0.03, -D_upper - 0.04, Z_upper_top + 0.025), (W/2 + 0.03, 0.01, Z_upper_top + 0.06), bevel_width=0.005)
    created_objects.extend([crown_lower, crown_upper])

    # -------------------------------------------------------------
    # 6. OPEN COMPARTMENT ACCESSORIES (DISPLAY PROPS)
    # -------------------------------------------------------------
    # Bay 1 (Left Bay of Open Unit, X ~ -0.40)
    b1_bowls = create_bowl_stack("Prop_Bowls_Bay1", x=-0.40, y=-0.18, z=Z_upper_bottom + 0.018, count=4)
    b1_books = create_books("Prop_Books_Bay1", x_start=-0.56, y=-0.12, z=Z_upper_bottom + 0.26 + 0.009, count=5)
    b1_jar1 = create_jar("Prop_Jar1_Bay1", x=-0.48, y=-0.18, z=Z_upper_bottom + 0.52 + 0.009, r=0.042, h=0.12)
    b1_jar2 = create_jar("Prop_Jar2_Bay1", x=-0.34, y=-0.18, z=Z_upper_bottom + 0.52 + 0.009, r=0.038, h=0.10)
    created_objects.extend([b1_bowls, b1_books, b1_jar1, b1_jar2])
    
    # Bay 2 (Center Bay of Open Unit, X ~ 0.00)
    b2_jar1 = create_jar("Prop_Jar1_Bay2", x=-0.08, y=-0.18, z=Z_upper_bottom + 0.018, r=0.048, h=0.14)
    b2_jar2 = create_jar("Prop_Jar2_Bay2", x=0.08, y=-0.18, z=Z_upper_bottom + 0.018, r=0.042, h=0.11)
    b2_bowls = create_bowl_stack("Prop_Bowls_Bay2", x=0.00, y=-0.18, z=Z_upper_bottom + 0.26 + 0.009, count=5)
    b2_books = create_books("Prop_Books_Bay2", x_start=-0.14, y=-0.12, z=Z_upper_bottom + 0.52 + 0.009, count=4)
    created_objects.extend([b2_jar1, b2_jar2, b2_bowls, b2_books])
    
    # Bay 3 (Right Bay of Open Unit, X ~ 0.40)
    b3_books = create_books("Prop_Books_Bay3", x_start=0.25, y=-0.12, z=Z_upper_bottom + 0.018, count=5)
    b3_jar1 = create_jar("Prop_Jar1_Bay3", x=0.40, y=-0.18, z=Z_upper_bottom + 0.26 + 0.009, r=0.045, h=0.13)
    b3_bowls = create_bowl_stack("Prop_Bowls_Bay3", x=0.40, y=-0.18, z=Z_upper_bottom + 0.52 + 0.009, count=4)
    created_objects.extend([b3_books, b3_jar1, b3_bowls])

    # -------------------------------------------------------------
    # 7. GROUP UNDER ROOT ASSEMBLY
    # -------------------------------------------------------------
    root = bpy.data.objects.new("Kitchen_Cabinet_Arrangement", None)
    bpy.context.collection.objects.link(root)
    
    for obj in created_objects:
        obj.parent = root

build_kitchen_arrangement()
