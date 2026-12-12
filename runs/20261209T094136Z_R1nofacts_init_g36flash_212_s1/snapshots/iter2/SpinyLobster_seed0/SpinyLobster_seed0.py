import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    """Clear all existing mesh, light, and camera objects from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_shell_material():
    """Create a warm orange-red crustacean shell material."""
    mat = bpy.data.materials.new(name="SpinyLobsterShell")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.22, 0.05, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.28
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.7
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.7
            
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.12
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.40, 0.08, 1.0)
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = 0.12

    return mat

def create_cream_material():
    """Create a lighter yellowish-cream material for joints, underside, and antenna tips."""
    mat = bpy.data.materials.new(name="LobsterCream")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.72, 0.42, 1.0)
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
    """Build the short, compact, spiny cephalothorax with integrated surface spines."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    subdiv_u = 16
    subdiv_v = 16
    carapace_len = 0.17
    
    verts_grid = []
    for j in range(subdiv_v + 1):
        v_fac = j / subdiv_v
        y = 0.085 - v_fac * carapace_len
        
        width_fac = math.sin(math.pi * (0.15 + 0.75 * v_fac))
        if v_fac < 0.15:
            rx = 0.045 * ((v_fac / 0.15) ** 0.5) + 0.010
            rz = 0.035 * ((v_fac / 0.15) ** 0.5) + 0.010
        else:
            rx = 0.058 * width_fac
            rz = 0.048 * width_fac

        z_off = 0.005 * math.sin(math.pi * v_fac)

        row = []
        for i in range(subdiv_u):
            angle = i * (2.0 * math.pi / subdiv_u)
            x = rx * math.sin(angle)
            z = rz * math.cos(angle) + z_off
            
            if z < z_off - rz * 0.3:
                z = (z_off - rz * 0.3) + (z - (z_off - rz * 0.3)) * 0.4

            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)

    for j in range(subdiv_v):
        for i in range(subdiv_u):
            ni = (i + 1) % subdiv_u
            bm.faces.new((verts_grid[j][i], verts_grid[j][ni], verts_grid[j+1][ni], verts_grid[j+1][i]))

    # Closed caps to prevent subsurf border shrinkage
    front_center = bm.verts.new((0, 0.09, 0.01))
    for i in range(subdiv_u):
        ni = (i + 1) % subdiv_u
        bm.faces.new((front_center, verts_grid[0][ni], verts_grid[0][i]))

    back_center = bm.verts.new((0, -0.088, 0.005))
    for i in range(subdiv_u):
        ni = (i + 1) % subdiv_u
        bm.faces.new((back_center, verts_grid[-1][i], verts_grid[-1][ni]))

    # Surface spines attached directly into the bmesh
    spine_specs = [
        # (x, y, z, rot_x, rot_y, rot_z, r, h)
        ( 0.022, 0.065, 0.042, -0.3,  0.3, 0.1, 0.005, 0.022),
        (-0.022, 0.065, 0.042, -0.3, -0.3,-0.1, 0.005, 0.022),
        ( 0.015, 0.075, 0.032, -0.4,  0.2, 0.0, 0.004, 0.016),
        (-0.015, 0.075, 0.032, -0.4, -0.2, 0.0, 0.004, 0.016),
        ( 0.020, 0.035, 0.048, -0.2,  0.2, 0.0, 0.004, 0.014),
        (-0.020, 0.035, 0.048, -0.2, -0.2, 0.0, 0.004, 0.014),
        ( 0.028, 0.005, 0.049, -0.2,  0.3, 0.0, 0.004, 0.014),
        (-0.028, 0.005, 0.049, -0.2, -0.3, 0.0, 0.004, 0.014),
        ( 0.022,-0.025, 0.048, -0.2,  0.2, 0.0, 0.004, 0.012),
        (-0.022,-0.025, 0.048, -0.2, -0.2, 0.0, 0.004, 0.012),
        ( 0.030,-0.050, 0.042, -0.2,  0.3, 0.0, 0.003, 0.010),
        (-0.030,-0.050, 0.042, -0.2, -0.3, 0.0, 0.003, 0.010),
        ( 0.048, 0.030, 0.020,  0.0,  0.6, 0.0, 0.004, 0.012),
        (-0.048, 0.030, 0.020,  0.0, -0.6, 0.0, 0.004, 0.012),
        ( 0.052, 0.000, 0.018,  0.0,  0.6, 0.0, 0.004, 0.012),
        (-0.052, 0.000, 0.018,  0.0, -0.6, 0.0, 0.004, 0.012),
        ( 0.050,-0.030, 0.016,  0.0,  0.6, 0.0, 0.003, 0.010),
        (-0.050,-0.030, 0.016,  0.0, -0.6, 0.0, 0.003, 0.010),
    ]

    for sx, sy, sz, rx, ry, rz, r, h in spine_specs:
        rot_m = Euler((rx, ry, rz), 'XYZ').to_matrix().to_4x4()
        trans_m = Matrix.Translation((sx, sy, sz))
        mat = trans_m @ rot_m
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=6,
            radius1=r,
            radius2=0.0,
            depth=h,
            matrix=mat
        )

    bm.to_mesh(mesh)
    bm.free()
    
    apply_material(obj, shell_mat)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return obj

def build_abdomen(shell_mat):
    """Build overlapping, closed, smooth abdominal segments with lateral pleura."""
    abdomen_group = []
    num_segments = 6
    
    for seg_i in range(num_segments):
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        t = seg_i / (num_segments - 1)
        width = 0.054 * (1.0 - t * 0.35)
        height = 0.040 * (1.0 - t * 0.35)
        length = 0.035
        
        bm = bmesh.new()
        subdiv_u = 16
        subdiv_v = 4
        
        verts_grid = []
        for j in range(subdiv_v + 1):
            vf = j / subdiv_v
            y = (0.5 - vf) * length
            
            # Front margin is slightly narrower to slip into the preceding segment
            front_tuck = 0.92 if j == 0 else (0.96 if j == 1 else 1.0)
            w = width * front_tuck
            h = height * front_tuck
            
            row = []
            for i in range(subdiv_u):
                angle = i * (2.0 * math.pi / subdiv_u)
                sin_a = math.sin(angle)
                cos_a = math.cos(angle)
                
                x = w * sin_a
                z = h * cos_a
                
                # Lateral pleura (downward-pointed side plates)
                if cos_a < 0:
                    side_factor = (abs(sin_a)) ** 1.5
                    z -= 0.012 * side_factor * (1.0 - t * 0.2)
                    y_shift = -0.008 * side_factor * (vf - 0.5) * 2.0 if vf > 0.5 else 0.0
                else:
                    y_shift = 0.0
                    
                v = bm.verts.new((x, y + y_shift, z))
                row.append(v)
            verts_grid.append(row)

        for j in range(subdiv_v):
            for i in range(subdiv_u):
                ni = (i + 1) % subdiv_u
                bm.faces.new((verts_grid[j][i], verts_grid[j][ni], verts_grid[j+1][ni], verts_grid[j+1][i]))

        # Capped ends so subsurf maintains solid volume without shrinking gap
        front_cap = bm.verts.new((0, 0.5 * length, 0))
        back_cap = bm.verts.new((0, -0.5 * length, 0))
        for i in range(subdiv_u):
            ni = (i + 1) % subdiv_u
            bm.faces.new((front_cap, verts_grid[0][ni], verts_grid[0][i]))
            bm.faces.new((back_cap, verts_grid[-1][i], verts_grid[-1][ni]))

        bm.to_mesh(mesh)
        bm.free()
        
        # Position segments so segment 0 tucks into the carapace rear
        center_y = -0.070 - seg_i * 0.022
        center_z = -0.003 - (seg_i ** 1.2) * 0.004
        rot_x = -0.06 * seg_i
        
        obj.location = (0, center_y, center_z)
        obj.rotation_euler = (rot_x, 0, 0)
        
        apply_material(obj, shell_mat)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2
        
        abdomen_group.append(obj)
        
    return abdomen_group

def create_paddle_mesh(name, width, length, thickness=0.0025):
    """Generate a smooth fan paddle mesh for uropods and telson."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    sub_u = 8
    sub_v = 8
    
    top_verts = []
    bot_verts = []
    
    for j in range(sub_v + 1):
        vf = j / sub_v
        y = -vf * length
        
        w = width * math.sin(math.pi * (0.1 + 0.8 * vf))
        w = max(w, 0.002)
        t = thickness * (1.0 - vf * 0.5)
        
        top_row = []
        bot_row = []
        for i in range(sub_u + 1):
            uf = (i / sub_u) - 0.5
            x = uf * 2.0 * w
            
            z_top = t * (1.0 - 4.0 * (uf ** 2))
            z_bot = -t * (1.0 - 4.0 * (uf ** 2)) * 0.5
            
            vt = bm.verts.new((x, y, z_top))
            vb = bm.verts.new((x, y, z_bot))
            top_row.append(vt)
            bot_row.append(vb)
            
        top_verts.append(top_row)
        bot_verts.append(bot_row)
        
    for j in range(sub_v):
        for i in range(sub_u):
            bm.faces.new((top_verts[j][i], top_verts[j+1][i], top_verts[j+1][i+1], top_verts[j][i+1]))
            bm.faces.new((bot_verts[j][i], bot_verts[j][i+1], bot_verts[j+1][i+1], bot_verts[j+1][i]))
            
    for j in range(sub_v):
        bm.faces.new((top_verts[j][0], bot_verts[j][0], bot_verts[j+1][0], top_verts[j+1][0]))
        bm.faces.new((top_verts[j][-1], top_verts[j+1][-1], bot_verts[j+1][-1], bot_verts[j][-1]))
        
    for i in range(sub_u):
        bm.faces.new((top_verts[-1][i], top_verts[-1][i+1], bot_verts[-1][i+1], bot_verts[-1][i]))
        
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_tail_fan(shell_mat, cream_mat):
    """Build a rounded, multi-vane tail fan integrated directly onto the abdominal terminus."""
    tail_objs = []
    base_y = -0.198
    base_z = -0.024
    
    # 1. Telson (central blade)
    telson_mesh = create_paddle_mesh("TelsonMesh", width=0.022, length=0.055)
    telson_obj = bpy.data.objects.new("Telson", telson_mesh)
    bpy.context.collection.objects.link(telson_obj)
    telson_obj.location = (0, base_y, base_z)
    telson_obj.rotation_euler = (math.radians(12), 0, 0)
    apply_material(telson_obj, shell_mat)
    tail_objs.append(telson_obj)
    
    # 2. Uropods (inner endopods and outer exopods)
    uropod_specs = [
        # (side, type, width, length, rot_z, mat)
        (-1, "Endopod", 0.018, 0.050, -0.32, shell_mat),
        ( 1, "Endopod", 0.018, 0.050,  0.32, shell_mat),
        (-1, "Exopod",  0.020, 0.048, -0.62, cream_mat),
        ( 1, "Exopod",  0.020, 0.048,  0.62, cream_mat),
    ]
    
    for side, name, w, l, rz, mat in uropod_specs:
        u_mesh = create_paddle_mesh(f"Uropod_{name}_{side}", width=w, length=l)
        u_obj = bpy.data.objects.new(f"Uropod_{name}_{side}", u_mesh)
        bpy.context.collection.objects.link(u_obj)
        
        u_obj.location = (side * 0.008, base_y + 0.002, base_z - 0.002)
        u_obj.rotation_euler = (math.radians(10), side * math.radians(5), rz)
        apply_material(u_obj, mat)
        
        subsurf = u_obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 1
        
        tail_objs.append(u_obj)
        
    return tail_objs

def build_long_antenna(side, shell_mat):
    """Build one long, stout, upward-curving antenna with integrated peduncle spines."""
    objs = []
    
    peduncle_mesh = bpy.data.meshes.new(f"AntennaPeduncle_{side}")
    peduncle_obj = bpy.data.objects.new(f"AntennaPeduncle_{side}", peduncle_mesh)
    bpy.context.collection.objects.link(peduncle_obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=10, radius1=0.011, radius2=0.007, depth=0.045
    )
    
    for k in range(4):
        sp_mat = Matrix.Translation((0, 0.006, -0.015 + k * 0.010)) @ Euler((math.radians(-35), 0, side * math.radians(-30))).to_matrix().to_4x4()
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=6, radius1=0.0025, radius2=0.0, depth=0.009, matrix=sp_mat
        )
        
    bm.to_mesh(peduncle_mesh)
    bm.free()
    
    peduncle_obj.location = (side * 0.028, 0.075, 0.015)
    peduncle_obj.rotation_euler = (math.radians(-30), side * math.radians(-25), side * math.radians(-15))
    apply_material(peduncle_obj, shell_mat)
    objs.append(peduncle_obj)
    
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.0065
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new('BEZIER')
    
    points = [
        ((side * 0.035, 0.09, 0.025),  (side * 0.03, 0.08, 0.02),    (side * 0.045, 0.13, 0.04)),
        ((side * 0.065, 0.17, 0.08),   (side * 0.05, 0.14, 0.05),    (side * 0.085, 0.19, 0.14)),
        ((side * 0.11,  0.18, 0.22),   (side * 0.09, 0.19, 0.17),    (side * 0.13,  0.15, 0.30)),
        ((side * 0.14,  0.02, 0.40),   (side * 0.14, 0.08, 0.34),    (side * 0.14, -0.06, 0.46)),
        ((side * 0.15, -0.22, 0.52),   (side * 0.15, -0.14, 0.50),   (side * 0.15, -0.32, 0.53))
    ]
    
    spline.bezier_points.add(len(points) - 1)
    for i, (pt, lh, rh) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = lh
        bp.handle_right = rh
        bp.radius = 1.0 - (i / len(points)) * 0.80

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
    """Build smaller inner antennules."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.0022
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.010, 0.080, 0.010),
            (side * 0.015, 0.120, 0.012),
            (side * 0.022, 0.160, 0.005)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = (pt[0] - side * 0.002, pt[1] - 0.01, pt[2])
            bp.handle_right = (pt[0] + side * 0.002, pt[1] + 0.01, pt[2])
            bp.radius = 1.0 - i * 0.3

        aobj = bpy.data.objects.new(f"Antennule_{side}", curve_data)
        bpy.context.collection.objects.link(aobj)
        apply_material(aobj, shell_mat)
        
        bpy.context.view_layer.objects.active = aobj
        aobj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        aobj.select_set(False)
        
        objs.append(aobj)
    return objs

def build_eyes(eye_mat):
    """Build stalks and eye bulbs attached directly into solid mesh objects."""
    eye_objs = []
    for side in [-1, 1]:
        mesh = bpy.data.meshes.new(f"Eye_{side}")
        obj = bpy.data.objects.new(f"Eye_{side}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=8, radius1=0.004, radius2=0.005, depth=0.012,
            matrix=Matrix.Translation((0, 0, 0.006))
        )
        bmesh.ops.create_icosphere(
            bm, subdivisions=3, radius=0.006,
            matrix=Matrix.Translation((0, 0, 0.012))
        )
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (side * 0.022, 0.068, 0.022)
        obj.rotation_euler = (math.radians(-30), side * math.radians(35), 0)
        apply_material(obj, eye_mat)
        eye_objs.append(obj)
        
    return eye_objs

def build_walking_legs(shell_mat, cream_mat):
    """Build 5 pairs of jointed walking legs with pointed tips and spherical joint connectors."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        y_base = 0.040 - i * 0.022
        leg_scale = 1.0 - i * 0.04
        
        for side in [-1, 1]:
            p0 = Vector((side * 0.038, y_base, -0.015))
            p1 = Vector((side * 0.070 * leg_scale, y_base + 0.005 - i * 0.003, -0.028))
            p2 = Vector((side * 0.092 * leg_scale, y_base - 0.008, -0.055))
            p3 = Vector((side * 0.082 * leg_scale, y_base - 0.018, -0.082 * leg_scale))
            
            joints = [p0, p1, p2, p3]
            
            for j in range(len(joints) - 1):
                p_start = joints[j]
                p_end = joints[j+1]
                vec = p_end - p_start
                length = vec.length
                if length < 1e-5:
                    continue
                mid = (p_start + p_end) / 2.0
                
                r1 = 0.0055 * (1.0 - j * 0.22) * leg_scale
                r2 = 0.0055 * (1.0 - (j + 1) * 0.22) * leg_scale
                if r2 < 0.0012:
                    r2 = 0.0012
                
                mesh = bpy.data.meshes.new(f"Leg_{i}_{side}_seg{j}")
                seg_obj = bpy.data.objects.new(f"Leg_{i}_{side}_seg{j}", mesh)
                bpy.context.collection.objects.link(seg_obj)
                
                bm = bmesh.new()
                bmesh.ops.create_cone(
                    bm,
                    cap_ends=True,
                    segments=8,
                    radius1=r1,
                    radius2=r2,
                    depth=length
                )
                
                # Joint caps between segments to prevent gap artifacts
                if j > 0:
                    bmesh.ops.create_icosphere(
                        bm,
                        subdivisions=2,
                        radius=r1 * 1.1,
                        matrix=Matrix.Translation((0, 0, -length / 2.0))
                    )
                    
                bm.to_mesh(mesh)
                bm.free()
                
                seg_obj.location = mid
                seg_obj.rotation_euler = vec.to_track_quat('Z', 'Y').to_euler()
                
                mat = cream_mat if j == len(joints) - 2 else shell_mat
                apply_material(seg_obj, mat)
                legs.append(seg_obj)
                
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
    
    tail = build_tail_fan(shell_mat, cream_mat)
    all_objects.extend(tail)
    
    for side in [-1, 1]:
        ant_objs = build_long_antenna(side, shell_mat)
        all_objects.extend(ant_objs)
        
    antennules = build_antennules(shell_mat)
    all_objects.extend(antennules)
    
    eyes = build_eyes(eye_mat)
    all_objects.extend(eyes)
    
    legs = build_walking_legs(shell_mat, cream_mat)
    all_objects.extend(legs)
    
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