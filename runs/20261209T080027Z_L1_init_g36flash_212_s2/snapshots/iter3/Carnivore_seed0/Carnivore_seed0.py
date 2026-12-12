import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def build_body_and_head(bm):
    nodes = [
        # Center, rx, rz, type
        (Vector((0.0, 1.05, 0.62)), 0.08, 0.06, 'snout'),
        (Vector((0.0, 0.94, 0.64)), 0.125, 0.09, 'muzzle'),
        (Vector((0.0, 0.82, 0.69)), 0.15, 0.12, 'eyes'),
        (Vector((0.0, 0.68, 0.72)), 0.18, 0.15, 'cranium'),
        (Vector((0.0, 0.54, 0.69)), 0.185, 0.16, 'jaw_rear'),
        (Vector((0.0, 0.38, 0.67)), 0.19, 0.19, 'neck_upper'),
        (Vector((0.0, 0.20, 0.66)), 0.23, 0.23, 'neck_lower'),
        (Vector((0.0, 0.02, 0.70)), 0.26, 0.27, 'withers'),
        (Vector((0.0, -0.18, 0.66)), 0.28, 0.30, 'chest'),
        (Vector((0.0, -0.38, 0.64)), 0.25, 0.27, 'ribs'),
        (Vector((0.0, -0.56, 0.63)), 0.21, 0.23, 'flank'),
        (Vector((0.0, -0.74, 0.65)), 0.24, 0.25, 'hips'),
        (Vector((0.0, -0.90, 0.60)), 0.19, 0.20, 'rump'),
        (Vector((0.0, -1.02, 0.52)), 0.09, 0.09, 'tail_base'),
        (Vector((0.0, -1.16, 0.40)), 0.065, 0.065, 'tail'),
        (Vector((0.0, -1.30, 0.28)), 0.05, 0.05, 'tail'),
        (Vector((0.0, -1.45, 0.20)), 0.04, 0.04, 'tail'),
        (Vector((0.0, -1.60, 0.22)), 0.032, 0.032, 'tail'),
        (Vector((0.0, -1.72, 0.27)), 0.02, 0.02, 'tail_tip'),
    ]

    segments = 16
    rings = []
    for center, rx, rz, stype in nodes:
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            
            x_scale = 1.0
            z_scale = 1.0
            z_offset = 0.0
            
            if stype == 'snout':
                x_scale = 1.1 if abs(cos_a) > 0.5 else 0.95
                if sin_a < -0.2:
                    z_scale = 0.8
            elif stype == 'muzzle':
                if abs(cos_a) > 0.35 and sin_a > -0.6:
                    x_scale = 1.25
            elif stype == 'eyes':
                if abs(cos_a) > 0.4 and sin_a < 0.2:
                    x_scale = 1.28
                if sin_a > 0.5:
                    z_offset = 0.02
            elif stype == 'jaw_rear':
                if abs(cos_a) > 0.4:
                    x_scale = 1.3
            elif stype == 'withers':
                if sin_a > 0.2:
                    z_offset = 0.04
            elif stype == 'chest':
                if sin_a < -0.1:
                    z_scale = 1.15
            elif stype == 'flank':
                if sin_a < -0.1:
                    z_scale = 0.82
            
            dx = cos_a * rx * x_scale
            dz = sin_a * rz * z_scale + z_offset
            
            v = bm.verts.new((center.x + dx, center.y, center.z + dz))
            ring.append(v)
        rings.append(ring)
        
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(segments):
            inxt = (i + 1) % segments
            bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))
            
    bm.faces.new(rings[0])
    bm.faces.new(reversed(rings[-1]))

def build_leg(bm, joint_nodes, is_front, side_sign):
    segments = 12
    rings = []
    for center, rx, rz in joint_nodes:
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            dx = math.cos(ang) * rx
            dz = math.sin(ang) * rz
            v = bm.verts.new((center.x + dx, center.y, center.z + dz))
            ring.append(v)
        rings.append(ring)
        
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(segments):
            inxt = (i + 1) % segments
            bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))
            
    bm.faces.new(rings[0])
    
    last_center = joint_nodes[-1][0]
    fwd = 1.0 if is_front else -1.0
    
    paw_center = last_center + Vector((0.0, 0.03 * fwd, -0.02))
    p_ring1 = []
    p_ring2 = []
    for i in range(10):
        ang = 2.0 * math.pi * i / 10
        dx = math.cos(ang) * 0.085
        dy = math.sin(ang) * 0.095
        p_ring1.append(bm.verts.new((paw_center.x + dx, paw_center.y + dy, paw_center.z + 0.02)))
        p_ring2.append(bm.verts.new((paw_center.x + dx*0.9, paw_center.y + dy*0.9, paw_center.z - 0.02)))
    for i in range(10):
        inxt = (i + 1) % 10
        bm.faces.new((p_ring1[i], p_ring1[inxt], p_ring2[inxt], p_ring2[i]))
    bm.faces.new(reversed(p_ring2))
    
    toe_offsets = [
        -0.055 * side_sign,
        -0.020 * side_sign,
         0.020 * side_sign,
         0.055 * side_sign,
    ]
    
    for tox in toe_offsets:
        toe_base = paw_center + Vector((tox, 0.07 * fwd, -0.01))
        t_v1 = []
        t_v2 = []
        for i in range(8):
            ang = 2.0 * math.pi * i / 8
            dx = math.cos(ang) * 0.022
            dz = math.sin(ang) * 0.018
            t_v1.append(bm.verts.new((toe_base.x + dx, toe_base.y, toe_base.z + dz)))
            t_v2.append(bm.verts.new((toe_base.x + dx*0.7, toe_base.y + 0.035 * fwd, toe_base.z + dz*0.7 - 0.005)))
        for i in range(8):
            inxt = (i + 1) % 8
            bm.faces.new((t_v1[i], t_v1[inxt], t_v2[inxt], t_v2[i]))
        bm.faces.new(reversed(t_v2))
        
        claw_base = toe_base + Vector((0, 0.035 * fwd, -0.005))
        claw_tip = claw_base + Vector((0, 0.035 * fwd, -0.018))
        c_ring = []
        for i in range(6):
            ang = 2.0 * math.pi * i / 6
            dx = math.cos(ang) * 0.006
            dz = math.sin(ang) * 0.006
            c_ring.append(bm.verts.new((claw_base.x + dx, claw_base.y, claw_base.z + dz)))
        tip_v = bm.verts.new(claw_tip)
        for i in range(6):
            inxt = (i + 1) % 6
            bm.faces.new((c_ring[i], c_ring[inxt], tip_v))

def add_head_details(bm):
    nose_center = Vector((0.0, 1.06, 0.63))
    r_ring1 = []
    r_ring2 = []
    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        nx = math.cos(ang) * 0.04
        nz = math.sin(ang) * 0.025
        r_ring1.append(bm.verts.new((nose_center.x + nx, nose_center.y, nose_center.z + nz)))
        r_ring2.append(bm.verts.new((nose_center.x + nx*0.7, nose_center.y + 0.015, nose_center.z + nz*0.7)))
    for i in range(8):
        inxt = (i + 1) % 8
        bm.faces.new((r_ring1[i], r_ring1[inxt], r_ring2[inxt], r_ring2[i]))
    bm.faces.new(reversed(r_ring2))

    for side in [1.0, -1.0]:
        eye_pos = Vector((0.11 * side, 0.84, 0.71))
        bmesh.ops.create_uvsphere(
            bm,
            u_segments=10,
            v_segments=8,
            radius=0.028,
            matrix=Matrix.Translation(eye_pos)
        )
        
        ear_base = Vector((0.14 * side, 0.64, 0.79))
        
        e_b1 = bm.verts.new((ear_base.x - 0.04*side, ear_base.y - 0.04, ear_base.z))
        e_b2 = bm.verts.new((ear_base.x + 0.04*side, ear_base.y - 0.02, ear_base.z - 0.01))
        e_b3 = bm.verts.new((ear_base.x + 0.03*side, ear_base.y + 0.04, ear_base.z - 0.01))
        e_b4 = bm.verts.new((ear_base.x - 0.03*side, ear_base.y + 0.04, ear_base.z))
        
        e_m1 = bm.verts.new((ear_base.x - 0.03*side, ear_base.y - 0.02, ear_base.z + 0.06))
        e_m2 = bm.verts.new((ear_base.x + 0.03*side, ear_base.y + 0.01, ear_base.z + 0.055))
        e_m3 = bm.verts.new((ear_base.x + 0.02*side, ear_base.y + 0.04, ear_base.z + 0.055))
        e_m4 = bm.verts.new((ear_base.x - 0.02*side, ear_base.y + 0.04, ear_base.z + 0.06))
        
        ear_tip = bm.verts.new((ear_base.x + 0.005*side, ear_base.y + 0.01, ear_base.z + 0.11))
        
        r1 = [e_b1, e_b2, e_b3, e_b4]
        r2 = [e_m1, e_m2, e_m3, e_m4]
        for i in range(4):
            inxt = (i + 1) % 4
            bm.faces.new((r1[i], r1[inxt], r2[inxt], r2[i]))
            bm.faces.new((r2[i], r2[inxt], ear_tip))

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    build_body_and_head(bm)

    for side in [1.0, -1.0]:
        front_joints = [
            (Vector((0.24 * side, 0.02, 0.64)), 0.14, 0.15),
            (Vector((0.27 * side, 0.08, 0.48)), 0.11, 0.11),
            (Vector((0.27 * side, 0.15, 0.35)), 0.09, 0.09),
            (Vector((0.26 * side, 0.22, 0.22)), 0.08, 0.08),
            (Vector((0.25 * side, 0.28, 0.12)), 0.07, 0.07),
            (Vector((0.25 * side, 0.32, 0.05)), 0.075, 0.075),
        ]
        build_leg(bm, front_joints, is_front=True, side_sign=side)

        rear_joints = [
            (Vector((0.23 * side, -0.68, 0.62)), 0.16, 0.16),
            (Vector((0.27 * side, -0.52, 0.48)), 0.14, 0.13),
            (Vector((0.29 * side, -0.38, 0.34)), 0.10, 0.10),
            (Vector((0.27 * side, -0.50, 0.22)), 0.085, 0.085),
            (Vector((0.25 * side, -0.60, 0.12)), 0.075, 0.075),
            (Vector((0.25 * side, -0.58, 0.05)), 0.075, 0.075),
        ]
        build_leg(bm, rear_joints, is_front=False, side_sign=side)

    add_head_details(bm)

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

    try:
        fur_mod = tiger_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
        psys = fur_mod.particle_system
        if psys and psys.settings:
            psys.settings.type = 'HAIR'
            psys.settings.count = 2500
            psys.settings.hair_length = 0.04
            psys.settings.display_step = 3
    except Exception:
        pass

    return tiger_obj

if __name__ == "__main__":
    build_tiger()