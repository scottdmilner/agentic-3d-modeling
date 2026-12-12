import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

def generate_x_coords(w):
    hw = w / 2.0
    x_list = [-hw, -hw + 0.002, -hw + 0.005, -hw + 0.015]
    
    flute_centers_left = [-hw + 0.026, -hw + 0.038, -hw + 0.050, -hw + 0.062]
    r_f = 0.0035
    for xc in flute_centers_left:
        for offset in [-r_f, -r_f * 0.5, 0.0, r_f * 0.5, r_f]:
            x_list.append(xc + offset)
            
    x_list.extend([-hw + 0.072, -hw + 0.075, -hw + 0.078])
    x_list.extend([-0.09, -0.04, 0.0, 0.04, 0.09])
    
    neg_pts = list(x_list)
    for x in neg_pts:
        x_list.append(-x)
        
    x_list = sorted(list(set([round(x, 6) for x in x_list])))
    filtered = []
    for x in x_list:
        if not filtered or abs(x - filtered[-1]) > 0.0006:
            filtered.append(x)
    return filtered

def generate_z_coords(h):
    half_h = h / 2.0
    z_list = [-half_h, -half_h + 0.002, -half_h + 0.006, -half_h + 0.015]
    z_list.extend([-half_h + 0.030, -half_h + 0.040, -half_h + 0.048, -half_h + 0.058])
    z_list.extend([-0.45, -0.30, -0.15, 0.0, 0.15, 0.30, 0.45])
    z_list.extend([half_h - 0.058, half_h - 0.048, half_h - 0.040, half_h - 0.030])
    z_list.extend([half_h - 0.015, half_h - 0.006, half_h - 0.002, half_h])
    
    z_list = sorted(list(set([round(z, 6) for z in z_list])))
    filtered = []
    for z in z_list:
        if not filtered or abs(z - filtered[-1]) > 0.001:
            filtered.append(z)
    return filtered

def get_front_y(x, z, w, h, d):
    hw = w / 2.0
    half_h = h / 2.0
    y0 = d / 2.0
    
    margin_x = hw - abs(x)
    margin_z = half_h - abs(z)
    edge_dist = min(margin_x, margin_z)
    if edge_dist < 0.003:
        y0 -= (0.003 - edge_dist) * 0.4
        
    flute_centers = [
        -hw + 0.026, -hw + 0.038, -hw + 0.050, -hw + 0.062,
         hw - 0.062,  hw - 0.050,  hw - 0.038,  hw - 0.026
    ]
    r_f = 0.0038
    max_depth = 0.0018
    
    z_start = -half_h + 0.040
    z_full = -half_h + 0.058
    z_end = half_h - 0.058
    z_stop = half_h - 0.040
    
    if z < z_start or z > z_stop:
        f_z = 0.0
    elif z_start <= z < z_full:
        t = (z - z_start) / (z_full - z_start)
        f_z = t * t * (3.0 - 2.0 * t)
    elif z_full <= z <= z_end:
        f_z = 1.0
    else:
        t = (z_stop - z) / (z_stop - z_end)
        f_z = t * t * (3.0 - 2.0 * t)
        
    for xc in flute_centers:
        dx = abs(x - xc)
        if dx < r_f:
            f_x = math.cos((dx / r_f) * (math.pi / 2.0))
            y0 -= max_depth * f_x * f_z
            
    bead_xc = hw - 0.075
    dx_b = abs(abs(x) - bead_xc)
    if dx_b < 0.0025:
        bead_disp = 0.0006 * math.cos((dx_b / 0.0025) * (math.pi / 2.0))
        y0 += bead_disp
        
    return y0

def build_door_body(bm, w, h, d):
    x_coords = generate_x_coords(w)
    z_coords = generate_z_coords(h)
    
    front_verts = {}
    for j, z in enumerate(z_coords):
        for i, x in enumerate(x_coords):
            y = get_front_y(x, z, w, h, d)
            front_verts[(i, j)] = bm.verts.new((x, y, z))
            
    back_verts = {}
    for j, z in enumerate(z_coords):
        for i, x in enumerate(x_coords):
            y = -d / 2.0
            back_verts[(i, j)] = bm.verts.new((x, y, z))
            
    for j in range(len(z_coords) - 1):
        for i in range(len(x_coords) - 1):
            v1 = front_verts[(i, j)]
            v2 = front_verts[(i, j + 1)]
            v3 = front_verts[(i + 1, j + 1)]
            v4 = front_verts[(i + 1, j)]
            bm.faces.new((v1, v2, v3, v4))
            
    for j in range(len(z_coords) - 1):
        for i in range(len(x_coords) - 1):
            v1 = back_verts[(i, j)]
            v2 = back_verts[(i + 1, j)]
            v3 = back_verts[(i + 1, j + 1)]
            v4 = back_verts[(i, j + 1)]
            bm.faces.new((v1, v2, v3, v4))
            
    for i in range(len(x_coords) - 1):
        v_f1 = front_verts[(i, 0)]
        v_f2 = front_verts[(i + 1, 0)]
        v_b1 = back_verts[(i, 0)]
        v_b2 = back_verts[(i + 1, 0)]
        bm.faces.new((v_f1, v_f2, v_b2, v_b1))
        
    j_max = len(z_coords) - 1
    for i in range(len(x_coords) - 1):
        v_f1 = front_verts[(i, j_max)]
        v_f2 = front_verts[(i + 1, j_max)]
        v_b1 = back_verts[(i, j_max)]
        v_b2 = back_verts[(i + 1, j_max)]
        bm.faces.new((v_f1, v_b1, v_b2, v_f2))
        
    for j in range(len(z_coords) - 1):
        v_f1 = front_verts[(0, j)]
        v_f2 = front_verts[(0, j + 1)]
        v_b1 = back_verts[(0, j)]
        v_b2 = back_verts[(0, j + 1)]
        bm.faces.new((v_f1, v_f2, v_b2, v_b1))
        
    i_max = len(x_coords) - 1
    for j in range(len(z_coords) - 1):
        v_f1 = front_verts[(i_max, j)]
        v_f2 = front_verts[(i_max, j + 1)]
        v_b1 = back_verts[(i_max, j)]
        v_b2 = back_verts[(i_max, j + 1)]
        bm.faces.new((v_f1, v_b1, v_b2, v_f2))

def add_hinge_cups(bm, w, h, d):
    hw = w / 2.0
    half_h = h / 2.0
    hx = -hw + 0.045
    z_positions = [-half_h + 0.14, half_h - 0.14]
    back_y = -d / 2.0
    
    r_cup = 0.0175
    r_flange = 0.0210
    depth = 0.011
    segments = 24
    
    for hz in z_positions:
        floor_y = back_y + depth
        floor_verts = []
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            vx = hx + r_cup * math.cos(angle)
            vz = hz + r_cup * math.sin(angle)
            floor_verts.append(bm.verts.new((vx, floor_y, vz)))
        bm.faces.new(floor_verts)
        
        rim_verts = []
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            vx = hx + r_cup * math.cos(angle)
            vz = hz + r_cup * math.sin(angle)
            rim_verts.append(bm.verts.new((vx, back_y, vz)))
            
        for k in range(segments):
            kn = (k + 1) % segments
            bm.faces.new((floor_verts[k], floor_verts[kn], rim_verts[kn], rim_verts[k]))
            
        flange_verts = []
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            vx = hx + r_flange * math.cos(angle)
            vz = hz + r_flange * math.sin(angle)
            flange_verts.append(bm.verts.new((vx, back_y - 0.0008, vz)))
            
        for k in range(segments):
            kn = (k + 1) % segments
            bm.faces.new((rim_verts[k], rim_verts[kn], flange_verts[kn], flange_verts[k]))
            
        arm_w, arm_h, arm_d = 0.010, 0.024, 0.006
        arm_v = []
        for dx in [-arm_w / 2, arm_w / 2]:
            for dz in [-arm_h / 2, arm_h / 2]:
                arm_v.append(bm.verts.new((hx + dx, floor_y - arm_d, hz + dz)))
                arm_v.append(bm.verts.new((hx + dx, floor_y, hz + dz)))
        bmesh.ops.convex_hull(bm, input=arm_v)

def add_edge_pull_handle(bm, w, h, d):
    hw = w / 2.0
    x_pos = hw
    z_center = 0.0
    length = 0.14
    z_min = z_center - length / 2.0
    z_max = z_center + length / 2.0
    
    profile_2d = [
        (x_pos - 0.006, d / 2.0 + 0.0012),
        (x_pos + 0.005, d / 2.0 + 0.0012),
        (x_pos + 0.007, d / 2.0 - 0.0008),
        (x_pos + 0.004, d / 2.0 - 0.0024),
        (x_pos - 0.001, d / 2.0 - 0.0030),
        (x_pos - 0.003, d / 2.0 - 0.0010),
        (x_pos - 0.006, d / 2.0 + 0.0002),
    ]
    
    z_slices = [z_min, z_min + 0.004, z_max - 0.004, z_max]
    rings = []
    
    for idx, z in enumerate(z_slices):
        ring = []
        scale = 0.85 if idx in (0, 3) else 1.0
        c_x, c_y = x_pos, d / 2.0
        for px, py in profile_2d:
            vx = c_x + (px - c_x) * scale
            vy = c_y + (py - c_y) * scale
            ring.append(bm.verts.new((vx, vy, z)))
        rings.append(ring)
        
    n_p = len(profile_2d)
    for r in range(len(z_slices) - 1):
        ring1 = rings[r]
        ring2 = rings[r + 1]
        for k in range(n_p):
            kn = (k + 1) % n_p
            bm.faces.new((ring1[k], ring1[kn], ring2[kn], ring2[k]))
            
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

def add_corner_bumpers(bm, w, h, d):
    hw = w / 2.0
    half_h = h / 2.0
    r = 0.0045
    h_b = 0.0016
    back_y = -d / 2.0
    
    positions = [
        (-hw + 0.016, -half_h + 0.016),
        (hw - 0.016, -half_h + 0.016),
        (-hw + 0.016, half_h - 0.016),
        (hw - 0.016, half_h - 0.016),
    ]
    
    for bx, bz in positions:
        b_verts = []
        for k in range(12):
            ang = 2.0 * math.pi * k / 12
            vx = bx + r * math.cos(ang)
            vz = bz + r * math.sin(ang)
            b_verts.append(bm.verts.new((vx, back_y - h_b, vz)))
        bm.faces.new(b_verts)

def main():
    clear_scene()
    
    w = 0.42
    h = 1.28
    d = 0.022
    
    bm = bmesh.new()
    
    build_door_body(bm, w, h, d)
    add_hinge_cups(bm, w, h, d)
    add_edge_pull_handle(bm, w, h, d)
    add_corner_bumpers(bm, w, h, d)
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new("Cabinet_Door_Panel_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0008
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

main()
