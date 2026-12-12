import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

def create_materials():
    # Olive green skin material with scattered dark speckles
    mat_skin = bpy.data.materials.new(name="ChameleonSkin")
    nodes_s = mat_skin.node_tree.nodes
    links_s = mat_skin.node_tree.links
    nodes_s.clear()
    
    out_s = nodes_s.new('ShaderNodeOutputMaterial')
    bsdf_s = nodes_s.new('ShaderNodeBsdfPrincipled')
    
    noise = nodes_s.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 55.0
    noise.inputs['Detail'].default_value = 4.0
    
    ramp = nodes_s.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.44
    ramp.color_ramp.elements[0].color = (0.03, 0.07, 0.02, 1.0)  # Dark speckle
    ramp.color_ramp.elements[1].position = 0.58
    ramp.color_ramp.elements[1].color = (0.13, 0.25, 0.06, 1.0)  # Deep olive green
    
    links_s.new(noise.outputs[0], ramp.inputs['Fac'])
    links_s.new(ramp.outputs['Color'], bsdf_s.inputs['Base Color'])
    bsdf_s.inputs['Roughness'].default_value = 0.52
    links_s.new(bsdf_s.outputs['BSDF'], out_s.inputs['Surface'])
    
    # Eye material (Bright yellow-green with glossy sheen)
    mat_eye = bpy.data.materials.new(name="ChameleonEye")
    nodes_e = mat_eye.node_tree.nodes
    links_e = mat_eye.node_tree.links
    nodes_e.clear()
    
    out_e = nodes_e.new('ShaderNodeOutputMaterial')
    bsdf_e = nodes_e.new('ShaderNodeBsdfPrincipled')
    
    bsdf_e.inputs['Base Color'].default_value = (0.45, 0.65, 0.10, 1.0)
    bsdf_e.inputs['Roughness'].default_value = 0.12
    links_e.new(bsdf_e.outputs['BSDF'], out_e.inputs['Surface'])
    
    return mat_skin, mat_eye

mat_skin, mat_eye = create_materials()

def get_spine_point(u):
    u = max(0.0, min(1.0, u))
    if u < 0.12:  # Head & Casque
        t = u / 0.12
        y = 1.40 - t * 0.50
        x = 0.0
        casque = 0.16 * math.sin(t * math.pi)
        z = 0.22 + t * 0.12 + casque
    elif u < 0.42:  # Main Torso
        t = (u - 0.12) / 0.30
        y = 0.90 - t * 1.65
        x = 0.0
        arch = 0.14 * math.sin(t * math.pi)
        z = 0.34 + arch
    else:  # Tail (Elongated serpentine S-curve in resting pose)
        t = max(0.0, min(1.0, (u - 0.42) / 0.58))
        y = -0.75 - t * 2.65
        x = 0.26 * math.sin(t * math.pi * 2.2) * (1.0 - t * 0.25)
        decay = math.pow(max(0.0, 1.0 - t), 0.85)
        z = max(0.03, 0.28 * decay + 0.03 * math.sin(t * math.pi * 4))
    return Vector((x, y, z))

def get_spine_radii(u):
    u = max(0.0, min(1.0, u))
    if u < 0.04:
        t = u / 0.04
        rx = 0.07 + t * 0.09
        rz_u = 0.07 + t * 0.09
        rz_d = 0.07 + t * 0.09
        crest = 0.0
    elif u < 0.12:
        t = (u - 0.04) / 0.08
        rx = 0.16 + 0.10 * math.sin(t * math.pi)
        rz_u = 0.16 + 0.18 * math.sin(t * math.pi)
        rz_d = 0.16 + 0.06 * math.sin(t * math.pi)
        crest = 0.02 * t
    elif u < 0.42:
        t = (u - 0.12) / 0.30
        rx = 0.25 + 0.13 * math.sin(t * math.pi)  # Compressed torso
        rz_u = 0.24 + 0.16 * math.sin(t * math.pi)
        rz_d = 0.22 + 0.14 * math.sin(t * math.pi)
        crest = 0.04 + 0.025 * math.sin(t * math.pi)
    else:
        t = max(0.0, min(1.0, (u - 0.42) / 0.58))
        fac = math.pow(max(0.0, 1.0 - t), 0.85)
        rx = max(0.015, 0.20 * fac)
        rz_u = max(0.015, 0.20 * fac)
        rz_d = max(0.015, 0.18 * fac)
        crest = max(0.0, 0.025 * fac)
    return rx, rz_u, rz_d, crest

def build_chameleon_body():
    mesh = bpy.data.meshes.new("ChameleonBodyMesh")
    obj = bpy.data.objects.new("ChameleonBody", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    N_u = 96
    N_theta = 24
    
    ring_verts = []
    
    for i in range(N_u):
        u = i / (N_u - 1)
        p_curr = get_spine_point(u)
        p_next = get_spine_point(min(1.0, u + 0.005))
        p_prev = get_spine_point(max(0.0, u - 0.005))
        
        tangent = (p_next - p_prev).normalized()
        if tangent.length < 1e-4:
            tangent = Vector((0, -1, 0))
            
        up = Vector((0, 0, 1))
        side = up.cross(tangent).normalized()
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        norm_z = tangent.cross(side).normalized()
        
        rx, rz_u, rz_d, crest = get_spine_radii(u)
        
        current_ring = []
        for j in range(N_theta):
            theta = 2.0 * math.pi * j / N_theta
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            
            if sin_t > 0:
                pinch = 1.0 - 0.42 * (sin_t ** 3)
                dx = rx * cos_t * pinch
                crest_boost = crest * (sin_t ** 4)
                dz = (rz_u + crest_boost) * sin_t
            else:
                dx = rx * cos_t
                dz = rz_d * sin_t
                if 0.05 <= u <= 0.18 and sin_t < -0.5:
                    gular = 0.07 * math.sin((u - 0.05) / 0.13 * math.pi) * ((-sin_t)**2)
                    dz -= gular
                    
            v_pos = p_curr + side * dx + norm_z * dz
            v = bm.verts.new(v_pos)
            current_ring.append(v)
            
        ring_verts.append(current_ring)
        
    for i in range(N_u - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(N_theta):
            jn = (j + 1) % N_theta
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            
    # Cap snout & tail tip
    snout_v = bm.verts.new(get_spine_point(0.0))
    for j in range(N_theta):
        jn = (j + 1) % N_theta
        bm.faces.new([snout_v, ring_verts[0][jn], ring_verts[0][j]])
        
    tail_v = bm.verts.new(get_spine_point(1.0))
    for j in range(N_theta):
        jn = (j + 1) % N_theta
        bm.faces.new([tail_v, ring_verts[-1][j], ring_verts[-1][jn]])
        
    # Dorsal Scutes / Spinal Ridge Bumps
    j_top = N_theta // 4
    for i in range(4, N_u - 25, 2):
        top_v = ring_verts[i][j_top]
        u = i / (N_u - 1)
        _, _, _, crest = get_spine_radii(u)
        if crest > 0.005:
            scute_h = crest * 0.8 + 0.012
            scute_r = 0.012
            p = top_v.co
            norm = top_v.normal
            if norm.length < 1e-4:
                norm = Vector((0, 0, 1))
            
            up_vec = norm.normalized()
            side_vec = Vector((1, 0, 0)).cross(up_vec).normalized()
            fwd_vec = up_vec.cross(side_vec).normalized()
            
            b1 = bm.verts.new(p + side_vec * scute_r + fwd_vec * scute_r)
            b2 = bm.verts.new(p - side_vec * scute_r + fwd_vec * scute_r)
            b3 = bm.verts.new(p - side_vec * scute_r - fwd_vec * scute_r)
            b4 = bm.verts.new(p + side_vec * scute_r - fwd_vec * scute_r)
            tip = bm.verts.new(p + up_vec * scute_h)
            
            bm.faces.new([b1, b2, tip])
            bm.faces.new([b2, b3, tip])
            bm.faces.new([b3, b4, tip])
            bm.faces.new([b4, b1, tip])

    # Multi-frequency procedural pebbled skin displacement
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for v in bm.verts:
        p = v.co
        n1 = math.sin(38.0 * p.x) * math.cos(38.0 * p.y) * math.sin(38.0 * p.z)
        n2 = math.sin(80.0 * p.x + 1.1) * math.sin(80.0 * p.y - 0.5) * math.cos(80.0 * p.z)
        disp = (0.005 * n1 + 0.003 * n2)
        v.co += v.normal * disp
        
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj.data.materials.append(mat_skin)
    return obj

def build_eye_turret(name, pos, outward_dir):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    dir_n = outward_dir.normalized()
    rot = dir_n.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    
    rings = 10
    segs = 16
    layers = []
    
    for r in range(rings):
        f = r / (rings - 1)
        if f < 0.7:
            rad = 0.11 * math.sin(f / 0.7 * math.pi * 0.5)
            depth = f * 0.08
        else:
            sub = (f - 0.7) / 0.3
            rad = 0.11 * (1.0 - 0.60 * sub)
            depth = 0.08 - 0.015 * sub
            
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            lp = Vector((rad * math.cos(ang), rad * math.sin(ang), depth))
            v = bm.verts.new(pos + rot @ lp)
            ring.append(v)
        layers.append(ring)
        
    for r in range(rings - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new([layers[r][s], layers[r][sn], layers[r+1][sn], layers[r+1][s]])
            
    # Inner Eyeball Pupil Sphere
    pupil_pos = pos + dir_n * 0.065
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.045, matrix=Matrix.Translation(pupil_pos))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for v in bm.verts:
        p = v.co
        n = math.sin(45.0 * p.x) * math.cos(45.0 * p.y) * math.sin(45.0 * p.z)
        v.co += v.normal * (0.003 * n)
        
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj.data.materials.append(mat_eye)
    return obj

def build_leg(name, p0, p1, p2, is_left, is_front):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    def add_tube(pt_a, pt_b, rad_a, rad_b, steps=6, segs=10):
        d_vec = pt_b - pt_a
        length = d_vec.length
        if length < 1e-4:
            return
        d_norm = d_vec.normalized()
        rot = d_norm.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        
        layers = []
        for i in range(steps):
            f = i / (steps - 1)
            pos = pt_a + d_norm * (f * length)
            r = rad_a * (1.0 - f) + rad_b * f
            ring = []
            for j in range(segs):
                ang = 2.0 * math.pi * j / segs
                lp = Vector((r * math.cos(ang), r * math.sin(ang), 0))
                v = bm.verts.new(pos + rot @ lp)
                ring.append(v)
            layers.append(ring)
            
        for i in range(steps - 1):
            for j in range(segs):
                jn = (j + 1) % segs
                bm.faces.new([layers[i][j], layers[i][jn], layers[i+1][jn], layers[i+1][j]])

    add_tube(p0, p1, rad_a=0.09, rad_b=0.065, steps=6, segs=10)
    add_tube(p1, p2, rad_a=0.065, rad_b=0.045, steps=6, segs=10)
    
    sign_x = 1.0 if is_left else -1.0
    
    if is_front:
        angles_grp1 = [math.radians(20), math.radians(45), math.radians(70)]
        angles_grp2 = [math.radians(-30), math.radians(-65)]
    else:
        angles_grp1 = [math.radians(15), math.radians(50)]
        angles_grp2 = [math.radians(-20), math.radians(-55), math.radians(-85)]
        
    for ang in (angles_grp1 + angles_grp2):
        t_dir = Vector((math.cos(ang) * sign_x, math.sin(ang), -0.12)).normalized()
        t_len = 0.10
        
        tp0 = p2
        tp1 = p2 + t_dir * (t_len * 0.6)
        tp2 = tp1 + (t_dir + Vector((0, 0, -0.25))).normalized() * (t_len * 0.4)
        
        add_tube(tp0, tp1, rad_a=0.030, rad_b=0.020, steps=4, segs=8)
        add_tube(tp1, tp2, rad_a=0.020, rad_b=0.010, steps=4, segs=8)
        
        claw_tip = tp2 + (tp2 - tp1).normalized() * 0.02
        add_tube(tp2, claw_tip, rad_a=0.010, rad_b=0.002, steps=3, segs=6)
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for v in bm.verts:
        p = v.co
        n = math.sin(40.0 * p.x) * math.cos(40.0 * p.y)
        v.co += v.normal * (0.003 * n)
        
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj.data.materials.append(mat_skin)
    return obj

# Construct all body parts
body = build_chameleon_body()

eye_l = build_eye_turret("Eye_L", Vector((0.24, 1.15, 0.38)), Vector((0.85, 0.25, 0.15)))
eye_r = build_eye_turret("Eye_R", Vector((-0.24, 1.15, 0.38)), Vector((-0.85, 0.25, 0.15)))

leg_fl = build_leg("Leg_FL", Vector((0.24, 0.50, 0.26)), Vector((0.55, 0.42, 0.18)), Vector((0.68, 0.56, 0.04)), is_left=True, is_front=True)
leg_fr = build_leg("Leg_FR", Vector((-0.24, 0.50, 0.26)), Vector((-0.55, 0.42, 0.18)), Vector((-0.68, 0.56, 0.04)), is_left=False, is_front=True)

leg_bl = build_leg("Leg_BL", Vector((0.22, -0.60, 0.23)), Vector((0.52, -0.78, 0.16)), Vector((0.65, -0.65, 0.04)), is_left=True, is_front=False)
leg_br = build_leg("Leg_BR", Vector((-0.22, -0.60, 0.23)), Vector((-0.52, -0.78, 0.16)), Vector((-0.65, -0.65, 0.04)), is_left=False, is_front=False)

# Join all components into one cohesive object
parts = [body, eye_l, eye_r, leg_fl, leg_fr, leg_bl, leg_br]

bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = body
bpy.ops.object.join()

chameleon = bpy.context.active_object
chameleon.name = "Chameleon"

# Add Subdivision Surface Modifier for organic smoothing
mod_sub = chameleon.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2

# Apply smooth shading
bpy.ops.object.shade_smooth()
