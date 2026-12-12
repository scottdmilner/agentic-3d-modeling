import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

def trunk_radius(z):
    if z < 0.8:
        t = z / 0.8
        return 0.52 * (1.0 - t)**1.8 + 0.28 * t
    elif z < 3.2:
        t = (z - 0.8) / 2.4
        return 0.28 - 0.03 * t
    elif z <= 5.4:
        t = (z - 3.2) / 2.2
        return 0.25 + 0.20 * math.sin(t * math.pi)
    elif z <= 6.6:
        t = (z - 5.4) / 1.2
        return 0.25 - 0.04 * math.sin(t * math.pi * 0.5)
    else:
        t = (z - 6.6) / 0.6
        return 0.21 + 0.09 * t

def trunk_ridge(z, angle):
    ring_freq = 16.0
    ring_val = math.sin(z * ring_freq * math.pi * 2.0)
    ridge = 0.016 * math.pow(max(0.0, ring_val), 0.5)
    noise = 0.004 * math.sin(angle * 6.0 + z * 4.0) + 0.003 * math.cos(angle * 10.0)
    return ridge + noise

def add_stub_to_bmesh(bm, pos, normal, scale=1.0, tilt_angle=0.3):
    z_axis = normal.normalized()
    up = Vector((0, 0, 1))
    x_axis = up.cross(z_axis)
    if x_axis.length < 1e-4:
        x_axis = Vector((1, 0, 0))
    else:
        x_axis.normalize()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot_tilt = Matrix.Rotation(tilt_angle, 3, x_axis)
    z_dir = rot_tilt @ z_axis
    y_dir = rot_tilt @ y_axis
    
    w = 0.05 * scale
    h = 0.03 * scale
    l = (0.20 + random.uniform(-0.02, 0.04)) * scale
    
    b0 = pos - x_axis * w - y_axis * h
    b1 = pos + x_axis * w - y_axis * h
    b2 = pos + x_axis * w + y_axis * h
    b3 = pos - x_axis * w + y_axis * h
    
    tip_center = pos + z_dir * l
    t0 = tip_center - x_axis * (w * 0.7) - y_axis * (h * 0.2)
    t1 = tip_center - x_axis * (w * 0.2) + y_axis * (h * 0.4)
    t2 = tip_center - y_axis * (h * 0.1)
    t3 = tip_center + x_axis * (w * 0.2) + y_axis * (h * 0.4)
    t4 = tip_center + x_axis * (w * 0.7) - y_axis * (h * 0.2)
    
    v_b0 = bm.verts.new(b0)
    v_b1 = bm.verts.new(b1)
    v_b2 = bm.verts.new(b2)
    v_b3 = bm.verts.new(b3)
    
    v_t0 = bm.verts.new(t0)
    v_t1 = bm.verts.new(t1)
    v_t2 = bm.verts.new(t2)
    v_t3 = bm.verts.new(t3)
    v_t4 = bm.verts.new(t4)
    
    faces = [
        bm.faces.new([v_b0, v_b1, v_t4, v_t0]),
        bm.faces.new([v_b3, v_b2, v_t3, v_t1]),
        bm.faces.new([v_b0, v_b3, v_t1, v_t0]),
        bm.faces.new([v_b1, v_b2, v_t3, v_t4]),
        bm.faces.new([v_t0, v_t1, v_t2]),
        bm.faces.new([v_t2, v_t3, v_t4]),
        bm.faces.new([v_t0, v_t2, v_t4]),
    ]
    for f in faces:
        f.smooth = True

def create_trunk_and_stubs():
    bm = bmesh.new()
    height = 7.2
    n_rings = 160
    n_rad = 32
    
    ring_verts = []
    for i in range(n_rings + 1):
        z = (i / n_rings) * height
        r_base = trunk_radius(z)
        current_ring = []
        for j in range(n_rad):
            ang = (j / n_rad) * math.pi * 2.0
            r = r_base + trunk_ridge(z, ang)
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)
        
    for i in range(n_rings):
        for j in range(n_rad):
            j_next = (j + 1) % n_rad
            v1 = ring_verts[i][j]
            v2 = ring_verts[i][j_next]
            v3 = ring_verts[i+1][j_next]
            v4 = ring_verts[i+1][j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.smooth = True
            
    bm.faces.new(ring_verts[0])
    bm.faces.new(reversed(ring_verts[-1]))
    
    # Add fibrous stubs on bulge
    num_stubs = 260
    z_min, z_max = 3.1, 5.4
    golden_angle = 137.507764 * math.pi / 180.0
    
    for i in range(num_stubs):
        t = i / float(num_stubs)
        z = z_min + t * (z_max - z_min)
        ang = i * golden_angle + random.uniform(-0.05, 0.05)
        
        r = trunk_radius(z) + trunk_ridge(z, ang)
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        pos = Vector((x, y, z))
        
        normal = Vector((math.cos(ang), math.sin(ang), 0.08)).normalized()
        bulge_factor = math.sin(t * math.pi)
        scale = 0.65 + 0.65 * bulge_factor + random.uniform(-0.08, 0.08)
        tilt = (t - 0.25) * 0.45 + random.uniform(-0.08, 0.08)
        
        add_stub_to_bmesh(bm, pos, normal, scale=scale, tilt_angle=tilt)
        
    # Add collar stubs just below crown
    for i in range(45):
        t = i / 45.0
        z = 6.4 + t * 0.35
        ang = i * golden_angle
        r = trunk_radius(z)
        pos = Vector((r * math.cos(ang), r * math.sin(ang), z))
        normal = Vector((math.cos(ang), math.sin(ang), -0.3)).normalized()
        add_stub_to_bmesh(bm, pos, normal, scale=0.75, tilt_angle=-0.4)
        
    return bm

def create_frond_bmesh(petiole_len=1.8, blade_rad=1.3, num_segs=24, spread_deg=145):
    bm = bmesh.new()
    num_p_steps = 10
    pet_verts_left = []
    pet_verts_right = []
    pet_verts_bottom = []
    
    spread_rad = math.radians(spread_deg)
    
    for i in range(num_p_steps + 1):
        t = i / num_p_steps
        y = t * petiole_len
        z = 0.28 * math.sin(t * math.pi * 0.65)
        width = 0.04 * (1.0 - 0.45 * t)
        depth = 0.03 * (1.0 - 0.35 * t)
        
        v_l = bm.verts.new(( -width, y, z ))
        v_r = bm.verts.new((  width, y, z ))
        v_b = bm.verts.new(( 0.0, y, z - depth ))
        
        pet_verts_left.append(v_l)
        pet_verts_right.append(v_r)
        pet_verts_bottom.append(v_b)
        
    for i in range(num_p_steps):
        f1 = bm.faces.new([pet_verts_left[i], pet_verts_right[i], pet_verts_right[i+1], pet_verts_left[i+1]])
        f2 = bm.faces.new([pet_verts_left[i], pet_verts_left[i+1], pet_verts_bottom[i+1], pet_verts_bottom[i]])
        f3 = bm.faces.new([pet_verts_right[i], pet_verts_bottom[i], pet_verts_bottom[i+1], pet_verts_right[i+1]])
        f1.smooth = f2.smooth = f3.smooth = True
        
    center_y = petiole_len
    center_z = 0.28 * math.sin(math.pi * 0.65)
    
    r_in = 0.07
    r_split = blade_rad * 0.42
    r_out = blade_rad
    
    angle_start = -spread_rad / 2.0
    angle_step = spread_rad / num_segs
    
    web_in_verts = []
    web_mid_verts = []
    fold_amp = 0.045
    
    for i in range(num_segs + 1):
        ang = angle_start + i * angle_step
        z_fold = fold_amp if (i % 2 == 0) else -fold_amp
        dx = math.sin(ang)
        dy = math.cos(ang)
        
        dome_in = -0.04 * (dx**2)
        dome_mid = -0.10 * (dx**2)
        
        p_in = Vector((dx * r_in, center_y + dy * r_in, center_z + z_fold * 0.5 + dome_in))
        p_mid = Vector((dx * r_split, center_y + dy * r_split, center_z + z_fold + dome_mid))
        
        web_in_verts.append(bm.verts.new(p_in))
        web_mid_verts.append(bm.verts.new(p_mid))
        
    for i in range(num_segs):
        f = bm.faces.new([web_in_verts[i], web_in_verts[i+1], web_mid_verts[i+1], web_mid_verts[i]])
        f.smooth = True
        
    for i in range(num_segs):
        ang_left = angle_start + i * angle_step
        ang_right = angle_start + (i + 1) * angle_step
        ang_mid = 0.5 * (ang_left + ang_right)
        
        z_f_left = fold_amp if (i % 2 == 0) else -fold_amp
        z_f_right = fold_amp if ((i + 1) % 2 == 0) else -fold_amp
        z_c = 0.5 * (z_f_left + z_f_right) + (0.025 if (i % 2 == 0) else -0.025)
        
        dx_c = math.sin(ang_mid)
        dy_c = math.cos(ang_mid)
        
        r_mid_c = r_split * 1.04
        p_mid_c = Vector((dx_c * r_mid_c, center_y + dy_c * r_mid_c, center_z + z_c - 0.05 * (dx_c**2)))
        v_mid_c = bm.verts.new(p_mid_c)
        
        droop = 0.35 * (1.0 - math.cos(ang_mid * 0.5)) + 0.18
        p_tip = Vector((dx_c * r_out, center_y + dy_c * r_out, center_z + z_c - droop))
        v_tip = bm.verts.new(p_tip)
        
        f1 = bm.faces.new([web_mid_verts[i], v_mid_c, v_tip])
        f2 = bm.faces.new([v_mid_c, web_mid_verts[i+1], v_tip])
        f3 = bm.faces.new([web_mid_verts[i], web_mid_verts[i+1], v_mid_c])
        f1.smooth = f2.smooth = f3.smooth = True
        
    return bm

def merge_bmesh(source_bm, target_bm, matrix=None):
    vert_map = {}
    for v in source_bm.verts:
        co = matrix @ v.co if matrix else v.co.copy()
        vert_map[v] = target_bm.verts.new(co)
    
    for f in source_bm.faces:
        new_verts = [vert_map[v] for v in f.verts]
        try:
            nf = target_bm.faces.new(new_verts)
            nf.smooth = f.smooth
        except ValueError:
            pass

def build_palm_tree():
    final_bm = create_trunk_and_stubs()
    
    tiers = [
        (7,   60,  1.4, 1.1, 7.10, 135),
        (9,   38,  1.7, 1.3, 6.95, 145),
        (10,  15,  2.0, 1.4, 6.80, 150),
        (9,   -8,  1.9, 1.35, 6.65, 145),
        (8,  -35,  1.6, 1.2, 6.50, 135),
    ]
    
    for count, pitch_deg, pet_len, blade_r, z_off, spread in tiers:
        start_yaw = random.uniform(0, math.pi * 2)
        
        for i in range(count):
            yaw = start_yaw + i * (2.0 * math.pi / count) + random.uniform(-0.1, 0.1)
            pitch = math.radians(pitch_deg + random.uniform(-4, 4))
            roll = math.radians(random.uniform(-5, 5))
            
            frond_bm = create_frond_bmesh(
                petiole_len=pet_len,
                blade_rad=blade_r,
                num_segs=24,
                spread_deg=spread
            )
            
            rot_x = Matrix.Rotation(pitch, 4, 'X')
            rot_z = Matrix.Rotation(yaw, 4, 'Z')
            rot_y = Matrix.Rotation(roll, 4, 'Y')
            
            R = rot_z @ rot_x @ rot_y
            T = Matrix.Translation(Vector((0, 0, z_off)))
            M = T @ R
            
            merge_bmesh(frond_bm, final_bm, matrix=M)
            frond_bm.free()
            
    bmesh.ops.recalc_face_normals(final_bm, faces=final_bm.faces)
    
    mesh_data = bpy.data.meshes.new("PalmTreeMesh")
    final_bm.to_mesh(mesh_data)
    final_bm.free()
    
    tree_obj = bpy.data.objects.new("PalmTree", mesh_data)
    bpy.context.collection.objects.link(tree_obj)

build_palm_tree()