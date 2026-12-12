import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def create_dandelion():
    random.seed(42)
    
    # Clear default scene objects
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    bm = bmesh.new()

    # --- 1. Main Stem Geometry ---
    stem_steps = 35
    stem_height = 2.8

    def get_stem_pt(t):
        # Graceful curved path for the stem
        x = 0.12 * math.sin(t * math.pi * 1.1) + 0.05 * t
        y = -0.06 * math.sin(t * math.pi * 0.85) - 0.02 * t
        z = t * stem_height
        return Vector((x, y, z))

    stem_verts_rings = []
    radial_cuts = 12
    for i in range(stem_steps + 1):
        t = i / stem_steps
        center = get_stem_pt(t)
        
        t_next = min(1.0, t + 0.01)
        tangent = (get_stem_pt(t_next) - center).normalized()
        if tangent.length == 0:
            tangent = Vector((0, 0, 1))
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        # Taper stem radius from base to top
        r = 0.036 * (1.0 - 0.32 * t)
        
        ring = []
        for j in range(radial_cuts):
            ang = j * 2 * math.pi / radial_cuts
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * r
            v = bm.verts.new(center + offset)
            ring.append(v)
        stem_verts_rings.append(ring)

    for i in range(stem_steps):
        r1 = stem_verts_rings[i]
        r2 = stem_verts_rings[i+1]
        for j in range(radial_cuts):
            jn = (j + 1) % radial_cuts
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    # --- 2. Bracts (Phyllaries) at Stem Top ---
    receptacle_center = get_stem_pt(1.0)

    # Outer downward-curving bracts
    num_outer_bracts = 22
    for i in range(num_outer_bracts):
        ang = i * 2 * math.pi / num_outer_bracts + random.uniform(-0.04, 0.04)
        dir_vec = Vector((math.cos(ang), math.sin(ang), 0))
        
        b_base = receptacle_center + dir_vec * 0.022 + Vector((0, 0, -0.01))
        b_mid = receptacle_center + dir_vec * 0.042 + Vector((0, 0, -0.065))
        b_tip = receptacle_center + dir_vec * 0.035 + Vector((0, 0, -0.135))
        
        side = dir_vec.cross(Vector((0, 0, 1))).normalized() * 0.0065
        
        v0 = bm.verts.new(b_base - side)
        v1 = bm.verts.new(b_base + side)
        v2 = bm.verts.new(b_mid + side * 0.75)
        v3 = bm.verts.new(b_mid - side * 0.75)
        v4 = bm.verts.new(b_tip)
        
        bm.faces.new([v0, v1, v2, v3])
        bm.faces.new([v3, v2, v4])

    # Inner upward-clinging bracts
    num_inner_bracts = 18
    for i in range(num_inner_bracts):
        ang = (i + 0.5) * 2 * math.pi / num_inner_bracts + random.uniform(-0.04, 0.04)
        dir_vec = Vector((math.cos(ang), math.sin(ang), 0))
        
        b_base = receptacle_center + dir_vec * 0.018 + Vector((0, 0, -0.005))
        b_mid = receptacle_center + dir_vec * 0.032 + Vector((0, 0, 0.038))
        b_tip = receptacle_center + dir_vec * 0.022 + Vector((0, 0, 0.085))
        
        side = dir_vec.cross(Vector((0, 0, 1))).normalized() * 0.0055
        
        v0 = bm.verts.new(b_base - side)
        v1 = bm.verts.new(b_base + side)
        v2 = bm.verts.new(b_mid + side * 0.7)
        v3 = bm.verts.new(b_mid - side * 0.7)
        v4 = bm.verts.new(b_tip)
        
        bm.faces.new([v0, v1, v2, v3])
        bm.faces.new([v3, v2, v4])

    # --- 3. Seed Floret Construction Helper ---
    def add_floret_to_bm(bm_target, tf_matrix):
        seed_len = 0.125
        beak_len = 0.44
        pappus_z = seed_len + beak_len
        segs = 5
        
        # Cypsela (Seed body)
        v_bottom = tf_matrix @ Vector((0, 0, 0))
        seed_mid_ring = []
        seed_top_ring = []
        for k in range(segs):
            a = k * 2 * math.pi / segs
            r_mid = 0.0085
            r_top = 0.003
            pt_mid = Vector((math.cos(a)*r_mid, math.sin(a)*r_mid, seed_len * 0.45))
            pt_top = Vector((math.cos(a)*r_top, math.sin(a)*r_top, seed_len))
            seed_mid_ring.append(tf_matrix @ pt_mid)
            seed_top_ring.append(tf_matrix @ pt_top)
            
        v_bot_bm = bm_target.verts.new(v_bottom)
        v_mid_bm = [bm_target.verts.new(p) for p in seed_mid_ring]
        v_top_bm = [bm_target.verts.new(p) for p in seed_top_ring]
        
        for k in range(segs):
            kn = (k + 1) % segs
            bm_target.faces.new([v_bot_bm, v_mid_bm[kn], v_mid_bm[k]])
            bm_target.faces.new([v_mid_bm[k], v_mid_bm[kn], v_top_bm[kn], v_top_bm[k]])
            
        # Beak (Thin stalk)
        beak_ring = []
        for k in range(segs):
            a = k * 2 * math.pi / segs
            r_beak = 0.0018
            pt_b = Vector((math.cos(a)*r_beak, math.sin(a)*r_beak, pappus_z))
            beak_ring.append(tf_matrix @ pt_b)
        v_beak_bm = [bm_target.verts.new(p) for p in beak_ring]
        
        for k in range(segs):
            kn = (k + 1) % segs
            bm_target.faces.new([v_top_bm[k], v_top_bm[kn], v_beak_bm[kn], v_beak_bm[k]])
            
        # Pappus (Wispy umbrella rays)
        num_rays = 20
        ray_length = 0.24
        local_pappus_origin = Vector((0, 0, pappus_z))
        
        for r in range(num_rays):
            ray_angle = r * 2 * math.pi / num_rays + random.uniform(-0.04, 0.04)
            cone_angle = math.radians(random.uniform(38, 52))
            
            rx = math.sin(cone_angle) * math.cos(ray_angle)
            ry = math.sin(cone_angle) * math.sin(ray_angle)
            rz = math.cos(cone_angle)
            ray_dir = Vector((rx, ry, rz)).normalized()
            
            p_start = local_pappus_origin
            p_end = p_start + ray_dir * ray_length
            
            cross_v = ray_dir.cross(Vector((0, 0, 1)))
            if cross_v.length == 0:
                cross_v = Vector((1, 0, 0))
            cross_v = cross_v.normalized() * 0.0012
            
            v1 = bm_target.verts.new(tf_matrix @ (p_start - cross_v))
            v2 = bm_target.verts.new(tf_matrix @ (p_start + cross_v))
            v3 = bm_target.verts.new(tf_matrix @ p_end)
            bm_target.faces.new([v1, v2, v3])
            
            # Fine side barbules on rays
            num_barbs = 3
            for b in range(1, num_barbs + 1):
                t_val = b / (num_barbs + 1)
                p_node = p_start + ray_dir * (ray_length * t_val)
                barb_len = 0.035 * (1.0 - t_val * 0.4)
                
                for side_sign in [-1, 1]:
                    b_dir = (ray_dir + cross_v.normalized() * side_sign * 0.75 + Vector((0, 0, 0.15))).normalized()
                    p_barb_end = p_node + b_dir * barb_len
                    
                    bv1 = bm_target.verts.new(tf_matrix @ p_node)
                    bv2 = bm_target.verts.new(tf_matrix @ p_barb_end)
                    bv3 = bm_target.verts.new(tf_matrix @ (p_node + Vector((0, 0, 0.0008))))
                    bm_target.faces.new([bv1, bv2, bv3])

    # --- 4. Main Spherical Puffball Cluster ---
    num_florets = 160
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
    receptacle_radius = 0.065

    for i in range(num_florets):
        theta = 2.0 * math.pi * i / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_florets)
        
        dx = math.sin(phi) * math.cos(theta)
        dy = math.sin(phi) * math.sin(theta)
        dz = math.cos(phi)
        
        dir_vec = Vector((dx, dy, dz)).normalized()
        
        # Omit florets pointing straight down into receptacle/stem
        if dir_vec.z < -0.62:
            continue
            
        attach_pos = receptacle_center + dir_vec * receptacle_radius
        
        rot_q = Vector((0, 0, 1)).rotation_difference(dir_vec)
        rand_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        rand_rot = Quaternion(rand_axis, random.uniform(-0.07, 0.07))
        final_rot = rot_q @ rand_rot
        
        scale_val = random.uniform(0.92, 1.06)
        M = Matrix.Translation(attach_pos) @ final_rot.to_matrix().to_4x4() @ Matrix.Scale(scale_val, 4)
        add_floret_to_bm(bm, M)

    # --- 5. Fallen Seed Cluster near Base ---
    fallen_base = Vector((0.34, -0.16, 0.035))
    
    # Partial loose cluster at base
    num_fallen_cluster = 20
    for i in range(num_fallen_cluster):
        ang = random.uniform(0, 2.0 * math.pi)
        elevation = random.uniform(0.15, 0.85)
        
        fx = math.cos(ang) * math.sqrt(1.0 - elevation**2)
        fy = math.sin(ang) * math.sqrt(1.0 - elevation**2)
        fz = elevation
        
        f_dir = Vector((fx, fy, fz)).normalized()
        attach_pos = fallen_base + f_dir * 0.035 + Vector((random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), random.uniform(0, 0.015)))
        
        rot_q = Vector((0, 0, 1)).rotation_difference(f_dir)
        rand_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        rand_rot = Quaternion(rand_axis, random.uniform(-0.15, 0.15))
        final_rot = rot_q @ rand_rot
        
        scale_val = random.uniform(0.85, 1.0)
        M = Matrix.Translation(attach_pos) @ final_rot.to_matrix().to_4x4() @ Matrix.Scale(scale_val, 4)
        add_floret_to_bm(bm, M)

    # Scattered florets resting on the ground level
    num_scattered = 12
    for i in range(num_scattered):
        offset_x = random.uniform(0.12, 0.52)
        offset_y = random.uniform(-0.35, 0.12)
        pos = Vector((offset_x, offset_y, 0.012))
        
        rand_dir = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(0.04, 0.22))).normalized()
        rot_q = Vector((0, 0, 1)).rotation_difference(rand_dir)
        
        scale_val = random.uniform(0.88, 1.0)
        M = Matrix.Translation(pos) @ rot_q.to_matrix().to_4x4() @ Matrix.Scale(scale_val, 4)
        add_floret_to_bm(bm, M)

    # --- 6. Finalize Mesh and Object ---
    mesh = bpy.data.meshes.new("DandelionPuffballMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("DandelionPuffball", mesh)
    bpy.context.collection.objects.link(obj)
    
    for face in mesh.polygons:
        face.use_smooth = True
        
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

create_dandelion()