import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    bpy.context.scene.cursor.location = (0, 0, 0)

def add_solid_box(bm, x0, x1, y0, y1, z0, z1):
    v = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    faces = [
        bm.faces.new((v[0], v[3], v[2], v[1])),
        bm.faces.new((v[4], v[5], v[6], v[7])),
        bm.faces.new((v[0], v[1], v[5], v[4])),
        bm.faces.new((v[2], v[3], v[7], v[6])),
        bm.faces.new((v[0], v[4], v[7], v[3])),
        bm.faces.new((v[1], v[2], v[6], v[5])),
    ]
    return v, faces

def build_book_bmesh(
    height=0.25,
    depth=0.17,
    thickness=0.035,
    cover_overhang=0.004,
    cover_thickness=0.003,
    spine_curve=0.005,
    num_spine_ribs=4,
    has_bookmark=False,
    bookmark_seed=0
):
    bm = bmesh.new()
    half_t = thickness / 2.0

    # 1. PAGE BLOCK
    pw = half_t - cover_thickness - 0.0012
    py_min = 0.007
    py_max = depth - 0.004
    pz_min = 0.0
    pz_max = height

    pv0 = bm.verts.new((-pw, py_min, pz_min))
    pv1 = bm.verts.new(( pw, py_min, pz_min))
    pv2 = bm.verts.new(( pw, py_max, pz_min))
    pv3 = bm.verts.new((-pw, py_max, pz_min))
    pv4 = bm.verts.new((-pw, py_min, pz_max))
    pv5 = bm.verts.new(( pw, py_min, pz_max))
    pv6 = bm.verts.new(( pw, py_max, pz_max))
    pv7 = bm.verts.new((-pw, py_max, pz_max))

    bm.faces.new((pv0, pv3, pv2, pv1))
    bm.faces.new((pv4, pv5, pv6, pv7))
    bm.faces.new((pv0, pv1, pv5, pv4))
    f_front = bm.faces.new((pv2, pv3, pv7, pv6))
    bm.faces.new((pv0, pv4, pv7, pv3))
    bm.faces.new((pv1, pv2, pv6, pv5))

    # Fore-edge subtle concavity
    bmesh.ops.subdivide_edges(
        bm,
        edges=f_front.edges[:],
        cuts=3,
        use_grid_fill=True
    )
    for v in bm.verts:
        if abs(v.co.y - py_max) < 0.001 and py_min < v.co.y < py_max + 0.001:
            if abs(v.co.z - pz_min) > 0.001 and abs(v.co.z - pz_max) > 0.001:
                cx = v.co.x / pw
                v.co.y -= 0.0035 * (1.0 - cx*cx)

    # 2. HARDCOVER BOARDS
    cz_min = -cover_overhang
    cz_max = height + cover_overhang
    cy_max = depth + cover_overhang
    cy_min_board = 0.010

    lb_x0 = -half_t
    lb_x1 = -half_t + cover_thickness
    rb_x0 = half_t - cover_thickness
    rb_x1 = half_t

    add_solid_box(bm, lb_x0, lb_x1, cy_min_board, cy_max, cz_min, cz_max)
    add_solid_box(bm, rb_x0, rb_x1, cy_min_board, cy_max, cz_min, cz_max)

    # 3. SOLID CURVED SPINE WITH RIBS & GROOVES
    x_segs = 10
    z_segs = 16
    spine_out = []
    spine_in = []

    for zi in range(z_segs + 1):
        zt = zi / z_segs
        z_pos = cz_min + zt * (cz_max - cz_min)
        
        row_o = []
        row_i = []
        for xi in range(x_segs + 1):
            xt = xi / x_segs
            x_pos = -half_t + xt * (2 * half_t)
            
            y_arc = -spine_curve * math.sin(xt * math.pi)
            
            # French groove channels near spine sides
            if 0.08 <= xt <= 0.20:
                y_arc += cover_thickness * 0.55 * math.sin((xt - 0.08) / 0.12 * math.pi)
            elif 0.80 <= xt <= 0.92:
                y_arc += cover_thickness * 0.55 * math.sin((xt - 0.80) / 0.12 * math.pi)

            # Raised spine ribs
            if num_spine_ribs > 0:
                for rib_idx in range(num_spine_ribs):
                    rib_z = (rib_idx + 1) / (num_spine_ribs + 1)
                    z_dist = abs(zt - rib_z)
                    if z_dist < 0.022:
                        y_arc -= 0.0022 * (1.0 - (z_dist / 0.022)**2)

            y_arc_in = y_arc + cover_thickness
            
            v_o = bm.verts.new((x_pos, y_arc, z_pos))
            v_i = bm.verts.new((x_pos, y_arc_in, z_pos))
            row_o.append(v_o)
            row_i.append(v_i)
            
        spine_out.append(row_o)
        spine_in.append(row_i)

    for zi in range(z_segs):
        for xi in range(x_segs):
            bm.faces.new((spine_out[zi][xi], spine_out[zi][xi+1], spine_out[zi+1][xi+1], spine_out[zi+1][xi]))
            bm.faces.new((spine_in[zi][xi+1], spine_in[zi][xi], spine_in[zi+1][xi], spine_in[zi+1][xi+1]))

    for xi in range(x_segs):
        bm.faces.new((spine_out[0][xi], spine_out[0][xi+1], spine_in[0][xi+1], spine_in[0][xi]))
        bm.faces.new((spine_in[z_segs][xi], spine_in[z_segs][xi+1], spine_outer_top := spine_out[z_segs][xi+1], spine_out[z_segs][xi]))

    for zi in range(z_segs):
        bm.faces.new((spine_in[zi][0], spine_out[zi][0], spine_out[zi+1][0], spine_in[zi+1][0]))
        bm.faces.new((spine_out[zi][x_segs], spine_in[zi][x_segs], spine_in[zi+1][x_segs], spine_out[zi+1][x_segs]))

    # 4. HEADBAND & TAILBAND
    for z_pos in [pz_max + 0.001, pz_min - 0.001]:
        hb_w = pw * 0.92
        hb_r = 0.002
        add_solid_box(bm, -hb_w, hb_w, 0.002, 0.007, z_pos - hb_r, z_pos + hb_r)

    # 5. BOOKMARK RIBBON
    if has_bookmark:
        rng = random.Random(bookmark_seed)
        rib_w = 0.005
        x_start = (rng.random() - 0.5) * (pw * 0.8)
        y_start = py_min + 0.01
        z_start = pz_max + 0.002
        
        steps = 14
        prev_v_left = None
        prev_v_right = None
        
        for s in range(steps + 1):
            t = s / steps
            if t < 0.25:
                arc_t = t / 0.25
                curr_x = x_start
                curr_y = y_start + arc_t * 0.04
                curr_z = z_start + math.sin(arc_t * math.pi) * 0.012
            else:
                hang_t = (t - 0.25) / 0.75
                curr_x = x_start + math.sin(hang_t * math.pi * 1.8) * 0.015
                curr_y = y_start + 0.04 + hang_t * (py_max - py_min - 0.02)
                curr_z = (z_start + 0.012) - hang_t * (height * 0.75)
                
            v_l = bm.verts.new((curr_x - rib_w/2, curr_y, curr_z))
            v_r = bm.verts.new((curr_x + rib_w/2, curr_y, curr_z))
            
            if prev_v_left is not None:
                bm.faces.new((prev_v_left, prev_v_right, v_r, v_l))
                
            prev_v_left = v_l
            prev_v_right = v_r

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

clear_scene()

book_configs = [
    {"h": 0.265, "d": 0.175, "t": 0.038, "tilt": -3.0, "yaw": -1.0, "ribs": 5, "bm": True,  "seed": 101},
    {"h": 0.240, "d": 0.165, "t": 0.026, "tilt": -2.0, "yaw":  0.5, "ribs": 0, "bm": False, "seed": 102},
    {"h": 0.275, "d": 0.180, "t": 0.044, "tilt":  0.0, "yaw":  0.0, "ribs": 4, "bm": False, "seed": 103},
    {"h": 0.250, "d": 0.170, "t": 0.030, "tilt":  4.0, "yaw":  1.0, "ribs": 3, "bm": True,  "seed": 104},
    {"h": 0.230, "d": 0.160, "t": 0.036, "tilt":  8.5, "yaw": -0.8, "ribs": 0, "bm": False, "seed": 105},
    {"h": 0.260, "d": 0.172, "t": 0.028, "tilt": 13.0, "yaw":  0.4, "ribs": 4, "bm": False, "seed": 106},
    {"h": 0.220, "d": 0.155, "t": 0.018, "tilt": 16.0, "yaw": -1.2, "ribs": 0, "bm": True,  "seed": 107},
    {"h": 0.245, "d": 0.168, "t": 0.034, "tilt": 18.0, "yaw":  0.6, "ribs": 5, "bm": False, "seed": 108},
    {"h": 0.290, "d": 0.190, "t": 0.052, "tilt": 18.5, "yaw":  0.0, "ribs": 6, "bm": False, "seed": 109},
    {"h": 0.255, "d": 0.170, "t": 0.028, "tilt":  8.0, "yaw": -0.5, "ribs": 3, "bm": True,  "seed": 110},
    {"h": 0.270, "d": 0.178, "t": 0.040, "tilt":  0.0, "yaw":  0.0, "ribs": 4, "bm": False, "seed": 111},
    {"h": 0.235, "d": 0.162, "t": 0.025, "tilt": -4.0, "yaw":  0.5, "ribs": 0, "bm": False, "seed": 112},
]

master_bm = bmesh.new()
curr_x = 0.0

for i, cfg in enumerate(book_configs):
    bm_book = build_book_bmesh(
        height=cfg["h"],
        depth=cfg["d"],
        thickness=cfg["t"],
        cover_overhang=0.004,
        cover_thickness=0.003,
        spine_curve=0.005,
        num_spine_ribs=cfg["ribs"],
        has_bookmark=cfg["bm"],
        bookmark_seed=cfg["seed"]
    )
    
    tilt_rad = math.radians(cfg["tilt"])
    yaw_rad = math.radians(cfg["yaw"])
    rot_mat = Matrix.Rotation(tilt_rad, 4, 'Y') @ Matrix.Rotation(yaw_rad, 4, 'Z')
    bmesh.ops.transform(bm_book, matrix=rot_mat)
    
    bm_book.verts.ensure_lookup_table()
    min_z = min(v.co.z for v in bm_book.verts)
    min_x = min(v.co.x for v in bm_book.verts)
    max_x = max(v.co.x for v in bm_book.verts)
    
    if i == 0:
        x_offset = -min_x
        curr_x = x_offset + (max_x - min_x) * 0.5
    else:
        prev_cfg = book_configs[i-1]
        dx = (prev_cfg["t"] + cfg["t"]) * 0.48 / math.cos(math.radians(max(abs(prev_cfg["tilt"]), abs(cfg["tilt"]))))
        tilt_diff = math.radians(cfg["tilt"] - prev_cfg["tilt"])
        if tilt_diff > 0:
            dx += prev_cfg["h"] * math.sin(tilt_diff) * 0.45
        elif tilt_diff < 0:
            dx += cfg["h"] * math.sin(tilt_diff) * 0.30
        curr_x += dx
        x_offset = curr_x - min_x

    y_jitter = (random.Random(cfg["seed"]).random() - 0.5) * 0.004
    trans_mat = Matrix.Translation((x_offset, y_jitter, -min_z))
    bmesh.ops.transform(bm_book, matrix=trans_mat)
    
    temp_m = bpy.data.meshes.new("temp_book")
    bm_book.to_mesh(temp_m)
    bm_book.free()
    master_bm.from_mesh(temp_m)
    bpy.data.meshes.remove(temp_m)

# Center assembly at world origin
master_bm.verts.ensure_lookup_table()
all_x = [v.co.x for v in master_bm.verts]
all_y = [v.co.y for v in master_bm.verts]
cx = (min(all_x) + max(all_x)) / 2.0
cy = (min(all_y) + max(all_y)) / 2.0

bmesh.ops.transform(master_bm, matrix=Matrix.Translation((-cx, -cy, 0)))

final_mesh = bpy.data.meshes.new("LeaningBooksMesh")
master_bm.to_mesh(final_mesh)
master_bm.free()

final_obj = bpy.data.objects.new("LeaningBooks", final_mesh)
bpy.context.collection.objects.link(final_obj)

bpy.context.view_layer.objects.active = final_obj
final_obj.select_set(True)
bpy.ops.object.shade_smooth()
