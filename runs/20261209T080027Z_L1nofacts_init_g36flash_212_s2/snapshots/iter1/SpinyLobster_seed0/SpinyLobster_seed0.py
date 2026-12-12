import bpy
import bmesh
import math
from mathutils import Vector, Quaternion, Matrix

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
    """Create a lighter yellowish-cream material for joints, underside, and tail edges."""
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

def smooth_object(obj):
    if hasattr(obj.data, "shade_smooth"):
        obj.data.shade_smooth()
    else:
        for poly in obj.data.polygons:
            poly.use_smooth = True

def build_carapace(shell_mat):
    """Build the short, compact, spiny cephalothorax."""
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
        
        rad_x = 0.056 * math.sin(math.pi * (v_factor * 0.85 + 0.15))
        rad_z = 0.046 * math.sin(math.pi * (v_factor * 0.85 + 0.15))
        z_offset = 0.01 * (1.0 - v_factor)
        
        for i in range(subdiv):
            angle = i * (2.0 * math.pi / subdiv)
            x = rad_x * math.cos(angle)
            z = rad_z * math.sin(angle) + z_offset
            
            # Flatten bottom slightly
            if z < z_offset:
                z = z_offset + (z - z_offset) * 0.6
                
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
    
    # Generate carapace spines properly positioned and parented
    spine_locations = [
        # Front rostral horns
        (0.022, 0.07, 0.038, 0.6, -0.4), (-0.022, 0.07, 0.038, 0.6, 0.4),
        (0.015, 0.075, 0.035, 0.7, -0.3), (-0.015, 0.075, 0.035, 0.7, 0.3),
        # Dorsal rows
        (0.02, 0.04, 0.042, 0.5, -0.2), (-0.02, 0.04, 0.042, 0.5, 0.2),
        (0.03, 0.01, 0.045, 0.5, -0.3), (-0.03, 0.01, 0.045, 0.5, 0.3),
        (0.018, -0.02, 0.046, 0.4, -0.2), (-0.018, -0.02, 0.046, 0.4, 0.2),
        (0.032, -0.04, 0.044, 0.4, -0.3), (-0.032, -0.04, 0.044, 0.4, 0.3),
        (0.025, -0.06, 0.04, 0.3, -0.2), (-0.025, -0.06, 0.04, 0.3, 0.2),
        # Lateral rows
        (0.048, 0.03, 0.015, 0.2, -0.6), (-0.048, 0.03, 0.015, 0.2, 0.6),
        (0.052, 0.0, 0.015, 0.2, -0.6), (-0.052, 0.0, 0.015, 0.2, 0.6),
        (0.05, -0.03, 0.015, 0.2, -0.6), (-0.05, -0.03, 0.015, 0.2, 0.6),
    ]
    
    for x, y, z, rx, ry in spine_locations:
        s_mesh = bpy.data.meshes.new("SpineMesh")
        s_obj = bpy.data.objects.new("CarapaceSpine", s_mesh)
        bpy.context.collection.objects.link(s_obj)
        
        s_bm = bmesh.new()
        bmesh.ops.create_cone(
            s_bm,
            cap_ends=True,
            segments=6,
            radius1=0.0035,
            radius2=0.0,
            depth=0.012
        )
        s_bm.to_mesh(s_mesh)
        s_bm.free()
        
        s_obj.location = (x, y, z)
        s_obj.rotation_euler = (rx, ry, 0)
        s_obj.parent = obj
        apply_material(s_obj, shell_mat)
        smooth_object(s_obj)
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    smooth_object(obj)
    
    return obj

def build_abdomen(shell_mat):
    """Build interconnected, smoothly overlapping abdominal carapace segments with side pleura."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.075
    segment_length = 0.038
    y_step = 0.023  # Significant overlap (0.038 vs 0.023) eliminates gaps
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        w_factor = 1.0 - t * 0.35
        h_factor = 1.0 - t * 0.35
        width = 0.054 * w_factor
        height = 0.036 * h_factor
        
        y_pos = start_y - seg_i * y_step
        z_pos = -0.005 - (seg_i ** 1.2) * 0.005
        rot_x = -0.09 * seg_i
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        subdiv_u = 16
        subdiv_v = 6
        
        verts_grid = []
        for j in range(subdiv_v + 1):
            v_row = []
            fy = j / subdiv_v
            curr_y = (0.5 - fy) * segment_length
            
            # Slightly expand front of segment so it neatly fits over preceding segment
            flare = 1.05 if fy < 0.3 else (1.0 - (fy - 0.3) * 0.1)
            
            for i in range(subdiv_u):
                angle = i * (2.0 * math.pi / subdiv_u)
                
                # Arch shape for dorsal carapace
                cx = math.cos(angle)
                cz = math.sin(angle)
                
                x = width * cx * flare
                z = height * cz * flare
                
                # Create side pleura (downward protective side flaps)
                if cz < 0:
                    z *= 0.4
                    if abs(cx) > 0.5:
                        z -= 0.012 * (1.0 - fy * 0.3)
                        x *= 1.05
                        
                v = bm.verts.new((x, curr_y, z))
                v_row.append(v)
            verts_grid.append(v_row)
            
        for j in range(subdiv_v):
            for i in range(subdiv_u):
                ni = (i + 1) % subdiv_u
                v1 = verts_grid[j][i]
                v2 = verts_grid[j][ni]
                v3 = verts_grid[j+1][ni]
                v4 = verts_grid[j+1][i]
                bm.faces.new((v1, v2, v3, v4))
                
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (0, y_pos, z_pos)
        obj.rotation_euler = (rot_x, 0, 0)
        apply_material(obj, shell_mat)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2
        smooth_object(obj)
        
        abdomen_group.append(obj)
        
    return abdomen_group

def build_fan_blade(name, width, length, thickness=0.003):
    """Helper to construct a smooth, flattened fan-blade shape (telson/uropod)."""
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    u_seg = 10
    v_seg = 10
    
    verts_grid = []
    for j in range(v_seg + 1):
        v_row = []
        v_fac = j / v_seg
        y = -v_fac * length
        
        # Rounded paddle contour widening in middle and rounding at tip
        w_fac = math.sin(v_fac * math.pi * 0.85) if v_fac < 0.85 else math.sin((1.0 - v_fac) / 0.15 * (math.pi / 2))
        curr_w = width * (0.25 + 0.75 * w_fac)
        
        for i in range(u_seg + 1):
            u_fac = i / u_seg
            x = (u_fac - 0.5) * curr_w
            
            # Slight upward curvature at outer edges
            z_curve = -0.002 * ( (u_fac - 0.5)**2 )
            
            v_top = bm.verts.new((x, y, thickness * 0.5 + z_curve))
            v_row.append(v_top)
        verts_grid.append(v_row)
        
    # Create top surface faces
    for j in range(v_seg):
        for i in range(u_seg):
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][i+1]
            v3 = verts_grid[j+1][i+1]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    
    # Solidify to give thin realism
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = thickness
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    smooth_object(obj)
    
    return obj

def build_tail_fan(shell_mat, cream_mat):
    """Build a prominent, broad fan-shaped tail (1 central telson + 4 spreading uropods)."""
    tail_objs = []
    base_y = -0.208
    base_z = -0.036
    
    # Central Telson (broad, prominent paddle)
    telson = build_fan_blade("Telson", width=0.048, length=0.075)
    telson.location = (0, base_y, base_z)
    telson.rotation_euler = (math.radians(-6), 0, 0)
    apply_material(telson, shell_mat)
    tail_objs.append(telson)
    
    # Paired inner & outer uropods forming wide fan
    uropod_configs = [
        # (side, inner_outer, angle_deg, width, length, z_offset)
        ( 1, "Inner",  18, 0.045, 0.072,  0.001),
        (-1, "Inner", -18, 0.045, 0.072,  0.001),
        ( 1, "Outer",  38, 0.048, 0.068, -0.001),
        (-1, "Outer", -38, 0.048, 0.068, -0.001),
    ]
    
    for side, tag, angle_deg, w, l, z_off in uropod_configs:
        uropod = build_fan_blade(f"Uropod_{tag}_{side}", width=w, length=l)
        uropod.location = (side * 0.008, base_y + 0.003, base_z + z_off)
        uropod.rotation_euler = (math.radians(-6), 0, math.radians(angle_deg))
        
        # Outer blades feature cream edge contrast
        apply_material(uropod, cream_mat if tag == "Outer" else shell_mat)
        tail_objs.append(uropod)
        
    return tail_objs

def build_long_antenna(side, shell_mat, cream_mat):
    """Build one extremely long, stout, upward-curving antenna with basal peduncle."""
    objs = []
    
    # Heavy jointed peduncle at head base
    peduncle_mesh = bpy.data.meshes.new(f"AntennaPeduncle_{side}")
    peduncle_obj = bpy.data.objects.new(f"AntennaPeduncle_{side}", peduncle_mesh)
    bpy.context.collection.objects.link(peduncle_obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=10,
        radius1=0.013,
        radius2=0.009,
        depth=0.048
    )
    bm.to_mesh(peduncle_mesh)
    bm.free()
    
    peduncle_obj.location = (side * 0.028, 0.072, 0.016)
    peduncle_obj.rotation_euler = (math.radians(-25), side * math.radians(-20), side * math.radians(-15))
    apply_material(peduncle_obj, shell_mat)
    smooth_object(peduncle_obj)
    objs.append(peduncle_obj)
    
    # Peduncle spines
    for i in range(3):
        sp_mesh = bpy.data.meshes.new("AntSpineMesh")
        sp_obj = bpy.data.objects.new("AntSpine", sp_mesh)
        bpy.context.collection.objects.link(sp_obj)
        sbm = bmesh.new()
        bmesh.ops.create_cone(sbm, cap_ends=True, segments=6, radius1=0.0025, radius2=0.0, depth=0.009)
        sbm.to_mesh(sp_mesh)
        sbm.free()
        
        sp_obj.location = (side * (0.026 + i*0.003), 0.065 + i*0.012, 0.015 + i*0.005)
        sp_obj.rotation_euler = (math.radians(-40), 0, side * math.radians(-30))
        sp_obj.parent = peduncle_obj
        apply_material(sp_obj, shell_mat)
        smooth_object(sp_obj)

    # Long sweeping flagellum curve
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.0075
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
        bp.radius = 1.0 - (i / len(points)) * 0.78

    curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    apply_material(curve_obj, shell_mat)

    # Convert curve to mesh object cleanly
    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    curve_obj.select_set(False)
    smooth_object(curve_obj)
    objs.append(curve_obj)

    return objs

def build_antennules(shell_mat):
    """Build smaller inner antennules."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.002
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.01, 0.08, 0.01),
            (side * 0.015, 0.12, 0.012),
            (side * 0.022, 0.16, 0.005)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = (pt[0] - side*0.002, pt[1] - 0.01, pt[2])
            bp.handle_right = (pt[0] + side*0.002, pt[1] + 0.01, pt[2])
            bp.radius = 1.0 - i * 0.3

        aobj = bpy.data.objects.new(f"Antennule_{side}", curve_data)
        bpy.context.collection.objects.link(aobj)
        apply_material(aobj, shell_mat)
        
        bpy.context.view_layer.objects.active = aobj
        aobj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        aobj.select_set(False)
        smooth_object(aobj)
        objs.append(aobj)
    return objs

def build_eyes(eye_mat, shell_mat):
    """Build dark eye bulbs on short carapace stalks."""
    eye_objs = []
    for side in [-1, 1]:
        s_mesh = bpy.data.meshes.new(f"EyeStalk_{side}")
        stalk = bpy.data.objects.new(f"EyeStalk_{side}", s_mesh)
        bpy.context.collection.objects.link(stalk)
        
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0035, radius2=0.0045, depth=0.012)
        bm.to_mesh(s_mesh)
        bm.free()
        
        stalk.location = (side * 0.022, 0.068, 0.022)
        stalk.rotation_euler = (math.radians(-30), side * math.radians(35), 0)
        apply_material(stalk, shell_mat)
        smooth_object(stalk)
        
        b_mesh = bpy.data.meshes.new(f"EyeBulb_{side}")
        bulb = bpy.data.objects.new(f"EyeBulb_{side}", b_mesh)
        bpy.context.collection.objects.link(bulb)
        
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.0055)
        bm.to_mesh(b_mesh)
        bm.free()
        
        bulb.location = (side * 0.026, 0.074, 0.025)
        apply_material(bulb, eye_mat)
        smooth_object(bulb)
        
        eye_objs.extend([stalk, bulb])
        
    return eye_objs

def build_walking_legs(shell_mat, cream_mat):
    """Build 5 pairs of articulated, jointed walking legs positioned accurately without floating pieces."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        y_base = 0.042 - i * 0.023
        leg_scale = 1.0 - i * 0.05
        
        for side in [-1, 1]:
            # Clean articulated leg joint chain
            joints = [
                Vector((side * 0.040, y_base, -0.012)),
                Vector((side * 0.072 * leg_scale, y_base + 0.005, -0.030)),
                Vector((side * 0.092 * leg_scale, y_base - 0.010, -0.058)),
                Vector((side * 0.082 * leg_scale, y_base - 0.020, -0.088 * leg_scale))
            ]
            
            for j in range(len(joints) - 1):
                p1 = joints[j]
                p2 = joints[j+1]
                vec = p2 - p1
                length = vec.length
                
                if length < 0.0001:
                    continue
                    
                mid = (p1 + p2) / 2.0
                
                r1 = 0.0052 * (1.0 - j * 0.22) * leg_scale
                r2 = 0.0052 * (1.0 - (j + 1) * 0.22) * leg_scale
                r2 = max(r2, 0.0012)
                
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
                bm.to_mesh(mesh)
                bm.free()
                
                seg_obj.location = mid
                
                # Precise 3D vector alignment using Quaternions ensures segment connectivity
                rot = Vector((0, 0, 1)).rotation_difference(vec)
                seg_obj.rotation_mode = 'QUATERNION'
                seg_obj.rotation_quaternion = rot
                
                mat = cream_mat if j == len(joints) - 2 else shell_mat
                apply_material(seg_obj, mat)
                smooth_object(seg_obj)
                legs.append(seg_obj)
                
                # Joint sphere connector to ensure clean organic joins between leg segments
                j_mesh = bpy.data.meshes.new(f"LegJoint_{i}_{side}_{j}")
                j_obj = bpy.data.objects.new(f"LegJoint_{i}_{side}_{j}", j_mesh)
                bpy.context.collection.objects.link(j_obj)
                
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=r1 * 1.05)
                bm.to_mesh(j_mesh)
                bm.free()
                
                j_obj.location = p1
                apply_material(j_obj, cream_mat)
                smooth_object(j_obj)
                legs.append(j_obj)
                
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
        ant_objs = build_long_antenna(side, shell_mat, cream_mat)
        all_objects.extend(ant_objs)
        
    antennules = build_antennules(shell_mat)
    all_objects.extend(antennules)
    
    eyes = build_eyes(eye_mat, shell_mat)
    all_objects.extend(eyes)
    
    legs = build_walking_legs(shell_mat, cream_mat)
    all_objects.extend(legs)
    
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0.05)
    
    for obj in all_objects:
        if obj.parent is None:
            obj.parent = root

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()
