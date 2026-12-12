import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def setup_materials():
    materials = {}
    
    # 1. Soft White Head
    m_head = bpy.data.materials.new(name="Mat_Head_White")
    m_head.use_nodes = True
    bsdf = m_head.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.94, 0.94, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6
    materials["head"] = m_head
    
    # 2. Gray-White Fluffy Chest
    m_chest = bpy.data.materials.new(name="Mat_Chest_White")
    m_chest.use_nodes = True
    bsdf = m_chest.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.80, 0.82, 0.82, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
    materials["chest"] = m_chest

    # 3. Body & Back Dark Brown
    m_body = bpy.data.materials.new(name="Mat_Body_Brown")
    m_body.use_nodes = True
    bsdf = m_body.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.07, 0.04, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.55
    materials["body"] = m_body

    # 4. Upper Feathers Reddish Brown
    m_red_brown = bpy.data.materials.new(name="Mat_Feather_RedBrown")
    m_red_brown.use_nodes = True
    bsdf = m_red_brown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.13, 0.045, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    materials["red_brown"] = m_red_brown

    # 5. Wingtip / Outer Primaries Dark Brown Black
    m_dark_feather = bpy.data.materials.new(name="Mat_Feather_Dark")
    m_dark_feather.use_nodes = True
    bsdf = m_dark_feather.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.025, 0.018, 0.012, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45
    materials["dark_feather"] = m_dark_feather

    # 6. Underwing White/Cream
    m_underwing_white = bpy.data.materials.new(name="Mat_Underwing_White")
    m_underwing_white.use_nodes = True
    bsdf = m_underwing_white.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.87, 0.85, 0.82, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.65
    materials["underwing_white"] = m_underwing_white

    # 7. Beak & Feet Yellow
    m_yellow = bpy.data.materials.new(name="Mat_Yellow_Beak")
    m_yellow.use_nodes = True
    bsdf = m_yellow.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.95, 0.60, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.3
    materials["yellow"] = m_yellow

    # 8. Eyes & Talons Dark Gloss
    m_dark_gloss = bpy.data.materials.new(name="Mat_Dark_Gloss")
    m_dark_gloss.use_nodes = True
    bsdf = m_dark_gloss.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.1
    materials["dark_gloss"] = m_dark_gloss

    # 9. Tail White
    m_tail = bpy.data.materials.new(name="Mat_Tail_White")
    m_tail.use_nodes = True
    bsdf = m_tail.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.94, 0.94, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    materials["tail_white"] = m_tail

    return materials

def create_feather_mesh(name, length=1.0, width=0.18, curve_z=0.035, slotted=False, asymmetric=0.0):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    steps = 10
    spine_verts = []
    left_verts = []
    right_verts = []
    
    for i in range(steps + 1):
        t = i / steps
        y = t * length
        
        if slotted and t > 0.6:
            w_factor = math.sin(math.pi * t) * (1.0 - ((t - 0.6) / 0.4) * 0.45)
        else:
            w_factor = math.sin(math.pi * (t ** 0.65))
            
        w_l = (width * 0.5) * w_factor * (1.0 - asymmetric)
        w_r = (width * 0.5) * w_factor * (1.0 + asymmetric)
        
        z_c = math.sin(math.pi * t) * curve_z
        z_s = z_c + 0.012 * width
        
        v_s = bm.verts.new((0.0, y, z_s))
        v_l = bm.verts.new((-w_l, y, z_c))
        v_r = bm.verts.new((w_r, y, z_c))
        
        spine_verts.append(v_s)
        left_verts.append(v_l)
        right_verts.append(v_r)
        
    for i in range(steps):
        f1 = bm.faces.new([left_verts[i], spine_verts[i], spine_verts[i+1], left_verts[i+1]])
        f2 = bm.faces.new([spine_verts[i], right_verts[i], right_verts[i+1], spine_verts[i+1]])
        f1.smooth = True
        f2.smooth = True
        
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh

def create_bird_body(materials):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.45)
    
    for v in bm.verts:
        y = v.co.z
        x = v.co.x
        z = v.co.y
        
        t = (y + 0.45) / 0.9
        width_mod = 1.0 + 0.3 * math.sin(math.pi * t)
        if y < 0:
            width_mod *= (1.0 + y * 0.7)
            
        v.co.x = x * 0.85 * width_mod
        v.co.y = y * 1.85
        v.co.z = z * 0.75 * width_mod + 0.04 * math.sin(t * math.pi)
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Bird_Body", mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.data.materials.append(materials["body"])
    obj.data.materials.append(materials["chest"])
    
    for poly in obj.data.polygons:
        center = poly.center
        if center.z < 0.05 and center.y > -0.2:
            poly.material_index = 1
        else:
            poly.material_index = 0
            
    return obj

def create_bird_head(materials):
    head_objs = []
    
    # Head mesh
    bm_head = bmesh.new()
    bmesh.ops.create_uvsphere(bm_head, u_segments=20, v_segments=14, radius=0.24)
    for v in bm_head.verts:
        v.co.x *= 0.85
        v.co.y *= 1.15
        if v.co.z > 0.08 and v.co.y > 0.05:
            v.co.y += 0.04
            v.co.z += 0.02
    for f in bm_head.faces:
        f.smooth = True
        
    m_head = bpy.data.meshes.new("Head_Mesh")
    bm_head.to_mesh(m_head)
    bm_head.free()
    
    head_obj = bpy.data.objects.new("Bird_Head", m_head)
    head_obj.location = (0.0, 0.78, 0.14)
    head_obj.data.materials.append(materials["head"])
    bpy.context.collection.objects.link(head_obj)
    head_objs.append(head_obj)
    
    # Hooked Beak
    bm_b = bmesh.new()
    beak_steps = 10
    v_ring_prev = []
    for i in range(beak_steps + 1):
        t = i / beak_steps
        y_pos = t * 0.38
        z_drop = - (t ** 2.2) * 0.22
        r_x = 0.09 * (1.0 - t * 0.88)
        r_z = 0.11 * (1.0 - t * 0.82)
        
        v_ring = []
        num_ring_verts = 8
        for j in range(num_ring_verts):
            ang = j * (2 * math.pi / num_ring_verts)
            vx = r_x * math.cos(ang)
            vz = z_drop + r_z * math.sin(ang)
            vy = y_pos
            v_ring.append(bm_b.verts.new((vx, vy, vz)))
            
        if i > 0:
            for j in range(num_ring_verts):
                j_next = (j + 1) % num_ring_verts
                f = bm_b.faces.new([v_ring_prev[j], v_ring_prev[j_next], v_ring[j_next], v_ring[j]])
                f.smooth = True
        v_ring_prev = v_ring
        
    bm_b.faces.new(v_ring_prev[::-1])
    
    m_beak = bpy.data.meshes.new("Beak_Mesh")
    bm_b.to_mesh(m_beak)
    bm_b.free()
    
    beak_obj = bpy.data.objects.new("Bird_Beak", m_beak)
    beak_obj.location = (0.0, 0.98, 0.12)
    beak_obj.data.materials.append(materials["yellow"])
    bpy.context.collection.objects.link(beak_obj)
    head_objs.append(beak_obj)

    # Eyes
    for side in [-1, 1]:
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eye, u_segments=12, v_segments=8, radius=0.045)
        for f in bm_eye.faces:
            f.smooth = True
        m_eye = bpy.data.meshes.new(f"Eye_Mesh_{side}")
        bm_eye.to_mesh(m_eye)
        bm_eye.free()
        
        eye_obj = bpy.data.objects.new(f"Bird_Eye_{'L' if side>0 else 'R'}", m_eye)
        eye_obj.location = (side * 0.14, 0.88, 0.18)
        eye_obj.data.materials.append(materials["dark_gloss"])
        bpy.context.collection.objects.link(eye_obj)
        head_objs.append(eye_obj)
        
    return head_objs

def create_bird_tail(materials):
    tail_mesh_base = create_feather_mesh("Tail_Feather_Template", length=1.1, width=0.22, curve_z=0.02)
    
    num_feathers = 12
    tail_group = []
    
    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        angle_deg = -32.0 + t * 64.0
        angle_rad = math.radians(angle_deg)
        z_rot = math.radians(-5.0 + math.sin(math.pi * t) * 4.0)
        
        obj = bpy.data.objects.new(f"Tail_Feather_{i}", tail_mesh_base)
        obj.location = (0.0, -0.75, -0.02 + math.sin(math.pi * t) * 0.02)
        obj.rotation_euler = Euler((math.radians(175.0), z_rot, angle_rad), 'XYZ')
        
        len_factor = 0.9 + 0.15 * math.sin(math.pi * t)
        obj.scale = (1.0, len_factor, 1.0)
        
        obj.data.materials.append(materials["tail_white"])
        bpy.context.collection.objects.link(obj)
        tail_group.append(obj)
        
    return tail_group

def duplicate_and_mirror_obj(obj, name):
    src_mesh = obj.data
    new_mesh = src_mesh.copy()
    new_mesh.name = name + "_mesh"
    
    for v in new_mesh.vertices:
        v.co.x = -v.co.x
        
    for poly in new_mesh.polygons:
        poly.vertices = poly.vertices[::-1]
        
    new_mesh.update()
    
    r_obj = bpy.data.objects.new(name, new_mesh)
    loc = obj.location
    r_obj.location = (-loc.x, loc.y, loc.z)
    
    rot = obj.rotation_euler
    r_obj.rotation_euler = Euler((rot.x, -rot.y, -rot.z), 'XYZ')
    
    for mat in src_mesh.materials:
        r_obj.data.materials.append(mat)
        
    return r_obj

def create_wings(materials):
    mesh_sec = create_feather_mesh("Mesh_Secondary", length=1.05, width=0.18, curve_z=0.035)
    mesh_prim_inner = create_feather_mesh("Mesh_Prim_Inner", length=1.25, width=0.17, curve_z=0.04)
    mesh_prim_outer = create_feather_mesh("Mesh_Prim_Outer", length=1.55, width=0.17, curve_z=0.05, slotted=True, asymmetric=0.15)
    mesh_cov_upper = create_feather_mesh("Mesh_Cov_Upper", length=0.48, width=0.15, curve_z=0.02)
    mesh_cov_under = create_feather_mesh("Mesh_Cov_Under", length=0.52, width=0.16, curve_z=-0.02)
    
    left_wing_objs = []
    
    # Secondary feathers (forearm)
    num_secondaries = 14
    for i in range(num_secondaries):
        t = i / (num_secondaries - 1)
        x = 0.35 + t * (2.4 - 0.35)
        y = 0.22 - t * 0.18
        z = 0.05 - t * 0.02
        
        rot_y = math.radians(170.0 + t * 12.0)
        rot_x = math.radians(-4.0 + math.sin(t * math.pi) * 3.0)
        rot_z = math.radians(2.0 + t * 8.0)
        
        sec_obj = bpy.data.objects.new(f"L_Secondary_{i}", mesh_sec)
        sec_obj.location = (x, y, z)
        sec_obj.rotation_euler = Euler((rot_x, rot_y, rot_z), 'XYZ')
        sec_obj.scale = (1.0, 0.92 + 0.18 * math.sin(math.pi * t), 1.0)
        
        if t < 0.6:
            sec_obj.data.materials.append(materials["red_brown"])
        else:
            sec_obj.data.materials.append(materials["dark_feather"])
            
        bpy.context.collection.objects.link(sec_obj)
        left_wing_objs.append(sec_obj)

    # Primary flight feathers (wingtip hand)
    num_primaries = 10
    for i in range(num_primaries):
        t = i / (num_primaries - 1)
        x = 2.4 + t * 1.8
        y = 0.04 - t * 0.35
        z = 0.03 - t * 0.04
        
        angle_deg = 172.0 - (t ** 1.3) * 75.0
        rot_y = math.radians(angle_deg)
        rot_x = math.radians(-3.0 + t * 5.0)
        rot_z = math.radians(10.0 + t * 15.0)
        
        is_outer = (i >= 5)
        mesh_to_use = mesh_prim_outer if is_outer else mesh_prim_inner
        
        prim_obj = bpy.data.objects.new(f"L_Primary_{i+1}", mesh_to_use)
        prim_obj.location = (x, y, z)
        prim_obj.rotation_euler = Euler((rot_x, rot_y, rot_z), 'XYZ')
        
        p_len = 0.95 + 0.55 * math.sin(math.pi * (t ** 0.8))
        prim_obj.scale = (1.0 + t * 0.1, p_len, 1.0)
        prim_obj.data.materials.append(materials["dark_feather"])
        
        bpy.context.collection.objects.link(prim_obj)
        left_wing_objs.append(prim_obj)

    # Greater Upper Coverts
    num_cov1 = 18
    for i in range(num_cov1):
        t = i / (num_cov1 - 1)
        x = 0.38 + t * (3.8 - 0.38)
        y = 0.20 - t * 0.22 + 0.08
        z = 0.07 - t * 0.02
        
        rot_y = math.radians(168.0 + t * 35.0)
        
        cov_obj = bpy.data.objects.new(f"L_Cov_Greater_{i}", mesh_cov_upper)
        cov_obj.location = (x, y, z)
        cov_obj.rotation_euler = Euler((0.0, rot_y, math.radians(5.0)), 'XYZ')
        cov_obj.scale = (1.0, 0.9 + 0.2 * math.sin(math.pi * t), 1.0)
        cov_obj.data.materials.append(materials["red_brown"])
        
        bpy.context.collection.objects.link(cov_obj)
        left_wing_objs.append(cov_obj)

    # Median Upper Coverts
    num_cov2 = 14
    for i in range(num_cov2):
        t = i / (num_cov2 - 1)
        x = 0.40 + t * (2.8 - 0.40)
        y = 0.22 - t * 0.15 + 0.14
        z = 0.08
        
        rot_y = math.radians(165.0 + t * 20.0)
        
        cov_obj = bpy.data.objects.new(f"L_Cov_Median_{i}", mesh_cov_upper)
        cov_obj.location = (x, y, z)
        cov_obj.rotation_euler = Euler((0.0, rot_y, math.radians(3.0)), 'XYZ')
        cov_obj.scale = (0.85, 0.65, 1.0)
        cov_obj.data.materials.append(materials["body"])
        
        bpy.context.collection.objects.link(cov_obj)
        left_wing_objs.append(cov_obj)

    # Underwing Coverts (White near body -> dark brown-black at wingtips)
    num_und = 16
    for i in range(num_und):
        t = i / (num_und - 1)
        x = 0.38 + t * (3.5 - 0.38)
        y = 0.18 - t * 0.20 + 0.06
        z = 0.02 - t * 0.02
        
        rot_y = math.radians(172.0 + t * 25.0)
        
        und_obj = bpy.data.objects.new(f"L_Underwing_{i}", mesh_cov_under)
        und_obj.location = (x, y, z)
        und_obj.rotation_euler = Euler((math.radians(180.0), rot_y, math.radians(-5.0)), 'XYZ')
        und_obj.scale = (1.1, 0.85 + 0.2 * math.sin(math.pi * t), 1.0)
        
        if t < 0.48:
            und_obj.data.materials.append(materials["underwing_white"])
        else:
            und_obj.data.materials.append(materials["dark_feather"])
            
        bpy.context.collection.objects.link(und_obj)
        left_wing_objs.append(und_obj)

    # Wing Leading Edge Arm Structural Core
    bm_arm = bmesh.new()
    arm_pts = 16
    ring_prev = []
    for i in range(arm_pts):
        t = i / (arm_pts - 1)
        x = 0.3 + t * (4.2 - 0.3)
        y = 0.32 - t * 0.42 + 0.05 * math.sin(math.pi * t)
        z = 0.06 - t * 0.04
        
        radius = 0.09 * (1.0 - t * 0.75)
        ring = []
        for j in range(8):
            ang = j * (2 * math.pi / 8)
            rx = x + radius * 0.4 * math.cos(ang)
            ry = y + radius * math.sin(ang)
            rz = z + radius * 0.4 * math.cos(ang + 0.5)
            ring.append(bm_arm.verts.new((rx, ry, rz)))
            
        if i > 0:
            for j in range(8):
                j_next = (j + 1) % 8
                f = bm_arm.faces.new([ring_prev[j], ring_prev[j_next], ring[j_next], ring[j]])
                f.smooth = True
        ring_prev = ring
        
    mesh_arm = bpy.data.meshes.new("L_Wing_Arm_Mesh")
    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()
    
    arm_obj = bpy.data.objects.new("L_Wing_Arm", mesh_arm)
    arm_obj.data.materials.append(materials["body"])
    bpy.context.collection.objects.link(arm_obj)
    left_wing_objs.append(arm_obj)
    
    # Duplicate and mirror for Right Wing
    right_wing_objs = []
    for obj in left_wing_objs:
        r_obj = duplicate_and_mirror_obj(obj, obj.name.replace("L_", "R_"))
        bpy.context.collection.objects.link(r_obj)
        right_wing_objs.append(r_obj)
        
    return left_wing_objs + right_wing_objs

def create_legs(materials):
    leg_objs = []
    
    for side in [-1, 1]:
        # Thigh sleeve
        bm_thigh = bmesh.new()
        bmesh.ops.create_uvsphere(bm_thigh, u_segments=10, v_segments=8, radius=0.08)
        for v in bm_thigh.verts:
            v.co.y *= 1.8
            v.co.z *= 0.8
        for f in bm_thigh.faces:
            f.smooth = True
        m_thigh = bpy.data.meshes.new(f"Thigh_Mesh_{side}")
        bm_thigh.to_mesh(m_thigh)
        bm_thigh.free()
        
        thigh_obj = bpy.data.objects.new(f"Leg_Thigh_{'L' if side>0 else 'R'}", m_thigh)
        thigh_obj.location = (side * 0.18, -0.60, -0.12)
        thigh_obj.rotation_euler = Euler((math.radians(25.0), 0.0, side * math.radians(10.0)), 'XYZ')
        thigh_obj.data.materials.append(materials["chest"])
        bpy.context.collection.objects.link(thigh_obj)
        leg_objs.append(thigh_obj)
        
        # Foot & toes
        bm_foot = bmesh.new()
        toe_dirs = [
            (math.radians(-20), math.radians(20)),
            (0, 0),
            (math.radians(20), math.radians(20)),
            (0, math.radians(-150))
        ]
        for t_idx, (t_yaw, t_pitch) in enumerate(toe_dirs):
            toe_len = 0.12 if t_idx != 1 else 0.15
            bmesh.ops.create_cone(bm_foot, cap_ends=True, segments=6, radius1=0.018, radius2=0.008, depth=toe_len)
            
        m_foot = bpy.data.meshes.new(f"Foot_Mesh_{side}")
        bm_foot.to_mesh(m_foot)
        bm_foot.free()
        
        foot_obj = bpy.data.objects.new(f"Leg_Foot_{'L' if side>0 else 'R'}", m_foot)
        foot_obj.location = (side * 0.18, -0.75, -0.18)
        foot_obj.rotation_euler = Euler((math.radians(45.0), 0.0, 0.0), 'XYZ')
        foot_obj.data.materials.append(materials["yellow"])
        bpy.context.collection.objects.link(foot_obj)
        leg_objs.append(foot_obj)
        
    return leg_objs

def assemble_bird():
    clear_scene()
    materials = setup_materials()
    
    all_parts = []
    
    # 1. Body
    body_obj = create_bird_body(materials)
    all_parts.append(body_obj)
    
    # 2. Head, Beak & Eyes
    head_objs = create_bird_head(materials)
    all_parts.extend(head_objs)
    
    # 3. Tail
    tail_objs = create_bird_tail(materials)
    all_parts.extend(tail_objs)
    
    # 4. Wings
    wing_objs = create_wings(materials)
    all_parts.extend(wing_objs)
    
    # 5. Legs & Talons
    leg_objs = create_legs(materials)
    all_parts.extend(leg_objs)
    
    # Join into single unified 3D object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_parts:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()
    
    final_bird = bpy.context.view_layer.objects.active
    final_bird.name = "Soaring_Raptor"
    
    # Center origin to bounds
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    final_bird.location = (0.0, 0.0, 0.0)

assemble_bird()