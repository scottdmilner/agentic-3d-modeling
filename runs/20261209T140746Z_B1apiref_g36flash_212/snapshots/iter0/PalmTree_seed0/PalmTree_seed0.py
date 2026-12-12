import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
        for item in block:
            block.remove(item)
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_trunk():
    bm = bmesh.new()
    
    rings = 140
    segments = 32
    height = 6.0
    
    ring_verts = []
    for i in range(rings + 1):
        t = i / rings
        z = t * height
        
        # Radial profile calculation:
        # Base flare -> Mid bulge -> Narrow neck -> Crown top flare
        base_flare = 0.14 * math.exp(-z * 2.5)
        
        # Pronounced mid-section bulge between Z=1.8 and Z=4.5
        bulge_t = math.sin(math.pi * math.pow(z / height, 0.75))
        mid_bulge = 0.16 * bulge_t
        
        neck_narrow = -0.06 * math.sin(math.pi * (z / height))
        crown_flare = 0.07 * math.exp((z - height) * 3.5) if z > height * 0.75 else 0.0
        
        # Sharp horizontal ridges along trunk surface
        ridge = 0.022 * math.cos(z * 48.0)
        
        radius = 0.26 + base_flare + mid_bulge + neck_narrow + crown_flare + ridge
        radius = max(radius, 0.12)
        
        current_ring = []
        for j in range(segments):
            angle = (2.0 * math.pi * j) / segments
            # Organic subtle variance
            r_var = radius * (1.0 + 0.015 * math.sin(angle * 6.0 + z * 8.0))
            x = r_var * math.cos(angle)
            y = r_var * math.sin(angle)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)
        
    for i in range(rings):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(segments):
            j_next = (j + 1) % segments
            v1, v2, v3, v4 = r1[j], r1[j_next], r2[j_next], r2[j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True
            
    bm.faces.new(reversed(ring_verts[0]))
    bm.faces.new(ring_verts[-1])
    
    return bm

def add_stubs(bm):
    random.seed(42)
    z_min, z_max = 1.8, 4.4
    stub_layers = 32
    
    for layer in range(stub_layers):
        tz = layer / (stub_layers - 1)
        z = z_min + tz * (z_max - z_min)
        
        # Estimate local trunk radius
        bulge_t = math.sin(math.pi * math.pow(z / 6.0, 0.75))
        r_trunk = 0.26 + 0.16 * bulge_t
        
        stubs_in_layer = 8 + int(random.random() * 3)
        angle_offset = layer * 2.39996 # Golden angle pattern
        
        for s in range(stubs_in_layer):
            angle = angle_offset + (2.0 * math.pi * s) / stubs_in_layer + random.uniform(-0.08, 0.08)
            
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            pos = Vector((r_trunk * cos_a, r_trunk * sin_a, z + random.uniform(-0.04, 0.04)))
            
            rad_dir = Vector((cos_a, sin_a, 0.0)).normalized()
            up_dir = Vector((0, 0, 1))
            tangent = up_dir.cross(rad_dir)
            
            stub_len = random.uniform(0.18, 0.28)
            stub_w = random.uniform(0.07, 0.12)
            stub_h = random.uniform(0.035, 0.06)
            
            tilt = math.radians(random.uniform(18, 35))
            dir_out = (rad_dir * math.cos(tilt) + up_dir * math.sin(tilt)).normalized()
            stub_up = dir_out.cross(tangent).normalized()
            
            b1 = pos - tangent * (stub_w * 0.5) - stub_up * (stub_h * 0.5)
            b2 = pos + tangent * (stub_w * 0.5) - stub_up * (stub_h * 0.5)
            b3 = pos + tangent * (stub_w * 0.5) + stub_up * (stub_h * 0.5)
            b4 = pos - tangent * (stub_w * 0.5) + stub_up * (stub_h * 0.5)
            
            tip_center = pos + dir_out * stub_len
            t1 = tip_center - tangent * (stub_w * 0.25)
            t2 = tip_center + tangent * (stub_w * 0.25)
            
            v_b1 = bm.verts.new(b1)
            v_b2 = bm.verts.new(b2)
            v_b3 = bm.verts.new(b3)
            v_b4 = bm.verts.new(b4)
            v_t1 = bm.verts.new(t1)
            v_t2 = bm.verts.new(t2)
            
            f1 = bm.faces.new((v_b1, v_b2, v_t2, v_t1))
            f2 = bm.faces.new((v_b3, v_b4, v_t1, v_t2))
            f3 = bm.faces.new((v_b1, v_t1, v_b4))
            f4 = bm.faces.new((v_b2, v_b3, v_t2))
            f5 = bm.faces.new((v_b1, v_b2, v_b3, v_b4))
            
            for f in (f1, f2, f3, f4, f5):
                f.smooth = True

def create_fan_frond_bm(petiole_length, fan_radius, spread_angle, num_segments, pitch_angle, yaw_angle, roll_angle):
    bm = bmesh.new()
    
    rot_matrix = Euler((math.radians(pitch_angle), math.radians(roll_angle), math.radians(yaw_angle)), 'XYZ').to_matrix().to_4x4()
    origin = Vector((0, 0, 5.75))
    
    # Petiole stalk geometry
    petiole_steps = 10
    petiole_rings = []
    for s in range(petiole_steps + 1):
        t = s / petiole_steps
        dist = t * petiole_length
        drop = 0.22 * (t ** 1.8)
        c = Vector((0, dist, -drop))
        
        w = 0.05 * (1.0 - t * 0.45)
        h = 0.032 * (1.0 - t * 0.35)
        
        pts = [
            c + Vector((-w, 0, h * 0.5)),
            c + Vector((-w * 0.75, 0, -h * 0.5)),
            c + Vector((w * 0.75, 0, -h * 0.5)),
            c + Vector((w, 0, h * 0.5)),
        ]
        ring = [bm.verts.new(origin + rot_matrix @ p) for p in pts]
        petiole_rings.append(ring)
        
    for s in range(petiole_steps):
        r1, r2 = petiole_rings[s], petiole_rings[s+1]
        for k in range(4):
            k_next = (k + 1) % 4
            f = bm.faces.new((r1[k], r1[k_next], r2[k_next], r2[k]))
            f.smooth = True
            
    # Fan Blade geometry (Palmate folding with separated pointed tips)
    petiole_end = Vector((0, petiole_length, -0.22))
    half_spread = math.radians(spread_angle * 0.5)
    
    for seg in range(num_segments):
        u0 = seg / num_segments
        u1 = (seg + 1) / num_segments
        
        a0 = -half_spread + u0 * (2.0 * half_spread)
        a1 = -half_spread + u1 * (2.0 * half_spread)
        ac = 0.5 * (a0 + a1)
        
        seg_rad = fan_radius * math.cos(ac * 0.45)
        
        r_in = 0.04
        p_base_left  = petiole_end + Vector((r_in * math.sin(a0), r_in * math.cos(a0), 0))
        p_base_mid   = petiole_end + Vector((r_in * math.sin(ac), r_in * math.cos(ac), 0.025))
        p_base_right = petiole_end + Vector((r_in * math.sin(a1), r_in * math.cos(a1), 0))
        
        r_mid = seg_rad * 0.62
        droop_mid = 0.12 * (0.62 ** 2)
        p_mid_left  = petiole_end + Vector((r_mid * math.sin(a0), r_mid * math.cos(a0), -droop_mid))
        p_mid_ridge = petiole_end + Vector((r_mid * math.sin(ac), r_mid * math.cos(ac), -droop_mid + 0.045))
        p_mid_right = petiole_end + Vector((r_mid * math.sin(a1), r_mid * math.cos(a1), -droop_mid))
        
        r_tip = seg_rad
        droop_tip = 0.38 * (1.0 ** 2.2)
        p_tip = petiole_end + Vector((r_tip * math.sin(ac), r_tip * math.cos(ac), -droop_tip))
        
        v_bl = bm.verts.new(origin + rot_matrix @ p_base_left)
        v_bm = bm.verts.new(origin + rot_matrix @ p_base_mid)
        v_br = bm.verts.new(origin + rot_matrix @ p_base_right)
        
        v_ml = bm.verts.new(origin + rot_matrix @ p_mid_left)
        v_mr = bm.verts.new(origin + rot_matrix @ p_mid_ridge)
        v_mri = bm.verts.new(origin + rot_matrix @ p_mid_right)
        
        v_t = bm.verts.new(origin + rot_matrix @ p_tip)
        
        f1 = bm.faces.new((v_bl, v_bm, v_mr, v_ml))
        f2 = bm.faces.new((v_bm, v_br, v_mri, v_mr))
        f3 = bm.faces.new((v_ml, v_mr, v_t))
        f4 = bm.faces.new((v_mr, v_mri, v_t))
        
        for f in (f1, f2, f3, f4):
            f.smooth = True
            
    return bm

def main():
    clear_scene()
    
    # Generate trunk geometry
    trunk_bm = build_trunk()
    add_stubs(trunk_bm)
    
    trunk_mesh = bpy.data.meshes.new("PalmTrunk_Mesh")
    trunk_bm.to_mesh(trunk_mesh)
    trunk_bm.free()
    
    trunk_obj = bpy.data.objects.new("PalmTrunk", trunk_mesh)
    bpy.context.collection.objects.link(trunk_obj)
    
    # Generate multi-tiered fan frond crown
    frond_objects = []
    random.seed(105)
    
    tiers = [
        # (count, pitch_range, petiole_len, fan_rad, spread_angle, num_segments)
        (6,  (40, 65),   1.1, 1.35, 115, 14), # Upper inner crown
        (10, (5, 30),    1.45, 1.75, 135, 18), # Mid crown
        (12, (-40, -10), 1.65, 1.95, 150, 20), # Lower outer crown
    ]
    
    frond_idx = 0
    for tier_id, (count, pitch_range, petiole_len, fan_rad, spread, segs) in enumerate(tiers):
        angle_step = 360.0 / count
        start_angle = tier_id * 16.0
        
        for i in range(count):
            yaw = start_angle + i * angle_step + random.uniform(-7.0, 7.0)
            pitch = random.uniform(pitch_range[0], pitch_range[1])
            roll = random.uniform(-5.0, 5.0)
            
            p_len = petiole_len * random.uniform(0.92, 1.08)
            f_rad = fan_rad * random.uniform(0.93, 1.07)
            
            f_bm = create_fan_frond_bm(
                petiole_length=p_len,
                fan_radius=f_rad,
                spread_angle=spread,
                num_segments=segs,
                pitch_angle=pitch,
                yaw_angle=yaw,
                roll_angle=roll
            )
            
            f_mesh = bpy.data.meshes.new(f"Frond_Mesh_{frond_idx}")
            f_bm.to_mesh(f_mesh)
            f_bm.free()
            
            f_obj = bpy.data.objects.new(f"Frond_{frond_idx}", f_mesh)
            bpy.context.collection.objects.link(f_obj)
            frond_objects.append(f_obj)
            frond_idx += 1
            
    # Combine into unified Palm Tree object
    bpy.ops.object.select_all(action='DESELECT')
    trunk_obj.select_set(True)
    for f_obj in frond_objects:
        f_obj.select_set(True)
        
    bpy.context.view_layer.objects.active = trunk_obj
    bpy.ops.object.join()
    
    palm_tree = trunk_obj
    palm_tree.name = "PalmTree"
    
    # Add subtle thickness to leaf blades
    solidify = palm_tree.modifiers.new(name="LeafSolidify", type='SOLIDIFY')
    solidify.thickness = 0.01
    solidify.offset = 0.0
    
    bpy.ops.object.modifier_apply(modifier=solidify.name)
    bpy.ops.object.shade_smooth()

main()