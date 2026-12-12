import bpy
import bmesh
import math
from mathutils import Vector, Euler, Quaternion, Matrix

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

def add_spine(name, location, direction, length, radius, parent_obj, mat):
    """Cleanly create a spine cone aligned with direction vector attached to parent."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=8,
        radius1=radius,
        radius2=0.0,
        depth=length
    )
    
    # Shift origin to base of the spine
    for v in bm.verts:
        v.co.z += length / 2.0
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    rot_quat = Vector((0, 0, 1)).rotation_difference(direction)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    
    if parent_obj:
        obj.parent = parent_obj
        
    apply_material(obj, mat)
    return obj

def build_carapace(shell_mat):
    """Build a robust, substantial spiny cephalothorax with prominent rostral horns."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    subdiv = 16
    length_segments = 14
    carapace_len = 0.22
    
    verts_grid = []
    for j in range(length_segments + 1):
        v_row = []
        v_factor = j / length_segments
        y = (0.5 - v_factor) * carapace_len
        
        # Cephalothorax cross-sectional profile
        rad_x = 0.068 * math.sin(math.pi * (v_factor * 0.82 + 0.18))
        rad_z = 0.055 * math.sin(math.pi * (v_factor * 0.82 + 0.18))
        z_offset = 0.015 * (1.0 - v_factor * 0.5)
        
        for i in range(subdiv):
            angle = i * (2.0 * math.pi / subdiv)
            x = rad_x * math.cos(angle)
            z = rad_z * math.sin(angle) + z_offset
            
            # Flatten underside slightly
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
    
    # Large rostral frontal horns (characteristic of spiny lobsters)
    for side in [-1, 1]:
        add_spine(
            f"RostralHorn_{side}",
            Vector((side * 0.032, 0.10, 0.052)),
            Vector((side * 0.3, 0.7, 0.65)).normalized(),
            length=0.045,
            radius=0.008,
            parent_obj=obj,
            mat=shell_mat
        )
        add_spine(
            f"SubRostralHorn_{side}",
            Vector((side * 0.022, 0.105, 0.042)),
            Vector((side * 0.2, 0.8, 0.5)).normalized(),
            length=0.03,
            radius=0.005,
            parent_obj=obj,
            mat=shell_mat
        )
    
    # Cephalothorax body spines
    spine_data = [
        # (x, y, z, dir_x, dir_y, dir_z, length, radius)
        (0.03, 0.06, 0.06, 0.3, 0.3, 0.9, 0.02, 0.004),
        (0.045, 0.02, 0.058, 0.4, 0.2, 0.8, 0.018, 0.004),
        (0.028, -0.02, 0.062, 0.2, 0.1, 0.9, 0.018, 0.004),
        (0.048, -0.06, 0.055, 0.4, 0.0, 0.8, 0.016, 0.0035),
        (0.03, -0.09, 0.05, 0.2, -0.1, 0.9, 0.015, 0.003),
        # Lateral rows
        (0.062, 0.04, 0.02, 0.8, 0.2, 0.3, 0.015, 0.0035),
        (0.065, 0.0, 0.018, 0.9, 0.1, 0.2, 0.015, 0.0035),
        (0.062, -0.04, 0.016, 0.9, -0.1, 0.2, 0.014, 0.003),
        (0.058, -0.08, 0.015, 0.8, -0.2, 0.2, 0.013, 0.003),
    ]
    
    for idx, (x, y, z, dx, dy, dz, length, rad) in enumerate(spine_data):
        for side in [-1, 1]:
            add_spine(
                f"BodySpine_{idx}_{side}",
                Vector((side * x, y, z)),
                Vector((side * dx, dy, dz)).normalized(),
                length=length,
                radius=rad,
                parent_obj=obj,
                mat=shell_mat
            )
            
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return obj

def build_abdomen(shell_mat):
    """Build 6 overlapping, cohesive carapace abdominal segments with lateral pleura."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.10
    segment_len = 0.048
    step_y = 0.033  # Overlap spacing: ~30% overlap per segment
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        width = 0.064 * (1.0 - t * 0.35)
        height = 0.048 * (1.0 - t * 0.35)
        y_pos = start_y - seg_i * step_y
        z_pos = 0.005 - (seg_i ** 1.2) * 0.006
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        subdiv_x = 16
        subdiv_y = 6
        
        verts_grid = []
        for j in range(subdiv_y + 1):
            v_row = []
            fy = j / subdiv_y
            curr_y = (0.5 - fy) * segment_len
            
            for i in range(subdiv_x + 1):
                angle = math.pi * (i / subdiv_x)  # Arch across top (0 to PI)
                x = width * math.cos(angle)
                
                # Top arch curve
                z = height * math.sin(angle)
                
                # Lateral pleura flaps (side downward points)
                if angle < 0.25 * math.pi or angle > 0.75 * math.pi:
                    side_factor = abs(math.cos(angle))
                    z -= height * 0.45 * (side_factor ** 1.5)
                    # Sweep pleura backward toward tip
                    curr_y_pleura = curr_y - 0.008 * side_factor
                else:
                    curr_y_pleura = curr_y
                    
                v = bm.verts.new((x, curr_y_pleura, z))
                v_row.append(v)
            verts_grid.append(v_row)
            
        for j in range(subdiv_y):
            for i in range(subdiv_x):
                v1 = verts_grid[j][i]
                v2 = verts_grid[j][i+1]
                v3 = verts_grid[j+1][i+1]
                v4 = verts_grid[j+1][i]
                bm.faces.new((v1, v2, v3, v4))
                
        # Solidify abdominal shell slightly for realistic thickness
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.003)
        
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (0, y_pos, z_pos)
        obj.rotation_euler = (-0.06 * seg_i, 0, 0)
        apply_material(obj, shell_mat)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2
        
        abdomen_group.append(obj)
        
    return abdomen_group

def create_fan_blade(name, length, base_width, tip_width, thickness, curvature, shell_mat):
    """Helper to construct a broad, flattened tail fan blade (telson or uropod)."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    rows = 6
    cols = 8
    
    verts_grid = []
    for r in range(rows + 1):
        v_row = []
        v_factor = r / rows
        y = -v_factor * length
        w = base_width + (tip_width - base_width) * math.sin(v_factor * math.pi * 0.5)
        
        for c in range(cols + 1):
            u = (c / cols) - 0.5
            x = u * w
            # Shallow arched cross section with longitudinal curve
            z = -abs(u) * 0.12 * w + math.sin(v_factor * math.pi) * curvature
            
            v = bm.verts.new((x, y, z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for r in range(rows):
        for c in range(cols):
            v1 = verts_grid[r][c]
            v2 = verts_grid[r][c+1]
            v3 = verts_grid[r+1][c+1]
            v4 = verts_grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))
            
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thickness)
    bm.to_mesh(mesh)
    bm.free()
    
    apply_material(obj, shell_mat)
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    return obj

def build_tail_fan(shell_mat, cream_mat):
    """Build a large, broad fan-shaped tail (central telson + wide uropod paddles)."""
    tail_objs = []
    base_y = -0.275
    base_z = -0.038
    
    # 1. Telson (Central blade)
    telson = create_fan_blade(
        "Telson",
        length=0.095,
        base_width=0.035,
        tip_width=0.075,
        thickness=0.003,
        curvature=0.004,
        shell_mat=shell_mat
    )
    telson.location = (0, base_y, base_z)
    telson.rotation_euler = (math.radians(8), 0, 0)
    tail_objs.append(telson)
    
    # 2. Uropods (Paired lateral paddles on each side)
    uropod_configs = [
        ("Inner", 0.014, 0.088, 0.022, 0.06, math.radians(18), cream_mat),
        ("Outer", 0.024, 0.092, 0.022, 0.065, math.radians(38), shell_mat),
    ]
    
    for side in [-1, 1]:
        for prefix, off_x, length, b_w, t_w, angle_z, mat in uropod_configs:
            uropod = create_fan_blade(
                f"Uropod_{prefix}_{side}",
                length=length,
                base_width=b_w,
                tip_width=t_w,
                thickness=0.0025,
                curvature=0.003,
                shell_mat=mat
            )
            uropod.location = (side * off_x, base_y + 0.005, base_z - 0.002)
            uropod.rotation_euler = (
                math.radians(10),
                side * math.radians(-6),
                side * angle_z
            )
            tail_objs.append(uropod)
            
    return tail_objs

def build_long_antenna(side, shell_mat, cream_mat):
    """Build robust peduncle basal segments and one extremely long, stout antenna."""
    ant_objs = []
    
    # Basal peduncle segments (3 heavy joints with spines)
    p_base = Vector((side * 0.035, 0.105, 0.028))
    p_mid = Vector((side * 0.048, 0.135, 0.042))
    p_end = Vector((side * 0.058, 0.165, 0.060))
    
    # Heavy joint 1
    create_cylinder_between_points(f"AntPed_1_{side}", p_base, p_mid, 0.012, 0.009, shell_mat)
    # Heavy joint 2
    create_cylinder_between_points(f"AntPed_2_{side}", p_mid, p_end, 0.009, 0.007, shell_mat)
    
    # Joint spines
    add_spine(
        f"AntSpine_1_{side}",
        p_mid,
        Vector((side * 0.4, 0.5, 0.7)).normalized(),
        length=0.015,
        radius=0.0035,
        parent_obj=None,
        mat=shell_mat
    )
    add_spine(
        f"AntSpine_2_{side}",
        p_end,
        Vector((side * 0.4, 0.5, 0.7)).normalized(),
        length=0.012,
        radius=0.003,
        parent_obj=None,
        mat=shell_mat
    )
    
    # Long flagellum curve (sweeping gracefully up and back over the lobster)
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.004  # Well-proportioned thickness
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('BEZIER')
    
    points = [
        (p_end,                            Vector((side*0.05, 0.14, 0.05)),   Vector((side*0.07, 0.20, 0.08))),
        ((side * 0.085, 0.24, 0.12),      (side * 0.075, 0.21, 0.09),        (side * 0.11,  0.28, 0.18)),
        ((side * 0.14,  0.27, 0.26),      (side * 0.12,  0.29, 0.21),        (side * 0.17,  0.22, 0.35)),
        ((side * 0.20,  0.10, 0.45),      (side * 0.19,  0.18, 0.40),        (side * 0.21, -0.02, 0.52)),
        ((side * 0.22, -0.15, 0.58),      (side * 0.22, -0.05, 0.56),        (side * 0.22, -0.28, 0.59)),
        ((side * 0.23, -0.42, 0.55),      (side * 0.23, -0.34, 0.58),        (side * 0.23, -0.50, 0.52))
    ]
    
    spline.bezier_points.add(len(points) - 1)
    for i, (pt, lh, rh) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = lh
        bp.handle_right = rh
        # Smooth taper along antenna flagellum
        bp.radius = 1.0 - (i / len(points)) * 0.82

    curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    apply_material(curve_obj, shell_mat)

    # Convert curve to mesh
    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    curve_obj.select_set(False)

    ant_objs.append(curve_obj)
    return ant_objs

def build_antennules(shell_mat):
    """Build smaller inner bifurcated antennules."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.002
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.012, 0.11, 0.025),
            (side * 0.018, 0.16, 0.035),
            (side * 0.028, 0.22, 0.028)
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
    """Build stalked dark eyes protruding cleanly from under front rostral plate."""
    eye_objs = []
    for side in [-1, 1]:
        stalk_base = Vector((side * 0.025, 0.095, 0.035))
        stalk_tip = Vector((side * 0.038, 0.118, 0.042))
        
        stalk = create_cylinder_between_points(
            f"EyeStalk_{side}",
            stalk_base,
            stalk_tip,
            r1=0.004,
            r2=0.0045,
            mat=shell_mat
        )
        
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.007,
            location=stalk_tip
        )
        bulb = bpy.context.active_object
        apply_material(bulb, eye_mat)
        
        if stalk:
            eye_objs.append(stalk)
        eye_objs.append(bulb)
        
    return eye_objs

def create_cylinder_between_points(name, p1, p2, r1, r2, mat):
    """Cleanly create a truncated cylinder segment directly spanning p1 to p2."""
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return None
    mid = (p1 + p2) * 0.5
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=10,
        radius1=r1,
        radius2=r2,
        depth=length
    )
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = mid
    rot_quat = Vector((0, 0, 1)).rotation_difference(vec)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    
    apply_material(obj, mat)
    return obj

def build_walking_legs(shell_mat, cream_mat):
    """Build 5 pairs of jointed walking legs cleanly attached to the carapace underside."""
    legs = []
    num_pairs = 5
    
    # Body attachment coordinates along underside of cephalothorax
    leg_bases = [
        (0.046, 0.075, -0.015),
        (0.052, 0.035, -0.020),
        (0.055, -0.005, -0.022),
        (0.052, -0.045, -0.022),
        (0.046, -0.085, -0.020),
    ]
    
    for i in range(num_pairs):
        bx, by, bz = leg_bases[i]
        scale = 1.0 - i * 0.04
        
        for side in [-1, 1]:
            # Define 4 joint positions creating natural crustacean leg pose
            j0 = Vector((side * bx, by, bz))
            j1 = Vector((side * (bx + 0.040 * scale), by + 0.008, bz - 0.012))
            j2 = Vector((side * (bx + 0.075 * scale), by - 0.005, bz - 0.048 * scale))
            j3 = Vector((side * (bx + 0.092 * scale), by - 0.018, bz - 0.085 * scale))
            j4 = Vector((side * (bx + 0.098 * scale), by - 0.028, bz - 0.105 * scale))
            
            joints = [j0, j1, j2, j3, j4]
            radii = [0.006, 0.005, 0.004, 0.0028, 0.001]
            
            for j in range(len(joints) - 1):
                p1 = joints[j]
                p2 = joints[j+1]
                r1 = radii[j] * scale
                r2 = radii[j+1] * scale
                
                # Joint articulation sphere to eliminate floating gaps
                bpy.ops.mesh.primitive_uv_sphere_add(
                    radius=r1 * 1.05,
                    location=p1
                )
                jsphere = bpy.context.active_object
                apply_material(jsphere, shell_mat if j < 2 else cream_mat)
                legs.append(jsphere)
                
                # Leg segment cylinder
                mat = cream_mat if j >= 2 else shell_mat
                seg_obj = create_cylinder_between_points(
                    f"Leg_{i}_{side}_seg{j}",
                    p1, p2, r1, r2, mat
                )
                if seg_obj:
                    legs.append(seg_obj)
                
    return legs

def create_spiny_lobster():
    """Construct and assemble the complete spiny lobster model."""
    clear_scene()
    
    shell_mat = create_shell_material()
    cream_mat = create_cream_material()
    eye_mat = create_eye_material()
    
    all_objects = []
    
    # 1. Main Cephalothorax
    carapace = build_carapace(shell_mat)
    all_objects.append(carapace)
    
    # 2. Overlapping Abdomen Segments
    abdomen = build_abdomen(shell_mat)
    all_objects.extend(abdomen)
    
    # 3. Broad Tail Fan
    tail = build_tail_fan(shell_mat, cream_mat)
    all_objects.extend(tail)
    
    # 4. Long Curved Main Antennae
    for side in [-1, 1]:
        ant_objs = build_long_antenna(side, shell_mat, cream_mat)
        all_objects.extend(ant_objs)
        
    # 5. Antennules
    antennules = build_antennules(shell_mat)
    all_objects.extend(antennules)
    
    # 6. Eye Stalks & Bulbs
    eyes = build_eyes(eye_mat, shell_mat)
    all_objects.extend(eyes)
    
    # 7. Walking Legs (5 pairs, clawless)
    legs = build_walking_legs(shell_mat, cream_mat)
    all_objects.extend(legs)
    
    # Hierarchy Root
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0.05)
    
    for obj in all_objects:
        if obj and obj.parent is None:
            obj.parent = root
            
    # Enable smooth shading across all created mesh geometry
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()
