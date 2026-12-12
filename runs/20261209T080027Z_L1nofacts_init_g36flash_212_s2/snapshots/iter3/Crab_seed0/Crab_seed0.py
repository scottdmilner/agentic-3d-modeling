import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def build_tapered_segment(bm, p0, p1, r0, r1, sides=14, scale_x=1.0, scale_z=1.0):
    """Creates a tapered cylinder segment from p0 to p1 with radii r0 and r1."""
    vec = p1 - p0
    length = vec.length
    if length < 1e-6:
        return
    dir_vec = vec.normalized()
    
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=sides,
        radius1=r0,
        radius2=r1,
        depth=length
    )
    verts = res['verts']
    
    # Position cone so base is at local origin (0,0,0) and tip at (0,0,length)
    for v in verts:
        v.co.z += length / 2.0
        v.co.x *= scale_x
        v.co.y *= scale_z

    # Rotate local Z axis (0,0,1) to match dir_vec
    z_axis = Vector((0, 0, 1))
    rot_quat = z_axis.rotation_difference(dir_vec)
    rot_mat = rot_quat.to_matrix().to_4x4()
    
    trans_mat = Matrix.Translation(p0)
    transform = trans_mat @ rot_mat
    
    for v in verts:
        v.co = transform @ v.co

def add_joint_sphere(bm, pos, radius):
    """Adds an organic joint sphere at a given position."""
    res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=radius)
    bmesh.ops.translate(bm, vec=pos, verts=res['verts'])

def add_finger_teeth(bm, p_start, p_end, num_teeth, tooth_dir, r_base=0.020):
    """Adds teeth along the inner edge of a claw finger."""
    for i in range(num_teeth):
        t = (i + 0.5) / num_teeth
        pos = p_start.lerp(p_end, t)
        tooth_pos = pos + tooth_dir * (r_base * 0.4)
        r_curr = r_base * (1.0 - t * 0.35)
        res = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=r_curr)
        bmesh.ops.translate(bm, vec=tooth_pos, verts=res['verts'])

def build_carapace(bm):
    """Generates a wide, rounded shore crab shell with anterolateral teeth, eye orbits, and dorsal grooves."""
    sphere_res = bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=48, radius=1.0)
    
    for v in sphere_res['verts']:
        x0, y0, z0 = v.co.x, v.co.y, v.co.z
        
        # Wide, low-profile proportions typical of shore crabs
        x = x0 * 1.35
        y = y0 * 1.05
        z = z0 * 0.38 if z0 >= 0 else z0 * 0.22
        
        # Rear taper (posterior carapace)
        if y < 0:
            t_rear = -y / 1.05
            x *= (1.0 - 0.22 * (t_rear ** 1.3))
            
        # Front taper (anterior carapace)
        if y > 0.5:
            t_front = (y - 0.5) / 0.55
            x *= (1.0 - 0.16 * t_front)
            
        r_xy = math.sqrt((x / 1.35)**2 + (y / 1.05)**2)
        angle = math.atan2(y, abs(x))
        
        # 5 distinct anterolateral serrated teeth on each side rim
        if 0.10 < angle < 1.25 and r_xy > 0.62:
            t_norm = (angle - 0.10) / (1.25 - 0.10)
            tooth_wave = math.sin(t_norm * 5.0 * math.pi * 2.0 - 0.5)
            if tooth_wave > 0:
                tooth_mag = (tooth_wave ** 0.7) * 0.11 * (r_xy ** 2)
                x += math.copysign(tooth_mag * math.cos(angle), x)
                y += tooth_mag * math.sin(angle)
                z += tooth_mag * 0.20
                
        # Dorsal surface regional bumps & cervical H-groove
        if z0 > 0:
            g_bump = math.exp(-((y - 0.20)**2)/0.08 - (x**2)/0.25) * 0.07
            c_bump = math.exp(-((y + 0.30)**2)/0.10 - (x**2)/0.20) * 0.05
            h_groove = math.exp(-((y - 0.02)**2)/0.04 - ((abs(x) - 0.35)**2)/0.08) * 0.06
            z += g_bump + c_bump - h_groove
            
        # Eye orbit socket cutouts at front margin
        for side in [-1.0, 1.0]:
            ox, oy = side * 0.38, 0.82
            dist_orb = math.sqrt((x - ox)**2 + (y - oy)**2)
            if dist_orb < 0.22 and z > -0.10:
                depth = (0.22 - dist_orb) / 0.22
                y -= depth * 0.12
                z -= depth * 0.10
                
        # Frontal rostrum between eye sockets
        if abs(x) < 0.22 and y > 0.75:
            ros_wave = math.cos((x / 0.22) * math.pi * 1.5) * 0.05
            y += max(0.0, ros_wave)
            
        # Sternum bottom indentation underneath
        if z0 < 0 and abs(x) < 0.55 and y < 0.30:
            z -= 0.03 * (1.0 - abs(x) / 0.55)
            
        v.co = Vector((x, y, z))

def build_eyestalks(bm):
    """Builds two front eye stalks with dark corneal bulbs."""
    for side in [-1.0, 1.0]:
        p_base = Vector((side * 0.34, 0.80, 0.04))
        p_tip = Vector((side * 0.42, 0.98, 0.16))
        
        # Stalk
        build_tapered_segment(bm, p_base, p_tip, r0=0.035, r1=0.045, sides=12)
        
        # Eye cornea bulb
        res = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.055)
        bmesh.ops.translate(bm, vec=p_tip, verts=res['verts'])

def build_cheliped(bm, is_right, is_dominant):
    """Builds a large forward-facing cheliped (claw) with open pincers and crushing teeth."""
    side = 1.0 if is_right else -1.0
    scale = 1.35 if is_dominant else 0.85
    
    # --- 1. MERUS (Arm) ---
    p_base = Vector((side * 0.45, 0.55, -0.12))
    p_elbow = Vector((side * (0.75 + (0.12 if is_dominant else 0.0)), 0.85, -0.02))
    r_m0 = 0.09 * scale
    r_m1 = 0.11 * scale
    build_tapered_segment(bm, p_base, p_elbow, r0=r_m0, r1=r_m1, sides=14)
    add_joint_sphere(bm, p_elbow, r_m1 * 1.05)

    # --- 2. CARPUS (Wrist) ---
    p_wrist = Vector((side * (0.72 + (0.12 if is_dominant else 0.0)), 1.25, 0.08))
    r_c0 = 0.11 * scale
    r_c1 = 0.13 * scale
    build_tapered_segment(bm, p_elbow, p_wrist, r0=r_c0, r1=r_c1, sides=14)
    add_joint_sphere(bm, p_wrist, r_c1 * 1.1)

    # --- 3. PROPODUS (Palm Body) ---
    p_palm_center = Vector((side * (0.75 + (0.12 if is_dominant else 0.0)), 1.62, 0.10))
    r_palm = 0.25 * scale
    res_p = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=18, radius=r_palm)
    
    # Shape the palm into a thick, elongated crustacean claw shell
    for v in res_p['verts']:
        v.co.x *= 0.82
        v.co.y *= 1.35
        v.co.z *= 0.95
        bmesh.ops.translate(bm, vec=p_palm_center, verts=[v])

    # Spine ridges on outer upper palm edge
    spine_pos = p_palm_center + Vector((side * 0.15 * scale, 0.10 * scale, 0.20 * scale))
    res_s = bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.04*scale, radius2=0.005, depth=0.10*scale)
    bmesh.ops.translate(bm, vec=spine_pos, verts=res_s['verts'])

    # --- 4. FIXED LOWER FINGER (Propodus Extension) ---
    f_root = Vector((side * (0.70 + (0.12 if is_dominant else 0.0)), 1.92, 0.04))
    f_mid  = Vector((side * (0.62 + (0.10 if is_dominant else 0.0)), 2.25, -0.04))
    f_tip  = Vector((side * (0.48 + (0.08 if is_dominant else 0.0)), 2.58, -0.12))
    
    r_f0, r_f1, r_f2 = 0.09 * scale, 0.06 * scale, 0.02 * scale
    build_tapered_segment(bm, f_root, f_mid, r0=r_f0, r1=r_f1, sides=12)
    add_joint_sphere(bm, f_mid, r_f1 * 1.05)
    build_tapered_segment(bm, f_mid, f_tip, r0=r_f1, r1=r_f2, sides=12)

    # Teeth on lower finger facing UP (+Z)
    tooth_dir_lower = Vector((0, 0, 1))
    add_finger_teeth(bm, f_root, f_tip, num_teeth=6 if is_dominant else 5, tooth_dir=tooth_dir_lower, r_base=0.024*scale)

    # --- 5. MOVABLE UPPER FINGER (Dactylus - Wide Open Pincer) ---
    d_root = Vector((side * (0.70 + (0.12 if is_dominant else 0.0)), 1.92, 0.22 * scale))
    d_mid  = Vector((side * (0.64 + (0.10 if is_dominant else 0.0)), 2.25, 0.28 * scale))  # Arches high open!
    d_tip  = Vector((side * (0.50 + (0.08 if is_dominant else 0.0)), 2.55, 0.10 * scale))  # Open gap above lower tip!
    
    r_d0, r_d1, r_d2 = 0.085 * scale, 0.055 * scale, 0.018 * scale
    build_tapered_segment(bm, d_root, d_mid, r0=r_d0, r1=r_d1, sides=12)
    add_joint_sphere(bm, d_mid, r_d1 * 1.05)
    build_tapered_segment(bm, d_mid, d_tip, r0=r_d1, r1=r_d2, sides=12)

    # Teeth on upper finger facing DOWN (-Z)
    tooth_dir_upper = Vector((0, 0, -1))
    add_finger_teeth(bm, d_root, d_tip, num_teeth=6 if is_dominant else 5, tooth_dir=tooth_dir_upper, r_base=0.022*scale)

def build_walking_leg(bm, leg_idx, is_right):
    """Builds a jointed walking leg attaching to the underside/sides of carapace and arching laterally down."""
    side = 1.0 if is_right else -1.0
    
    # 4 distinct walking legs on each side arranged front-to-back
    base_y = [0.42, 0.14, -0.16, -0.46][leg_idx]
    base_x = [0.62, 0.72, 0.70, 0.58][leg_idx]
    
    knee_x = [1.35, 1.55, 1.50, 1.22][leg_idx]
    knee_y = [0.58, 0.18, -0.24, -0.66][leg_idx]
    knee_z = [0.22, 0.24, 0.22, 0.18][leg_idx]
    
    joint2_x = [1.75, 1.98, 1.92, 1.58][leg_idx]
    joint2_y = [0.62, 0.18, -0.30, -0.80][leg_idx]
    
    tip_x = [1.95, 2.22, 2.15, 1.78][leg_idx]
    tip_y = [0.65, 0.15, -0.35, -0.92][leg_idx]
    
    # Control points in world space
    p0 = Vector((side * base_x, base_y, -0.12))          # Base on carapace underside
    p1 = Vector((side * knee_x, knee_y, knee_z))          # High knee joint arching up & out
    p2 = Vector((side * joint2_x, joint2_y, -0.20))       # Mid-leg joint sloping down
    p3 = Vector((side * tip_x, tip_y, -0.58))             # Sharp claw tip touching ground
    
    # Segment 1: Merus (p0 -> p1)
    r0, r1 = 0.075, 0.060
    build_tapered_segment(bm, p0, p1, r0=r0, r1=r1, sides=12, scale_x=0.7)
    add_joint_sphere(bm, p1, r1 * 1.1)

    # Segment 2: Carpus / Propodus (p1 -> p2)
    r2 = 0.045
    build_tapered_segment(bm, p1, p2, r0=r1, r1=r2, sides=12, scale_x=0.7)
    add_joint_sphere(bm, p2, r2 * 1.1)

    # Segment 3: Dactylus / Curved claw tip (p2 -> p3)
    p2_mid = p2 * 0.5 + p3 * 0.5 + Vector((0, 0, 0.04))  # Slight upward arch before curving down
    r3 = 0.012
    build_tapered_segment(bm, p2, p2_mid, r0=r2, r1=r2*0.6, sides=10, scale_x=0.7)
    build_tapered_segment(bm, p2_mid, p3, r0=r2*0.6, r1=r3, sides=10, scale_x=0.7)

def main():
    clear_scene()
    
    bm = bmesh.new()
    
    # 1. Wide rounded shore crab carapace (shell)
    build_carapace(bm)
    
    # 2. Eyestalks at front orbits
    build_eyestalks(bm)
    
    # 3. Two large forward-facing chelipeds (Dominant right claw & minor left claw)
    build_cheliped(bm, is_right=True, is_dominant=True)
    build_cheliped(bm, is_right=False, is_dominant=False)
    
    # 4. 4 Pairs of jointed walking legs extending laterally outward and down
    for leg_idx in range(4):
        build_walking_leg(bm, leg_idx, is_right=True)
        build_walking_leg(bm, leg_idx, is_right=False)

    # Create unified Mesh object
    mesh = bpy.data.meshes.new("Shore_Crab_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    crab_obj = bpy.data.objects.new("Shore_Crab", mesh)
    bpy.context.collection.objects.link(crab_obj)
    bpy.context.view_layer.objects.active = crab_obj
    crab_obj.select_set(True)
    
    # Smooth shading across all faces
    for poly in crab_obj.data.polygons:
        poly.use_smooth = True
        
    # Apply Subdivision Surface modifier for clean organic crustacean surface
    subsurf = crab_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

if __name__ == "__main__":
    main()
