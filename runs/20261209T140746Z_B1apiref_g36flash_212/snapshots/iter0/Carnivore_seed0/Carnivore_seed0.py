import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_icosphere(location=(0, 0, 0), radius=1.0, subdivisions=3, scale=(1, 1, 1), rotation=(0, 0, 0), name="Ico"):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rotation
    return obj

def create_cylinder(location=(0, 0, 0), radius=1.0, depth=2.0, vertices=16, scale=(1, 1, 1), rotation=(0, 0, 0), name="Cyl"):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rotation
    return obj

def create_cone(location=(0, 0, 0), radius1=1.0, radius2=0.0, depth=2.0, vertices=12, scale=(1, 1, 1), rotation=(0, 0, 0), name="Cone"):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2, depth=depth, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rotation
    return obj

def add_claw(location, direction, scale=0.035):
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=scale, radius2=0.002, depth=scale * 3.5, location=location)
    claw = bpy.context.active_object
    rot_quat = Vector((0, 0, 1)).rotation_difference(direction)
    claw.rotation_euler = rot_quat.to_euler()
    return claw

def generate_tiger_quadruped():
    clear_scene()

    parts = []

    # --- Torso & Muscular Spine (Low, crouching tiger posture) ---
    parts.append(create_icosphere(location=(0, 0.35, 0.85), radius=0.45, scale=(1.1, 1.4, 1.25), name="Chest"))
    parts.append(create_icosphere(location=(0, 0.45, 1.05), radius=0.32, scale=(1.1, 1.1, 0.9), name="ScapulaHump"))
    parts.append(create_icosphere(location=(0, -0.10, 0.82), radius=0.40, scale=(1.0, 1.3, 1.1), name="MidBack"))
    parts.append(create_icosphere(location=(0, -0.55, 0.78), radius=0.38, scale=(0.95, 1.2, 1.05), name="Loins"))
    parts.append(create_icosphere(location=(0, -0.90, 0.75), radius=0.38, scale=(1.05, 1.1, 1.0), name="Hips"))

    # --- Neck & Broad Head ---
    parts.append(create_icosphere(location=(0, 0.80, 0.95), radius=0.32, scale=(0.95, 1.2, 0.9), rotation=(math.radians(35), 0, 0), name="NeckBase"))
    parts.append(create_icosphere(location=(0, 1.05, 1.08), radius=0.28, scale=(0.9, 1.1, 0.85), rotation=(math.radians(20), 0, 0), name="NeckUpper"))
    parts.append(create_icosphere(location=(0, 1.35, 1.15), radius=0.30, scale=(1.15, 1.0, 0.95), name="HeadCranium"))
    parts.append(create_icosphere(location=(0, 1.60, 1.04), radius=0.18, scale=(0.95, 1.1, 0.85), name="Muzzle"))
    parts.append(create_icosphere(location=(0, 1.52, 0.94), radius=0.16, scale=(0.9, 1.1, 0.75), name="Jaw"))
    parts.append(create_icosphere(location=(0, 1.58, 1.14), radius=0.10, scale=(0.7, 1.2, 0.5), name="NoseBridge"))
    parts.append(create_icosphere(location=(0, 1.74, 1.08), radius=0.06, scale=(1.1, 0.8, 0.8), name="NoseTip"))

    # Sharp Canine Teeth
    for side in [-1, 1]:
        tooth_top = create_cone(location=(side * 0.07, 1.68, 0.98), radius1=0.018, radius2=0.002, depth=0.08, rotation=(math.radians(170), 0, 0), name=f"CanineTop_{side}")
        tooth_bot = create_cone(location=(side * 0.06, 1.66, 0.94), radius1=0.015, radius2=0.002, depth=0.06, rotation=(math.radians(10), 0, 0), name=f"CanineBot_{side}")
        parts.extend([tooth_top, tooth_bot])

    # Ears (Rounded big cat ears)
    for side in [-1, 1]:
        ear = create_cone(location=(side * 0.24, 1.32, 1.38), radius1=0.10, radius2=0.02, depth=0.22,
                          rotation=(math.radians(-15), math.radians(side * 25), math.radians(side * 20)), name=f"Ear_{side}")
        parts.append(ear)

    # Eyes & Brow Ridges
    for side in [-1, 1]:
        eye = create_icosphere(location=(side * 0.15, 1.52, 1.16), radius=0.045, name=f"Eye_{side}")
        brow = create_icosphere(location=(side * 0.16, 1.48, 1.21), radius=0.08, scale=(0.8, 1.2, 0.5), name=f"Brow_{side}")
        parts.extend([eye, brow])

    # Facial Cheek Ruffs (Tiger sideburn fluff geometry)
    for side in [-1, 1]:
        for i in range(5):
            z_off = 0.90 + i * 0.075
            y_off = 1.26 + i * 0.04
            x_off = side * (0.28 + i * 0.035)
            ruff = create_cone(location=(x_off, y_off, z_off), radius1=0.085, radius2=0.01, depth=0.26,
                               rotation=(math.radians(20), math.radians(side * 52), math.radians(side * 30)), name=f"CheekRuff_{side}_{i}")
            parts.append(ruff)

    # --- Four Thick Legs with Paws & Claws (Crouching Pose) ---
    for side in [-1, 1]:
        # Front Legs
        sh = create_icosphere(location=(side * 0.35, 0.50, 0.90), radius=0.24, scale=(0.7, 1.2, 1.1), name=f"FrontShoulder_{side}")
        arm = create_cylinder(location=(side * 0.34, 0.42, 0.70), radius=0.15, depth=0.35, rotation=(math.radians(25), math.radians(side * 5), 0), name=f"UpperArm_{side}")
        elbow = create_icosphere(location=(side * 0.33, 0.36, 0.54), radius=0.14, name=f"Elbow_{side}")
        forearm = create_cylinder(location=(side * 0.33, 0.42, 0.34), radius=0.13, depth=0.38, rotation=(math.radians(-15), math.radians(side * -5), 0), name=f"Forearm_{side}")
        wrist = create_icosphere(location=(side * 0.33, 0.46, 0.17), radius=0.12, name=f"Wrist_{side}")
        f_paw = create_icosphere(location=(side * 0.33, 0.50, 0.09), radius=0.15, scale=(1.1, 1.35, 0.65), name=f"FrontPaw_{side}")
        parts.extend([sh, arm, elbow, forearm, wrist, f_paw])

        # Front Toes & Extruded Claws
        for t in range(4):
            t_angle = (t - 1.5) * 0.3
            tx = side * 0.33 + math.sin(t_angle) * 0.12
            ty = 0.50 + math.cos(t_angle) * 0.14
            toe = create_icosphere(location=(tx, ty, 0.07), radius=0.05, scale=(0.9, 1.2, 0.8), name=f"FToe_{side}_{t}")
            parts.append(toe)
            claw_dir = Vector((math.sin(t_angle) * 0.4, 0.8, -0.4)).normalized()
            claw = add_claw(location=(tx, ty + 0.04, 0.05), direction=claw_dir, scale=0.035)
            parts.append(claw)

        # Hind Legs (Crouched back legs)
        hip = create_icosphere(location=(side * 0.36, -0.85, 0.75), radius=0.25, scale=(0.85, 1.15, 1.2), name=f"HindHip_{side}")
        thigh = create_cylinder(location=(side * 0.36, -0.68, 0.52), radius=0.18, depth=0.42, rotation=(math.radians(-40), math.radians(side * -5), 0), name=f"Thigh_{side}")
        knee = create_icosphere(location=(side * 0.35, -0.58, 0.36), radius=0.15, name=f"Knee_{side}")
        shin = create_cylinder(location=(side * 0.35, -0.76, 0.26), radius=0.13, depth=0.38, rotation=(math.radians(45), math.radians(side * 5), 0), name=f"Shin_{side}")
        hock = create_icosphere(location=(side * 0.35, -0.88, 0.18), radius=0.12, name=f"Hock_{side}")
        r_foot = create_cylinder(location=(side * 0.34, -0.80, 0.11), radius=0.11, depth=0.20, rotation=(math.radians(-30), 0, 0), name=f"Metatarsal_{side}")
        h_paw = create_icosphere(location=(side * 0.34, -0.74, 0.08), radius=0.15, scale=(1.1, 1.3, 0.6), name=f"HindPaw_{side}")
        parts.extend([hip, thigh, knee, shin, hock, r_foot, h_paw])

        # Hind Toes & Claws
        for t in range(4):
            t_angle = (t - 1.5) * 0.3
            tx = side * 0.34 + math.sin(t_angle) * 0.11
            ty = -0.74 + math.cos(t_angle) * 0.13
            toe = create_icosphere(location=(tx, ty, 0.06), radius=0.048, scale=(0.9, 1.2, 0.8), name=f"HToe_{side}_{t}")
            parts.append(toe)
            claw_dir = Vector((math.sin(t_angle) * 0.4, 0.8, -0.4)).normalized()
            claw = add_claw(location=(tx, ty + 0.04, 0.045), direction=claw_dir, scale=0.032)
            parts.append(claw)

    # --- Curved Tiger Tail ---
    num_tail_seg = 18
    for i in range(num_tail_seg):
        frac = i / (num_tail_seg - 1)
        ty = -1.05 - frac * 0.85
        tz = 0.70 - math.sin(frac * math.pi * 0.85) * 0.38 + (frac ** 2) * 0.22
        tx = math.sin(frac * math.pi) * 0.08
        rad = 0.095 * (1.0 - frac * 0.55)
        tail_seg = create_icosphere(location=(tx, ty, tz), radius=rad, scale=(1.0, 1.1, 1.0), name=f"Tail_{i}")
        parts.append(tail_seg)

    # --- Fluffy Underbelly, Chest, & Flank Fur Tufts ---
    for i in range(16):
        frac = i / 15.0
        y_pos = 0.75 - frac * 1.30
        z_pos = 0.48 + math.sin(frac * math.pi) * 0.12
        tuft_l = create_cone(location=(-0.14, y_pos, z_pos), radius1=0.075, radius2=0.01, depth=0.22,
                             rotation=(math.radians(35), math.radians(-20), math.radians(-15)), name=f"BellyTuft_L_{i}")
        tuft_r = create_cone(location=(0.14, y_pos, z_pos), radius1=0.075, radius2=0.01, depth=0.22,
                             rotation=(math.radians(35), math.radians(20), math.radians(15)), name=f"BellyTuft_R_{i}")
        parts.extend([tuft_l, tuft_r])

    # Neck Fur Crest
    for i in range(8):
        frac = i / 7.0
        y_pos = 0.60 + frac * 0.55
        z_pos = 1.05 + math.sin(frac * math.pi) * 0.15
        crest = create_cone(location=(0, y_pos, z_pos), radius1=0.08, radius2=0.01, depth=0.24,
                            rotation=(math.radians(-30), 0, 0), name=f"NeckCrest_{i}")
        parts.append(crest)

    # --- Join All Mesh Components ---
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()

    tiger_obj = bpy.context.active_object
    tiger_obj.name = "CarnivorousQuadruped_Tiger"

    # --- Organic Voxel Remesh to Fuse Parts Seamlessly ---
    remesh_mod = tiger_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.025
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # --- Shade Smooth ---
    bpy.context.view_layer.objects.active = tiger_obj
    tiger_obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # --- Surface Muscle & Fur Smoothing ---
    smooth_mod = tiger_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    # --- Subsurf Finish ---
    subsurf = tiger_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # --- Fluffy Particle Hair Coat ---
    fur_mod = tiger_obj.modifiers.new(name="DenseFurCoat", type='PARTICLE_SYSTEM')
    psys = fur_mod.particle_system
    ps = psys.settings
    ps.type = 'HAIR'
    ps.count = 8000
    ps.hair_length = 0.04

    return tiger_obj

generate_tiger_quadruped()