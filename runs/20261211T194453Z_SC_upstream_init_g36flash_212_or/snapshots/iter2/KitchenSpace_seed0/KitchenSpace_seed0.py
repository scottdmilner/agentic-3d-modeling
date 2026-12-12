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

def add_box(bm, min_pt, max_pt):
    x1, y1, z1 = min_pt
    x2, y2, z2 = max_pt
    dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
    cx, cy, cz = (x1 + x2) / 2.0, (y1 + y2) / 2.0, (z1 + z2) / 2.0
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x = cx + v.co.x * dx
        v.co.y = cy + v.co.y * dy
        v.co.z = cz + v.co.z * dz
    return res['verts']

def add_shaker_panel(bm, min_pt, max_pt, frame_w=0.045, inset_d=0.01):
    x1, y1, z1 = min_pt
    x2, y2, z2 = max_pt
    dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
    cx, cy, cz = (x1 + x2) / 2.0, (y1 + y2) / 2.0, (z1 + z2) / 2.0
    
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    for v in verts:
        v.co.x = cx + v.co.x * dx
        v.co.y = cy + v.co.y * dy
        v.co.z = cz + v.co.z * dz
        
    front_face = None
    for f in bm.faces:
        if f.normal.y < -0.8 and all(v in verts for v in f.verts):
            front_face = f
            break
            
    if front_face:
        inset_res = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=frame_w, use_even_offset=True)
        if inset_res and 'faces' in inset_res and inset_res['faces']:
            inner_face = inset_res['faces'][0]
            bmesh.ops.translate(bm, vec=(0, inset_d, 0), verts=inner_face.verts)

def add_handle(bm, x, y, z, length=0.14, is_vertical=True):
    r_bar = 0.006
    r_post = 0.004
    standoff = 0.028
    bar_y = y - standoff
    
    if is_vertical:
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_bar, radius2=r_bar, depth=length, segments=12)
        for v in res['verts']:
            v.co.x += x
            v.co.y += bar_y
            v.co.z += z
        for pz in [z - length * 0.35, z + length * 0.35]:
            p_res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_post, radius2=r_post, depth=standoff, segments=8)
            mat = Matrix.Translation((x, y - standoff / 2.0, pz)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
            bmesh.ops.transform(bm, matrix=mat, verts=p_res['verts'])
    else:
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_bar, radius2=r_bar, depth=length, segments=12)
        mat_bar = Matrix.Translation((x, bar_y, z)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        bmesh.ops.transform(bm, matrix=mat_bar, verts=res['verts'])
        for px in [x - length * 0.35, x + length * 0.35]:
            p_res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_post, radius2=r_post, depth=standoff, segments=8)
            mat = Matrix.Translation((px, y - standoff / 2.0, z)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
            bmesh.ops.transform(bm, matrix=mat, verts=p_res['verts'])

def add_backsplash(bm, min_pt, max_pt):
    x1, y_back, z1 = min_pt
    x2, y_front, z2 = max_pt
    
    add_box(bm, (x1, y_back, z1), (x2, y_front, z2))
    
    tile_w = 0.148
    tile_h = 0.072
    gap = 0.003
    t_depth = 0.005
    
    width = x2 - x1
    height = z2 - z1
    
    rows = int(height / (tile_h + gap)) + 1
    cols = int(width / (tile_w + gap)) + 2
    
    for r in range(rows):
        cz = z1 + r * (tile_h + gap) + tile_h / 2.0
        tz1 = max(z1, cz - tile_h / 2.0)
        tz2 = min(z2, cz + tile_h / 2.0)
        if tz2 - tz1 < 0.015:
            continue
            
        x_shift = (tile_w / 2.0) if (r % 2 == 1) else 0.0
        
        for c in range(-1, cols):
            cx = x1 + c * (tile_w + gap) + x_shift + tile_w / 2.0
            tx1 = max(x1, cx - tile_w / 2.0)
            tx2 = min(x2, cx + tile_w / 2.0)
            if tx2 - tx1 < 0.02:
                continue
                
            add_box(bm, (tx1, y_front - t_depth, tz1), (tx2, y_front, tz2))

def add_bowl_stack(bm, cx, cy, cz_bottom, count=4):
    r_base = 0.038
    r_top = 0.065
    h_bowl = 0.035
    spacing = 0.02
    for i in range(count):
        bz = cz_bottom + i * spacing
        res = bmesh.ops.create_cone(bm, cap_ends=True, radius1=r_base, radius2=r_top, depth=h_bowl, segments=16)
        for v in res['verts']:
            v.co.x += cx
            v.co.y += cy
            v.co.z += bz + h_bowl / 2.0

def add_jar(bm, cx, cy, cz_bottom, radius=0.04, height=0.11):
    res1 = bmesh.ops.create_cone(bm, cap_ends=True, radius1=radius, radius2=radius * 0.95, depth=height * 0.8, segments=16)
    for v in res1['verts']:
        v.co.x += cx
        v.co.y += cy
        v.co.z += cz_bottom + height * 0.4
    res2 = bmesh.ops.create_cone(bm, cap_ends=True, radius1=radius * 1.02, radius2=radius * 0.96, depth=height * 0.18, segments=16)
    for v in res2['verts']:
        v.co.x += cx
        v.co.y += cy
        v.co.z += cz_bottom + height * 0.89

def add_books(bm, start_x, cy, cz_bottom, count=4):
    curr_x = start_x
    widths = [0.025, 0.030, 0.022, 0.028, 0.032]
    heights = [0.15, 0.17, 0.14, 0.16, 0.18]
    depths = [0.16, 0.18, 0.15, 0.17, 0.19]
    for i in range(count):
        w = widths[i % len(widths)]
        h = heights[i % len(heights)]
        d = depths[i % len(depths)]
        add_box(bm, (curr_x, cy - d, cz_bottom), (curr_x + w, cy, cz_bottom + h))
        curr_x += w + 0.004

def create_kitchen():
    clear_scene()
    
    bm = bmesh.new()
    
    # Global Layout Variables
    W = 2.40
    D_base = 0.58
    D_upper = 0.35
    
    # Z levels relative to center origin
    Z_floor = -1.05
    H_toe = 0.10
    Z_base_bot = Z_floor + H_toe
    H_base = 0.76
    Z_counter_bot = Z_base_bot + H_base
    H_counter = 0.04
    Z_counter_top = Z_counter_bot + H_counter
    H_splash = 0.53
    Z_upper_bot = Z_counter_top + H_splash
    H_upper = 0.80
    Z_upper_top = Z_upper_bot + H_upper
    
    gap = 0.003
    
    # 1. BASE CABINET RUN
    add_box(bm, (-W/2 + 0.02, -D_base + 0.07, Z_floor), (W/2 - 0.02, 0.0, Z_base_bot))
    add_box(bm, (-W/2, -D_base, Z_base_bot), (W/2, 0.0, Z_counter_bot))
    
    door_y = -D_base
    
    # Module 1 (Left): 3 Drawers
    m1_w = 0.59
    m1_cx = -W/2 + m1_w / 2.0 + 0.005
    d_w = m1_w - 2 * gap
    
    d1_h = 0.16
    d1_z = Z_counter_bot - gap - d1_h / 2.0
    add_shaker_panel(bm, (m1_cx - d_w/2, door_y - 0.02, d1_z - d1_h/2), (m1_cx + d_w/2, door_y, d1_z + d1_h/2))
    add_handle(bm, m1_cx, door_y - 0.02, d1_z, length=0.16, is_vertical=False)
    
    d2_h = 0.27
    d2_z = d1_z - d1_h/2 - gap - d2_h/2
    add_shaker_panel(bm, (m1_cx - d_w/2, door_y - 0.02, d2_z - d2_h/2), (m1_cx + d_w/2, door_y, d2_z + d2_h/2))
    add_handle(bm, m1_cx, door_y - 0.02, d2_z, length=0.16, is_vertical=False)
    
    d3_h = 0.29
    d3_z = d2_z - d2_h/2 - gap - d3_h/2
    add_shaker_panel(bm, (m1_cx - d_w/2, door_y - 0.02, d3_z - d3_h/2), (m1_cx + d_w/2, door_y, d3_z + d3_h/2))
    add_handle(bm, m1_cx, door_y - 0.02, d3_z, length=0.16, is_vertical=False)
    
    # Modules 2 & 3 (Center): Double Doors
    for start_x in [-0.60, 0.0]:
        sec_w = 0.60
        single_w = (sec_w / 2.0) - 1.5 * gap
        door_h = H_base - 2 * gap
        door_z = Z_base_bot + H_base / 2.0
        
        cx_l = start_x + single_w / 2.0 + gap
        add_shaker_panel(bm, (cx_l - single_w/2, door_y - 0.02, door_z - door_h/2), (cx_l + single_w/2, door_y, door_z + door_h/2))
        add_handle(bm, cx_l + single_w/2 - 0.04, door_y - 0.02, door_z + door_h * 0.25, length=0.14, is_vertical=True)
        
        cx_r = start_x + sec_w - single_w / 2.0 - gap
        add_shaker_panel(bm, (cx_r - single_w/2, door_y - 0.02, door_z - door_h/2), (cx_r + single_w/2, door_y, door_z + door_h/2))
        add_handle(bm, cx_r - single_w/2 + 0.04, door_y - 0.02, door_z + door_h * 0.25, length=0.14, is_vertical=True)

    # Module 4 (Right): Top Drawer + Lower Door
    m4_cx = 0.60 + m1_w / 2.0 + 0.005
    rd1_h = 0.16
    rd1_z = Z_counter_bot - gap - rd1_h / 2.0
    add_shaker_panel(bm, (m4_cx - d_w/2, door_y - 0.02, rd1_z - rd1_h/2), (m4_cx + d_w/2, door_y, rd1_z + rd1_h/2))
    add_handle(bm, m4_cx, door_y - 0.02, rd1_z, length=0.16, is_vertical=False)
    
    rdoor_h = H_base - rd1_h - 3 * gap
    rdoor_z = Z_base_bot + rdoor_h / 2.0 + gap
    add_shaker_panel(bm, (m4_cx - d_w/2, door_y - 0.02, rdoor_z - rdoor_h/2), (m4_cx + d_w/2, door_y, rdoor_z + rdoor_h/2))
    add_handle(bm, m4_cx - d_w/2 + 0.04, door_y - 0.02, rdoor_z + rdoor_h * 0.25, length=0.14, is_vertical=True)

    # 2. COUNTERTOP
    add_box(bm, (-W/2 - 0.025, -D_base - 0.025, Z_counter_bot), (W/2 + 0.025, 0.01, Z_counter_top))
    add_box(bm, (-W/2 - 0.025, -0.015, Z_counter_top), (W/2 + 0.025, 0.01, Z_counter_top + 0.025))

    # 3. BACKSPLASH AREA
    add_backsplash(bm, (-W/2, -0.01, Z_counter_top + 0.005), (W/2, 0.0, Z_upper_bot - 0.005))

    # 4. UPPER WALL CABINET UNIT (HOLLOW CARCASS)
    p_thick = 0.018
    up_y_front = -D_upper
    
    add_box(bm, (-W/2, -p_thick, Z_upper_bot), (W/2, 0.0, Z_upper_top))
    add_box(bm, (-W/2, up_y_front, Z_upper_top - p_thick), (W/2, -p_thick, Z_upper_top))
    add_box(bm, (-W/2, up_y_front, Z_upper_bot), (W/2, -p_thick, Z_upper_bot + p_thick))
    add_box(bm, (-W/2, up_y_front, Z_upper_bot + p_thick), (-W/2 + p_thick, -p_thick, Z_upper_top - p_thick))
    add_box(bm, (W/2 - p_thick, up_y_front, Z_upper_bot + p_thick), (W/2, -p_thick, Z_upper_top - p_thick))
    
    # Internal vertical dividers
    add_box(bm, (-0.60 - p_thick/2, up_y_front, Z_upper_bot + p_thick), (-0.60 + p_thick/2, -p_thick, Z_upper_top - p_thick))
    add_box(bm, (0.60 - p_thick/2, up_y_front, Z_upper_bot + p_thick), (0.60 + p_thick/2, -p_thick, Z_upper_top - p_thick))
    add_box(bm, (-p_thick/2, up_y_front + 0.01, Z_upper_bot + p_thick), (p_thick/2, -p_thick, Z_upper_top - p_thick))
    
    # Shelves in central open compartments
    sh1_z = Z_upper_bot + 0.26
    sh2_z = Z_upper_bot + 0.52
    
    add_box(bm, (-0.60 + p_thick/2, up_y_front + 0.01, sh1_z - p_thick/2), (-p_thick/2, -p_thick, sh1_z + p_thick/2))
    add_box(bm, (-0.60 + p_thick/2, up_y_front + 0.01, sh2_z - p_thick/2), (-p_thick/2, -p_thick, sh2_z + p_thick/2))
    add_box(bm, (p_thick/2, up_y_front + 0.01, sh1_z - p_thick/2), (0.60 - p_thick/2, -p_thick, sh1_z + p_thick/2))
    add_box(bm, (p_thick/2, up_y_front + 0.01, sh2_z - p_thick/2), (0.60 - p_thick/2, -p_thick, sh2_z + p_thick/2))
    
    # Interior shelves in closed outer bays
    add_box(bm, (-W/2 + p_thick, up_y_front + 0.02, Z_upper_bot + H_upper/2 - p_thick/2), (-0.60 - p_thick/2, -p_thick, Z_upper_bot + H_upper/2 + p_thick/2))
    add_box(bm, (0.60 + p_thick/2, up_y_front + 0.02, Z_upper_bot + H_upper/2 - p_thick/2), (W/2 - p_thick, -p_thick, Z_upper_bot + H_upper/2 + p_thick/2))
    
    # Upper Outer Doors
    up_door_h = H_upper - 2 * gap
    up_door_z = Z_upper_bot + H_upper / 2.0
    
    up_l_w = 0.60 - p_thick/2 - gap
    up_l_cx = -W/2 + p_thick + up_l_w / 2.0
    add_shaker_panel(bm, (up_l_cx - up_l_w/2, up_y_front - 0.02, up_door_z - up_door_h/2), (up_l_cx + up_l_w/2, up_y_front, up_door_z + up_door_h/2))
    add_handle(bm, up_l_cx + up_l_w/2 - 0.04, up_y_front - 0.02, Z_upper_bot + 0.15, length=0.14, is_vertical=True)
    
    up_r_w = 0.60 - p_thick/2 - gap
    up_r_cx = W/2 - p_thick - up_r_w / 2.0
    add_shaker_panel(bm, (up_r_cx - up_r_w/2, up_y_front - 0.02, up_door_z - up_door_h/2), (up_r_cx + up_r_w/2, up_y_front, up_door_z + up_door_h/2))
    add_handle(bm, up_r_cx - up_r_w/2 + 0.04, up_y_front - 0.02, Z_upper_bot + 0.15, length=0.14, is_vertical=True)

    # Molding and Valance
    add_box(bm, (-W/2 - 0.01, up_y_front - 0.015, Z_upper_bot - 0.025), (W/2 + 0.01, up_y_front, Z_upper_bot))
    add_box(bm, (-W/2 - 0.015, up_y_front - 0.02, Z_upper_top), (W/2 + 0.015, 0.01, Z_upper_top + 0.025))
    add_box(bm, (-W/2 - 0.03, up_y_front - 0.04, Z_upper_top + 0.025), (W/2 + 0.03, 0.01, Z_upper_top + 0.055))

    # 5. DISPLAY PROPS IN OPEN COMPARTMENTS
    add_bowl_stack(bm, cx=-0.30, cy=-0.18, cz_bottom=Z_upper_bot + p_thick, count=4)
    add_books(bm, start_x=-0.52, cy=-0.10, cz_bottom=sh1_z + p_thick/2, count=5)
    add_jar(bm, cx=-0.42, cy=-0.18, cz_bottom=sh2_z + p_thick/2, radius=0.042, height=0.12)
    add_jar(bm, cx=-0.18, cy=-0.18, cz_bottom=sh2_z + p_thick/2, radius=0.038, height=0.10)
    
    add_jar(bm, cx=0.18, cy=-0.18, cz_bottom=Z_upper_bot + p_thick, radius=0.045, height=0.13)
    add_jar(bm, cx=0.42, cy=-0.18, cz_bottom=Z_upper_bot + p_thick, radius=0.038, height=0.11)
    add_bowl_stack(bm, cx=0.30, cy=-0.18, cz_bottom=sh1_z + p_thick/2, count=5)
    add_books(bm, start_x=0.12, cy=-0.10, cz_bottom=sh2_z + p_thick/2, count=5)

    # 6. CONVERT TO MESH OBJECT
    mesh = bpy.data.meshes.new("Kitchen_Cabinet_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Kitchen_Cabinet_Arrangement", mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(60)

create_kitchen()