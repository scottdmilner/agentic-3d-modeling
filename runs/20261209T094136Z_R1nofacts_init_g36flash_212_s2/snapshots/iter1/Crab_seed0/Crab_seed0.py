import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_carapace():
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # 1. Low profile height scaling and region sculpting
        if z >= 0:
            z_scale = 0.36
            # Dorsal region contours (cardiac, gastric, branchial swells)
            cardiac = math.exp(-((x * 1.3)**2 + ((y + 0.12) * 1.6)**2)) * 0.085
            gastric = math.exp(-((x * 1.5)**2 + ((y - 0.35) * 1.8)**2)) * 0.065
            branchial = math.exp(-(((abs(x) - 0.45) * 1.8)**2 + ((y - 0.0) * 1.4)**2)) * 0.075
            
            # H-groove depression
            groove = math.exp(-((x * 2.2)**2 + ((y - 0.1) * 1.3)**2)) * 0.045
            
            z = z * z_scale + cardiac + gastric + branchial - groove
        else:
            # Ventral sternum flattening
            z_scale = 0.20
            if abs(x) < 0.55:
                z_scale *= (0.68 + 0.32 * (abs(x) / 0.55))
            z = z * z_scale

        # 2. Shore crab wide fan-shape contour (widest at y ~ 0.1 to 0.2)
        w_factor = 1.48 * (1.0 - 0.22 * (y - 0.15)**2 - 0.12 * (y - 0.15)**4)
        w_factor = max(0.28, w_factor)
        x *= w_factor
        
        # 3. Frontal margin definition (Rostrum and Orbital Sockets)
        if y > 0.45:
            # Central Rostrum
            if abs(x) < 0.14:
                y += 0.045 * math.cos((x / 0.14) * math.pi * 0.5)
            # Eye Orbital Sockets
            elif 0.14 <= abs(x) <= 0.38:
                t = (abs(x) - 0.26) / 0.12
                recess = 0.09 * (1.0 - t * t)
                y -= recess
                z -= 0.035 * (1.0 - t * t)
            # Outer orbital spine
            elif 0.38 < abs(x) < 0.46:
                y += 0.05
        
        # 4. Anterolateral margin teeth (5 distinct serrations along each side)
        if -0.15 < y < 0.48 and abs(x) > 0.42:
            rel_y = (y - (-0.15)) / (0.48 - (-0.15))
            tooth_wave = math.sin(rel_y * math.pi * 5.0)
            if tooth_wave > 0:
                tooth_mag = (tooth_wave ** 0.6) * 0.065
                x += math.copysign(tooth_mag, x)
                y += tooth_mag * 0.35

        # Rear carapace trim
        if y < -0.6:
            y = -0.6 + (y + 0.6) * 0.45
            
        v.co = Vector((x, y, z))

    bm.to_mesh(mesh)
    bm.free()
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def create_eyestalks(parent_obj):
    for side in [1.0, -1.0]:
        side_label = 'R' if side > 0 else 'L'
        
        # Stalk cylinder
        bm_stalk = bmesh.new()
        bmesh.ops.create_cone(
            bm_stalk,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=0.032,
            radius2=0.042,
            depth=0.18
        )
        for v in bm_stalk.verts:
            v.co.z += 0.09
            
        mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{side_label}")
        bm_stalk.to_mesh(mesh_stalk)
        bm_stalk.free()
        
        stalk_obj = bpy.data.objects.new(f"Eyestalk_{side_label}", mesh_stalk)
        bpy.context.collection.objects.link(stalk_obj)
        stalk_obj.parent = parent_obj
        
        # Spherical cornea tip
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eye, u_segments=16, v_segments=16, radius=0.058)
        for v in bm_eye.verts:
            v.co.z *= 0.85
            
        mesh_eye = bpy.data.meshes.new(f"CorneaMesh_{side_label}")
        bm_eye.to_mesh(mesh_eye)
        bm_eye.free()
        
        eye_obj = bpy.data.objects.new(f"Cornea_{side_label}", mesh_eye)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.parent = stalk_obj
        eye_obj.location = Vector((0, 0, 0.18))
        
        for p in mesh_stalk.polygons: p.use_smooth = True
        for p in mesh_eye.polygons: p.use_smooth = True
        
        # Orbital socket position and forward/outward orientation
        stalk_obj.location = Vector((side * 0.25, 0.51, 0.035))
        stalk_obj.rotation_euler = Euler((
            math.radians(65),
            math.radians(-side * 14),
            math.radians(side * 12)
        ), 'XYZ')

def create_cheliped(is_dominant, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.45 if is_dominant else 0.88
    prefix = f"Claw_{'Dom' if is_dominant else 'Sub'}_{'R' if is_right else 'L'}"
    
    base_pos = Vector((side * 0.52, 0.38, -0.08))
    
    # 1. Merus (Upper arm)
    bm_m = bmesh.new()
    bmesh.ops.create_uvsphere(bm_m, u_segments=16, v_segments=12, radius=0.18 * scale)
    for v in bm_m.verts:
        v.co.x *= 0.88 * scale
        v.co.y *= 1.85 * scale
        v.co.z *= 0.82 * scale
    mesh_m = bpy.data.meshes.new(f"{prefix}_MerusMesh")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    merus_obj = bpy.data.objects.new(f"{prefix}_Merus", mesh_m)
    bpy.context.collection.objects.link(merus_obj)
    merus_obj.parent = parent_obj
    merus_obj.location = base_pos
    merus_obj.rotation_euler = Euler((math.radians(8), math.radians(side * 28), math.radians(side * 36)), 'XYZ')
    
    # 2. Carpus (Wrist joint)
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=16, v_segments=12, radius=0.20 * scale)
    for v in bm_c.verts:
        v.co.x *= 1.15 * scale
        v.co.y *= 1.45 * scale
        v.co.z *= 0.90 * scale
        if side * v.co.x > 0.1 * scale and v.co.y > 0:
            v.co.x += side * 0.08 * scale
    mesh_c = bpy.data.meshes.new(f"{prefix}_CarpusMesh")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    carpus_obj = bpy.data.objects.new(f"{prefix}_Carpus", mesh_c)
    bpy.context.collection.objects.link(carpus_obj)
    carpus_obj.parent = merus_obj
    carpus_obj.location = Vector((side * 0.22 * scale, 0.33 * scale, 0.05 * scale))
    carpus_obj.rotation_euler = Euler((math.radians(-6), math.radians(-side * 24), math.radians(-side * 42)), 'XYZ')
    
    # 3. Propodus (Palm + Fixed lower finger - Horizontal orientation)
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=16, radius=0.26 * scale)
    for v in bm_p.verts:
        x, y, z = v.co
        x *= 0.85
        y *= 1.45
        z *= 0.95
        
        # Extend lower finger forward horizontally
        if y > 0.1 and z < 0.08 * scale:
            y_ext = y * 2.25
            progress = min(1.0, max(0.0, (y_ext - 0.2) / (0.62 * scale)))
            taper = 1.0 - progress * 0.78
            x *= taper
            z = (z - 0.02) * taper
            if progress > 0.38:
                curve_f = (progress - 0.38) ** 1.8
                x -= side * curve_f * 0.18 * scale
                z += curve_f * 0.10 * scale
            y = y_ext
            
            # Serrated inner edge teeth
            if 0.15 < progress < 0.85:
                tooth = (math.sin(progress * math.pi * 9.0) > 0.25) * 0.022 * scale
                z += tooth
                
        v.co = Vector((x, y, z))
        
    mesh_p = bpy.data.meshes.new(f"{prefix}_PropodusMesh")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    propodus_obj = bpy.data.objects.new(f"{prefix}_Propodus", mesh_p)
    bpy.context.collection.objects.link(propodus_obj)
    propodus_obj.parent = carpus_obj
    propodus_obj.location = Vector((side * 0.15 * scale, 0.36 * scale, 0.02 * scale))
    # Propodus positioned horizontally extending forward
    propodus_obj.rotation_euler = Euler((math.radians(4), math.radians(-side * 8), math.radians(-side * 12)), 'XYZ')
    
    # 4. Dactylus (Movable upper finger - Open pincer pose)
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=14, radius=0.20 * scale)
    for v in bm_d.verts:
        x, y, z = v.co
        x *= 0.65
        y *= 2.15
        z *= 0.65
        
        if y > 0:
            progress = min(1.0, y / (0.56 * scale))
            taper = 1.0 - progress * 0.80
            x *= taper
            z *= taper
            arch = math.sin(progress * math.pi) * 0.06 * scale
            z += arch - (progress**2) * 0.12 * scale
            if progress > 0.38:
                curve_f = (progress - 0.38) ** 1.8
                x -= side * curve_f * 0.16 * scale
            if 0.15 < progress < 0.85:
                tooth = (math.sin(progress * math.pi * 9.0) > 0.25) * 0.02 * scale
                z -= tooth
                
        v.co = Vector((x, y, z))
        
    mesh_d = bpy.data.meshes.new(f"{prefix}_DactylusMesh")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    dactylus_obj = bpy.data.objects.new(f"{prefix}_Dactylus", mesh_d)
    bpy.context.collection.objects.link(dactylus_obj)
    dactylus_obj.parent = propodus_obj
    dactylus_obj.location = Vector((0, 0.22 * scale, 0.12 * scale))
    # Angled upwards to reveal an articulated open pincer gap
    dact_open = -34.0 if is_dominant else -26.0
    dactylus_obj.rotation_euler = Euler((math.radians(dact_open), math.radians(side * 4), 0), 'XYZ')
    
    for obj in [merus_obj, carpus_obj, propodus_obj, dactylus_obj]:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = 2
        sub.render_levels = 2
        for p in obj.data.polygons:
            p.use_smooth = True

def create_walking_leg(leg_idx, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    
    # Body attachment origins (P0) along underside margin
    y_positions = [0.26, 0.05, -0.16, -0.36]
    x_positions = [0.52, 0.58, 0.56, 0.48]
    
    # Spreading angles in XY plane
    xy_angles = [24.0, 3.0, -18.0, -42.0]
    ang = math.radians(xy_angles[leg_idx])
    
    dir_x = math.cos(ang) * side
    dir_y = math.sin(ang)
    
    p0 = Vector((side * x_positions[leg_idx], y_positions[leg_idx], -0.12))
    s_scale = [0.95, 1.05, 1.00, 0.84][leg_idx]
    
    # 4 Jointed Segments: Merus -> Carpus -> Propodus -> Dactylus
    # Merus (arches UP & OUT)
    l1 = 0.44 * s_scale
    p1 = p0 + Vector((dir_x * l1, dir_y * l1, 0.18 * s_scale))
    
    # Carpus (knee bend DOWN & OUT)
    l2 = 0.24 * s_scale
    p2 = p1 + Vector((dir_x * l2 * 0.75, dir_y * l2 * 0.75, -0.15 * s_scale))
    
    # Propodus (steep DOWN & OUT)
    l3 = 0.34 * s_scale
    p3 = p2 + Vector((dir_x * l3 * 0.55, dir_y * l3 * 0.55, -0.23 * s_scale))
    
    # Dactylus (claw tip extending to ground Z ~ -0.35)
    l4 = 0.28 * s_scale
    p4 = p3 + Vector((dir_x * l4 * 0.25, dir_y * l4 * 0.25, -0.18 * s_scale))
    
    joints = [p0, p1, p2, p3, p4]
    radii = [
        (0.054 * s_scale, 0.044 * s_scale), # Merus
        (0.046 * s_scale, 0.038 * s_scale), # Carpus
        (0.038 * s_scale, 0.025 * s_scale), # Propodus
        (0.025 * s_scale, 0.005 * s_scale)  # Dactylus tip
    ]
    
    bm_leg = bmesh.new()
    
    for i in range(4):
        start_pt = joints[i]
        end_pt = joints[i+1]
        r_start, r_end = radii[i]
        
        vec = end_pt - start_pt
        if vec.length < 0.001:
            continue
            
        dir_vec = vec.normalized()
        
        up = Vector((0, 0, 1))
        if abs(dir_vec.dot(up)) > 0.95:
            up = Vector((0, 1, 0))
        rx = dir_vec.cross(up).normalized()
        ry = dir_vec.cross(rx).normalized()
        
        num_rings = 6
        prev_ring = []
        for r_idx in range(num_rings):
            t = r_idx / (num_rings - 1)
            curr_pos = start_pt.lerp(end_pt, t)
            curr_r = r_start * (1.0 - t) + r_end * t
            
            # Articulated joint swellings at segment ends
            if t < 0.15:
                curr_r *= (1.0 + 0.22 * (1.0 - t / 0.15))
            elif t > 0.85:
                curr_r *= (1.0 + 0.22 * ((t - 0.85) / 0.15))
                
            ring_verts = []
            num_seg_verts = 10
            for v_idx in range(num_seg_verts):
                angle = (2.0 * math.pi * v_idx) / num_seg_verts
                # Elliptical cross-section typical of crustacean limbs
                offset = (rx * (math.cos(angle) * 1.15) + ry * (math.sin(angle) * 0.85)) * curr_r
                v = bm_leg.verts.new(curr_pos + offset)
                ring_verts.append(v)
                
            if prev_ring:
                for v_idx in range(num_seg_verts):
                    v_next = (v_idx + 1) % num_seg_verts
                    bm_leg.faces.new([prev_ring[v_idx], ring_verts[v_idx], ring_verts[v_next], prev_ring[v_next]])
            else:
                if i == 0:
                    bm_leg.faces.new(ring_verts[::-1])
                    
            prev_ring = ring_verts
            
        if i == 3:
            bm_leg.faces.new(prev_ring)
            
        # Spherical joint nodes at segment connections
        if i < 3:
            bmesh.ops.create_uvsphere(
                bm_leg,
                u_segments=10,
                v_segments=8,
                radius=r_end * 1.25,
                matrix=Matrix.Translation(end_pt)
            )

    mesh_leg = bpy.data.meshes.new(f"LegMesh_{leg_idx+1}_{'R' if is_right else 'L'}")
    bm_leg.to_mesh(mesh_leg)
    bm_leg.free()
    
    leg_obj = bpy.data.objects.new(f"Leg_{leg_idx+1}_{'R' if is_right else 'L'}", mesh_leg)
    bpy.context.collection.objects.link(leg_obj)
    leg_obj.parent = parent_obj
    
    sub = leg_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 2
    for p in mesh_leg.polygons:
        p.use_smooth = True

def main():
    clear_scene()
    
    # 1. Sculpted Shore Crab Carapace
    carapace = create_carapace()
    
    # 2. Eye Stalks with Cornea Spheres
    create_eyestalks(carapace)
    
    # 3. Horizontal Jointed Chelipeds (Dominant Right, Minor Left) with Open Pincers
    create_cheliped(is_dominant=True, is_right=True, parent_obj=carapace)
    create_cheliped(is_dominant=False, is_right=False, parent_obj=carapace)
    
    # 4. Segmented Walking Legs (4 pairs curving down to ground level)
    for leg_idx in range(4):
        create_walking_leg(leg_idx=leg_idx, is_right=True, parent_obj=carapace)
        create_walking_leg(leg_idx=leg_idx, is_right=False, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()