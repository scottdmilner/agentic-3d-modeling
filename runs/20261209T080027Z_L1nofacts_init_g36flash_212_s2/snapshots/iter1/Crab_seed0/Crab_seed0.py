import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_object(name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_segment_mesh(name, builder_func):
    bm = bmesh.new()
    builder_func(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_carapace():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # Profile Z flattening (Shore crab wide, low-profile body)
        if z < 0:
            z *= 0.35
            # Sternum indentation underneath
            if abs(x) < 0.7 and y < 0.3:
                z -= 0.05
        else:
            z *= 0.42
            # H-shaped cervical groove & cardiac region depression
            r_2d = math.sqrt(x*x + y*y)
            groove_center = math.exp(-((y - 0.05)**2 / 0.08 + x**2 / 0.15))
            groove_arms = math.exp(-((y - 0.35)**2 / 0.15 + (abs(x) - 0.45)**2 / 0.08))
            groove_dep = (groove_center + groove_arms) * 0.08
            z -= groove_dep
            
            if r_2d < 0.7:
                z += (0.7 - r_2d) * 0.12

        # Scale X/Y to broad shore crab shape (wider than long)
        x *= 1.45
        y *= 1.05
        
        # Anterolateral teeth (5 distinct lateral margin serrations per side)
        angle = math.atan2(y, abs(x))
        if 0.1 < angle < 1.3:
            tooth = math.sin((angle - 0.1) / (1.3 - 0.1) * 5 * math.pi)
            if tooth > 0:
                tooth_mag = (tooth**0.7) * 0.08
                x += math.copysign(tooth_mag * math.cos(angle), x)
                y += tooth_mag * math.sin(angle)
        
        # Orbital sockets (front notch contour for eye stalks)
        dist_orbit_l = math.sqrt((x + 0.32)**2 + (y - 0.82)**2)
        dist_orbit_r = math.sqrt((x - 0.32)**2 + (y - 0.82)**2)
        min_orbit_dist = min(dist_orbit_l, dist_orbit_r)
        if min_orbit_dist < 0.16:
            depth = (0.16 - min_orbit_dist)
            y -= depth * 0.4
            z -= depth * 0.3
            
        # Rostrum (central front teeth between eye sockets)
        if abs(x) < 0.18 and y > 0.75:
            ros_teeth = math.cos(x / 0.18 * math.pi * 2.5) * 0.03
            y += 0.05 + ros_teeth
            
        v.co = Vector((x, y, z))
        
    mesh = bpy.data.meshes.new("CarapaceMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = create_object("Carapace", mesh)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def create_eyestalk(is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    
    bm = bmesh.new()
    # 1. Cylindrical Stalk
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.032, radius2=0.042, depth=0.20
    )
    # Move stalk geometry so pivot is at base
    for v in bm.verts:
        v.co.z += 0.10
        
    # 2. Cornea Cap (Bulbous eye head)
    res_sphere = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.048)
    for v in res_sphere['verts']:
        v.co.z += 0.20
        v.co.y += 0.01
        
    mesh = bpy.data.meshes.new(f"EyestalkMesh_{'R' if is_right else 'L'}")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = create_object(f"Eyestalk_{'R' if is_right else 'L'}", mesh)
    obj.parent = parent_obj
    
    mod = obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 1
    for p in mesh.polygons:
        p.use_smooth = True
        
    # Position in orbital socket extending forward & slightly outward
    obj.location = Vector((side * 0.32, 0.76, 0.03))
    obj.rotation_euler = Euler((math.radians(65), math.radians(-side * 18), math.radians(side * 12)), 'XYZ')
    return obj

def create_cheliped(is_right, is_dominant, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.35 if is_dominant else 0.88
    
    base_loc = Vector((side * 0.45, 0.50, -0.15))
    
    # --- 1. MERUS (Arm Segment 1) ---
    def build_merus(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.09 * scale, radius2=0.13 * scale, depth=0.38 * scale
        )
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.85
            if z > 0:
                y += 0.02 * scale
            if y > 0.06 * scale:
                y += 0.03 * scale # Crest spine along outer ridge
            v.co = Vector((x, y, z))
            
    mesh_merus = create_segment_mesh(f"MerusMesh_{'R' if is_right else 'L'}", build_merus)
    obj_merus = create_object(f"Cheliped_Merus_{'R' if is_right else 'L'}", mesh_merus)
    obj_merus.parent = parent_obj
    obj_merus.location = base_loc
    obj_merus.rotation_euler = Euler((math.radians(20), math.radians(side * 45), math.radians(side * 30)), 'XYZ')
    
    mod_m = obj_merus.modifiers.new("Subsurf", 'SUBSURF')
    mod_m.levels = 1
    for p in mesh_merus.polygons: p.use_smooth = True

    # --- 2. CARPUS (Wrist Segment) ---
    def build_carpus(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.15 * scale)
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.9
            y *= 1.2
            z *= 0.85
            if x * side < -0.05:
                x -= side * 0.04 * scale # Inner wrist spine
            v.co = Vector((x, y, z))

    mesh_carpus = create_segment_mesh(f"CarpusMesh_{'R' if is_right else 'L'}", build_carpus)
    obj_carpus = create_object(f"Cheliped_Carpus_{'R' if is_right else 'L'}", mesh_carpus)
    obj_carpus.parent = obj_merus
    obj_carpus.location = Vector((0, 0, 0.22 * scale))
    obj_carpus.rotation_euler = Euler((math.radians(-15), math.radians(-side * 35), math.radians(-side * 20)), 'XYZ')
    
    mod_c = obj_carpus.modifiers.new("Subsurf", 'SUBSURF')
    mod_c.levels = 1
    for p in mesh_carpus.polygons: p.use_smooth = True

    # --- 3. PROPODUS (Palm + Fixed Lower Finger) ---
    def build_propodus(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.22 * scale)
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.65
            y *= 1.1
            z *= 0.95
            
            # Extend and shape fixed lower finger
            if y > 0.05 and z < 0.05 * scale:
                progress = (y - 0.05) / (0.4 * scale)
                progress = max(0.0, min(1.5, progress))
                
                y_ext = y + progress * 0.35 * scale
                taper = max(0.12, 1.0 - progress * 0.7)
                x *= taper
                z = z * taper - progress * 0.08 * scale
                
                x -= side * (progress**1.8) * 0.12 * scale
                if progress > 0.6:
                    z += ((progress - 0.6)**2) * 0.15 * scale
                y = y_ext
                
            v.co = Vector((x, y, z))

        # Add crushing teeth along biting edge
        bm_teeth = bmesh.new()
        for i in range(5):
            t = i / 4.0
            tooth_pos = Vector((
                -side * (0.02 + t * 0.08) * scale,
                (0.18 + t * 0.28) * scale,
                (-0.02 + t * 0.04) * scale
            ))
            r = (0.025 - t * 0.012) * scale
            bmesh.ops.create_uvsphere(bm_teeth, u_segments=8, v_segments=6, radius=r)
            for tv in bm_teeth.verts:
                tv.co += tooth_pos
                bm.verts.new(tv.co)
            bm_teeth.clear()
        bm_teeth.free()

    mesh_propodus = create_segment_mesh(f"PropodusMesh_{'R' if is_right else 'L'}", build_propodus)
    obj_propodus = create_object(f"Cheliped_Propodus_{'R' if is_right else 'L'}", mesh_propodus)
    obj_propodus.parent = obj_carpus
    obj_propodus.location = Vector((0, 0.18 * scale, 0))
    obj_propodus.rotation_euler = Euler((math.radians(10), math.radians(side * 15), math.radians(side * 10)), 'XYZ')
    
    mod_p = obj_propodus.modifiers.new("Subsurf", 'SUBSURF')
    mod_p.levels = 2
    mod_p.render_levels = 2
    for p in mesh_propodus.polygons: p.use_smooth = True

    # --- 4. DACTYLUS (Movable Upper Finger - Open Pincer Tip) ---
    def build_dactylus(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.14 * scale)
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.55
            y *= 1.3
            z *= 0.6
            
            if y > 0:
                progress = y / (0.35 * scale)
                taper = max(0.1, 1.0 - progress * 0.68)
                x *= taper
                z *= taper
                arch = math.sin(progress * math.pi) * 0.08 * scale - (progress**2) * 0.12 * scale
                z += arch
                x -= side * (progress**1.8) * 0.10 * scale
                
            v.co = Vector((x, y, z))

        bm_teeth = bmesh.new()
        for i in range(5):
            t = i / 4.0
            tooth_pos = Vector((
                -side * (0.02 + t * 0.07) * scale,
                (0.12 + t * 0.25) * scale,
                (-0.04 - t * 0.02) * scale
            ))
            r = (0.022 - t * 0.01) * scale
            bmesh.ops.create_uvsphere(bm_teeth, u_segments=8, v_segments=6, radius=r)
            for tv in bm_teeth.verts:
                tv.co += tooth_pos
                bm.verts.new(tv.co)
            bm_teeth.clear()
        bm_teeth.free()

    mesh_dactylus = create_segment_mesh(f"DactylusMesh_{'R' if is_right else 'L'}", build_dactylus)
    obj_dactylus = create_object(f"Cheliped_Dactylus_{'R' if is_right else 'L'}", mesh_dactylus)
    obj_dactylus.parent = obj_propodus
    obj_dactylus.location = Vector((0, 0.12 * scale, 0.11 * scale))
    
    open_angle = -32 if is_dominant else -22
    obj_dactylus.rotation_euler = Euler((math.radians(open_angle), math.radians(side * 5), 0), 'XYZ')
    
    mod_d = obj_dactylus.modifiers.new("Subsurf", 'SUBSURF')
    mod_d.levels = 2
    mod_d.render_levels = 2
    for p in mesh_dactylus.polygons: p.use_smooth = True

def create_walking_leg(leg_idx, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    leg_scales = [0.92, 1.0, 0.96, 0.82]
    s = leg_scales[leg_idx]
    
    y_positions = [0.28, 0.02, -0.22, -0.45]
    x_positions = [0.55, 0.58, 0.55, 0.48]
    base_loc = Vector((side * x_positions[leg_idx], y_positions[leg_idx], -0.14))
    
    z_rotations = [25, 5, -20, -48]
    x_rotations = [12, 5, -5, -15]
    
    # --- 1. MERUS (Upper Leg Segment) ---
    def build_leg_merus(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.055 * s, radius2=0.045 * s, depth=0.45 * s
        )
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.6
            v.co = Vector((x, y, z))
            
    mesh_m = create_segment_mesh(f"LegMerusMesh_{leg_idx}_{'R' if is_right else 'L'}", build_leg_merus)
    obj_m = create_object(f"Leg_{leg_idx+1}_Merus_{'R' if is_right else 'L'}", mesh_m)
    obj_m.parent = parent_obj
    obj_m.location = base_loc
    
    merus_roll = side * z_rotations[leg_idx]
    merus_pitch = x_rotations[leg_idx]
    merus_tilt = side * (-18 if leg_idx != 3 else -10)
    obj_m.rotation_euler = Euler((math.radians(merus_pitch), math.radians(merus_tilt), math.radians(merus_roll)), 'XYZ')
    
    mod_m = obj_m.modifiers.new("Subsurf", 'SUBSURF')
    mod_m.levels = 1
    for p in mesh_m.polygons: p.use_smooth = True

    # --- 2. CARPUS (Knee Joint) ---
    def build_leg_carpus(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.048 * s)
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.75
            y *= 1.25
            v.co = Vector((x, y, z))
            
    mesh_c = create_segment_mesh(f"LegCarpusMesh_{leg_idx}_{'R' if is_right else 'L'}", build_leg_carpus)
    obj_c = create_object(f"Leg_{leg_idx+1}_Carpus_{'R' if is_right else 'L'}", mesh_c)
    obj_c.parent = obj_m
    obj_c.location = Vector((0, 0, 0.225 * s))
    
    knee_bend = 45 if leg_idx != 3 else 38
    obj_c.rotation_euler = Euler((math.radians(knee_bend), math.radians(side * 10), 0), 'XYZ')
    
    mod_c = obj_c.modifiers.new("Subsurf", 'SUBSURF')
    mod_c.levels = 1
    for p in mesh_c.polygons: p.use_smooth = True

    # --- 3. PROPODUS (Lower Leg Segment) ---
    def build_leg_propodus(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.042 * s, radius2=0.030 * s, depth=0.40 * s
        )
        for v in bm.verts:
            x, y, z = v.co
            x *= 0.65
            v.co = Vector((x, y, z))
            
    mesh_p = create_segment_mesh(f"LegPropodusMesh_{leg_idx}_{'R' if is_right else 'L'}", build_leg_propodus)
    obj_p = create_object(f"Leg_{leg_idx+1}_Propodus_{'R' if is_right else 'L'}", mesh_p)
    obj_p.parent = obj_c
    obj_p.location = Vector((0, 0.02 * s, 0.18 * s))
    obj_p.rotation_euler = Euler((math.radians(15), 0, 0), 'XYZ')
    
    mod_p = obj_p.modifiers.new("Subsurf", 'SUBSURF')
    mod_p.levels = 1
    for p in mesh_p.polygons: p.use_smooth = True

    # --- 4. DACTYLUS (Curved Tip Claw) ---
    def build_leg_dactylus(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.028 * s, radius2=0.005 * s, depth=0.32 * s
        )
        for v in bm.verts:
            x, y, z = v.co
            t = (z + 0.16 * s) / (0.32 * s)
            if t > 0:
                y += (t**2) * 0.08 * s
                x -= side * (t**2) * 0.04 * s
            v.co = Vector((x, y, z))
            
    mesh_d = create_segment_mesh(f"LegDactylusMesh_{leg_idx}_{'R' if is_right else 'L'}", build_leg_dactylus)
    obj_d = create_object(f"Leg_{leg_idx+1}_Dactylus_{'R' if is_right else 'L'}", mesh_d)
    obj_d.parent = obj_p
    obj_d.location = Vector((0, 0, 0.19 * s))
    obj_d.rotation_euler = Euler((math.radians(20), math.radians(side * 8), 0), 'XYZ')
    
    mod_d = obj_d.modifiers.new("Subsurf", 'SUBSURF')
    mod_d.levels = 1
    for p in mesh_d.polygons: p.use_smooth = True

def main():
    clear_scene()
    
    # 1. Broad, low-profile Shore Crab Carapace with lateral teeth & grooves
    carapace = create_carapace()
    
    # 2. Distinct Eye Stalks with corneal tip bulbs
    create_eyestalk(is_right=True, parent_obj=carapace)
    create_eyestalk(is_right=False, parent_obj=carapace)
    
    # 3. Articulated Chelipeds (Dominant elongated right claw & minor left claw)
    create_cheliped(is_right=True, is_dominant=True, parent_obj=carapace)
    create_cheliped(is_right=False, is_dominant=False, parent_obj=carapace)
    
    # 4. 4 Pairs of 4-segment jointed walking legs curving outwards and downwards
    for idx in range(4):
        create_walking_leg(leg_idx=idx, is_right=True, parent_obj=carapace)
        create_walking_leg(leg_idx=idx, is_right=False, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()