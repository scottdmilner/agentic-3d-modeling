import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

def get_trunk_radius(z):
    height = 9.0
    t = z / height
    if t < 0.12:
        # Base flare
        bt = t / 0.12
        return 0.55 - 0.15 * (bt**0.5)
    elif t < 0.62:
        # Mid bulge
        bt = (t - 0.12) / 0.50
        return 0.40 + 0.22 * math.sin(bt * math.pi)
    elif t < 0.94:
        # Upper trunk tapering
        tt = (t - 0.62) / 0.32
        return 0.40 - 0.13 * tt
    else:
        # Top crown flare
        ct = (t - 0.94) / 0.06
        return 0.27 + 0.08 * (ct**1.5)

def build_trunk(collection):
    mesh = bpy.data.meshes.new("TrunkMesh")
    obj = bpy.data.objects.new("Trunk", mesh)
    collection.objects.link(obj)
    
    bm = bmesh.new()
    
    rings = 160
    verts_per_ring = 36
    height = 9.0
    
    ring_verts = []
    
    for i in range(rings):
        t = i / (rings - 1)
        z = t * height
        r_base = get_trunk_radius(z)
        
        # Horizontal ring scars / ridges
        ridge_phase = (i % 5)
        if ridge_phase == 0:
            r_mod = 0.030
        elif ridge_phase == 1:
            r_mod = 0.020
        elif ridge_phase == 2:
            r_mod = 0.005
        elif ridge_phase == 3:
            r_mod = -0.015
        else:
            r_mod = -0.020
            
        r = r_base + r_mod
        
        current_ring = []
        for j in range(verts_per_ring):
            angle = (j / verts_per_ring) * 2 * math.pi
            noise = 0.007 * math.sin(angle * 5 + z * 3) + 0.004 * math.cos(angle * 9)
            x = (r + noise) * math.cos(angle)
            y = (r + noise) * math.sin(angle)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
            
        ring_verts.append(current_ring)
        
    for i in range(rings - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(verts_per_ring):
            j_next = (j + 1) % verts_per_ring
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    # Bottom cap
    bm.faces.new(ring_verts[0])
    
    bm.to_mesh(mesh)
    bm.free()
    return obj

def create_leaf_stub_mesh():
    mesh = bpy.data.meshes.new("StubMeshTemplate")
    bm = bmesh.new()
    
    # V-shaped fibrous stub (old petiole base) extending in +Y direction
    v0 = bm.verts.new((-0.08, 0.0, 0.05))
    v1 = bm.verts.new((0.08, 0.0, 0.05))
    v2 = bm.verts.new((0.06, 0.02, -0.04))
    v3 = bm.verts.new((-0.06, 0.02, -0.04))
    
    v4 = bm.verts.new((-0.06, 0.15, 0.03))
    v5 = bm.verts.new((0.06, 0.15, 0.03))
    v6 = bm.verts.new((0.04, 0.16, -0.03))
    v7 = bm.verts.new((-0.04, 0.16, -0.03))
    
    v8 = bm.verts.new((-0.04, 0.30, 0.01))
    v9 = bm.verts.new((-0.01, 0.32, -0.02))
    v10 = bm.verts.new((0.01, 0.32, -0.02))
    v11 = bm.verts.new((0.04, 0.30, 0.01))
    
    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v3, v7, v6, v2])
    bm.faces.new([v0, v4, v7, v3])
    bm.faces.new([v1, v2, v6, v5])
    
    bm.faces.new([v4, v5, v10, v9])
    bm.faces.new([v4, v9, v8])
    bm.faces.new([v5, v11, v10])
    bm.faces.new([v7, v6, v10, v9])
    bm.faces.new([v7, v9, v8])
    bm.faces.new([v6, v11, v10])
    
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_stubs(collection, stub_template_mesh):
    stubs_count = 180
    z_min = 1.5
    z_max = 7.2
    
    random.seed(42)
    golden_angle = 2.39996323
    stub_objs = []
    
    for i in range(stubs_count):
        t = i / (stubs_count - 1)
        z = z_min + t * (z_max - z_min)
        r_trunk = get_trunk_radius(z)
        
        angle = i * golden_angle + random.uniform(-0.08, 0.08)
        
        x = (r_trunk - 0.015) * math.cos(angle)
        y = (r_trunk - 0.015) * math.sin(angle)
        pos = Vector((x, y, z))
        
        pitch = math.radians(random.uniform(-35, -12) if t < 0.65 else random.uniform(-8, 22))
        yaw = angle - math.pi / 2.0
        roll = random.uniform(-0.12, 0.12)
        
        s = random.uniform(0.85, 1.15)
        if 0.15 < t < 0.75:
            s *= 1.3
            
        scale_vec = Vector((s, s * random.uniform(0.9, 1.25), s))
        
        obj = bpy.data.objects.new(f"Stub_{i}", stub_template_mesh.copy())
        collection.objects.link(obj)
        
        trans_M = Matrix.Translation(pos)
        rot_Z = Matrix.Rotation(yaw, 4, 'Z')
        rot_X = Matrix.Rotation(pitch, 4, 'X')
        rot_Y = Matrix.Rotation(roll, 4, 'Y')
        scale_M = Matrix.Diagonal(scale_vec.to_4d())
        
        obj.matrix_world = trans_M @ rot_Z @ rot_X @ rot_Y @ scale_M
        stub_objs.append(obj)
        
    return stub_objs

def create_fan_frond_mesh():
    mesh = bpy.data.meshes.new("FanFrondTemplate")
    bm = bmesh.new()
    
    # 1. Petiole (stalk with side spines)
    petiole_len = 2.4
    petiole_steps = 14
    
    petiole_rings = []
    for i in range(petiole_steps + 1):
        t = i / petiole_steps
        y = t * petiole_len
        z = 0.32 * math.sin(t * math.pi * 0.7) - 0.09 * (t**2)
        
        w = 0.055 * (1.0 - 0.55 * t)
        th = 0.035 * (1.0 - 0.5 * t)
        
        v0 = bm.verts.new((-w/2, y, z - th/2))
        v1 = bm.verts.new((w/2, y, z - th/2))
        v2 = bm.verts.new((w/2, y, z + th/2))
        v3 = bm.verts.new((-w/2, y, z + th/2))
        
        petiole_rings.append([v0, v1, v2, v3])
        
        if 0.15 < t < 0.85 and i % 2 == 0:
            tooth_l = bm.verts.new((-w/2 - 0.022, y + 0.015, z))
            tooth_r = bm.verts.new((w/2 + 0.022, y + 0.015, z))
            bm.faces.new([v0, v3, tooth_l])
            bm.faces.new([v2, v1, tooth_r])

    for i in range(petiole_steps):
        r1 = petiole_rings[i]
        r2 = petiole_rings[i+1]
        bm.faces.new([r1[0], r1[1], r2[1], r2[0]])
        bm.faces.new([r1[2], r1[3], r2[3], r2[2]])
        bm.faces.new([r1[3], r1[0], r2[0], r2[3]])
        bm.faces.new([r1[1], r1[2], r2[2], r2[1]])

    # 2. Fan Blade (accordion pleated radiating segments)
    hub_center = Vector((0, petiole_len, 0.32 * math.sin(0.7 * math.pi) - 0.09))
    
    num_segments = 26
    span_angle = math.radians(210.0)
    start_angle = -span_angle / 2.0
    step_angle = span_angle / num_segments
    
    blade_radius = 1.45
    radial_steps = 7
    
    for i in range(num_segments):
        a_mid = start_angle + (i + 0.5) * step_angle
        a_left = start_angle + i * step_angle
        a_right = start_angle + (i + 1) * step_angle
        
        ridge_dir = 1.0 if (i % 2 == 0) else -1.0
        
        seg_verts_left = []
        seg_verts_mid = []
        seg_verts_right = []
        
        for r_i in range(radial_steps + 1):
            rt = r_i / radial_steps
            r_dist = 0.06 + rt * blade_radius
            
            droop = -0.44 * (max(0.0, rt - 0.35) / 0.65)**2.2
            fan_arch = 0.14 * math.sin(rt * math.pi * 0.6)
            
            gap_factor = 1.0
            if rt > 0.45:
                gap_factor = 1.0 - 0.28 * ((rt - 0.45) / 0.55)
                
            a_l_actual = a_mid + (a_left - a_mid) * gap_factor
            a_r_actual = a_mid + (a_right - a_mid) * gap_factor
            
            z_mid = hub_center.z + fan_arch + droop + ridge_dir * 0.032 * (1.0 - 0.2 * rt)
            z_edge = hub_center.z + fan_arch + droop - ridge_dir * 0.032 * (1.0 - 0.2 * rt)
            
            p_mid = hub_center + Vector((r_dist * math.sin(a_mid), r_dist * math.cos(a_mid), z_mid - hub_center.z))
            p_left = hub_center + Vector((r_dist * math.sin(a_l_actual), r_dist * math.cos(a_l_actual), z_edge - hub_center.z))
            p_right = hub_center + Vector((r_dist * math.sin(a_r_actual), r_dist * math.cos(a_r_actual), z_edge - hub_center.z))
            
            v_m = bm.verts.new(p_mid)
            v_l = bm.verts.new(p_left)
            v_r = bm.verts.new(p_right)
            
            seg_verts_mid.append(v_m)
            seg_verts_left.append(v_l)
            seg_verts_right.append(v_r)
            
        for r_i in range(radial_steps):
            vl1 = seg_verts_left[r_i]
            vl2 = seg_verts_left[r_i+1]
            vm1 = seg_verts_mid[r_i]
            vm2 = seg_verts_mid[r_i+1]
            vr1 = seg_verts_right[r_i]
            vr2 = seg_verts_right[r_i+1]
            
            bm.faces.new([vl1, vm1, vm2, vl2])
            bm.faces.new([vm1, vr1, vr2, vm2])

    bm.to_mesh(mesh)
    bm.free()
    return mesh

def populate_crown(collection, frond_template_mesh):
    frond_objs = []
    random.seed(101)
    
    tiers = [
        {"count": 5, "pitch_min": 65, "pitch_max": 80, "z_off": 0.35, "scale": 0.82},
        {"count": 8, "pitch_min": 35, "pitch_max": 55, "z_off": 0.20, "scale": 1.00},
        {"count": 9, "pitch_min": 0, "pitch_max": 25, "z_off": 0.05, "scale": 1.08},
        {"count": 7, "pitch_min": -45, "pitch_max": -20, "z_off": -0.15, "scale": 0.98},
        {"count": 5, "pitch_min": -75, "pitch_max": -60, "z_off": -0.32, "scale": 0.88},
    ]
    
    trunk_top_z = 8.65
    
    for tier in tiers:
        count = tier["count"]
        angle_step = 2.0 * math.pi / count
        start_yaw = random.uniform(0, 2.0 * math.pi)
        
        for i in range(count):
            yaw = start_yaw + i * angle_step + random.uniform(-0.18, 0.18)
            pitch = math.radians(random.uniform(tier["pitch_min"], tier["pitch_max"]))
            roll = random.uniform(-0.12, 0.12)
            
            s = tier["scale"] * random.uniform(0.93, 1.07)
            scale_vec = Vector((s, s * random.uniform(0.95, 1.05), s))
            
            r_off = random.uniform(0.04, 0.10)
            pos = Vector((
                r_off * math.cos(yaw),
                r_off * math.sin(yaw),
                trunk_top_z + tier["z_off"] + random.uniform(-0.04, 0.04)
            ))
            
            frond_obj = bpy.data.objects.new("Frond", frond_template_mesh.copy())
            collection.objects.link(frond_obj)
            
            trans_M = Matrix.Translation(pos)
            rot_Z = Matrix.Rotation(yaw, 4, 'Z')
            rot_X = Matrix.Rotation(pitch, 4, 'X')
            rot_Y = Matrix.Rotation(roll, 4, 'Y')
            scale_M = Matrix.Diagonal(scale_vec.to_4d())
            
            frond_obj.matrix_world = trans_M @ rot_Z @ rot_X @ rot_Y @ scale_M
            frond_objs.append(frond_obj)
            
    return frond_objs

# Build assembly
main_collection = bpy.context.scene.collection

trunk_obj = build_trunk(main_collection)
stub_template = create_leaf_stub_mesh()
stub_objs = build_stubs(main_collection, stub_template)

frond_template = create_fan_frond_mesh()
frond_objs = populate_crown(main_collection, frond_template)

# Clean template mesh blocks
bpy.data.meshes.remove(stub_template)
bpy.data.meshes.remove(frond_template)

# Join all sub-objects into single final model
all_objects = [trunk_obj] + stub_objs + frond_objs

for obj in all_objects:
    mesh = obj.data
    mesh.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = trunk_obj
bpy.ops.object.join()

final_palm_tree = trunk_obj
final_palm_tree.name = "PalmTree"

bpy.ops.object.shade_smooth()