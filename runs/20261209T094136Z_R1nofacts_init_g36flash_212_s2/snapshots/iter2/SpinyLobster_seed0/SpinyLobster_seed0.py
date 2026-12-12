import bpy
import bmesh
import math
from mathutils import Vector, Euler, Quaternion

def clear_scene():
    """Clear all existing mesh, light, and camera objects from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_shell_material():
    """Create a warm orange-red crustacean shell material with subtle specular highlights."""
    mat = bpy.data.materials.new(name="SpinyLobsterShell")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.20, 0.05, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.25
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.75
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.75
            
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.15
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = 0.95, 0.38, 0.08, 1.0
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = 0.15

    return mat

def create_cream_material():
    """Create a lighter yellowish-cream material for joints, underside, and accents."""
    mat = bpy.data.materials.new(name="LobsterCream")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.70, 0.38, 1.0)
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

def get_carapace_surface(u, theta):
    """
    Calculate position and normal on the carapace parameter surface.
    u: 0.0 (front head) to 1.0 (rear thorax)
    theta: angle around the longitudinal axis (radians)
    """
    carapace_len = 0.16
    y = (0.5 - u) * carapace_len
    
    rad_x = 0.054 * math.sin(math.pi * (u * 0.85 + 0.15))
    rad_z = 0.044 * math.sin(math.pi * (u * 0.85 + 0.15))
    z_offset = 0.01 * (1.0 - u)
    
    x = rad_x * math.sin(theta)
    z = z_offset + rad_z * math.cos(theta)
    
    nx = math.sin(theta) / rad_x if rad_x > 0 else 0
    nz = math.cos(theta) / rad_z if rad_z > 0 else 1
    norm = Vector((nx, 0.0, nz)).normalized()
    
    return Vector((x, y, z)), norm

def build_carapace(shell_mat):
    """Build the solid cephalothorax with rostral horns and surface-anchored spines."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    subdiv = 16
    length_segments = 14
    
    verts_grid = []
    for j in range(length_segments + 1):
        v_row = []
        u = j / length_segments
        
        for i in range(subdiv):
            angle = i * (2.0 * math.pi / subdiv)
            pos, _ = get_carapace_surface(u, angle)
            
            # Flatten bottom slightly
            if pos.z < 0.0:
                pos.z *= 0.65
                
            v = bm.verts.new(pos)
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
            
    # Cap front and back to make solid mesh
    v_front_apex = bm.verts.new((0.0, 0.085, 0.005))
    for i in range(subdiv):
        ni = (i + 1) % subdiv
        bm.faces.new((v_front_apex, verts_grid[0][ni], verts_grid[0][i]))
        
    v_back_apex = bm.verts.new((0.0, -0.085, -0.005))
    for i in range(subdiv):
        ni = (i + 1) % subdiv
        bm.faces.new((v_back_apex, verts_grid[length_segments][i], verts_grid[length_segments][ni]))
            
    bm.to_mesh(mesh)
    bm.free()
    
    apply_material(obj, shell_mat)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Add Rostral Horns (large forward/upward spines above eyes, rooted inside carapace)
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"RostralHorn_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.0045
        curve_data.bevel_resolution = 4
        
        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.018, 0.055, 0.028), # Rooted inside carapace
            (side * 0.020, 0.085, 0.045),
            (side * 0.015, 0.110, 0.060)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = (pt[0], pt[1] - 0.008, pt[2] - 0.005)
            bp.handle_right = (pt[0], pt[1] + 0.008, pt[2] + 0.005)
            bp.radius = 1.0 - i * 0.45
            
        horn_obj = bpy.data.objects.new(f"RostralHorn_{side}", curve_data)
        bpy.context.collection.objects.link(horn_obj)
        apply_material(horn_obj, shell_mat)
        
        bpy.context.view_layer.objects.active = horn_obj
        horn_obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        horn_obj.select_set(False)
        horn_obj.parent = obj
        
    # Surface-anchored carapace spines
    spine_params = [
        (0.20, 25, 1.1), (0.20, -25, 1.1),
        (0.30, 30, 1.0), (0.30, -30, 1.0),
        (0.40, 20, 0.95), (0.40, -20, 0.95),
        (0.40, 48, 0.9), (0.40, -48, 0.9),
        (0.55, 15, 0.85), (0.55, -15, 0.85),
        (0.55, 42, 0.85), (0.55, -42, 0.85),
        (0.70, 22, 0.8), (0.70, -22, 0.8),
        (0.70, 52, 0.8), (0.70, -52, 0.8),
        (0.85, 25, 0.7), (0.85, -25, 0.7),
    ]
    
    for u, theta_deg, scale in spine_params:
        theta = math.radians(theta_deg)
        pos, norm = get_carapace_surface(u, theta)
        
        spine_dir = (norm + Vector((0, 0.35, 0))).normalized()
        depth = 0.012 * scale
        radius = 0.0035 * scale
        cone_loc = pos + norm * (depth * 0.35)
        
        bpy.ops.mesh.primitive_cone_add(
            vertices=8,
            radius1=radius,
            radius2=0.0,
            depth=depth,
            location=cone_loc
        )
        spine = bpy.context.active_object
        spine.rotation_euler = spine_dir.to_track_quat('Z', 'Y').to_euler()
        spine.parent = obj
        apply_material(spine, shell_mat)
        
    return obj

def build_abdomen(shell_mat):
    """Build solid, overlapping abdominal carapace segments with sharp lateral pleura."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.075
    
    for seg_i in range(num_segments):
        scale = 1.0 - seg_i * 0.065
        w = 0.054 * scale
        h = 0.038 * scale
        seg_len = 0.032
        
        y_pos = start_y - seg_i * 0.022
        z_pos = -0.005 - (seg_i ** 1.3) * 0.0035
        rot_x = math.radians(-4.5 * seg_i)
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        
        # Closed profile loop for solid segment
        profile_template = [
            (0.0, h),
            (w * 0.35, h * 0.9),
            (w * 0.52, h * 0.5),
            (w * 0.58, 0.0),
            (w * 0.65, -h * 0.55),   # Pleuron tip right
            (w * 0.48, -h * 0.35),
            (w * 0.25, -h * 0.30),
            (0.0, -h * 0.25),         # Belly center
            (-w * 0.25, -h * 0.30),
            (-w * 0.48, -h * 0.35),
            (-w * 0.65, -h * 0.55),  # Pleuron tip left
            (-w * 0.58, 0.0),
            (-w * 0.52, h * 0.5),
            (-w * 0.35, h * 0.9),
        ]
        
        # Front loop (y = +seg_len / 2)
        v_front = []
        for px, pz in profile_template:
            v_front.append(bm.verts.new((px, seg_len * 0.5, pz)))
            
        # Back loop (y = -seg_len / 2)
        v_back = []
        for px, pz in profile_template:
            v_back.append(bm.verts.new((px * 0.92, -seg_len * 0.5, pz * 0.92 - 0.001)))
            
        # Side quad faces
        num_p = len(profile_template)
        for i in range(num_p):
            ni = (i + 1) % num_p
            bm.faces.new((v_front[i], v_front[ni], v_back[ni], v_back[i]))
            
        # Cap front and back for completely solid volume
        bm.faces.new(v_front[::-1])
        bm.faces.new(v_back)
        
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (0, y_pos, z_pos)
        obj.rotation_euler = (rot_x, 0, 0)
        apply_material(obj, shell_mat)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2
        
        abdomen_group.append(obj)
        
    return abdomen_group

def build_tail_fan(shell_mat, cream_mat):
    """Build fan-shaped tail with roots penetrating solidly into the final abdominal segment."""
    tail_objs = []
    # Position roots at y=-0.185 (inside abdomen seg 5 centered at y=-0.185)
    base_y = -0.185
    base_z = -0.033
    
    # Central Telson
    telson_mesh = bpy.data.meshes.new("TelsonMesh")
    telson_obj = bpy.data.objects.new("Telson", telson_mesh)
    bpy.context.collection.objects.link(telson_obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=12,
        radius1=0.018,
        radius2=0.003,
        depth=0.052
    )
    bm.to_mesh(telson_mesh)
    bm.free()
    
    telson_obj.scale = (1.2, 0.12, 1.0)
    telson_obj.rotation_euler = (math.radians(85), 0, 0)
    telson_obj.location = (0, base_y - 0.005, base_z)
    apply_material(telson_obj, shell_mat)
    tail_objs.append(telson_obj)
    
    # Uropods (paired lateral fan blades)
    for side in [-1, 1]:
        for inner_outer, angle_offset, scale_f in [(1, 0.32, 1.0), (2, 0.60, 0.9)]:
            uropod_mesh = bpy.data.meshes.new(f"Uropod_{side}_{inner_outer}")
            uropod_obj = bpy.data.objects.new(f"Uropod_{side}_{inner_outer}", uropod_mesh)
            bpy.context.collection.objects.link(uropod_obj)
            
            bm = bmesh.new()
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                segments=12,
                radius1=0.016 * scale_f,
                radius2=0.003,
                depth=0.048 * scale_f
            )
            bm.to_mesh(uropod_mesh)
            bm.free()
            
            uropod_obj.scale = (0.9, 0.08, 1.0)
            uropod_obj.rotation_euler = (
                math.radians(82),
                0,
                side * angle_offset
            )
            uropod_obj.location = (side * (0.006 + inner_outer * 0.005), base_y - 0.003, base_z - 0.002)
            apply_material(uropod_obj, cream_mat if inner_outer == 2 else shell_mat)
            tail_objs.append(uropod_obj)
            
    return tail_objs

def build_long_antenna(side, shell_mat, cream_mat):
    """Build continuous, gapless peduncle joints into the head and extremely long flagellum."""
    peduncle_objs = []
    
    # 4 nodes defining connected chain starting INSIDE carapace head shell
    nodes = [
        Vector((side * 0.016, 0.050, 0.015)), # Inside carapace
        Vector((side * 0.028, 0.075, 0.024)),
        Vector((side * 0.038, 0.098, 0.035)),
        Vector((side * 0.045, 0.120, 0.044))  # Connects to flagellum base
    ]
    
    # Joint spheres at nodes to create seamless sockets
    for idx, node in enumerate(nodes):
        r = 0.0075 * (1.0 - idx * 0.1)
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=r,
            location=node
        )
        j_obj = bpy.context.active_object
        apply_material(j_obj, shell_mat)
        peduncle_objs.append(j_obj)
        
    # Connecting tapered segment tubes between nodes
    for i in range(len(nodes) - 1):
        p1 = nodes[i]
        p2 = nodes[i+1]
        vec = p2 - p1
        length = vec.length
        mid = (p1 + p2) / 2.0
        
        mesh = bpy.data.meshes.new(f"PeduncleSeg_{side}_{i}")
        p_obj = bpy.data.objects.new(f"PeduncleSeg_{side}_{i}", mesh)
        bpy.context.collection.objects.link(p_obj)
        
        bm = bmesh.new()
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=10,
            radius1=0.008 * (1.0 - i * 0.15),
            radius2=0.0065 * (1.0 - i * 0.15),
            depth=length * 1.25  # Overlap into node spheres to eliminate gaps
        )
        bm.to_mesh(mesh)
        bm.free()
        
        p_obj.location = mid
        p_obj.rotation_euler = vec.to_track_quat('Z', 'Y').to_euler()
        apply_material(p_obj, shell_mat)
        peduncle_objs.append(p_obj)
        
        # Small surface spines on peduncle joints
        for sp_i in range(2):
            spine_dir = Vector((side * 0.5, 0.4, 0.6)).normalized()
            spine_loc = mid + Vector((side * 0.004, 0.002, 0.003 * (sp_i + 1)))
            bpy.ops.mesh.primitive_cone_add(
                vertices=6,
                radius1=0.002,
                radius2=0.0,
                depth=0.006,
                location=spine_loc
            )
            aspine = bpy.context.active_object
            aspine.rotation_euler = spine_dir.to_track_quat('Z', 'Y').to_euler()
            aspine.parent = p_obj
            apply_material(aspine, shell_mat)

    # Long flagellum curve sweeping forward, upward, and backward from Node 3
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.0075
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new('BEZIER')
    
    points = [
        ((side * 0.045, 0.120, 0.044),  (side * 0.040, 0.105, 0.038),  (side * 0.060, 0.160, 0.070)),
        ((side * 0.080, 0.200, 0.120),  (side * 0.065, 0.170, 0.085),  (side * 0.105, 0.230, 0.180)),
        ((side * 0.130, 0.220, 0.270),  (side * 0.115, 0.235, 0.220),  (side * 0.150, 0.180, 0.350)),
        ((side * 0.160, 0.050, 0.440),  (side * 0.160, 0.120, 0.400),  (side * 0.160, -0.050, 0.480)),
        ((side * 0.170, -0.220, 0.520), (side * 0.170, -0.130, 0.510), (side * 0.170, -0.320, 0.525))
    ]
    
    spline.bezier_points.add(len(points) - 1)
    for i, (pt, lh, rh) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = lh
        bp.handle_right = rh
        bp.radius = 1.0 - (i / len(points)) * 0.85

    curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    apply_material(curve_obj, shell_mat)

    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    curve_obj.select_set(False)

    return peduncle_objs + [curve_obj]

def build_antennules(shell_mat):
    """Build smaller inner antennules extending cleanly from inside the head shell."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.0022
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.006, 0.055, 0.012), # Rooted deep inside head shell
            (side * 0.012, 0.090, 0.018),
            (side * 0.018, 0.140, 0.010)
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

def build_eyes(eye_mat, cream_mat):
    """Build eye stalks rooted inside carapace and glossy dark eye bulbs."""
    eye_objs = []
    for side in [-1, 1]:
        p_start = Vector((side * 0.012, 0.055, 0.015)) # Rooted inside head carapace
        p_end = Vector((side * 0.024, 0.078, 0.025))   # Eye bulb position
        vec = p_end - p_start
        mid = (p_start + p_end) / 2.0
        
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.0035,
            depth=vec.length * 1.2,
            location=mid
        )
        stalk = bpy.context.active_object
        stalk.rotation_euler = vec.to_track_quat('Z', 'Y').to_euler()
        apply_material(stalk, cream_mat)
        
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.0055,
            location=p_end
        )
        bulb = bpy.context.active_object
        apply_material(bulb, eye_mat)
        eye_objs.extend([stalk, bulb])
        
    return eye_objs

def build_walking_legs(shell_mat, cream_mat):
    """Build 5 pairs of jointed, smoothly curved walking legs attached underneath carapace."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        y_base = 0.040 - i * 0.022
        scale = 1.0 - i * 0.04
        spread_angle = math.radians((i - 2) * 12)
        
        for side in [-1, 1]:
            curve_data = bpy.data.curves.new(name=f"Leg_{i}_{side}", type='CURVE')
            curve_data.dimensions = '3D'
            curve_data.fill_mode = 'FULL'
            curve_data.bevel_depth = 0.0052 * scale
            curve_data.bevel_resolution = 4
            
            spline = curve_data.splines.new('BEZIER')
            
            p0 = (side * 0.032, y_base, -0.018) # Rooted inside underside carapace shell
            p1 = (side * (0.075 * scale), y_base + math.sin(spread_angle) * 0.02, 0.002)
            p2 = (side * (0.098 * scale), y_base + math.sin(spread_angle) * 0.025 - 0.01, -0.042)
            p3 = (side * (0.090 * scale), y_base + math.sin(spread_angle) * 0.025 - 0.025, -0.075 * scale)
            
            pts = [p0, p1, p2, p3]
            spline.bezier_points.add(len(pts) - 1)
            
            radii = [1.2, 1.0, 0.7, 0.25]
            
            for k, pt in enumerate(pts):
                bp = spline.bezier_points[k]
                bp.co = pt
                bp.radius = radii[k]
                
                if k == 0:
                    bp.handle_left = (pt[0] - side*0.005, pt[1], pt[2])
                    bp.handle_right = (pt[0] + side*0.01, pt[1], pt[2] + 0.005)
                elif k == 1:
                    bp.handle_left = (pt[0] - side*0.01, pt[1], pt[2] - 0.005)
                    bp.handle_right = (pt[0] + side*0.01, pt[1], pt[2] - 0.01)
                elif k == 2:
                    bp.handle_left = (pt[0], pt[1], pt[2] + 0.01)
                    bp.handle_right = (pt[0], pt[1], pt[2] - 0.01)
                else:
                    bp.handle_left = (pt[0], pt[1] + 0.005, pt[2] + 0.01)
                    bp.handle_right = (pt[0], pt[1] - 0.005, pt[2] - 0.01)

            leg_obj = bpy.data.objects.new(f"Leg_{i}_{side}", curve_data)
            bpy.context.collection.objects.link(leg_obj)
            apply_material(leg_obj, shell_mat)
            
            bpy.context.view_layer.objects.active = leg_obj
            leg_obj.select_set(True)
            bpy.ops.object.convert(target='MESH')
            leg_obj.select_set(False)
            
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
    
    eyes = build_eyes(eye_mat, cream_mat)
    all_objects.extend(eyes)
    
    legs = build_walking_legs(shell_mat, cream_mat)
    all_objects.extend(legs)
    
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0.05)
    
    for obj in all_objects:
        if obj.parent is None:
            obj.parent = root
            
    # Apply smooth shading across all polygon meshes
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj.data:
            for poly in obj.data.polygons:
                poly.use_smooth = True

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()
