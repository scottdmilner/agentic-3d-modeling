import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def create_dandelion_puffball():
    random.seed(101)
    
    # Clear existing scene
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    # --- 1. Materials setup ---
    mat_stem = bpy.data.materials.new(name="StemMat")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs['Base Color'].default_value = (0.22, 0.42, 0.12, 1.0)
        bsdf_stem.inputs['Roughness'].default_value = 0.45

    mat_seed = bpy.data.materials.new(name="SeedMat")
    mat_seed.use_nodes = True
    bsdf_seed = mat_seed.node_tree.nodes.get("Principled BSDF")
    if bsdf_seed:
        bsdf_seed.inputs['Base Color'].default_value = (0.28, 0.20, 0.12, 1.0)
        bsdf_seed.inputs['Roughness'].default_value = 0.7

    mat_pappus = bpy.data.materials.new(name="PappusMat")
    mat_pappus.use_nodes = True
    bsdf_pappus = mat_pappus.node_tree.nodes.get("Principled BSDF")
    if bsdf_pappus:
        bsdf_pappus.inputs['Base Color'].default_value = (0.95, 0.95, 0.92, 1.0)
        bsdf_pappus.inputs['Roughness'].default_value = 0.3

    bm = bmesh.new()

    # --- Helper: Stem curve evaluation ---
    stem_height = 2.4
    def get_stem_point(t):
        # Elegant slight curve
        x = 0.08 * math.sin(t * math.pi * 1.2) + 0.03 * t
        y = -0.04 * math.sin(t * math.pi * 0.9)
        z = t * stem_height
        return Vector((x, y, z))

    # --- 2. Main Stem ---
    stem_steps = 30
    radial_cuts = 12
    stem_rings = []
    
    for i in range(stem_steps + 1):
        t = i / stem_steps
        center = get_stem_point(t)
        
        t_next = min(1.0, t + 0.01)
        tangent = (get_stem_point(t_next) - center).normalized()
        if tangent.length == 0:
            tangent = Vector((0, 0, 1))
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        # Taper radius from base to top
        r = 0.028 * (1.0 - 0.3 * t)
        
        ring = []
        for j in range(radial_cuts):
            ang = j * 2 * math.pi / radial_cuts
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * r
            v = bm.verts.new(center + offset)
            ring.append(v)
        stem_rings.append(ring)

    for i in range(stem_steps):
        r1 = stem_rings[i]
        r2 = stem_rings[i+1]
        for j in range(radial_cuts):
            jn = (j + 1) % radial_cuts
            f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            f.material_index = 0

    receptacle_center = get_stem_point(1.0)

    # --- 3. Bracts (Phyllaries) ---
    num_bracts = 24
    for i in range(num_bracts):
        ang = i * 2 * math.pi / num_bracts + random.uniform(-0.03, 0.03)
        dir_vec = Vector((math.cos(ang), math.sin(ang), 0))
        
        b_base = receptacle_center + dir_vec * 0.018 + Vector((0, 0, -0.008))
        b_mid = receptacle_center + dir_vec * 0.035 + Vector((0, 0, -0.045))
        b_tip = receptacle_center + dir_vec * 0.028 + Vector((0, 0, -0.095))
        
        side = dir_vec.cross(Vector((0, 0, 1))).normalized() * 0.005
        
        v0 = bm.verts.new(b_base - side)
        v1 = bm.verts.new(b_base + side)
        v2 = bm.verts.new(b_mid + side * 0.7)
        v3 = bm.verts.new(b_mid - side * 0.7)
        v4 = bm.verts.new(b_tip)
        
        f1 = bm.faces.new([v0, v1, v2, v3])
        f2 = bm.faces.new([v3, v2, v4])
        f1.material_index = 0
        f2.material_index = 0

    # --- 4. Floret Builder Function ---
    def add_floret(bm_target, transform_m):
        seed_len = 0.10
        beak_len = 0.38
        pappus_z = seed_len + beak_len
        segs = 5
        
        # Seed Body (Cypsela) - Material 1
        v_bot = bm_target.verts.new(transform_m @ Vector((0, 0, 0)))
        v_mid_ring = []
        v_top_ring = []
        for k in range(segs):
            a = k * 2 * math.pi / segs
            pt_m = Vector((math.cos(a)*0.007, math.sin(a)*0.007, seed_len * 0.5))
            pt_t = Vector((math.cos(a)*0.0025, math.sin(a)*0.0025, seed_len))
            v_mid_ring.append(bm_target.verts.new(transform_m @ pt_m))
            v_top_ring.append(bm_target.verts.new(transform_m @ pt_t))
            
        for k in range(segs):
            kn = (k + 1) % segs
            f1 = bm_target.faces.new([v_bot, v_mid_ring[kn], v_mid_ring[k]])
            f2 = bm_target.faces.new([v_mid_ring[k], v_mid_ring[kn], v_top_ring[kn], v_top_ring[k]])
            f1.material_index = 1
            f2.material_index = 1
            
        # Beak (Thin stalk) - Material 2
        v_beak_top = []
        for k in range(segs):
            a = k * 2 * math.pi / segs
            pt_b = Vector((math.cos(a)*0.0012, math.sin(a)*0.0012, pappus_z))
            v_beak_top.append(bm_target.verts.new(transform_m @ pt_b))
            
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm_target.faces.new([v_top_ring[k], v_top_ring[kn], v_beak_top[kn], v_beak_top[k]])
            f.material_index = 2

        # Pappus Umbrella Rays - Material 2
        num_rays = 22
        ray_length = 0.22
        pappus_origin = Vector((0, 0, pappus_z))
        
        for r in range(num_rays):
            ray_ang = r * 2 * math.pi / num_rays + random.uniform(-0.03, 0.03)
            cone_ang = math.radians(random.uniform(40, 50))
            
            rx = math.sin(cone_ang) * math.cos(ray_ang)
            ry = math.sin(cone_ang) * math.sin(ray_ang)
            rz = math.cos(cone_ang)
            ray_dir = Vector((rx, ry, rz)).normalized()
            
            p_end = pappus_origin + ray_dir * ray_length
            cross_v = ray_dir.cross(Vector((0, 0, 1)))
            if cross_v.length == 0:
                cross_v = Vector((1, 0, 0))
            cross_v = cross_v.normalized() * 0.001
            
            pv1 = bm_target.verts.new(transform_m @ (pappus_origin - cross_v))
            pv2 = bm_target.verts.new(transform_m @ (pappus_origin + cross_v))
            pv3 = bm_target.verts.new(transform_m @ p_end)
            fr = bm_target.faces.new([pv1, pv2, pv3])
            fr.material_index = 2
            
            # Barbules on rays
            for b in (1, 2, 3):
                t_val = b / 4.0
                p_node = pappus_origin + ray_dir * (ray_length * t_val)
                barb_len = 0.028 * (1.0 - t_val * 0.3)
                
                for side_sign in (-1, 1):
                    b_dir = (ray_dir + cross_v.normalized() * side_sign * 0.8 + Vector((0, 0, 0.12))).normalized()
                    p_barb = p_node + b_dir * barb_len
                    
                    bv1 = bm_target.verts.new(transform_m @ p_node)
                    bv2 = bm_target.verts.new(transform_m @ p_barb)
                    bv3 = bm_target.verts.new(transform_m @ (p_node + Vector((0, 0, 0.0006))))
                    fb = bm_target.faces.new([bv1, bv2, bv3])
                    fb.material_index = 2

    # --- 5. Main Spherical Seed-Head Cluster ---
    num_florets_main = 210
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
    receptacle_r = 0.055

    for i in range(num_florets_main):
        theta = 2.0 * math.pi * i / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_florets_main)
        
        dx = math.sin(phi) * math.cos(theta)
        dy = math.sin(phi) * math.sin(theta)
        dz = math.cos(phi)
        dir_vec = Vector((dx, dy, dz)).normalized()
        
        if dir_vec.z < -0.68:
            continue
            
        attach_p = receptacle_center + dir_vec * receptacle_r
        rot_q = Vector((0, 0, 1)).rotation_difference(dir_vec)
        
        rand_ax = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        rand_r = Quaternion(rand_ax, random.uniform(-0.05, 0.05))
        final_rot = rot_q @ rand_r
        
        sc = random.uniform(0.95, 1.05)
        M = Matrix.Translation(attach_p) @ final_rot.to_matrix().to_4x4() @ Matrix.Scale(sc, 4)
        add_floret(bm, M)

    # --- 6. Coherent Fallen Seed Cluster at Base ---
    fallen_origin = Vector((0.26, -0.15, 0.08))
    num_fallen = 32
    
    for i in range(num_fallen):
        ang = random.uniform(0, 2 * math.pi)
        elev = random.uniform(0.1, 0.9)
        
        fx = math.cos(ang) * math.sqrt(1.0 - elev**2)
        fy = math.sin(ang) * math.sqrt(1.0 - elev**2)
        fz = elev
        
        f_dir = Vector((fx, fy, fz)).normalized()
        attach_p = fallen_origin + f_dir * 0.02 + Vector((random.uniform(-0.01, 0.01), random.uniform(-0.01, 0.01), random.uniform(-0.01, 0.01)))
        
        rot_q = Vector((0, 0, 1)).rotation_difference(f_dir)
        rand_ax = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        rand_r = Quaternion(rand_ax, random.uniform(-0.12, 0.12))
        final_rot = rot_q @ rand_r
        
        sc = random.uniform(0.85, 0.98)
        M = Matrix.Translation(attach_p) @ final_rot.to_matrix().to_4x4() @ Matrix.Scale(sc, 4)
        add_floret(bm, M)

    # Loose scattered florets lying on the ground
    for i in range(8):
        pos = Vector((random.uniform(0.10, 0.42), random.uniform(-0.30, 0.05), 0.015))
        lay_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(0.05, 0.25))).normalized()
        rot_q = Vector((0, 0, 1)).rotation_difference(lay_dir)
        
        sc = random.uniform(0.85, 0.95)
        M = Matrix.Translation(pos) @ rot_q.to_matrix().to_4x4() @ Matrix.Scale(sc, 4)
        add_floret(bm, M)

    # --- 7. Finalize Mesh and Object ---
    mesh = bpy.data.meshes.new("DandelionMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Dandelion", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Assign materials to object
    obj.data.materials.append(mat_stem)
    obj.data.materials.append(mat_seed)
    obj.data.materials.append(mat_pappus)

    for face in mesh.polygons:
        face.use_smooth = True

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

create_dandelion_puffball()