import bpy
import bmesh
import math
import random
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def generate_blade_bmesh(
    height=2.3,
    max_width=0.55,
    stipe_width=0.05,
    stipe_len_ratio=0.12,
    yaw=0.0,
    tilt=0.3,
    curl=0.15,
    twist=0.3,
    ruffle_freq1=18.0,
    ruffle_freq2=36.0,
    ruffle_amp=0.08,
    lobe_freq=4.0,
    lobe_amp=0.18,
    cup_depth=0.04,
    phase1=0.0,
    phase2=0.0,
    num_u=15,
    num_v=48
):
    bm = bmesh.new()
    spine_pts = []
    dt = 1.0 / (num_v - 1)

    for j in range(num_v):
        t = j * dt
        curr_yaw = yaw + twist * (t ** 1.2)
        arch = (t ** 1.35) * tilt * height
        curl_z = math.sin(math.pi * (t ** 1.1)) * curl * height
        
        dx = math.cos(curr_yaw) * arch
        dy = math.sin(curr_yaw) * arch
        dz = t * height + curl_z * 0.2
        
        spine_pts.append(Vector((dx, dy, dz)))

    spine_frames = []
    for j in range(num_v):
        t = j * dt
        p = spine_pts[j]
        if j == 0:
            tangent = (spine_pts[1] - spine_pts[0]).normalized()
        elif j == num_v - 1:
            tangent = (spine_pts[-1] - spine_pts[-2]).normalized()
        else:
            tangent = (spine_pts[j+1] - spine_pts[j-1]).normalized()
            
        ref_binormal = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
        binormal = ref_binormal - tangent * ref_binormal.dot(tangent)
        if binormal.length < 1e-4:
            binormal = Vector((1.0, 0.0, 0.0))
        else:
            binormal.normalize()
            
        normal = tangent.cross(binormal).normalized()
        spine_frames.append((p, tangent, binormal, normal))

    vert_grid = []
    for j in range(num_v):
        t = j * dt
        p, tangent, binormal, normal = spine_frames[j]
        
        if t < stipe_len_ratio:
            st_rel = t / stipe_len_ratio
            w_env = stipe_width * (0.4 + 0.6 * math.sqrt(st_rel))
        else:
            bl_rel = (t - stipe_len_ratio) / (1.0 - stipe_len_ratio)
            w_main = stipe_width + (max_width - stipe_width) * math.sin(math.pi * (bl_rel ** 0.55)) * (1.0 - 0.3 * (bl_rel ** 2.2))
            w_lobe = 1.0 + lobe_amp * math.sin(lobe_freq * math.pi * bl_rel + phase1)
            w_env = max(stipe_width * 0.5, w_main * w_lobe)
            
        row = []
        for i in range(num_u):
            u = 2.0 * (i / (num_u - 1)) - 1.0
            w_pos = u * (w_env / 2.0)
            
            edge_factor = abs(u) ** 1.5
            
            wave1 = math.sin(ruffle_freq1 * math.pi * t + phase1)
            wave2 = math.sin(ruffle_freq2 * math.pi * t + phase2)
            d_ruffle = edge_factor * ruffle_amp * (wave1 + 0.4 * wave2)
            
            d_cup = (1.0 - u * u) * cup_depth * math.sin(math.pi * t)
            d_edge_b = math.copysign(1.0, u) * edge_factor * 0.15 * ruffle_amp * math.cos(ruffle_freq1 * math.pi * t + phase1)
            
            v_pos = p + (w_pos + d_edge_b) * binormal + (d_ruffle + d_cup) * normal
            v = bm.verts.new(v_pos)
            row.append(v)
        vert_grid.append(row)

    for j in range(num_v - 1):
        for i in range(num_u - 1):
            v1 = vert_grid[j][i]
            v2 = vert_grid[j][i+1]
            v3 = vert_grid[j+1][i+1]
            v4 = vert_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm


def create_holdfast_bmesh():
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.22)
    
    for v in bm.verts:
        v.co.z = max(0.0, v.co.z * 0.65 + 0.04)
        v.co.x *= 1.15
        v.co.y *= 1.15
        
    num_tendrils = 9
    for k in range(num_tendrils):
        angle = (2.0 * math.pi / num_tendrils) * k + random.uniform(-0.15, 0.15)
        r_start = 0.18
        r_end = 0.38 + random.uniform(-0.04, 0.07)
        
        t_pts = []
        steps = 6
        for s in range(steps):
            frac = s / (steps - 1)
            r = r_start + (r_end - r_start) * frac
            z = max(0.0, 0.07 * (1.0 - frac) + random.uniform(-0.008, 0.008))
            a = angle + math.sin(frac * math.pi) * 0.12
            t_pts.append(Vector((r * math.cos(a), r * math.sin(a), z)))
            
        for s in range(steps - 1):
            p1, p2 = t_pts[s], t_pts[s+1]
            rad = 0.038 * (1.0 - 0.55 * (s / steps))
            dir_vec = (p2 - p1).normalized()
            side_vec = Vector((-dir_vec.y, dir_vec.x, 0.0)).normalized() * rad
            up_vec = Vector((0.0, 0.0, rad))
            
            v1 = bm.verts.new(p1 + side_vec)
            v2 = bm.verts.new(p1 - side_vec)
            v3 = bm.verts.new(p2 - side_vec)
            v4 = bm.verts.new(p2 + side_vec)
            bm.faces.new((v1, v2, v3, v4))
            
            v5 = bm.verts.new(p1 + up_vec)
            v6 = bm.verts.new(p2 + up_vec)
            bm.faces.new((v1, v4, v6, v5))
            bm.faces.new((v2, v5, v6, v3))
            
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm


def build_seaweed_plant():
    clear_scene()
    random.seed(101)
    
    created_objects = []
    
    # Base holdfast
    bm_holdfast = create_holdfast_bmesh()
    mesh_holdfast = bpy.data.meshes.new("Holdfast_Mesh")
    bm_holdfast.to_mesh(mesh_holdfast)
    bm_holdfast.free()
    obj_holdfast = bpy.data.objects.new("Holdfast", mesh_holdfast)
    bpy.context.collection.objects.link(obj_holdfast)
    created_objects.append(obj_holdfast)
    
    # Outer layer of broad ruffled blades
    num_outer = 9
    for k in range(num_outer):
        base_angle = (2.0 * math.pi / num_outer) * k
        yaw = base_angle + random.uniform(-0.2, 0.2)
        height = random.uniform(2.1, 2.7)
        max_width = random.uniform(0.48, 0.68)
        tilt = random.uniform(0.24, 0.40)
        curl = random.uniform(-0.12, 0.25)
        twist = random.uniform(-0.35, 0.35)
        ruffle_amp = random.uniform(0.07, 0.11)
        ruffle_freq1 = random.uniform(14.0, 20.0)
        ruffle_freq2 = random.uniform(30.0, 42.0)
        lobe_freq = random.uniform(3.0, 5.5)
        lobe_amp = random.uniform(0.12, 0.22)
        cup_depth = random.uniform(0.03, 0.07)
        phase1 = random.uniform(0.0, math.pi * 2)
        phase2 = random.uniform(0.0, math.pi * 2)
        
        bm_blade = generate_blade_bmesh(
            height=height,
            max_width=max_width,
            stipe_width=0.05,
            stipe_len_ratio=0.11,
            yaw=yaw,
            tilt=tilt,
            curl=curl,
            twist=twist,
            ruffle_freq1=ruffle_freq1,
            ruffle_freq2=ruffle_freq2,
            ruffle_amp=ruffle_amp,
            lobe_freq=lobe_freq,
            lobe_amp=lobe_amp,
            cup_depth=cup_depth,
            phase1=phase1,
            phase2=phase2,
            num_u=15,
            num_v=48
        )
        
        mesh_blade = bpy.data.meshes.new(f"Blade_Outer_{k}")
        bm_blade.to_mesh(mesh_blade)
        bm_blade.free()
        
        obj_blade = bpy.data.objects.new(f"Blade_Outer_{k}", mesh_blade)
        bpy.context.collection.objects.link(obj_blade)
        created_objects.append(obj_blade)
        
    # Inner layer of younger upright blades
    num_inner = 6
    for k in range(num_inner):
        base_angle = (2.0 * math.pi / num_inner) * k + (math.pi / num_inner)
        yaw = base_angle + random.uniform(-0.25, 0.25)
        height = random.uniform(1.4, 2.0)
        max_width = random.uniform(0.35, 0.52)
        tilt = random.uniform(0.08, 0.18)
        curl = random.uniform(0.05, 0.28)
        twist = random.uniform(-0.4, 0.4)
        ruffle_amp = random.uniform(0.05, 0.085)
        ruffle_freq1 = random.uniform(16.0, 24.0)
        ruffle_freq2 = random.uniform(32.0, 48.0)
        lobe_freq = random.uniform(3.5, 6.0)
        lobe_amp = random.uniform(0.10, 0.18)
        cup_depth = random.uniform(0.02, 0.05)
        phase1 = random.uniform(0.0, math.pi * 2)
        phase2 = random.uniform(0.0, math.pi * 2)
        
        bm_blade = generate_blade_bmesh(
            height=height,
            max_width=max_width,
            stipe_width=0.04,
            stipe_len_ratio=0.14,
            yaw=yaw,
            tilt=tilt,
            curl=curl,
            twist=twist,
            ruffle_freq1=ruffle_freq1,
            ruffle_freq2=ruffle_freq2,
            ruffle_amp=ruffle_amp,
            lobe_freq=lobe_freq,
            lobe_amp=lobe_amp,
            cup_depth=cup_depth,
            phase1=phase1,
            phase2=phase2,
            num_u=13,
            num_v=40
        )
        
        mesh_blade = bpy.data.meshes.new(f"Blade_Inner_{k}")
        bm_blade.to_mesh(mesh_blade)
        bm_blade.free()
        
        obj_blade = bpy.data.objects.new(f"Blade_Inner_{k}", mesh_blade)
        bpy.context.collection.objects.link(obj_blade)
        created_objects.append(obj_blade)
        
    # Apply modifiers to refine geometry thickness and organic smoothing
    for obj in created_objects:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        
        if "Blade" in obj.name:
            mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
            mod_solid.thickness = 0.014
            mod_solid.offset = 0.0
            
            mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
            mod_sub.levels = 2
            mod_sub.render_levels = 2
        else:
            mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
            mod_sub.levels = 2
            mod_sub.render_levels = 2
            
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
            
    # Join into a single unified object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()
    
    final_seaweed = bpy.context.view_layer.objects.active
    final_seaweed.name = "Seaweed_Plant"
    bpy.ops.object.shade_smooth()
    final_seaweed.location = (0, 0, 0)


build_seaweed_plant()