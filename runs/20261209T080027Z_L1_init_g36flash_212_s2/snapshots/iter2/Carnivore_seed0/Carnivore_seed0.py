import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def catmull_rom_vec(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    f0 = -0.5 * t3 + t2 - 0.5 * t
    f1 =  1.5 * t3 - 2.5 * t2 + 1.0
    f2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
    f3 =  0.5 * t3 - 0.5 * t2
    return Vector((
        p0.x * f0 + p1.x * f1 + p2.x * f2 + p3.x * f3,
        p0.y * f0 + p1.y * f1 + p2.y * f2 + p3.y * f3,
        p0.z * f0 + p1.z * f1 + p2.z * f2 + p3.z * f3
    ))

def catmull_rom_val(v0, v1, v2, v3, t):
    t2 = t * t
    t3 = t2 * t
    f0 = -0.5 * t3 + t2 - 0.5 * t
    f1 =  1.5 * t3 - 2.5 * t2 + 1.0
    f2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
    f3 =  0.5 * t3 - 0.5 * t2
    return v0 * f0 + v1 * f1 + v2 * f2 + v3 * f3

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # --- 1. TORSO, NECK, HEAD & TAIL TRUNK ---
    # Shortened & widened snout profile for compact, powerful feline facial structure
    spine_nodes = [
        # (Center, rx, rz, shape_type)
        (Vector((0.0, 1.04, 0.74)), 0.090, 0.065, 'snout_tip'),
        (Vector((0.0, 0.97, 0.76)), 0.140, 0.095, 'snout'),
        (Vector((0.0, 0.89, 0.80)), 0.170, 0.135, 'brow'),
        (Vector((0.0, 0.79, 0.83)), 0.205, 0.165, 'head'),        # Broad feline cheekbones
        (Vector((0.0, 0.67, 0.81)), 0.185, 0.155, 'head_back'),
        (Vector((0.0, 0.54, 0.77)), 0.175, 0.170, 'neck'),
        (Vector((0.0, 0.38, 0.77)), 0.210, 0.230, 'neck_base'),
        (Vector((0.0, 0.22, 0.83)), 0.245, 0.270, 'withers'),   # Scapula / withers hump
        (Vector((0.0, 0.02, 0.78)), 0.260, 0.290, 'chest'),     # Deep ribcage cavity
        (Vector((0.0, -0.18, 0.75)), 0.235, 0.265, 'mid_ribs'),
        (Vector((0.0, -0.38, 0.74)), 0.200, 0.220, 'waist'),    # Tucked flank
        (Vector((0.0, -0.56, 0.75)), 0.225, 0.235, 'hips'),     # Pelvis & muscular hips
        (Vector((0.0, -0.72, 0.72)), 0.175, 0.185, 'rump'),
        (Vector((0.0, -0.84, 0.67)), 0.095, 0.105, 'tail_base'),
        (Vector((0.0, -0.98, 0.56)), 0.062, 0.062, 'tail'),
        (Vector((0.0, -1.12, 0.42)), 0.048, 0.048, 'tail'),
        (Vector((0.0, -1.26, 0.30)), 0.038, 0.038, 'tail'),
        (Vector((0.0, -1.40, 0.22)), 0.030, 0.030, 'tail'),
        (Vector((0.0, -1.54, 0.19)), 0.024, 0.024, 'tail'),
        (Vector((0.0, -1.66, 0.24)), 0.018, 0.018, 'tail_tip'),
    ]

    segments = 16
    trunk_rings = []
    for center, rx, rz, stype in spine_nodes:
        ring = []
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            dx = cos_a * rx
            dz = sin_a * rz
            
            if stype == 'withers':
                if sin_a > 0.1:
                    dz += (sin_a - 0.1) * 0.14
            elif stype == 'chest':
                if sin_a < 0.0:
                    dz += sin_a * 0.09
                if sin_a < 0.3:
                    dx *= 1.15
            elif stype == 'waist':
                if sin_a < 0.0:
                    dz *= 0.85
            elif stype == 'hips':
                if sin_a > 0.0:
                    dx *= 1.22
            elif stype == 'snout':
                dx = math.copysign(abs(cos_a)**0.6, cos_a) * rx
                dz = math.copysign(abs(sin_a)**0.6, sin_a) * rz
            elif stype == 'snout_tip':
                dx = math.copysign(abs(cos_a)**0.7, cos_a) * rx
                dz = sin_a * rz
                if sin_a > 0:
                    dz *= 0.65
            elif stype == 'head':
                if abs(cos_a) > 0.35 and sin_a < 0.3:
                    dx *= 1.25
            
            v = bm.verts.new((center.x + dx, center.y, center.z + dz))
            ring.append(v)
        trunk_rings.append(ring)

    # Loft trunk sections
    for r in range(len(trunk_rings) - 1):
        r1 = trunk_rings[r]
        r2 = trunk_rings[r + 1]
        for i in range(segments):
            i_n = (i + 1) % segments
            bm.faces.new((r1[i], r1[i_n], r2[i_n], r2[i]))

    bm.faces.new(trunk_rings[0])
    bm.faces.new(reversed(trunk_rings[-1]))

    # --- 2. FELINE LOWER JAW & CHIN STRUCTURE ---
    jaw_rings_def = [
        (Vector((0.0, 0.79, 0.70)), 0.14, 0.06),
        (Vector((0.0, 0.91, 0.68)), 0.11, 0.055),
        (Vector((0.0, 1.00, 0.68)), 0.075, 0.045),
    ]
    jaw_rings = []
    for center, rx, rz in jaw_rings_def:
        jring = []
        for i in range(12):
            angle = 2.0 * math.pi * i / 12
            dx = math.cos(angle) * rx
            dz = math.sin(angle) * rz
            v = bm.verts.new((center.x + dx, center.y, center.z + dz))
            jring.append(v)
        jaw_rings.append(jring)
    for r in range(len(jaw_rings) - 1):
        r1, r2 = jaw_rings[r], jaw_rings[r+1]
        for i in range(12):
            inxt = (i + 1) % 12
            bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))
    bm.faces.new(reversed(jaw_rings[-1]))

    # --- 3. EARS & EYES (Left & Right) ---
    for side in [1.0, -1.0]:
        # Cupped, rounded feline ears
        ear_x = 0.14 * side
        ear_base_y = 0.75
        ear_base_z = 0.92
        
        e_b1 = bm.verts.new((ear_x - 0.04*side, ear_base_y - 0.03, ear_base_z))
        e_b2 = bm.verts.new((ear_x + 0.04*side, ear_base_y - 0.02, ear_base_z - 0.01))
        e_b3 = bm.verts.new((ear_x + 0.03*side, ear_base_y + 0.04, ear_base_z - 0.01))
        e_b4 = bm.verts.new((ear_x - 0.03*side, ear_base_y + 0.04, ear_base_z))
        
        e_m1 = bm.verts.new((ear_x - 0.03*side, ear_base_y - 0.01, ear_base_z + 0.06))
        e_m2 = bm.verts.new((ear_x + 0.03*side, ear_base_y + 0.01, ear_base_z + 0.055))
        e_m3 = bm.verts.new((ear_x + 0.02*side, ear_base_y + 0.04, ear_base_z + 0.055))
        e_m4 = bm.verts.new((ear_x - 0.02*side, ear_base_y + 0.04, ear_base_z + 0.06))

        e_tip = bm.verts.new((ear_x + 0.005*side, ear_base_y + 0.01, ear_base_z + 0.11))

        ear_ring1 = [e_b1, e_b2, e_b3, e_b4]
        ear_ring2 = [e_m1, e_m2, e_m3, e_m4]
        for i in range(4):
            inxt = (i + 1) % 4
            bm.faces.new((ear_ring1[i], ear_ring1[inxt], ear_ring2[inxt], ear_ring2[i]))
            bm.faces.new((ear_ring2[i], ear_ring2[inxt], e_tip))

        # Feline eyes positioning
        eye_center = Vector((0.11 * side, 0.91, 0.81))
        eye_segs, eye_rings = 10, 6
        eye_radius = 0.026
        grid = []
        for r_i in range(eye_rings + 1):
            phi = math.pi * r_i / eye_rings
            ring_v = []
            for s_i in range(eye_segs):
                theta = 2.0 * math.pi * s_i / eye_segs
                ex = eye_center.x + eye_radius * math.sin(phi) * math.cos(theta)
                ey = eye_center.y + eye_radius * math.sin(phi) * math.sin(theta)
                ez = eye_center.z + eye_radius * math.cos(phi)
                ring_v.append(bm.verts.new((ex, ey, ez)))
            grid.append(ring_v)
        for r_i in range(eye_rings):
            for s_i in range(eye_segs):
                snxt = (s_i + 1) % eye_segs
                bm.faces.new((grid[r_i][s_i], grid[r_i][snxt], grid[r_i+1][snxt], grid[r_i+1][s_i]))

    # --- 4. CONTINUOUS SMOOTH MUSCULAR LEGS & PAWS ---
    def build_smooth_leg(control_points, is_front, side_sign):
        # Sample dense spline points using Catmull-Rom interpolation for smooth limb transitions
        ext_points = [control_points[0]] + control_points + [control_points[-1]]
        sampled_nodes = []
        steps_per_seg = 3
        
        for i in range(len(control_points) - 1):
            p0, rx0, ry0 = ext_points[i]
            p1, rx1, ry1 = ext_points[i+1]
            p2, rx2, ry2 = ext_points[i+2]
            p3, rx3, ry3 = ext_points[i+3]
            for s in range(steps_per_seg):
                t = s / float(steps_per_seg)
                pos = catmull_rom_vec(p0, p1, p2, p3, t)
                rx = catmull_rom_val(rx0, rx1, rx2, rx3, t)
                ry = catmull_rom_val(ry0, ry1, ry2, ry3, t)
                sampled_nodes.append((pos, rx, ry))
        sampled_nodes.append(control_points[-1])

        leg_rings = []
        leg_segs = 16  # Higher resolution cross-section to eliminate blockiness
        for idx, (pos, r_x, r_y) in enumerate(sampled_nodes):
            if idx < len(sampled_nodes) - 1:
                tangent = (sampled_nodes[idx+1][0] - pos).normalized()
            else:
                tangent = (pos - sampled_nodes[idx-1][0]).normalized()
            
            up = Vector((0, 0, 1))
            if abs(tangent.dot(up)) > 0.85:
                up = Vector((0, 1, 0))
            right = tangent.cross(up).normalized()
            normal_up = right.cross(tangent).normalized()

            lring = []
            for i in range(leg_segs):
                angle = 2.0 * math.pi * i / leg_segs
                dx = math.cos(angle) * r_x
                dy = math.sin(angle) * r_y
                pt = pos + right * dx + normal_up * dy
                lring.append(bm.verts.new(pt))
            leg_rings.append(lring)

        # Loft leg rings into smooth muscular geometry
        for r in range(len(leg_rings) - 1):
            r1, r2 = leg_rings[r], leg_rings[r+1]
            for i in range(leg_segs):
                inxt = (i + 1) % leg_segs
                bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))

        # Smooth Paw Base & Pads
        paw_center = sampled_nodes[-1][0].copy()
        paw_center.z = 0.04

        pad_ring = []
        for i in range(leg_segs):
            angle = 2.0 * math.pi * i / leg_segs
            dx = math.cos(angle) * 0.088
            dy = math.sin(angle) * 0.098
            v = bm.verts.new((paw_center.x + dx, paw_center.y + dy, paw_center.z))
            pad_ring.append(v)
        
        last_lring = leg_rings[-1]
        for i in range(leg_segs):
            inxt = (i + 1) % leg_segs
            bm.faces.new((last_lring[i], last_lring[inxt], pad_ring[inxt], pad_ring[i]))

        # 4 Anatomical Toe Lobes & Curved Claws
        fwd_dir = 1.0 if is_front else -1.0
        toe_offsets = [
            (-0.048 * side_sign, 0.05 * fwd_dir, -0.015),
            (-0.018 * side_sign, 0.08 * fwd_dir, -0.015),
            ( 0.018 * side_sign, 0.08 * fwd_dir, -0.015),
            ( 0.048 * side_sign, 0.05 * fwd_dir, -0.015),
        ]

        for tox, toy, toz in toe_offsets:
            toe_pos = paw_center + Vector((tox, toy, toz))
            t_ring1 = []
            t_ring2 = []
            for i in range(8):
                ang = 2.0 * math.pi * i / 8
                dx = math.cos(ang) * 0.024
                dz = math.sin(ang) * 0.020
                t_ring1.append(bm.verts.new((toe_pos.x + dx, toe_pos.y, toe_pos.z + dz)))
                t_ring2.append(bm.verts.new((toe_pos.x + dx*0.7, toe_pos.y + 0.03*fwd_dir, toe_pos.z + dz*0.7)))
            
            for i in range(8):
                inxt = (i + 1) % 8
                bm.faces.new((t_ring1[i], t_ring1[inxt], t_ring2[inxt], t_ring2[i]))

            # Curved retractile claws
            claw_base = toe_pos + Vector((0, 0.035 * fwd_dir, 0))
            claw_tip = claw_base + Vector((0, 0.040 * fwd_dir, -0.025))
            c_ring = []
            for i in range(6):
                ang = 2.0 * math.pi * i / 6
                dx = math.cos(ang) * 0.008
                dz = math.sin(ang) * 0.008
                c_ring.append(bm.verts.new((claw_base.x + dx, claw_base.y, claw_base.z + dz)))
            c_tip_v = bm.verts.new(claw_tip)
            for i in range(6):
                inxt = (i + 1) % 6
                bm.faces.new((c_ring[i], c_ring[inxt], c_tip_v))

    # Dense anatomical joint profiles for Front Legs (Scapula -> Bicep -> Elbow -> Forearm -> Wrist -> Paw)
    for side in [1.0, -1.0]:
        front_ctrl = [
            (Vector((0.22 * side, 0.32, 0.76)), 0.145, 0.155), # Scapula / Shoulder top
            (Vector((0.25 * side, 0.30, 0.63)), 0.125, 0.135), # Muscular shoulder swell
            (Vector((0.27 * side, 0.28, 0.52)), 0.105, 0.112), # Upper arm / Bicep
            (Vector((0.28 * side, 0.25, 0.43)), 0.092, 0.096), # Elbow joint
            (Vector((0.27 * side, 0.35, 0.33)), 0.085, 0.088), # Forearm muscle bulge
            (Vector((0.26 * side, 0.44, 0.22)), 0.074, 0.076), # Lower forearm / Wrist prep
            (Vector((0.25 * side, 0.51, 0.13)), 0.070, 0.072), # Wrist / Carpal joint
            (Vector((0.25 * side, 0.54, 0.07)), 0.075, 0.077), # Pastern
            (Vector((0.25 * side, 0.56, 0.04)), 0.085, 0.088), # Paw base
        ]
        build_smooth_leg(front_ctrl, is_front=True, side_sign=side)

    # Dense anatomical joint profiles for Rear Legs (Hip -> Thigh -> Stifle/Knee -> Calf -> Hock -> Metatarsus -> Paw)
    for side in [1.0, -1.0]:
        rear_ctrl = [
            (Vector((0.21 * side, -0.44, 0.74)), 0.165, 0.175), # Pelvic Hip joint
            (Vector((0.26 * side, -0.36, 0.64)), 0.145, 0.155), # Muscular thigh upper swell
            (Vector((0.29 * side, -0.27, 0.54)), 0.125, 0.130), # Mid thigh
            (Vector((0.31 * side, -0.19, 0.43)), 0.100, 0.105), # Stifle / Knee joint flexed forward
            (Vector((0.29 * side, -0.33, 0.35)), 0.090, 0.094), # Gastrocnemius / Calf bulge
            (Vector((0.27 * side, -0.45, 0.27)), 0.078, 0.082), # Hock joint flexed back
            (Vector((0.26 * side, -0.47, 0.16)), 0.070, 0.072), # Lower rear leg / Metatarsus
            (Vector((0.25 * side, -0.48, 0.08)), 0.075, 0.077), # Rear Pastern
            (Vector((0.25 * side, -0.49, 0.04)), 0.085, 0.088), # Rear Paw base
        ]
        build_smooth_leg(rear_ctrl, is_front=False, side_sign=side)

    # --- 5. FINALIZE MESH & OBJECT ---
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TigerMesh")
    bm.to_mesh(mesh)
    bm.free()

    tiger_obj = bpy.data.objects.new("Tiger", mesh)
    bpy.context.collection.objects.link(tiger_obj)
    bpy.context.view_layer.objects.active = tiger_obj
    tiger_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = tiger_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return tiger_obj

if __name__ == "__main__":
    build_tiger()
