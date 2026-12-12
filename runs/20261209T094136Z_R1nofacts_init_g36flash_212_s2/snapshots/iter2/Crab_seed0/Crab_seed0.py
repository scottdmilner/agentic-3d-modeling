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
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co
        
        # Low profile Z scaling
        if z >= 0:
            z_scale = 0.26
            # Dorsal region contours (cardiac, gastric, branchial swells)
            cardiac = math.exp(-((x * 1.2)**2 + ((y + 0.15) * 1.5)**2)) * 0.070
            gastric = math.exp(-((x * 1.4)**2 + ((y - 0.30) * 1.6)**2)) * 0.055
            branchial = math.exp(-(((abs(x) - 0.5) * 1.6)**2 + (y * 1.3)**2)) * 0.065
            
            # H-groove depression
            groove = math.exp(-((x * 2.0)**2 + ((y - 0.08) * 1.2)**2)) * 0.040
            
            z = z * z_scale + cardiac + gastric + branchial - groove
        else:
            # Ventral sternum flattening
            z_scale = 0.15
            if abs(x) < 0.6:
                z_scale *= (0.7 + 0.3 * (abs(x) / 0.6))
            z = z * z_scale

        # Shore crab wide fan-shape contour
        w_factor = 1.52 * (1.0 - 0.20 * (y - 0.12)**2 - 0.10 * (y - 0.12)**4)
        w_factor = max(0.25, w_factor)
        x *= w_factor
        
        # Frontal margin definition (Rostrum & Orbital Sockets)
        if y > 0.40:
            # Central Rostrum with 3 small lobes
            if abs(x) < 0.16:
                y += 0.05 * math.cos((x / 0.16) * math.pi * 0.5) + 0.015 * math.cos((x / 0.16) * math.pi * 2.5)
            # Orbital Sockets (eye recesses)
            elif 0.16 <= abs(x) <= 0.40:
                t = (abs(x) - 0.28) / 0.12
                recess = 0.10 * (1.0 - t * t)
                y -= recess
                z -= 0.04 * (1.0 - t * t)
            # Outer orbital spine
            elif 0.40 < abs(x) < 0.48:
                y += 0.06
        
        # Anterolateral teeth (5 distinct serrations along lateral edge)
        if -0.20 < y < 0.46 and abs(x) > 0.45:
            rel_y = (y - (-0.20)) / (0.46 - (-0.20))
            tooth_wave = math.sin(rel_y * math.pi * 5.0)
            if tooth_wave > 0:
                tooth_mag = (tooth_wave ** 0.6) * 0.075
                x += math.copysign(tooth_mag, x)
                y += tooth_mag * 0.30

        # Rear carapace trim
        if y < -0.58:
            y = -0.58 + (y + 0.58) * 0.40
            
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
        
        # Stalk cylinder base
        bm_stalk = bmesh.new()
        bmesh.ops.create_cone(
            bm_stalk,
            cap_ends=True,
            cap_tris=False,
            segments=20,
            radius1=0.045,
            radius2=0.055,
            depth=0.22
        )
        for v in bm_stalk.verts:
            v.co.z += 0.11
            
        mesh_stalk = bpy.data.meshes.new(f"EyestalkMesh_{side_label}")
        bm_stalk.to_mesh(mesh_stalk)
        bm_stalk.free()
        
        stalk_obj = bpy.data.objects.new(f"Eyestalk_{side_label}", mesh_stalk)
        bpy.context.collection.objects.link(stalk_obj)
        stalk_obj.parent = parent_obj
        
        # Cornea sphere on stalk tip
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eye, u_segments=20, v_segments=20, radius=0.075)
        for v in bm_eye.verts:
            v.co.z *= 0.82
            
        mesh_eye = bpy.data.meshes.new(f"CorneaMesh_{side_label}")
        bm_eye.to_mesh(mesh_eye)
        bm_eye.free()
        
        eye_obj = bpy.data.objects.new(f"Cornea_{side_label}", mesh_eye)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.parent = stalk_obj
        eye_obj.location = Vector((0, 0, 0.22))
        
        for p in mesh_stalk.polygons: p.use_smooth = True
        for p in mesh_eye.polygons: p.use_smooth = True
        
        # Position in frontal orbital socket, pointing forward/upward/outward
        stalk_obj.location = Vector((side * 0.26, 0.46, 0.04))
        stalk_obj.rotation_euler = Euler((
            math.radians(50),
            math.radians(-side * 18),
            math.radians(side * 22)
        ), 'XYZ')

def create_cheliped(is_dominant, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    scale = 1.55 if is_dominant else 0.95
    prefix = f"Claw_{'Dom' if is_dominant else 'Sub'}_{'R' if is_right else 'L'}"
    
    base_pos = Vector((side * 0.60, 0.42, -0.06))
    
    # 1. Merus (Upper arm segment)
    bm_m = bmesh.new()
    bmesh.ops.create_uvsphere(bm_m, u_segments=20, v_segments=14, radius=0.20 * scale)
    for v in bm_m.verts:
        v.co.x *= 0.85 * scale
        v.co.y *= 1.75 * scale
        v.co.z *= 0.80 * scale
    mesh_m = bpy.data.meshes.new(f"{prefix}_MerusMesh")
    bm_m.to_mesh(mesh_m)
    bm_m.free()
    merus_obj = bpy.data.objects.new(f"{prefix}_Merus", mesh_m)
    bpy.context.collection.objects.link(merus_obj)
    merus_obj.parent = parent_obj
    merus_obj.location = base_pos
    merus_obj.rotation_euler = Euler((math.radians(10), math.radians(side * 30), math.radians(side * 40)), 'XYZ')
    
    # 2. Carpus (Wrist joint)
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=20, v_segments=14, radius=0.22 * scale)
    for v in bm_c.verts:
        v.co.x *= 1.10 * scale
        v.co.y *= 1.40 * scale
        v.co.z *= 0.88 * scale
        if side * v.co.x > 0.1 * scale and v.co.y > 0:
            v.co.x += side * 0.08 * scale
    mesh_c = bpy.data.meshes.new(f"{prefix}_CarpusMesh")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    carpus_obj = bpy.data.objects.new(f"{prefix}_Carpus", mesh_c)
    bpy.context.collection.objects.link(carpus_obj)
    carpus_obj.parent = merus_obj
    carpus_obj.location = Vector((side * 0.22 * scale, 0.32 * scale, 0.04 * scale))
    carpus_obj.rotation_euler = Euler((math.radians(-8), math.radians(-side * 28), math.radians(-side * 48)), 'XYZ')
    
    # 3. Propodus (Large Palm + Lower Fixed Finger)
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=28, v_segments=20, radius=0.28 * scale)
    for v in bm_p.verts:
        x, y, z = v.co
        x *= 0.90
        y *= 1.35
        z *= 0.90
        
        # Extend fixed lower finger forward and inward
        if y > 0.05 and z < 0.05 * scale:
            y_ext = y * 2.30
            progress = min(1.0, max(0.0, (y_ext - 0.15) / (0.65 * scale)))
            taper = max(0.08, (1.0 - progress * 0.82))
            x *= taper
            z = (z - 0.03 * scale) * taper
            if progress > 0.25:
                curve_f = (progress - 0.25) ** 1.6
                x -= side * curve_f * 0.20 * scale
                z += curve_f * 0.12 * scale
            y = y_ext
            
            # Serrated teeth on inner biting edge
            if 0.15 < progress < 0.85:
                tooth = (math.sin(progress * math.pi * 10.0) > 0.20) * 0.025 * scale
                z += tooth
                x += side * tooth * 0.5
                
        v.co = Vector((x, y, z))
        
    mesh_p = bpy.data.meshes.new(f"{prefix}_PropodusMesh")
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    propodus_obj = bpy.data.objects.new(f"{prefix}_Propodus", mesh_p)
    bpy.context.collection.objects.link(propodus_obj)
    propodus_obj.parent = carpus_obj
    propodus_obj.location = Vector((side * 0.16 * scale, 0.36 * scale, 0.02 * scale))
    propodus_obj.rotation_euler = Euler((math.radians(5), math.radians(-side * 6), math.radians(-side * 10)), 'XYZ')
    
    # 4. Dactylus (Movable Upper Finger with prominent open gap)
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=24, v_segments=16, radius=0.22 * scale)
    for v in bm_d.verts:
        x, y, z = v.co
        x *= 0.65
        y *= 2.20
        z *= 0.60
        
        if y > 0:
            progress = min(1.0, y / (0.60 * scale))
            taper = max(0.08, (1.0 - progress * 0.82))
            x *= taper
            z *= taper
            # Curved upper finger arching over open pincer gap
            arch = math.sin(progress * math.pi) * 0.08 * scale
            z += arch - (progress**1.8) * 0.14 * scale
            if progress > 0.25:
                curve_f = (progress - 0.25) ** 1.6
                x -= side * curve_f * 0.18 * scale
            # Inner edge teeth
            if 0.15 < progress < 0.85:
                tooth = (math.sin(progress * math.pi * 10.0) > 0.20) * 0.022 * scale
                z -= tooth
                x += side * tooth * 0.5
                
        v.co = Vector((x, y, z))
        
    mesh_d = bpy.data.meshes.new(f"{prefix}_DactylusMesh")
    bm_d.to_mesh(mesh_d)
    bm_d.free()
    dactylus_obj = bpy.data.objects.new(f"{prefix}_Dactylus", mesh_d)
    bpy.context.collection.objects.link(dactylus_obj)
    dactylus_obj.parent = propodus_obj
    dactylus_obj.location = Vector((0, 0.20 * scale, 0.14 * scale))
    # Open pincer angle (upward tilt creating distinct open pincer gap)
    dact_open = -38.0 if is_dominant else -28.0
    dactylus_obj.rotation_euler = Euler((math.radians(dact_open), math.radians(side * 5), 0), 'XYZ')
    
    for obj in [merus_obj, carpus_obj, propodus_obj, dactylus_obj]:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = 2
        sub.render_levels = 2
        for p in obj.data.polygons:
            p.use_smooth = True

def create_walking_leg(leg_idx, is_right, parent_obj):
    side = 1.0 if is_right else -1.0
    
    # Body attachment origins along ventral lateral margin
    y_positions = [0.22, 0.02, -0.18, -0.38]
    x_positions = [0.65, 0.72, 0.70, 0.60]
    
    # Spreading angles in XY plane (front legs forward, back legs backward)
    xy_angles = [32.0, 10.0, -18.0, -46.0]
    ang = math.radians(xy_angles[leg_idx])
    
    dir_x = math.cos(ang) * side
    dir_y = math.sin(ang)
    
    p0 = Vector((side * x_positions[leg_idx], y_positions[leg_idx], -0.10))
    s_scale = [1.10, 1.25, 1.15, 0.95][leg_idx]
    
    # Large, realistic, jointed leg geometry (4 segments: Merus, Carpus, Propodus, Dactylus)
    # Merus (long, arches UP & OUT wide)
    l1 = 0.85 * s_scale
    p1 = p0 + Vector((dir_x * l1 * 0.90, dir_y * l1 * 0.90, 0.35 * s_scale))
    
    # Carpus (knee joint bending OUT & DOWN)
    l2 = 0.45 * s_scale
    p2 = p1 + Vector((dir_x * l2 * 0.85, dir_y * l2 * 0.85, -0.22 * s_scale))
    
    # Propodus (extending OUT & DOWN towards ground)
    l3 = 0.65 * s_scale
    p3 = p2 + Vector((dir_x * l3 * 0.65, dir_y * l3 * 0.65, -0.38 * s_scale))
    
    # Dactylus (tapered curved claw tip reaching ground at Z ~ -0.35)
    l4 = 0.50 * s_scale
    p4 = p3 + Vector((dir_x * l4 * 0.35, dir_y * l4 * 0.35, -0.30 * s_scale))
    
    joints = [p0, p1, p2, p3, p4]
    radii = [
        (0.095 * s_scale, 0.075 * s_scale), # Merus
        (0.078 * s_scale, 0.062 * s_scale), # Carpus
        (0.062 * s_scale, 0.040 * s_scale), # Propodus
        (0.040 * s_scale, 0.008 * s_scale)  # Dactylus tip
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
        
        num_rings = 8
        prev_ring = []
        for r_idx in range(num_rings):
            t = r_idx / (num_rings - 1)
            curr_pos = start_pt.lerp(end_pt, t)
            curr_r = r_start * (1.0 - t) + r_end * t
            
            # Articulated joint swellings at segment ends
            if t < 0.12:
                curr_r *= (1.0 + 0.25 * (1.0 - t / 0.12))
            elif t > 0.88:
                curr_r *= (1.0 + 0.25 * ((t - 0.88) / 0.12))
                
            ring_verts = []
            num_seg_verts = 12
            for v_idx in range(num_seg_verts):
                angle = (2.0 * math.pi * v_idx) / num_seg_verts
                # Elliptical cross-section typical of crustacean limbs (flattened sideways)
                offset = (rx * (math.cos(angle) * 1.25) + ry * (math.sin(angle) * 0.75)) * curr_r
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
                u_segments=12,
                v_segments=10,
                radius=r_end * 1.30,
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
    
    # 1. Sculpted Wide Low-Profile Shore Crab Carapace
    carapace = create_carapace()
    
    # 2. Prominent Eye Stalks positioned at front orbital cutouts
    create_eyestalks(carapace)
    
    # 3. Horizontal Articulated Chelipeds (Dominant Right, Minor Left) with Open Pincers
    create_cheliped(is_dominant=True, is_right=True, parent_obj=carapace)
    create_cheliped(is_dominant=False, is_right=False, parent_obj=carapace)
    
    # 4. Large Segmented Spreading Walking Legs (4 pairs curving up then down to ground)
    for leg_idx in range(4):
        create_walking_leg(leg_idx=leg_idx, is_right=True, parent_obj=carapace)
        create_walking_leg(leg_idx=leg_idx, is_right=False, parent_obj=carapace)

    bpy.context.view_layer.objects.active = carapace
    carapace.select_set(True)

if __name__ == "__main__":
    main()
