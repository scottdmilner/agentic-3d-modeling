import bpy
import bmesh
import math
import random
from mathutils import Vector

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.node_groups]:
        for item in list(block):
            block.remove(item)
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_corallite_proto():
    bm = bmesh.new()
    segs = 8
    r_outer = 0.0035
    r_inner = 0.0020
    h = 0.006

    b_verts = []
    t_verts = []
    i_verts = []

    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        b_verts.append(bm.verts.new(Vector((r_outer * cos_a, r_outer * sin_a, 0.0))))
        t_verts.append(bm.verts.new(Vector((r_outer * 1.25 * cos_a, r_outer * 1.25 * sin_a, h))))
        i_verts.append(bm.verts.new(Vector((r_inner * cos_a, r_inner * sin_a, h * 0.8))))

    ib_vert = bm.verts.new(Vector((0.0, 0.0, h * 0.25)))
    b_center = bm.verts.new(Vector((0.0, 0.0, 0.0)))

    for i in range(segs):
        inext = (i + 1) % segs
        bm.faces.new([b_verts[i], b_verts[inext], t_verts[inext], t_verts[i]])
        bm.faces.new([t_verts[i], t_verts[inext], i_verts[inext], i_verts[i]])
        bm.faces.new([i_verts[i], i_verts[inext], ib_vert])
        bm.faces.new([b_verts[inext], b_verts[i], b_center])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new("CoralliteProtoMesh")
    bm.to_mesh(mesh)
    bm.free()

    proto_obj = bpy.data.objects.new("CoralliteProtoObj", mesh)
    bpy.context.collection.objects.link(proto_obj)
    return proto_obj

def create_blade_tube(bm, start_pos, grow_dir, blade_norm, length, max_width, base_width, thickness, num_tines, seed_val):
    random.seed(seed_val)
    
    grow_dir = grow_dir.normalized()
    blade_norm = blade_norm.normalized()
    width_dir = grow_dir.cross(blade_norm).normalized()

    steps = 14
    rings = []

    for k in range(steps + 1):
        t = k / steps
        wave = math.sin(t * math.pi * 2.5 + seed_val) * 0.03
        lift = (t ** 1.3) * 0.15
        
        pos = start_pos + grow_dir * (length * t) + Vector((0, 0, lift)) + blade_norm * wave

        if t <= 0.75:
            w_factor = math.sin(t / 0.75 * (math.pi / 2)) ** 0.8
            curr_width = base_width + (max_width - base_width) * w_factor
        else:
            curr_width = max_width * (1.0 - 0.22 * ((t - 0.75) / 0.25))

        curr_width *= (1.0 + 0.08 * math.sin(t * 12 + seed_val))
        curr_thick = thickness * (1.0 - 0.35 * t)
        
        n_ring = 16
        ring_verts = []
        for i in range(n_ring):
            ang = 2.0 * math.pi * i / n_ring
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)

            cup = 0.12 * curr_width * (1.0 - (cos_a ** 2)) if sin_a > 0 else 0.0
            offset = width_dir * (cos_a * curr_width * 0.5) + blade_norm * (sin_a * curr_thick * 0.5 + cup)
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        rings.append(ring_verts)

    for k in range(steps):
        r1 = rings[k]
        r2 = rings[k + 1]
        n_ring = len(r1)
        for i in range(n_ring):
            inext = (i + 1) % n_ring
            bm.faces.new([r1[i], r1[inext], r2[inext], r2[i]])

    bmesh.ops.edgeloop_fill_with_face(bm, edges=[e for v in rings[0] for e in v.link_edges if e.verts[0] in rings[0] and e.verts[1] in rings[0]])

    tine_length_base = length * 0.35
    for i_tine in range(num_tines):
        frac = -1.0 + 2.0 * (i_tine + 0.5) / num_tines
        tine_start = start_pos + grow_dir * (length * 0.82) + width_dir * (frac * max_width * 0.42) + Vector((0, 0, (0.82**1.3)*0.15))
        
        tine_dir = (grow_dir + width_dir * (frac * 0.48) + Vector((0, 0, 0.28))).normalized()
        tine_width = (width_dir + blade_norm * 0.3).normalized()
        tine_norm = tine_dir.cross(tine_width).normalized()
        
        tine_len = tine_length_base * random.uniform(0.85, 1.25)
        
        tine_steps = 8
        tine_rings = []
        for tk in range(tine_steps + 1):
            tt = tk / tine_steps
            t_pos = tine_start + tine_dir * (tine_len * tt) + Vector((0, 0, math.sin(tt * math.pi) * 0.04))
            r_tine = (max_width * 0.11) * (1.0 - 0.65 * tt)
            r_tine = max(r_tine, 0.012)
            
            t_verts = []
            n_tring = 10
            for ti in range(n_tring):
                tang = 2.0 * math.pi * ti / n_tring
                toff = tine_width * (math.cos(tang) * r_tine) + tine_norm * (math.sin(tang) * r_tine * 0.75)
                t_verts.append(bm.verts.new(t_pos + toff))
            tine_rings.append(t_verts)

        for tk in range(tine_steps):
            tr1 = tine_rings[tk]
            tr2 = tine_rings[tk + 1]
            nt = len(tr1)
            for ti in range(nt):
                tinext = (ti + 1) % nt
                bm.faces.new([tr1[ti], tr1[tinext], tr2[tinext], tr2[ti]])

        tip_center = bm.verts.new(tine_start + tine_dir * (tine_len + 0.015))
        last_ring = tine_rings[-1]
        nt = len(last_ring)
        for ti in range(nt):
            tinext = (ti + 1) % nt
            bm.faces.new([last_ring[ti], last_ring[tinext], tip_center])

def create_trunk_and_base(bm):
    steps = 8
    rings = []
    for k in range(steps + 1):
        t = k / steps
        z = t * 0.35
        r = 0.38 * (1.0 - 0.45 * (t ** 0.5))
        
        n_ring = 16
        ring_verts = []
        for i in range(n_ring):
            ang = 2.0 * math.pi * i / n_ring
            r_var = r * (1.0 + 0.06 * math.sin(ang * 4) + 0.04 * math.cos(ang * 7))
            x = r_var * math.cos(ang)
            y = r_var * math.sin(ang)
            ring_verts.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring_verts)

    for k in range(steps):
        r1 = rings[k]
        r2 = rings[k + 1]
        for i in range(16):
            inext = (i + 1) % 16
            bm.faces.new([r1[i], r1[inext], r2[inext], r2[i]])

    n_lobes = 7
    for l in range(n_lobes):
        l_ang = 2.0 * math.pi * l / n_lobes + 0.2
        l_dir = Vector((math.cos(l_ang), math.sin(l_ang), 0.0))
        l_side = Vector((-math.sin(l_ang), math.cos(l_ang), 0.0))
        
        foot_start = l_dir * 0.25
        foot_end = l_dir * random.uniform(0.48, 0.58) + Vector((0, 0, 0.02))
        
        lobe_steps = 4
        l_rings = []
        for lk in range(lobe_steps + 1):
            lt = lk / lobe_steps
            l_pos = foot_start.lerp(foot_end, lt)
            l_r = 0.08 * (1.0 - 0.7 * lt)
            
            lr_verts = []
            for i in range(8):
                ang = 2.0 * math.pi * i / 8
                off = l_side * (math.cos(ang) * l_r * 1.4) + Vector((0, 0, max(0.0, math.sin(ang) * l_r)))
                lr_verts.append(bm.verts.new(l_pos + off))
            l_rings.append(lr_verts)

        for lk in range(lobe_steps):
            lr1 = l_rings[lk]
            lr2 = l_rings[lk + 1]
            for i in range(8):
                inext = (i + 1) % 8
                bm.faces.new([lr1[i], lr1[inext], lr2[inext], lr2[i]])

def generate_elkhorn_coral_bm():
    bm = bmesh.new()
    create_trunk_and_base(bm)

    primary_configs = [
        (-80, 48, 0.85, 0.44, 4, 101),
        (-55, 54, 1.05, 0.52, 5, 102),
        (-30, 58, 1.18, 0.58, 5, 103),
        ( -5, 62, 1.25, 0.64, 6, 104),
        ( 22, 58, 1.20, 0.60, 5, 105),
        ( 50, 52, 1.08, 0.54, 5, 106),
        ( 78, 46, 0.88, 0.45, 4, 107),
    ]

    for ang_deg, pitch_deg, length, max_w, n_tines, seed in primary_configs:
        ang_rad = math.radians(ang_deg)
        pitch_rad = math.radians(pitch_deg)
        
        h_dir = Vector((math.sin(ang_rad), math.cos(ang_rad) * 0.35, 0.0)).normalized()
        grow_dir = Vector((h_dir.x * math.cos(pitch_rad), h_dir.y * math.cos(pitch_rad), math.sin(pitch_rad))).normalized()
        blade_norm = Vector((-math.sin(ang_rad) * 0.3, math.cos(ang_rad), 0.2)).normalized()
        start_pos = Vector((math.sin(ang_rad) * 0.12, math.cos(ang_rad) * 0.08, 0.25 + random.uniform(0.0, 0.06)))
        
        create_blade_tube(bm, start_pos, grow_dir, blade_norm, length, max_w, 0.12, 0.065, n_tines, seed)

    secondary_configs = [
        (-65, 42, 0.70, 0.38, 3, 201),
        (-20, 48, 0.80, 0.44, 4, 202),
        ( 10, 45, 0.85, 0.46, 4, 203),
        ( 45, 40, 0.75, 0.40, 3, 204),
    ]

    for ang_deg, pitch_deg, length, max_w, n_tines, seed in secondary_configs:
        ang_rad = math.radians(ang_deg)
        pitch_rad = math.radians(pitch_deg)
        
        y_offset = 0.14 if seed % 2 == 0 else -0.12
        h_dir = Vector((math.sin(ang_rad), math.cos(ang_rad) * 0.5 + y_offset, 0.0)).normalized()
        grow_dir = Vector((h_dir.x * math.cos(pitch_rad), h_dir.y * math.cos(pitch_rad), math.sin(pitch_rad))).normalized()
        blade_norm = Vector((-math.sin(ang_rad) * 0.4, math.cos(ang_rad), 0.3)).normalized()
        start_pos = Vector((math.sin(ang_rad) * 0.15, y_offset, 0.22 + random.uniform(0.0, 0.05)))
        
        create_blade_tube(bm, start_pos, grow_dir, blade_norm, length, max_w, 0.10, 0.055, n_tines, seed)

    return bm

def add_corallite_geonodes(coral_obj, proto_obj):
    modifier = coral_obj.modifiers.new(name="CorallitesGN", type='NODES')
    ng = bpy.data.node_groups.new(name="CoralliteScatterGroup", type='GeometryNodeTree')
    modifier.node_group = ng

    in_sock = ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.move(in_sock, 0)
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    n_in = ng.nodes.new('NodeGroupInput')
    n_out = ng.nodes.new('NodeGroupOutput')
    
    dist = ng.nodes.new('GeometryNodeDistributePointsOnFaces')
    dist.distribute_method = 'POISSON'
    dist.inputs['Distance Min'].default_value = 0.009
    dist.inputs['Density Max'].default_value = 20000.0

    obj_info = ng.nodes.new('GeometryNodeObjectInfo')
    obj_info.inputs['Object'].default_value = proto_obj
    obj_info.inputs['As Instance'].default_value = True

    rand_scale = ng.nodes.new('FunctionNodeRandomValue')
    rand_scale.data_type = 'FLOAT'
    rand_scale.inputs['Min'].default_value = 0.75
    rand_scale.inputs['Max'].default_value = 1.25

    inst = ng.nodes.new('GeometryNodeInstanceOnPoints')
    
    ng.links.new(n_in.outputs['Geometry'], dist.inputs['Mesh'])
    ng.links.new(dist.outputs['Points'], inst.inputs['Points'])
    ng.links.new(obj_info.outputs['Geometry'], inst.inputs['Instance'])
    ng.links.new(dist.outputs['Rotation'], inst.inputs['Rotation'])
    ng.links.new(rand_scale.outputs['Value'], inst.inputs['Scale'])
    
    realize = ng.nodes.new('GeometryNodeRealizeInstances')
    ng.links.new(inst.outputs['Instances'], realize.inputs['Geometry'])

    join = ng.nodes.new('GeometryNodeJoinGeometry')
    ng.links.new(n_in.outputs['Geometry'], join.inputs['Geometry'])
    ng.links.new(realize.outputs['Geometry'], join.inputs['Geometry'])

    ng.links.new(join.outputs['Geometry'], n_out.inputs['Geometry'])

def build_elkhorn_coral():
    reset_scene()

    bm = generate_elkhorn_coral_bm()
    mesh = bpy.data.meshes.new("CoralBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("ElkhornCoralBase", mesh)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.012
    remesh_mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier="VoxelRemesh")

    mesh_data = coral_obj.data
    for v in mesh_data.vertices:
        co = v.co
        n1 = math.sin(co.x * 35.0 + co.y * 28.0) * math.cos(co.z * 32.0)
        n2 = math.sin(co.x * 75.0 + co.z * 60.0) * 0.5
        n3 = math.cos(co.y * 110.0 + co.x * 90.0) * 0.25
        disp = (n1 + n2 + n3) * 0.0022
        v.co += v.normal * disp
    mesh_data.update()

    proto_obj = build_corallite_proto()

    add_corallite_geonodes(coral_obj, proto_obj)

    dg = bpy.context.evaluated_depsgraph_get()
    eval_obj = coral_obj.evaluated_get(dg)
    final_mesh = bpy.data.meshes.new_from_object(eval_obj)

    final_obj = bpy.data.objects.new("Elkhorn_Coral", final_mesh)
    bpy.context.collection.objects.link(final_obj)

    bpy.data.objects.remove(coral_obj, do_unlink=True)
    bpy.data.objects.remove(proto_obj, do_unlink=True)

    bpy.context.view_layer.objects.active = final_obj
    final_obj.select_set(True)
    bpy.ops.object.shade_smooth()

build_elkhorn_coral()
