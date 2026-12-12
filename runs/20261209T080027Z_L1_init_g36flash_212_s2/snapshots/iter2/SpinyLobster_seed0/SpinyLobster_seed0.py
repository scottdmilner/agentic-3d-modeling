import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    """Clear all existing mesh, light, and camera objects from the scene."""
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(confirm=False)

def create_shell_material():
    """Create a warm orange-red crustacean shell material."""
    mat = bpy.data.materials.new(name="SpinyLobsterShell")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.20, 0.04, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.25
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.7
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.7
            
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.15
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.35, 0.05, 1.0)
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = 0.15

    return mat

def create_cream_material():
    """Create a lighter cream/yellow material for tail fringes and joints."""
    mat = bpy.data.materials.new(name="LobsterCream")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.75, 0.45, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.35
    return mat

def create_eye_material():
    """Create glossy dark eye material."""
    mat = bpy.data.materials.new(name="LobsterEye")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.01, 0.01, 0.02, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.05
    return mat

def apply_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def build_carapace(shell_mat):
    """Build compact cephalothorax with strong supraorbital horns and embedded spines."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    subdiv = 16
    length_segments = 14
    carapace_len = 0.16
    
    verts_grid = []
    for j in range(length_segments + 1):
        v_row = []
        v_factor = j / length_segments
        y = (0.5 - v_factor) * carapace_len
        
        rad_x = 0.052 * math.sin(math.pi * (v_factor * 0.82 + 0.18))
        rad_z = 0.042 * math.sin(math.pi * (v_factor * 0.82 + 0.18))
        z_offset = 0.012 * (1.0 - v_factor)
        
        for i in range(subdiv):
            angle = i * (2.0 * math.pi / subdiv)
            x = rad_x * math.cos(angle)
            z = rad_z * math.sin(angle) + z_offset
            
            # Flatten bottom slightly
            if z < z_offset:
                z = z_offset + (z - z_offset) * 0.65
                
            v = bm.verts.new((x, y, z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for j in range(length_segments):
        for i in range(subdiv):
            ni = (i + 1) % subdiv
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][ni]
            v3 = verts_grid[j+1][ni]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    apply_material(obj, shell_mat)

    # 1. Prominent Supraorbital Horns (Front Rostral Spines)
    for side in [-1, 1]:
        horn_mesh = bpy.data.meshes.new(f"FrontHorn_{side}")
        horn_obj = bpy.data.objects.new(f"FrontHorn_{side}", horn_mesh)
        bpy.context.collection.objects.link(horn_obj)
        
        hbm = bmesh.new()
        bmesh.ops.create_cone(
            hbm,
            cap_ends=True,
            segments=10,
            radius1=0.007,
            radius2=0.001,
            depth=0.035
        )
        hbm.to_mesh(horn_mesh)
        hbm.free()
        
        horn_obj.location = (side * 0.022, 0.068, 0.038)
        horn_obj.rotation_euler = (math.radians(-35), side * math.radians(-20), side * math.radians(-10))
        horn_obj.parent = obj
        apply_material(horn_obj, shell_mat)

    # 2. Carapace Spines (Embedded deeply into surface to eliminate floating geometry)
    spine_params = [
        # (x, y, z, rot_x, rot_y, rad, depth)
        (0.016, 0.065, 0.032, -0.4, 0.2, 0.0035, 0.014),
        (0.026, 0.045, 0.035, -0.3, 0.3, 0.0035, 0.014),
        (0.015, 0.030, 0.044, -0.2, 0.1, 0.003, 0.012),
        (0.030, 0.010, 0.042, -0.2, 0.4, 0.003, 0.012),
        (0.018, -0.015, 0.046, -0.1, 0.1, 0.003, 0.012),
        (0.032, -0.035, 0.042, -0.1, 0.4, 0.003, 0.012),
        (0.022, -0.055, 0.038, 0.0, 0.2, 0.003, 0.012),
        (0.046, 0.025, 0.015, -0.1, 0.6, 0.003, 0.012),
        (0.048, -0.010, 0.015, 0.0, 0.6, 0.003, 0.012),
        (0.045, -0.040, 0.015, 0.1, 0.6, 0.003, 0.012),
    ]
    
    for px, py, pz, rx, ry, r_val, d_val in spine_params:
        for side in [-1, 1]:
            s_mesh = bpy.data.meshes.new("C_Spine")
            s_obj = bpy.data.objects.new("C_Spine", s_mesh)
            bpy.context.collection.objects.link(s_obj)
            
            sbm = bmesh.new()
            bmesh.ops.create_cone(sbm, cap_ends=True, segments=6, radius1=r_val, radius2=0.0, depth=d_val)
            sbm.to_mesh(s_mesh)
            sbm.free()
            
            s_obj.location = (side * px, py, pz)
            s_obj.rotation_euler = (rx, side * ry, 0.0)
            s_obj.parent = obj
            apply_material(s_obj, shell_mat)
            
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return obj

def build_abdomen(shell_mat):
    """Build segmented abdomen with overlapping terga and sharp lateral pleura."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.075
    segment_len = 0.032
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        width = 0.050 * (1.0 - t * 0.35)
        height = 0.036 * (1.0 - t * 0.35)
        y_pos = start_y - seg_i * (segment_len * 0.76)
        z_pos = -0.002 - (seg_i ** 1.35) * 0.0035
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        subdiv = 20
        length_sub = 5
        
        verts_grid = []
        for j in range(length_sub + 1):
            v_row = []
            fy = j / length_sub
            curr_y = (0.5 - fy) * segment_len
            
            for i in range(subdiv):
                angle = i * (2.0 * math.pi / subdiv)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)
                
                x = width * cos_a
                z = height * sin_a
                
                # Anatomical lateral pleura (pointed side flaps projecting down and back)
                if sin_a < 0:
                    pleura_factor = (abs(cos_a) ** 1.5) * (1.0 - sin_a)
                    z -= 0.016 * pleura_factor
                    x += (0.006 if cos_a > 0 else -0.006) * pleura_factor
                    curr_y_offset = -0.006 * pleura_factor * (fy)
                else:
                    curr_y_offset = 0.0
                
                v = bm.verts.new((x, curr_y + curr_y_offset, z))
                v_row.append(v)
            verts_grid.append(v_row)
            
        for j in range(length_sub):
            for i in range(subdiv):
                ni = (i + 1) % subdiv
                v1 = verts_grid[j][i]
                v2 = verts_grid[j][ni]
                v3 = verts_grid[j+1][ni]
                v4 = verts_grid[j+1][i]
                bm.faces.new((v1, v2, v3, v4))
                
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (0, y_pos, z_pos)
        obj.rotation_euler = (-0.07 * seg_i, 0, 0)
        apply_material(obj, shell_mat)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2
        
        abdomen_group.append(obj)
        
    return abdomen_group

def build_tail_fan(last_seg_obj, shell_mat, cream_mat):
    """Build flat, fan-shaped tail ( central telson + paired inner/outer uropods )."""
    tail_objs = []
    
    # Base reference from last abdominal segment
    base_y = -0.210
    base_z = -0.030
    
    # 1. Central Telson Paddle
    telson_mesh = bpy.data.meshes.new("TelsonMesh")
    telson_obj = bpy.data.objects.new("Telson", telson_mesh)
    bpy.context.collection.objects.link(telson_obj)
    
    bm = bmesh.new()
    telson_sub_y = 8
    telson_sub_x = 6
    t_len = 0.055
    
    grid = []
    for j in range(telson_sub_y + 1):
        fy = j / telson_sub_y
        y = -fy * t_len
        w = 0.012 + 0.022 * math.sin(fy * math.pi * 0.85)
        thick = 0.003 * (1.0 - fy * 0.5)
        
        row = []
        for i in range(telson_sub_x + 1):
            fx = (i / telson_sub_x) * 2.0 - 1.0
            x = fx * w
            z = -abs(fx) * 0.001
            v_top = bm.verts.new((x, y, z + thick * 0.5))
            v_bot = bm.verts.new((x, y, z - thick * 0.5))
            row.append((v_top, v_bot))
        grid.append(row)
        
    for j in range(telson_sub_y):
        for i in range(telson_sub_x):
            top1, bot1 = grid[j][i]
            top2, bot2 = grid[j][i+1]
            top3, bot3 = grid[j+1][i+1]
            top4, bot4 = grid[j+1][i]
            
            bm.faces.new((top1, top2, top3, top4))
            bm.faces.new((bot4, bot3, bot2, bot1))
            
    # Cap side edges
    for j in range(telson_sub_y):
        # Left edge
        t1, b1 = grid[j][0]
        t2, b2 = grid[j+1][0]
        bm.faces.new((t1, b1, b2, t2))
        # Right edge
        t1, b1 = grid[j][-1]
        t2, b2 = grid[j+1][-1]
        bm.faces.new((t2, b2, b1, t1))
        
    bm.to_mesh(telson_mesh)
    bm.free()
    
    telson_obj.location = (0, base_y, base_z)
    telson_obj.rotation_euler = (math.radians(12), 0, 0)
    apply_material(telson_obj, shell_mat)
    tail_objs.append(telson_obj)
    
    # 2. Uropods (Inner Endopod & Outer Exopod)
    for side in [-1, 1]:
        for inner_outer, spread_angle, len_mult in [(1, 0.28, 1.0), (2, 0.55, 1.05)]:
            u_mesh = bpy.data.meshes.new(f"Uropod_{side}_{inner_outer}")
            u_obj = bpy.data.objects.new(f"Uropod_{side}_{inner_outer}", u_mesh)
            bpy.context.collection.objects.link(u_obj)
            
            ubm = bmesh.new()
            u_len = 0.052 * len_mult
            u_grid = []
            
            for j in range(8):
                fy = j / 7.0
                y = -fy * u_len
                w = 0.010 + 0.018 * math.sin(fy * math.pi * 0.9)
                thick = 0.0025 * (1.0 - fy * 0.4)
                
                row = []
                for i in range(5):
                    fx = (i / 4.0) * 2.0 - 1.0
                    x = fx * w
                    z = 0.0
                    vt = ubm.verts.new((x, y, z + thick * 0.5))
                    vb = ubm.verts.new((x, y, z - thick * 0.5))
                    row.append((vt, vb))
                u_grid.append(row)
                
            for j in range(7):
                for i in range(4):
                    t1, b1 = u_grid[j][i]
                    t2, b2 = u_grid[j][i+1]
                    t3, b3 = u_grid[j+1][i+1]
                    t4, b4 = u_grid[j+1][i]
                    ubm.faces.new((t1, t2, t3, t4))
                    ubm.faces.new((b4, b3, b2, b1))
                    
            ubm.to_mesh(u_mesh)
            ubm.free()
            
            u_obj.location = (side * 0.012, base_y - 0.004, base_z - 0.002)
            u_obj.rotation_euler = (math.radians(10), 0, side * spread_angle)
            apply_material(u_obj, cream_mat if inner_outer == 2 else shell_mat)
            tail_objs.append(u_obj)
            
    return tail_objs

def build_long_antenna(side, shell_mat, cream_mat):
    """Build massive, stout, upward-curving main antenna (peduncle + flagellum)."""
    objs = []
    
    # Peduncle base segments (3 robust spiny segments)
    p_base_pos = Vector((side * 0.026, 0.070, 0.022))
    
    p1_mesh = bpy.data.meshes.new(f"Peduncle1_{side}")
    p1_obj = bpy.data.objects.new(f"Peduncle1_{side}", p1_mesh)
    bpy.context.collection.objects.link(p1_obj)
    
    bm1 = bmesh.new()
    bmesh.ops.create_cone(bm1, cap_ends=True, segments=10, radius1=0.011, radius2=0.009, depth=0.025)
    bm1.to_mesh(p1_mesh)
    bm1.free()
    
    p1_obj.location = p_base_pos
    p1_obj.rotation_euler = (math.radians(-25), side * math.radians(-20), side * math.radians(-10))
    apply_material(p1_obj, shell_mat)
    objs.append(p1_obj)
    
    # Antenna flagellum (bezier curve converted to mesh)
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.0075
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new('BEZIER')
    
    points = [
        ((side * 0.035, 0.085, 0.030), (side * 0.030, 0.075, 0.022), (side * 0.045, 0.120, 0.045)),
        ((side * 0.065, 0.160, 0.085), (side * 0.052, 0.135, 0.060), (side * 0.085, 0.185, 0.130)),
        ((side * 0.115, 0.160, 0.220), (side * 0.095, 0.180, 0.170), (side * 0.135, 0.130, 0.290)),
        ((side * 0.150, 0.010, 0.390), (side * 0.148, 0.070, 0.330), (side * 0.150, -0.070, 0.450)),
        ((side * 0.160, -0.220, 0.500), (side * 0.158, -0.140, 0.480), (side * 0.160, -0.300, 0.510))
    ]
    
    spline.bezier_points.add(len(points) - 1)
    for i, (pt, lh, rh) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = lh
        bp.handle_right = rh
        bp.radius = 1.0 - (i / len(points)) * 0.82

    curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    apply_material(curve_obj, shell_mat)

    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    curve_obj.select_set(False)

    objs.append(curve_obj)
    return objs

def build_antennules(shell_mat):
    """Build smaller inner bifurcated antennules."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.0022
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.010, 0.078, 0.015),
            (side * 0.014, 0.115, 0.018),
            (side * 0.020, 0.155, 0.010)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = (pt[0] - side*0.002, pt[1] - 0.01, pt[2])
            bp.handle_right = (pt[0] + side*0.002, pt[1] + 0.01, pt[2])
            bp.radius = 1.0 - i * 0.35

        aobj = bpy.data.objects.new(f"Antennule_{side}", curve_data)
        bpy.context.collection.objects.link(aobj)
        apply_material(aobj, shell_mat)
        
        bpy.context.view_layer.objects.active = aobj
        aobj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        aobj.select_set(False)
        
        objs.append(aobj)
    return objs

def build_eyes(eye_mat, shell_mat):
    """Build stalked dark eyes anchored inside the carapace."""
    eye_objs = []
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.0035,
            depth=0.016,
            location=(side * 0.020, 0.066, 0.024)
        )
        stalk = bpy.context.active_object
        stalk.rotation_euler = (math.radians(-30), side * math.radians(35), 0)
        apply_material(stalk, shell_mat)
        
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.006,
            location=(side * 0.025, 0.074, 0.028)
        )
        bulb = bpy.context.active_object
        apply_material(bulb, eye_mat)
        eye_objs.extend([stalk, bulb])
        
    return eye_objs

def create_leg_mesh(name, points, radii, mat_shell):
    """Create a single continuous 3D tube mesh for a leg segment chain (eliminating floating leg parts)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    num_pts = len(points)
    num_ring = 8
    
    ring_verts = []
    
    for i in range(num_pts):
        p = points[i]
        r = radii[i]
        
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == num_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            t1 = (points[i] - points[i-1]).normalized()
            t2 = (points[i+1] - points[i]).normalized()
            tangent = (t1 + t2).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        u = tangent.cross(up).normalized()
        v = tangent.cross(u).normalized()
        
        if i == num_pts - 1:
            tip_v = bm.verts.new(p)
            ring_verts.append([tip_v])
        else:
            r_row = []
            for k in range(num_ring):
                angle = 2.0 * math.pi * k / num_ring
                offset = r * (math.cos(angle) * u + math.sin(angle) * v)
                v_pt = bm.verts.new(p + offset)
                r_row.append(v_pt)
            ring_verts.append(r_row)
            
    for i in range(num_pts - 2):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for k in range(num_ring):
            nk = (k + 1) % num_ring
            bm.faces.new((r1[k], r1[nk], r2[nk], r2[k]))
            
    r_last = ring_verts[-2]
    tip_v = ring_verts[-1][0]
    for k in range(num_ring):
        nk = (k + 1) % num_ring
        bm.faces.new((r_last[k], r_last[nk], tip_v))
        
    r_start = ring_verts[0]
    bm.faces.new(list(reversed(r_start)))
    
    bm.to_mesh(mesh)
    bm.free()
    
    apply_material(obj, mat_shell)
    return obj

def build_walking_legs(shell_mat):
    """Build 5 pairs of jointed walking legs anchored deeply inside the carapace (no claws)."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        y_base = 0.040 - i * 0.022
        leg_scale = 1.0 - i * 0.04
        
        for side in [-1, 1]:
            # Define points starting inside carapace body
            pts = [
                Vector((side * 0.030, y_base, -0.010)),                           # Coxa (inside body)
                Vector((side * 0.065 * leg_scale, y_base + 0.004, -0.022)),        # Merus elbow out
                Vector((side * 0.090 * leg_scale, y_base - 0.005, -0.048)),        # Carpus knee down
                Vector((side * 0.082 * leg_scale, y_base - 0.015, -0.078)),        # Propodus
                Vector((side * 0.072 * leg_scale, y_base - 0.025, -0.100 * leg_scale)) # Dactyl tip
            ]
            
            radii = [
                0.0055 * leg_scale,
                0.0048 * leg_scale,
                0.0040 * leg_scale,
                0.0030 * leg_scale,
                0.0008
            ]
            
            leg_obj = create_leg_mesh(f"WalkingLeg_{i}_{side}", pts, radii, shell_mat)
            legs.append(leg_obj)
            
    return legs

def create_spiny_lobster():
    """Construct and assemble the complete spiny lobster model."""
    clear_scene()
    
    shell_mat = create_shell_material()
    cream_mat = create_cream_material()
    eye_mat = create_eye_material()
    
    all_objects = []
    
    carapace = build_carapace(shell_mat)
    all_objects.append(carapace)
    
    abdomen = build_abdomen(shell_mat)
    all_objects.extend(abdomen)
    
    tail = build_tail_fan(abdomen[-1], shell_mat, cream_mat)
    all_objects.extend(tail)
    
    for side in [-1, 1]:
        ant_objs = build_long_antenna(side, shell_mat, cream_mat)
        all_objects.extend(ant_objs)
        
    antennules = build_antennules(shell_mat)
    all_objects.extend(antennules)
    
    eyes = build_eyes(eye_mat, shell_mat)
    all_objects.extend(eyes)
    
    legs = build_walking_legs(shell_mat)
    all_objects.extend(legs)
    
    # Root assembly frame
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0.05)
    
    for obj in all_objects:
        if obj.parent is None:
            obj.parent = root
            
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()
