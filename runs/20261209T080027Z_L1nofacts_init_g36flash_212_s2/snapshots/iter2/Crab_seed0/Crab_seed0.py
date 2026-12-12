import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def create_carapace():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        # Base dimensions for wide shore crab
        sx, sy = 1.55, 1.15
        sz = 0.38 if z >= 0 else 0.22
        
        x *= sx
        y *= sy
        z *= sz
        
        angle = math.atan2(y, abs(x))
        r_xy = math.sqrt((x / sx)**2 + (y / sy)**2)
        
        if v.co.z > 0:
            # Cervical H-groove depression
            h_dep = math.exp(-((y - 0.05)**2 / 0.06 + (abs(x) - 0.3)**2 / 0.1)) * 0.05
            # Central gastric bulge
            g_bulge = math.exp(-(y - 0.25)**2 / 0.08 - x**2 / 0.2) * 0.06
            z += g_bulge - h_dep
        else:
            # Sternum indentation underneath
            if abs(x) < 0.6 and y < 0.2:
                z += 0.04 * (1.0 - abs(x) / 0.6)
                
        # 5 distinct anterolateral serrated teeth on each side margin
        if 0.12 < angle < 1.35 and r_xy > 0.55:
            t_phase = (angle - 0.12) / (1.35 - 0.12) * 5.0 * math.pi * 2.0
            tooth = math.sin(t_phase) + 0.3 * math.sin(2 * t_phase)
            if tooth > 0:
                tooth_mag = (tooth**0.8) * 0.10 * (r_xy**2)
                x += math.copysign(tooth_mag * math.cos(angle), x)
                y += tooth_mag * math.sin(angle)
                
        # Eye socket cutouts at front margin
        for side in [-1.0, 1.0]:
            ox, oy = side * 0.36, 0.92
            d_orbit = math.sqrt((x - ox)**2 + (y - oy)**2)
            if d_orbit < 0.22 and z > -0.1:
                depth = (0.22 - d_orbit) / 0.22
                y -= depth * 0.12
                z -= depth * 0.10
                
        # Frontal rostrum teeth
        if abs(x) < 0.22 and y > 0.80:
            ros = math.cos(x / 0.22 * math.pi * 1.5) * 0.06
            y += ros
            
        v.co = Vector((x, y, z))
        
    mesh = bpy.data.meshes.new("CarapaceMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Crab", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_eyestalk(is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    bm = bmesh.new()
    
    # 1. Cylindrical Stalk
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.035, radius2=0.045, depth=0.22
    )
    for v in bm.verts:
        v.co.z += 0.11
        
    # 2. Eye Bulb (Cornea tip)
    sphere_res = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.055)
    bmesh.ops.translate(bm, vec=Vector((0, 0.015, 0.22)), verts=sphere_res['verts'])
    
    mesh = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(f"Eyestalk_{'R' if is_right else 'L'}", mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent_obj
    obj.location = Vector((side * 0.34, 0.78, 0.04))
    obj.rotation_euler = Euler((math.radians(55), math.radians(-side * 15), math.radians(side * 12)), 'XYZ')
    return obj

def create_cheliped(is_right, is_dominant, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.40 if is_dominant else 0.90
    
    # --- 1. MERUS (Arm Segment) ---
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, cap_tris=False, segments=16, radius1=0.10*scale, radius2=0.14*scale, depth=0.42*scale)
    for v in bm_m.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.75
        if z > 0 and y * side > 0:
            y += side * 0.03 * scale
        v.co = Vector((x, y, z))
    mesh_m = bpy.data.meshes.new(f"MerusMesh_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    
    obj_merus = bpy.data.objects.new(f"Cheliped_Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(obj_merus)
    obj_merus.parent = parent_obj
    obj_merus.location = Vector((side * 0.48, 0.52, -0.16))
    merus_rot_y = 35 if is_right else -35
    merus_rot_z = 25 if is_right else -25
    obj_merus.rotation_euler = Euler((math.radians(25), math.radians(merus_rot_y), math.radians(merus_rot_z)), 'XYZ')

    # --- 2. CARPUS (Wrist Segment) ---
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=12, radius=0.16*scale)
    for v in bm_c.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.85
        y *= 1.25
        z *= 0.85
        if x * side < -0.05 and y > 0:
            x -= side * 0.05 * scale
            z += 0.03 * scale
        v.co = Vector((x, y, z))
    mesh_c = bpy.data.meshes.new(f"CarpusMesh_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    
    obj_carpus = bpy.data.objects.new(f"Cheliped_Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(obj_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((0, 0, 0.24 * scale))
    obj_carpus.rotation_euler = Euler((math.radians(-20), math.radians(-side * 30), math.radians(-side * 15)), 'XYZ')

    # --- 3. PROPODUS (Palm + Fixed Lower Finger) ---
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=0.24*scale)
    for v in bm_p.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.68
        y *= 1.15
        z *= 0.90
        if y > 0.05 and z < 0.08 * scale:
            t = (y - 0.05 * scale) / (0.40 * scale)
            t = max(0.0, min(1.4, t))
            y += t * 0.45 * scale
            taper = max(0.12, 1.0 - t * 0.65)
            x *= taper
            z = z * taper - t * 0.06 * scale
            x -= side * (t**1.8) * 0.12 * scale
            if t > 0.6:
                z += ((t - 0.6)**2) * 0.20 * scale
        v.co = Vector((x, y, z))

    # Add crushing teeth along biting edge
    for i in range(6):
        t = i / 5.0
        r_tooth = (0.028 - t * 0.012) * scale
        tooth_pos = Vector((
            -side * (0.015 + t * 0.08) * scale,
            (0.18 + t * 0.32) * scale,
            (-0.02 + t * 0.06) * scale
        ))
        res = bmesh.ops.create_uvsphere(bm_p, u_segments=10, v_segments=8, radius=r_tooth)
        bmesh.ops.translate(bm_p, vec=tooth_pos, verts=res['verts'])

    mesh_p = bpy.data.meshes.new(f"PropodusMesh_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()

    obj_propodus = bpy.data.objects.new(f"Cheliped_Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(obj_propodus)
    obj_propodus.parent = obj_carpus
    obj_propodus.location = Vector((0, 0.20 * scale, 0))
    obj_propodus.rotation_euler = Euler((math.radians(15), math.radians(side * 15), math.radians(side * 10)), 'XYZ')

    # --- 4. DACTYLUS (Upper Movable Finger - Open Pincer Tip) ---
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=14, radius=0.15*scale)
    for v in bm_d.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.58
        y *= 1.30
        z *= 0.65
        if y > 0:
            t = y / (0.35 * scale)
            t = max(0.0, min(1.5, t))
            taper = max(0.10, 1.0 - t * 0.65)
            x *= taper
            z *= taper
            z -= (t**1.8) * 0.12 * scale
            x -= side * (t**1.8) * 0.10 * scale
            y += t * 0.15 * scale
        v.co = Vector((x, y, z))

    # Add teeth along upper finger biting edge
    for i in range(6):
        t = i / 5.0
        r_tooth = (0.025 - t * 0.010) * scale
        tooth_pos = Vector((
            -side * (0.015 + t * 0.07) * scale,
            (0.12 + t * 0.30) * scale,
            (-0.04 - t * 0.04) * scale
        ))
        res = bmesh.ops.create_uvsphere(bm_d, u_segments=10, v_segments=8, radius=r_tooth)
        bmesh.ops.translate(bm_d, vec=tooth_pos, verts=res['verts'])

    mesh_d = bpy.data.meshes.new(f"DactylusMesh_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()

    obj_dactylus = bpy.data.objects.new(f"Cheliped_Dactylus_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(obj_dactylus)
    obj_dactylus.parent = obj_propodus
    obj_dactylus.location = Vector((0, 0.14 * scale, 0.12 * scale))
    
    # Angle dactylus upward to reveal wide open pincer jaws
    open_angle = -38 if is_dominant else -20
    obj_dactylus.rotation_euler = Euler((math.radians(open_angle), math.radians(side * 8), 0), 'XYZ')

    return [obj_merus, obj_carpus, obj_propodus, obj_dactylus]

def create_walking_leg(leg_idx, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    leg_scales = [0.95, 1.05, 1.0, 0.85]
    s = leg_scales[leg_idx]
    
    y_positions = [0.30, 0.04, -0.22, -0.46]
    x_positions = [0.56, 0.62, 0.58, 0.48]
    base_loc = Vector((side * x_positions[leg_idx], y_positions[leg_idx], -0.14))
    
    z_rotations = [30, 5, -22, -50]
    x_rotations = [15, 5, -5, -15]
    y_rotations = [-25, -25, -20, -15]
    
    # 1. Merus
    bm_m = bmesh.new()
    bmesh.ops.create_cone(bm_m, cap_ends=True, cap_tris=False, segments=14, radius1=0.065*s, radius2=0.050*s, depth=0.50*s)
    for v in bm_m.verts:
        v.co.z += 0.25 * s
        v.co.x *= 0.65
    mesh_m = bpy.data.meshes.new(f"LegMerusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    
    obj_m = bpy.data.objects.new(f"Leg_{leg_idx+1}_Merus_{'R' if is_right else 'L'}", mesh_m)
    bpy.context.collection.objects.link(obj_m)
    obj_m.parent = parent_obj
    obj_m.location = base_loc
    obj_m.rotation_euler = Euler((
        math.radians(x_rotations[leg_idx]),
        math.radians(side * y_rotations[leg_idx]),
        math.radians(side * z_rotations[leg_idx])
    ), 'XYZ')

    # 2. Carpus (Knee Joint)
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=12, v_segments=10, radius=0.055*s)
    for v in bm_c.verts:
        v.co.x *= 0.70
        v.co.y *= 1.30
    mesh_c = bpy.data.meshes.new(f"LegCarpusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    
    obj_c = bpy.data.objects.new(f"Leg_{leg_idx+1}_Carpus_{'R' if is_right else 'L'}", mesh_c)
    bpy.context.collection.objects.link(obj_c)
    obj_c.parent = obj_m
    obj_c.location = Vector((0, 0, 0.48 * s))
    knee_bend = 45 if leg_idx != 3 else 38
    obj_c.rotation_euler = Euler((math.radians(knee_bend), math.radians(side * 10), 0), 'XYZ')

    # 3. Propodus (Lower Leg)
    bm_p = bmesh.new()
    bmesh.ops.create_cone(bm_p, cap_ends=True, cap_tris=False, segments=14, radius1=0.048*s, radius2=0.032*s, depth=0.45*s)
    for v in bm_p.verts:
        v.co.z += 0.225 * s
        v.co.x *= 0.65
    mesh_p = bpy.data.meshes.new(f"LegPropodusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    
    obj_p = bpy.data.objects.new(f"Leg_{leg_idx+1}_Propodus_{'R' if is_right else 'L'}", mesh_p)
    bpy.context.collection.objects.link(obj_p)
    obj_p.parent = obj_c
    obj_p.location = Vector((0, 0.02 * s, 0.06 * s))
    obj_p.rotation_euler = Euler((math.radians(20), 0, 0), 'XYZ')

    # 4. Dactylus (Curved Tip)
    bm_d = bmesh.new()
    bmesh.ops.create_cone(bm_d, cap_ends=True, cap_tris=False, segments=14, radius1=0.032*s, radius2=0.006*s, depth=0.38*s)
    for v in bm_d.verts:
        v.co.z += 0.19 * s
        v.co.x *= 0.65
        t = v.co.z / (0.38 * s)
        if t > 0:
            v.co.y += (t**2) * 0.10 * s
            v.co.x -= side * (t**2) * 0.05 * s
    mesh_d = bpy.data.meshes.new(f"LegDactylusMesh_{leg_idx}_{'R' if is_right else 'L'}")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    
    obj_d = bpy.data.objects.new(f"Leg_{leg_idx+1}_Dactylus_{'R' if is_right else 'L'}", mesh_d)
    bpy.context.collection.objects.link(obj_d)
    obj_d.parent = obj_p
    obj_d.location = Vector((0, 0, 0.43 * s))
    obj_d.rotation_euler = Euler((math.radians(15), math.radians(side * 8), 0), 'XYZ')

    return [obj_m, obj_c, obj_p, obj_d]

def main():
    clear_scene()
    
    # 1. Wide, serrated Carapace
    carapace = create_carapace()
    
    # 2. Eye Stalks
    create_eyestalk(is_right=True, parent_obj=carapace)
    create_eyestalk(is_right=False, parent_obj=carapace)
    
    # 3. Chelipeds (Dominant elongated right claw & minor left claw)
    create_cheliped(is_right=True, is_dominant=True, parent_obj=carapace)
    create_cheliped(is_right=False, is_dominant=False, parent_obj=carapace)
    
    # 4. 4 Pairs of 4-segment jointed walking legs
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, parent_obj=carapace)

    # Force object matrix calculations across scene hierarchy
    bpy.context.view_layer.update()
    
    # Select all mesh components and join into a single unified Crab object
    all_objs = [o for o in bpy.context.collection.objects if o.type == 'MESH']
    for o in all_objs:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = carapace
    bpy.ops.object.join()
    
    crab = bpy.context.active_object
    crab.name = "Shore_Crab"
    
    # Apply smooth shading & subdivision modifier to consolidated model
    subsurf = crab.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    for poly in crab.data.polygons:
        poly.use_smooth = True

if __name__ == "__main__":
    main()
