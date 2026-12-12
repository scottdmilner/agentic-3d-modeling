import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

def create_materials():
    # Trunk / Stub material
    mat_trunk = bpy.data.materials.new(name="PalmTrunk")
    mat_trunk.use_nodes = True
    nodes_t = mat_trunk.node_tree.nodes
    bsdf_t = nodes_t.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.28, 0.20, 0.14, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.85
        
    # Stub accent material (dark fibrous brown)
    mat_stub = bpy.data.materials.new(name="PalmStub")
    mat_stub.use_nodes = True
    nodes_s = mat_stub.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs["Base Color"].default_value = (0.16, 0.10, 0.06, 1.0)
        bsdf_s.inputs["Roughness"].default_value = 0.95
        
    # Fronds material (rich palm green)
    mat_frond = bpy.data.materials.new(name="PalmFrond")
    mat_frond.use_nodes = True
    nodes_f = mat_frond.node_tree.nodes
    bsdf_f = nodes_f.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs["Base Color"].default_value = (0.07, 0.26, 0.05, 1.0)
        bsdf_f.inputs["Roughness"].default_value = 0.40

    return mat_trunk, mat_stub, mat_frond

def trunk_radius(z):
    # Tall straight trunk with flared base, mid-section bulge, and slight upper neck taper
    if z < 0.8:
        t = z / 0.8
        return 0.48 * (1.0 - t)**2.0 + 0.25 * t
    elif z < 2.5:
        return 0.25 - 0.01 * ((z - 0.8) / 1.7)
    elif z <= 4.8:
        # Mid-section bulge
        t = (z - 2.5) / 2.3
        return 0.24 + 0.14 * math.sin(t * math.pi)
    else:
        # Upper trunk tapering smoothly to top
        t = (z - 4.8) / 1.4
        return 0.24 - 0.05 * t

def trunk_ridge(z, angle):
    ring_freq = 16.0
    ring_val = math.sin(z * ring_freq * math.pi * 2.0)
    ridge = 0.012 * math.pow(max(0.0, ring_val), 0.6)
    noise = 0.003 * math.sin(angle * 6.0 + z * 4.0)
    return ridge + noise

def add_stub_to_bmesh(bm, pos, normal, scale=1.0, tilt_angle=0.2, mat_idx=1):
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
    
    w = 0.05 * scale
    h = 0.03 * scale
    l = (0.18 + random.uniform(-0.02, 0.03)) * scale
    
    b0 = pos - x_axis * w - y_axis * h
    b1 = pos + x_axis * w - y_axis * h
    b2 = pos + x_axis * w + y_axis * h
    b3 = pos - x_axis * w + y_axis * h
    
    tip_center = pos + z_dir * l
    t0 = tip_center - x_axis * (w * 0.5) - y_axis * (h * 0.2)
    t1 = tip_center - x_axis * (w * 0.1) + y_axis * (h * 0.3)
    t2 = tip_center + x_axis * (w * 0.5) - y_axis * (h * 0.2)
    
    v_b0 = bm.verts.new(b0)
    v_b1 = bm.verts.new(b1)
    v_b2 = bm.verts.new(b2)
    v_b3 = bm.verts.new(b3)
    
    v_t0 = bm.verts.new(t0)
    v_t1 = bm.verts.new(t1)
    v_t2 = bm.verts.new(t2)
    
    faces = [
        bm.faces.new([v_b0, v_b1, v_t2, v_t0]),
        bm.faces.new([v_b3, v_b2, v_t2, v_t1]),
        bm.faces.new([v_b0, v_b3, v_t1, v_t0]),
        bm.faces.new([v_b1, v_b2, v_t2]),
        bm.faces.new([v_t0, v_t1, v_t2]),
    ]
    for f in faces:
        f.smooth = True
        f.material_index = mat_idx

def build_trunk(bm):
    height = 6.2
    n_rings = 140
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
            f.material_index = 0
            
    bm.faces.new(ring_verts[0])
    bm.faces.new(reversed(ring_verts[-1]))
    
    # Clustered fibrous stubs covering the bulging mid-section up to near top
    num_stubs = 350
    z_min, z_max = 2.4, 5.7
    golden_angle = 137.507764 * math.pi / 180.0
    
    for i in range(num_stubs):
        t = i / float(num_stubs)
        z = z_min + t * (z_max - z_min)
        ang = i * golden_angle + random.uniform(-0.05, 0.05)
        
        r = trunk_radius(z) + trunk_ridge(z, ang)
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        pos = Vector((x, y, z))
        
        normal = Vector((math.cos(ang), math.sin(ang), 0.2)).normalized()
        bulge_factor = math.sin(t * math.pi)
        scale = 0.6 + 0.7 * bulge_factor + random.uniform(-0.05, 0.05)
        tilt = (t - 0.1) * 0.4 + random.uniform(-0.05, 0.05)
        
        add_stub_to_bmesh(bm, pos, normal, scale=scale, tilt_angle=tilt, mat_idx=1)

def create_fan_frond_bmesh(petiole_len=1.1, blade_rad=1.3, num_segs=24, spread_deg=150):
    bm = bmesh.new()
    num_p_steps = 8
    pet_verts_left = []
    pet_verts_right = []
    pet_verts_bottom = []
    
    spread_rad = math.radians(spread_deg)
    
    for i in range(num_p_steps + 1):
        t = i / num_p_steps
        y = t * petiole_len
        z = 0.18 * math.sin(t * math.pi * 0.5)
        width = 0.03 * (1.0 - 0.4 * t)
        depth = 0.02 * (1.0 - 0.3 * t)
        
        v_l = bm.verts.new((-width, y, z))
        v_r = bm.verts.new(( width, y, z))
        v_b = bm.verts.new(( 0.0, y, z - depth))
        
        pet_verts_left.append(v_l)
        pet_verts_right.append(v_r)
        pet_verts_bottom.append(v_b)
        
    for i in range(num_p_steps):
        f1 = bm.faces.new([pet_verts_left[i], pet_verts_right[i], pet_verts_right[i+1], pet_verts_left[i+1]])
        f2 = bm.faces.new([pet_verts_left[i], pet_verts_left[i+1], pet_verts_bottom[i+1], pet_verts_bottom[i]])
        f3 = bm.faces.new([pet_verts_right[i], pet_verts_bottom[i], pet_verts_bottom[i+1], pet_verts_right[i+1]])
        for f in (f1, f2, f3):
            f.smooth = True
            f.material_index = 2
        
    center_y = petiole_len
    center_z = 0.18 * math.sin(math.pi * 0.5)
    
    r_in = 0.05
    r_split = blade_rad * 0.4
    r_out = blade_rad
    
    angle_start = -spread_rad / 2.0
    angle_step = spread_rad / num_segs
    
    web_in_verts = []
    web_mid_verts = []
    fold_amp = 0.04
    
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
        f.material_index = 2
        
    for i in range(num_segs):
        ang_left = angle_start + i * angle_step
        ang_right = angle_start + (i + 1) * angle_step
        ang_mid = 0.5 * (ang_left + ang_right)
        
        z_f_left = fold_amp if (i % 2 == 0) else -fold_amp
        z_f_right = fold_amp if ((i + 1) % 2 == 0) else -fold_amp
        z_c = 0.5 * (z_f_left + z_f_right)
        
        dx_c = math.sin(ang_mid)
        dy_c = math.cos(ang_mid)
        
        r_mid_c = r_split * 1.05
        p_mid_c = Vector((dx_c * r_mid_c, center_y + dy_c * r_mid_c, center_z + z_c - 0.04 * (dx_c**2)))
        v_mid_c = bm.verts.new(p_mid_c)
        
        # Natural downward arc/droop toward outer blade tips
        droop = 0.35 * (1.0 - math.cos(ang_mid * 0.5)) + 0.18
        p_tip = Vector((dx_c * r_out, center_y + dy_c * r_out, center_z + z_c - droop))
        v_tip = bm.verts.new(p_tip)
        
        f1 = bm.faces.new([web_mid_verts[i], v_mid_c, v_tip])
        f2 = bm.faces.new([v_mid_c, web_mid_verts[i+1], v_tip])
        f3 = bm.faces.new([web_mid_verts[i], web_mid_verts[i+1], v_mid_c])
        for f in (f1, f2, f3):
            f.smooth = True
            f.material_index = 2
        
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
            nf.material_index = f.material_index
        except ValueError:
            pass

def build_palm_tree():
    final_bm = bmesh.new()
    build_trunk(final_bm)
    
    # Dense continuous canopy originating tightly from apex hub (z=5.9 to 6.2)
    # Pitch varies smoothly from top (+75° upright) to bottom (-55° drooping)
    num_fronds = 48
    golden_ratio_ang = 137.507764 * math.pi / 180.0
    
    trunk_top_z = 6.1
    
    for i in range(num_fronds):
        t = i / float(num_fronds - 1)  # 0 at top to 1 at bottom
        
        # Smooth pitch transition from top upright to bottom downward droop
        pitch_deg = 75.0 - t * 135.0 + random.uniform(-4.0, 4.0)
        yaw = i * golden_ratio_ang + random.uniform(-0.06, 0.06)
        roll = random.uniform(-6.0, 6.0)
        
        # Origin Z clustered near apex hub
        z_off = trunk_top_z - 0.25 * t + random.uniform(-0.02, 0.02)
        
        pet_len = 1.0 + 0.3 * math.sin(t * math.pi) + random.uniform(-0.05, 0.05)
        blade_r = 1.2 + 0.35 * math.sin(t * math.pi) + random.uniform(-0.05, 0.05)
        spread = 140 + int(30 * math.sin(t * math.pi))
        
        frond_bm = create_fan_frond_bmesh(
            petiole_len=pet_len,
            blade_rad=blade_r,
            num_segs=24,
            spread_deg=spread
        )
        
        rot_x = Matrix.Rotation(math.radians(pitch_deg), 4, 'X')
        rot_z = Matrix.Rotation(yaw, 4, 'Z')
        rot_y = Matrix.Rotation(math.radians(roll), 4, 'Y')
        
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
    
    mat_t, mat_s, mat_f = create_materials()
    tree_obj.data.materials.append(mat_t)
    tree_obj.data.materials.append(mat_s)
    tree_obj.data.materials.append(mat_f)

build_palm_tree()