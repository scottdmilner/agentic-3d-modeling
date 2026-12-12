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

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # --- 1. TORSO, NECK, HEAD & TAIL TRUNK ---
    spine_nodes = [
        # (Center, rx, rz, shape_type)
        (Vector((0.0, 1.24, 0.74)), 0.065, 0.055, 'snout_tip'),
        (Vector((0.0, 1.15, 0.75)), 0.110, 0.090, 'snout'),
        (Vector((0.0, 1.04, 0.79)), 0.155, 0.125, 'brow'),
        (Vector((0.0, 0.90, 0.82)), 0.180, 0.160, 'head'),
        (Vector((0.0, 0.78, 0.81)), 0.165, 0.150, 'head_back'),
        (Vector((0.0, 0.65, 0.77)), 0.160, 0.170, 'neck'),
        (Vector((0.0, 0.50, 0.76)), 0.200, 0.220, 'neck_base'),
        (Vector((0.0, 0.32, 0.82)), 0.235, 0.265, 'withers'), # Muscular scapula/withers hump
        (Vector((0.0, 0.12, 0.77)), 0.255, 0.285, 'chest'),   # Deep ribcage cavity
        (Vector((0.0, -0.08, 0.74)), 0.230, 0.260, 'mid_ribs'),
        (Vector((0.0, -0.28, 0.73)), 0.195, 0.215, 'waist'),  # Tucked flank
        (Vector((0.0, -0.48, 0.74)), 0.220, 0.230, 'hips'),   # Pelvis & broad muscular hips
        (Vector((0.0, -0.65, 0.72)), 0.175, 0.185, 'rump'),
        (Vector((0.0, -0.78, 0.67)), 0.095, 0.105, 'tail_base'),
        (Vector((0.0, -0.92, 0.56)), 0.062, 0.062, 'tail'),
        (Vector((0.0, -1.06, 0.42)), 0.048, 0.048, 'tail'),
        (Vector((0.0, -1.22, 0.30)), 0.038, 0.038, 'tail'),
        (Vector((0.0, -1.38, 0.22)), 0.030, 0.030, 'tail'),
        (Vector((0.0, -1.52, 0.19)), 0.024, 0.024, 'tail'),
        (Vector((0.0, -1.64, 0.24)), 0.018, 0.018, 'tail_tip'),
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
                dx = math.copysign(abs(cos_a)**0.7, cos_a) * rx
                dz = math.copysign(abs(sin_a)**0.7, sin_a) * rz
            elif stype == 'snout_tip':
                dx = math.copysign(abs(cos_a)**0.8, cos_a) * rx
                dz = sin_a * rz
                if sin_a > 0:
                    dz *= 0.7
            elif stype == 'head':
                if abs(cos_a) > 0.35 and sin_a < 0.3:
                    dx *= 1.28
            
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
        (Vector((0.0, 0.90, 0.71)), 0.12, 0.05),
        (Vector((0.0, 1.04, 0.69)), 0.09, 0.05),
        (Vector((0.0, 1.16, 0.69)), 0.06, 0.04),
    ]
    jaw_rings = []
    for center, rx, rz in jaw_rings_def:
        jring = []
        for i in range(10):
            angle = 2.0 * math.pi * i / 10
            dx = math.cos(angle) * rx
            dz = math.sin(angle) * rz
            v = bm.verts.new((center.x + dx, center.y, center.z + dz))
            jring.append(v)
        jaw_rings.append(jring)
    for r in range(len(jaw_rings) - 1):
        r1, r2 = jaw_rings[r], jaw_rings[r+1]
        for i in range(10):
            inxt = (i + 1) % 10
            bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))
    bm.faces.new(reversed(jaw_rings[-1]))

    # --- 3. EARS & EYES (Left & Right) ---
    for side in [1.0, -1.0]:
        # Cupped feline ear structure
        ear_x = 0.13 * side
        ear_base_y = 0.86
        ear_base_z = 0.92
        
        e_b1 = bm.verts.new((ear_x - 0.04*side, ear_base_y - 0.03, ear_base_z))
        e_b2 = bm.verts.new((ear_x + 0.04*side, ear_base_y - 0.02, ear_base_z - 0.01))
        e_b3 = bm.verts.new((ear_x + 0.03*side, ear_base_y + 0.04, ear_base_z - 0.01))
        e_b4 = bm.verts.new((ear_x - 0.03*side, ear_base_y + 0.04, ear_base_z))
        
        e_m1 = bm.verts.new((ear_x - 0.03*side, ear_base_y - 0.01, ear_base_z + 0.07))
        e_m2 = bm.verts.new((ear_x + 0.03*side, ear_base_y + 0.01, ear_base_z + 0.06))
        e_m3 = bm.verts.new((ear_x + 0.02*side, ear_base_y + 0.05, ear_base_z + 0.06))
        e_m4 = bm.verts.new((ear_x - 0.02*side, ear_base_y + 0.05, ear_base_z + 0.07))

        e_tip = bm.verts.new((ear_x + 0.01*side, ear_base_y + 0.01, ear_base_z + 0.14))

        ear_ring1 = [e_b1, e_b2, e_b3, e_b4]
        ear_ring2 = [e_m1, e_m2, e_m3, e_m4]
        for i in range(4):
            inxt = (i + 1) % 4
            bm.faces.new((ear_ring1[i], ear_ring1[inxt], ear_ring2[inxt], ear_ring2[i]))
            bm.faces.new((ear_ring2[i], ear_ring2[inxt], e_tip))

        # Eyes & socket structure
        eye_center = Vector((0.115 * side, 1.04, 0.81))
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

    # --- 4. ANATOMICAL LEGS WITH KNEES/HOCKS/ELBOWS & SEGMENTED PAWS ---
    def build_leg(joint_chain, is_front, side_sign):
        leg_rings = []
        leg_segs = 12
        for idx, (pos, r_x, r_y) in enumerate(joint_chain):
            lring = []
            if idx < len(joint_chain) - 1:
                tangent = (joint_chain[idx+1][0] - pos).normalized()
            else:
                tangent = (pos - joint_chain[idx-1][0]).normalized()
            
            up = Vector((0, 0, 1))
            if abs(tangent.dot(up)) > 0.9:
                up = Vector((0, 1, 0))
            right = tangent.cross(up).normalized()
            normal_up = right.cross(tangent).normalized()

            for i in range(leg_segs):
                angle = 2.0 * math.pi * i / leg_segs
                dx = math.cos(angle) * r_x
                dy = math.sin(angle) * r_y
                pt = pos + right * dx + normal_up * dy
                lring.append(bm.verts.new(pt))
            leg_rings.append(lring)

        for r in range(len(leg_rings) - 1):
            r1, r2 = leg_rings[r], leg_rings[r+1]
            for i in range(leg_segs):
                inxt = (i + 1) % leg_segs
                bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))

        # Segmented Paw Pads & Claws
        paw_center = joint_chain[-1][0].copy()
        paw_center.z = 0.04

        pad_ring = []
        for i in range(10):
            angle = 2.0 * math.pi * i / 10
            dx = math.cos(angle) * 0.085
            dy = math.sin(angle) * 0.095
            v = bm.verts.new((paw_center.x + dx, paw_center.y + dy, paw_center.z))
            pad_ring.append(v)
        
        last_lring = leg_rings[-1]
        for i in range(10):
            inxt = (i + 1) % 10
            l_idx = int(i * leg_segs / 10)
            l_nxt = int(inxt * leg_segs / 10)
            bm.faces.new((last_lring[l_idx], last_lring[l_nxt], pad_ring[inxt], pad_ring[i]))

        # 4 Toe Lobes + Sharp Curved Claws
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

            # Curved claw geometry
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

    # Construct Front Left & Right Legs (Scapula -> Elbow -> Wrist -> Paw)
    for side in [1.0, -1.0]:
        front_joints = [
            (Vector((0.24 * side, 0.40, 0.76)), 0.135, 0.145), # Scapula / Shoulder
            (Vector((0.27 * side, 0.34, 0.60)), 0.105, 0.115), # Upper arm
            (Vector((0.28 * side, 0.28, 0.46)), 0.088, 0.095), # Elbow joint (pointing back)
            (Vector((0.26 * side, 0.44, 0.28)), 0.078, 0.082), # Forearm
            (Vector((0.25 * side, 0.54, 0.14)), 0.068, 0.070), # Wrist joint
            (Vector((0.25 * side, 0.57, 0.06)), 0.075, 0.075), # Paw base
        ]
        build_leg(front_joints, is_front=True, side_sign=side)

    # Construct Rear Left & Right Legs (Hip -> Knee/Stifle -> Hock -> Paw)
    for side in [1.0, -1.0]:
        rear_joints = [
            (Vector((0.22 * side, -0.42, 0.74)), 0.155, 0.165), # Hip
            (Vector((0.28 * side, -0.28, 0.58)), 0.130, 0.135), # Muscular thigh
            (Vector((0.30 * side, -0.20, 0.44)), 0.098, 0.105), # Knee joint (flexed forward)
            (Vector((0.27 * side, -0.42, 0.34)), 0.082, 0.085), # Shin / Calf
            (Vector((0.26 * side, -0.56, 0.26)), 0.072, 0.075), # Hock joint (flexed back)
            (Vector((0.25 * side, -0.50, 0.06)), 0.072, 0.075), # Rear paw base
        ]
        build_leg(rear_joints, is_front=False, side_sign=side)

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