import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "Collection" not in bpy.data.collections:
        coll = bpy.data.collections.new("Collection")
        bpy.context.scene.collection.children.link(coll)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_feather_bmesh(length, max_width, notch_start=0.65, notch_factor=0.45, camber=0.025):
    bm = bmesh.new()
    rows = 14
    verts_left = []
    verts_center = []
    verts_right = []
    
    for i in range(rows + 1):
        t = i / float(rows)
        y = t * length
        
        if t < 0.12:
            w_factor = math.sin((t / 0.12) * (math.pi / 2))
        else:
            w_factor = math.cos(((t - 0.12) / 0.88) * (math.pi / 2))
            
        w_left = max_width * w_factor * 0.5
        w_right = max_width * w_factor * 0.5
        
        if t > notch_start and notch_factor < 1.0:
            tn = (t - notch_start) / (1.0 - notch_start)
            w_right *= (1.0 - tn * (1.0 - notch_factor))
            
        z_camber = -camber * math.sin(t * math.pi)
        z_center = z_camber + 0.003 * math.sin(t * math.pi)
        
        v_c = bm.verts.new(Vector((0, y, z_center)))
        v_l = bm.verts.new(Vector((-w_left, y, z_camber)))
        v_r = bm.verts.new(Vector((w_right, y, z_camber)))
        
        verts_center.append(v_c)
        verts_left.append(v_l)
        verts_right.append(v_r)
        
    for i in range(rows):
        bm.faces.new([verts_left[i], verts_center[i], verts_center[i+1], verts_left[i+1]])
        bm.faces.new([verts_center[i], verts_right[i], verts_right[i+1], verts_center[i+1]])
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def merge_bmesh(source_bm, target_bm, transform_matrix):
    v_map = {}
    for v in source_bm.verts:
        co_trans = transform_matrix @ v.co
        v_map[v] = target_bm.verts.new(co_trans)
    for f in source_bm.faces:
        target_bm.faces.new([v_map[v] for v in f.verts])

def build_wing_arm(bm_target, side=1.0):
    pts = [
        Vector((side * 0.18, 0.18, 0.02)),
        Vector((side * 0.65, 0.22, 0.03)),
        Vector((side * 1.15, 0.16, 0.05)),
        Vector((side * 1.95, -0.05, 0.09))
    ]
    
    segments = 24
    rings = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        if t < 0.33:
            local_t = t / 0.33
            center = pts[0].lerp(pts[1], local_t)
            radius = 0.07 * (1.0 - 0.2 * local_t)
        elif t < 0.66:
            local_t = (t - 0.33) / 0.33
            center = pts[1].lerp(pts[2], local_t)
            radius = 0.056 * (1.0 - 0.3 * local_t)
        else:
            local_t = (t - 0.66) / 0.34
            center = pts[2].lerp(pts[3], local_t)
            radius = 0.039 * (1.0 - 0.7 * local_t)
            
        ring_verts = []
        num_verts = 8
        for j in range(num_verts):
            ang = (j / float(num_verts)) * 2 * math.pi
            rx = math.cos(ang) * radius * 0.8
            rz = math.sin(ang) * radius * 0.5
            ry = -radius * 0.5 if math.sin(ang) < 0 else radius * 0.2
            v_co = center + Vector((rx, ry, rz))
            ring_verts.append(bm_target.verts.new(v_co))
        rings.append(ring_verts)
        
    for i in range(segments):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(len(r1)):
            j_next = (j + 1) % len(r1)
            bm_target.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

def build_eagle_model():
    clear_scene()
    bm_main = bmesh.new()
    
    # 1. TORSO & BREAST
    bm_torso = bmesh.new()
    bmesh.ops.create_uvsphere(bm_torso, u_segments=24, v_segments=16, radius=1.0)
    scale_torso = Matrix.Diagonal((0.26, 0.58, 0.22, 1.0))
    bmesh.ops.transform(bm_torso, matrix=scale_torso)
    merge_bmesh(bm_torso, bm_main, Matrix.Translation((0, 0, 0)))
    bm_torso.free()
    
    # Fluffy chest bulk
    bm_chest = bmesh.new()
    bmesh.ops.create_uvsphere(bm_chest, u_segments=16, v_segments=12, radius=1.0)
    scale_chest = Matrix.Diagonal((0.23, 0.32, 0.20, 1.0))
    trans_chest = Matrix.Translation((0, 0.22, -0.05))
    bmesh.ops.transform(bm_chest, matrix=trans_chest @ scale_chest)
    merge_bmesh(bm_chest, bm_main, Matrix.Identity(4))
    bm_chest.free()
    
    # 2. HEAD & BEAK
    bm_head = bmesh.new()
    bmesh.ops.create_uvsphere(bm_head, u_segments=20, v_segments=14, radius=1.0)
    scale_head = Matrix.Diagonal((0.13, 0.18, 0.14, 1.0))
    trans_head = Matrix.Translation((0, 0.56, 0.06))
    bmesh.ops.transform(bm_head, matrix=trans_head @ scale_head)
    merge_bmesh(bm_head, bm_main, Matrix.Identity(4))
    bm_head.free()
    
    # Brow Ridge
    for side in [-1, 1]:
        bm_brow = bmesh.new()
        bmesh.ops.create_uvsphere(bm_brow, u_segments=8, v_segments=8, radius=0.05)
        trans_brow = Matrix.Translation((side * 0.07, 0.63, 0.12)) @ Matrix.Diagonal((1.2, 2.0, 0.6, 1.0))
        bmesh.ops.transform(bm_brow, matrix=trans_brow)
        merge_bmesh(bm_brow, bm_main, Matrix.Identity(4))
        bm_brow.free()
        
    # Hooked Beak
    bm_beak = bmesh.new()
    beak_verts = [
        bm_beak.verts.new(Vector((0.0, 0.70, 0.10))),
        bm_beak.verts.new(Vector((-0.06, 0.70, 0.04))),
        bm_beak.verts.new(Vector((0.06, 0.70, 0.04))),
        bm_beak.verts.new(Vector((0.0, 0.70, 0.01))),
        bm_beak.verts.new(Vector((0.0, 0.85, 0.03))),
        bm_beak.verts.new(Vector((-0.04, 0.84, 0.01))),
        bm_beak.verts.new(Vector((0.04, 0.84, 0.01))),
        bm_beak.verts.new(Vector((0.0, 0.93, -0.08))) # Hook tip
    ]
    bm_beak.faces.new([beak_verts[0], beak_verts[1], beak_verts[5], beak_verts[4]])
    bm_beak.faces.new([beak_verts[0], beak_verts[4], beak_verts[6], beak_verts[2]])
    bm_beak.faces.new([beak_verts[4], beak_verts[5], beak_verts[7]])
    bm_beak.faces.new([beak_verts[4], beak_verts[7], beak_verts[6]])
    bm_beak.faces.new([beak_verts[1], beak_verts[3], beak_verts[5]])
    bm_beak.faces.new([beak_verts[2], beak_verts[6], beak_verts[3]])
    bm_beak.faces.new([beak_verts[3], beak_verts[7], beak_verts[5]])
    bm_beak.faces.new([beak_verts[3], beak_verts[6], beak_verts[7]])
    bmesh.ops.recalc_face_normals(bm_beak, faces=bm_beak.faces)
    merge_bmesh(bm_beak, bm_main, Matrix.Identity(4))
    bm_beak.free()

    # 3. WINGS (Feathers & Leading Edge Structure)
    for side in [1.0, -1.0]:
        build_wing_arm(bm_main, side=side)
        
        # SECONDARY FEATHERS (Inner wing trailing edge)
        num_secondaries = 14
        for i in range(num_secondaries):
            t = i / float(num_secondaries - 1)
            x_pos = side * (0.22 + t * 0.90)
            y_pos = 0.18 - t * 0.04
            z_pos = 0.02 + t * 0.03
            
            f_length = 0.54 - t * 0.06
            f_width = 0.09
            
            rot_z = math.radians(-100.0 * side - t * 15.0 * side)
            rot_x = math.radians(-4.0)
            rot_y = math.radians(-2.0 * side)
            
            mat_trans = (Matrix.Translation((x_pos, y_pos, z_pos)) @
                         Matrix.Rotation(rot_z, 4, 'Z') @
                         Matrix.Rotation(rot_x, 4, 'X') @
                         Matrix.Rotation(rot_y, 4, 'Y'))
                         
            bm_f = create_feather_bmesh(f_length, f_width, notch_start=0.8, notch_factor=0.8, camber=0.02)
            merge_bmesh(bm_f, bm_main, mat_trans)
            bm_f.free()

            # Upper Secondary Coverts
            mat_cov = (Matrix.Translation((x_pos, y_pos + 0.04, z_pos + 0.012)) @
                       Matrix.Rotation(rot_z, 4, 'Z') @
                       Matrix.Rotation(rot_x, 4, 'X'))
            bm_cov = create_feather_bmesh(f_length * 0.55, f_width * 0.9, notch_start=0.9, notch_factor=1.0)
            merge_bmesh(bm_cov, bm_main, mat_cov)
            bm_cov.free()

            # Underwing Secondary Coverts
            mat_und = (Matrix.Translation((x_pos, y_pos + 0.03, z_pos - 0.012)) @
                       Matrix.Rotation(rot_z, 4, 'Z') @
                       Matrix.Rotation(rot_x + math.radians(3.0), 4, 'X'))
            bm_und = create_feather_bmesh(f_length * 0.50, f_width * 0.85, notch_start=0.9, notch_factor=1.0)
            merge_bmesh(bm_und, bm_main, mat_und)
            bm_und.free()

        # PRIMARY FEATHERS (Outer wing splayed trailing edge & wingtips)
        num_primaries = 10
        for i in range(num_primaries):
            t = i / float(num_primaries - 1)
            x_pos = side * (1.12 + t * 0.88)
            y_pos = 0.14 - t * 0.18
            z_pos = 0.05 + t * 0.05
            
            # P8/P9 longest primaries
            f_length = 0.52 + 0.22 * math.sin(t * math.pi * 0.85)
            f_width = 0.085 - t * 0.015
            
            # Slotting / notch effect prominent on outer primaries (P5 to P10)
            notch_s = 0.55 if i >= 4 else 0.85
            notch_f = 0.35 if i >= 4 else 0.80
            
            # Splay angle spreading outwards for soared eagle silhouette
            sweep_angle = -115.0 - t * 42.0 if side > 0 else 115.0 + t * 42.0
            rot_z = math.radians(sweep_angle)
            rot_x = math.radians(-6.0 + t * 4.0)
            rot_y = math.radians(side * (t * 6.0))
            
            mat_trans = (Matrix.Translation((x_pos, y_pos, z_pos)) @
                         Matrix.Rotation(rot_z, 4, 'Z') @
                         Matrix.Rotation(rot_x, 4, 'X') @
                         Matrix.Rotation(rot_y, 4, 'Y'))
                         
            bm_f = create_feather_bmesh(f_length, f_width, notch_start=notch_s, notch_factor=notch_f, camber=0.03)
            merge_bmesh(bm_f, bm_main, mat_trans)
            bm_f.free()

            # Upper Primary Coverts
            mat_pcov = (Matrix.Translation((x_pos, y_pos + 0.03, z_pos + 0.01)) @
                        Matrix.Rotation(rot_z, 4, 'Z') @
                        Matrix.Rotation(rot_x, 4, 'X'))
            bm_pcov = create_feather_bmesh(f_length * 0.45, f_width * 0.9, notch_start=0.9, notch_factor=1.0)
            merge_bmesh(bm_pcov, bm_main, mat_pcov)
            bm_pcov.free()

    # 4. TAIL FEATHERS (Rectrices Fan)
    num_tail = 12
    for i in range(num_tail):
        t = (i / float(num_tail - 1)) - 0.5 # -0.5 to 0.5
        fan_angle = t * math.radians(56.0) # wide spread tail
        
        x_pos = 0.0
        y_pos = -0.42
        z_pos = 0.01
        
        t_length = 0.66 * (1.0 - 0.12 * (2.0 * t)**2) # Curved fan outline
        t_width = 0.105
        
        mat_tail = (Matrix.Translation((x_pos, y_pos, z_pos)) @
                    Matrix.Rotation(fan_angle, 4, 'Z') @
                    Matrix.Rotation(math.radians(-175.0), 4, 'Z') @
                    Matrix.Rotation(math.radians(-3.0), 4, 'X'))
                    
        bm_tf = create_feather_bmesh(t_length, t_width, notch_start=0.85, notch_factor=0.9, camber=0.015)
        merge_bmesh(bm_tf, bm_main, mat_tail)
        bm_tf.free()

    # Tail Coverts (Top & Bottom base of tail)
    for side_z in [0.02, -0.02]:
        bm_tcov = bmesh.new()
        bmesh.ops.create_uvsphere(bm_tcov, u_segments=12, v_segments=8, radius=1.0)
        scale_tcov = Matrix.Diagonal((0.16, 0.28, 0.05, 1.0))
        trans_tcov = Matrix.Translation((0, -0.46, side_z))
        bmesh.ops.transform(bm_tcov, matrix=trans_tcov @ scale_tcov)
        merge_bmesh(bm_tcov, bm_main, Matrix.Identity(4))
        bm_tcov.free()

    # 5. TUCKED LEGS & TALONS
    for side in [-1, 1]:
        bm_leg = bmesh.new()
        bmesh.ops.create_cone(bm_leg, cap_ends=True, radius1=0.05, radius2=0.02, depth=0.25)
        trans_leg = (Matrix.Translation((side * 0.09, -0.32, -0.08)) @
                     Matrix.Rotation(math.radians(75.0), 4, 'X') @
                     Matrix.Rotation(math.radians(side * 10.0), 4, 'Y'))
        bmesh.ops.transform(bm_leg, matrix=trans_leg)
        merge_bmesh(bm_leg, bm_main, Matrix.Identity(4))
        bm_leg.free()
        
        # Clustered claws/talons
        bm_claw = bmesh.new()
        bmesh.ops.create_uvsphere(bm_claw, u_segments=8, v_segments=6, radius=0.035)
        trans_claw = Matrix.Translation((side * 0.09, -0.45, -0.11))
        bmesh.ops.transform(bm_claw, matrix=trans_claw)
        merge_bmesh(bm_claw, bm_main, Matrix.Identity(4))
        bm_claw.free()

    # Clean up degenerate faces & double vertices
    bmesh.ops.remove_doubles(bm_main, verts=bm_main.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)

    # Convert to Blender Mesh Object
    mesh_data = bpy.data.meshes.new("SoaringEagle_Mesh")
    bm_main.to_mesh(mesh_data)
    bm_main.free()
    
    mesh_obj = bpy.data.objects.new("SoaringEagle", mesh_data)
    bpy.context.collection.objects.link(mesh_obj)
    
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)
    
    # Enable smooth shading
    bpy.ops.object.shade_smooth()

build_eagle_model()
