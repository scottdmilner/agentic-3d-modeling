import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # Carapace Material
    mat_carapace = bpy.data.materials.new(name="Carapace_Material")
    mat_carapace.use_nodes = True
    bsdf = mat_carapace.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.22, 0.05, 0.02, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.25

    # Dominant Claw Material
    mat_dom_claw = bpy.data.materials.new(name="DominantClaw_Material")
    mat_dom_claw.use_nodes = True
    bsdf_c = mat_dom_claw.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.75, 0.12, 0.05, 1.0)
        bsdf_c.inputs['Roughness'].default_value = 0.20

    # Minor Claw Material
    mat_sub_claw = bpy.data.materials.new(name="MinorClaw_Material")
    mat_sub_claw.use_nodes = True
    bsdf_sub = mat_sub_claw.node_tree.nodes.get("Principled BSDF")
    if bsdf_sub:
        bsdf_sub.inputs['Base Color'].default_value = (0.45, 0.08, 0.03, 1.0)
        bsdf_sub.inputs['Roughness'].default_value = 0.25

    # Walking Leg Material
    mat_leg = bpy.data.materials.new(name="Leg_Material")
    mat_leg.use_nodes = True
    bsdf_l = mat_leg.node_tree.nodes.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Base Color'].default_value = (0.72, 0.25, 0.05, 1.0)
        bsdf_l.inputs['Roughness'].default_value = 0.30

    # Eyestalk & Cornea Materials
    mat_eyestalk = bpy.data.materials.new(name="Eyestalk_Material")
    mat_eyestalk.use_nodes = True
    bsdf_es = mat_eyestalk.node_tree.nodes.get("Principled BSDF")
    if bsdf_es:
        bsdf_es.inputs['Base Color'].default_value = (0.85, 0.82, 0.75, 1.0)
        bsdf_es.inputs['Roughness'].default_value = 0.35

    mat_cornea = bpy.data.materials.new(name="Cornea_Material")
    mat_cornea.use_nodes = True
    bsdf_co = mat_cornea.node_tree.nodes.get("Principled BSDF")
    if bsdf_co:
        bsdf_co.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_co.inputs['Roughness'].default_value = 0.05

    return {
        'carapace': mat_carapace,
        'dom_claw': mat_dom_claw,
        'sub_claw': mat_sub_claw,
        'leg': mat_leg,
        'eyestalk': mat_eyestalk,
        'cornea': mat_cornea
    }

def create_carapace(materials):
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        r_xy = math.sqrt(x * x + y * y)
        
        # Base scale for wide, low-profile shore crab carapace
        # Width: ~1.4, Length: ~1.0, Height: ~0.35
        y_scaled = y * 0.85
        
        # Flattening and smooth convex dome top / flat ventral bottom
        if z >= 0:
            z_scaled = z * 0.35 * (1.0 - 0.18 * (x * x + y * y))
        else:
            z_scaled = z * 0.20
            if abs(x) < 0.5 and abs(y) < 0.5:
                z_scaled -= 0.02 * (1.0 - (x * x + y * y))
                
        # Lateral width expansion, tapering at posterior
        width_factor = 1.30 + 0.20 * math.cos(y * math.pi * 0.75) if y > -0.5 else 0.85
        x_scaled = x * width_factor
        
        # Posterior margin truncation
        if y_scaled < -0.42:
            y_scaled = -0.42 + (y_scaled + 0.42) * 0.25
            
        # Smooth continuous anterolateral teeth along lateral margins
        if r_xy > 0.65 and y_scaled > -0.2 and y_scaled < 0.5:
            angle = math.atan2(abs(x_scaled), y_scaled)
            tooth_wave = 0.022 * math.sin(angle * 8.0) * max(0.0, math.cos((y_scaled - 0.1) * 2.2))
            x_scaled += math.copysign(tooth_wave, x_scaled)
            
        # Frontal rostrum and eye orbital notches at front margin
        if y_scaled > 0.50:
            abs_x = abs(x_scaled)
            if abs_x < 0.09:
                y_scaled += 0.025
            elif 0.09 <= abs_x <= 0.26:
                y_scaled -= 0.035 * math.sin((abs_x - 0.09) / 0.17 * math.pi)
                
        v.co = Vector((x_scaled, y_scaled, z_scaled))

    bm.to_mesh(mesh)
    bm.free()
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    obj.data.materials.append(materials['carapace'])
    return obj

def create_eyestalks(materials, parent_obj):
    for is_right in [True, False]:
        side = 1.0 if is_right else -1.0
        socket_pos = Vector((side * 0.16, 0.50, 0.02))
        
        # Small cylindrical eyestalk
        bm_stalk = bmesh.new()
        bmesh.ops.create_cone(
            bm_stalk,
            cap_ends=True,
            segments=16,
            radius1=0.018,
            radius2=0.016,
            depth=0.07
        )
        for v in bm_stalk.verts:
            v.co.z += 0.035
            
        mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
        bm_stalk.to_mesh(mesh_stalk)
        bm_stalk.free()
        
        stalk_obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh_stalk)
        bpy.context.collection.objects.link(stalk_obj)
        stalk_obj.parent = parent_obj
        stalk_obj.location = socket_pos
        stalk_obj.rotation_euler = Euler((math.radians(25), math.radians(-side * 12), math.radians(side * 8)), 'XYZ')
        stalk_obj.data.materials.append(materials['eyestalk'])
        for p in mesh_stalk.polygons:
            p.use_smooth = True
        
        # Small rounded eye sphere at tip
        bm_cornea = bmesh.new()
        bmesh.ops.create_uvsphere(bm_cornea, u_segments=16, v_segments=12, radius=0.024)
        mesh_cornea = bpy.data.meshes.new(f"CorneaMesh_{'R' if is_right else 'L'}")
        bm_cornea.to_mesh(mesh_cornea)
        bm_cornea.free()
        
        cornea_obj = bpy.data.objects.new(f"Cornea_{'R' if is_right else 'L'}", mesh_cornea)
        bpy.context.collection.objects.link(cornea_obj)
        cornea_obj.parent = stalk_obj
        cornea_obj.location = Vector((0, 0, 0.07))
        cornea_obj.data.materials.append(materials['cornea'])
        for p in mesh_cornea.polygons:
            p.use_smooth = True

def create_maxillipeds(materials, parent_obj):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.045
        v.co.y *= 0.065
        v.co.z *= 0.012
        if v.co.y > 0:
            v.co.x *= 0.8
            
    mesh = bpy.data.meshes.new("MaxillipedMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    for is_right in [True, False]:
        side = 1.0 if is_right else -1.0
        obj = bpy.data.objects.new(f"Maxilliped_{'R' if is_right else 'L'}", mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent_obj
        obj.location = Vector((side * 0.05, 0.44, -0.07))
        obj.rotation_euler = Euler((math.radians(30), math.radians(-side * 6), math.radians(side * 5)), 'XYZ')
        obj.data.materials.append(materials['carapace'])
        for p in mesh.polygons:
            p.use_smooth = True

def create_segment_between(p_start, p_end, r_start, r_end, mat, name, parent_obj=None, flattened=0.75):
    vec = p_end - p_start
    length = vec.length
    if length < 0.001:
        return None
    
    dir_norm = vec.normalized()
    rot_quat = Vector((0, 0, 1)).rotation_difference(dir_norm)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=16,
        radius1=r_start,
        radius2=r_end,
        depth=length
    )
    
    for v in bm.verts:
        v.co.y *= flattened
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    midpoint = (p_start + p_end) * 0.5
    obj.location = midpoint
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    
    if parent_obj:
        obj.parent = parent_obj
        
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj

def create_walking_legs(materials, parent_obj):
    # Joint positions defined for Right side (+X), mirrored perfectly to Left (-X)
    right_legs_data = [
        # Leg 0 (Front)
        {
            'P0': Vector((0.45,  0.28, -0.08)),
            'P1': Vector((0.68,  0.40,  0.01)),
            'P2': Vector((0.88,  0.48, -0.10)),
            'P3': Vector((1.06,  0.53, -0.24)),
            'P4': Vector((1.18,  0.55, -0.34))
        },
        # Leg 1 (Middle-front)
        {
            'P0': Vector((0.52,  0.06, -0.08)),
            'P1': Vector((0.80,  0.08,  0.02)),
            'P2': Vector((1.04,  0.06, -0.11)),
            'P3': Vector((1.24,  0.03, -0.26)),
            'P4': Vector((1.36,  0.01, -0.36))
        },
        # Leg 2 (Middle-back)
        {
            'P0': Vector((0.50, -0.16, -0.08)),
            'P1': Vector((0.76, -0.24,  0.01)),
            'P2': Vector((0.98, -0.32, -0.11)),
            'P3': Vector((1.16, -0.39, -0.25)),
            'P4': Vector((1.26, -0.44, -0.34))
        },
        # Leg 3 (Back)
        {
            'P0': Vector((0.42, -0.38, -0.08)),
            'P1': Vector((0.62, -0.53, -0.01)),
            'P2': Vector((0.80, -0.67, -0.11)),
            'P3': Vector((0.95, -0.79, -0.24)),
            'P4': Vector((1.03, -0.87, -0.32))
        }
    ]
    
    radii = [
        (0.046, 0.038),  # Merus
        (0.038, 0.032),  # Carpus
        (0.032, 0.022),  # Propodus
        (0.022, 0.005)   # Dactylus (tapered tip)
    ]

    for idx, leg_points in enumerate(right_legs_data):
        for is_right in [True, False]:
            side_str = 'R' if is_right else 'L'
            side_sign = 1.0 if is_right else -1.0
            
            # Mirror X coordinates for left side legs
            P0 = Vector((side_sign * leg_points['P0'].x, leg_points['P0'].y, leg_points['P0'].z))
            P1 = Vector((side_sign * leg_points['P1'].x, leg_points['P1'].y, leg_points['P1'].z))
            P2 = Vector((side_sign * leg_points['P2'].x, leg_points['P2'].y, leg_points['P2'].z))
            P3 = Vector((side_sign * leg_points['P3'].x, leg_points['P3'].y, leg_points['P3'].z))
            P4 = Vector((side_sign * leg_points['P4'].x, leg_points['P4'].y, leg_points['P4'].z))
            
            pts = [P0, P1, P2, P3, P4]
            seg_names = ["Merus", "Carpus", "Propodus", "Dactyl"]
            
            for s_idx in range(4):
                create_segment_between(
                    pts[s_idx],
                    pts[s_idx+1],
                    radii[s_idx][0],
                    radii[s_idx][1],
                    materials['leg'],
                    f"Leg_{idx+1}_{seg_names[s_idx]}_{side_str}",
                    parent_obj=parent_obj,
                    flattened=0.72
                )

def create_propodus_mesh(scale, side, name):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=0.12 * scale)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.82
        z *= 1.15
        
        if y > 0:
            prog = y / (0.12 * scale)
            y_ext = y * (1.0 + 1.65 * prog)
            x_ext = x * max(0.12, 1.0 - prog * 0.65) - side * (prog ** 1.6) * 0.04 * scale
            z_ext = z * max(0.12, 1.0 - prog * 0.65) - (prog ** 1.6) * 0.03 * scale
            
            # Tooth ridge on inner edge of fixed lower finger
            if prog > 0.4 and z > -0.02 * scale:
                tooth = max(0.0, math.sin(prog * math.pi * 6.0)) * 0.012 * scale
                z_ext += tooth
                
            x, y, z = x_ext, y_ext, z_ext
        else:
            y *= 0.90
            
        v.co = Vector((x, y, z))
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_dactylus_mesh(scale, side, name):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.08 * scale)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.70
        z *= 0.80
        
        if y > 0:
            prog = y / (0.08 * scale)
            y_ext = y * (1.0 + 1.85 * prog)
            x_ext = x * max(0.10, 1.0 - prog * 0.70) - side * (prog ** 1.6) * 0.035 * scale
            z_ext = z * max(0.10, 1.0 - prog * 0.70) - (prog ** 1.6) * 0.05 * scale
            
            # Tooth ridge on inner edge of upper movable finger
            if prog > 0.3 and z < 0.02 * scale:
                tooth = max(0.0, math.sin(prog * math.pi * 6.0)) * 0.010 * scale
                z_ext -= tooth
                
            x, y, z = x_ext, y_ext, z_ext
        else:
            y *= 0.60
            
        v.co = Vector((x, y, z))
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_chelipeds(materials, parent_obj):
    # Dominant Claw (Right, +X) & Minor Claw (Left, -X)
    claws_setup = [
        {
            'is_dominant': True,
            'is_right': True,
            'scale': 1.40,
            'mat': materials['dom_claw'],
            'C0': Vector((0.22, 0.38, -0.08)),
            'C1': Vector((0.42, 0.50, -0.04)),
            'C2': Vector((0.32, 0.68,  0.00)),
            'C3': Vector((0.26, 0.84,  0.03)),
            'rot': Euler((math.radians(-6), math.radians(-16), math.radians(-24)), 'XYZ'),
            'dact_open': 24.0
        },
        {
            'is_dominant': False,
            'is_right': False,
            'scale': 0.85,
            'mat': materials['sub_claw'],
            'C0': Vector((-0.22, 0.38, -0.08)),
            'C1': Vector((-0.38, 0.48, -0.05)),
            'C2': Vector((-0.28, 0.63, -0.01)),
            'C3': Vector((-0.22, 0.76,  0.02)),
            'rot': Euler((math.radians(-6), math.radians(16), math.radians(24)), 'XYZ'),
            'dact_open': 18.0
        }
    ]

    for cdata in claws_setup:
        side_str = 'R' if cdata['is_right'] else 'L'
        side = 1.0 if cdata['is_right'] else -1.0
        scale = cdata['scale']
        mat = cdata['mat']
        
        # 1. Merus segment (C0 -> C1)
        create_segment_between(
            cdata['C0'], cdata['C1'],
            0.062 * scale, 0.058 * scale,
            mat, f"Claw_Merus_{side_str}", parent_obj=parent_obj, flattened=0.85
        )
        
        # 2. Carpus segment (C1 -> C2)
        create_segment_between(
            cdata['C1'], cdata['C2'],
            0.064 * scale, 0.072 * scale,
            mat, f"Claw_Carpus_{side_str}", parent_obj=parent_obj, flattened=0.85
        )
        
        # 3. Propodus (Palm + Fixed Finger)
        mesh_p = create_propodus_mesh(scale, side, f"Claw_Propodus_{side_str}")
        obj_prop = bpy.data.objects.new(f"Claw_Propodus_{side_str}", mesh_p)
        bpy.context.collection.objects.link(obj_prop)
        obj_prop.parent = parent_obj
        obj_prop.location = cdata['C3']
        obj_prop.rotation_euler = cdata['rot']
        obj_prop.data.materials.append(mat)
        
        mod_p = obj_prop.modifiers.new("Subsurf", 'SUBSURF')
        mod_p.levels = 1
        mod_p.render_levels = 2
        for p in mesh_p.polygons:
            p.use_smooth = True
            
        # 4. Dactylus (Movable Upper Finger)
        mesh_d = create_dactylus_mesh(scale, side, f"Claw_Dactyl_{side_str}")
        obj_dact = bpy.data.objects.new(f"Claw_Dactyl_{side_str}", mesh_d)
        bpy.context.collection.objects.link(obj_dact)
        obj_dact.parent = obj_prop
        obj_dact.location = Vector((0.0, 0.05 * scale, 0.055 * scale))
        obj_dact.rotation_euler = Euler((math.radians(cdata['dact_open']), 0, 0), 'XYZ')
        obj_dact.data.materials.append(mat)
        
        mod_d = obj_dact.modifiers.new("Subsurf", 'SUBSURF')
        mod_d.levels = 1
        mod_d.render_levels = 2
        for p in mesh_d.polygons:
            p.use_smooth = True

def main():
    clear_scene()
    materials = create_materials()
    
    # Central smooth carapace
    carapace = create_carapace(materials)
    
    # Anterior structures (eyestalks & mouthparts)
    create_eyestalks(materials, parent_obj=carapace)
    create_maxillipeds(materials, parent_obj=carapace)
    
    # 8 symmetrical jointed walking legs
    create_walking_legs(materials, parent_obj=carapace)
    
    # 2 articulated chelipeds with open pincers
    create_chelipeds(materials, parent_obj=carapace)
    
    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()
