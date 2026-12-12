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

def attach_child(parent_obj, child_obj):
    """Parent child_obj to parent_obj without changing its world transform."""
    child_obj.parent = parent_obj
    child_obj.matrix_parent_inverse = parent_obj.matrix_world.inverted()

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
            
            # Flatten bottom slightly for sternum area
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
    
    # Recessed carapace spines (base embedded deep inside shell volume to avoid floating elements)
    spine_locations = [
        # Front rostral horns (large primary frontal spines)
        (0.018, 0.068, 0.034, 0.6, -0.35), (-0.018, 0.068, 0.034, 0.6, 0.35),
        (0.012, 0.072, 0.032, 0.65, -0.25), (-0.012, 0.072, 0.032, 0.65, 0.25),
        # Dorsal rows
        (0.016, 0.040, 0.038, 0.5, -0.2), (-0.016, 0.040, 0.038, 0.5, 0.2),
        (0.024, 0.010, 0.040, 0.5, -0.25), (-0.024, 0.010, 0.040, 0.5, 0.25),
        (0.015, -0.020, 0.041, 0.4, -0.2), (-0.015, -0.020, 0.041, 0.4, 0.2),
        (0.026, -0.040, 0.039, 0.4, -0.25), (-0.026, -0.040, 0.039, 0.4, 0.25),
        (0.020, -0.060, 0.036, 0.3, -0.2), (-0.020, -0.060, 0.036, 0.3, 0.2),
        # Lateral rows (recessed inside carapace surface)
        (0.040, 0.030, 0.015, 0.2, -0.5), (-0.040, 0.030, 0.015, 0.2, 0.5),
        (0.042, 0.000, 0.015, 0.2, -0.5), (-0.042, 0.000, 0.015, 0.2, 0.5),
        (0.040, -0.030, 0.015, 0.2, -0.5), (-0.040, -0.030, 0.015, 0.2, 0.5),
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
            depth=0.014
        )
        s_bm.to_mesh(s_mesh)
        s_bm.free()
        
        s_obj.location = (x, y, z)
        s_obj.rotation_euler = (rx, ry, 0)
        attach_child(obj, s_obj)
        apply_material(s_obj, shell_mat)
        smooth_object(s_obj)
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    smooth_object(obj)
    
    return obj

def build_abdomen(shell_mat):
    """Build continuously overlapping abdominal carapace segments with side pleura and zero gaps."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.075
    segment_length = 0.042
    y_step = 0.021
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        w_factor = 1.0 - t * 0.32
        h_factor = 1.0 - t * 0.32
        width = 0.054 * w_factor
        height = 0.038 * h_factor
        
        y_pos = start_y - seg_i * y_step
        z_pos = -0.003 - seg_i * 0.004
        rot_x = -0.05 * seg_i
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        subdiv_u = 16
        subdiv_v = 8
        
        verts_grid = []
        for j in range(subdiv_v + 1):
            v_row = []
            fy = j / subdiv_v
            curr_y = (0.5 - fy) * segment_length
            
            z_scale = 1.05 - 0.08 * fy
            x_scale = 1.03 - 0.06 * fy
            
            for i in range(subdiv_u):
                angle = i * (2.0 * math.pi / subdiv_u)
                
                cx = math.cos(angle)
                cz = math.sin(angle)
                
                x = width * cx * x_scale
                z = height * cz * z_scale
                
                # Side pleura (downward protective lateral flaps)
                if cz < 0:
                    z *= 0.45
                    if abs(cx) > 0.4:
                        z -= 0.012 * (1.0 - fy * 0.2)
                        x *= 1.06
                        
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
        
        w_fac = math.sin(v_fac * math.pi * 0.85) if v_fac < 0.85 else math.sin((1.0 - v_fac) / 0.15 * (math.pi / 2))
        curr_w = width * (0.25 + 0.75 * w_fac)
        
        for i in range(u_seg + 1):
            u_fac = i / u_seg
            x = (u_fac - 0.5) * curr_w
            z_curve = -0.002 * ((u_fac - 0.5)**2)
            
            v_top = bm.verts.new((x, y, thickness * 0.5 + z_curve))
            v_row.append(v_top)
        verts_grid.append(v_row)
        
    for j in range(v_seg):
        for i in range(u_seg):
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][i+1]
            v3 = verts_grid[j+1][i+1]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = thickness
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    smooth_object(obj)
    
    return obj

def build_tail_fan(shell_mat, cream_mat):
    """Build a fan-shaped tail (1 central telson + 4 spreading uropods)."""
    tail_objs = []
    base_y = -0.208
    base_z = -0.036
    
    # Central Telson
    telson = build_fan_blade("Telson", width=0.048, length=0.075)
    telson.location = (0, base_y, base_z)
    telson.rotation_euler = (math.radians(-6), 0, 0)
    apply_material(telson, shell_mat)
    tail_objs.append(telson)
    
    # Paired inner & outer uropods
    uropod_configs = [
        ( 1, "Inner",  18, 0.045, 0.072,  0.001),
        (-1, "Inner", -18, 0.045, 0.072,  0.001),
        ( 1, "Outer",  38, 0.048, 0.068, -0.001),
        (-1, "Outer", -38, 0.048, 0.068, -0.001),
    ]
    
    for side, tag, angle_deg, w, l, z_off in uropod_configs:
        uropod = build_fan_blade(f"Uropod_{tag}_{side}", width=w, length=l)
        uropod.location = (side * 0.008, base_y + 0.003, base_z + z_off)
        uropod.rotation_euler = (math.radians(-6), 0, math.radians(angle_deg))
        apply_material(uropod, cream_mat if tag == "Outer" else shell_mat)
        tail_objs.append(uropod)
        
    return tail_objs

def build_long_antenna(side, shell_mat, cream_mat):
    """Build one long, stout, upward-curving antenna with basal peduncle."""
    objs = []
    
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
    
    # Embedded peduncle spines (positioned correctly relative to peduncle)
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
        attach_child(peduncle_obj, sp_obj)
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
    """Build eye bulbs on short carapace stalks (embedded in front carapace)."""
    eye_objs = []
    for side in [-1, 1]:
        s_mesh = bpy.data.meshes.new(f"EyeStalk_{side}")
        stalk = bpy.data.objects.new(f"EyeStalk_{side}", s_mesh)
        bpy.context.collection.objects.link(stalk)
        
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0035, radius2=0.0045, depth=0.012)
        bm.to_mesh(s_mesh)
        bm.free()
        
        stalk.location = (side * 0.018, 0.066, 0.020)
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
        
        bulb.location = (side * 0.024, 0.072, 0.023)
        apply_material(bulb, eye_mat)
        smooth_object(bulb)
        
        eye_objs.extend([stalk, bulb])
        
    return eye_objs

def build_walking_leg(leg_idx, side, shell_mat):
    """
    Build a single continuous jointed walking leg object.
    Each leg pair has a distinct natural orientation, splaying outward and fanning forward/backward.
    """
    # 5 Leg templates: Front legs reach forward, mid legs reach wide, rear legs reach backward
    leg_templates = [
        # Leg 0 (Front pair): Forward reach, compact knee bend
        [
            (Vector((side * 0.025,  0.050, -0.012)), 0.0055),
            (Vector((side * 0.045,  0.062, -0.020)), 0.0048),
            (Vector((side * 0.068,  0.072, -0.034)), 0.0042),
            (Vector((side * 0.076,  0.074, -0.052)), 0.0034),
            (Vector((side * 0.080,  0.075, -0.070)), 0.0024),
            (Vector((side * 0.082,  0.076, -0.085)), 0.0006),
        ],
        # Leg 1: Forward-outward diagonal reach
        [
            (Vector((side * 0.028,  0.030, -0.014)), 0.0055),
            (Vector((side * 0.055,  0.040, -0.022)), 0.0048),
            (Vector((side * 0.082,  0.046, -0.034)), 0.0042),
            (Vector((side * 0.092,  0.044, -0.052)), 0.0033),
            (Vector((side * 0.098,  0.040, -0.070)), 0.0022),
            (Vector((side * 0.102,  0.036, -0.082)), 0.0006),
        ],
        # Leg 2 (Middle pair): Widest lateral splay
        [
            (Vector((side * 0.030,  0.008, -0.014)), 0.0055),
            (Vector((side * 0.060,  0.012, -0.022)), 0.0048),
            (Vector((side * 0.090,  0.014, -0.032)), 0.0043),
            (Vector((side * 0.102,  0.008, -0.050)), 0.0034),
            (Vector((side * 0.108,  0.002, -0.068)), 0.0023),
            (Vector((side * 0.112, -0.004, -0.080)), 0.0006),
        ],
        # Leg 3: Rear-outward diagonal splay
        [
            (Vector((side * 0.029, -0.014, -0.014)), 0.0055),
            (Vector((side * 0.058, -0.020, -0.022)), 0.0048),
            (Vector((side * 0.085, -0.028, -0.032)), 0.0042),
            (Vector((side * 0.096, -0.036, -0.048)), 0.0033),
            (Vector((side * 0.102, -0.044, -0.065)), 0.0022),
            (Vector((side * 0.106, -0.050, -0.078)), 0.0006),
        ],
        # Leg 4 (Rear pair): Swept rearward
        [
            (Vector((side * 0.026, -0.036, -0.014)), 0.0052),
            (Vector((side * 0.050, -0.048, -0.022)), 0.0045),
            (Vector((side * 0.074, -0.060, -0.032)), 0.0038),
            (Vector((side * 0.084, -0.070, -0.046)), 0.0030),
            (Vector((side * 0.090, -0.078, -0.060)), 0.0020),
            (Vector((side * 0.094, -0.085, -0.072)), 0.0006),
        ]
    ]
    
    path_nodes = leg_templates[leg_idx]
    
    mesh = bpy.data.meshes.new(f"Leg_{leg_idx}_{side}")
    obj = bpy.data.objects.new(f"Leg_{leg_idx}_{side}", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    num_sides = 8
    rings = []
    num_nodes = len(path_nodes)
    
    for i, (pos, radius) in enumerate(path_nodes):
        if i == 0:
            tangent = (path_nodes[1][0] - pos).normalized()
        elif i == num_nodes - 1:
            tangent = (pos - path_nodes[i-1][0]).normalized()
        else:
            tangent = (path_nodes[i+1][0] - path_nodes[i-1][0]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring_verts = []
        for s in range(num_sides):
            angle = s * (2.0 * math.pi / num_sides)
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * radius
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(num_sides):
            ns = (s + 1) % num_sides
            v1 = r1[s]
            v2 = r1[ns]
            v3 = r2[ns]
            v4 = r2[s]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap tip point cleanly
    tip_center = bm.verts.new(path_nodes[-1][0])
    last_ring = rings[-1]
    for s in range(num_sides):
        ns = (s + 1) % num_sides
        bm.faces.new((last_ring[s], last_ring[ns], tip_center))
        
    # Cap base joint cleanly inside carapace volume
    base_center = bm.verts.new(path_nodes[0][0])
    first_ring = rings[0]
    for s in range(num_sides):
        ns = (s + 1) % num_sides
        bm.faces.new((first_ring[ns], first_ring[s], base_center))
        
    bm.to_mesh(mesh)
    bm.free()
    
    apply_material(obj, shell_mat)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    smooth_object(obj)
    
    return obj

def build_walking_legs(shell_mat):
    """Build 5 pairs of splayed, articulated walking legs."""
    legs = []
    num_pairs = 5
    for i in range(num_pairs):
        for side in [-1, 1]:
            leg_obj = build_walking_leg(i, side, shell_mat)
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
    
    tail = build_tail_fan(shell_mat, cream_mat)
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
