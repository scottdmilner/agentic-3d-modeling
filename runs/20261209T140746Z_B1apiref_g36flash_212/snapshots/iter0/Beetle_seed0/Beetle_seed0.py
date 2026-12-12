import math
import random
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix, Quaternion

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def set_bm_smooth(bm):
    for f in bm.faces:
        f.smooth = True

def safe_set_socket(inputs, name_candidates, value):
    for name in name_candidates:
        if name in inputs:
            inputs[name].default_value = value
            return True
    return False

# ------------------------------------------------------------------------------
# MATERIALS
# ------------------------------------------------------------------------------

def create_materials():
    # Elytra Material: Burgundy base with vivid magenta-pink & dark crimson swirls + iridescence
    mat_elytra = bpy.data.materials.new(name="Mat_Elytra")
    nodes = mat_elytra.node_tree.nodes
    links = mat_elytra.node_tree.links
    nodes.clear()

    out_node = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    safe_set_socket(bsdf.inputs, ['Roughness'], 0.18)
    safe_set_socket(bsdf.inputs, ['Metallic'], 0.15)
    safe_set_socket(bsdf.inputs, ['Coat Weight', 'Coat'], 0.8)
    safe_set_socket(bsdf.inputs, ['Coat Roughness'], 0.1)

    # Swirling texture graph
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (3.5, 2.5, 3.5)

    noise1 = nodes.new('ShaderNodeTexNoise')
    noise1.inputs['Scale'].default_value = 4.0
    noise1.inputs['Detail'].default_value = 5.0
    noise1.inputs['Distortion'].default_value = 3.0

    voronoi = nodes.new('ShaderNodeTexVoronoi')
    voronoi.feature = 'F1'
    voronoi.inputs['Scale'].default_value = 6.0

    color_ramp = nodes.new('ShaderNodeValToRGB')
    cr_elements = color_ramp.color_ramp.elements
    cr_elements[0].position = 0.0
    cr_elements[0].color = (0.15, 0.02, 0.05, 1.0) # Dark burgundy / brown
    
    e1 = cr_elements.new(0.35)
    e1.color = (0.5, 0.02, 0.12, 1.0) # Dark crimson
    
    e2 = cr_elements.new(0.70)
    e2.color = (0.95, 0.05, 0.55, 1.0) # Vivid Magenta-Pink
    
    e3 = cr_elements.new(1.0)
    e3.color = (0.2, 0.01, 0.08, 1.0) # Deep burgundy accent

    links.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise1.inputs['Vector'])
    noise_out = noise1.outputs['Factor'] if 'Factor' in noise1.outputs else noise1.outputs[0]
    links.new(noise_out, voronoi.inputs['Vector'])
    links.new(voronoi.outputs['Distance'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    # Exoskeleton Material: Dark chitin with subtle gloss
    mat_chitin = bpy.data.materials.new(name="Mat_Chitin")
    nodes_c = mat_chitin.node_tree.nodes
    nodes_c.clear()
    out_c = nodes_c.new('ShaderNodeOutputMaterial')
    bsdf_c = nodes_c.new('ShaderNodeBsdfPrincipled')
    safe_set_socket(bsdf_c.inputs, ['Base Color'], (0.08, 0.03, 0.025, 1.0))
    safe_set_socket(bsdf_c.inputs, ['Roughness'], 0.3)
    safe_set_socket(bsdf_c.inputs, ['Specular IOR Level', 'Specular'], 0.5)
    safe_set_socket(bsdf_c.inputs, ['Coat Weight', 'Coat'], 0.3)
    mat_chitin.node_tree.links.new(bsdf_c.outputs['BSDF'], out_c.inputs['Surface'])

    # Mandibles / Horns Material: Dark reddish-brown glossy finish
    mat_horn = bpy.data.materials.new(name="Mat_Horn")
    nodes_h = mat_horn.node_tree.nodes
    nodes_h.clear()
    out_h = nodes_h.new('ShaderNodeOutputMaterial')
    bsdf_h = nodes_h.new('ShaderNodeBsdfPrincipled')
    safe_set_socket(bsdf_h.inputs, ['Base Color'], (0.18, 0.04, 0.02, 1.0))
    safe_set_socket(bsdf_h.inputs, ['Roughness'], 0.12)
    safe_set_socket(bsdf_h.inputs, ['Coat Weight', 'Coat'], 0.9)
    safe_set_socket(bsdf_h.inputs, ['Coat Roughness'], 0.05)
    mat_horn.node_tree.links.new(bsdf_h.outputs['BSDF'], out_h.inputs['Surface'])

    # Eyes Material: Deep glossy black-maroon
    mat_eye = bpy.data.materials.new(name="Mat_Eye")
    nodes_e = mat_eye.node_tree.nodes
    nodes_e.clear()
    out_e = nodes_e.new('ShaderNodeOutputMaterial')
    bsdf_e = nodes_e.new('ShaderNodeBsdfPrincipled')
    safe_set_socket(bsdf_e.inputs, ['Base Color'], (0.03, 0.01, 0.015, 1.0))
    safe_set_socket(bsdf_e.inputs, ['Roughness'], 0.05)
    mat_eye.node_tree.links.new(bsdf_e.outputs['BSDF'], out_e.inputs['Surface'])

    return mat_elytra, mat_chitin, mat_horn, mat_eye

# ------------------------------------------------------------------------------
# MODELING PROCEDURES
# ------------------------------------------------------------------------------

def build_elytra(mat_elytra, mat_chitin):
    """Builds left and right wing covers with geometric swirling organic relief."""
    bm = bmesh.new()
    
    grid_res_x = 24
    grid_res_y = 48
    
    # Generate left elytron parametric mesh
    verts_grid = []
    for iy in range(grid_res_y):
        v_row = []
        v_ratio = iy / (grid_res_y - 1)
        y = 0.3 - v_ratio * 2.3  # Y from +0.3 down to -2.0
        
        # Width contour (narrow at front, broad in middle, tapered at tail)
        width_factor = math.sin(v_ratio * math.pi * 0.85) ** 0.6 if v_ratio > 0.02 else v_ratio * 10
        max_x = 0.95 * width_factor
        
        for ix in range(grid_res_x):
            u_ratio = ix / (grid_res_x - 1)
            x = u_ratio * max_x
            
            # Dome height profile (convex curvature)
            height_base = 0.45 * (1.0 - (x / (max_x + 1e-4))**2.2) * math.sin(v_ratio * math.pi * 0.9)
            z = 0.15 + height_base
            
            # Geometric organic swirling ridges
            r = math.hypot(x, y + 0.6)
            angle = math.atan2(y + 0.6, x + 0.1)
            swirl_pattern = math.sin(16 * r - 4 * angle) * math.cos(6 * x)
            swirl_relief = swirl_pattern * 0.018 * (1.0 - u_ratio*0.5)
            
            # Taper outer edges smoothly
            if ix == 0:
                z -= 0.02 # Center seam dip
            
            co = Vector((x + 0.01, y, z + swirl_relief))
            bv = bm.verts.new(co)
            v_row.append(bv)
        verts_grid.append(v_row)
        
    bm.verts.ensure_lookup_table()
    
    # Create quad faces
    for iy in range(grid_res_y - 1):
        for ix in range(grid_res_x - 1):
            v1 = verts_grid[iy][ix]
            v2 = verts_grid[iy][ix+1]
            v3 = verts_grid[iy+1][ix+1]
            v4 = verts_grid[iy+1][ix]
            bm.faces.new((v1, v2, v3, v4))
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    set_bm_smooth(bm)
    
    mesh = bpy.data.meshes.new("Elytron_L_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_l = bpy.data.objects.new("Elytron_L", mesh)
    obj_l.data.materials.append(mat_elytra)
    
    # Solidify modifier
    mod_solid = obj_l.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.04
    
    # Subsurf for smooth organic shell curve
    mod_sub = obj_l.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    # Mirror for right elytron
    mod_mirror = obj_l.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True
    mod_mirror.use_bisect_axis[0] = False
    
    return obj_l

def build_pronotum(mat_chitin):
    """Builds the broad pronotum (thorax shield)."""
    bm = bmesh.new()
    
    # Parametric shell for pronotum
    res_x, res_y = 20, 20
    grid = []
    for iy in range(res_y):
        row = []
        v = iy / (res_y - 1)
        y = 0.3 + v * 0.85 # Y from 0.3 to 1.15
        
        # Pronotum flaring width shape
        w = 0.95 * (1.0 - 0.25 * (v - 0.3)**2)
        
        for ix in range(res_x):
            u = ix / (res_x - 1)
            x = (u - 0.5) * 2.0 * w
            
            # Convex shield height profile
            z = 0.22 + 0.28 * (1.0 - (x / (w + 1e-4))**2) * math.sin(v * math.pi)
            # Center subtle crest
            z += 0.02 * math.cos(x * 3.0)
            
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)
        
    for iy in range(res_y - 1):
        for ix in range(res_x - 1):
            bm.faces.new((grid[iy][ix], grid[iy+1][ix], grid[iy+1][ix+1], grid[iy][ix+1]))
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    set_bm_smooth(bm)
    
    mesh = bpy.data.meshes.new("Pronotum_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Pronotum", mesh)
    obj.data.materials.append(mat_chitin)
    
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.05
    
    mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 2
    return obj

def build_head_and_eyes(mat_chitin, mat_eye):
    """Builds head capsule and compound eyes."""
    # Head Base
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.35)
    
    for v in bm.verts:
        v.co.x *= 1.15 # Flatten & broaden
        v.co.y *= 0.85
        v.co.z *= 0.65
        v.co.y += 1.35 # Position forward
        v.co.z += 0.22
        
    set_bm_smooth(bm)
    mesh = bpy.data.meshes.new("Head_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    head_obj = bpy.data.objects.new("Head", mesh)
    head_obj.data.materials.append(mat_chitin)
    
    # Eyes
    for side in [-1, 1]:
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eye, u_segments=16, v_segments=12, radius=0.09)
        for v in bm_eye.verts:
            v.co.x *= 1.2
        set_bm_smooth(bm_eye)
        mesh_eye = bpy.data.meshes.new(f"Eye_{'R' if side>0 else 'L'}_Mesh")
        bm_eye.to_mesh(mesh_eye)
        bm_eye.free()
        
        eye_obj = bpy.data.objects.new(f"Eye_{'R' if side>0 else 'L'}", mesh_eye)
        eye_obj.location = Vector((side * 0.36, 1.32, 0.23))
        eye_obj.rotation_euler = Euler((0, math.radians(side * 20), math.radians(side * 15)))
        eye_obj.data.materials.append(mat_eye)
        eye_obj.parent = head_obj
        
    return head_obj

def build_mandibles(mat_horn):
    """Builds large curved stag-beetle mandibles/horns projecting forward with inner teeth."""
    mandibles = []
    
    for side in [-1, 1]:
        bm = bmesh.new()
        
        steps = 28
        segments = []
        
        for i in range(steps):
            t = i / (steps - 1)
            
            # Curve path sweep
            angle = t * math.pi * 0.55
            forward = math.sin(angle) * 0.85
            outward = math.cos(angle) * 0.4 * (1.0 - t*0.5)
            
            x = side * (0.15 + outward)
            y = 1.55 + forward
            z = 0.20 + math.sin(t * math.pi) * 0.08 - t * 0.05
            
            # Tapered radius
            rad_x = 0.075 * (1.0 - t * 0.85) + 0.008
            rad_z = 0.055 * (1.0 - t * 0.80) + 0.006
            
            circle_verts = []
            num_pts = 10
            for j in range(num_pts):
                phi = j / num_pts * 2 * math.pi
                px = math.cos(phi) * rad_x
                pz = math.sin(phi) * rad_z
                v_co = Vector((x + px, y, z + pz))
                circle_verts.append(bm.verts.new(v_co))
            segments.append(circle_verts)
            
        # Connect segments with faces
        for i in range(steps - 1):
            for j in range(num_pts):
                j_next = (j + 1) % num_pts
                v1 = segments[i][j]
                v2 = segments[i][j_next]
                v3 = segments[i+1][j_next]
                v4 = segments[i+1][j]
                bm.faces.new((v1, v2, v3, v4))
                
        # Fill tip
        bm.faces.new(segments[-1])
        
        # Add 2 sharp inner teeth along mandible arc
        tooth_positions = [0.35, 0.65]
        for t_pos in tooth_positions:
            idx = int(t_pos * (steps - 1))
            base_v = segments[idx][0] # Inner edge vert
            
            # Extrude sharp inner tooth spike
            tooth_dir = Vector((-side * 0.15, -0.05, 0.02))
            t_tip = bm.verts.new(base_v.co + tooth_dir)
            t_v1 = segments[idx][1]
            t_v2 = segments[idx+1][0]
            bm.faces.new((base_v, t_v1, t_tip))
            bm.faces.new((t_v1, t_v2, t_tip))
            bm.faces.new((t_v2, base_v, t_tip))

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        set_bm_smooth(bm)
        
        mesh = bpy.data.meshes.new(f"Mandible_{'R' if side>0 else 'L'}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new(f"Mandible_{'R' if side>0 else 'L'}", mesh)
        obj.data.materials.append(mat_horn)
        
        mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        mod.levels = 2
        mandibles.append(obj)
        
    return mandibles

def build_abdomen_underside(mat_chitin):
    """Builds segmented ventral abdomen underside shell."""
    bm = bmesh.new()
    
    segments = 7
    for i in range(segments):
        t = i / (segments - 1)
        width = 0.75 * math.sin((t * 0.85 + 0.1) * math.pi)
        
        # Segment plate shape
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=16,
            radius1=width,
            radius2=width * 0.9,
            depth=0.22
        )
        
    for v in bm.verts:
        v.co.z *= 0.35
        v.co.z -= 0.12
        v.co.y -= 0.6
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    set_bm_smooth(bm)
    
    mesh = bpy.data.meshes.new("Abdomen_Vent_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Abdomen_Vent", mesh)
    obj.data.materials.append(mat_chitin)
    
    mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 1
    return obj

def build_single_leg(side, leg_type, mat_chitin):
    """Constructs an articulated 3D leg (Coxa, Femur, Tibia with spines, Tarsus with claws)."""
    leg_bm = bmesh.new()
    
    # Joint positions depending on leg type
    if leg_type == 'front':
        hip = Vector((side * 0.35, 1.0, 0.0))
        knee = Vector((side * 0.85, 1.25, 0.25))
        ankle = Vector((side * 1.15, 1.45, -0.35))
        foot_end = Vector((side * 1.35, 1.65, -0.65))
    elif leg_type == 'middle':
        hip = Vector((side * 0.40, 0.3, -0.05))
        knee = Vector((side * 1.05, 0.35, 0.30))
        ankle = Vector((side * 1.35, 0.25, -0.35))
        foot_end = Vector((side * 1.60, 0.15, -0.65))
    else: # hind leg
        hip = Vector((side * 0.40, -0.5, -0.05))
        knee = Vector((side * 1.10, -0.85, 0.25))
        ankle = Vector((side * 1.40, -1.25, -0.35))
        foot_end = Vector((side * 1.70, -1.60, -0.65))
        
    def add_tube(p1, p2, r1, r2, num_sides=8):
        dir_v = p2 - p1
        length = dir_v.length
        if length < 1e-5:
            return
        
        up = Vector((0, 0, 1))
        rot_q = up.rotation_difference(dir_v)
        
        v_list = []
        for step in [0.0, 1.0]:
            r = r1 if step == 0.0 else r2
            pos = p1 + dir_v * step
            ring = []
            for k in range(num_sides):
                angle = k / num_sides * 2 * math.pi
                local_p = Vector((math.cos(angle)*r, math.sin(angle)*r, 0))
                world_p = pos + rot_q @ local_p
                ring.append(leg_bm.verts.new(world_p))
            v_list.append(ring)
            
        for k in range(num_sides):
            kn = (k + 1) % num_sides
            leg_bm.faces.new((v_list[0][k], v_list[0][kn], v_list[1][kn], v_list[1][k]))

    # 1. Femur (Thick base segment)
    add_tube(hip, knee, 0.07, 0.055)
    
    # 2. Tibia (Tapered with lateral spines)
    add_tube(knee, ankle, 0.055, 0.035)
    
    # Tibia Spines
    tibia_dir = (ankle - knee).normalized()
    for s_i in range(3):
        sp_pos = knee + tibia_dir * (0.3 + s_i * 0.25)
        spine_tip = sp_pos + Vector((side * 0.08, 0.02, -0.04))
        leg_bm.faces.new((
            leg_bm.verts.new(sp_pos),
            leg_bm.verts.new(sp_pos + Vector((0, 0, 0.03))),
            leg_bm.verts.new(spine_tip)
        ))
        
    # 3. Tarsus (5 segmented foot joints curving to tip)
    tarsus_pts = [ankle]
    num_tarsus = 5
    for i in range(1, num_tarsus + 1):
        frac = i / num_tarsus
        pt = ankle + (foot_end - ankle) * frac
        # Slight downward arching
        pt.z -= math.sin(frac * math.pi) * 0.06
        tarsus_pts.append(pt)
        
    for i in range(num_tarsus):
        r_t1 = 0.028 * (1.0 - i*0.12)
        r_t2 = 0.024 * (1.0 - (i+1)*0.12)
        add_tube(tarsus_pts[i], tarsus_pts[i+1], r_t1, r_t2, num_sides=6)
        
    # 4. Terminal Claws (Two curved pointed hooks at tip)
    last_pt = tarsus_pts[-1]
    claw_dir = (foot_end - ankle).normalized()
    for claw_angle in [-0.4, 0.4]:
        c_rot = Quaternion(Vector((0, 0, 1)), claw_angle)
        c_tip = last_pt + (c_rot @ claw_dir) * 0.06 + Vector((0, 0, -0.04))
        add_tube(last_pt, c_tip, 0.012, 0.002, num_sides=4)

    bmesh.ops.recalc_face_normals(leg_bm, faces=leg_bm.faces[:])
    set_bm_smooth(leg_bm)
    
    mesh = bpy.data.meshes.new(f"Leg_{leg_type}_{'R' if side>0 else 'L'}_Mesh")
    leg_bm.to_mesh(mesh)
    leg_bm.free()
    
    leg_obj = bpy.data.objects.new(f"Leg_{leg_type}_{'R' if side>0 else 'L'}", mesh)
    leg_obj.data.materials.append(mat_chitin)
    
    mod = leg_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 1
    return leg_obj

def build_antennae(mat_chitin):
    """Builds segmented antennae with fan-like lamellae at the tip."""
    antennae = []
    for side in [-1, 1]:
        bm = bmesh.new()
        
        base_pos = Vector((side * 0.28, 1.45, 0.22))
        curr_pos = base_pos.copy()
        
        # Scape & Pedicel (base joints)
        segments = 10
        for i in range(segments):
            frac = i / segments
            next_pos = curr_pos + Vector((
                side * (0.04 + frac * 0.02),
                0.04 - frac * 0.01,
                0.02 + math.sin(frac * math.pi) * 0.015
            ))
            
            # Segment bead
            bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.018 * (1.0 - frac * 0.4))
            for v in bm.verts[-30:]:
                v.co += curr_pos
                
            curr_pos = next_pos
            
        # Clubbed / Lamellate Tip (3 flattened leaf-like plates)
        for lam in range(3):
            lam_pos = curr_pos + Vector((side * lam * 0.02, lam * 0.02, 0))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                segments=8,
                radius1=0.04,
                radius2=0.005,
                depth=0.08
            )
            for v in bm.verts[-15:]:
                v.co.x *= 0.2 # Flatten
                v.co += lam_pos
                
        set_bm_smooth(bm)
        mesh = bpy.data.meshes.new(f"Antenna_{'R' if side>0 else 'L'}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new(f"Antenna_{'R' if side>0 else 'L'}", mesh)
        obj.data.materials.append(mat_chitin)
        antennae.append(obj)
        
    return antennae

# ------------------------------------------------------------------------------
# MAIN EXECUTION
# ------------------------------------------------------------------------------

def main():
    clear_scene()
    
    # Build procedural shaders
    mat_elytra, mat_chitin, mat_horn, mat_eye = create_materials()
    
    # Collection assembly
    beetle_objects = []
    
    # 1. Elytra (Wing covers)
    elytra_obj = build_elytra(mat_elytra, mat_chitin)
    beetle_objects.append(elytra_obj)
    
    # 2. Pronotum (Thorax)
    pronotum_obj = build_pronotum(mat_chitin)
    beetle_objects.append(pronotum_obj)
    
    # 3. Head & Eyes
    head_obj = build_head_and_eyes(mat_chitin, mat_eye)
    beetle_objects.append(head_obj)
    
    # 4. Mandibles / Horns
    mandibles = build_mandibles(mat_horn)
    beetle_objects.extend(mandibles)
    
    # 5. Ventral Abdomen
    abdomen_obj = build_abdomen_underside(mat_chitin)
    beetle_objects.append(abdomen_obj)
    
    # 6. Six Articulated Legs
    for side in [-1, 1]:
        for l_type in ['front', 'middle', 'hind']:
            leg = build_single_leg(side, l_type, mat_chitin)
            beetle_objects.append(leg)
            
    # 7. Antennae
    antennae = build_antennae(mat_chitin)
    beetle_objects.extend(antennae)
    
    # Link all objects to current scene collection
    main_collection = bpy.context.scene.collection
    for obj in beetle_objects:
        main_collection.objects.link(obj)
        
    # Parent all parts to a central root object for clean scene structure
    root_obj = bpy.data.objects.new("Large_Beetle", None)
    main_collection.objects.link(root_obj)
    
    for obj in beetle_objects:
        if obj.parent is None:
            obj.parent = root_obj
            
    # Center assembly to origin
    root_obj.location = Vector((0, 0, 0))

if __name__ == "__main__":
    main()
